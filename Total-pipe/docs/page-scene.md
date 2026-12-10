# PageScene：显式页面场景与原生页面验收

PageScene 已接入 Agent job。题目模式默认使用 PageScene，论文模式可在启动时选择。
论文入口默认的 `page_mode=deck_ir` 保留完整 Deck Compiler / OfficeCLI 对象模型。

## 为什么加这一层

旧路径：

```
page_design(散文) -> Deck IR(layout_tree) -> compiler 分配区域 -> 整篇 QA
```

问题是页面设计只给意图，compiler 要猜几何；等整篇 candidate 出来才发现文字叠压。
PageScene 路径：

```
page_design -> PageScene(显式 bbox) -> python-pptx 原生渲染
            -> 单页 PowerPoint PNG -> 修改/接受 -> candidate -> native QA
```

论文模式的页面文案来自已批准的 `page_design.display_copy`。Story 和证据仍然是科学权威。
绑定器检查批准文案、证据归属和数字。

## 启动与阶段

### 题目模式

```text
intake → page_design → page_scene → build → candidate_ready
```

从 `totalpipe_start(source_kind="topic", source=<题目文本>, out_dir=<绝对路径>)` 开始。
Agent 自行确定内容与页面设计，按需搜索示例库，提交 [题目页面设计](../agent/schemas/topic-page-design.schema.json)。
PageScene 保持设计的页 ID 和顺序，文案、表格、图表数据和公式可直接填写或细化，
也可引用设计中的文案。相对图片路径按草稿目录解析并进入检查点。

题目页可选标题、take 和讲稿。页脚默认关闭，显式启用时只显示页码。保留边界、基本字号、文本碰撞、
对象与资源校验及 PPTX 包检查。题目模式的 QA 将科研表达门禁标为 `SKIP`，页种、公式、列表和图表由作者按题目选择。
草稿与候选分别沿用 `scene_preview` 和 `advance.native`。[完整题目入口](agent-adapter.md#从题目开始)

### 论文模式

```text
totalpipe_start(page_mode="page_scene", ...)
```

进入路径：

```text
intake -> queries -> evidence -> model_selection -> story_prompt -> story
       -> scientific_review -> rpa -> page_design -> page_review
       -> page_scene -> build -> candidate_ready
```

- `page_mode=page_scene` 跳过 `deck_ir`、`design`、`visual_design`。
- `page_mode=deck_ir`（默认）跳过 `page_scene`，原有流程和全部对象能力不变。
- 导入已有 Deck IR 时使用 `page_mode=deck_ir`。

`page_scene` 是 agent artifact：`next_action` 给出
`work/page_scene_prompt.json`、`work/page_scene_task.md`、PageScene Schema 和输出路径
`work/page_scene.json`。最多 4 次不同稿件的修订额度，与旧 IR 的 3 次预算独立。

## 论文模式的绑定门禁

接受 `page_scene` 时执行 `page_scene_binding.bind()`：

- 页数与页 ID/顺序必须与批准 `page_design` 一致；
- `title_ref` / `take_ref` 和对象 `copy_ref` 必须解析到 `copy_bindings`；
- 字面标题/结论必须与批准文本逐字一致，否则 `PAGE_SCENE_COPY_DRIFT`；
- 正文、列表项、形状文字、表格单元格、公式和图表的标题/轴标签/类别/系列名，也逐项匹配
  本页批准的 `display_copy`；`section` 可匹配批准的同名字段或本页文案。跨页引用不能引入本页
  未批准的文案，`text` 与 `copy_ref` 同时存在时必须一致；
- `content_map` 标记为 visible 的 copy carrier 必须在页面上真正出现；
- `evidence_refs` 只能使用该设计页 Story item 已拥有的 EV；省略时自动继承；
- 正文/标题/结论中未在页面设计、Story 或证据库登记的阿拉伯数字会被拒绝；
- 图片路径相对提交文件解析，接受后固化为绝对路径并写入 checkpoint，源图变化会使旧页失效。

没有 `display_copy` 的旧设计以该页标题、结论及 `items/context_items.text` 为文案权威。
需要新增标签、图注或改写文字时，先修改页面设计并重新审读，不能在场景层添加断言。
检查覆盖实际渲染的文字；把 `copy_ref` 挂在图片等不显示该文字的对象上不能履行可见义务。
讲稿 `notes` 不计入可见文案。

提交文件可以直接是 `work/page_scene.json`，也可以是 `work/` 下的其他草稿。无论路径是否相同，
接受后均将规范化场景写入 `work/page_scene.json`，包含工具生成的 bindings、provenance 和绝对图片路径。

`work/page_scene_binding.json` 保存设计哈希、每页 required/used copy 与 evidence 绑定，
供后续审计；讲稿只写 `page.notes`，不进入投屏对象。

`page_scene` 也接受 recipe 页：`{id, recipe, slots}`。binder 在原有校验之前用
`agent/page_recipes.expand_page()` 展开；slots 中的 `{"copy_ref":"P1.take"}` 先解析成
批准文案。展开后仍走同一套标题/结论、可见 carrier、数字和几何门禁。
recipe 的标签、图注和默认文字也须来自本页批准文案；recipe 本身不授予新增文案权限。

## 原生对象

页眉是统一的视觉系统：`default` 页眉按需绘制章标、主标题与可选导语线（可通过 `hide_take_band: true` 关闭）；使用具名非 AI `chrome`（如 `cn-lab-blue`、`cn-defense-centered`、`cn-defense-nav`、`cn-lab-crimson`）时**不应在标题下方机械堆叠浅蓝/浅灰长句子总结带**，优先直接进入主图/表格，或采用“上证下结”在页面底部用蓝色虚线框给出总结。
可选 `title_emphasis`/`take_emphasis` 给关键词加粗/强调色。正文对象不要重复画页眉。
`text` 支持 `emphasis`/`emphasis_color`（推荐 `#D92121` 句内红字高亮），用于在批准文案内标出关键词，不改变文字内容。
视觉风格以纯白画布、克制结构线和小标签为主；深色只用于小标签/徽章或主栏头，不用大面积深色横幅或近黑卡片承载正文。

PageScene 0.1 当前支持：

- `text`：标题/正文/标签/图注/注释，支持 `copy_ref`、`emphasis`。`V_OUT`、`V_G` 等直接写作原生 OMML 行内公式，正文也支持 `$...$` 和 `\(...\)`。列表、带文字的形状和表格单元格同样识别裸写下标。见 [行内公式](inline-math.md)；
- `list`：**多级原生列表**，0–3 级、原生项目符号（`dot|dash|square|square_sm|diamond|hollow_square|check|arrow|none`）与自动编号（`number|number_paren|roman|alpha|alpha_lower|circle_num|circle_num_outline`）、
  逐项字号（`>= 16 pt`）/粗细/颜色、`bullet_color`、行内公式、原生段落；
- `chrome` / `open_list_blocks` / `logic_layout_guide`（`agent/chrome_presets.py`）：12 套具名页眉页脚、26 条逻辑选型规则及 32 套学术图文/列表积木。设计与场景阶段均通过 `optional_design_menu` 提供；CLI 可用 `python -m agent.chrome_presets list|blocks|logic|showcase`；
- `group`：**嵌套容器**，子对象 box 相对 group，递归渲染；
- `image`：论文图/参考图，保持比例，支持 contain/cover；
- `shape` / `line`：矩形、圆角、椭圆、箭头、连接线；`line` 的 `box=[x, y, w, h]` 与其他对象语义一致，从 `(x, y)` 画到 `(x+w, y+h)`（允许 `w=0` 或 `h=0`），任意方向/反向折线或箭头可直接传 `points=[x1, y1, x2, y2]`（设 `points` 时可省略 `box`），`arrow_end: true` 设原生末端箭头；
- `table`：原生表格，支持表头色、强调行、列宽、逐行高度与分组；
- `path`：**原生 DrawingML 贝塞尔路径**，`view_box` + 绝对 `M/L/C/Q/Z` 命令；
- `formula`：**原生 OMML 公式**，`copy_ref` 可引用已批准的独立 `$...$` 文案。绑定后 `latex` 经 `totalpipe_layout.formula` 解析；
- `chart`：**原生可编辑数据图**，line/bar/column/scatter，带轴标题、图例和图内数据；
- `page.notes`：原生演讲者备注。

旧 `deck_ir` 路径继续保留 Bezier / Path IR、OMML、Chart IR、EViz、流程图、矩阵、
嵌套 container、边框设备和完整 OfficeCLI 对象模型。PageScene 不宣称已经覆盖 EViz
自动讲解图和完整 graphic component 编译器；这些复杂页继续使用默认 `deck_ir`。

## 照片提取的学术版型

在 13.333 × 7.5 in 画布中先以 `chrome_body_box(spec, page)` 取得安全正文区，
再调用 `build_open_list_block(id, box, ...)` 得到 `page.objects`。其它正文对象仍可按页组合使用。

| 页面逻辑 | 积木 | 参数和适用范围 |
| --- | --- | --- |
| 工况 × 样品或指标，逐行或逐列比对 | `evidence-matrix` | `rows=[{label, figures, items}]`。同列等宽对齐，最多 3 行 × 4 主列。可在 `layout_options` 提供 `headers`、`figure_weights`、`placement="right"|"row"|"bottom"` 和 `tag`。右侧判读可用 `readout_fraction` 占正文宽的 24%–36%（默认 29%）。逐行判读写入每行 `items`，共享判读用积木的 `items` 和 `conclusion`。 |
| 两三方案各有对应图证和独立读图 | `parallel-evidence-columns` | `columns=[{title, figure, items, bullet_style, color}]`，可加通栏 `conclusion`。 |
| 由全图中的明确选区引到放大证据 | `figure-detail-callout` | `main_figure`、`inset_figure`、`items`，可设 `layout_options.focus={box:[x,y,w,h], kind:"oval"}`。选区以主图可见区为分母，0–1；设 `aspect` 以排除 contain 留边。 |
| 多工艺阶段，每阶段再展开若干截面帧 | `staged-process-lanes` | `stages=[{title, text, figures}]`，2–5 阶段、每阶段 1–6 帧。可用 `text` 增加同行判读，`layout_options.legend` 用于共享图例。 |
| 里程碑或当前状态定位到相应读图 | `milestone-timeline` | `milestones=[{label,text,state,figure}]`，状态 `done|current|pending`，2–11 个节点，带图最多 6 个。可将轴置顶或底，纯里程碑轴可居中。用 `main_figure`、`items` 承接当步图文。 |
| 一个核心对象连接多项用途或验证维度 | `hub-and-spoke` | `main_figure`、`columns=[[{title,text,figure}], [...]]`；每侧 1–3 个要点，可配整页 `conclusion`。 |
| 同一标牌归组图证与要点 | `dashed-badge-groups` | `groups` 内可用 `figure`、`dash:false`、`tag_align:"left"`。原有文献与要点清单格式仍可用。 |
| 条件不同，下一步动作不同 | `taxonomy-branch-list` | 用 `root_label` 与 `branches=[{condition,text,children}]` 描述决策；`children` 可含若干 `{condition,text}`，两级最多 8 个终点。已有分类 + 年份模式继续使用 `pairs`。 |

单图槽接受 `{path, caption, source, placeholder, fit, aspect}`，也可在 `image.path` 提供图片。
`path` 是正常的 PageScene 图片路径，缺省时渲染可识别的原生虚线框。默认使用 `contain`。
需要引线对应实际图像边界时提供宽高比 `aspect`；`cover` 时用裁剪后的可见区定位。
正文和列表按实际字宽、缩进、行数及段后距紧贴文本，默认 17.5 pt，容量不足时扩大栏宽或拆页。
传入 `font` 应与场景的 `theme.font` 相同。长图名超过 30 字按正文级字号处理，
蓝色出处可保留短图注字号。列表项若用 `copy_ref`，同时提供完全一致的批准文案以计算折行。
`wrap_lines` 保存换行几何，保持绑定的原始文案。显式行内公式保留原 TeX，由 PowerPoint 完成最终换行。

新增 `cn-academic-numbered-band` 使用左实心章号、右上机构位、实绿或橄榄底栏与独立页码格，
可设 `chrome_options.section_number`、`chapter_color`、`footer_bar_color`、`page_cell_color`、
`logo_right` 或 `org_right`。 `cn-lab-crimson` 保留砖红分割线和渐变底栏，可加右上 `logo_right`、
左下 `logo_footer` 及页级 `subtitle`。 `cn-defense-nav` 可用
`nav_active_style:"solid"`、`nav_active_color`、`nav_separators:true` 做实心反白导航。
科研字体和强调可沿用红标 `#890101`、浅蓝定位条 `#DAE3F3` 与墨色正文 `#182738`。
第一批的深红小节牌、证据栏头和骑边标牌采用可编辑的圆角矩形，圆角半径取短边约 16%。
独立标牌按标牌文字的实际字宽定宽，矩阵与并列图证的栏头仍对齐图槽。页眉章号块、页脚底带与通栏结论条沿用直角。

从 `Total-pipe/` 生成九页高密度演示，包含 3×3 图证矩阵、4×4 工艺图链、长读图列表及虚线槽：

```powershell
python -m agent.chrome_presets showcase --suite photo-layouts --out builds/photo-layouts
python -m agent.page_scene_qa check --spec builds/photo-layouts/photo_layouts_showcase.page_scene.json
```

### 第二批学术页眉与排布

`cn-defense-section-tab` 保留贴顶蓝斜边章签和向白淡出的浅色带。章签带约 0.74 in 高，主标题从 1.64 in 起排。
`cn-defense-title-band` 使用 0.81 in 高的实色通栏；设置 `header_variant="gradient"` 后在左端保留白底章号并改用蓝渐变。
`cn-crimson-chevron-header` 使用贴左深红箭章、同轴标题和深红底线。三个 chrome 均支持 `section_number`、
`chapter_color`、`org_right` 或 `logo_right`。长标题用 `title_lines=2` 预留双行并同步下移
`chrome_body_box(spec, page)` 给出的正文起点。正文判断条在该起点以下单独计高。

| 叙事关系 | 积木 | 主要参数 |
|---|---|---|
| 三阶段对照两至四条路线 | `phase-method-matrix` | `phases=[标签,标签,标签]`；`columns=[{title,transition,method,items,figures}]`；`layout_options.focus_column` 以零为起点。 |
| 组件依赖与反馈 | `linked-feedback-panels` | `panels=[{id,area,title,figures,items,steps}]`；`area=[x,y,w,h]` 为引导条以下的可用区归一化坐标。`links=[{from,to,via,label,label_at,color,dash,arrow}]`，端点为 `[区域 ID,边,边上分数]`，折点 `via` 与标注 `label_at=[x,y,w]` 用同一归一化坐标。 |
| 多份证据组成综合判断 | `evidence-composition` | `columns=[{title,figure,text,result}]`；可设 `layout_options.operators` 和 `mode="validation"`；`result={title,text,figure}` 提供独立验收项。 |
| 并列风险、进度或验收表 | `decision-tables` | `tables=[{title,intro,rows,col_widths,group_rows,accent_rows,outline_rows,severity}]`；可加独立的 `rows=[{difficulty,action}]`，逐列匹配难点与举措。 |

- `parallel-evidence-columns` 支持 2–4 列、`column_weights`、`header_style="riding"`、
  骑边标牌可选 `riding_shape` 为梯形、圆头（`pill`）或斜边（`slanted`）。
  `order="text-first"` / `"figure-first"`。各列用 `figure_rows=[[图,图],[图]]` 和可选 `question` 生成先图后问。
- `hub-and-spoke` 可用 `main_figure.figures` 放中心图组，`layout_options.modules=[{title,text,figures}]` 放底部子系统；
  左右 `columns` 中的短项可带 `relation`。中心、两侧角色和底部模块共用原生线。
- `milestone-timeline` 可用 `layout_options.phase_columns=true`。各节点的 `span`、`metric`、
  `figure` 或 `figure_rows` 共用同一列。大号阶段标记为原生形状，列表内符号继续走原生编号。
- 决策表使用 16 pt 及以上的测量行高。`type="table"` 可用 `row_heights`（in，条数与行数一致）、
  `cell_colors={"1,2":"#8D0000"}`（行、列均从零起）与 `group_rows=[[1,2]]`（第一列的含端点数据行范围，后续合并单元必须为空）。
- 小图可传 `path` 或 `image.path`。缺图时保留虚线示意，真实图不加底色。定位带、骑边梯形、圆头阶段签和方向连接保留其实际语义。

```bash
python -m agent.chrome_presets showcase --suite defense-layouts --out builds/defense-layouts
python -m agent.page_scene_qa check --spec builds/defense-layouts/defense_layouts_showcase.page_scene.json
```


### 跨场合检索与自由组合

按页面要讲的关系找积木，按标题、章号和机构位的处理方式另选 chrome。同一条积木可用于课题申报、组会、工程评审、交付和成果申报。逻辑菜单中的 chrome 是一组搭配范例，也可换另一套或设为 `none`。

```powershell
python -m agent.chrome_presets resources "课题申报 团队分工"
python -m agent.chrome_presets resources "工程评审 团队分工"
python -m agent.chrome_presets resources "条件保障" --kind composition
python -m agent.chrome_presets resources "证据合成" --kind block
python -m agent.chrome_presets resources "浅渐变" --kind chrome
```

`resources` 同时索引积木、页眉、组合条目和排布细节。可通过 `--kind` 缩小对象类型，场合词只辅助排序。设计阶段从 `optional_design_menu.shared_layout_search` 读取入口和组合目录。组合条目用 `parts` 引用现有积木及原生对象，用 `layout` 说明槽位、排列和符号，可组合或局部采用。

| 可复用结构 | 用法举例 |
|---|---|
| 负责人、凭证与分工 | 课题申报的团队页、工程启动会的职责页 |
| 需求、平台与就绪证据 | 实验条件保障、交付前设备或环境核查 |
| 主张、案例与独立评价 | 成果申报、工程方案验证与产品项目评估 |
| 阶段任务、证据与资源 | 申请经费排期、季度实施计划与里程碑 |
| 实践案例与覆盖范围 | 推广前景、部署进展、案例复盘 |
| 正式封面与署名层级 | 课题申报、评审开场、跨机构项目介绍 |
| 双源瓶颈与共同问题 | 立项设问、工程诊断、产品问题定义 |
| 已完成与在研成果对照 | 季度复盘、课题进度、交付评审 |

`--kind pattern` 检索可嵌入任一页面的细节。条目的 `category` 标明形状、对齐或列表，`layout` 给出设计约束；有 `options` 的条目给出可复用的积木选项或原生对象片段。页面自身仍决定所需栏目和内容。

```powershell
python -m agent.chrome_presets resources "申报 骑边标牌" --kind pattern
python -m agent.chrome_presets resources "工程评审 图注对齐" --kind pattern
python -m agent.chrome_presets resources "原生列表" --kind pattern
```

细节目录覆盖骑边标牌、阶段圆与时间刻度、跨区折线、图注基线、同页双列索引、两级原生列表，以及页眉与首块之间的空间。



### 主视觉形状与引导构图

以下条目也可用 `resources "关键词" --kind pattern` 查找。五种带 `options.builder` 的主形状可直接生成原生 PageScene 对象。调用者指定实际放置区，文本、原生列表与图独立加入。标题、形状与内容区按正常 PageScene 门禁量测。

| 检索名 | 主形状 | 建议的 `box`（在 13.333 × 7.5 in 示例页中，可平移） |
|---|---|---|
| 一标题分三 | 短实心题头与两侧直角支线 | 标题和连接线带约 12.2 × 1.25 in，居中栏在蓝题头下方 |
| 中心圆盘 | 双圈与六个可编辑端点 | 中部约 3.40 × 2.68 in；圆径取可用空间，归一后保持正圆 |
| 四方菱形 | 左右两枚原生路径围出空心菱形，下端留白缝 | 中部约 3.80 × 3.38 in，四组图证放在斜带外侧 |
| 中心环形分三 | 三枚独立原生扇环和留白内芯 | 约 2.58 × 2.58 in；标签与内芯文字分开编辑 |
| 开放式缺边矩形 | 上缘圆角盖、断开的浅侧线、两竖标、中央短底签 | 主要构图区约 12.4 × 4.25 in；统计条放在构图区外 |

```python
from agent.visual_anchors import build_visual_anchor

objects = build_visual_anchor("three-sector-central-ring", [5.38, 2.06, 2.58, 2.58])
# 把 objects 放入页面的 objects，并分别添加扇区标签和中心标题。
```

还有八种在同一目录可复用的排布，包含图证等式、对向箭头汇聚、蛇形跨行、共享图带、左阶段轴、上三下二系统、双图互控以及切角辅栏。这些条目说明如何组合已有积木和原生对象。


## 页级原生预览

在 `page_scene` 阶段：

```json
{"job_id":"<job_id>","scene_preview":{
  "artifact_path":"/absolute/job/work/page_scene.json",
  "page_ids":["P5","P6"]
}}
```

CLI：

```powershell
python -m agent advance --job-id <job_id> --scene-preview request.json
```

它在预览目录绑定已审读文案、公式引用及图片，再渲染选中页，返回 PowerPoint PDF/PNG、`issues` 和 contact sheet；不写
`work/page_scene.json`、不推进阶段、不消耗修订额度、不改变 candidate。PNG/PDF 检查
不等于 PowerPoint UI 验收。

独立快速检查仍可用：

```powershell
python -m agent pagespec-check --spec work\page_scene.json
python -m agent pagespec-preview --spec work\page_scene.json --page P5 --out-dir work\previews\P5
```

## 构建与原生验收

`build` 在 `page_mode=page_scene` 下直接调用 PageScene renderer：

- 写出 `build/candidate.pptx`、`build/staging.pptx`；
- 写出 `build/page_scene.json`、兼容的 `build/layout.json`、`build/deck_ir.json`；
- `build/qa_report.json` 使用 `checks.backend=page_scene`；
- 结构 QA 检查 ZIP/XML、画布 1280×720 px、备注、背景、图片/表格/图表数量；
- 不使用 fake Deck IR layout 冒充编译器测量，也不要求 OfficeCLI。

候选后仍可用 `advance.native`：

```json
{"operation":"render","artifact_sha256":"...","layout_sha256":"..."}
```

PageScene native 分支用 PowerPoint 导出 PDF，再按 PageScene box 检查页数、文字越界、
正文区域文字、列表完整性、正文最小字号（与 PageScene 统一的 `16 pt` 门禁）和字体替换；
结构 QA 校验图片数时同步计入页眉页脚渲染的 `logo_right` / `logo_footer`。
生成 `native.pdf`、`native.json` 和逐页 PNG contact sheet。`review` / `ingest` 仍要求实际 PowerPoint UI 审阅和显式 slide IDs。

## 论文模式的密度门禁

`pagespec-check` / job 接受时检查：

- 标题 ≤28 字符，take ≤68（首页 110）；
- 每页扁平对象 ≤14；
- body 文本块 ≤4，body 字数 ≤260；
- 图片/表格/图表 ≤3；
- body ≥16 pt，list ≥16 pt，label ≥11 pt（超过 30 字的非 SVG label 自动按 body ≥16 pt 计入并校验，防止用 label 规避正文与原生列表字号），caption ≥8.5 pt，formula ≥14 pt；
- 所有 box 在页面内，正文文本不重叠；
- 图片存在，表格至少 2×2，图表 series/categories 一致。
- `svg_diagram` 导入页标记 `svg_import=true`：对象上限放宽到 80，且不做文本碰撞门禁
  （复杂示意图的文字/标注位置由预览实际检查）；普通页仍是 14 对象。

它不做文字高度测量。真正的截断、重叠、字体替换和图片裁切由 `scene_preview` /
native PDF + 人工检查。

`page_scene_qa.expression_report()` 另外给出正向表达指标：`text_only_pages`、
`card_area`、`inline_math`、`list_styles`、`native_move_pages`；`expression_gate()`
把它们收成 PASS/REVIEW。它用于 recipe pilot 和后续正门禁，不替代 scientific/content
review；大面积填充形状会被计入 `card_area`，所以“卡片化”不是靠提示词，而是可测量的。
build 的 `qa_report.json` 写入 `expression` 与 `expression_gate`。6 页及以上的 PageScene
现在把 gate REVIEW 转成 `PAGE_SCENE_EXPRESSION_GATE` FAIL；1–5 页短 deck 只报告不阻断，
避免把最小测试页误杀。

## 18 页回归

`prototype/p0_scene/deck18.json` 仍是页面层回归样例：

- `pagespec-check`：18 页 PASS；
- `page_scene_build.build`：18 页 candidate，QA PASS；
- PowerPoint 原生导出：18 页；
- `officecli validate`：通过；
- P17 使用 native 多级无序列表 + nested group。

该样例是手写 PageScene，不冒充 job 的 page_design 绑定、科学审读或 PowerPoint UI 验收。

## Recipe pilot

`agent/page_recipes.py` 提供 8 个受约束 recipe（cover / contrast / figure_readout /
metrics / table_compare / closing / eviz_chain / svg_diagram）。设计方只填 slots，
recipe 负责几何、原生列表、行内公式、表格、EViz 和 SVG 无卡片布局。recipe 页已能在
`page_scene` 绑定时展开；`page_design` 尚未直接产出 recipe 字段。验收和指标见
`page-recipes.md` 与 `E:\ppt_x\AVDG_recipe_pilot\PILOT_QA.md`。

## 文件

| 文件 | 作用 |
|---|---|
| `agent/page_scene.py` | PageScene -> python-pptx 原生渲染器 |
| `agent/page_scene_qa.py` | 密度/几何门禁、页级 PowerPoint 预览 |
| `agent/page_scene_binding.py` | 批准文案/证据/数字绑定与 prompt |
| `agent/page_scene_build.py` | candidate/QA/layout/native PDF 检查 |
| `agent/schemas/page-scene.schema.json` | PageScene 0.1 |
| `agent/schemas/page-scene-preview.schema.json` | `scene_preview` 请求 |
| `tests/test_page_scene.py` | 对象、密度、预览回归 |
| `tests/test_page_scene_pipeline.py` | job 阶段、绑定、candidate、MCP 回归 |
| `prototype/p0_scene/` | 8 页 / 18 页独立试片 |

## 未做的

- PageScene 仍未覆盖 EViz 自动讲解图、完整 mechanism/funnel/architecture
  component 编译器和 Chart IR 的全部轴/误差棒/标注字段；这些继续走 `deck_ir`。
- `native` UI review 的真实人审不能由测试或自动导出代替。
- `promote/final` 仍是 CLI-only，且当前 final promotion 证据链按 OfficeCLI 构建校验；
  PageScene candidate 的正确边界是 candidate + native evidence，不冒充 final。
- 未做 PowerPoint UI 逐页人工签收；18 页只完成原生 PDF/PNG 检查。
