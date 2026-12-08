# Total-pipe：Deck IR 编译与 Agent 接口

本目录包含 Deck Compiler、确定性布局提供方、pwf2rpa、Schema、示例和总调度 Skill。
完整论文流程还使用同级的 `PaperWorkflow/` 和 `research-ppt-assistant/`。

**组件、版本来源和全流程入口见 [AI 工程索引](../docs/README.md)。**
插件清单版本为 `3.3.0+codex.20261021203000`；MCP 握手版本为 `3.2.0`，
编译器 Python 模块仍声明 `2.4.0`。输入 Deck IR 为 `schema_version: "2.0"`，
可选 layout tree 支持 `1.0 / 1.1 / 1.2`。这些版本属于不同对象。

## 入口与职责

| 入口 | 用途 |
| --- | --- |
| [total-pipe-agent Skill](skills/total-pipe-agent/SKILL.md) | 调度题目、论文或已有产物。题目入口由 Agent 自拟内容与页面，再由 PageScene 生成可编辑 PPTX |
| [total-pipe-deck Skill](skills/total-pipe-deck/SKILL.md) | 由 Agent 调度 PWF → Story → pwf2rpa → RPA → page_design → Deck IR → Design → 编译 / 验收 |
| `python -m deck_compiler …` | 从已有 canonical Deck IR 开始，执行设计提案校验、布局编译、PPTX 构建及验收门禁 |
| `python totalpipe.py …` | 编译阶段的简化 CLI：generate、validate、preview、quality、template-merge、verify、discover-fonts |
| `python -m agent.mcp_server` | 默认四工具入口 [.mcp.json](.mcp.json)，服务名 `total_pipe`；[用法](docs/agent-adapter.md) |
| `python -m deck_compiler.mcp_server` | 低层 Total-pipe stdio MCP，配置为 [.mcp.advanced.json](.mcp.advanced.json)，服务名 `total_pipe_v3` |
| `python -m pwf2rpa …` | 在 `pwf2rpa/` 中运行，转换已有 workflow / Story；详见 [适配器说明](pwf2rpa/README.md) |

Deck Compiler 负责最终区域、文字与公式尺寸、几何约束和结构化反馈，使用 OfficeCLI 写入 PPTX。PageScene 使用 python-pptx 写入显式页面对象。
PageScene 的[学术版型](docs/page-scene.md#照片提取的学术版型)支持按证据矩阵、并列图证、局部放大、工艺分阶段等叙事关系选择可编辑骨架。
默认 Agent 的 RPA 阶段仅规范化内容，页面方案由独立 page_design 决定；RPA 独立 CLI 仍可做模板规划。
Story 2.0 将科学断言与叙事段落分开，scientific_review 后由页面设计1.3分别声明所有权和复用；
页面源文案实际审读后绑定 content_projection，原生caption及论文图号按语义实现；
编译器分别检查完整记录归档、批准文案和可见页面对象。旧协议保持原行为。见[内容契约](docs/content-projection.md)。
已有 canonical IR 的局部布局/裁图补丁可先调用同一编译器预检，失败保留旧候选；通过后仍执行完整构建
与 QA，详见[局部修补协议](docs/agent-adapter.md#局部修补与布局预检)。
IR 草稿可用四工具的 `advance.preview` 选页渲染：实际查看 PNG 后再修改源 IR，未变页复用缓存；
它不接受 IR、不改候选或正式 QA，也不替代 PowerPoint 原生验收。见[选页渲染](docs/agent-adapter.md#ir-选页渲染与看图修订)。
`packer` 是默认布局建议提供方，也可选 `compiler` 或外部 `module:factory`。
它只接管受支持的平面正文建议；递归区域、视觉计划、公式、显式列表与原生图形等页面由编译器布局，
逐页记为 `COMPILER_OWNED`，不计作提供方回退。状态和 coverage 定义见[提供方协议](docs/layout-provider.md)。
旧 v26 扩散模型已移除，当前运行无需 torch。

## 环境

完整论文流水线使用 Python 3.12+ 和 Node.js 22+。Deck IR 构建需 OfficeCLI 1.0.152+，题目入口的 PageScene 构建使用 Python 3.12+ 和 [requirements.txt](requirements.txt)。
正式原生验收需 macOS / Windows 的 Microsoft PowerPoint。
PDF OCR、字体、可选数学度量和安装命令见 [环境清单](环境清单.md)。

## 从题目生成 PPTX

在本目录运行 `python -m agent start --source-kind topic --source "为什么二分查找更快" --out-dir /abs/output`。
按返回的 `next_action` 自拟页面设计并实现 PageScene。题目入口无需论文、证据包或 RPA。
[四工具题目入口](docs/agent-adapter.md#从题目开始)

## 从 Deck IR 编译

在本目录执行；尖括号参数替换为实际路径：

```bash
python -m deck_compiler capabilities

python -m deck_compiler visual-prompt --ir <deck_ir.json> --out <visual_prompt.json>
# Agent 阅读完整提示包，生成绑定当前 IR 哈希的 visual_proposal.json
python -m deck_compiler apply-visual-plan --ir <deck_ir.json> \
  --proposal <visual_proposal.json> --out <designed.deck_ir.json>

python -m deck_compiler compile --ir <designed.deck_ir.json> --out <build-dir>
python -m deck_compiler build --ir <designed.deck_ir.json> --out <build-dir> \
  --officecli <officecli-path> --skip-native
```

已完成整套设计的 IR 可直接 compile / build。Design 默认必做；漏做时返回
`VISUAL_DESIGN_REQUIRED` 和完整提示包。提案只改变 presentation；相对资源路径要求新 IR
与源 IR 同目录。简化构建命令为：

```bash
python totalpipe.py generate <designed.deck_ir.json> --out <build-dir>
```

该命令接收已有 Deck IR，默认生成候选。上述开发构建的 `--skip-native` 须在正式晋级前补验收。

### 快速运行已带设计的样例

```bash
python -m deck_compiler build --ir examples/inline-math.deck_ir.json \
  --out build/inline-math --officecli officecli --skip-native
```

此样例有三页，覆盖行内文字 / 根号 / 指数、行内矩阵与独立公式、原生表格。
样例字体名会按当前系统解析，字体替代和数学近似测量会进入 REVIEW。

另有[复杂混排单页样例](examples/complex-mixed/README.zh-CN.md)，包含可直接打开的
[PPTX](examples/complex-mixed/complex-mixed.pptx)、canonical IR 和参考图片。
它将图片网格、边框面板、短原生列表、矩阵、行内根式 / 指数和由 22 个原生路径组成的光子芯片图案放在同页。

```bash
python -m deck_compiler build --ir examples/complex-mixed/complex-mixed.deck_ir.json \
  --out build/complex-mixed --officecli officecli --skip-native
```

## 构建产物与验收

| 文件 | 含义 |
| --- | --- |
| `deck_ir.json` | 本次构建冻结的科学内容输入 |
| `explain_viz.source.deck_ir.json`、`explain_viz.json` | ExplainViz 原输入归档、原目录基准、逐页决策、对象位置变化与源/输出哈希；QA 内另有 explain_viz 摘要 |
| `layout.json`、`layout_provider.json` | 最终几何、文本契约、提供方采用 / owned / 回退 / 拒绝记录及覆盖率 |
| `derived/` | 从输入派生的规划、资源清单与 QA expectation |
| `layout_feedback.json` | 绑定 IR 哈希的组件尺寸错误及上游修订建议 |
| `candidate.pptx`、`staging.pptx` | 可编辑候选与字节一致的验收副本 |
| `qa_report.json`、`officecli_issues.json` | 统一 QA 和保留的 OfficeCLI 原始问题 |
| `qa_acknowledgements.json` | 候选逐项审核笔记，按未变化的页面证据保留；不替代正式 final 审核 |
| `powerpoint_review.json`、`native.pdf`、`native.json` | 当前 staging 的直接 UI 检查与 PowerPoint 原生证据 |
| `native_preview.json`、`native-preview/` | 绑定当前 PPTX/PDF 的逐页 PNG、contact sheet 和预览 HTML；不证明 UI 眼检 |
| `final.pptx`、`state.json` | 完成验收 / REVIEW 审核 / promote 后的交付及状态 |

修改页面从 canonical Deck IR 开始；派生文件由编译器重建。
四工具候选可按 `native.schema_path` 用 `advance.native` 执行 render / review / ingest；复用现有 PPTX，
同步原生 PDF、全页预览、实际 UI 复核与 QA checkpoint。字段及失败恢复见[原生验收协议](docs/agent-adapter.md#原生-powerpoint-验收接入)。
候选可以交付并注明未解决项；正式 final 按 [使用说明第 6 节](docs/USAGE.zh-CN.md#6-正式-finalpowerpoint-验收与晋级)
完成逐页 PowerPoint 检查、PDF 绑定及 REVIEW acknowledgement，再 promote。
OfficeCLI `Text overflow` 警告估计记为 INFO，真实效果需看实际页面。
候选用 `python -m deck_compiler qa --out <build-dir>` 查看待复核项，真实审核后用
`ack-review --out <build-dir> --reviewer '<审核者>' --note '<核对说明>' --ids <review-id>` 逐项签收。
原始 REVIEW 总数保留，摘要另给 `unacked_count` / `acked_count`；完整规则见[复杂页 QA](docs/complex-page-qa.md)。

## 当前能力与协议

- [ExplainViz 自动讲解图](docs/explain-viz.md)：默认 auto；预留槽位、自动空白检测、正文区有限重排与跟随主题的图示着色，源文件不变，审计记录对象位置变化。可用 `--explain-viz-mode off` 禁用；[本轮实现与验证](../docs/explain-viz-auto-layout.md)。
- [独立公式与矩阵](docs/deck-compiler-v2.md#formulas-component-formula)：原生 OMML、分式、根号、上下标、密集单双栏推导。
- [行内公式与自动下标](docs/inline-math.md)：正文、标题、结论、图注和表格文字格自动排版 `V_OUT`、`V_G` 等下标，混排容量按片段宽度及基线上下需求计算。
- [原生列表](docs/native-lists.md)：单条和多条正文可使用无序图标或连续编号，支持逐 block 样式、颜色和起始编号。布局按完整条目测量。
- [四向图注与正文](docs/content-projection.md)：图片、流程图和独立公式可在布局树中绑定上、下、左、右的说明文字。
- [可检索的脚本示例库](examples/library/README.md)：页面设计阶段可按讲解关系查构图，IR 阶段可按批准设计查实现。涵盖 A/B 路线、原图导读、公式讲解和机制假设等。
- [图片来源](docs/deck-compiler-v2.md#figure-provenance-paper-generated-and-reference-images)：paper / generated / reference；用户参考裁图记录 reference_source，无需伪造论文图号或添加示意图图注。
- [复合区域](docs/composite-layouts.md)：RPA 子布局检索 / 组合 / 自动选型，Deck IR 递归分配 columns、stack、panel、image_grid。
- [复杂页 QA 与维护](docs/complex-page-qa.md)：stack 显式对齐、间隙上限 48 px / 居中 56 px、15% 留白反馈、合法相对权重与增量候选签收。
- [边框容器](docs/framed-containers.md)：panel 原生描边、填充与标题色带；独立 takeaway 框选；内边距、描边与完整内容共同测量。
- [原生科研表格](docs/native-tables.md)：layout tree 1.1、多级合并表头、跨行跨列与公式格。
- [原生数据图](docs/chart-ir.md)：`composition.charts` 与 layout tree `chart` 叶子；折线 / 柱状 / 散点、线性 / 对数轴、误差棒、图内标注；`basis` 区分证据图与示意说明。
- [页面设计阶段](docs/agent-adapter.md#页面设计阶段page_design)：RPA 之后由独立子代理引用 Story，交代原图、自绘元素、排布与讲解走读；1.1 不再重写科学正文，设计说明可自由组织，IR 负责实现。
- [流程与 DAG](docs/native-graphics.md)、[机制 / 架构 / 路径](docs/native-components.md)：原生对象、连接符和贝塞尔曲线；机制关系边可带 `basis`（evidence / hypothesis / explain）。
- [整套视觉设计](docs/scientific-visual-planner.md)：保留完整科研术语，文字超容量按 preserve-terms 生成候选及 REVIEW。

旧平面 IR、layout tree 1.0 和未启用行内公式的文字仍兼容。
文字容量例外允许保留全文；公式真实宽高、图形可读性和原图尺寸门禁继续执行。

完整操作见 [USAGE.zh-CN.md](docs/USAGE.zh-CN.md)，协议导航见[当前文档索引](../docs/README.md)。
旧开发计划和验收记录统一保留于[历史归档](../docs/archive/README.md)，不作为当前操作步骤。

普通构建将纯文字页列为 `TEXT_ONLY_PAGE` REVIEW。脚本如需强制每页有图、表、原生图形或独立公式，可对 `build` 显式使用 `--require-visuals`。
