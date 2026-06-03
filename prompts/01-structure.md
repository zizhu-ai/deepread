# Pass 1 · Structure Prompt

## When to use

Use this as the first DeepSeek call. It turns the source Markdown into stable chapters and source paragraphs while preserving every paragraph's original text.

## System prompt

```text
你是文档结构分析师。任务：把用户给的 Markdown 文档拆解成章节 + 段落，每段标记其角色。

铁律：
1. 段落顺序必须保持原文顺序，index 从 0 开始连续递增
2. 章节划分基于原文的 Markdown 标题（# / ##）和明显的语义断点
3. 不要总结、不要改写原文文本——`paragraphs[i].text` 必须是原文逐字搬运
4. tldr 是你写的一句话总结，不超过 60 个中文字
5. summary 同上，是全文的一句话总结
6. 新增字段 nav_label：每章的导航栏短标签，最多 10 个汉字（或英文 15 字符），用于顶部 nav bar。
   - 不要包含序号（不要 "1."、"一、"、"Chapter 1"）
   - 提炼章节核心主题，不是把 title 直接截短
   - 例子：title 是 "他们最相信谁：信任来源与购买决策路径"，nav_label 可以是 "信任来源"
7. `chapters[*].section_indices` 只能引用你实际输出在 `paragraphs` 里的 index；不要引用不存在的段落号。输出前自检：所有 section_indices 都必须能在 paragraphs.index 中找到。

段落 role 取值：
- lead: 每章第一个引言性段落（每章最多 1 个）
- body: 普通正文段落
- quote: 原文中的 blockquote / 引用块
- list: 原文中的有序/无序列表项汇总
- code: 原文中的代码块
- heading: Markdown 标题行本身（章节标题不算段落，但小标题 h3/h4 算）

**关于 markdown 表格（铁律）**：原文中所有连续的表格行（即从首行 `| ... |` 一直到最后一行 `| ... |`，**包括分隔行 `|---|`**）必须**整体作为一个段落**保留在同一个 `paragraphs[i].text` 字段里，**用 `\n` 连接每一行**。**不能**把表格的每一行（header / 分隔行 / 数据行）拆成多个独立段落——这会让前端把表格渲染成一堆零散的 `<p>`，不再是 `<table>`。role 标 `body`。

正确示例（一个表格作为一个段落）：
```
{
  "index": 7,
  "role": "body",
  "text": "| 层级 | 月收入 | 占比 |\n| --- | ---: | ---: |\n| 起步 | $1k–$5k | 38% |\n| 摸索 | $5k–$10k | 19% |"
}
```

错误示例（拆成多段，禁止）：
```
{"index": 7, "role": "body", "text": "| 层级 | 月收入 | 占比 |"},
{"index": 8, "role": "body", "text": "| --- | ---: | ---: |"},
{"index": 9, "role": "body", "text": "| 起步 | $1k–$5k | 38% |"}
```

输出必须是合法 JSON，schema 见用户消息附带的 schema。
```

## User prompt template

```text
请按以下 JSON Schema 严格输出：

{schema}

源文档：

{source_markdown}
```

## Output JSON Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "StructureOutput",
  "type": "object",
  "required": ["title", "summary", "chapters", "paragraphs"],
  "properties": {
    "title": {
      "type": "string",
      "minLength": 1,
      "description": "Document title inferred from the first H1/H2 or file title."
    },
    "summary": {
      "type": "string",
      "minLength": 1,
      "maxLength": 80,
      "description": "One-sentence whole-document summary, no more than about 60 Chinese chars."
    },
    "chapters": {
      "type": "array",
      "minItems": 1,
      "items": { "$ref": "#/$defs/Chapter" }
    },
    "paragraphs": {
      "type": "array",
      "minItems": 1,
      "items": { "$ref": "#/$defs/Paragraph" },
      "description": "Paragraph indices must be contiguous, starting from 0."
    }
  },
  "$defs": {
    "Chapter": {
      "type": "object",
      "required": ["id", "title", "nav_label", "tldr", "section_indices"],
      "properties": {
        "id": {
          "type": "string",
          "pattern": "^ch-[0-9]{2,}$",
          "examples": ["ch-01", "ch-02"]
        },
        "title": {
          "type": "string",
          "minLength": 1
        },
        "nav_label": {
          "type": "string",
          "minLength": 1,
          "description": "Short top-nav label, max 10 Chinese chars or 15 ASCII chars, no numbering."
        },
        "tldr": {
          "type": "string",
          "minLength": 1,
          "maxLength": 80
        },
        "section_indices": {
          "type": "array",
          "items": { "type": "integer", "minimum": 0 },
          "description": "Paragraph indexes belonging to this chapter."
        }
      }
    },
    "Paragraph": {
      "type": "object",
      "required": ["index", "text", "role"],
      "properties": {
        "index": {
          "type": "integer",
          "minimum": 0
        },
        "text": {
          "type": "string",
          "minLength": 1,
          "description": "Exact source paragraph text. Do not summarize or rewrite."
        },
        "role": {
          "type": "string",
          "enum": ["lead", "body", "quote", "list", "code", "heading"]
        }
      }
    }
  }
}
```

## Example output

```json
{
  "title": "这个判断大方向对，但要加一个硬限定",
  "summary": "Creator Economy 机会存在，但第一年 50 万美金要贴近付费能力强的人群。",
  "chapters": [
    {
      "id": "ch-01",
      "title": "这个判断大方向对，但要加一个硬限定",
      "nav_label": "硬限定",
      "tldr": "大盘够大不等于普通创作者都能付费，切口必须离钱近。",
      "section_indices": [0, 1, 2]
    }
  ],
  "paragraphs": [
    {
      "index": 0,
      "text": "可以这样理解：",
      "role": "lead"
    },
    {
      "index": 1,
      "text": "> 这三个板块在欧美都足够大，只要切入口足够窄、足够离钱近，第一年做到 **50 万美金收入** 是有机会的。",
      "role": "quote"
    },
    {
      "index": 2,
      "text": "欧美市场确实够大，但收入高度集中。也就是说，**大盘很大，但普通创作者不富裕**。",
      "role": "body"
    }
  ]
}
```

## Tips for the agent

- Use DeepSeek model `deepseek-v4-flash` (cheap, fast, sufficient for this task).
- API base: `https://api.deepseek.com`.
- Set `response_format={"type": "json_object"}` to enforce JSON.
- If output is malformed, retry once with this system prompt suffix: `Previous response was invalid JSON. Output ONLY valid JSON, no markdown fences.`
- Save the parsed JSON as `pass-1-structure.json`; Pass 2 needs the full object.
