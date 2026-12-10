"""Search layout primitives and compositions by what their contents need to convey."""

import re

from .chrome_presets import CHROME_CATALOG, LIST_BLOCK_CATALOG, LOGIC_LAYOUT_CATALOG


COMPOSITIONS = [
    {
        'id': 'lead-credentials-role-grid',
        'name': '负责人、凭证与分工',
        'tags': ['团队分工', '研发团队', '负责人', '课题分工', '人员角色', '资历', '凭证', 'team roles'],
        'parts': ['parallel-evidence-columns', 'image', 'shape', 'list'],
        'uses': ['项目申报团队页', '跨组合作介绍', '项目启动职责说明'],
        'layout': '上约55%集中负责人和凭证，负责人区约占该层20%；下部按工作包排列角色，角色签可跨多人。'
                  '用圆角短签标负责人或工作包，短履历用原生箭头列表，凭证可用缩略图或简短出处。',
    },
    {
        'id': 'resources-to-readiness',
        'name': '需求、平台与就绪证据',
        'tags': ['条件保障', '实验平台', '工作基础', '设备与算力', '资源保障', '环境', '交付就绪', 'readiness'],
        'parts': ['hub-and-spoke', 'parallel-evidence-columns', 'clean-checklist'],
        'uses': ['课题申报条件保障', '工程交付准备', '实验室能力介绍'],
        'layout': '先用一条资源说明明确本页目标，主体约30:40:30；中央平台图或2×2图组，两侧分别放所需资源与'
                  '可验证场景。已到位项用原生对勾，计划项以单独列表说明。',
    },
    {
        'id': 'claims-with-independent-evidence',
        'name': '主张、案例与独立评价',
        'tags': ['第三方评价', '同行评价', '应用成果', '成果举证', '外部证据', '独立验证', 'independent evidence'],
        'parts': ['staged-process-lanes', 'parallel-evidence-columns', 'image', 'list'],
        'uses': ['成果或奖励申报', '方案验证汇报', '产品项目评估'],
        'layout': '主体左约68%，按行放两组“方法概要→案例证据”，实心竖签标行名；右约30%放可共享的独立评价'
                  '及出处。页底按证据阐明成果和适用边界；原生连线只连接有对应关系的案例。',
    },
    {
        'id': 'phase-evidence-and-resourcing',
        'name': '阶段任务、证据与资源',
        'tags': ['实施计划', '经费', '预算', '排期', '工作包', '交付节点', '阶段任务', 'budget', 'schedule'],
        'parts': ['milestone-timeline', 'decision-tables'],
        'uses': ['课题申报进度与经费', '工程实施路线图', '季度计划与评审'],
        'layout': '四个阶段共用列基准；每列自上而下放可编辑圆编号、阶段名、图证、起止刻度、任务说明、量化脚签。'
                  '需要验收细目时另用逐行测高的编辑表。',
    },
    {
        'id': 'deployment-cases-and-coverage',
        'name': '实践案例与覆盖范围',
        'tags': ['应用推广', '实施案例', '场景推广', '验证覆盖', '覆盖范围', '落地', '部署', 'deployment'],
        'parts': ['hub-and-spoke', 'evidence-matrix', 'linked-feedback-panels'],
        'uses': ['课题应用前景', '工程推广与交付', '实证案例总结'],
        'layout': '约25:48:25，中间2×2案例图，两侧分别列来源案例与推广场景；竖标定位，关系由各自箭头表达。'
                  '底部按实际覆盖指标组织量化证据。阐述计划时在标题或指标处标明预期状态。',
    },
    {
        'id': 'mission-cover',
        'name': '正式封面与署名层级',
        'tags': ['封面', '首页', '署名', '主标题', '机构署名', 'cover'],
        'parts': ['shape', 'path', 'text'],
        'uses': ['课题申报封面', '评审汇报开场', '跨机构项目介绍'],
        'layout': '深色弧面用上约四分之三承载主题，下方白区留机构；居中圆角主牌可占约92%宽、51%高。'
                  '章程、标题、副标题、汇报人、机构依次排，机构多时用独立署名行。可用 chrome=none 承载全页。',
    },
    {
        'id': 'two-bottlenecks-one-question',
        'name': '双源瓶颈与共同问题',
        'tags': ['瓶颈', '矛盾汇合', '关键问题', '问题定义', '问题归纳', 'bottleneck'],
        'parts': ['parallel-evidence-columns', 'question-panels-mechanism', 'line'],
        'uses': ['申报科学问题', '工程问题诊断', '产品研究定义'],
        'layout': '可用约43:13:43的主体把两路证据放外侧，中间窄条标明彼此的限制；'
                  '共用上方总标与底部问句。若上方双问、下方三证各自有独立分区，按已知关系连接。',
    },
    {
        'id': 'compare-delivered-and-in-progress',
        'name': '已完成与在研成果对照',
        'tags': ['已完成', '在研', '成果对照', '成熟度', '现阶段进展', '验收状态', 'work status'],
        'parts': ['parallel-evidence-columns', 'milestone-timeline', 'shape'],
        'uses': ['在研课题申报', '季度复盘', '交付进展评审'],
        'layout': '左右等宽，图证等高；两列用相同位置显示完成或在研状态，时间和下一步单独占行。'
                  '每列图下可并列放三项交付证据或下一步。状态同时用词语和色彩表达。',
    },
    {
        'id': 'lab-hero-metrics-side-modules',
        'name': '左主图三联量化框 + 右竖虚线三层机制公式',
        'tags': ['仿真结果', '主图量化', '公式与模型', '竖虚线', '机制改进', '工科组会'],
        'parts': ['image', 'shape', 'text', 'line'],
        'uses': ['工科组会进展', '算法/系统改进页', '数值仿真汇报'],
        'layout': '左约60%放主仿真/实验图并在同框底部横排三枚圆角白底量化框；竖虚线隔开右侧约37%，'
                  '纵向堆叠公式推导框、三维/网格模型图与机制规则框；左下配蓝色虚线总括框，顶部零浅色总结带。',
    },
    {
        'id': 'multi-panel-callout-dashed-rules',
        'name': '左多图引线放大 + 底部双虚线结论与阈值',
        'tags': ['多子图', '引线放大', '工况对比', '判定规则', '阈值', '底部虚线框', '基线测试'],
        'parts': ['image', 'line', 'shape', 'list'],
        'uses': ['基线测试页', '参数扫描结果', '工况边界展示'],
        'layout': '左约58%放多子图矩阵，用两支橙色引线箭头直指右侧约38%的两个典型工况放大图；'
                  '底部左右并排两枚蓝色虚线框，左侧3条红字高亮结论，右侧3项定量判定阈值。',
    },

]

PATTERNS = [
    {
        'id': 'group-riding-title',
        'name': '骑边标牌与连续分组线',
        'category': 'shape',
        'tags': ['骑边标牌', '骑边标题', '梯形', '圆角标签', '梯形栏头', '分组线'],
        'parts': ['parallel-evidence-columns', 'dashed-badge-groups', 'shape'],
        'options': {'block': 'parallel-evidence-columns',
                    'layout_options': {'header_style': 'riding', 'riding_shape': 'trapezoid'}},
        'layout': '短标题随字宽定宽，标牌高度约0.42–0.48 in，垂直中心对准组框上缘。'
                  '可用梯形、圆头或斜边；组框只围共同内容。',
    },
    {
        'id': 'solid-stage-circle',
        'name': '实心阶段圆与时间刻度',
        'category': 'shape',
        'tags': ['实心圆编号', '阶段编号', '圆形节点', '时间范围', '预算脚签'],
        'parts': ['milestone-timeline', 'shape', 'line'],
        'options': {'block': 'milestone-timeline', 'layout_options': {'phase_columns': True}},
        'layout': '约0.46 in的实心圆与阶段名同轴，线表示先后。'
                  '图证、起止刻度和量化签沿各列的中线排。阶段编号可单独移动和连接。',
    },
    {
        'id': 'branch-links-in-gutters',
        'name': '跨区折线与边缘锚点',
        'category': 'shape',
        'tags': ['原生箭头', '折线箭头', '回路', '返向箭头', '箭头标注', '多路汇入'],
        'parts': ['linked-feedback-panels', 'line'],
        'layout': '依据材料为每条线记录起点、终点、方向和短标签。约0.35–0.55 in的边缘走线空间留给折线，'
                  '标签靠近所解释的线段。对向传递可使用两支分别标注的箭头。',
    },
    {
        'id': 'shared-figure-caption-baseline',
        'name': '多列图证与图注基线',
        'category': 'alignment',
        'tags': ['图注对齐', '图文对齐', '等高图证', '双层图证', '图文排列', '多图对齐'],
        'parts': ['parallel-evidence-columns', 'evidence-matrix', 'image', 'text'],
        'layout': '先定共同栏头，再定每一排可见图的边界和图注基线。用该排最高的图注确定行间距，'
                  '文字框仍按各自的实测行数收紧。真实小图直接摆放，缺图时用虚线槽。',
    },
    {
        'id': 'separate-index-grids',
        'name': '同页两套列索引',
        'category': 'alignment',
        'tags': ['独立列网格', '对策对齐', '逐列配对', '风险表和对策', '上两问下三证'],
        'parts': ['decision-tables', 'question-panels-mechanism', 'table', 'line'],
        'layout': '上半保留类别或问题的列系统，下半按证据或措施另设列宽。'
                  '难点和措施沿下半列逐项对齐；跨区的箭头用确定的关系决定，容许上、下列数不同。',
    },
    {
        'id': 'native-two-level-list',
        'name': '带悬挂缩进的两级原生列表',
        'category': 'list',
        'tags': ['原生列表', '空心方块', '圈号', '两级列表', '多级列表', '悬挂缩进'],
        'parts': ['list', 'kicker-circle-num', 'clean-checklist'],
        'options': {'object': {'type': 'list', 'size': 17.5, 'bullet_style': 'circle_num_outline',
                               'items': [{'text': '一级议题'},
                                         {'text': '下一级说明', 'level': 1, 'bullet_style': 'hollow_square'}]}},
        'layout': '同一列表沿用原生段落。一级用空心圆编号或数字，二级用空心方块放说明；'
                  '用悬挂缩进让续行回到文字起点，正文17–18 pt，符号和重点词可分别着色。'
                  '大型阶段编号属于流程图形。',
    },
    {
        'id': 'label-divider-and-first-band',
        'name': '页眉基线与首块安全间距',
        'category': 'alignment',
        'tags': ['页眉空间', '首块位置', '标题位置', '机构位', '页眉基线', '项目信息'],
        'parts': ['chrome_body_box', 'text', 'line'],
        'layout': '先把章号、主标题、机构位与底线作为共同基准。首个内容块从页眉底部下约0.16–0.26 in开始；'
                  '独立判断条按实际字号和折行占位。双行标题通过 title_lines=2 扩大页眉预留。',
    },
]


PATTERNS.extend([{'id': 'header-branch-to-three',
  'name': '一标题分三',
  'tags': ['一分三', '总标三分支', '母题分支'],
  'parts': ['parallel-evidence-columns', 'taxonomy-branch-list', 'line', 'shape'],
  'layout': '总标题放在中栏正上方；细横线从标牌两边伸出，在外侧栏中点下折。中栏由题下落入图证，还可再分双结论。用于一个母题下的三支证据。',
  'category': 'shape',
  'options': {'builder': 'agent.visual_anchors.build_visual_anchor', 'pattern_id': 'header-branch-to-three'}},
 {'id': 'central-disc-with-ports',
  'name': '中心圆盘与双侧端口',
  'tags': ['中心圆盘', '环状系统图', '双侧端点', '双环'],
  'parts': ['hub-and-spoke', 'image', 'shape', 'line'],
  'layout': '约2.55 in双圈圆盘承载系统，左右各三处空心端点朝说明区。底层可另加共轨支撑图。适合核心系统的两侧职责或接口。',
  'category': 'shape',
  'options': {'builder': 'agent.visual_anchors.build_visual_anchor',
              'pattern_id': 'central-disc-with-ports'}},
 {'id': 'four-sided-diamond-convergence',
  'name': '四方菱形与底端汇流',
  'tags': ['四方菱形', '菱形箭头', '四象限汇流'],
  'parts': ['verification-chain', 'path', 'text', 'image'],
  'layout': '四条斜向带围出空心菱形，四组内容按左上、右上、左下、右下对应。下半左右留细白分缝，共同指向底端结果。',
  'category': 'shape',
  'options': {'builder': 'agent.visual_anchors.build_visual_anchor',
              'pattern_id': 'four-sided-diamond-convergence'}},
 {'id': 'three-sector-central-ring',
  'name': '中心环形分三',
  'tags': ['三分环', '三扇区环', '三等分圆环', '中心分环'],
  'parts': ['hub-and-spoke', 'path', 'text'],
  'layout': '三个约120°的扇环围绕留白内芯，三个分区同等权重，各有窄缝。内芯放共同问题，两侧图限定讨论范围，底列可按三项编号。',
  'category': 'shape',
  'options': {'builder': 'agent.visual_anchors.build_visual_anchor',
              'pattern_id': 'three-sector-central-ring'}},
 {'id': 'open-case-frame',
  'name': '开放式缺边矩形构图',
  'tags': ['不完全缺边矩形构图', '缺边矩形', '开放式矩形', '非闭合矩形'],
  'parts': ['hub-and-spoke', 'evidence-matrix', 'path', 'shape', 'line'],
  'layout': '红色上缘圆角通栏、两条蓝竖标、短底签共同暗示框的范围。左右浅线分段，分项量化在下方独立；中央约48%的案例图组裸放。',
  'category': 'shape',
  'options': {'builder': 'agent.visual_anchors.build_visual_anchor', 'pattern_id': 'open-case-frame'}},
 {'id': 'graphic-equation-band',
  'name': '图证等式与三层对应',
  'tags': ['图证等式', '图形加等号', '视觉公式', '证据加号'],
  'parts': ['evidence-composition', 'text', 'shape', 'image'],
  'layout': '主体上半为A＋B＝C，各图跨整个图带；下方按三列分别对齐判断、理由。等号表达综合结果；推移过程用箭头。',
  'category': 'shape'},
 {'id': 'opposed-arrows-to-question',
  'name': '对向箭头汇聚中央问题',
  'tags': ['对向汇聚', '向心双箭头', '双约束汇聚', '中央问题'],
  'parts': ['verification-chain', 'two-col-contrast', 'path', 'text'],
  'layout': '上部左右互补证据约46:54。底部由两端红色问题词起读，两支相向浅蓝箭头各带短词，汇到蓝色中央问题名。两支方向均指向同一问题。',
  'category': 'shape'},
 {'id': 'serpentine-task-dependencies',
  'name': '蛇形换行与双入口汇入',
  'tags': ['蛇形构图', '回折任务链', '双入口汇入', '跨行路径'],
  'parts': ['linked-feedback-panels', 'line', 'shape'],
  'layout': '第一行左至右，至右端沿外缘折到下一行，再反向读第二行；底部另开两条同向支路进入共同模块。用虚实线明确转折和主次依赖。',
  'category': 'shape'},
 {'id': 'shared-input-rail-four-topics',
  'name': '共享图带统领四专题',
  'tags': ['共享图带', '四专题', '上跨下分', '共用输入带'],
  'parts': ['parallel-evidence-columns', 'staged-process-lanes', 'shape', 'image'],
  'layout': '上半将若干来源图放入同一蓝色骑栏，约占主体一半高度；下半四专题用一元一图横列。上、下索引独立；题间小箭头按实际阶段关系启用。',
  'category': 'shape'},
 {'id': 'left-spine-variable-strata',
  'name': '左侧阶段轴与异高三层',
  'tags': ['左侧阶段轴', '三层目标内容成果', '左竖脊柱', '异高三层'],
  'parts': ['phase-method-matrix', 'hub-and-spoke', 'line', 'shape'],
  'layout': '左轴约9%宽，三个方章对准目标、研究内容、产出。目标横排短语，中层以约27:44:26围绕主图展开，底层收为提交物条。三个水平层各按内容测高。',
  'category': 'shape'},
 {'id': 'system-t-underlay',
  'name': '上三下二的系统托底',
  'tags': ['上三下二', '系统T形', '系统托底', '中枢下接双模块'],
  'parts': ['hub-and-spoke', 'image', 'line'],
  'layout': '上三分区约29:38:29，中心器件图与左右模块各有短连线；底部两半宽模块共享中枢下方的横轨。上左右职责与下两块职责各自有图。',
  'category': 'shape'},
 {'id': 'reciprocal-bridge-box',
  'name': '双中图互控与左右门柱',
  'tags': ['双中图', '互控双向', '双图桥', '左右门柱'],
  'parts': ['linked-feedback-panels', 'question-panels-mechanism', 'line', 'shape'],
  'layout': '两侧竖牌和短语定义边界，中间两张图之间以两支带短词的反向线连接。底部另排三项问题；主体可共用浅灰结构边界，每张小图保留白底。',
  'category': 'shape'},
 {'id': 'cut-corner-support-and-main',
  'name': '切角辅栏与主图下指标题',
  'tags': ['切角构图', '切角辅栏', '下指栏头', '主辅分区'],
  'parts': ['banner-schematic-spec-inset', 'parallel-evidence-columns', 'path', 'shape'],
  'layout': '左窄栏约三成，保留蓝色对角切标和窄图群。右约七成为主图，蓝栏头有小下指尖，底排四个红胶囊对应各自的能力说明。',
  'category': 'shape'},
 {'id': 'bottom-dashed-takeaway',
  'name': '上证下结：底部蓝色虚线结论框',
  'tags': ['底部虚线框', '上证下结', '去AI味', '无顶部总结带', '工科组会', '结论框'],
  'parts': ['layered-arch-paired-figs', 'ablation-flow-matrix', 'asymmetric-shift-compare', 'shape', 'text'],
  'layout': '彻底取消标题下方的浅蓝/浅灰长句子总结带，先展示主图、表格或流程，在页面最底部用白底深蓝虚线框（#2F5597，dash=True）给出 1–2 句结论或定量阈值。',
  'category': 'alignment'},
 {'id': 'inline-red-kaiti-caption',
  'name': '句内红字高亮与楷体图注',
  'tags': ['红字高亮', '句内强调', '楷体图注', '去AI味', '工科排版', '大字号'],
  'parts': ['text', 'list'],
  'layout': '正文用 17.5–20 pt 黑字，直接用 emphasis + emphasis_color=#D92121 标出核心术语，减少装饰性图标与胶囊；图注与列底小标题用 14–15 pt 楷体居中。',
  'category': 'list'}])

RESOURCE_KINDS = ('all', 'block', 'chrome', 'composition', 'pattern')

# Use-context words are weak signals. A structural hit always ranks ahead of context-only hits.
CONTEXT_TERMS = (
    '科研汇报', '学术汇报', '实验室', '申报', '答辩', '组会', '项目', '工程',
    '评审', '工作汇报', '验收', '复盘', '开题', '合作',
)


def _normalize(value):
    return re.sub(r'[^\w\u4e00-\u9fff]+', '', str(value).casefold()).replace('_', '')


def _strong(value):
    for term in CONTEXT_TERMS:
        value = value.replace(term, '')
    return value


def _score(query, identity, names, descriptions, contexts):
    wanted = _normalize(query)
    if wanted == _normalize(identity):
        return 1000
    # No context term participates in the primary text score. Descriptive aliases
    # stay searchable when the caller prefixes them with an event or report type.
    plain = _strong(wanted)
    score = 0
    for values, weight in ((names, 8), (descriptions, 3)):
        for term in values:
            candidate = _strong(_normalize(term))
            if len(candidate) < 2 or not plain:
                continue
            if candidate == plain:
                score = max(score, 3 * weight + min(len(candidate), 12))
            elif candidate in plain:
                score = max(score, 2 * weight + min(len(candidate), 12))
            elif plain in candidate:
                score = max(score, weight + min(len(plain), 12))
    matched_context = any(term in wanted and any(term in text for text in contexts) for term in CONTEXT_TERMS)
    return 2 * score + int(matched_context)


def search_layout_resources(query='', *, kind='all', limit=12):
    """Return independently searchable layout resources."""
    if kind not in RESOURCE_KINDS:
        raise ValueError('Unknown layout resource kind')
    if limit < 0:
        raise ValueError('Layout resource limit must be nonnegative')
    rules = {}
    for rule in LOGIC_LAYOUT_CATALOG:
        rules.setdefault(rule['block'], []).append(rule)
    entries = []
    for block in LIST_BLOCK_CATALOG:
        matches = rules.get(block['id'], [])
        names = [block['id'], block['name'], *block.get('tags', ()), *(rule['logic'] for rule in matches)]
        descriptions = [block.get('logic', ''), block['summary'], *(rule['when'] for rule in matches)]
        entry = {'kind': 'block', **block}
        entries.append((entry, names, descriptions, descriptions))
    for chrome in CHROME_CATALOG:
        names = [chrome['id'], chrome['name'], *chrome.get('tags', ())]
        entries.append(({'kind': 'chrome', **chrome}, names, [chrome['summary']], names + [chrome['summary']]))
    for recipe in COMPOSITIONS:
        names = [recipe['id'], recipe['name'], *recipe['tags']]
        entries.append(({'kind': 'composition', **recipe}, names, [recipe['layout']], recipe['uses']))
    for pattern in PATTERNS:
        names = [pattern['id'], pattern['name'], *pattern['tags']]
        entries.append(({'kind': 'pattern', **pattern}, names, [pattern['layout']], ()))
    results = []
    for entry, names, descriptions, contexts in entries:
        if kind != 'all' and entry['kind'] != kind:
            continue
        score = _score(query, entry['id'], names, descriptions, contexts)
        if score or not query.strip():
            results.append((score, entry))
    results.sort(key=lambda result: -result[0])
    return [entry for _, entry in results[:limit]]
