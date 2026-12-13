---
name: total-pipe-deck
description: 从论文 PDF 或已有研究规划生成可编辑研究汇报 PPTX；保留 PaperWorkflow 证据、Story 与标准化内容，先做能力无关的页面设计，再执行整套视觉设计，最后由 Deck Compiler 和 OfficeCLI 编译、验收。
---

# Total-pipe 研究汇报流水线

从题目或问题创作时，走 [total-pipe-agent 题目入口](../../docs/agent-adapter.md#从题目开始)。以下科研流程用于论文输入。

```text
PDF → PaperWorkflow → Story Planner → [DesignIntentPlanner] → pwf2rpa → RPA
    → page_design（Story 引用 / 绘图 / 排布 / 走读）→ canonical Deck IR
    → Scientific Visual Planner（design 阶段，默认必做）
    → 合入设计的 Deck IR → packer / compiler → OfficeCLI → candidate.pptx + QA
    → 用户要求正式 final 时：PowerPoint 原生验收 → 审核 → promote
```

从已有产物继续相应阶段，不重复 OCR 或重写已经通过的科学故事。科研内容只有一个真源：
Canonical Deck IR；`derived/` 中的计划、资源清单和 QA expectation 都是只读派生物。
用户本轮或此前已给出的模型、语言和汇报要求继续有效。

## 0. 先看能力，再动手

本文大部分篇幅在讲门禁与协议，容易让人只记住“不能违反什么”。这里先给出**这套流水线能做出哪些页面**，
以及每项能力的适用条件与代价。写 IR 之前先过一遍，再决定这一页长什么样。

| 能力 | 什么讲解需要它 | 代价 / 限制 |
|---|---|---|
| **Story 节点形态 `form`**（`sequence`/`compare`/`branch`/`relation`/`evidence`） | 在 Story 阶段就把“这一步要讲成什么形态”说出来，并写出结构 | 它决定 RPA 的布局类别；不写就退回按问句措辞猜，通常落到纯文字池 |
| **讲解契约 `explain`**（`quantity`/`parallel_items`/`grouped_panels`/`comparison`/`ordered_steps`/`relation`/`curve`/`image_evidence`） | 把“读者必须看见什么”写成逐条义务，覆盖列表、嵌套、曲线、公式等 `form` 表达不了的结构 | 不选组件；required 缺原生载体是 REVIEW；覆盖账本写 `derived/explanation_coverage.json` |
| 12 种平面 archetype（`cover-hero`/`figure-parameters`/`hero-dual-evidence`/`dual-demonstration`/`metric-comparison`/`three-conclusions`/`three-limitations`/`equation-derivation`/`evidence-hypothesis`/`process-flow`/`native-graphic`/`composite-research`） | 一图一文、双图对比、三结论、纯推导 | 容量固定，长正文触发 REVIEW |
| `layout_tree`：columns(≤4) / stack / panel / image_grid(≤12 图) | 图文分层、多块并排、表格配注 | 正文区约 1168×450 px；轻微超限（≤24 px 或 6%）自动触发弹性间距收紧 `ELASTIC_MICRO_FIT`，硬超限在 `layout_feedback.json` 输出逐节点 `subtree_breakdown` |
| 原生数据图 `charts`（`line`/`bar`/`hbar`/`scatter`） | 实测趋势、横向消融排名、阈值对照 | 支持字符串类别 `x.categories`、参考线 `reference_lines`、区间色带 `shaded_zones`、双行图例与碰撞避障标注 |
| 原图无损裁切与高亮框 `figure_crop` / `figure_refs.highlights` | 多子图拼版拆解与关键局部框选 | `advance.figure_crop` 生成经 `verified_source` 校验的无损裁图；`highlights` 叠加 `[0..1]` 归一化原生描边与标签 |
| 原生列表 `native_bullet_list` / `native_numbered_list` | 单段可加图标，独立要点可并列，步骤可编号 | 1–6 条、宽 ≥240 px、与 `inline_math` 分块 |
| 行内公式 `inline_math` | 标题/正文/表格格里的量（`$10^{6}$`、`$\Phi_{\mathrm{bn}}$`、`$\tau_{\mathrm{RC}}$`） | 走 Cambria Math；部分宏不支持（如 `\parallel`）；须 PowerPoint 核对基线 |
| 句内强调 `**…**` / `==…==` | 把承载结论的词、必须在投影上认出的符号抬出来 | 每句至多一处；不跨 `$…$`；原生列表里会被去掉并报 `EMPHASIS_IN_LIST`；加粗按真实粗体测宽，会占版面 |
| 页脚家具 `page_numbers` / `footer` | 长报告要能按页码引用、要有署名 | 仅设计页生效；一行 ≤120 字符；evidence id 仍留在备注 |
| panel chip 标题 `frame.title_band` | 一页分 2–3 组时，让组标签自己说话 | `chip` 必须配 `title_fill`；标题过宽自动退回整行色带 |
| 图注出处 `figure_refs.source_label` | 论文图注要能看出处 | ≤80 字符；弱化前缀，参与图注测量 |
| 目录页 `presentation.agenda` + `slide.presentation.section` | 长报告要目录和章节 | 需要 ≥2 个章节与 `academic_design`；目录页由编译器插入并重算页码 |
| 设计层设备（IR 阶段选用） | 强调、标签组、图注出处、结论框、目录 | 每项都有退化路径；设计阶段写视觉意图与可选 `marks`，由 IR 翻译成 `**…**`、panel、`source_label` 等；旧的 `page_design.devices` 仍兼容 |
| 独立公式 `formula` | 展示式推导 | 过高会挤压正文 |
| 原生表格 | 多材料/多条件对照 | ≤4 表/页、≤32 行 × 12 列、字号 ≥18 pt |
| `process` | 3–4 步线性流程；`compact` 可放 3–8 步 | 节点数硬限制；支持 `direction=vertical`、横向 `layout=staggered` 和全方形 `layout=compact`，节点可 `tone=emphasis`；纵向 4 步需短标题，compact 字号 24 css px 且 `body` 尽量省略；`body` 可选，只有流程名时更紧凑 |
| `dag` | 分支、并行、汇合 | 同层节点高度必须塞进图形区，正文压到一两行才过 |
| `path`（含 `C`/`Q` 贝塞尔） | 示意曲线、能带/势垒示意、自定义几何 | label 必须落在 `view_box` 内且够大；须标“示意图” |
| `mechanism`/`architecture`/`funnel`/`composite` | 机制关系、层叠结构、筛选漏斗 | 关系必须显式声明，不推断 |
| `takeaway_frame` / `takeaway_marker` | 结论强调 | 只有 4 种组合：底色框 / 空心描边 / 符号引导 / 纯文本；形状不可选 |
| 设计开关：`density`/`figure_treatment`/`decoration_policy`/`header_variant`/`type_scale`/`variant`/`list_gap` | 整套基调 | 只有这些开关，没有更多版式流派；`type_scale="statement"` 把 `metric` 提到 88 px，用于整页只有一个数字的页 |

### 0.1 三条设计决策

写 IR 前先答，答案写进工作记录（与 Story provenance 一样可追溯）：

1. **能力**：逐页问四件事——这页的论证里有没有可测量的数学量？有没有 ≥2 条并列、顺序可换的内容？
   有没有 ≥2 张证据要并排或图文要分层？有没有明确的流程、分支汇合或需要示意的曲线？
   命中才用对应能力；**都不命中就保持平面页，并写一句为什么不用**。
   判据是“这一页的讲解需要什么”，不是“这套 deck 还没用过什么”；为用上某能力而拆散一条连续论证，
   与默认不用同样算错。
   这四个问题在 Story 阶段就要有答案：写进节点的 `explain`（首选）或 `form` 与对应结构字段
   （见「Story」节）。只在 IR 阶段想，能力就只能拿来装饰已经定型的文字页。
2. **基调**：整套定一次三个颜色与一个 accent 理由（见 §5）。accent 说不出理由就是默认值，应重新选。
3. **层级**：一套 deck 通常 2–3 层——常规内容页、证据密集页、收束页。同层用同一处理，跨层允许不同。
   “统一”指系统一致，不是每页一模一样。

### 0.2 反模式

- 每页同一个框、同一种卡片、同一个强调位置
- 抄上一套 deck 的 theme、配色或 takeaway 处理
- 一页两个主角（图 + 大表 + 长文同时抢注意力）
- 正文塞满、留白全堆在底部
- 为用能力而拆散一条连续论证

## 工作目录与入口

先定位实际仓库，不猜测安装缓存路径。本文路径相对仓库：

- Deck Compiler 命令在 `Total-pipe/` 运行；低层服务在 `Total-pipe/.mcp.advanced.json`。
- 默认 `Total-pipe/.mcp.json` 为四工具 Agent 接入层；轻量入口见 `Total-pipe/skills/total-pipe-agent/SKILL.md`，本文是按需读取的完整规范。
- pwf2rpa 命令在 `Total-pipe/pwf2rpa/` 运行。
- RPA 命令在仓库根目录运行，入口为 `research-ppt-assistant/server/cli.mjs`。
- MCP 的 `ir`、`out`、`proposal` 等路径必须为绝对路径；CLI 可用相对路径。
- MCP 服务若尚未加载当前代码或新 schema，使用同一仓库的 CLI；运行中的旧服务需重载才能读取更新。

使用当前可用的 Python/Node/OfficeCLI；默认布局提供方是 `packer`，也可用 `compiler` 或
`module:factory`。旧 `v26` 扩散模型已移除，不再用 `--layout-provider v26`。

## 1. 证据：MinerU CLI 直接 OCR + PaperWorkflow

PDF 输入在进入 `queries` 前先执行独立 `ocr` 阶段，由 `Total-pipe/agent/mineru_cli.py` 直接调用官方 MinerU CLI（`mineru-open-api extract`，按 PDF SHA-256 缓存并自动解析 Windows `.CMD`，无需 `loguru`/`pyyaml` 依赖），将 `ocr_markdown_path` 与章节大纲 `outline` 直接交给 `queries` 阶段；随后 `evidence` 阶段把已 OCR 的 Markdown 传给 PaperWorkflow 构建证据包，不重复 OCR。

先根据论文主题和汇报问题写检索 `queries`。有定制 queries 时省略
`include_default_queries` 即仅使用定制问题；要混用通用问题才传 `true`。
生成并读取 schema v4 的 `workflow.json`、`document.manifest.json`、`evidence.md`；
下游优先引用 `EV####`。

主文提到补充材料而文件名无法自动配对时，显式传实际 `supplementary_paths`。
文件存在只证明取得来源：先让补充材料 OCR/Markdown 内容进入分析输入，再设
`supplementary_content_included=true`。分别检查 `quality_audit` 和
`synthesis_readiness` 的六项门禁；文本捕获成功不能代替科学综合就绪。
`review/blocked` 的原因必须保留，不能用摘要消除。

## 2. 科学故事：Story Planner

尚未获得用户的模型选择时，先请用户选择可用的高能力模型与至少 `high` 的 reasoning。
模型已在本会话选定则沿用。Story 由该模型的独立 subagent 生成，主 Agent 不代写科学故事。
这项用户选择与 subagent provenance 是 pwf2rpa 的硬门禁。

先调用 `pwf2rpa_story_prompt`，原样传 `model`、`reasoning_effort`、
`selected_by_user=true`；子代理读取输出文件的完整 `instructions/evidence_store/output_shape`。
未传 `out_path` 时输出在 workflow 旁。
已生成论文候选稿时，局部修改结论可从原任务的 `replan_from="story"` 开始。
按[局部修订协议](../../docs/agent-adapter.md#按结论局部修订)处理 `next_action.incremental`，
核对所有复用页和限定条件，继续执行原有委派及审读。

选图时可先读 `figure_context.caption_excerpt`，
再按 `caption_line`、`mention_lines` 回查包内 `paper.md` 并查看原图。图号匹配只用于定位。
`story_prompt.json` 与四工具信封中的 `evidence_lookup` 自带统一证据检索入口：
Story Planner / `scientific_review` / `page_design` 可随时用 `totalpipe_advance(job_id, evidence_query={mode:"search"|"outline"|"read_lines", ...})`
或 CLI `evidence_lookup.command_prefix` 检索 `evidence_registry`（返回精确 `EV####`）、完整论文 Markdown（含公式、数值/图号引用、中英科研同义词扩展，并标记未入库段落）与配对补充材料，不改任务状态、不占修订预算。CLI 回退：

```bash
python -m pwf2rpa <workflow.json> --make-story-prompt <story_prompt.json> \
  --story-model <用户选择> --story-reasoning <用户选择的强度> --model-selected-by-user
```

提示包生成器不调用模型。按论证需要安排 4–10 个节点，不凑页数：

```json
{"title":"实验条件","question":"实验条件是什么？","answer":"...","evidence":["EV0001"],"next":"..."}
```

`question/answer/evidence` 必填，`next` 仅最后节点可省略。`title` 必填，是给听众看的
陈述句或名词短语，不以 `?` / `？` 结尾；`question` 只用于内部推理，不能直接当标题。
**RPA 槽位不是 Story 的写作上限**：默认四工具只调用 RPA 内容规范化，完整 brief 由独立页面设计安排，
IR 按批准的观众表达实现；科学记录完整归档，关键证据和限定不能藏入 notes；不靠缩写术语或删科学含义通过。
标题不要为了形式硬拼“主题：结论”。摘要不足以保留科学细节时加
`key_points` 字符串数组，条数由内容决定。`ending.limitation` 仅记录论文边界，
输入是否取得、SI 是否审阅等放工作记录。
新提示要求content_contract.version=2.0：units记录独立可限定断言、精确EV与epistemic身份；narrative_map组织叙事。
required主张可见，with_claim只绑定直接required单元，禁止条件级联。Story后先由主Agent实际scientific_review审读原文/SI及遗漏，再进入RPA/页面设计。
完整字段、分类边界、审读与迁移规则见[科学记录与观众表达契约](../../docs/content-projection.md)。

节点可带 `form` 声明这一步的讲解形态，并写出对应结构：

| form | 用于 | 必带字段 |
|---|---|---|
| `sequence` | 有序步骤或因果链 | `process_steps`（2–5 条，每条一句） |
| `compare` | ≥2 个对象在同一组指标上并排 | `comparison_dimensions`（2 条以上） |
| `branch` | 多个候选说法各自被检验后收敛 | 候选写进 `key_points` |
| `relation` | 答案是一个可测量的关系或公式 | 公式用 `$…$` 写在 answer 或 key_points |
| `evidence` | 答案要读一张实测图 | — |

`process_steps` / `comparison_dimensions` / `timeline_events` 会原样进入 slide brief 同名字段，
RPA 据此派生 `process_step_count` 等计数；这些计数是布局检索的**硬约束**，
空着就检索不到带流程或表格区域的布局。`sequence` 落到 `workflow` 类别、`compare` 落到 `table`、
`branch` 落到 `discussion`；`relation`/`evidence` 指向需要图片资产的类别，本阶段不保证有图，
因此只记进 `metadata.story_form`，类别仍按问句措辞回退。不声明 `form` 时行为与旧版一致。

更推荐写 `explain`：它不选组件，只声明“读者必须看见什么”。`must_show` 的词表是
`quantity`（必须精确读出的量或公式）、`parallel_items`（2–6 条并列、顺序可换）、
`grouped_panels`（2–4 组层级/分组）、`comparison`（≥2 对象 × ≥2 维度）、
`ordered_steps`（2–8 步固定顺序；超过 5 步不写 `form`，用 compact process）、`relation`（显式节点与有向边）、
`curve`（示意曲线，`content.schematic=true`）、`image_evidence`（必须读一张实测图）。
每条必须绑定本 node 的 `evidence`；`source_quote` 可选，但必须是引用证据中的原文片段。
一页最多一个 `primary`；没有结构需求时写 `must_show: []` 和 `prose_ok_reason`。
写了 `explain` 可省略 `form`：required 的 `ordered_steps` / `comparison` 会推导 RPA 计数；
两者都写时仍按上面的 `form` 规则进入类别池。注意 `form=relation` 是旧的“公式/可测关系”，
`explain.kind=relation` 指节点与有向边，两者不是同一件事。

```json
{"title":"...","question":"...","answer":"...","evidence":["EV0002"],"next":"...",
 "explain":{"reader_task":"distinguish",
   "must_show":[{"id":"ob-1","kind":"parallel_items","required":true,"primary":true,
     "content":{"items":["对照 A","对照 B","对照 C"]},"evidence":["EV0002"]}]}}
```

`explain` 会进入 `metadata.story_explain`，并在 IR 阶段变成 `semantic.explanation`；
编译器检查每个 required 义务是否真的有原生载体，写出 `derived/explanation_coverage.json`。
它不替代容量门禁：放不下仍回上游重规划，不静默丢义务。

顶层记录真实 provenance：

```json
{"planner":{"mode":"subagent","model":"<用户选择>","reasoning_effort":"high","selected_by_user":true}}
```

校验不通过时把原证据和错误退回同一子代理修订。标题和正文保留完整、正确的科学术语、
化学态、单位和限定词，不为容量自造缩写或截断术语。

### 可选的 DesignIntentPlanner

只有恰好四条要点具有明确步骤关系时，单独声明上游科研流程语义：

```json
{"slides":[{"story_node_index":2,"relation":"process","orientation":"vertical","emphasis":4}]}
```

索引从 1 开始，emphasis 可省略。此步骤不改 Story、不写坐标；没有明确关系时省略。
它不替代第 5 节的全 Deck 视觉设计。

## 3. pwf2rpa 与 RPA

```bash
python -m pwf2rpa <workflow.json> --story <story_plan.json> \
  --story-model <用户选择> --story-reasoning <用户选择的强度> \
  --model-selected-by-user --strict --out <rpa_input.json>
```

有设计意图才同时加 `--design-intent <design_intent.json>`。MCP 的对应字段为
`story_path/design_intent_path`；设计意图不能脱离 Story 单独传。

在仓库根目录运行：

```bash
node research-ppt-assistant/server/cli.mjs normalize-content \
  --file <rpa_input.json> --detail-level full > <normalized_content.json>
```

默认四工具只执行上面的内容规范化，接着要求独立 page_design；不先运行模板计划再重新设计。
normalize 要求 `status=valid`。最终 IR 继续做内容、证据与已通过设计的实现检查。
以下仅为显式使用低层 RPA 模板规划的路径；plan_input 必须含完整输入及 presentation_type 等业务字段：

```bash
node research-ppt-assistant/server/cli.mjs plan --file <plan_input.json> \
  --detail-level full > <deck_plan.json>
node research-ppt-assistant/server/cli.mjs validate-deck \
  --file <validation_input.json> --detail-level compact
```

要求 normalize `status=valid`；规划 `pipeline_status=plan_complete`、
`status=success/adapted` 且 `unplanned_slide_briefs` 为空；validate `status=valid`。
逐项检查 adaptation，不接受正文或要点被 truncate。验证输入必须带本轮 slides 与原始完整
`normalized_content.json` 作为 `content_model`；`KEY_POINTS_LOST/SOURCE_TEXT_NOT_BOUND`
要恢复原文，不能删改 content_model 消除错误。MCP 摘要、slot 短文本和设计消息不能替代源 Brief。

该低层模板路径中 RPA 负责 Layout/Slot/容量与 `layout_contract`，不输出最终页面 bbox。
硬流程组须保留四条原文、顺序及 Slot Binding，`VISUAL_INTENT_NOT_BOUND/GROUP_SPLIT`
需要重规划，不能自动拆散。总结页保留 summary 类别；不要为通过容量改成错误类别。
`max_chars` 只是粗筛，`SLOT_WRAP_RISK` 也不能代替实际渲染。

### 3.1 页面设计阶段（page_design，支持边设计边单页 IR 实测）

RPA 之后交给独立子代理，完整读取 `page_design_task.md`、`page_design_prompt.json` 和 schema_path。
Story 是科学记录权威；页面设计负责忠实改写观众文案与视觉讲解，不重做科学论证或改变含义。
页面设计提示中的 `example_lookup` 自带 `recommended` 和完整 `catalog`，先用 `example_lookup.command_prefix` 执行 `search "<讲解关系>" --limit 3` 与 `show <id>` 打开至少 1–2 份匹配示例，参考其多区构图、空间占比（目标覆盖正文带约 45%–75%，避免保守单列大留白）、视觉关系与读图顺序，并用当前论文证据设计文案和图示。

**设计门禁与边设计边调试**：
- 硬门禁拒绝空泛说明（`DESIGN_TOO_VAGUE`）、标题与结论重复（`DESIGN_TITLE_TAKEAWAY_DUPLICATE`）、正文块超载（`DESIGN_BODY_OVERLOADED`：超过 6 块或非公式正文过长）以及带图页缺少图注/标签读数（`DESIGN_FIGURE_READOUT_MISSING`）；`page_review` 同时附带 `design_audit`（整套视觉多样性与纯文字页风险审计）。
- **设计 + 单页 IR 实时联调（co-design）**：不必等整套设计写完才发现排不下。在 `page_design` / `page_review` 阶段即可直接把复杂页草稿写到 `work/pages/<id>.json`，调用 `totalpipe_advance(job_id, preview={artifact_path, slide_ids:[id], mode:"layout"|"render"})` 或 `preflight=true` 实测几何、骨架留白与预览 PNG（`design_draft_mode=true`，不改任务状态、不占修订预算）。草稿文件会保留到 `deck_ir` 阶段并在 `page_authoring.pages[].draft_exists` 标记复用。
- 各阶段修订预算已提高（`queries/story`: 5，`scientific_review/page_review`: 4，`page_design/page_scene/deck_ir`: 6，`visual_design`: 5，单页 IR 失败预算 6，局部修复预算 5）。

让正文块的视觉处理表达真实关系，并在 `design` 中写明对应文案、分组与阅读顺序。
可用圆角小标题命名一组正文，用箭头符号引导并列要点，用编号或相连的带文字节点表达步骤。
对照流程可用共同标题、两条有名称的路线及分隔线，步骤之间用带动作短语的箭头。
文案审批覆盖可见的组标题、路线名和动作词，IR 作者据此使用原生可编辑对象。

新任务`schema_version=1.3`使用display_copy/content_map；content_refs保持科学单元唯一所有权，reuse_refs明确再次展示，figure_sources记录真实图号。
required 内容保持可见，with_claim 条件在主张出现的每页可见。主 Agent 随后实际执行 page_review，
绑定当前 Story/设计哈希逐页检查忠实性、限定范围与观众文案；不能自动签收或复用设计者自评。
IR 通过 copy_ref 实现批准文字，程序归档完整记录并绑定 content_projection。文案或去向需改时回退设计并重审。
数据与完整 Schema 见[内容契约](../../docs/content-projection.md)。

若任务显式选择 `page_mode=page_scene`，审读后按 [PageScene](../../docs/page-scene.md) 提交场景。
按页面的信息关系使用 `optional_design_menu` 中的可选积木，例如双维证据矩阵、并列图证、
全图到局部、逐阶段工艺和条件分支。图解与原生要点按实测折行确定高度，正文与列表保持至少 16 pt。
先参考 `page_scene_prompt.json` 中的 `page_catalog[].example_suggestions` 与 `example_lookup.catalog`（`show <id>`），避免仅用保守单列或过简 recipe 造成大片留白（正文带目标覆盖率 45%–75%，`PAGE_SCENE_SPARSE_LAYOUT` 会标注最大空白区）。
包括 recipe 展开结果在内，所有可见文案须逐项匹配本页批准文本；新增标签、图注、公式或图表文字先回退
设计重审。可直接提交 `work/page_scene.json`；相对图片路径以提交文件目录为基准，工具保存规范化绑定和
绝对路径，并跟踪图片变化。预览 PNG 并核对留白与空间占比后再接受，候选与原生验收按该路径的协议执行。

恢复的 `schema_version=1.1` 每页只必填 `id`、`content_refs`（如 `S2.answer`）与 `design`。
设计可用自由文本或自定对象，具体说明选哪张原图、画什么元素与关系、怎样排布、讲者如何指着图讲。
不强制 claim/items/anchor 理由/rationale，也不限制所有页用同一字段或构图。
`figures` 列出实际看过的精确资产 id；`title`、`marks` 可选。保留原图比例、来源及示意标记，不猜数据。

正文与证据自动继承 Story；每个 answer/key_point/ending 仍恰好分配一页，空引用仅用于开场等组织页。
setting 简述请求中的 audience/occasion/reading；论文页数按显式目标（1–40）检查。
IR 完整接收自定设计说明，从能力中选择实现方式，保留页序、内容分配、选图、可见讲解义务与视觉关系。
放不下回报容量并回退设计，不删科学内容或缩字号。
旧1.0/1.1设计与段落契约1.0/页面设计1.2继续兼容；不把旧任务自动改写为新语义。有 content_contract 的 Story 不能降级绕过新检查。

#### 设计层设备（由 IR 阶段落地）

设计阶段不再点名设备；`page_design.devices` 是旧字段，仍可写，也仍会被校验。IR 阶段可用的设备是：
`emphasis`（`**…**`）、`highlight`（`==…==`）、`panel-group`（2–3 个标签）、`caption-source`（图注出处）、
`takeaway-frame`（结论框）；篇级 `sections`、`agenda`、`footer`、`page-numbers`。每项都有退化路径，
不会把构建打红；完整清单与退化表见 [设计层设备清单](../../docs/art-direction.md)。
- **谁写**：机械类设备由编译器写进 IR（标记、出处、结论框、章节、目录、页脚、页码），作者漏写也不会丢；
  结构设备 `panel-group` 由 IR 自己搭 panel 并加 `frame.title_fill` + `title_band:"chip"`，缺了报
  `DESIGN_REALIZATION_FAILED`。
- **校验边界**：设备校验只看形状，不看它会占多少版面；内容不变式（Story 一次、数字来自 evidence）
  照旧。
- 视觉语言用 `presentation.visual_style` 选包：`academic`（默认，直角细线无填充）、`commercial`
  （浅色圆角卡片）、`print`（纯黑细线）。见 [视觉风格包](../../docs/visual-style.md)。

## 4. Canonical Deck IR：正文、图片、图形和公式

编写单页或整套 Deck IR 前，直接查阅 [Deck IR 全功能实现与代码语法手册](../../docs/deck-ir-syntax-reference.md)（提示包 `syntax_reference_path` 自动指向该文档，**无需翻阅编译器源码**），同时**仍须通过 `example_lookup.command_prefix` 检索并查看示例库**借鉴成熟构图与空间占比。

按 §0 的四问逐页选能力：命中才读下面小节对应的协议；都不命中就保持平面页，并写明为什么不用。
写 IR 前先决定页面结构：**`composite-research` + `layout_tree` 从一开始就是一等选项**，不要等
容量失败才想起它。页面有 3 个以上内容对象、原生图与文字同页、或需要 panels/columns 时，直接写树；
树测量后仍溢出再拆页，不先删内容。
通过四工具提交 IR 前先用 `advance(preflight=true, artifact_kind="deck_ir", artifact_path=...)` 检查全部
验收问题和可测量几何；预检不改任务、不占修订次数。按全部 issues 修订，再正式提交；完整 Design 与最终 QA 仍必做。
若存在 `page_authoring`，按 `page_authoring.parallel_authoring` 分批执行：**IR 阶段最多只允许并发分出 2 个子代理**（`max_subagents = 2`，严格按 `batches` 中的 1–2 个分组切分，禁止一页一个代理）；若某页 `draft_exists=true`，优先复用并按审定文案校准 `work/pages/<id>.json` 中设计阶段已实测的草稿。逐页提交 `deck_ir_page`，只修失败页；程序绑定省略的引用、原文讲稿和素材，测量后缓存通过页，齐全再整套复验。设计阶段明确允许有来源边界的自绘图。
逐页动作带 `preview_plan` 时，草稿写好后执行 `first_call`，复核骨架和单件报告后，再按
`next_action.preview_follow_up.next_call` 生成 PNG 并实际查看。其他页可用 `advance(preview={artifact_path,slide_ids})` 按需渲染。
未变页按内容/资源指纹复用；预览不接受产物、不占修订、不改 candidate/正式 QA。它使用 officecli-html，
不能证明 PowerPoint 原生显示，不能签收 REVIEW；完整 Design、构建及原生验收仍必做。完整协议见接入层用法的“IR 选页渲染与看图修订”。

按 `Total-pipe/schemas/deck-ir.schema.json` 与 `deck_compiler/catalog.py` 映射：

- `semantic`：标题、purpose、takeaway、证据、边界与讲稿；1.2 另由程序绑定 content_projection，区分科学归档与投屏表达。
- `semantic.explanation`：把 brief 的 `metadata.story_explain` 原样带过来，逐个义务写
  `id / kind / required / content / evidence_refs`，并把 `carrier` 设为实际使用的原生对象。
  不能静默丢 required 义务；确实不做时写 `status=waived` 或 `unsupported` 和 `note`。
  若 brief 有 `metadata.story_compact_process`（超过 5 步），不要沿用 RPA 的 3 槽占位页；
  写一张 `type=process`、`layout=compact` 的图，按 items 顺序放 3–8 个方形 `rect` 节点。
  Agent 接入层会核对这项 metadata 与 IR 的 compact process；缺失时返回 `CONTENT_LOSS`，不能静默降级。
- `composition`：稳定 archetype、完整 blocks、原图 figure_refs、显式原生 graphics。
- `presentation`：整套 frame、文字策略与设计决策，不复制第二份科学内容。

映射时可先显式设顶层 `presentation.text_capacity_policy="preserve-terms"`，
让完整长标题和正文在进入设计提示包前也能保留，不等到样式合入后再处理字符预算。

1.2 的标题来自批准的 display_copy；旧协议标题优先取 `metadata.story_title`，不使用 RPA 临时压缩的短标题。
`semantic.title` 用陈述句或名词短语，保留科学含义，不以 `?` / `？` 结尾；不要把 Story 的
`question` 直接复制成标题。
逐条核对源 `key_points` 和正文的科学记录归档，以及本页要求可见的载体；1.2 不要求照抄原句。
必要的展示内容仍须可见，不能全部藏到 notes。旧协议段落边界保持换行，按需复制
`design_ir.text_flow.mode` 到 block 的 `text_flow`；不要为了触发列表样式改写科研内容。
证据编号和运行记录进入备注，不放到面向听众的标题、结论或 caveat。

整套 `presentation.variant` 统一（`default/spacious`）；`takeaway` 的处理按 §0.1 的层级区分，
不是每页同一个框。有硬流程 layout_contract 时，映射实际 block ID：

```json
{"relation":"process","members":["b1","b2","b3","b4"],"orientation":"vertical","preserve_order":true,"emphasis":"b4"}
```

该对象放 `composition.visual_intent`；只支持四个无独立 label 的 block，有一张原图用
`figure-parameters`、无图用 `process-flow`。不得与 graphics 或视觉重排混用。

### 补充内容（`supplement`，默认关闭）

`totalpipe_start` 的 `supplement` 取 `off|inline|pages|both`，默认 `off`。只有显式开启时，
才可以在论文内容之外加“为了讲好”的补充材料；它永远不是论文事实。

- 页内补充：block 加 `"basis":"supplement"` 和
  `"supplement":{"kind":"background|analogy|example|derivation|diagram|comparison","source":"可选一行来源","constructed":false}`；
  不写 `evidence_refs`。论文块保持 `basis=paper` + EV，同页按块分开。
- 独立补充页：`semantic.evidence_refs: []`，全部 block 为 supplement；页数不限。
  补充页数超过论文页数只产生 `SUPPLEMENT_RATIO_HIGH` INFO，不阻塞。
- 构造示例必须有可见“示意/构造/简化/示例”标注；只有 supplement 块的页面不能使用论文图。
- 补充内容可以是原生图：`composition.graphics` 的 process/DAG/mechanism/architecture/funnel/path/composite。
  Agent 还接受 `composition.diagram` 的 3–8 节点链式简写，自动展开为一个原生 process 图；
  复杂关系仍写完整 graphics。图不是论文图，不冒充 Evidence。
- 补充块不能写入论文数值/单位、论文图或 EV 长原文；Agent 会报 `SUPPLEMENT_PAPER_LEAK`。
- `supplement=inline` 只允许页内块；`pages/both` 才允许独立页。补充页可声明
  `semantic.explanation`，但义务写 `"basis":"supplement"`、不写 `evidence_refs`；paper 义务仍是
  `basis=paper` + EV。补充义务的载体/可见性仍按讲解契约检查。
- 结构检查在 `deck_compiler/provenance.py`，Agent 开关与泄漏检查在 `agent/adapters.py` /
  `agent/supplement.py`。字段与 QA 码见 `Total-pipe/docs/deck-compiler-v2.md` 的 Supplement content。

### 原生列表与单段标记

按页面设计使用单段标记、并列要点或顺序编号。正文用原文换行划分条目。用
`text_flow=native_bullet_list` 为单段或并列要点加符号，`bullet_icon` 可指定一个图标。
有先后关系的步骤用 `text_flow=native_numbered_list`，用 `list_start` 承接编号。
每条独立正文保留自身 block、文案引用和来源。先看逐页 `example_lookup.suggestions` 推荐的索引元数据。
需要细化时执行 `search "<关键词>" --limit 2`，再用 `show <id>` 查看一份 [脚本示例](../../examples/library/README.md)。
读 `Total-pipe/docs/native-lists.md`：顶层 presentation.bullet_style/bullet_color 设默认，block 同名字段覆盖。
单页 presentation.takeaway_marker={style:large_diamond,color:#000000} 为完整 takeaway 加一个独立标记；
可与 takeaway 行内公式共存，符号颜色不改正文颜色。preserve-terms 不移除项目符号，
垂直超容量保留原文与 REVIEW。新显式列表宽度至少 240 px，旧 `distributed_arrow_list` 仍需 520 px。
高度按完整内容实测；
空间不足时回到布局规划或拆页。
不要为套入列表缩短术语，也不要把失败列表改成普通文本掩盖问题。
标记可选；plain 关闭正文列表，不配置 takeaway_marker 则无前导标记。优先选 large_square、
large_diamond、arrowhead 等饱满原生字形，不设置项目符号百分比 / 点数缩放；符号颜色独立配置。

页面设计要求说明与图片、图形或独立公式紧邻时，在布局树用 `caption_for.position` 或
`text_for.position` 指定上、下、左、右。只给目标建叶节点，说明块由编译器绑定。
需要判断空间时先看布局骨架，再查看公式、图注、编号和图标的实际渲染。

### 原生图形

使用 `composition.graphics`，不写页面坐标、不从普通正文推断关系。按实际类型读取：

- 流程、DAG、分支/汇合及图文混排：`Total-pipe/docs/native-graphics.md`。
- mechanism、architecture、funnel、path、composite：`Total-pipe/docs/native-components.md`。

机制边须明确关系及 `evidence/hypothesis` 依据；证据引用绑定本页，假设保留虚线与标签。
图形与原图、完整正文/图注共存，生成图不能代替论文证据；`SCHEMATIC_REVIEW` 始终保留。
图像来源按实际区分：论文图用 `origin: paper` 和完整 `source_figure`；管线绘制的图用 `origin: generated`、`generator`
及“示意图”图注；从用户提供的幻灯片或图片裁切时用 `origin: reference` 和非空白的 `reference_source`，
不填写 `source_figure`、不强制加示意图图注；仍检查裁图来源、最小可读尺寸和 `REFERENCE_IMAGE_REVIEW`。
Path 仅接受局部 view_box 与绝对 M/L/C/Q/Z，输出原生 custGeom；不是 SVG 导入或页面坐标接口。

### 可选的复合内容区域

复杂混排需要子布局时，读 `Total-pipe/docs/composite-layouts.md`，先查询 totalpipe_capabilities
（CLI：`python -m deck_compiler capabilities`）。再用 RPA search_sublayouts/compose_sublayout 手工选择，
或 plan_sublayout 自动选型；整页规划可传 body_compositions[{slide_id, request}]。
request 提交完整 canonical groups/content_refs 和新查询的消费者能力；不从 compact 摘要恢复内容。
把 composition_patch 合入 canonical slide。缺少能力则沿用旧整页布局，不以 compact slot 文本重写正文。

composition.layout_tree 1.0/1.1/1.2 支持 columns/stack/panel/image_grid，最多 6 层、64 节点。
叶节点引用 block ID、figure_refs 零基索引、graphic ID，1.1 另支持 table ID；每项恰好一次。显式 anchor 的公式与解释
在同一 stack、解释在前。不写页面坐标，不裁剪原图，不缩小图形绕过字号下限。树页仍需要整套
academic_design，不再叠加 visual_plan/visual_intent。structure_planned 不能当成几何通过。

stack 默认 start 贴合内容；要居中或分配余量可显式写 align=center/distribute。
weights 是各项 `[0.1,10]` 的相对值，本身铺满且不与 center/distribute 同用。
PAGE_UNDERFILL 只提示未加权贴顶 stack 超过 15% 的剩余高度，读取 underfill_px 与可行的
suggested_weights；调整结构后重编，或真实审核后接受有意留白，不自动拉伸全部页面。

需要外框、标题色带或结论框时，读 `Total-pipe/docs/framed-containers.md`。在 canonical 映射阶段
为 panel 声明 frame.border（可选 fill/title_fill/title_color/title_align），并将树版本改为 1.2；
未声明 frame 的 panel 仍不绘制背景。单页 presentation.takeaway_frame 为完整结论独立加框，
可与可选 takeaway_marker 和 inline_math 共存。不用绝对坐标叠矩形；描边、内边距与标记槽都消耗容量。
保留完整术语导致边框增长时检查 FRAME_EXPANDED_FOR_TERMS 与碰撞 REVIEW，不据此省略完整 Design 或原生验收。

编译后读 layout_feedback.json 的 slide_id、component、所需/实际尺寸和 suggested_actions，带原始完整
内容回 RPA 调整结构。plan_sublayout 接收当前 ir_sha256 和 compiler_feedback，哈希必须绑定完整 IR，
并传 rejected_sublayout_ids 排除已失败结构。未知/重复 slide_id、过期反馈、无合法候选均需重规划。
最多自主修订三次；同一问题仍存在则保留失败并向用户说明所缺空间，不继续无界循环或删改科学内容。

容量失败时先试 `composite-research` + `layout_tree`：给溢出 block 更大区域，或把 graphic 与文字
分到 stack/columns 的不同区域；再考虑拆页。嵌套不会增加页面总面积，panel 内边距、标题带和 gap
还会占面积，所以不能替代真正的拆页或删减。单块文字仍过长时，按段落/句子拆成多个 block 并保留
全文与顺序，不能按字符硬切。

原生科研表格读 `Total-pipe/docs/native-tables.md`。composition.tables 保存完整 cells，支持多级表头、
row_span/column_span 及 formula/矩阵格；每个逻辑位置必须恰好覆盖一次，不自动补零或推断数据。
paper 表格 evidence_refs 必须绑定本页。每页最多 4 表、每表最多 32 行/12 列；字体下限 18 pt。
纯文字表格超容量按 preserve-terms 保留 REVIEW；含公式表格尺寸不足需加宽或拆页。
始终保留 TABLE_CONTENT_REVIEW 与近似公式测量审核，原生 PPTX/PDF 必须检查合并表头、公式及单位。

### 公式：独立公式与行内下标

展示公式用 `component: "formula"`，`text` 保存 LaTeX 子集。组会页面设计把需要讲解且有证据的式子写作独立 `$...$` 投屏文案，另写符号和条件。Deck IR 作者用 `copy_ref` 放入正文块，绑定阶段将其转成原生公式。PageScene 作者用 `type=formula` 加 `copy_ref`，绑定阶段填入已审读的 LaTeX。
IR 草稿优先用 `advance.preview` 的 `mode="layout"` 检查骨架与单件规格，再看渲染 PNG。独立 CLI 的 `skeleton`、`units` 可用于既有工件诊断，`explain` 可查询具体报错。
正文、标题、结论、图注和表格文字格里的 `V_OUT`、`V_G` 等裸写下标自动进入原生行内公式。复杂数学区域用 `$…$` 或 `\(…\)` 界定。显式方式见 [行内公式](../../docs/inline-math.md)。
查询 native_inline_equation 与 native_equation 能力。RPA content_refs 用 block.inline_math 与 table.has_inline_math 传递显式需求。

混排宽度和高度按逐行片段、基线上下需求测量，不按 LaTeX 命令长度或固定正文行高估算。
公式保持完整单元；过宽改用独立公式或加宽，不缩到字号下限以下。标题/正文按 preserve-terms
保留全文及高度溢出 REVIEW；含行内数学的表格按公式表格执行真实容量门禁。
行内模式不使用 distributed_arrow_list；字面美元符号须转义。保留 INLINE_MATH_MEASUREMENT_REVIEW，
实际核对 PowerPoint 的基线、换行与表格边界。独立公式可直接写 `V_OUT = G V_IN`，复杂公式按 LaTeX 子集书写。JSON 必须转义反斜线：

```json
{"id":"equation","component":"formula","text":"\\sqrt{\\frac{1+e^{-t}}{1+x^{2}}}","anchor":"explanation"}
```

Agent 接入层还接受更短的 `{"id":"equation","latex":"..."}`，校验前补成
`component:"formula"` + `text`；正文、标题或 takeaway 中的 `$…$` / `\(…\)` 自动开启行内模式。

### 句内强调与页脚家具

正文均质是机器写的最大观感差。强调写在文本里，不另加文本框：
`**词**` 渲染成主题色加粗，`==符号==` 渲染成高亮底色，均为 run 级属性，PowerPoint 里可直接改。

- 一处即可：一句话最多一个标记词；整段都红等于没有强调。
- 不跨公式：`$…$` 里的内容不参与强调解析；要强调就强调公式前后的词。
- 不放进原生列表：列表一项只有一种 run 样式，带标记的块会保留原文、去掉标记并报
  `EMPHASIS_IN_LIST`；要保留强调就写 `text_flow:"plain"`。
- 加粗按真实粗体字面测宽，因此强调可能让该块换行或缩一号；若同页出现两个正文号，
  先删多余的强调，不要整页缩号（`BODY_SIZE_VARIANCE`）。
- 未闭合标记按字面输出并报 `EMPHASIS_UNCLOSED`，不会吞掉后文；字面星号写 `\*\*`。

设计页默认带页脚家具：一条 1 px 细线、左下角一行弱化文字、右下角页码。整篇声明：

```json
{"presentation": {"page_numbers": true, "footer": "NbS2/MoS2 非对称接触 · 组会报告"}}
```

`page_numbers:false` 关掉页码；单页 `slides[i].presentation.page_number=false` 只藏这一页；
页脚文字一行 ≤120 字符。evidence id 不进页脚，它们留在 speaker notes。细节读
`Total-pipe/docs/visual-style.md`。

### 分组标签、图注出处与目录

- **分组标签**：`panel.frame` 加 `"title_band": "chip"` 并把 `title_fill` 设成实色，标题就从整行色带
  变成按文字收拢的圆角标签（白字默认居中）。chip 只在原有标题行内绘制，不改面板高度与正文起点；
  标题宽到收不住时自动退回整行色带。没有 `title_fill` 的 chip 校验直接报错。
- **图注出处**：`figure_refs.source_label` 写作者/文献/图号（≤80 字符），编译器以弱化墨色把它接在
  图注前，整体仍是一个可编辑图注；前缀计入图注测量，不会盖到图上。
- **目录页**：`presentation.agenda` 打开后，编译器在第 1 页之后插入一页目录；章节来自
  `slides[i].presentation.section`（一行 ≤24 字符，标记章节起点），页码按最终页序计算。
  少于两个章节不生成并报 `AGENDA_EMPTY`，超过 8 个章节列前 8 个并报 `AGENDA_TRUNCATED`。
  目录页与内容页共用页眉、细线与页脚；它不占 Story 条目、不引入新内容。
展开结果会写回 `work/deck_ir.json`，直接调用编译器时仍写 canonical 字段。

`anchor` 可省略；存在时指向本页前方的非公式 block。无标签公式默认贴在前一说明块下方，
有 label 时标签与公式并排。支持 `\frac`、`\sqrt{…}`、`\sqrt[3]{…}`、`^/_`、
嵌套分组、`\left/\right`、Greek、求和/积分、`\exp/\log/\ln`、常用三角函数、
`\text/\mathrm/\mathbf/\mathit`。多项底数和指数写完整分组，如 `{xy}^{a^{2}}`。

矩阵使用 `\begin{bmatrix}…\end{bmatrix}`，单元格以 `&` 分列、`\\` 分行；
支持 `matrix/pmatrix/bmatrix/Bmatrix/vmatrix/Vmatrix`，也可用 `\left/\right` 包住裸 matrix。
保留所有行列、空单元格、分数、根号、上下标与外部转置，不能用普通文本拼方括号。
例如 2×2 矩阵的 JSON 为 `"\\begin{bmatrix}1&2\\\\3&4\\end{bmatrix}"`。
矩阵按单元格和行列测量并写成原生 OMML，Office 的间距仍保留原生核对 REVIEW。

先核对 `FORMULA_SYNTAX` 的字符位置；不支持的宏、array/cases 等不能硬塞给写入器。
保留表达式的数学含义，使用支持的等价形式或回到规划调整，不把公式降成错误的 Unicode 文本或位图。
密集推导页使用 `equation-derivation`，保留完整公式及说明，编译器按实测行高尝试单双栏。
公式没有“每页两条”的数量门禁，也不把双栏公式高度相加当成单栏容量；字号仍不低于
24 CSS px（18 pt）。显式 anchor 的公式组留在同一栏；后续无 anchor 的连续公式可独立成行。
不拉高说明文本框吸收留白；查看 `formula_flow` 的实际列数、字号、阅读顺序和候选容量。
超出真实区域时再用宽槽或拆页，不删公式或压缩科学术语。
`preserve-terms` 下，说明文字容量不足也保留完整术语并标记 REVIEW；公式本身须满足真实宽高。
详见 `Total-pipe/docs/deck-compiler-v2.md` 的 Formulas，以及
`Total-pipe/examples/formula.deck_ir.json` 与 `Total-pipe/examples/matrix-derivation.deck_ir.json`。
数学表达式按 AST 测量并写成原生 OMML；近似测量保留 REVIEW。HTML 截图仅显示 fallback，
根号、分式线和指数的实际排版须在 PowerPoint 原生视图检查。

## 5. Design 阶段：Scientific Visual Planner（默认必做）

整套视觉基调在这里定一次，之后不再逐页改：`theme.foreground/background/accent` 与
`academic_design.accent_color`（后者覆盖前者）是每套 deck 的决策，不是模板常量。
accent 从内容里取——论文图的既有色、材料/波段、器件类型的惯用色都可以，但要能说出理由；
一套只用一个 accent，只用于强调、细线、连接符、列表符号，不铺大面积底色；
说不出理由就是默认值，应重新选；同一用户的多套 deck 不要连续复用同一组色。
配色与构图属于判断项，容量、字号下限、证据绑定属于硬门禁，两者分开执行。

Canonical IR 完成后，由当前 Agent 读取完整内容并设计一次整套 Deck；不需要新模型服务。

1. 调 `totalpipe_visual_prompt(ir, out, requirements)`，或运行 `visual-prompt`。
2. 读取完整提示包的 `deck_ir/available_assets/planning_targets/schemas`，生成绑定
   `ir_sha256` 的提案；为整套选一个 `academic_design`，为每个支持的页面写 `visual_plan`。
3. 调 `totalpipe_apply_visual_plan(ir, proposal, out)`，或 `apply-visual-plan`，严格验证后合入。
4. 后续 compile/build 必须读取合入后的 IR。科学内容改变后重新检查设计，不沿用过期提案。

```bash
python -m deck_compiler visual-prompt --ir <deck_ir.json> --out <visual_prompt.json> \
  --requirements <科研汇报要求>
python -m deck_compiler apply-visual-plan --ir <deck_ir.json> \
  --proposal <visual_proposal.json> --out <designed.deck_ir.json>
```

`out` 在这两个工具中是 JSON 文件路径。源 IR 用相对资源路径时，新 IR 必须与源 IR 同目录。
提案只改变 presentation，不改 Story、正文、原图、数值、图注、讲稿和科学关系。
协议与示例读取 `Total-pipe/docs/scientific-visual-planner.md`。

支持的视觉任务：单图测量证据、既有机制图解释、双图证据比较。由科学阅读顺序决定主视觉、
左右/上下、占比及原文强调；全套统一字体层级、强调色与标题/图注处理。强调必须精确出现在
引用的可见原文中。保留克制的原生细线、科学标注，避免商业 KPI 卡片和无意义装饰。
`planning_targets` 会列出不支持的页面及原因，硬流程组保持原顺序；不为补设计虚构图或机制。
纯文字/公式 Deck 仍选择整套 academic_design，提案可为 `slides: []`。

默认 compile/build/generate 会用 `VISUAL_DESIGN_REQUIRED` 阻止漏做设计，返回完整提示包和缺失页。
补做提案并合入后重试；不要自动设置跳过标记。只有用户明确要求旧版构建时才用
`--skip-visual-design`（MCP：`skip_visual_design=true`）。直接低层 `compile_deck` 保持旧 IR 兼容。

默认 `text_capacity_policy=preserve-terms`：标题、正文超字符或槽位预算仍保留全文并生成候选，
记录 `SCIENTIFIC_TEXT_CAPACITY_REVIEW/SCIENTIFIC_TEXT_OVERFLOW`，不为容量破坏术语或科学含义。
先增行高、调整区域，溢出越界/碰撞保留 REVIEW；原图尺寸、公式/图形容量与科学关系仍是硬门禁。
`VISUAL_PLAN_UNSATISFIABLE` 修改设计，不能删科研内容、降低原图下限或静默忽略失败。

### ExplainViz：默认自动讲解图与正文区有限重排

默认 auto，不替代本节 Design。正式 compile/build/generate 和四工具候选构建会从当前页明确事实
识别图示机会，优先预留区域，其次自动空白检测，再有限尝试当前页正文区排布。
不得从讲稿或新生成事实补写材料、数值、机制或方向。正文源文字、证据、标题、takeaway、原字号与字体保持；
重排只调整当前页正文对象框和换行。失败保留原页，审计保存 slot_source 与 before/after 框。
`--explain-viz-mode off` 或 start 的 explain_viz_mode=off 禁用；可选请求配置只用预留区域、禁用重排或保护指定页。
IR 草稿预览、逐页测量、修补预检关闭自动增强，正式候选才运行。
检查 explain_viz.json、QA 的实际新增数、fallback 和科学人审 REVIEW，不自动签收生成图。
当前字段、配置、提案与样例见 `Total-pipe/docs/explain-viz.md`。

## 6. 编译、候选与正式验收

```bash
python -m deck_compiler build --ir <designed.deck_ir.json> --out <build-dir> \
  --layout-provider packer --officecli <officecli-path> --skip-native
```

遇到 FAIL/WARNING 或 QA 里的 `rule`，先跑
`python -m deck_compiler explain <CODE>`：给出该码的抛出点、成因与按代价排序的修法，
`--list` 列全部码，`--search <词>` 反查，`--unauthored` 只看还没有处置建议的码。
码表由源码扫描得出，新增门禁不会漏条目；据此改 IR，不要凭猜测压缩或改写科学内容。

MCP：`totalpipe_compile` 仅编译布局与 QA；`totalpipe_build` 生成候选与 QA；
`totalpipe_review` 按需检查现有构建并截图。提供方只建议几何，编译器执行真实字体、容量、
碰撞、原图下限与科学关系门禁，OfficeCLI 写 PPTX。`layout_provider.json` 的 `COMPILER_OWNED`
表示递归区域、视觉计划、公式、显式列表或图形等页面按设计由编译器布局；不要把 owned 当成提供方失败。
查看 packed / owned / fallback / rejected、coverage 及具体回退原因，
`layout.json/derived/plan_to_layout.json` 的 requested/selected 是否执行了设计决定。

普通生成任务交付 `candidate.pptx` 路径、FAIL/WARNING/REVIEW 数量及关键未解决项，
并附一行**设计记录**：用了哪些能力（哪几页、对应什么讲解需要）、accent 及其理由、
`takeaway` 分了哪几层。有 `semantic.explanation` 时先读 `derived/explanation_coverage.json`，
报告 satisfied / waived / missing 数量；missing 的 required 义务要说明是补载体还是书面豁免。
这行记录用于复核设计判断，不替代 QA 与原生验收。
不把候选叫 final。`FORMULA_CONTENT_MISMATCH/FORMULA_MISSING` 等失败须修复；
公式不仅要存在，还须保留被开方项、根指数和所有上下标结构。
OfficeCLI 的 `Text overflow` 警告估计记为 INFO，保留原 issue，检查实际页面，不据此压缩或删除科学内容。
其他警告和错误不降级。用 totalpipe_qa（CLI qa）查看未签收项，真实审核后用 totalpipe_ack_review
（CLI ack-review）提交明确 review_ids、reviewer 和 note。候选签收按未变页面证据保留，变化后失效；
报告给出 REVIEW 总数及 unacked_count，不自动接受审核项，不能用候选笔记代替正式 final 的产物绑定签收。
操作与图形维护限制见 `Total-pipe/docs/complex-page-qa.md`。

四工具任务的候选后原生验收使用 `advance.native` 的 render / review / ingest：完整读回复中的
native.schema_path，按 `Total-pipe/docs/agent-adapter.md` 的原生验收节操作。render 只导出当前候选的
原生 PDF 与逐页预览并更新 QA；review 需实际在 PowerPoint 逐页查看后，显式提交当前哈希、全部页 ID、
检查项和说明。预览/导出不自动证明 UI 眼检；失败按返回诊断恢复，不重跑已通过的上游。

只有用户要求正式 final 才执行 `Total-pipe/docs/deck-compiler-v2.md` 的完整验收与 promote：
直接在 PowerPoint 逐页检查当前 staging，记录绑定实际文件哈希的 UI review，再用该文件导出的
原生 PDF 验证。OfficeCLI/HTML/PDF 截图不能冒充 PowerPoint UI 眼检。
科学审核项需真实审核者接受，不能因观感良好清零；未完成平台验收必须如实注明。
