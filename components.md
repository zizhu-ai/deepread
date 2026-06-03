# deepread Component Catalog

This is the source of truth for the visual components rendered by `render.py` into `template.html`. Agents should not invent classes. Components are driven only by Pass 1, Pass 2, and Pass 3 JSON fields.

## `.tldr` — chapter TL;DR

When it appears: once at the start of every non-title chapter.

Data source: Pass 1 `chapters[*].tldr`.

```html
<div class="tldr">
  <p>最现实路径是高客单服务先行，再把重复流程产品化。</p>
</div>
```

## `.lead` — lead paragraph

When it appears: for Pass 1 paragraphs with `role: "lead"` and for the document summary under the H1.

Data source: Pass 1 `paragraphs[*].role` and `summary`.

```html
<p class="lead">Creator Economy 机会存在，但第一年 50 万美金要贴近付费能力强的人群。</p>
```

## `.ai-callout` — key insight callout

When it appears: after a paragraph when Pass 2 places a callout there. Limit: 0-1 per chapter.

Data source: Pass 2 `chapter_annotations[*].callouts[*]`.

```html
<div class="ai-callout">
  <p>收入集中意味着工具要服务头部或中腰部商业化创作者，而不是服务所有创作者。</p>
</div>
```

## `.ai-pause` — inline pause prompt

When it appears: after a paragraph where Pass 2 identifies a counterintuitive or challenge-worthy point. Limit: 0-1 per chapter.

Data source: Pass 2 `chapter_annotations[*].pauses[*]`.

```html
<div class="ai-pause">这个判断值得停一下：你脑中的目标用户，是“想赚钱的人”，还是“已经有现金流的人”？</div>
```

## `.discussion-prompt` — always-visible discussion question

When it appears: near the end of a chapter when Pass 2 produced questions. The first question is always visible.

Data source: Pass 2 `chapter_annotations[*].questions[0]`.

```html
<div class="discussion-prompt">
  <div class="discussion-prompt-title">💬 讨论题</div>
  <p>如果把“市场够大”换成“可触达且愿意付费的客户足够多”，这个机会判断会怎么变化？</p>
</div>
```

## `.questions-collapsible` — folded extra questions

When it appears: when a chapter has two or three questions. Questions after the first are folded.

Data source: Pass 2 `chapter_annotations[*].questions[1:]`.

```html
<details class="questions-collapsible">
  <summary>更多讨论题（点击展开）</summary>
  <ol>
    <li>作者默认普通创作者付费能力弱，这个判断在哪些垂直行业可能不成立？</li>
    <li>如果你只能服务一类创作者小企业，应该用什么信号判断他们离钱足够近？</li>
  </ol>
</details>
```

## `.candidate-card` — takeaway judgment card

When it appears: in the final `#cards` section when Pass 3 produced judgment cards.

Data source: Pass 3 `cards[*].title`, `claim`, `evidence`, and `counter_example`.

```html
<article class="candidate-card">
  <h3>大市场不等于可付费市场</h3>
  <p>判断一个 Creator Economy 机会时，不能只看大盘规模。</p>
  <div class="card-field">
    <span class="card-field-label">证据</span>
    <p>原文第 6 段说: “大盘很大，但普通创作者不富裕”。</p>
  </div>
</article>
```

## `.compare-table` — comparison table

When it appears: when Pass 2 emits `visualizations[*].type: "compare"`.

Data source: Pass 2 `visualizations[*].spec.dimensions` and `spec.options`.

```html
<figure class="compare-figure">
  <table class="compare-table">
    <thead>
      <tr><th>维度</th><th>纯自助 SaaS</th><th>产品化服务 + 轻 SaaS</th></tr>
    </thead>
    <tbody>
      <tr><td>第一年难度</td><td>高</td><td>中低到中</td></tr>
      <tr><td>适合程度</td><td>低</td><td>高</td></tr>
    </tbody>
  </table>
  <figcaption class="diagram-caption">结构可视化 · 对比表</figcaption>
</figure>
```

## `.diagram` / `.flow-diagram` — process diagram

When it appears: when Pass 2 emits `visualizations[*].type: "diagram"`.

Data source: Pass 2 `visualizations[*].spec.steps`.

```html
<figure class="diagram flow-diagram">
  <div class="flow">
    <div class="flow-step">高客单服务切入</div>
    <div class="flow-arrow" aria-hidden="true">→</div>
    <div class="flow-step">识别重复流程</div>
    <div class="flow-arrow" aria-hidden="true">→</div>
    <div class="flow-step">沉淀轻 SaaS</div>
  </div>
  <figcaption class="diagram-caption">结构可视化 · 流程图</figcaption>
</figure>
```

## `.quadrant` — 2x2 quadrant

When it appears: when Pass 2 emits `visualizations[*].type: "quadrant"`.

Data source: Pass 2 `visualizations[*].spec.x_label`, `y_label`, and `cells`.

```html
<figure class="quad-figure">
  <div class="quadrant">
    <div class="cell">
      <div class="q-title">高高 · 优先切入</div>
      <div class="q-body">已商业化的专家、课程、咨询型创作者。</div>
    </div>
  </div>
  <figcaption class="diagram-caption">结构可视化 · 四象限 · 付费能力 × 增长痛感</figcaption>
</figure>
```

## `.timeline` — time progression

When it appears: when Pass 2 emits `visualizations[*].type: "timeline"`.

Data source: Pass 2 `visualizations[*].spec.items`.

```html
<div class="timeline">
  <div class="item">
    <div class="t-date">0-30 天</div>
    <div class="t-content">找 3-5 个有收入的创作者做付费诊断。</div>
  </div>
</div>
<div class="diagram-caption">结构可视化 · 时间线</div>
```

## `.chapter-divider` — separator

When it appears: between rendered chapters, and inside paragraphs that preserve Markdown `---` divider lines.

Data source: renderer chapter loop, or Pass 1 paragraph text containing a standalone `---`.

```html
<hr class="chapter-divider">
```

## Markdown-native blocks

When Pass 1 marks a paragraph as `quote`, `code`, `heading`, or `list`, `render.py` maps it to the matching HTML:

```html
<blockquote>引用内容</blockquote>
<pre><code>print("hello")</code></pre>
<h3 id="ch-02-p12">小标题</h3>
<ul><li>列表项</li></ul>
```

Markdown tables in a `body` paragraph are rendered by `markdown-it-py`; visual comparison tables should still use Pass 2 `type: "compare"` so they get `.compare-table`.
