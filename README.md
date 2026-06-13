# deepread

> [!WARNING]
> **此仓库已弃用，不再维护。** 这是 deepread 早期的便携 skill 快照。深读引擎（prompts /
> 模板 / `render.py`）已并入主仓库 **[`zizhu-ai/deepread-web`](https://github.com/zizhu-ai/deepread-web)**
> 的 `vendor/deepread/`，并以那里为单一事实源。产品与网站请见
> **<https://deepread-web-production.up.railway.app>** 。
>
> **Deprecated — no longer maintained.** This is an early portable-skill snapshot of deepread.
> The engine now lives in **[`zizhu-ai/deepread-web`](https://github.com/zizhu-ai/deepread-web)**
> under `vendor/deepread/`, which is the single source of truth. Product & site:
> **<https://deepread-web-production.up.railway.app>** .

Portable AI Skill for turning long Chinese research Markdown into a polished, self-contained deep-reading HTML page with chapter TL;DRs, key-judgment callouts, pause prompts, discussion questions, structural visualizations, and takeaway judgment cards.

Preview / screenshot source: open `examples/output/newsletter-creator-sample.html` after rendering the bundled sample.

## Why use it

Raw long Markdown is cheap to produce and expensive to read. deepread keeps the original paragraphs intact, then adds the reading scaffolding a human needs: where to pause, what to challenge, what structure is hiding in the prose, and which judgments are worth carrying away.

It is not a one-shot Markdown converter. It uses a three-pass DeepSeek pipeline:

1. Structure: chapters, paragraphs, navigation labels.
2. Annotations: TL;DR-adjacent callouts, pauses, discussion prompts, visualizations.
3. Cards: 3-5 durable takeaway judgment cards.

The bundled `render.py` validates the three JSON outputs and assembles the final HTML/cards without depending on the original `deepread` Python package.

## Install

```bash
git clone https://github.com/zizhu-ai/deepread.git ~/.claude/skills/deepread
cd ~/.claude/skills/deepread
python3 -m pip install -r requirements.txt
```

Set your DeepSeek API key in the shell used by your agent:

```bash
export DEEPSEEK_API_KEY="sk-..."
```

Do not store real keys in this repository. `.env.example` contains placeholders only.

## Usage

### Claude Code skill

Install at `~/.claude/skills/deepread/`, reload Claude Code, then run:

```text
/deepread path/to/article.md
```

The agent reads `SKILL.md`, calls DeepSeek three times using `prompts/`, and runs `render.py`.

### Codex skill

Keep this folder at a stable absolute path, expose `SKILL.md` as a custom prompt or instruction, and invoke:

```text
/deepread path/to/article.md --out path/to/article.html
```

Codex should use its shell/API tools to create the three intermediate JSON files, then run the bundled renderer.

### Direct `render.py`

Use this when you already have Pass 1/2/3 JSON outputs:

```bash
cd ~/.claude/skills/deepread
python3 render.py \
  --source examples/input/newsletter-creator-sample.md \
  --structure examples/intermediate/pass-1-structure.json \
  --annotations examples/intermediate/pass-2-annotations.json \
  --cards examples/intermediate/pass-3-cards.json \
  --output-html examples/output/newsletter-creator-sample.html \
  --output-cards-dir examples/output/cards
```

## Cost and model

- Default model: `deepseek-v4-flash`.
- API base: `https://api.deepseek.com`.
- Typical spend: about `$0.02` per long document on Flash, depending on length and retries.
- `render.py` itself is local and free; only the three DeepSeek calls cost money.

## Requirements

- Python 3.11+
- `jinja2`
- `pydantic`
- `markdown-it-py`
- `DEEPSEEK_API_KEY` for live conversions

## What's included

```text
deepread/
├── SKILL.md
├── README.md
├── prompts/
│   ├── 01-structure.md
│   ├── 02-annotations.md
│   └── 03-cards.md
├── template.html
├── card-template.md
├── components.md
├── render.py
├── requirements.txt
└── examples/
```

## Limitations

- Input must be Markdown. PDF and Word inputs should be converted to Markdown before using this skill.
- The current template UI is Chinese-first.
- The quality of visualizations depends on Pass 2 JSON quality; if DeepSeek produces weak visualization specs, retry Pass 2 once.
- Direct `render.py` does not call DeepSeek. It only validates and renders already-generated JSON.

## License

MIT © 2026 孟禹 / perklet <mengyu699@gmail.com>
