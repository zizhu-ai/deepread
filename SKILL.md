---
name: deepread
description: Turn a long Chinese (or any-language) research Markdown into a polished, self-contained "deep reading" HTML page with TL;DR, callouts, discussion prompts, structural visualizations, and takeaway judgment cards. Uses DeepSeek API through a 3-pass JSON pipeline. Invoke when the user says /deepread or asks to convert long Markdown into a deep-reading HTML page.
trigger: /deepread
---

# /deepread

Convert long Markdown into a self-contained deep-reading HTML page plus standalone judgment-card Markdown files. Unlike single-shot Markdown converters, this skill orchestrates three DeepSeek JSON passes and then calls the bundled `render.py`.

## Usage

```text
/deepread <file.md>                         # writes <file>.html next to source, cards in <file>-cards/
/deepread <file.md> --out output/page.html  # custom HTML path
/deepread <file.md> --cards-out cards/      # custom cards directory
/deepread                                   # if no file, ask which .md file to convert
```

## Required environment

- Python 3.11+
- `DEEPSEEK_API_KEY` in the environment
- Python deps installed once from this skill folder:

```bash
python3 -m pip install -r requirements.txt
```

Default model: `deepseek-v4-flash`. API base: `https://api.deepseek.com`. Typical cost is about `$0.02` per long document on Flash; report actual spend if the API response includes token usage.

## Skill files

Resolved relative to this `SKILL.md`:

- `prompts/01-structure.md` - Pass 1 system/user prompt, JSON Schema, example output.
- `prompts/02-annotations.md` - Pass 2 system/user prompt, JSON Schema, visualization rules.
- `prompts/03-cards.md` - Pass 3 system/user prompt, JSON Schema, card example.
- `template.html` - v0.4 Jinja HTML template. Do not edit during a run.
- `card-template.md` - Jinja Markdown template for judgment cards. Do not edit during a run.
- `components.md` - visual component catalog. Read when you need to understand rendered classes.
- `render.py` - self-contained assembler: source Markdown + three JSON files -> HTML + optional cards.
- `examples/` - small working sample and intermediate JSONs.

Read the three prompt files before making API calls. Read `components.md` if you need to explain or debug the rendered UI.

## Step 1 - Resolve inputs

1. Determine the source `.md` from the invocation. If none is given, ask the user which Markdown file to convert and stop.
2. Resolve output paths:
   - Default HTML: same directory as source, same stem, `.html`.
   - Default cards dir: same directory as source, `<stem>-cards/`.
3. Verify `DEEPSEEK_API_KEY` is set. If missing, tell the user to set it and stop before making network calls.
4. Create a temporary work directory, for example:

```bash
tmpdir="$(mktemp -d /tmp/deepread.XXXXXX)"
```

Never write API keys into files. `.env.example` is only a placeholder.

## Step 2 - Call DeepSeek 3 Times

Use the prompt files as the source of truth. The agent may call DeepSeek with bash + curl, an OpenAI-compatible SDK, or its own API tool. Always request JSON mode:

```json
{"type": "json_object"}
```

Pass order:

1. Pass 1 Structure: use `prompts/01-structure.md`, fill `{schema}` and `{source_markdown}`, save parsed JSON as `pass-1-structure.json`.
2. Pass 2 Annotations: use `prompts/02-annotations.md`, fill `{schema}` and `{structure_json}`, save parsed JSON as `pass-2-annotations.json`.
3. Pass 3 Cards: use `prompts/03-cards.md`, fill `{schema}`, `{max_cards}`, `{source_markdown}`, and `{chapter_summaries}` from Pass 1, save parsed JSON as `pass-3-cards.json`.

Use `deepseek-v4-flash` unless the user explicitly asks for another DeepSeek model. If any response is malformed, retry once with this suffix added to the system prompt:

```text
Previous response was invalid JSON. Output ONLY valid JSON, no markdown fences.
```

When using curl, save either the parsed JSON content or the full chat-completion response. `render.py` can extract `choices[0].message.content` if you saved the full response.

## Step 3 - Render

Run the bundled renderer from this skill directory:

```bash
cd ~/.claude/skills/deepread
python3 render.py \
  --source /absolute/path/input.md \
  --structure "$tmpdir/pass-1-structure.json" \
  --annotations "$tmpdir/pass-2-annotations.json" \
  --cards "$tmpdir/pass-3-cards.json" \
  --output-html /absolute/path/input.html \
  --output-cards-dir /absolute/path/input-cards
```

`render.py` validates pydantic models, verifies Pass 2/3 paragraph references against Pass 1, renders `template.html`, and writes `.md` judgment cards when `--output-cards-dir` is provided.

## Step 3.5 - Prepend HTML link to source Markdown

After a successful render, insert a relative link to the HTML file at the **very first line** of the source `.md`:

```python
import os

html_filename = os.path.basename(output_html)
link_line = f"[📖 深读版 HTML]({html_filename.replace(' ', '%20')})\n\n"

with open(source_path, "r", encoding="utf-8") as f:
    content = f.read()

# Idempotent: only prepend if the link is not already there
if html_filename not in content[:200]:
    with open(source_path, "w", encoding="utf-8") as f:
        f.write(link_line + content)
```

Rules:
- Use a **relative** path (filename only, spaces URL-encoded as `%20`).
- Check the first 200 characters before writing to avoid duplicate links on re-runs.
- This is the **only** permitted write to the source `.md`; all other content is untouched.

## Step 4 - Report

Report:

- HTML output path.
- Cards output directory and card count.
- Model used and total DeepSeek spend if usage/cost is known.
- Any retry or validation issue.

Use concise path reporting. Do not paste the HTML or JSON into the chat unless the user asks.

## Critical rules

1. Do not modify source Markdown **except** for the single HTML link prepended in Step 3.5. All other source content is read-only.
2. Do not modify `template.html`, `card-template.md`, or prompt files during a normal conversion run.
3. Preserve Pass 1 paragraph text exactly. All reading aids are additive.
4. Do not invent visualization classes; `components.md` and `render.py` define the supported surface.
5. Do not include a real DeepSeek API key in any output or file.
6. Do not use this skill for PDF or Word input yet. Convert those to Markdown first in a separate step.
7. If live API calls are unavailable, you may still test rendering with `examples/intermediate/*.json`, but tell the user no new DeepSeek pass was run.

## Direct render test

To verify the local renderer without spending API credits:

```bash
cd ~/.claude/skills/deepread
python3 render.py \
  --source examples/input/newsletter-creator-sample.md \
  --structure examples/intermediate/pass-1-structure.json \
  --annotations examples/intermediate/pass-2-annotations.json \
  --cards examples/intermediate/pass-3-cards.json \
  --output-html /tmp/deepread-skill-test.html \
  --output-cards-dir /tmp/deepread-skill-cards
```

## Cross-agent notes

- Claude Code: install at `~/.claude/skills/deepread/`, invoke `/deepread`.
- Codex CLI: expose this `SKILL.md` as a custom prompt and keep this folder at a stable absolute path.
- Antigravity or future agents: paste this file into the agent instructions and grant read/write access to the skill folder plus the target Markdown file.
