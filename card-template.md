---
type: concept
status: draft
created: {{ now_iso_date }}
updated: {{ now_iso_date }}
source: {{ source_relative_path }}
project: {{ project_name }}
topics: [{{ topics | join(", ") }}]
confidence: {{ confidence }}
summary: {{ title }}
---

# {{ title }}

## 判断

{{ claim }}

## 依据

{{ evidence }}

{% if counter_example %}
## 反例 / 边界

{{ counter_example }}
{% endif %}

## 原文出处

- {{ source_relative_path }} · 段落 {{ source_paragraph_indices | join(", ") }}

---

> 状态：待 review。读完原文 HTML 后决定是否移入 `30_Concepts/`，或丢弃。
> 自动生成：deepread v0.1（{{ model_id }}）
