"""Prompts and the lightweight page design contract for a topic-driven deck."""
from pathlib import Path
import re

from .requests import prompt_request
from .state import read, write

SCHEMA = Path(__file__).with_name('schemas')/'topic-page-design.schema.json'
DESIGN_VERSION = 'topic-1.0'
TOPIC_EXAMPLES = (
    '设计页面前，先查看 `example_lookup.recommended` 和完整目录 `example_lookup.catalog`，'
    '并用 `example_lookup.command_prefix` 执行 `search "<讲解关系>" --limit 3` 与 `show <id>` 打开至少 1–2 份匹配示例，'
    '参考其多区构图、空间占比、图示关系与阅读顺序。避免把非封面页做成保守的单列要点或大面积留白。'
)


def check_design(value, slide_count=None):
    """Validate the handoff shape and page order without checking the subject matter."""
    if not isinstance(value, dict) or value.get('schema_version') != DESIGN_VERSION:
        raise ValueError(f'Write a topic page design with schema_version={DESIGN_VERSION}.')
    if not isinstance(value.get('deck_id'), str) or not value['deck_id'].strip():
        raise ValueError('Topic page design requires a deck_id.')
    pages = value.get('pages')
    if not isinstance(pages, list) or not 1 <= len(pages) <= 40:
        raise ValueError('Topic page design requires 1–40 pages.')
    if slide_count is not None and len(pages) != slide_count:
        raise ValueError(f'Requested {slide_count} pages; topic page design has {len(pages)}.')
    seen = set()
    for index, page in enumerate(pages, 1):
        pid = page.get('id') if isinstance(page, dict) else None
        if not isinstance(pid, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', pid) or pid in seen:
            raise ValueError(f'Page {index} requires a unique id made of letters, digits, underscores or hyphens.')
        seen.add(pid)
        design = page.get('design')
        if not ((isinstance(design, str) and design.strip()) or (isinstance(design, dict) and design)):
            raise ValueError(f'{pid}: provide a non-empty visual design or walkthrough.')
        if isinstance(design, str):
            compact = re.sub(r'\s+', '', design)
            if len(compact) < 8 or re.fullmatch(r'(?:tbd|todo|placeholder|待定|略|放文字|默认排版)[\s.。!！]*', design.strip(), re.I):
                raise ValueError(f'{pid}: DESIGN_TOO_VAGUE — design brief is too vague; describe concrete visual elements and reading order.')
        for field in ('title', 'take', 'notes'):
            if field in page and not isinstance(page[field], str):
                raise ValueError(f'{pid}: {field} must be a string.')


def _optional_design_menu():
    from .chrome_presets import CHROME_CATALOG, LIST_BLOCK_CATALOG, LOGIC_LAYOUT_CATALOG
    from .layout_search import COMPOSITIONS, PATTERNS, RESOURCE_KINDS
    return {
        'note': (
            '以下为可选参考菜单，完全保留你的自主设计权限：优先按每一页的逻辑关系'
            '（如阶段×路线、方法与应用反馈、多证据合成、风险与对策、里程碑或子系统图证）选择对应版型，'
            '申报、答辩、工程评审和组会共享这些资源。积木按结构选择，页眉单独选择；'
            'logic_layout_guide 中的 chrome 只是搭配示例，可替换或设为 none。'
        ),
        'chrome_presets': [{'id': item['id'], 'name': item['name'], 'summary': item['summary'], 'body_box': item['body_box']}
                           for item in CHROME_CATALOG] + [{'id': 'none', 'name': '自由无页眉画布', 'summary': '用于封面、封底或完全自主构图页。'}],
        'logic_layout_guide': LOGIC_LAYOUT_CATALOG,
        'shared_layout_search': {
            'command_prefix': 'python -m agent.chrome_presets resources',
            'kinds': list(RESOURCE_KINDS),
            'composition_catalog': COMPOSITIONS,
            'pattern_catalog': PATTERNS,
        },
        'open_list_blocks': [{'id': item['id'], 'name': item['name'], 'summary': item['summary']}
                             for item in LIST_BLOCK_CATALOG],
        'photo_layout_contract': (
            '按图证关系选骨架：网格用 rows，证据列与辐射要点用 columns，阶段图链用 stages，'
            '时间轴用 milestones，条件树用 branches；阶段路线用 phases/columns，跨区依赖用 panels/links，'
            '证据合成用 columns，原生决策表用 tables，难点与举措用 rows。'
            '图槽有 path 则输出原生 image，否则保留虚线示意框。'
            '页眉与首个正文区独立计高，栏头、图、图注和量化脚签各自对齐。'
            '实心标牌、浅定位条和骑边框可承载实际分组。正文与列表至少 16 pt，'
            '优先按真实折行紧贴文字，容量不足时扩大图文区或拆页。'
        ),
        'python_builders': {
            'summary': (
                '在 PageScene 实现阶段，面对复杂多区版型或主视觉引导形状时，优先直接导入并调用 '
                'build_open_list_block() 与 build_visual_anchor() 生成原生可编辑 objects，'
                '无需全部手写基础矩形与线条。'
            ),
            'layout_blocks': {
                'import': 'from agent.chrome_presets import build_open_list_block, chrome_body_box',
                'example': 'objs = build_open_list_block("phase-method-matrix", chrome_body_box(spec, page), lead=..., phases=..., columns=...)',
                'highlights': {
                    'phase-method-matrix': 'phases=[...], columns=[{title, transition, method, items, figures}], layout_options={focus_column: 1}',
                    'linked-feedback-panels': 'panels=[{id, area:[x,y,w,h], title, figures, items|steps}], links=[{from, to, via, label, label_at, color}]',
                    'evidence-composition': 'columns=[{title, figure, text, result?}], layout_options={operators: ["+","="], mode?}',
                    'decision-tables': 'tables=[{title, col_widths, severity?, rows, group_rows?}], rows=[{difficulty, action}]',
                    'parallel-evidence-columns': 'columns=[{title, figure|figure_rows, items, question?, color?}], layout_options={header_style:"riding", riding_shape:"pill"|"trapezoid"|"slanted"}',
                    'milestone-timeline': 'milestones=[{label, span, text, state?, figure|figure_rows, metric?}], layout_options={phase_columns: True}',
                    'hub-and-spoke': 'main_figure={path|figures}, columns=[[...], [...]], layout_options={modules:[...]}',
                    'evidence-matrix': 'rows=[{label, figures, items}], layout_options={headers, placement:"right"|"row"|"bottom"}',
                },
            },
            'visual_anchors': {
                'import': 'from agent.visual_anchors import build_visual_anchor',
                'example': 'objs = build_visual_anchor("three-sector-central-ring", [5.28, 1.30, 2.78, 2.78], color="#0B4E91")',
                'ids': [
                    'header-branch-to-three',
                    'central-disc-with-ports',
                    'four-sided-diamond-convergence',
                    'three-sector-central-ring',
                    'open-case-frame',
                ],
            },
        },
        'native_lists': 'type="list" 支持 PowerPoint 原生项目符号（dot/square/square_sm/diamond/hollow_square/check/arrow）与自动编号（number/roman/alpha/circle_num/circle_num_outline）及 bullet_color、line_spacing（默认 1.3）。',
    }


def prepare_design(work, request):
    from .prompts import example_lookup

    is_pptx = request.get('source_kind') == 'pptx'
    pptx_info = None
    if is_pptx:
        from .pptx_ingest import ingest_pptx
        pptx_info = ingest_pptx(request['source'], work)

    count = request.get('slide_count')
    target = f'交付 {count} 页。' if count is not None else '根据内容逻辑决定页数，最多 40 页。'
    use_deck_ir = request.get('page_mode') == 'deck_ir'
    downstream = (
        '输出 `work/page_design.json`，使用 topic-1.0 协议。后续进入 Deck IR（自动测量排版、原生流程图/架构图/图表/表格/公式编译）；'
        '也可在设计阶段直接将单页 Deck IR 草稿写入 `work/pages/<id>.json` 并用 `advance(preview=...)` 实时调试。'
        if use_deck_ir else
        '输出 `work/page_design.json`，使用 topic-1.0 协议。后续 PageScene 可细化文案和视觉实现。'
    )
    if is_pptx:
        header_line = '# 已有 PPTX 规范化与重构设计'
        source_brief = (
            f"完整读取 `work/page_design_prompt.json`、`{pptx_info['outline_path']}` 及 `{pptx_info['manifest_path']}`。"
            f"原稿共 {pptx_info['slide_count']} 页、提取无损原图 {pptx_info['total_assets']} 张（位于 `{pptx_info['assets_dir']}`）。"
            f"可保留关键实景图/显微原图/校徽与真实数据，重组页序、去重提质并自主构图。{target}"
        )
    else:
        header_line = '# 题目入口的内容策划与页面设计'
        source_brief = (
            f"完整读取 `work/page_design_prompt.json` 和其中 schema_path 指向的 Schema。"
            f"从 request.topic 出发，依照用户的语言、场合和 requirements，自行确定论点、受众需要了解的内容及讲解顺序。"
            f"language 为 auto 时，根据题目及用户要求决定语言。{target}"
        )
    task = f"""{header_line}

{source_brief}

- 为每页写清内容、视觉关系、多区排布和讲解顺序。可写 title、take、notes，正文、图示、对照表与公式构想写进 design。
- 非封面页优先规划 2–3 个互补视觉区（目标覆盖正文带约 45%–75%），避免单列几句文字或大面积空洞留白。
- 自主设计权优先：`optional_design_menu` 中的非 AI 页眉页脚（`chrome`）与无框列表排法仅为可选参考，可按内容自由发挥或使用 `chrome="none"`；仅建议避免用大面积浅色填充矩形框包裹短列表。
- {TOPIC_EXAMPLES}
- {downstream}
"""
    lookup = example_lookup(TOPIC_EXAMPLES)
    try:
        from deck_compiler.example_index import catalog_brief, inventory, suggest_for_text
        entries = inventory()
        query = f"{request.get('topic') or request.get('source') or ''} {request.get('requirements') or ''}"
        lookup['catalog'] = catalog_brief(entries)
        lookup['recommended'] = suggest_for_text(query, entries, limit=5)
    except (OSError, ValueError, KeyError, TypeError):
        pass
    prompt_path, task_path = work/'page_design_prompt.json', work/'page_design_task.md'
    payload = {
        'request': prompt_request(request),
        'schema_path': str(SCHEMA),
        'example_lookup': lookup,
        'optional_design_menu': _optional_design_menu(),
        'shape': {'schema_version': DESIGN_VERSION, 'deck_id': '<string>',
                  'pages': [{'id': 'P1', 'title': '<optional title>', 'take': '<optional lead>',
                             'design': '<content, visual relationships and walkthrough>'}]},
    }
    if pptx_info is not None:
        payload['source_pptx'] = pptx_info
    if use_deck_ir:
        from . import COMPONENT
        payload['syntax_reference_path'] = str(COMPONENT/'docs/deck-ir-syntax-reference.md')
    write(prompt_path, payload)
    task_path.write_text(task, encoding='utf-8')
    return [prompt_path, task_path]


def prepare_ir(work, request, design=None):
    """Prepare Deck IR handoff and per-page prompts for a topic-1.0 job."""
    from . import COMPONENT, adapters as a
    from .ir_pages import prepare_prompts
    from .prompts import example_lookup
    from deck_compiler.design import capabilities

    if design is None:
        design = read(work/'page_design.json')
    base = a.ir_prompt({}, {}, {}, {}, 'off')
    for key in ('workflow', 'rpa_input', 'content_model', 'deck_plan'):
        base.pop(key, None)
    lookup = example_lookup(TOPIC_EXAMPLES)
    try:
        from deck_compiler.example_index import catalog_brief, inventory
        lookup['catalog'] = catalog_brief(inventory())
    except (OSError, ValueError, KeyError, TypeError):
        pass
    prompt = {
        **base,
        'request': prompt_request(request),
        'page_design': design.get('pages', []),
        'design_forms': capabilities()['forms'],
        'design_devices': capabilities()['art_direction']['devices'],
        'example_lookup': lookup,
        'topic_mode_rules': {
            'slide_evidence_refs': 'Set semantic.evidence_refs=[] and semantic.caveats=[] (or caveats list); no paper EV IDs are required.',
            'tables': 'Use origin="generated" and omit evidence_refs.',
            'charts': 'Use basis="explain" and illustrative=true (or explicit non-paper data) with no evidence_refs.',
            'figures': 'Use origin="reference" (with reference_source) or origin="generated" (with 示意图/schematic in caption).',
            'academic_design': 'Optionally set presentation.academic_design (e.g. {"style":"research-seminar","title_treatment":"thin-rule","density":"balanced","figure_treatment":"unframed","decoration_policy":"minimal","header_variant":"compact"}) directly to skip the visual_design step.',
        },
    }
    raw_ir_prompt = work/'ir_prompt.json'
    if not raw_ir_prompt.is_file() or read(raw_ir_prompt) != prompt:
        write(raw_ir_prompt, prompt)
    designed_path = work/'ir_prompt_designed.json'
    if not designed_path.is_file() or read(designed_path) != prompt:
        write(designed_path, prompt)
    prepare_prompts(work, design, prompt)
    task_path = work/'deck_ir_task.md'
    task_text = """# 题目入口的 Deck IR 实现

完整读取 `work/ir_prompt_designed.json` 与 `syntax_reference_path`（`docs/deck-ir-syntax-reference.md`）。
按 `page_design.json` 的页面 ID 与顺序，输出完整 `work/deck_ir.json` 或按页提交 `deck_ir_page`（`work/pages/<id>.json`）。

- **查阅案例库与语法手册**：阅读 `docs/deck-ir-syntax-reference.md` 掌握 `layout_tree`、`graphics`（`process`/`dag`/`architecture`/`funnel`/`mechanism`/`path`）、`charts`（`line`/`bar`/`hbar`/`scatter`）、`tables` 与原生公式语法；用 `example_lookup` 打开匹配示例，避免空洞单列文字。
- **题目模式零论文门禁规则**：每页 `semantic.evidence_refs` 设为 `[]`；表格设 `"origin": "generated"`；图表设 `"basis": "explain", "illustrative": true`；可在顶层 `presentation.academic_design` 直接声明学术版式以自动完成视觉统合。
- 用 `advance(preview={artifact_path, slide_ids, mode:"layout"|"render"})` 检查骨架与渲染 PNG，确认无截断、孤字与失衡留白后提交。
"""
    if not task_path.is_file() or task_path.read_text(encoding='utf-8') != task_text:
        task_path.write_text(task_text, encoding='utf-8')
    return designed_path


def prepare_scene(work, request):
    from .page_recipes import capabilities
    from .page_scene_binding import SCHEMA as SCENE_SCHEMA, _scene_example_lookup, copy_bindings

    design = read(work/'page_design.json')
    prompt_path, task_path = work/'page_scene_prompt.json', work/'page_scene_task.md'
    payload = {
        'request': prompt_request(request),
        'schema_path': str(SCENE_SCHEMA),
        'page_design': design,
        'copy_bindings': copy_bindings(design),
        'recipes': capabilities(),
        'example_lookup': _scene_example_lookup(design, request),
        'optional_design_menu': _optional_design_menu(),
        'page_size': {'width': 13.333, 'height': 7.5, 'unit': 'inches'},
    }
    manifest = work/'source_pptx_manifest.json'
    if request.get('source_kind') == 'pptx' and manifest.is_file():
        payload['source_pptx'] = {
            'manifest_path': str(manifest),
            'outline_path': str(work/'source_pptx_outline.md'),
            'assets_dir': str(work/'source_assets'),
        }
    write(prompt_path, payload)
    task_path.write_text("""# 题目入口的 PageScene 实现

完整读取 `work/page_scene_prompt.json` 和其中 schema_path 指向的 Schema。
按页面设计的 ID 和顺序，写出 `work/page_scene.json`。可直接填写标题、正文、标签、表格和公式，
也可选用 copy_bindings 中的引用。需要时细化文案或调整视觉实现。

- **先参考案例库与内置图形构建器再排布几何**：查看 `example_lookup.per_page_suggestions`、`example_lookup.catalog` 与 `optional_design_menu.python_builders`。
  当页面包含阶段×路线矩阵、跨区反馈回路、图证合成等式、风险分级/难点对策表、带图里程碑、中心辐射或主视觉引导形状（一标题分三、中心圆盘六端点、四方菱形、三瓣贝塞尔扇环、开放式缺边矩形）时，**优先直接导入并调用 `agent.chrome_presets.build_open_list_block()` 与 `agent.visual_anchors.build_visual_anchor()`** 生成原生 `objects`（参考 `optional_design_menu.python_builders` 与 `agent/defense_showcase.py`），避免整套都退回手写基础矩形。
- 手写对象使用英寸坐标 `box=[x, y, w, h]`；`type="line"` 同样遵循 `box=[x, y, w, h]`（从 `(x, y)` 画到 `(x+w, y+h)`，允许 `w=0` 或 `h=0`），需要任意方向/反向折线或箭头时显式传 `points=[x1, y1, x2, y2]`。非封面页正文带 `[0.72, 2.20, 11.893, 4.80]` 目标可见覆盖率 **45%–75%**，
  避免单列稀疏文本或大片空白区（`pagespec-check` 与 `scene_preview` 会检测并报告 `PAGE_SCENE_SPARSE_LAYOUT`）。
- 使用可编辑的文字、形状、表格、图表、贝塞尔路径或公式；图片使用实际文件路径。
- 仅在 `recipes` 真正匹配该页视觉复杂度时选用 recipe；若会压平多区设计或留白过大，直接手写显式对象。
- 题目页可按需要选择标题、结论和讲稿。可见信息应在页面内，保证字号和间距可读。
- 用 `scene_preview` 检查需要复核的页面（核对截断、重叠与留白覆盖率）。提交后构建可编辑候选；如需 PowerPoint 导出，按候选返回的 native 操作继续。
""", encoding='utf-8')
    return [prompt_path, task_path]
