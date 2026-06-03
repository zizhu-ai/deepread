# Pass 3 · Cards Prompt

## When to use

Use this after Pass 1 succeeds. It extracts 3-5 durable judgment cards from the source document; Pass 2 annotations are not required.

## System prompt

```text
你是"判断提取师"。从一篇长文里挑出值得长期留存的 3-5 张"判断卡"。

铁律：
1. 判断 ≠ 事实。提取的是作者的洞察 / 推论 / 反直觉结论 / 可迁移的模型，不是日期、名字、数字这种事实
   - ✓ "用户'读不下去 PDF'的根因是不想读，不是工具不好"
   - ✗ "DeepSeek V4 Flash 价格是 $0.14/M"
2. 每张卡必须能脱离原文独立成立——别人读卡就能 get 到判断本身
3. claim 字段 2-4 句话，先说判断结论，再说边界 / 适用条件
4. evidence 字段引用原文（带"原文第 X 段说: ..."这种锚定），不要 paraphrase
5. confidence 是你判断的作者对这个 claim 的自信度：高（断言）/ 中（推论）/ 低（猜测/假设）
6. counter_example 如果想得到就写，想不到就留空字符串
7. slug 必须是 ascii-only kebab-case，便于做文件名
8. 宁缺毋滥。如果只有 3 张有质量的卡，就只出 3 张。绝不为凑数

最多输出 N 张卡，N 由用户参数指定（默认 5）。
输出必须是合法 json object。
```

## User prompt template

```text
{schema}

最多 {max_cards} 张卡。

源文档：
{source_markdown}

章节摘要（来自 Pass 1）：
{chapter_summaries}
```

## Output JSON Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "CardsOutput",
  "type": "object",
  "required": ["cards"],
  "properties": {
    "cards": {
      "type": "array",
      "maxItems": 10,
      "items": { "$ref": "#/$defs/JudgmentCard" },
      "description": "Usually 3-5 cards; never pad with weak cards."
    }
  },
  "$defs": {
    "JudgmentCard": {
      "type": "object",
      "required": [
        "slug",
        "title",
        "claim",
        "evidence",
        "source_paragraph_indices",
        "confidence",
        "counter_example",
        "topics"
      ],
      "properties": {
        "slug": {
          "type": "string",
          "pattern": "^[a-z0-9]+(?:-[a-z0-9]+)*$",
          "description": "ASCII-only kebab-case filename slug."
        },
        "title": {
          "type": "string",
          "minLength": 1
        },
        "claim": {
          "type": "string",
          "minLength": 1,
          "description": "2-4 sentences. State the transferable judgment first, then boundary conditions."
        },
        "evidence": {
          "type": "string",
          "minLength": 1,
          "description": "Quote source text with paragraph anchors, e.g. 原文第 X 段说: ..."
        },
        "source_paragraph_indices": {
          "type": "array",
          "minItems": 1,
          "items": { "type": "integer", "minimum": 0 },
          "description": "Paragraph indexes from Pass 1."
        },
        "confidence": {
          "type": "string",
          "enum": ["高", "中", "低"]
        },
        "counter_example": {
          "type": "string",
          "description": "Use empty string if no good counter-example exists."
        },
        "topics": {
          "type": "array",
          "items": { "type": "string" }
        }
      }
    }
  }
}
```

## Example output

```json
{
  "cards": [
    {
      "slug": "big-market-is-not-paying-market",
      "title": "大市场不等于可付费市场",
      "claim": "判断一个 Creator Economy 机会时，不能只看大盘规模。真正要验证的是目标用户是否已经有现金流，并且愿意为增长、效率或交付结果继续付费。",
      "evidence": "原文第 6 段说: “大盘很大，但普通创作者不富裕”。原文第 8 段进一步说: “关键在于能不能服务那批已经在赚钱、且愿意为增长/效率/交付付费的创作者小企业。”",
      "source_paragraph_indices": [6, 8],
      "confidence": "高",
      "counter_example": "如果产品有极强的自传播和极低的边际服务成本，低付费能力人群也可能先贡献规模，但这不是第一年冲高收入的主路径。",
      "topics": ["creator-economy", "market-selection"]
    },
    {
      "slug": "service-before-saas",
      "title": "第一年冲收入，服务先于 SaaS",
      "claim": "第一年要冲 50 万美金，纯自助 SaaS 往往不是最现实路径。更稳的路线是先用高客单服务卖结果，再把重复流程抽象成产品化服务或轻 SaaS。",
      "evidence": "原文第 12 段说: “第一年想做 50 万美金，最现实的不是一开始就做纯 SaaS”。原文第 13 段说: “先用高客单服务切入欧美创作者，再把服务中重复出现的流程产品化。”",
      "source_paragraph_indices": [12, 13],
      "confidence": "高",
      "counter_example": "如果团队已经有现成流量、强渠道或明确的高频刚需，纯 SaaS 可以更早启动。",
      "topics": ["saas", "service-business"]
    }
  ]
}
```

## Tips for the agent

- Use DeepSeek model `deepseek-v4-flash` (cheap, fast, sufficient for this task).
- API base: `https://api.deepseek.com`.
- Set `response_format={"type": "json_object"}` to enforce JSON.
- If output is malformed, retry once with this system prompt suffix: `Previous response was invalid JSON. Output ONLY valid JSON, no markdown fences.`
- Save the parsed JSON as `pass-3-cards.json`; `render.py` uses it both for the final HTML card section and optional standalone `.md` card files.
