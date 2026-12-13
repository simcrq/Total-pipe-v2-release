# Total-pipe 使用说明

本文涵盖已有 PPTX 导入、题目入口、PageScene，以及论文入口的 PaperWorkflow、Story、RPA、视觉设计和 Deck Compiler。
从已有产物继续相应阶段；不重复提取证据或重写已经通过的科学故事。
组件与版本来源见 [AI 工程索引](../../docs/README.md)，安装、运行时和平台需求见 [环境清单](../环境清单.md)。

默认从 [total-pipe-agent Skill](../skills/total-pipe-agent/SKILL.md) 和四工具接入层开始。在仓库根目录运行
`python3 install.py --client auto` 检测宿主，也可以通过 `--client` 指定目标。[AI 安装指南与宿主列表](../../INSTALL_FOR_AI.md)

安装后按 `next_action` 读取完整产物提示。使用指定子代理时沿用用户选择的模型。[推进与恢复](agent-adapter.md)

论文选图时，先用 `figures[].figure_context.caption_excerpt` 筛选候选图，再查看原图，
按 `caption_line` 和 `mention_lines` 回查证据包内的 `paper.md`。旧包没有该字段也能使用。

任务中断后用原 `job_id` 调用 `totalpipe_status`，按返回的 `next_action` 继续。
PageScene 候选构建自动复用已完成且输入未变的可缓存页面。单页修订仍需按正常流程提交，
无需手工拼接 PPTX。详见[恢复与文件边界](agent-adapter.md#恢复与文件边界)。

已有论文候选稿只需更正一条结论时，用原任务调用 `totalpipe_advance(job_id, replan_from="story")`。
根据 `next_action.incremental` 提交修改的科学单元和对应叙述，再按返回的页码 ID 修改设计和页面。
详见[按结论局部修订](agent-adapter.md#按结论局部修订)。

## 从已有 PPTX 开始

调用 `totalpipe_start` 时，将 `source` 设为原稿的绝对路径，`out_dir` 设为输出目录的绝对路径。
使用 `source_kind="pptx"`，也可用 `"auto"` 根据文件扩展名识别。

导入后可在输出目录的 `work/source_pptx_outline.md` 逐页核对标题、文字和图片，
在 `work/source_pptx_manifest.json` 查看表格、图表数据和图片路径。
无需事先取消组合。导入器在每一层按从上到下、同一高度从左到右的顺序读取对象，
遇到组合时先读完组内内容，再继续读取同层的下一个对象。嵌套组合中的嵌入图片随原页记录。

## 0. 从题目或问题生成

调用 `totalpipe_start` 时指定 `source_kind="topic"`，在 `source` 中传题目文本，在 `out_dir` 中传绝对输出路径。
可选 `requirements` 写听众和重点，`slide_count` 定页数。未指定这些参数时，Agent 按题目决定讲法和页数。

题目任务依次交付 `work/page_design.json` 和 `work/page_scene.json`。设计阶段可按讲解关系查示例库，
PageScene 阶段可细化文案并使用可编辑对象。题目模式跳过 PaperWorkflow、RPA 和论文证据审读，
仍检查页面几何、字号、素材与 PPTX 包结构。候选位于 `build/candidate.pptx`。
使用 PowerPoint 做原生导出时，按 `native` 描述调用 `advance.native`。[题目入口的 CLI、MCP 和恢复](agent-adapter.md#从题目开始)

以下的 Story、证据、论文审读和 Deck IR 内容约定适用于论文路径。

四工具默认返回阶段与 QA 的紧凑摘要；完整 request / artifacts 用
`totalpipe_status(job_id, detail="full")` 读取。status 不写提示包或事件；缺提示时按 ADVANCE_REQUIRED
调用 advance。各轮本地执行耗时、等待与重规划时间点追加在 `logs/events.jsonl`，不代表模型生成耗时。
IR 提交前可用 `advance(preflight=true, artifact_kind="deck_ir", artifact_path=...)` 一次检查全部问题与几何容量，
不消耗修订次数。详见[完整 IR 提交预检](agent-adapter.md#完整-ir-提交预检)；它不替代正式提交或最终 QA。
写完复杂、稀疏或新布局的逐页草稿后，先按 `preview_plan.first_call` 看骨架，再按 `preview_follow_up.next_call` 成图。
也可单独用 `advance(preview={artifact_path,slide_ids})` 按需看图，实际打开返回 PNG 后改源 IR、重复预览；
未变页复用缓存。详见[选页渲染](agent-adapter.md#ir-选页渲染与看图修订)。HTML 预览不代替 PowerPoint 原生验收。
`presentation_type` 可用规范键或已识别场合别名，详细说明保留在 presentation_context；未知标签在入口拒绝。

论文任务也可选择显式页面几何 `page_mode="page_scene"`（CLI 为 `--page-mode page_scene`）。
页面审读后提交 `work/page_scene.json` 或 `work/` 下其他草稿；工具会写入规范化绑定及 recipe 展开结果，
相对图片路径以草稿所在目录解析并固化，图像变化使检查点失效。全部可见文案须逐项匹配本页批准文本，
包括 recipe 标签、表格与图表文字；要改文案先回退设计重审。该路径的交付边界是 candidate 与原生验收证据，
在设计与场景阶段可从 `optional_design_menu` 按关系选择双维证据矩阵、并列图证、局部放大、
多阶段工艺、里程碑时间轴或核心辐射等预设。展示命令和具体参数见 [PageScene 学术版型](page-scene.md#照片提取的学术版型)。

## 1. 输入、工作目录与产物

```text
论文 PDF → PaperWorkflow workflow.json → Story Planner story_plan.json → scientific_review 原子科学源审读
  → [可选 DesignIntentPlanner design_intent.json] → pwf2rpa rpa_input.json
  → RPA 内容规范化与引用传递（默认四工具）
  → page_design 1.3 原子记录与观众表达与视觉讲解 → page_review 实际源文案审读 → canonical deck_ir.json
  → Scientific Visual Planner（design 阶段，默认必做）→ designed.deck_ir.json
  → Deck Compiler + packer → OfficeCLI → candidate.pptx / staging.pptx + QA
  → 需要正式 final 时：PowerPoint 原生验收 → REVIEW 审核 → promote
```

编译器直接接收 Canonical Deck IR（`schema_version: "2.0"`）。它是唯一编译输入；科学含义由 Story 和证据决定，
1.3的投屏文案由已审读页面设计决定；唯一所有权与再次展示分开，限定只绑定具体断言，IR 携带相应记录与表达快照。见[内容契约](content-projection.md)。
`derived/` 中的计划、资源清单、内容覆盖账本和 QA expectation 是只读派生物。

| 操作 | 工作目录 |
| --- | --- |
| `python -m deck_compiler …`、`python totalpipe.py …` | `<repo>/Total-pipe` |
| `python -m agent …` | `<repo>/Total-pipe` |
| `python -m pwf2rpa …` | `<repo>/Total-pipe/pwf2rpa` |
| `node research-ppt-assistant/server/cli.mjs …` | `<repo>` |

命令中的尖括号表示需替换的实际文件或参数。CLI 可用相对路径，MCP 的文件路径必须绝对。
默认 MCP 配置在 [../.mcp.json](../.mcp.json)，入口为 `agent.mcp_server`；
低层 `deck_compiler.mcp_server` 在 [advanced 配置](../.mcp.advanced.json) 中；确认配置的
Python 和 cwd 指向当前副本。运行中的旧服务不会自动重读代码或工具 schema；重载前可用 CLI。

| 构建目录文件 | 含义 |
| --- | --- |
| `deck_ir.json` | 本次编译冻结的输入 |
| `visual_prompt.json` | 漏做设计时返回的完整 Agent 提示包 |
| `layout.json` | 实际几何、文本契约和 adaptation log |
| `layout_provider.json` | 逐页提供方与回退原因 |
| `candidate.pptx` | 生成成功后的可编辑候选 |
| `staging.pptx` | 与 candidate 字节一致的验收对象 |
| `candidate.officecli.batch.json` | OfficeCLI 命令记录，哈希写入 QA |
| `officecli_issues.json` | 原始 OfficeCLI issues，已汇入 QA |
| `qa_report.json` | FAIL/WARNING/REVIEW/INFO 及下一步动作 |
| `native.pdf`、`native.json`、`powerpoint_review.json` | 当前 staging 的原生验收证据 |
| `metrics.json`、`state.json` | 编译指标与生命周期状态 |
| `final.pptx` | 完成验收、审核并 promote 后生成 |

失败或尚未验收时并非所有文件都会存在；旧 final 不能当成本次候选的成功结果。

## 2. PaperWorkflow、Story 与 RPA

### 证据提取

首轮 PaperWorkflow 调用前按论文主题和汇报问题设置 `queries`。有定制问题且未设置
`include_default_queries` 时仅使用定制问题，要混用通用问题才显式设为 `true`。
文件名无法自动配对的补充 PDF/Markdown 传实际 `supplementary_paths`；显式配对只证明
文件存在。先将补充材料 OCR/Markdown 内容合入分析输入，再设
`supplementary_content_included=true`。

分别读取 `quality_audit` 和 `synthesis_readiness` 六项门禁。OCR 捕获成功不等于科学综合
就绪；`review/blocked` 的原因保留并补证据。下游优先引用 `EV####`。

### Story Planner

用户尚未选择模型时，请其选择可用的高能力模型与至少 `high` 的 reasoning；已有明确选择则沿用。
Story 必须由该模型的独立 subagent 生成，顶层保留真实的模型与用户选择 provenance：

```json
{"planner":{"mode":"subagent","model":"<用户选择>","reasoning_effort":"high","selected_by_user":true}}
```

调用 `pwf2rpa_story_prompt` 时传 `workflow_path/model/reasoning_effort/selected_by_user`。
工具返回小回执；子代理读取输出文件完整的 `instructions/evidence_store/output_shape`。
默认输出在 workflow 旁，也可用绝对路径 `out_path`。CLI 回退：

```bash
python -m pwf2rpa <workflow.json> --make-story-prompt <story_prompt.json> \
  --story-model <用户选择> --story-reasoning <用户选择的强度> --model-selected-by-user
```

提示包生成器只封装证据，不调用模型。Story 按论证需要安排 4–10 个节点：

```json
{
  "title": "实验条件",
  "question": "实验条件是什么？",
  "answer": "结果支持机制 A，但不能排除机制 B。",
  "key_points": ["实验观察到……", "进一步分析显示……", "仍不能排除……"],
  "evidence": ["EV0012", "EV0013"],
  "next": "如何区分机制 A 和机制 B？"
}
```

`question/answer/evidence` 必填，`next` 仅最后节点可省略。`title` 必填，是给听众看的
陈述句或名词短语，不以 `?` / `？` 结尾；`question` 只用于内部推理，不能直接当标题。
`key_points` 可选；摘要不足以保留科学细节时使用，条数由内容决定。标题和正文保留完整正确的术语、
化学态、单位与限定词，不为容量截断或强行缩写。**RPA 槽位不是 Story 的写作上限**：默认四工具只做
内容规范化，独立 page_design 在目标页数内安排完整 brief，IR 逐页实现设计，保留正文、key_points 和 EV。
`ending.limitation` 只记录论文边界；
输入文件是否取得、SI 是否审阅等进入工作记录。

### 节点的讲解形态

Story 只决定“这一步怎么讲清楚”，不选版式；但形态要说出来，否则下游只能把它当纯文字页。
节点可带 `form` 与对应结构字段：

```json
{
  "title": "四个候选机制里，只有一个与实验同量级",
  "question": "纳秒响应由什么限制？",
  "answer": "只有漂移渡越的时间常数与实测吻合。",
  "form": "branch",
  "key_points": ["RC 估算约 10^-4 ps", "陷阱：电阻不随光强变", "扩散：只在漏端金属下"],
  "evidence": ["EV0008"],
  "next": "这套归因能否换材料复现？"
}
```

| `form` | 用于 | 必带字段 |
|---|---|---|
| `sequence` | 有序步骤或因果链 | `process_steps`（2–5 条，每条一句） |
| `compare` | ≥2 个对象在同一组指标上并排 | `comparison_dimensions`（2 条以上） |
| `branch` | 多个候选说法各自被检验后收敛 | 候选写进 `key_points` |
| `relation` | 答案是一个可测量的关系或公式 | 公式用 `$…$` 写在 answer 或 key_points |
| `evidence` | 答案要读一张实测图 | — |

`process_steps` / `comparison_dimensions` / `timeline_events` 会原样进入 slide brief 的同名字段，
RPA 据此派生 `process_step_count` 等计数；这些计数是布局检索的硬约束，空着就检索不到带流程或
表格区域的布局。类别映射：`sequence`→`workflow`、`compare`→`table`、`branch`→`discussion`。
`relation`/`evidence` 指向需要图片资产的类别，本阶段不保证有图，因此只记进 `metadata.story_form`，
类别仍按问句措辞回退。不声明 `form` 时行为与旧版完全一致。

校验只告警不阻断：`STORY_FORM_UNKNOWN`（取值不在表内）、`STORY_FORM_UNFILLED`（声明了形态却没写结构）、
`STORY_FORM_SLOTS_INVALID`（少于 2 条或含空串）、`STORY_FORM_SLOTS_TOO_LONG`（流程超过 5 步）。

### 更完整的讲解契约：explain

`form` 只覆盖流程、表格和分支；列表、嵌套、曲线和行内公式需要 `explain`。它仍然不选版式，
只声明听众必须看见什么：

```json
{
  "question": "电学对照是否支持场诱导势垒？",
  "answer": "...",
  "evidence": ["EV0007", "EV0013"],
  "next": "...",
  "explain": {
    "reader_task": "distinguish",
    "must_show": [{
      "id": "ob-1", "kind": "parallel_items", "required": true, "primary": true,
      "content": {"items": ["Ti/Au–Si 接触 ≈10² Ω", "器件导通 ≈10⁵ Ω", "换源漏后整流近不变"]},
      "evidence": ["EV0007", "EV0013"]
    }]
  }
}
```

`kind` 取 `quantity / parallel_items / grouped_panels / comparison / ordered_steps / relation /
curve / image_evidence`。每条必须绑定本 node 的 evidence；一页最多一个 primary；没有结构需求时
写 `must_show: []` 和 `prose_ok_reason`。写了 `explain` 可省略 `form`，required 的
`ordered_steps` / `comparison` 会推导 RPA 计数。IR 把 brief 的 `metadata.story_explain` 带成
`semantic.explanation`，编译生成 `derived/explanation_coverage.json`；required 义务没有原生载体时
保留 REVIEW，不静默当纯文字页。完整字段与覆盖规则见[讲解契约](../../docs/explanation-contract.md)。

### 可选的科研流程意图

恰好四条 key_points 存在明确步骤关系时，DesignIntentPlanner 可生成：

```json
{"slides":[{"story_node_index":2,"relation":"process","orientation":"vertical","emphasis":4}]}
```

索引从 1 开始，emphasis 可省略。它只声明上游流程关系，不写坐标、不改 Story，
不替代后续整套视觉设计。没有此关系则省略文件。

### 转换与页面规划

```bash
python -m pwf2rpa <workflow.json> --story <story_plan.json> \
  --story-model <用户选择> --story-reasoning <用户选择的强度> \
  --model-selected-by-user --strict --out <rpa_input.json>
```

有设计意图才加 `--design-intent <design_intent.json>`；MCP 对应字段是
`story_path/design_intent_path`，后者必须与 Story 同传。

切到仓库根目录运行 RPA：

```bash
node research-ppt-assistant/server/cli.mjs normalize-content \
  --file <rpa_input.json> --detail-level full > <normalized_content.json>
```

默认四工具只执行规范化，然后进入独立页面设计。rpa_validation.json 的 content_normalized
不代表模板规划或页面几何通过；页面设计和最终编译继续执行科学/布局门禁。完整证据不重复内联进多份提示。
以下为独立低层 RPA 模板路径，不是默认 Agent 必经步骤；业务字段写在完整 plan_input 内：

```bash
node research-ppt-assistant/server/cli.mjs plan --file <plan_input.json> \
  --detail-level full > <deck_plan.json>
node research-ppt-assistant/server/cli.mjs validate-deck \
  --file <validation_input.json> --detail-level compact
```

要求 normalize `status=valid`；plan `pipeline_status=plan_complete`、
`status=success/adapted` 且 `unplanned_slide_briefs` 为空；validate `status=valid`。
验证输入包含当前 `slides` 与原始完整 normalized content 作为 `content_model`。

每次修订都对照源 Brief：`KEY_POINTS_LOST/SOURCE_TEXT_NOT_BOUND` 要恢复原文和顺序，
不能删改 content_model 消除错误。`adapted` 要逐条核对 adaptation；compact 摘要、slot 短文本
和设计消息不能代替完整正文。总结页容量不足应保留 `needs_replan`，不能改成错误类别凑页。
硬流程组的 `VISUAL_INTENT_NOT_BOUND/VISUAL_INTENT_GROUP_SPLIT` 需要重规划，不能自动拆散。
字符预算仅粗筛，`SLOT_WRAP_RISK` 仍需真实渲染复核。

## 3. 映射 Canonical Deck IR

按已通过的 page_design、[Schema](../schemas/deck-ir.schema.json) 和 [组件目录](../deck_compiler/catalog.py)
逐页实现；最终 bbox 仍由编译器决定：

- `semantic`：完整标题、purpose、takeaway、evidence_refs、caveats 和 speaker_notes。
- `composition`：完整 blocks、原图 figure_refs 与 assets 引用、显式原生 graphics。
- `presentation`：统一 frame、文字容量策略和后续视觉决策。

已有 IR 的布局/裁图小修可使用 [deck_ir_patch](agent-adapter.md#局部修补与布局预检)，先进行原编译器
预检，再接受局部变更；不改科学文字、数据、来源或标题面板内容归属。预检通过不替代最终构建与原生验收。

写 IR 前先决定页面结构：`composite-research` + `layout_tree` 是初始选项，不是容量失败后的补丁。
页面有 3 个以上内容对象、原生图与文字同页，或需要 panels/columns 时，直接写树；树测量后仍溢出
再拆页，不先删内容。每个 block/figure/graphic 在树中恰好引用一次。

完整标题或正文较长时，在映射阶段显式设顶层
`presentation.text_capacity_policy="preserve-terms"`，使进入设计前的字符预算也不要求缩写科学术语。

标题优先使用 Brief `metadata.story_title` 的完整 Story 标题；不写独立 title 时取 question。
`semantic.title` 用陈述句或名词短语，保留科学含义，不以 `?` / `？` 结尾；不要直接把
Story 的 `question` 复制成标题。
保留源 key_points 与正文顺序、段落边界和必要展示细节，不只留下摘要或把全部正文藏到 notes。
证据编号、输入情况和运行记录进入备注；页面 caveat 只保留论文自身边界。

整套使用同一 frame（`default/spacious`）；省略时由兼容逻辑统一解析，不能逐页随意换风格。
有 RPA 流程 layout_contract 时，四条原文落到四个无独立 label 的 block，并用实际 ID 写
`composition.visual_intent.members`。单图用 `figure-parameters`，无图用 `process-flow`；
不得与 graphics 或 visual_plan 同页重排。完整字段见 [流程协议](deck-compiler-v2.md)。

长多段正文保持换行，可复制 RPA 的 `text_flow.mode`。`auto` 仅把符合长度条件的 3–5 个明确
段落转换为可编辑原生列表；`plain` 禁止转换。公式不经过普通文本列表转换。

无序列表用顶层 `presentation.bullet_style / bullet_color` 设默认，正文 block 同名字段独立覆盖；
符号颜色不改变正文颜色。单页 `presentation.takeaway_marker={"style":"large_diamond","color":"#000000"}`
为完整 takeaway 加一个原生前导标记，换行和行内公式按剩余宽度实测。
`native_bullet_list` 支持单段要点、换行并列要点和 `bullet_icon`。顺序有意义时用
`native_numbered_list`，可用 `list_start` 承接编号。
在 `page_design.design` 先说明正文分组、步骤或对照关系。可用短圆角标题标出一组正文，
用圆角文字节点与连接箭头解释流程，或在共同标题下以两条有名称的路线比较方法。
将组标题和关键标签纳入批准文案，IR 阶段按关系选择原生对象。
每条独立正文保留自己的 block ID、文案引用和来源。对独立步骤按读图顺序逐块设置 `list_start`。
逐页 IR 提示的 `example_lookup.suggestions` 提供至多两条按批准设计匹配的示例元数据。按需打开一项，
或使用 `example_lookup` 的检索命令细化关键词。见 [脚本示例库](../examples/library/README.md)。
preserve-terms 保留列表原文、符号和颜色，垂直超容量记录 REVIEW。传统 `distributed_arrow_list`
宽度至少 520 CSS px，两种新显式列表至少 240 CSS px。
高度按完整条目、标记槽、实际换行、标签、间距及内边距测量。区域不足时报告拆页 / 重规划，
不降级为无符号文本。
完整用法、优先级及两页样例见 [原生列表](native-lists.md)。
项目符号可选；plain 关闭正文列表，takeaway 未配置则不加标记。large_square / large_diamond /
arrowhead 选择较饱满的原生字形，不缩放项目符号，字形尺寸参与空间测量。

图片、流程图或独立公式使用四向解说时，用 `caption_for.position` 或 `text_for.position`
指定 `top/bottom/left/right`。在布局树中保留目标叶节点，说明块由编译器测量并放置。
字段和示例见 [四向图注与正文](content-projection.md#四向图注与正文)。

图片来源在 canonical IR 中区分 `paper`、`generated` 与 `reference`：论文图要求图号，管线自绘示意图要求
生成器和“示意图”图注；用户提供的参考页 / 图片裁图标记为 `reference` 并记录 `reference_source`，不伪装成论文图或
强制添加示意图图注。参考裁图保留来源说明，但不作为独立科研证据核验。
`reference_source` 不能留空白；图注可以为空，图片仍执行原图字节核对、等比包含和最小可读尺寸检查，
并保留 `REFERENCE_IMAGE_REVIEW` 供来源 / 裁图 / 可读性审核。字段示例见[图片来源协议](deck-compiler-v2.md#figure-provenance-paper-generated-and-reference-images)。
可运行的[复杂混排单页样例](../examples/complex-mixed/README.zh-CN.md)同时提供 PPTX 与完整 Deck IR：
包含参考图片、原生列表、矩阵、行内公式、边框及 graphics/path 小图案，可用于检查这些能力共存时的容量。

### 补充内容（可选，默认关闭）

`totalpipe_start` 增加 `supplement`：`off`（默认）/ `inline` / `pages` / `both`。
只有非 `off` 时才允许在论文内容之外加入背景、类比、构造示例、推导说明、示意图或对照；
它们不冒充论文事实，也不进入 Evidence Store。

- 页内补充：block 加 `basis=supplement` 和 `supplement.kind/source/constructed`；不写 `evidence_refs`。
- 独立补充页：`semantic.evidence_refs: []`，全部 block 为 supplement；页数不限。
- `inline` 只能加页内块；`pages/both` 才允许独立页。
- 构造示例必须有可见“示意/构造/简化/示例”标注；补充页不能单独使用论文图。
- 补充页可写 `semantic.explanation`；义务写 `basis=supplement`、不写 `evidence_refs`；paper 义务仍是
  `basis=paper` + EV，补充义务带 evidence 会报 `EXPLANATION_EVIDENCE_FORBIDDEN`。
- 混合页的论文块必须保留非空 `semantic.evidence_refs`；block 级 `evidence_refs` 只能是其子集。
- 补充块出现论文数值/单位、论文图或 EV 长原文，Agent 返回 `SUPPLEMENT_PAPER_LEAK`。
- 补充内容可以是原生图：用 `composition.graphics` 的 process/DAG/mechanism/architecture/funnel/path/composite。
  Agent 还接受简单 `composition.diagram`（3–8 个节点的链式流程），自动展开为一个原生 `process` 图；
  复杂关系仍写完整 graphics。图不是论文图，不冒充 Evidence。
- `slide_count` 是最终论文页的精确目标（1–40），与 Story 节点 / RPA brief 数量独立；纯补充文字页额外计。
  带论文 EV、图、表或原生图形的页仍计论文页，不能靠补充标签避开目标检查。
- QA：`SUPPLEMENT_UNCITED` 为 INFO，`SUPPLEMENT_CONSTRUCTED_UNLABELED` 为 REVIEW，
  `SUPPLEMENT_PAPER_FIGURE` 等为 FAIL；补充页不再被 `quality` 误判为“无论文引用”。
  完整字段与错误码见 [Deck IR 协议](deck-compiler-v2.md#supplement-content-basis-supplement)。
  最小示例见 [supplement.deck_ir.json](../examples/supplement.deck_ir.json)。

原生 process/DAG 与图文混排见 [native-graphics.md](native-graphics.md)；机制、架构、漏斗、
Path 和 composite 见 [native-components.md](native-components.md)。所有关系显式声明；
机制的实测与假设保留依据、不同线型及标签。生成示意图不能替代论文原图，保留 `SCHEMATIC_REVIEW`。

### 复合内容区域

现有整页框架可在 `composition.layout_tree` 中选用递归子布局，支持 `1.0/1.1/1.2`，外层 Deck IR 仍为 `2.0`。
支持 columns、stack、panel、image_grid；叶节点引用 block ID、figure_refs 零基索引、graphic ID、
chart ID（`composition.charts`），或 1.1 的 table ID。已有 1.0 树保持兼容。
每项内容恰好引用一次，不复制正文或填写页面坐标。新混排页可用 `composite-research`。

stack 默认 `align: start` 贴合实测内容；可显式 center 居中（位移上限 56 px）或 distribute 把余量
加进间隙——间隙超过 48 px 时不再均分，改为整组居中。
weights 各项为 `[0.1,10]` 的相对值，按比例铺满，不能与 center / distribute 同用。
新布局先用 `advance.preview` 的 `mode="layout"` 检查骨架与单件规格。结合正文占用、图形标签折行与实际渲染判断留白是否帮助阅读。普通构建将纯文字页列为 REVIEW。需要每页都有视觉对象时使用构建 CLI 的 `--require-visuals`，独立公式计入视觉对象。

未加权贴顶 stack 留白超过其高度 15% 时返回 `PAGE_UNDERFILL` REVIEW、`underfill_px`
及可行的 `suggested_weights`，按实际意图调整或审核接受。

先查询 `totalpipe_capabilities`（CLI：`python -m deck_compiler capabilities`），再让 RPA
`search_sublayouts/compose_sublayout` 手工组合，或用 `plan_sublayout` 自动选型。
自动接口提交完整 groups/content_refs/consumer_capabilities，可选 body_size_px 与组的实测尺寸需求；
只输出相对结构。整页 `create_deck_plan` 可通过 `body_compositions: [{slide_id, request}]`
接入自动选型，结果位于 slides[].body_layout；slide_id 使用规范化后的实际页面 ID。
整页版式库和原有证据/原文绑定门禁继续保留，结构规划成功仍需编译器实测。
最多 6 层、64 节点，公式与解释在同一 stack，图形和原图的尺寸下限不变。

树页仍执行整套 Design、保留 academic_design，不叠加分配同一区域的 visual_plan/visual_intent。
查看 `layout_feedback.json` 的组件路径、所需/实际尺寸和建议。容量不足时先试
`composite-research` + `layout_tree`（给溢出 block 更大区域，或把 graphic 与文字分栏），
再交回 RPA 重规划或拆页；嵌套不增加页面总面积，panel/gap 还会占面积。
向 plan_sublayout 传当前完整 IR 的 ir_sha256、compiler_feedback 及 rejected_sublayout_ids；
过期反馈会被拒绝，已失败候选不会重试。调用者控制最多三轮修订，编译器不自行调用 RPA。
不会自动缩小水平流程图或裁剪证据图；完整标题/正文超容量按 preserve-terms 保留 REVIEW。
详见 [复合区域协议与样例](composite-layouts.md)。

树版本 1.2 的 panel 可选 frame，配置原生边框、填充、标题色带和标题颜色。未声明时沿用原有无背景分组。
单页 presentation.takeaway_frame 独立框选完整结论，可与可选 takeaway_marker 和显式行内公式一起使用。
编译器扣除描边、内边距及标记槽后测量内容，并将正文移到结论框下；保留术语导致的增长与碰撞仍需 REVIEW。
不传页面坐标，不用悬浮矩形补框。字段、嵌套规则、容量与两页样例见 [边框容器](framed-containers.md)。

### 学术汇报页眉和图文布局

主题设计可通过 `optional_design_menu` 按叙事关系选择页眉或图文积木。第二批布局涵盖阶段×路线、跨区反馈、
证据合成和风险／验收表。高密度布局先保留独立的页眉区，再按实际折行放置正文与图证。
申报、答辩、工程评审使用同一资源目录。可通过 [跨场合检索](page-scene.md#跨场合检索与自由组合) 查找结构、组合和页眉，再按需搭配。

### 原生科研表格

`composition.tables` 支持原生可编辑表格、多级表头、跨行跨列和公式/矩阵单元格。
布局树使用 1.1，以 table 叶节点引用 ID。每页最多 4 表、每表最多 32 行/12 列；
cells 的 row/column 为零基索引，row_span/column_span 定义合并区域，每个逻辑位置恰好覆盖一次。
单元格 kind 为 text 或 formula；公式复用现有 AST，不用普通文本拼写根号与指数。
论文表格必须把 evidence_refs 绑定本页；缺失值、空格和单位由上游明确提供。

列宽使用相对 column_weights，行高由完整文字和数学结构实测；字体下限 18 pt。
纯文字表格按 preserve-terms 保留超容量全文和 REVIEW，含公式的表格尺寸不足需加宽或拆页。
保留 TABLE_CONTENT_REVIEW、近似公式测量及原生 PDF 文本差异的审核项。
详见 [表格协议](native-tables.md) 和 [两页开发示例](../examples/native-table.deck_ir.json)。

PWF 新增 `artifacts.figure_assets_metadata`，pwf2rpa 对显式匹配的资源引用补齐源图片像素尺寸、宽高比、
格式及裁剪策略，RPA 保留这些字段。旧 workflow 缺少元数据仍可转换。

### 公式插入

公式用独立的 `component: "formula"`，`text` 保存 LaTeX 子集。JSON 必须双写反斜线：

```json
{"id":"f1","component":"formula","text":"\\sqrt{\\frac{1+e^{-t}}{1+x^{2}}}","anchor":"explanation"}
```

anchor 可省略；显式 anchor 指向本页前方的非公式 block。无标签公式默认位于前一说明块下方，
有 label 时标签与公式并排。公式块中的 `V_OUT = G V_IN` 可直接写成多字母下标简写。

经 Agent 接入层时还可以只写 `latex`，接入层在校验前补成 `component:"formula"` + `text`：

```json
{"id":"f1","latex":"S_{\\lambda}(z)=\\operatorname{sign}(z)\\max(|z|-\\lambda,0)"}
```

正文、标题或 takeaway 中的 `$…$` / `\\(…\\)` 会自动开启行内公式，不必再手写
`inline_math:true`。展开后的 canonical IR 会写回 `work/deck_ir.json`；直接调用
`deck_compiler build` 的显式公式使用 canonical 字段。

#### 行内公式与混排容量

在 Deck IR 或 PageScene 的正文、标题、结论、图注或表格文字中直接写 `V_OUT`、`V_G`、`I_D` 或 `x_i`，编译时会生成可编辑的原生行内下标公式。输入文本及证据引用仍使用原始拼法。

正文块或表格 text 格加 `inline_math: true`，以 `$…$` 或 `\(…\)` 标记公式：

```json
{"id":"response", "component":"body", "inline_math":true,
 "text":"当 $x>0$ 时，响应为 $\\sqrt{1+x^{2}}$，完整说明保持可编辑。"}
```

显式公式可在 semantic.inline_math 中列出 title/takeaway 来启用对应字段。
开启后字面美元符号写 `\$`（JSON：`"\\$"`），不接受显示公式分隔符或分布式项目列表。
Deck IR 的 panel 标题和图形标签沿用各自的文字协议。

容量改为逐行测量文字与公式宽度、最大上伸/下伸高度，再累计实际行高；高矩阵只影响所在行。
数学区域整体换行，不按 LaTeX 字符长度估算，不拆根号和指数。正文、树和表格复用混排测量，
字号下限与完整术语策略保持不变；公式过宽需加宽或改用独立公式，含数学的表格不足需拆页。
查询 native_inline_equation 能力；RPA content_refs 的 block.inline_math / table.has_inline_math 传递需求。
保留原生核对 REVIEW。完整协议与三页样例见 [行内公式](inline-math.md)。

#### 句内强调与页脚

正文均质是机器写的最大观感差。强调写在文本里，编译成 run 级属性（颜色/加粗/高亮），
不新增文本框、不改变页面构图：

```json
{"id":"p3-cause", "component":"body",
 "text":"接触宽度 **W** 与势垒高度通过 ==Φ_B== 耦合，而不是按面积平均。"}
```

`**…**` 走主题色 + 加粗，`==…==` 走高亮底色；字面标记写 `\*\*` / `\==`。
标记不跨 `$…$`；未闭合按字面输出并报 `EMPHASIS_UNCLOSED`；原生列表一项只有一种 run 样式，
带标记的块会被去掉标记并报 `EMPHASIS_IN_LIST`（要保留强调就把该块写 `text_flow:"plain"`）。
粗体按真实粗体字面测宽，因此强调会占版面：一页一处，同页出现两个正文号先删多余的强调。

设计页默认带细页脚线与连续页码；整篇可声明

```json
{"presentation": {"page_numbers": true, "footer": "NbS2/MoS2 非对称接触 · 组会报告"}}
```

`page_numbers:false` 关掉全篇页码，`slides[i].presentation.page_number=false` 只藏单页；
页脚一行 ≤120 字符，evidence id 仍只进 speaker notes。细节见 [视觉风格包](visual-style.md)。

长报告还可以只声明结构、不画结构：`slides[i].presentation.section`（一行 ≤24 字符）标记章节起点，
`presentation.agenda` 打开目录页，编译器在第 1 页之后插入「01 章节名 …… 起始页」的目录并按最终页序重算页码；
章节少于 2 个不生成（`AGENDA_EMPTY`），超过 8 个只列前 8 个（`AGENDA_TRUNCATED`）。
分组标签用 panel 的 `frame.title_band:"chip"` + 实色 `title_fill`；论文图注加
`figure_refs.source_label`（≤80 字符）会渲染成弱化前缀。三者的字段与限制见
[带边框容器](framed-containers.md) 与 [视觉风格包](visual-style.md)。

#### 独立公式语法

支持分式、`\sqrt{…}` / `\sqrt[3]{…}`、上下标和嵌套分组、Greek、求和/积分、
`\left/\right`、`\exp/\log/\ln`、常用三角函数与 `\text/\mathrm/\mathbf/\mathit`。
底数和多项指数写清分组，例如 `{xy}^{a^{2}}`。公式块可带外层 `$…$/$$…$$/\(…\)/\[…\]`。
未知命令、空参数与缺失括号返回带字符位置的 `FORMULA_SYNTAX`；array/cases 等尚不支持。
不要用错误表达式、普通文本或截图掩盖解析失败。

矩阵支持 `matrix/pmatrix/bmatrix/Bmatrix/vmatrix/Vmatrix` 六种环境：`&` 分列，`\\` 分行。
JSON 示例：

```json
{"id":"matrix","component":"formula","text":"A=\\begin{bmatrix}1&2\\\\3&4\\end{bmatrix}"}
```

输出为原生 `m:m/m:mr/m:e` 结构，矩阵括号是原生 delimiter。保留空单元格、不自动补零；
各行列数须一致，支持单元格中的根号、分式、上下标和外部转置。裸 matrix 可由 `\left/\right`
加括号，`\quad/\qquad` 可分隔并列公式。矩阵尺寸按列宽最大值和实际行高计算，原生间距仍保留 REVIEW。
分式、根号和求和另计算原生展示公式的保守高度，避免把 mathtext 的较小排版尺寸直接当作 PowerPoint 尺寸。

AST 统一投影到尺寸、Unicode fallback 和 OMML；数学模式测量实际排版，原生结构保留根指数、
被开方项和所有上下标。公式不再按“每页两条”限制，字号不低于 24 CSS px（18 pt）。放不下返回
`FORMULA_CAPACITY`，先加宽或拆页；`FORMULA_MEASURE_APPROXIMATE` 保留 REVIEW。
HTML 截图仅显示 fallback，实际根号、分式线和指数用 PowerPoint 原生视图核对。
见 [公式协议](deck-compiler-v2.md#formulas-component-formula) 和 [可运行示例](../examples/formula.deck_ir.json)。

密集推导使用 `archetype: "equation-derivation"`，按阅读顺序保留 blocks。
编译器按完整内容的实测高度尝试单双栏，阅读顺序为左栏从上到下，再读右栏。
显式 anchor 的说明与公式成组，不能拆散；无 anchor 的连续公式分别保留，不会只输出第一条。
说明文本框与公式行保持实际内容高度，不吸收整列剩余留白；独立两栏的公式高度分别检查，
不相加套用单栏比例。实际列数、字号、阅读顺序与容量候选记入 `layout.json` 的 `formula_flow`。
启用 `preserve-terms` 时，说明文字仍超出真实容量也保留全文并标记 REVIEW；公式本身的真实宽高不足仍会报告失败。
原有页面的普通正文数量限制仍生效，公式由几何容量判断。见 [4×4 矩阵与密集推导示例](../examples/matrix-derivation.deck_ir.json)。

## 4. Design 阶段：页面设计 + 默认视觉规划

### 4.1 页面设计（page_design）

Story 负责科学内容与证据，独立页面设计子代理负责视觉讲解。完整读取任务书、提示包和
[1.1 Schema](../schemas/page-design.schema.json) 后，交付 `page_design.json`。
设计子代理可用提示包中 `example_lookup.command_prefix` 按讲解关系执行 `search "<关键词>" --limit 2`，
按需打开一份匹配的[示例脚本](../examples/library/README.md)，参考构图、视觉关系和讲解顺序。

每页只必填 `id`、`content_refs`（Story 路径）和 `design`（自由文本或自定对象）。内容与证据自动继承，
不再要求重写 claim/items/anchor 理由/rationale。设计应具体说明选哪张原图、画哪些元素与关系、怎样排布、
讲者先指哪里再指哪里；按需选图形、图标、图表和公式标注，不套统一模板。
`figures` 指定实际看过的资产；`title` 与 `marks` 可选。新科学结论与数据不在这一阶段发明。

保留完整且唯一的 Story 内容分配、证据与图像追溯、页数目标及后续 IR 检查。IR 完整接收自定设计字段，
实现元素、构图与讲解关系；旧 1.0 设计仍兼容。完整示例、限制和恢复见
[接入层契约](agent-adapter.md#页面设计阶段page_design)。

### 4.2 视觉规划（Scientific Visual Planner）

Canonical IR 完成后，当前 Agent 进行一次整套 Scientific Visual Planner，不需要新增模型服务。

```bash
python -m deck_compiler visual-prompt --ir <deck_ir.json> --out <visual_prompt.json> \
  --requirements <科研汇报要求>
```

读取完整 `deck_ir/available_assets/planning_targets/schemas`，输出绑定当前完整 `ir_sha256`
的 `visual_proposal.json`：一份统一 academic_design，加全部支持页面的 visual_plan。
选择测量证据、既有机制图解释或双图证据比较构图，按科学阅读顺序决定位置、占比和原文强调。
不支持的页面在 planning_targets 中有原因；硬流程组保持原顺序，不为补设计凭空添加图或机制。
纯文字/公式 Deck 仍选 academic_design，提案允许 `slides: []`。

```bash
python -m deck_compiler apply-visual-plan --ir <deck_ir.json> \
  --proposal <visual_proposal.json> --out <designed.deck_ir.json>
```

提案只改变 presentation，不改正文、原图、图注、数值、讲稿或科学关系。源 IR 有相对资源路径时，
新 IR 必须与源 IR 同目录。MCP 对应 `totalpipe_visual_prompt/totalpipe_apply_visual_plan`，
这两个工具的 out 是 JSON 文件路径。协议与提案示例见 [scientific-visual-planner.md](scientific-visual-planner.md)。

默认 compile/build 和统一 generate 检查设计：漏做时返回 `VISUAL_DESIGN_REQUIRED`、
完整提示包与缺失页面，Agent 补做并合入后重试。只规划样例页不能代替全套设计。
显式复现旧版才用 `--skip-visual-design`（MCP：`skip_visual_design=true`）；
低层 `compile_deck` 继续兼容旧 IR。

有 academic_design 时默认 `text_capacity_policy=preserve-terms`；也可在顶层 presentation 显式启用。
标题和正文超字符/槽位预算仍保留全文、生成候选并记录
`SCIENTIFIC_TEXT_CAPACITY_REVIEW/SCIENTIFIC_TEXT_OVERFLOW`，不为容量破坏专业术语。
先调整区域与行高；文字越界和碰撞保留 REVIEW。公式/图形容量、原图最小尺寸和科学关系仍是硬门禁。
`VISUAL_PLAN_UNSATISFIABLE` 要调整设计，不能删改科学内容或静默忽略失败。

### 4.3 ExplainViz 自动讲解图

默认 auto：常规 compile/build/generate 及四工具候选构建都评估机会，无需额外请求文件。
从当前页明确关系生成三个原生模板，先复用预留区域，再检测空白，最后有限尝试当前页正文区重排。
默认以主题主色衍生浅色填充区分层与步骤，剥离角加浅色扇区；名称标签保留，颜色不代表数值。
配色适配深浅背景，显式 print 风格保留单色线稿。
来源、完整文字、原字号、原字体、标题与 takeaway 保持门槛不降低；失败保留原页。
`--explain-viz-mode off` 显式禁用；高级 MCP 和四工具 start 对应 `explain_viz_mode`。

可选 `--explain-viz-request` 配置 allow_local_reflow、reserved_only、protected_slide_ids，或提供绑定源哈希的 Agent 提案。
输出原输入快照、实际 IR、explain_viz.json 和 QA 摘要；审计记录空白区域及对象 before/after 框。
草稿预览/预检不运行自动增强，正式候选默认执行。生成图仍须科学人审与原生验收。
字段与样例见 [ExplainViz 协议](explain-viz.md)，本轮验证见[记录](../../docs/explain-viz-auto-layout.md)。

## 5. 编译与候选

在 `Total-pipe/` 中先做无 PPTX 的布局检查，或直接生成候选：

```bash
python -m deck_compiler compile --ir <designed.deck_ir.json> --out <build-dir>
python -m deck_compiler build --ir <designed.deck_ir.json> --out <build-dir> \
  --officecli <officecli-path> --skip-native
# 若需在 PowerPoint 原生导出后一步生成每页高分辨率 PNG 预览（<build-dir>/slides_png/）：
python -m deck_compiler build --ir <designed.deck_ir.json> --out <build-dir> --render-png
```

统一入口 `python totalpipe.py generate <designed.deck_ir.json> --out <build-dir>` 使用同一构建流程，
默认生成候选；需要尝试原生渲染才加 `--native`。MCP 的 `totalpipe_compile` 仅编译布局和 QA，
`totalpipe_build` 生成候选和 QA，`totalpipe_review` 按需检查现有构建并导出截图。

默认提供方 `packer` 为受支持的平面正文建议几何，编译器执行文字适配、容量、原图尺寸与碰撞门禁。
递归区域、visual_plan、公式 / 行内公式、显式原生列表和原生图形页由编译器布局，记为
`COMPILER_OWNED`，不计作提供方失败。`layout_provider.json` 分别统计 packed / owned / fallback /
rejected；coverage 只计算可请求页面，全部 owned 时为 null。已请求但无提案或出错时才记录回退原因；
批量异常会按页重试，单页错误不使其它页丢失建议。visual_plan 不能被提供方覆盖，也不静默回退。
用 `--layout-provider compiler` 只运行编译器，外部提供方用 `module:factory`；旧 v26 模型已移除。
查看 layout 的 requested/selected 和候选失败原因，确认设计决定进入实际区域。
详见 [布局提供方](layout-provider.md) 与 [OfficeCLI 后端](officecli-backend.zh-CN.md)。

候选可作为普通生成任务的交付结果，但须标明状态与未解决项，不能称为正式 final。
FAIL 必须处理；WARNING 保留；REVIEW 需要相应审核。OfficeCLI `Text overflow` 警告估计记为 INFO，
保留原 issue 并检查实际页面，不据此删改科研内容。其他警告和错误不降级。`FORMULA_MISSING/FORMULA_CONTENT_MISMATCH`
表示原生公式缺失或结构改变，不能靠存在一个公式标签就当成功。

候选阶段可以逐项记录真实审核：

```bash
python -m deck_compiler qa --out <build-dir>
python -m deck_compiler ack-review --out <build-dir> \
  --reviewer '<审核者>' --note '<核对说明>' --ids <review-id>
python -m deck_compiler qa --out <build-dir> --include-acked
```

MCP 对应 `totalpipe_qa` / `totalpipe_ack_review`，后者传 reviewer、note、review_ids。
`qa_report.json` 保留全部 REVIEW 与 `ack: {by,at,note}`，`counts.REVIEW` 是原始总数，
`unacked_count` / `acked_count` 给出待复核与已签收数。默认 qa 视图隐藏已签收项。
`qa_acknowledgements.json` 跨重建保留未改变页面的记录，相关内容、几何或后端证据变化后失效。
候选笔记不代替下一节正式 final 的当前文件哈希审核。完整绑定与维护限制见[复杂页 QA](complex-page-qa.md)。

## 6. 正式 final：PowerPoint 验收与晋级

用户要求正式 final 时，验收对象始终为本次 `staging.pptx`：

默认四工具任务可在候选后按回复中的 `native.schema_path`，用 `totalpipe_advance(native=...)`
单独提交 render / review / ingest，原生 PDF、逐页 PNG/预览索引和 UI 复核结果直接回写当前 QA。
这复用现有候选，未重新编译 PPTX；自动导出不记录 UI review，科学 REVIEW 也不自动签收。
完整字段与手动 PDF 接入见[原生验收协议](agent-adapter.md#原生-powerpoint-验收接入)。
以下低层 CLI 路径继续保留，正式 promote 仍使用 CLI：

1. 在 Microsoft PowerPoint 普通/阅读视图逐页检查文字、公式、原图与图注、panel、字体、越界和碰撞。
2. 记录当前 staging/layout 哈希绑定的 UI review；PDF/HTML/截图不代替 PowerPoint 中的直接眼检。
3. 在同一次控制流程中导出当前 staging 的 `native.pdf`，绑定该 PDF 并重新验证。

```bash
python -m deck_compiler record-powerpoint-review --out <build-dir> \
  --reviewer <实际审核者> --slides all
python -m deck_compiler validate-native --out <build-dir> \
  --pdf <build-dir/native.pdf> --reviewer <相同审核者>
```

macOS / Windows 可尝试自动 PowerPoint 导出，也可在 UI 检查后手动导出并 validate-native。自动导出不代替
直接 UI review。不同版本的 PDF 或眼检记录不得复用；未做的平台验收如实注明。
source_figure、原图引用和图注须匹配；科学 panel 默认最小有效尺寸 220 CSS px，按协议显式
声明的下限也参与门禁，不能为排版静默降低。

若报告含 REVIEW，真实审核后提供当前文件绑定的 acknowledgement：

```json
{"artifact_sha256":"<staging sha256>","reviewer":"<审核者>","accepted_review_ids":["<全部已接受的 REVIEW ID>"]}
```

```bash
python -m deck_compiler promote --out <build-dir> --ack <review_ack.json>
```

没有 REVIEW 时可省略 --ack。只有结构检查、PowerPoint 原生证据、直接 UI review 和所需
acknowledgement 全部对应当前文件，才生成 `final.pptx`。手改 staging 后旧 QA、PDF 与审核记录失效。
科学审核不能由“截图看起来正常”自动清零。

## 7. 开发回归

需要验证实现时，在 `Total-pipe/` 运行编译器测试，在 `Total-pipe/pwf2rpa/` 运行桥接测试：

```bash
python -m unittest discover -s tests -v
```

RPA 自身的变更在 `research-ppt-assistant/` 运行 `npm test`；布局库变更再运行
`npm run audit:layouts`。公式回归样例可直接构建：

```bash
python -m deck_compiler build --ir examples/formula.deck_ir.json \
  --out <formula-build-dir> --skip-native
```
