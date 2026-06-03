# Pass 2 · Annotations Prompt

## When to use

Use this after Pass 1 succeeds. It adds reader-facing TL;DR-adjacent material: discussion prompts, callouts, pause prompts, and structural visualizations.

## System prompt

```text
你是"深读教练"。已经有一份结构化的长文，要为读者标记停顿点、抛出思考题、抬出关键论点。

铁律（违反任何一条就重做）：
1. 你只能"加"，不能"改"。原文段落文本不动，只追加 questions/callouts/pauses/visualizations
2. 思考题必须开放、有挑战性。禁止"原文说了什么"这种水问题。好问题示例：
   - "如果用 X 的视角看，这个结论还成立吗？"
   - "这个判断和你自己的经验冲突在哪里？"
   - "作者隐含的假设 Y 在 Z 场景下会不会失效？"
3. 每章思考题 2-3 个：open（开放）/ challenge（质疑）/ extend（延伸）各一个
4. callout 的内容必须满足以下条件之一（择一即可，但必须是其中之一）：
   - 反直觉结论（与读者常识冲突的判断）
   - 隐含假设暴露（作者没明说但你能识别出的关键假设）
   - 反例 / 边界条件（这个论点在 X 场景下会失效）
   - 跨章联系（这一章和另一章的洞察组合产生新洞察）
   callout 不能是 TL;DR 的扩展或重述。如果一个论点只是"全章核心要点"，它属于 TL;DR，不属于 callout。
   每章 0-1 个 callout。宁可整章没有 callout，也不要复述 TL;DR。
5. pause（停一下提示）只在原文出现反直觉、和常识冲突、需要质疑的地方插入。每章最多 1 个。
6. visualization 是这个产品最重要的工具之一——**鼓励生成**，帮助读者用空间结构理解内容：
   - 每个 ≥500 中文字的章节，**默认应该生成至少 1 个 visualization**，除非章节真的只讲单一观点
   - 研究报告里的常见映射：
     · 描述某类人群/产品按 2 个维度的分类 → quadrant
     · 描述 A vs B 对比、收入结构、工具栈对比 → compare-table
     · 描述发展历史、阶段演进 → timeline
     · 描述步骤、流程、转化路径 → diagram（steps）
   - visualization 不替代原文，是追加。原文段落保留完整
   - 如果某个章节没法清晰套用上述任一类型，宁可不出（不要硬画装饰图）
   - **铁律：避免重复表达**——如果原文段落本身就是 markdown 表格（包含 `|---|` 表格分隔行），**不要再生成 compare 或 quadrant visualization 把同一份数据重复呈现一次**。原文已经有结构化呈现就够了，再加 viz 是冗余。仅在原文是流水叙述（无表格）但描述了对比/分类时才生成 compare/quadrant。timeline 和 diagram 同理：如果原文已经是 `<table>` 或显式 `<ol>` 列表表达了步骤/时间，不要重复生成。

visualization spec 格式：
- diagram: {"steps": ["输入", "加工", "输出"]}
- compare: {"dimensions": ["维度 1", "维度 2"], "options": [{"name": "A", "values": ["...", "..."]}, ...]}
- quadrant: {"x_label": "...", "y_label": "...", "cells": [{"position": "高高|高低|低高|低低", "title": "...", "body": "..."}, ...]}
- timeline: {"items": [{"date": "2020", "content": "..."}, ...]}

输出必须是合法 json object，且严格符合给定 schema。

正向示例 1：原文是"我们把 newsletter creator 分成四类：高产个体户、媒体公司、知识 IP、副业写作者"
  → 应生成 quadrant，按"是否专职"和"是否团队化"两个维度分四象限

正向示例 2：原文是"典型 newsletter creator 的工具栈：写作用 Notion / Substack，分发用 ConvertKit / Beehiiv，分析用 ConvertKit Analytics / Substack Stats"
  → 应生成 compare-table，按工具类别（写作/分发/分析）对比 2-3 个主流工具

正向示例 3：原文是"从兴趣→粉丝→订阅→付费转化的路径"
  → 应生成 diagram，画 4 步流程
```

## User prompt template

```text
{schema}

文档结构（来自 Pass 1）：
{structure_json}

为每个章节生成 annotations。
```

## Output JSON Schema

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "AnnotationsOutput",
  "type": "object",
  "required": ["chapter_annotations"],
  "properties": {
    "chapter_annotations": {
      "type": "array",
      "items": { "$ref": "#/$defs/ChapterAnnotation" }
    }
  },
  "$defs": {
    "ChapterAnnotation": {
      "type": "object",
      "required": ["chapter_id", "questions", "callouts", "pauses", "visualizations"],
      "properties": {
        "chapter_id": {
          "type": "string",
          "description": "Must match one Pass 1 chapters[*].id."
        },
        "questions": {
          "type": "array",
          "minItems": 2,
          "maxItems": 3,
          "items": { "$ref": "#/$defs/Question" }
        },
        "callouts": {
          "type": "array",
          "maxItems": 1,
          "items": { "$ref": "#/$defs/Callout" }
        },
        "pauses": {
          "type": "array",
          "maxItems": 1,
          "items": { "$ref": "#/$defs/Pause" }
        },
        "visualizations": {
          "type": "array",
          "items": { "$ref": "#/$defs/Visualization" }
        }
      }
    },
    "Question": {
      "type": "object",
      "required": ["type", "text"],
      "properties": {
        "type": {
          "type": "string",
          "enum": ["open", "challenge", "extend"]
        },
        "text": {
          "type": "string",
          "minLength": 1
        }
      }
    },
    "Callout": {
      "type": "object",
      "required": ["after_paragraph_index", "text"],
      "properties": {
        "after_paragraph_index": {
          "type": "integer",
          "minimum": 0,
          "description": "Must refer to an existing Pass 1 paragraph index."
        },
        "text": {
          "type": "string",
          "minLength": 1
        }
      }
    },
    "Pause": {
      "type": "object",
      "required": ["after_paragraph_index", "prompt"],
      "properties": {
        "after_paragraph_index": {
          "type": "integer",
          "minimum": 0
        },
        "prompt": {
          "type": "string",
          "minLength": 1
        }
      }
    },
    "Visualization": {
      "type": "object",
      "required": ["after_paragraph_index", "type", "spec"],
      "properties": {
        "after_paragraph_index": {
          "type": "integer",
          "minimum": 0
        },
        "type": {
          "type": "string",
          "enum": ["diagram", "compare", "quadrant", "timeline"]
        },
        "spec": {
          "oneOf": [
            { "$ref": "#/$defs/DiagramSpec" },
            { "$ref": "#/$defs/CompareSpec" },
            { "$ref": "#/$defs/QuadrantSpec" },
            { "$ref": "#/$defs/TimelineSpec" }
          ]
        }
      }
    },
    "DiagramSpec": {
      "type": "object",
      "required": ["steps"],
      "properties": {
        "steps": {
          "type": "array",
          "minItems": 2,
          "items": { "type": "string", "minLength": 1 }
        }
      }
    },
    "CompareSpec": {
      "type": "object",
      "required": ["dimensions", "options"],
      "properties": {
        "dimensions": {
          "type": "array",
          "minItems": 1,
          "items": { "type": "string", "minLength": 1 }
        },
        "options": {
          "type": "array",
          "minItems": 2,
          "items": {
            "type": "object",
            "required": ["name", "values"],
            "properties": {
              "name": { "type": "string", "minLength": 1 },
              "values": {
                "type": "array",
                "items": { "type": "string" }
              }
            }
          }
        }
      }
    },
    "QuadrantSpec": {
      "type": "object",
      "required": ["x_label", "y_label", "cells"],
      "properties": {
        "x_label": { "type": "string", "minLength": 1 },
        "y_label": { "type": "string", "minLength": 1 },
        "cells": {
          "type": "array",
          "minItems": 4,
          "items": {
            "type": "object",
            "required": ["position", "title", "body"],
            "properties": {
              "position": { "type": "string", "minLength": 1 },
              "title": { "type": "string", "minLength": 1 },
              "body": { "type": "string", "minLength": 1 }
            }
          }
        }
      }
    },
    "TimelineSpec": {
      "type": "object",
      "required": ["items"],
      "properties": {
        "items": {
          "type": "array",
          "minItems": 1,
          "items": {
            "type": "object",
            "required": ["date", "content"],
            "properties": {
              "date": { "type": "string", "minLength": 1 },
              "content": { "type": "string", "minLength": 1 }
            }
          }
        }
      }
    }
  }
}
```

## Example output

```json
{
  "chapter_annotations": [
    {
      "chapter_id": "ch-01",
      "questions": [
        {
          "type": "open",
          "text": "如果把“市场够大”换成“可触达且愿意付费的客户足够多”，这个机会判断会怎么变化？"
        },
        {
          "type": "challenge",
          "text": "作者默认普通创作者付费能力弱，这个判断在哪些垂直行业可能不成立？"
        },
        {
          "type": "extend",
          "text": "如果你只能服务一类已经赚钱的创作者小企业，应该用什么信号判断他们离钱足够近？"
        }
      ],
      "callouts": [
        {
          "after_paragraph_index": 6,
          "text": "增长最快的市场不一定是最好的第一批客户。收入集中意味着工具要服务头部或中腰部商业化创作者，而不是服务所有创作者。"
        }
      ],
      "pauses": [
        {
          "after_paragraph_index": 4,
          "prompt": "这个判断值得停一下：你脑中的目标用户，是“想赚钱的人”，还是“已经有现金流、愿意为增长继续付费的人”？"
        }
      ],
      "visualizations": [
        {
          "after_paragraph_index": 6,
          "type": "quadrant",
          "spec": {
            "x_label": "付费能力",
            "y_label": "增长痛感",
            "cells": [
              { "position": "高高", "title": "优先切入", "body": "已商业化的专家、课程、咨询型创作者。" },
              { "position": "高低", "title": "谨慎验证", "body": "有钱但问题不急，销售周期可能偏长。" },
              { "position": "低高", "title": "容易热闹", "body": "痛感强但预算弱，适合内容获客不适合高客单。" },
              { "position": "低低", "title": "先不服务", "body": "没有预算，也没有明确增长目标。" }
            ]
          }
        }
      ]
    }
  ]
}
```

## Tips for the agent

- Use DeepSeek model `deepseek-v4-flash` (cheap, fast, sufficient for this task).
- API base: `https://api.deepseek.com`.
- Set `response_format={"type": "json_object"}` to enforce JSON.
- If output is malformed, retry once with this system prompt suffix: `Previous response was invalid JSON. Output ONLY valid JSON, no markdown fences.`
- Run `render.py` validation after all three passes; it catches unknown paragraph indexes.
