#!/usr/bin/env python3
"""
deepread skill - standalone render script.

Usage:
  python3 render.py \
    --source <file.md> \
    --structure <pass1.json> \
    --annotations <pass2.json> \
    --cards <pass3.json> \
    --output-html <out.html> \
    [--output-cards-dir <cards/>]
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any, Literal, TypeVar

from jinja2 import Environment, FileSystemLoader, select_autoescape
from markdown_it import MarkdownIt
from markupsafe import Markup
from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator


T = TypeVar("T", bound=BaseModel)

SOURCE_STYLE_NUMBER_RE = re.compile(
    r"^\s*(?:chapter\s+\d+|第?[一二三四五六七八九十百千]+[章节篇部]?|\d+)"
    r"(?:\s*[.．、:：)）-]\s*|\s+|$)",
    re.IGNORECASE,
)


class Paragraph(BaseModel):
    """Source paragraph extracted by Pass 1."""

    index: int = Field(ge=0)
    text: str = Field(min_length=1)
    role: Literal["lead", "body", "quote", "list", "code", "heading"]


class Chapter(BaseModel):
    """Chapter summary and paragraph membership."""

    id: str = Field(pattern=r"^ch-[0-9]{2,}$")
    title: str = Field(min_length=1)
    nav_label: str = Field(min_length=1)
    tldr: str = Field(min_length=1, max_length=80)
    section_indices: list[int] = Field(default_factory=list)

    @field_validator("nav_label")
    @classmethod
    def normalize_nav_label(cls, value: str) -> str:
        """Keep top-nav labels short and free of source-style numbering."""
        label = SOURCE_STYLE_NUMBER_RE.sub("", value.strip()).strip()
        if not label:
            raise ValueError("nav_label must contain non-number label text")
        limit = 15 if label.isascii() else 10
        return label[:limit]


class StructureOutput(BaseModel):
    """Pass 1 output schema."""

    title: str = Field(min_length=1)
    summary: str = Field(min_length=1, max_length=80)
    chapters: list[Chapter] = Field(min_length=1)
    paragraphs: list[Paragraph] = Field(min_length=1)

    @model_validator(mode="after")
    def validate_paragraph_indices(self) -> "StructureOutput":
        """Ensure paragraph indices are unique, contiguous, and referenced correctly."""
        indices = [paragraph.index for paragraph in self.paragraphs]
        if indices != list(range(len(indices))):
            raise ValueError("paragraph indices must be contiguous and start at 0")
        valid_indices = set(indices)
        for chapter in self.chapters:
            missing = [idx for idx in chapter.section_indices if idx not in valid_indices]
            if missing:
                raise ValueError(f"{chapter.id} references missing paragraphs: {missing}")
        return self


class Question(BaseModel):
    """Reader reflection question."""

    type: Literal["open", "challenge", "extend"]
    text: str = Field(min_length=1)


class Callout(BaseModel):
    """AI callout placed after a paragraph."""

    after_paragraph_index: int = Field(ge=0)
    text: str = Field(min_length=1)



class Pause(BaseModel):
    """AI pause prompt placed after a paragraph."""

    after_paragraph_index: int = Field(ge=0)
    prompt: str = Field(min_length=1)


class Visualization(BaseModel):
    """Inline structural visualization."""

    after_paragraph_index: int = Field(ge=0)
    type: Literal["diagram", "compare", "quadrant", "timeline"]
    spec: dict[str, Any]


class ChapterAnnotation(BaseModel):
    """All Pass 2 annotations for a chapter."""

    chapter_id: str
    questions: list[Question] = Field(min_length=2, max_length=3)
    callouts: list[Callout] = Field(default_factory=list, max_length=1)
    pauses: list[Pause] = Field(default_factory=list, max_length=1)
    visualizations: list[Visualization] = Field(default_factory=list)


class AnnotationsOutput(BaseModel):
    """Pass 2 output schema."""

    chapter_annotations: list[ChapterAnnotation] = Field(default_factory=list)


class JudgmentCard(BaseModel):
    """Pass 3 judgment card schema."""

    slug: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    title: str = Field(min_length=1)
    claim: str = Field(min_length=1)
    evidence: str = Field(min_length=1)
    source_paragraph_indices: list[int] = Field(min_length=1)
    confidence: Literal["高", "中", "低"]
    counter_example: str = ""
    topics: list[str] = Field(default_factory=list)


class CardsOutput(BaseModel):
    """Pass 3 output schema."""

    cards: list[JudgmentCard] = Field(default_factory=list, max_length=10)


@dataclass(frozen=True)
class ParagraphView:
    """Template-ready paragraph and insertions."""

    index: int
    role: str
    html: Markup
    is_block: bool
    callouts: list[str]
    pauses: list[str]
    visualizations: list[Markup]


@dataclass(frozen=True)
class ChapterView:
    """Template-ready chapter."""

    id: str
    title: str
    nav_label: str
    tldr: str
    paragraphs: list[ParagraphView]
    questions: list[dict[str, str]]


@dataclass(frozen=True)
class CardView:
    """Reader-facing judgment card fields for the HTML output."""

    title: str
    claim: str
    evidence: str
    counter_example: str


MARKDOWN = MarkdownIt("default").enable("table")


def _link_open(tokens: list[Any], idx: int, options: Any, env: Any) -> str:
    """Force source links to open away from the self-contained reading page."""
    token = tokens[idx]
    token.attrSet("target", "_blank")
    token.attrSet("rel", "noopener")
    return MARKDOWN.renderer.renderToken(tokens, idx, options, env)


MARKDOWN.renderer.rules["link_open"] = _link_open

TABLE_SEPARATOR_RE = re.compile(
    r"^\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)+\|?\s*$",
    re.MULTILINE,
)
LIST_MARKER_RE = re.compile(r"^\s{0,3}(?:[-+*]|\d+[.)])\s+", re.MULTILINE)
QUOTE_MARKER_RE = re.compile(r"^\s{0,3}>\s?", re.MULTILINE)
FENCE_MARKER_RE = re.compile(r"^\s{0,3}(?:```|~~~)", re.MULTILINE)
HEADING_MARKER_RE = re.compile(r"^\s{0,3}#{1,6}\s+")
CHAPTER_DIVIDER_RE = re.compile(r"^\s*[-*_]{3,}\s*$")


def script_dir() -> Path:
    """Return the directory containing this skill script."""
    return Path(__file__).resolve().parent


def load_json_payload(path: Path) -> Any:
    """Load expected JSON or extract JSON content from a saved chat-completion response."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        choices = payload.get("choices")
        if isinstance(choices, list) and choices:
            message = choices[0].get("message", {}) if isinstance(choices[0], dict) else {}
            content = message.get("content")
            if isinstance(content, str):
                return json.loads(content)
        content = payload.get("content")
        if isinstance(content, str):
            return json.loads(content)
    return payload


def load_model(path: Path, model: type[T]) -> T:
    """Load and validate a pydantic model from JSON."""
    return model.model_validate(load_json_payload(path))


def validate_annotations_against_structure(
    annotations: AnnotationsOutput,
    structure: StructureOutput,
) -> None:
    """Validate Pass 2 references against Pass 1 paragraphs."""
    paragraph_text_by_index = {paragraph.index: paragraph.text for paragraph in structure.paragraphs}
    chapter_ids = {chapter.id for chapter in structure.chapters}

    for chapter_annotation in annotations.chapter_annotations:
        if chapter_annotation.chapter_id not in chapter_ids:
            raise ValueError(f"unknown chapter_id: {chapter_annotation.chapter_id}")
        for item in [
            *chapter_annotation.callouts,
            *chapter_annotation.pauses,
            *chapter_annotation.visualizations,
        ]:
            if item.after_paragraph_index not in paragraph_text_by_index:
                raise ValueError(f"unknown after_paragraph_index: {item.after_paragraph_index}")


def validate_cards_against_structure(
    cards: CardsOutput,
    structure: StructureOutput,
) -> None:
    """Validate Pass 3 paragraph references against Pass 1 paragraphs."""
    valid_indices = {paragraph.index for paragraph in structure.paragraphs}
    for card in cards.cards:
        missing = [idx for idx in card.source_paragraph_indices if idx not in valid_indices]
        if missing:
            raise ValueError(f"{card.slug} references missing paragraphs: {missing}")


def render_deep_reading_html(
    *,
    structure: StructureOutput,
    annotations: AnnotationsOutput,
    cards: CardsOutput | None = None,
    source_name: str = "",
) -> str:
    """Render a self-contained deep reading page."""
    env = Environment(
        loader=FileSystemLoader(script_dir()),
        autoescape=select_autoescape(["html", "j2"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    template = env.get_template("template.html")
    header_chapter, content_chapters = build_chapter_views(structure, annotations)
    card_views = build_card_views(cards)
    return template.render(
        title=structure.title,
        summary=structure.summary,
        source_name=source_name,
        header_chapter=header_chapter,
        chapters=content_chapters,
        cards=card_views,
    )


def build_chapter_views(
    structure: StructureOutput,
    annotations: AnnotationsOutput,
) -> tuple[ChapterView | None, list[ChapterView]]:
    """Return (header_chapter, content_chapters).

    header_chapter is the first chapter when it matches the document title;
    it renders the intro section. content_chapters are the numbered chapters.
    """
    paragraph_by_index = {paragraph.index: paragraph for paragraph in structure.paragraphs}
    annotation_by_chapter = {
        annotation.chapter_id: annotation for annotation in annotations.chapter_annotations
    }

    header: ChapterView | None = None
    content: list[ChapterView] = []

    for chapter_index, chapter in enumerate(structure.chapters):
        annotation = annotation_by_chapter.get(chapter.id)
        paragraph_views: list[ParagraphView] = []
        for index in chapter.section_indices:
            paragraph = paragraph_by_index.get(index)
            if paragraph is None:
                raise AssertionError(
                    f"paragraph {index} missing from paragraph_by_index after validation"
                )
            if should_skip_heading(paragraph, chapter.title, structure.title):
                continue
            paragraph_views.extend(build_paragraph_views(paragraph, annotation))

        questions = [question.model_dump() for question in annotation.questions] if annotation else []
        view = ChapterView(
            id=chapter.id,
            title=chapter.title,
            nav_label=chapter.nav_label,
            tldr=chapter.tldr,
            paragraphs=paragraph_views,
            questions=questions,
        )
        if chapter_index == 0 and is_document_title_chapter(0, chapter.title, structure.title):
            header = view
        else:
            content.append(view)

    return header, content


LONG_PARAGRAPH_THRESHOLD = 350  # 中文字符阈值，超过则按句号切分
SENTENCE_SPLIT_RE = re.compile(r"(?<=[。！？\!\?])(?=\S)")


def split_long_body_text(text: str) -> list[str]:
    """Split long body text at sentence boundaries to avoid wall-of-text rendering.
    Preserves all content verbatim; skips if structural markdown is present."""
    if len(text) <= LONG_PARAGRAPH_THRESHOLD:
        return [text]
    if (
        TABLE_SEPARATOR_RE.search(text)
        or LIST_MARKER_RE.search(text)
        or QUOTE_MARKER_RE.search(text)
        or FENCE_MARKER_RE.search(text)
        or "\n\n" in text
    ):
        return [text]
    sentences = SENTENCE_SPLIT_RE.split(text)
    if len(sentences) < 2:
        return [text]
    chunks: list[str] = []
    buf = ""
    for s in sentences:
        if len(buf) + len(s) > LONG_PARAGRAPH_THRESHOLD and buf:
            chunks.append(buf)
            buf = s
        else:
            buf += s
    if buf:
        chunks.append(buf)
    return chunks if len(chunks) > 1 else [text]


def build_paragraph_views(
    paragraph: Paragraph,
    annotation: ChapterAnnotation | None,
) -> list[ParagraphView]:
    """Build one or more views; long body paragraphs are split at sentence boundaries.
    First view keeps annotations; continuation views are pure text."""
    if paragraph.role != "body":
        return [build_paragraph_view(paragraph, annotation)]
    chunks = split_long_body_text(paragraph.text)
    if len(chunks) == 1:
        return [build_paragraph_view(paragraph, annotation)]
    first = Paragraph(index=paragraph.index, role=paragraph.role, text=chunks[0])
    views = [build_paragraph_view(first, annotation)]
    for chunk in chunks[1:]:
        cont = Paragraph(index=paragraph.index, role=paragraph.role, text=chunk)
        views.append(build_paragraph_view(cont, annotation=None))
    return views


def build_paragraph_view(
    paragraph: Paragraph,
    annotation: ChapterAnnotation | None,
) -> ParagraphView:
    """Build a template paragraph with its after-paragraph insertions."""
    callouts = [
        callout.text
        for callout in (annotation.callouts if annotation else [])
        if callout.after_paragraph_index == paragraph.index
    ]
    pauses = [
        pause.prompt
        for pause in (annotation.pauses if annotation else [])
        if pause.after_paragraph_index == paragraph.index
    ]
    # Defensive dedup: skip visualizations that would duplicate a markdown
    # table or list already present in the same paragraph. compare/quadrant
    # mirror tables; timeline often mirrors tables or lists.
    paragraph_has_table = bool(TABLE_SEPARATOR_RE.search(paragraph.text))
    paragraph_has_list = bool(LIST_MARKER_RE.search(paragraph.text))
    visualizations = [
        render_visualization(visualization)
        for visualization in (annotation.visualizations if annotation else [])
        if visualization.after_paragraph_index == paragraph.index
        and not (
            visualization.type in {"compare", "quadrant"} and paragraph_has_table
        )
        and not (
            visualization.type == "timeline" and (paragraph_has_table or paragraph_has_list)
        )
    ]
    return ParagraphView(
        index=paragraph.index,
        role=paragraph.role,
        html=render_paragraph_html(paragraph.text, paragraph.role),
        is_block=is_block_markdown(paragraph.text, paragraph.role),
        callouts=callouts,
        pauses=pauses,
        visualizations=visualizations,
    )


def should_skip_heading(paragraph: Paragraph, chapter_title: str, document_title: str) -> bool:
    """Avoid rendering duplicate h1/h2 headings when the model includes them as paragraphs."""
    if paragraph.role != "heading":
        return False
    plain = normalize_heading_text(paragraph.text)
    return plain in {
        normalize_heading_text(chapter_title),
        normalize_heading_text(document_title),
    } or paragraph.text.startswith("## ")


def is_document_title_chapter(
    chapter_index: int,
    chapter_title: str,
    document_title: str,
) -> bool:
    """Return true when the first chapter is the document title chapter."""
    return chapter_index == 0 and normalize_heading_text(chapter_title) == normalize_heading_text(
        document_title,
    )


def normalize_heading_text(text: str) -> str:
    """Normalize a markdown-ish heading/title for duplicate detection."""
    plain = HEADING_MARKER_RE.sub("", text.strip(), count=1)
    return re.sub(r"\s+#+\s*$", "", plain).strip()


def render_paragraph_html(text: str, role: str) -> Markup:
    """Render source Markdown syntax without rewriting source text content."""
    if role != "code" and has_chapter_divider(text):
        return render_paragraph_with_dividers(text, role)
    if role == "code":
        return Markup(html.escape(strip_code_fence(text)))
    if role == "quote":
        return Markup(MARKDOWN.renderInline(strip_quote_markers(text)))
    if role == "heading":
        return Markup(MARKDOWN.renderInline(strip_heading_markers(text)))
    if is_block_markdown(text, role):
        return Markup(MARKDOWN.render(text).strip())
    return Markup(MARKDOWN.renderInline(text))


def is_block_markdown(text: str, role: str) -> bool:
    """Return true when markdown-it should own the block wrapper."""
    if role != "code" and has_chapter_divider(text):
        return True
    if role in {"list"}:
        return True
    if role in {"code", "quote", "heading", "lead"}:
        return False
    return bool(
        TABLE_SEPARATOR_RE.search(text)
        or LIST_MARKER_RE.search(text)
        or QUOTE_MARKER_RE.search(text)
        or FENCE_MARKER_RE.search(text)
    )


def has_chapter_divider(text: str) -> bool:
    """Return true when source text contains a standalone markdown divider line."""
    return any(CHAPTER_DIVIDER_RE.fullmatch(line.strip()) for line in text.splitlines())


def render_paragraph_with_dividers(text: str, role: str) -> Markup:
    """Render paragraph text while converting standalone --- lines to chapter dividers."""
    parts: list[str] = []
    pending: list[str] = []

    def flush_pending() -> None:
        chunk = "\n".join(pending).strip()
        pending.clear()
        if chunk:
            parts.append(str(render_paragraph_chunk_html(chunk, role)))

    for line in text.splitlines():
        if CHAPTER_DIVIDER_RE.fullmatch(line.strip()):
            flush_pending()
            parts.append('<hr class="chapter-divider">')
        else:
            pending.append(line)

    flush_pending()
    return Markup("".join(parts))


def render_paragraph_chunk_html(text: str, role: str) -> Markup:
    """Render one non-divider chunk as a complete block."""
    if role == "quote":
        return Markup(f"<blockquote>{MARKDOWN.renderInline(strip_quote_markers(text))}</blockquote>")
    if role == "heading":
        return Markup(f"<h3>{MARKDOWN.renderInline(strip_heading_markers(text))}</h3>")
    if role == "lead":
        return Markup(f'<p class="lead">{MARKDOWN.renderInline(text)}</p>')
    if is_block_markdown(text, role):
        return Markup(MARKDOWN.render(text).strip())
    return Markup(f"<p>{MARKDOWN.renderInline(text)}</p>")


def strip_quote_markers(text: str) -> str:
    """Remove blockquote markers while leaving quoted content untouched."""
    return "\n".join(QUOTE_MARKER_RE.sub("", line) for line in text.splitlines())


def strip_heading_markers(text: str) -> str:
    """Remove Markdown heading markers before rendering as a local subheading."""
    plain = HEADING_MARKER_RE.sub("", text.strip(), count=1)
    return re.sub(r"\s+#+\s*$", "", plain).strip()


def strip_code_fence(text: str) -> str:
    """Remove surrounding Markdown fences when Pass 1 preserved them."""
    lines = text.splitlines()
    if len(lines) >= 2:
        opener = lines[0].strip()
        fence = opener[:3]
        if fence in {"```", "~~~"} and lines[-1].strip().startswith(fence):
            return "\n".join(lines[1:-1])
    return text



def render_visualization(visualization: Visualization) -> Markup:
    """Render a visualization as inline self-contained HTML."""
    if visualization.type == "diagram":
        return render_diagram(visualization.spec)
    if visualization.type == "compare":
        return render_compare(visualization.spec)
    if visualization.type == "quadrant":
        return render_quadrant(visualization.spec)
    if visualization.type == "timeline":
        return render_timeline(visualization.spec)
    raise ValueError(f"unsupported visualization type: {visualization.type!r}")


def render_diagram(spec: dict[str, Any]) -> Markup:
    """Render a simple flow diagram."""
    steps = [str(step) for step in spec.get("steps", []) if str(step).strip()]
    parts: list[str] = ['<figure class="diagram flow-diagram"><div class="flow">']
    for index, step in enumerate(steps):
        if index:
            parts.append('<div class="flow-arrow" aria-hidden="true">→</div>')
        parts.append(f'<div class="flow-step">{html.escape(step)}</div>')
    parts.append("</div>")
    parts.append('<figcaption class="diagram-caption">结构可视化 · 流程图</figcaption>')
    parts.append("</figure>")
    return Markup("".join(parts))


def render_compare(spec: dict[str, Any]) -> Markup:
    """Render a compare table."""
    dimensions = [str(item) for item in spec.get("dimensions", [])]
    options = spec.get("options", [])
    parts = ['<figure class="compare-figure"><table class="compare-table">']
    parts.append("<thead><tr><th>维度</th>")
    for option in options:
        parts.append(f"<th>{html.escape(str(option.get('name', '方案')))}</th>")
    parts.append("</tr></thead><tbody>")
    for row_index, dimension in enumerate(dimensions):
        parts.append(f"<tr><td>{html.escape(dimension)}</td>")
        for option in options:
            values = option.get("values", [])
            value = values[row_index] if row_index < len(values) else ""
            parts.append(f"<td>{html.escape(str(value))}</td>")
        parts.append("</tr>")
    parts.append("</tbody></table>")
    parts.append('<figcaption class="diagram-caption">结构可视化 · 对比表</figcaption>')
    parts.append("</figure>")
    return Markup("".join(parts))


def render_quadrant(spec: dict[str, Any]) -> Markup:
    """Render a quadrant visualization."""
    cells = spec.get("cells", [])
    x_label = html.escape(str(spec.get("x_label", "X")))
    y_label = html.escape(str(spec.get("y_label", "Y")))
    parts = ['<figure class="quad-figure"><div class="quadrant">']
    for cell in cells:
        title = html.escape(str(cell.get("title") or cell.get("position") or "象限"))
        body = html.escape(str(cell.get("body") or ""))
        position = html.escape(str(cell.get("position") or ""))
        parts.append(
            '<div class="cell">'
            f'<div class="q-title">{position} · {title}</div>'
            f'<div class="q-body">{body}</div>'
            "</div>"
        )
    parts.append("</div>")
    parts.append(
        f'<figcaption class="diagram-caption">结构可视化 · 四象限 · {x_label} × {y_label}</figcaption>'
    )
    parts.append("</figure>")
    return Markup("".join(parts))


def render_timeline(spec: dict[str, Any]) -> Markup:
    """Render a timeline visualization."""
    parts = ['<div class="timeline">']
    for item in spec.get("items", []):
        item_date = html.escape(str(item.get("date", "")))
        content = html.escape(str(item.get("content", "")))
        parts.append(
            '<div class="item">'
            f'<div class="t-date">{item_date}</div>'
            f'<div class="t-content">{content}</div>'
            "</div>"
        )
    parts.append("</div>")
    parts.append('<div class="diagram-caption">结构可视化 · 时间线</div>')
    return Markup("".join(parts))


def build_card_views(cards: CardsOutput | None) -> list[CardView]:
    """Return reader-facing cards for the final HTML section."""
    if not cards:
        return []
    return [
        CardView(
            title=card.title,
            claim=card.claim,
            evidence=card.evidence,
            counter_example=card.counter_example,
        )
        for card in cards.cards
    ]


def render_card_markdown(
    *,
    card: JudgmentCard,
    index: int,
    now_iso_date: str,
    source_relative_path: str,
    project_name: str,
    model_id: str,
) -> str:
    """Render one judgment card using card-template.md."""
    env = Environment(
        loader=FileSystemLoader(script_dir()),
        autoescape=select_autoescape([]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    template = env.get_template("card-template.md")
    return template.render(
        index=index,
        slug=card.slug,
        title=card.title,
        claim=card.claim,
        evidence=card.evidence,
        source_paragraph_indices=card.source_paragraph_indices,
        confidence=card.confidence,
        counter_example=card.counter_example,
        topics=card.topics,
        now_iso_date=now_iso_date,
        source_relative_path=source_relative_path,
        project_name=project_name,
        model_id=model_id,
    )


def write_judgment_cards(
    *,
    cards: CardsOutput,
    source_path: Path,
    output_cards_dir: Path,
    project_name: str,
    model_id: str,
    today: date | None = None,
) -> list[Path]:
    """Render judgment card markdown files into the requested directory."""
    today = today or date.today()
    output_cards_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    source_ref = str(source_path)

    for index, card in enumerate(cards.cards, start=1):
        path = output_cards_dir / f"card-{index:02d}-{card.slug}.md"
        path.write_text(
            render_card_markdown(
                card=card,
                index=index,
                now_iso_date=today.isoformat(),
                source_relative_path=source_ref,
                project_name=project_name,
                model_id=model_id,
            ),
            encoding="utf-8",
        )
        written.append(path)
    return written


def write_html(path: Path, html_text: str) -> None:
    """Write rendered HTML to disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html_text, encoding="utf-8")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments."""
    parser = argparse.ArgumentParser(description="Render deepread HTML and judgment cards.")
    parser.add_argument("--source", required=True, type=Path, help="Source Markdown file.")
    parser.add_argument("--structure", required=True, type=Path, help="Pass 1 JSON output.")
    parser.add_argument("--annotations", required=True, type=Path, help="Pass 2 JSON output.")
    parser.add_argument("--cards", required=True, type=Path, help="Pass 3 JSON output.")
    parser.add_argument("--output-html", required=True, type=Path, help="Rendered HTML path.")
    parser.add_argument("--output-cards-dir", type=Path, help="Directory for judgment card .md files.")
    parser.add_argument("--project-name", default="deepread", help="Project name for card frontmatter.")
    parser.add_argument("--model-id", default="deepseek-v4-flash", help="Model ID for card metadata.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Render HTML and optional judgment cards from the three pass outputs."""
    args = parse_args(argv)

    _load_errors: list[tuple[str, Exception]] = []

    def _load(label: str, path: Path, model: type[T]) -> T | None:
        try:
            return load_model(path, model)
        except (OSError, json.JSONDecodeError, ValidationError, ValueError) as exc:
            _load_errors.append((f"--{label} {path}", exc))
            return None

    try:
        source_markdown = args.source.read_text(encoding="utf-8")
    except OSError as exc:
        print(f"[deepread] --source {args.source}: {exc}", file=sys.stderr)
        return 2

    structure = _load("structure", args.structure, StructureOutput)
    annotations = _load("annotations", args.annotations, AnnotationsOutput)
    cards = _load("cards", args.cards, CardsOutput)

    if _load_errors:
        for label, exc in _load_errors:
            print(f"[deepread] {label}: {exc}", file=sys.stderr)
        return 2

    assert structure is not None and annotations is not None and cards is not None

    try:
        validate_annotations_against_structure(annotations, structure)
        validate_cards_against_structure(cards, structure)
    except ValueError as exc:
        print(f"[deepread] cross-pass validation failed: {exc}", file=sys.stderr)
        return 2

    html_text = render_deep_reading_html(
        structure=structure,
        annotations=annotations,
        cards=cards,
        source_name=args.source.name,
    )
    write_html(args.output_html, html_text)
    print(f"[deepread render] wrote html: {args.output_html}")
    print(f"[deepread render] source chars: {len(source_markdown)}")

    if args.output_cards_dir:
        written_cards = write_judgment_cards(
            cards=cards,
            source_path=args.source,
            output_cards_dir=args.output_cards_dir,
            project_name=args.project_name,
            model_id=args.model_id,
        )
        print(f"[deepread render] wrote cards: {len(written_cards)}")
        for path in written_cards:
            print(f"[deepread render] card: {path}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
