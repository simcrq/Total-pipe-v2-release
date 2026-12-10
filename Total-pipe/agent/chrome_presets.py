#!/usr/bin/env python3
"""Non-AI header & footer ("chrome") preset library for Total-pipe PageScene.

Provides restrained, human-authored academic / defense / engineering slide chrome
presets that avoid typical AI-generated visual clichés (rounded pill section badges,
heavy boxed takeaway banners on every slide, etc.), while preserving full backwards
compatibility when ``chrome`` is omitted (``default``).

Usage:
    python -m agent.chrome_presets list
    python -m agent.chrome_presets search "答辩 居中"
    python -m agent.chrome_presets show cn-defense-centered
    python -m agent.chrome_presets showcase --out builds/chrome-showcase
"""
import argparse
import json
from pathlib import Path

from lxml import etree
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

PAGE_W, PAGE_H = 13.333, 7.5
MARGIN = 0.72
BADGE_CORNER_RATIO = 0.16

CHROME_CATALOG = [
    {
        'id': 'cn-defense-centered',
        'name': '国内高校答辩居中双线风',
        'style': 'thesis-defense',
        'tags': ['答辩', '开题', '居中标题', '双段线', '高校', '非AI', 'defense', 'centered'],
        'summary': '顶部居中深蓝粗体主标题 + 蓝/灰双段底线，无左上角章标与灰色结论条；页脚极简右下页码与可选左下机构名。',
        'body_box': [0.72, 0.96, 11.893, 5.98],
    },
    {
        'id': 'cn-defense-nav',
        'name': '高校/实验室顶部章节导航风',
        'style': 'lab-seminar',
        'tags': ['章节导航', '进度条', '实验室', '组会', '答辩', 'topbar', 'navigation'],
        'summary': '顶部细窄浅灰章节栏高亮当前章节，下方单行左对齐标题与细线；页脚左机构名、右 n/total 页码。',
        'body_box': [0.72, 1.18, 11.893, 5.76],
    },
    {
        'id': 'academic-minimal',
        'name': '国际顶会 / Beamer 极简白底风',
        'style': 'conference-minimal',
        'tags': ['极简', 'Beamer', '顶会', '白底', '论文报告', 'minimal', 'conference'],
        'summary': '左上纯文字主标题 + 单条极细底线，右上可选克制灰字章名（无色块），右下极简页码，正文空间最大化。',
        'body_box': [0.72, 1.06, 11.893, 5.92],
    },
    {
        'id': 'journal-editorial',
        'name': '顶刊编排风（Nature/Science 感）',
        'style': 'editorial',
        'tags': ['期刊', 'Nature', 'Science', '编排', '暗红眉标', 'editorial', 'journal'],
        'summary': '极细深红/主题色小号眉标 + 粗体主标题 + 全宽深灰细线；页脚左出处/作者、右页码，冷静克制。',
        'body_box': [0.72, 1.14, 11.893, 5.80],
    },
    {
        'id': 'engineering-logo',
        'name': '工科 / 企研院机构徽标风',
        'style': 'engineering',
        'tags': ['工科', '企研院', '校徽', 'Logo', '项目汇报', 'engineering', 'logo'],
        'summary': '顶部极细深蓝顶边 + 左主标题 + 右上角机构 Logo 位 + 底部分割线；页脚左课题名、右日期与页码。',
        'body_box': [0.72, 1.04, 11.893, 5.88],
    },
    {
        'id': 'clean-left-bar',
        'name': '克制左竖线学术风',
        'style': 'clean-academic',
        'tags': ['左竖线', '学术', '简洁', '无胶囊', 'clean', 'left-bar'],
        'summary': '标题左侧单条细竖线直接引导主标题，去除圆角胶囊与灰色结论带，底部极简细线与页码。',
        'body_box': [0.72, 1.04, 11.893, 5.88],
    },
    {
        'id': 'cn-lab-crimson',
        'name': '高校课题组深红渐变底栏风',
        'style': 'lab-crimson',
        'tags': ['课题组', '组会', '文献调研', '深红', '渐变底栏', '双语页脚', 'lab', 'crimson'],
        'summary': '左对齐深墨粗体主标题（目录页可居中）+ 通栏砖红细线；底部左实右淡深红渐变底栏配中英文机构名与粗体页码，零胶囊零结论条。',
        'body_box': [0.72, 1.02, 11.893, 5.96],
    },
    {
        'id': 'cn-journal-club',
        'name': '顶刊文献研读深红眉线风',
        'style': 'journal-club',
        'tags': ['文献研读', 'Journal Club', '期刊出处', '深红眉线', '白底', 'literature', 'crimson'],
        'summary': '左对齐粗体主标题 + 右上克制斜体期刊/年份出处位 + 通栏砖红细线；底部极简白底细线与页码，适合论文精读与综述汇报。',
        'body_box': [0.72, 1.02, 11.893, 5.98],
    },
]

CHROME_CATALOG.append({
    'id': 'cn-academic-numbered-band',
    'name': '实心章号与分色页码底栏',
    'style': 'numbered-academic',
    'tags': ['章号', '实色底栏', '页码格', '科研汇报'],
    'summary': '左实心方章标与单行标题同轴，右上保留机构位，底部实色栏与独立页码格。',
    'body_box': [0.50, 1.03, 12.333, 5.88],
})


CHROME_CATALOG.extend([
    {'id': 'cn-defense-section-tab', 'name': '斜边章签与浅渐变页眉',
     'style': 'defense-band', 'tags': ['斜章签', '答辩页眉', '浅渐变'],
     'summary': '左蓝斜边章签、浅灰蓝渐变、同轴深蓝标题，右上可配机构位。',
     'body_box': [0.40, 0.91, 12.533, 6.14]},
    {'id': 'cn-defense-title-band', 'name': '通栏实色或镂空章号渐变页眉',
     'style': 'defense-band', 'tags': ['实色通栏', '白章号', '蓝渐变'],
     'summary': '贴顶实色带配白字，或白底章号配蓝到浅蓝的渐变标题带。',
     'body_box': [0.40, 0.99, 12.533, 6.06]},
    {'id': 'cn-crimson-chevron-header', 'name': '深红箭章与细规则页眉',
     'style': 'defense-band', 'tags': ['深红箭章', '短章符号', '细线'],
     'summary': '贴左深红箭章、同轴红字标题，细红底线、独立右机构位。',
     'body_box': [0.40, 0.91, 12.533, 6.14]},
    {'id': 'cn-lab-blue', 'name': '工科课题组蓝线虚框风',
     'style': 'lab-blue', 'tags': ['工科', '组会', '课题组', '蓝线', '无结论带', '虚线总结框', '短标题', '非AI', 'lab-blue'],
     'summary': '左上短实词深蓝粗体标题 + 右上校徽位 + 通栏深蓝实线与底边，彻底去除顶部浅色结论带，正文空间最大化，推荐搭配底部蓝色虚线结论框与句内红字高亮。',
     'body_box': [0.45, 1.06, 12.433, 6.24]},
])

DENSE_HEADER_IDS = {'cn-defense-section-tab', 'cn-defense-title-band', 'cn-crimson-chevron-header'}


CHROME_BY_ID = {item['id']: item for item in CHROME_CATALOG}
VALID_CHROME_IDS = ('default', 'none', *CHROME_BY_ID.keys())

LIST_BLOCK_CATALOG = [
    {
        'id': 'top-rule-square',
        'name': '短实心蓝标 + 蓝色虚线框原生列表',
        'tags': ['实心标签', '虚线框', '方块列表', '纯白', 'square', 'editorial'],
        'summary': '紧贴文字的短深蓝实心标签（#2F5597）配白底深蓝虚线框容器，内部排布 PowerPoint 原生实心大方块列表（Wingdings n），无装饰彩条。',
    },
    {
        'id': 'journal-kv-table',
        'name': '期刊三线表式键值清单',
        'tags': ['三线表', '期刊', '键值', 'Nature', 'spec'],
        'summary': '白底无大框，顶部粗线 + 细横线 + 底部粗线，左侧深红加粗维度名配右侧说明。',
    },
    {
        'id': 'clean-checklist',
        'name': '纯白底原生对勾清单',
        'tags': ['无框', '对勾', 'check', 'checklist', 'minimal'],
        'summary': '零边框零底色，短强调线下直接排 PowerPoint 原生对勾列表（Wingdings ü）。',
    },
    {
        'id': 'two-col-contrast',
        'name': '无框双栏对照清单',
        'tags': ['对照', '双栏', '局限与改进', 'contrast', 'hollow_square'],
        'summary': '纯白底零填充，中间极细竖线隔开左右两栏，左侧原生空心方块、右侧原生对勾。',
    },
    {
        'id': 'vertical-stepper',
        'name': '无框纵向演进轴',
        'tags': ['演进', '步骤', '时间轴', 'stepper', 'timeline'],
        'summary': '纯白底无卡片，左侧极细竖线 + 微型圆点串联阶段标题与精炼说明。',
    },
    {
        'id': 'kicker-circle-num',
        'name': '眉标 + 原生圆圈编号列表',
        'tags': ['眉标', '圆圈编号', 'circle_num', '结论', '基金'],
        'summary': '左上深红小号眉标配短下划线，下方接 PowerPoint 原生圆圈自动编号（circleNumWdBlackPlain）。',
    },
    {
        'id': 'lead-arrow-chain',
        'name': '结论先行 + 原生 3D 箭头推导',
        'tags': ['结论先行', '箭头', '推导', 'arrow', 'derivation'],
        'summary': '上方一句深蓝加粗核心判断配底细线，下方用 PowerPoint 原生 3D 箭头逐层展开论据。',
    },
    {
        'id': 'crimson-tag-stack',
        'name': '深红实心标牌 + 原生 3D 箭头多段递进',
        'logic': '问题 → 现象 → 分析 → 结论（纵向递进排查 / 研究背景与目标）',
        'tags': ['深红标牌', '多段清单', '问题排查', '组会', '文献调研', 'arrow', 'crimson'],
        'summary': '还原课题组经典深红圆角标牌（#890101 白字）纵向堆叠 2–4 个小节，直接引导 PowerPoint 原生 3D 箭头或编号列表；末节支持标牌与结论同行排布。',
    },
    {
        'id': 'toc-dotted-agenda',
        'name': '学术红点虚线目录骨架',
        'logic': '汇报目录 / 章节议程总览',
        'tags': ['目录', '红点虚线', '议程', 'toc', 'agenda', 'crimson'],
        'summary': '居中排布的 3–5 条章节目录，每条下方配砖红/深红点状虚线与末端圆点，纯白留白、零卡片。',
    },
    {
        'id': 'verification-chain',
        'name': '深红标牌 + 横向验证逻辑步骤链',
        'logic': '实验验证闭环 / 因果推导链（测量 → 提取 → 统计 → 证明）',
        'tags': ['验证逻辑', '方法链', '因果链', '步骤', 'verification', 'chain'],
        'summary': '左上深红标牌（如“本节验证逻辑”）+ 3–5 个蓝/红细框步骤节点与横向实心箭头串联，清晰表达实验论证闭环。',
    },
    {
        'id': 'paper-meta-brief',
        'name': '文献速览标牌 + 元信息与核心要点',
        'logic': '单篇论文精读开篇（出处/DOI + 题目 + 创新点与团队）',
        'tags': ['文献速览', '论文精读', '元信息', 'DOI', 'literature', 'brief'],
        'summary': '顶部深红标牌 + 斜体期刊/年份/DOI 元信息 + 粗体论文题目 + 砖红细线 + 原生 3D 箭头核心要点列表。',
    },
    {
        'id': 'three-col-method',
        'name': '三栏实心深蓝栏头 + 完整细框对照',
        'logic': '三类方案/功能并列要点对比（工科实心栏头细框三栏）',
        'tags': ['三栏对照', '实心栏头', '细框', '方法对比', '并行流程', 'three-col', 'method'],
        'summary': '三等分栏采用深蓝实心栏头（#2F5597 白字）配白底深蓝完整细框容器承载 PowerPoint 原生列表，无装饰性浮空横条。',
    },
    {
        'id': 'macro-logic-chain',
        'name': '文章全貌多步论证链（浅蓝定位条 + 横向推导）',
        'logic': '论文通篇结构梳理（Problem → Gap → Idea → Proof → Why → Limitation）',
        'tags': ['文章结构', '论证链', 'Problem', 'Gap', 'Idea', 'Proof', 'macro-logic'],
        'summary': '复刻顶刊文献全貌拆解页：顶部浅蓝圆角核心定位条 + 4–6 栏横向箭头串联的论证列 + 底部深红总结标牌与出处。',
    },
    {
        'id': 'process-step-spec',
        'name': '工艺路线双层步骤清单（粗体步骤 + 灰字参数）',
        'logic': '工艺流程 / 实验制备步骤与具体参数（配右侧器件结构图）',
        'tags': ['工艺路线', '制备流程', '实验步骤', '参数', 'process', 'fabrication'],
        'summary': '上方一句精炼流程总结，下方按序号排布“粗体步骤名 + 缩进钢灰工艺参数”双层结构，适合左文右图。',
    },
    {
        'id': 'dashed-badge-groups',
        'name': '虚线分框 + 居中深红骑边标牌',
        'logic': '分组文献归类 / 阶段性已完成实验汇总',
        'tags': ['虚线框', '骑边标牌', '引用文献', '实验进展', 'dashed', 'groups'],
        'summary': '深红标牌骑跨虚线/细实线框，可居中或偏左；可分组放文献、原生列表和图证。',
    },
    {
        'id': 'taxonomy-branch-list',
        'name': '总-分树状分类 + 年份/属性标签',
        'logic': '研究方向分类 / 技术路线谱系与时间演进',
        'tags': ['分类', '树状图', '技术路线', '年份标签', 'taxonomy', 'branch'],
        'summary': '保留总标、条目和年份标，或用带条件短标的两级决策分支。',
    },
    {
        'id': 'three-col-flow',
        'name': '三栏虚线框 + 柔色顶盖纵向步骤流',
        'logic': '三种并行技术路线 / 评测流程的逐步拆解对比',
        'tags': ['三栏流程', '虚线框', '纵向步骤', '对比', 'three-col-flow', 'pipeline'],
        'summary': '顶部浅蓝核心思想条 + 三栏虚线框配柔绿/浅蓝/浅黄圆角顶标 + 框内 3 步纵向箭头流 + 底部一句总括结论。',
    },
    {
        'id': 'top-bottom-compare',
        'name': '上下方案对比（粗虚线中分界）',
        'logic': '方案 B v.s. 方案 A 上下对照（旧方案 vs 新方案）',
        'tags': ['上下对比', '方案对照', '虚线分界', 'vs', 'compare'],
        'summary': '顶部深红对比标牌，上半区呈现基线方案，中部黑色粗虚线横贯分界，下半区呈现改进方案与原生 3D 箭头优势总结。',
    },
    {
        'id': 'text-left-annotated-stack',
        'name': '左多段标牌文 + 右三图对应标注堆叠',
        'logic': '左文提炼 3 类核心维度（红字高亮）↔ 右侧纵向 3 张对应示意图（红字类别标 + 蓝字作者出处）',
        'tags': ['图文对应', '左文右三图', '标注堆叠', '研究背景', 'annotated-stack', 'figure-text'],
        'summary': '复刻 02_周 S02：左 48% 深红标牌多段递进清单（红字点出分类关键词），右 49% 纵向堆叠 2–3 张示意图并配红字类别标与蓝字斜体出处，逻辑一一对应。',
    },
    {
        'id': 'banner-schematic-spec-inset',
        'name': '浅蓝定位条 + 左主结构图 + 中参数 + 右下实拍插图',
        'logic': '单器件/系统全貌介绍（顶部一句话定调 + 左 3D 结构图 + 中间定量参数 + 右下显微实拍图）',
        'tags': ['器件结构', '三区图文', '实拍插图', '浅蓝定位条', 'schematic-inset', 'device'],
        'summary': '复刻 02_周 S07：顶部浅蓝定位条，左 39% 主结构图与图注，中部深红双标牌列定量尺寸/层厚参数，右下嵌实拍显微照片与图注。',
    },
    {
        'id': 'banner-flow-figure-steps',
        'name': '浅蓝流程条 + 左全高工艺流程图 + 右红方框步骤',
        'logic': '工艺/实验流程图解（左 63% 完整流程示意图 ↔ 右 34% 红色小方块同步步骤拆解）',
        'tags': ['工艺流程图', '左图右步骤', '红方框', '制造路线', 'flow-steps', 'fabrication'],
        'summary': '复刻 02_周 S08：顶部浅蓝流程标题条，左 63% 大尺寸工艺流程图与居中粗体图名，右 34% 对齐排布 PowerPoint 原生红方框（square_sm）逐步说明。',
    },
    {
        'id': 'question-panels-mechanism',
        'name': '顶行标牌设问 + 中排多图机理 + 底部耦合总结',
        'logic': '科学设问 → 多图并列证据 → 逐条机理拆解 → 一句话红字耦合总括',
        'tags': ['物理机制', '设问引导', '多图读图', '耦合结论', 'mechanism-panels', 'figure-readout'],
        'summary': '复刻非均匀 S06：顶行深红标牌配同行核心设问，中排 2–3 张并列机理图与对齐图注，底部全宽 3D 箭头解读 + 居中深红粗体总括结论。',
    },
]

LIST_BLOCK_CATALOG.extend([
    {
        'id': 'evidence-matrix', 'name': '双维度实验图与对齐判读',
        'logic': '工况 × 样品或指标 → 分行分列读图',
        'tags': ['证据矩阵', '工况', '显微图', '测试曲线'],
        'summary': '共享条件栏头和行标；右跨行、同行或底通栏配原生列表，图槽按列对齐。',
    },
    {
        'id': 'parallel-evidence-columns', 'name': '并列路线各配图证',
        'logic': '两三条路线按同维度对照，各有图证与结论',
        'tags': ['同维对照', '独立图注', '实心栏头'],
        'summary': '两到三列实心栏头、等高图槽、独立图注与原生读图列表。',
    },
    {
        'id': 'figure-detail-callout', 'name': '全图选区与局部放大',
        'logic': '全图定位 → 对应局部 → 判读',
        'tags': ['局部放大', '双虚线', '结构示意'],
        'summary': '左侧全图选区以双虚线对应右侧放大证据；虚线与选区可原生编辑。',
    },
    {
        'id': 'staged-process-lanes', 'name': '多阶段工艺与逐帧截面',
        'logic': '工艺分阶段 → 每阶段逐帧演进 → 共享图例',
        'tags': ['多阶段工艺', '截面', '泳道'],
        'summary': '左阶段轴，右侧多行截面图链；原生箭头连接相邻工序。',
    },
    {
        'id': 'milestone-timeline', 'name': '里程碑时间轴及现场证据',
        'logic': '显式时间或当前进度 → 同列证据或当步内容',
        'tags': ['里程碑', '时间轴', '状态'],
        'summary': '可用顶、中、底时间轴；实点、强调点、空点对应已完成、当前、待办。',
    },
    {
        'id': 'hub-and-spoke', 'name': '核心装置与辐射要点',
        'logic': '同一核心 → 多个独立用途、要素或理由',
        'tags': ['中心辐射', '核心装置', '多应用'],
        'summary': '中心主图两侧连接 2–6 个短图文要点，强调无固定先后的归属。',
    },
])


LIST_BLOCK_CATALOG.extend([
    {'id': 'phase-method-matrix', 'name': '阶段轴 × 技术路线',
     'tags': ['研究阶段', '技术路线', '方法矩阵'],
     'logic': '按阶段横向比较，沿路线纵向追踪从任务到证据。',
     'summary': '左侧圆形阶段轴；右侧各路线按同一基线排列标题、方法和证据，支持重点列红虚线。'},
    {'id': 'linked-feedback-panels', 'name': '跨区依赖与反馈',
     'tags': ['反馈', '折线', '跨区依赖', '汇入'],
     'logic': '方法、设计与应用通过明示的方向传递信息。',
     'summary': '左右分区独立，走线通道承载原生折线、跨行依赖与标注，可配置单向或返回。'},
    {'id': 'evidence-composition', 'name': '证据合成与结果',
     'tags': ['证据合成', '贡献', '等号', '综合判断'],
     'logic': '分别展示各分量的证据，用加号与等号显式合成结果。',
     'summary': '图证行与判断、理由逐列对齐，或左侧组合加右侧验收结果。'},
    {'id': 'decision-tables', 'name': '进度、指标与风险决策表',
     'tags': ['风险等级', '进度', '量化指标', '原生表格'],
     'logic': '按独立类别查表，并在需要时对齐难点与措施。',
     'summary': '可编辑独立单表或并表；按行测高，支持风险等级与分组标签。'},
    {'id': 'layered-arch-paired-figs', 'name': '左分层标签条 + 右逐行图证 + 底虚线总结框',
     'tags': ['分层架构', '控制逻辑', '左文右图', '逐行对齐', '底部虚线框', '红字高亮', '工科组会'],
     'logic': '2–4 层系统/方法架构与右侧对应图证逐行对齐，底部虚线框收束总括结论。',
     'summary': '左侧深蓝小标签配浅灰条与句内红字高亮，右侧逐行对齐仿真/实验图与楷体图注，底部居中蓝色虚线结论框。'},
    {'id': 'ablation-flow-matrix', 'name': '左虚线闭环流 + 右三列四色消融对照矩阵',
     'tags': ['消融实验', '基线对比', '策略演进', '四色行对应', '闭环流程', '底部虚线框', 'ablation'],
     'logic': '左闭环流程箭头指向右“基线→试验→经验总结”三列对照，行内同色映射，底部虚线框下结论。',
     'summary': '左虚线框纵向闭环流 + 红箭头映射至右三列柔和四色对照框（块箭头推进）+ 楷体列注 + 底部虚线总结框。'},
    {'id': 'asymmetric-shift-compare', 'name': '左灰旧重点 vs 右蓝新重点非对称对比',
     'tags': ['研究转向', '对象重定义', '旧新对比', '非对称对比', '底部双虚线框', '重点聚焦'],
     'logic': '用窄灰旧方案与宽蓝新方案的面积/色重反差呈现研究聚焦转向，底部双虚线框交代目标与收益。',
     'summary': '左约37%浅灰弱化旧重点（图+局限要点），右约60%深蓝突出新重点主图，底部左右双蓝色虚线框分列目标与优势。'},
])


LIST_BLOCK_BY_ID = {item['id']: item for item in LIST_BLOCK_CATALOG}

LOGIC_LAYOUT_CATALOG = [
    {
        'logic': '目录与汇报议程',
        'when': '开场目录页、章节总览',
        'chrome': 'cn-lab-crimson',
        'block': 'toc-dotted-agenda',
        'notes': '搭配 title_align="center"，纯白留白配红点虚线与末端圆点。',
    },
    {
        'logic': '文章全貌 / 论证主干总览',
        'when': '单篇顶刊论文的 Problem → Gap → Idea → Proof → Why → Limitation 全景梳理',
        'chrome': 'cn-lab-crimson',
        'block': 'macro-logic-chain',
        'notes': '顶部浅蓝核心定位条 + 5–6 列横向箭头推导 + 右下深红定位标与出处。',
    },
    {
        'logic': '单篇文献速览（左文右图）',
        'when': '介绍论文题目、期刊/DOI、研究团队与核心创新点，右侧配架构/器件图',
        'chrome': 'cn-journal-club',
        'block': 'paper-meta-brief',
        'notes': '左 52% 放 paper-meta-brief，右 45% 放论文核心示意图或图表。',
    },
    {
        'logic': '工艺路线 / 实验制备流程',
        'when': '4–8 步连续工艺与具体温度/厚度/设备参数，右侧配器件截面图',
        'chrome': 'cn-lab-crimson',
        'block': 'process-step-spec',
        'notes': '粗体步骤名 + 缩进钢灰参数双层排布，避免大段文字挤成一团。',
    },
    {
        'logic': '问题 → 现象 → 分析 → 验证（纵向递进）',
        'when': '组会问题排查、研究背景/设计目标/主要关注点、下周计划',
        'chrome': 'cn-lab-crimson',
        'block': 'crimson-tag-stack',
        'notes': '深红圆角标牌逐段推进，末节可设 inline=True 实现标牌与结论同行。',
    },
    {
        'logic': '实验验证闭环（数据 + 底部逻辑链）',
        'when': '上方展示实验图/对照表/局限分析，底部一句话串联“测量→提取→统计→证明”',
        'chrome': 'cn-lab-crimson',
        'block': 'verification-chain',
        'notes': '上方配图表或 two-col-contrast，底部 1.65 in 放 verification-chain。',
    },
    {
        'logic': '分组文献归类 / 已完成实验汇总',
        'when': '按主题整理参考文献、已完成实验清单，或将组内图证和判读归于同一骑边标牌',
        'chrome': 'cn-lab-crimson',
        'block': 'dashed-badge-groups',
        'notes': '居中深红圆角标牌骑跨在虚线框上边框，视觉归属感极强。',
    },
    {
        'logic': '总-分方向分类 + 时间演进',
        'when': '概览技术路线类别与年份，或按分支条件选择下一步实验动作',
        'chrome': 'cn-lab-crimson',
        'block': 'taxonomy-branch-list',
        'notes': '左侧深红总标 + 树状分叉线 + 右侧原生 3D 箭头与浅蓝年份标。',
    },
    {
        'logic': '三种并行方法/流程逐步对比',
        'when': '对比 3 种实验/仿真/测试路线的各自执行步骤',
        'chrome': 'cn-lab-crimson',
        'block': 'three-col-flow',
        'notes': '顶部浅蓝核心思想条 + 三栏虚线框配柔色顶标与纵向箭头流。',
    },
    {
        'logic': '上下方案对照（旧方案 v.s. 新方案）',
        'when': '清晰对比两种工艺/转移/架构方案的结构与优势',
        'chrome': 'cn-lab-crimson',
        'block': 'top-bottom-compare',
        'notes': '中部黑色粗虚线横贯分界，上下各承载一种方案。',
    },
    {
        'logic': '左文分类纲领 ↔ 右侧多图对应标注',
        'when': '左文点出 2–3 类技术维度，右侧纵向堆叠对应示意图并带红字类别名与蓝字文献出处（如 02_周 S02）',
        'chrome': 'cn-lab-crimson',
        'block': 'text-left-annotated-stack',
        'notes': '左侧红字关键词与右侧各图红字类别标严格呼应，逻辑感极强。',
    },
    {
        'logic': '单器件结构 + 定量参数 + 实拍印证（三区图文）',
        'when': '顶部定位条 + 左侧 3D 结构示意图 + 中间定量层厚/尺寸参数 + 右下光学/电镜实拍图（如 02_周 S07）',
        'chrome': 'cn-lab-crimson',
        'block': 'banner-schematic-spec-inset',
        'notes': '主图、参数、实物三区黄金比例协同，信息密度高而不杂乱。',
    },
    {
        'logic': '工艺流程图解（左大流程图 ↔ 右同步步骤）',
        'when': '左侧放完整工艺/实验流程示意图，右侧用红方框列表同步拆解每一步参数（如 02_周 S08）',
        'chrome': 'cn-lab-crimson',
        'block': 'banner-flow-figure-steps',
        'notes': '左 63% 流程图配居中粗体图名，右 34% 原生 square_sm 红方框列表。',
    },
    {
        'logic': '设问引导 + 多图机理证据 + 耦合总括结论',
        'when': '顶行深红标牌+科学设问，中排 2–3 张机理图与图注，底排 3D 箭头解读 + 居中红字总括（如非均匀 S06）',
        'chrome': 'cn-lab-crimson',
        'block': 'question-panels-mechanism',
        'notes': '从问题出发、用多图给出证据、用两句话讲清机理并收束到一句核心结论。',
    },
]


LOGIC_LAYOUT_CATALOG.extend([
    {'logic': '证据矩阵 / 工况 × 样品或测量项', 'when': '实验图和曲线同时按两个维度横纵比较',
     'chrome': 'cn-lab-crimson', 'block': 'evidence-matrix',
     'notes': '共享标牌和行列基准；判读可在右侧、各行或底部。'},
    {'logic': '同维对照 / 两三条并行路线各有图证', 'when': '各路线同时有自己的图证、图注与读图',
     'chrome': 'cn-defense-nav', 'block': 'parallel-evidence-columns',
     'notes': '实心栏头与图证、图注、读图分层对齐。'},
    {'logic': '全图定位 → 局部放大', 'when': '整体结构中有一个明确的局部区域需要放大',
     'chrome': 'cn-journal-club', 'block': 'figure-detail-callout',
     'notes': '全图选区与局部以双虚线对应。'},
    {'logic': '多阶段工艺 / 多帧截面泳道', 'when': '多阶段制程且每个阶段有多帧截图',
     'chrome': 'cn-lab-crimson', 'block': 'staged-process-lanes',
     'notes': '左阶段轴、右多帧逐步推进，共享图例。'},
    {'logic': '里程碑时间轴 / 当前进度', 'when': '时间、状态或量化预算是证据与任务的共同索引',
     'chrome': 'cn-academic-numbered-band', 'block': 'milestone-timeline',
     'notes': '按证据和跟进内容选轴位置；已完成、当前和待办可从节点样式读取。'},
    {'logic': '中心辐射 / 核心装置到多应用', 'when': '同一核心对应多个独立理由、要素或用法',
     'chrome': 'cn-academic-numbered-band', 'block': 'hub-and-spoke',
     'notes': '中心图连接左右要点；纯层级分类继续用分类积木。'},
])


LOGIC_LAYOUT_CATALOG.extend([
    {'logic': '研究阶段 × 技术路线', 'when': '按阶段横读，按路线纵读任务、方法与图证',
     'chrome': 'cn-defense-section-tab', 'block': 'phase-method-matrix',
     'notes': '独立阶段轴与列内向下关系，指定重点路线才画虚线。'},
    {'logic': '跨区依赖 / 设计反馈', 'when': '方法、设计、应用有明确回传、跨行连接或汇入',
     'chrome': 'cn-defense-title-band', 'block': 'linked-feedback-panels',
     'notes': '原生折线经预留边带走线，线标标出传递什么。'},
    {'logic': '证据合成 / 分量与综合判断', 'when': '多个分量共同支持一项综合结果或独立验收指标',
     'chrome': 'cn-defense-section-tab', 'block': 'evidence-composition',
     'notes': '明确合成关系；判断与理由沿图证列对齐。'},
    {'logic': '风险登记 / 进度与量化指标', 'when': '按类别查表，或对齐攻关难点与措施',
     'chrome': 'cn-defense-title-band', 'block': 'decision-tables',
     'notes': '风险分类和逐列对策各有自己的索引。'},
    {'logic': '先图后问', 'when': '各组图证分别引出一个可检验问题',
     'chrome': 'cn-defense-section-tab', 'block': 'parallel-evidence-columns',
     'notes': '每栏先放证据，再用向下箭头引出问题及说明。'},
    {'logic': '系统总览 / 子系统职责与验证', 'when': '全系统图配独立职责模块和验证图证',
     'chrome': 'cn-defense-title-band', 'block': 'hub-and-spoke',
     'notes': '用中心图或图组定位对象，底部子模块各接独立连接线。'},
    {'logic': '分层架构 / 控制逻辑逐行配图', 'when': '2–4 层方法或控制架构各有对应曲线/示意图，且需底部虚线收束',
     'chrome': 'cn-lab-blue', 'block': 'layered-arch-paired-figs',
     'notes': '无顶部浅色总结带；左侧深蓝标签配红字关键词，右侧逐行配图，底部居中虚线框给结论。'},
    {'logic': '消融实验 / 基线与试验策略演进', 'when': '左侧系统流程对应右侧“基线→改进→经验总结”多行对照并给出取舍结论',
     'chrome': 'cn-lab-blue', 'block': 'ablation-flow-matrix',
     'notes': '四色行对应降低跨列阅读成本，红箭头显式指出改造环节，底部虚线框明确取舍。'},
    {'logic': '研究焦点转向 / 旧方案与新聚焦对比', 'when': '解释为什么从宽泛/旧思路收敛到更聚焦的新研究对象或核心任务',
     'chrome': 'cn-lab-blue', 'block': 'asymmetric-shift-compare',
     'notes': '左窄灰弱化旧重点，右宽深蓝突出新重点，底部双虚线框交代研究目标与收益。'},
])


def recommend_layout_by_logic(query, limit=4):
    """Recommend authentic (chrome, block) presets based on narrative logic keywords."""
    tokens = [t.lower() for t in (query or '').split() if t.strip()]
    if not tokens:
        return LOGIC_LAYOUT_CATALOG[:limit]
    scored = []
    phrase = ' '.join(tokens)
    for item in LOGIC_LAYOUT_CATALOG:
        hay = ' '.join([item['logic'], item['when'], item['block'], item['notes']]).lower()
        score = sum(2 if tok in item['logic'].lower() or tok in item['block'].lower() else (1 if tok in hay else 0) for tok in tokens)
        if phrase in item['logic'].lower() or phrase == item['block']:
            score += 3
        if score > 0:
            scored.append((score, item))
    scored.sort(key=lambda pair: (-pair[0], pair[1]['block']))
    return [item for _, item in scored[:limit]]


def _crimson_badge_width(text, min_w=1.28, max_w=3.80):
    est = sum(0.24 if ord(ch) > 127 else 0.13 for ch in str(text)) + 0.42
    return round(max(min_w, min(max_w, est)), 3)


def _crimson_badge(x, y, text, *, h=0.40, w=None, fill='#890101', size=16.0):
    bw = w if w is not None else _crimson_badge_width(text)
    return {
        'type': 'shape',
        'shape': 'rounded',
        'corner_ratio': BADGE_CORNER_RATIO,
        'box': [x, y, bw, h],
        'fill': fill,
        'text': str(text),
        'size': size,
        'bold': True,
        'color': '#FFFFFF',
        'align': 'center',
        'valign': 'middle',
    }


def _summary_banner(x, y, w, text, *, h=0.50, fill='#DAE3F3', emphasis=None):
    objs = [
        {'type': 'shape', 'shape': 'rounded', 'box': [x, y, w, h], 'fill': fill},
        {
            'type': 'text',
            'box': [x + 0.18, y + 0.04, w - 0.36, h - 0.08],
            'text': str(text),
            'size': 18.0,
            'bold': True,
            'color': '#182738',
            'align': 'center',
            'valign': 'middle',
            'line_spacing': 1.1,
            'role': 'body',
            **({'emphasis': emphasis, 'emphasis_color': '#C00000'} if emphasis else {}),
        },
    ]
    return objs


def _figure_slot(box, fig, default_label='示意图槽位'):
    """Render an image object if fig['path'] exists, else a clean labeled dashed schematic frame."""
    fx, fy, fw, fh = (float(v) for v in box)
    if isinstance(fig, dict) and fig.get('path'):
        return [{'type': 'image', 'box': [fx, fy, fw, fh], 'path': str(fig['path']), 'fit': fig.get('fit', 'contain')}]
    lbl = (fig.get('placeholder') or fig.get('label') or fig.get('caption') or default_label) if isinstance(fig, dict) else default_label
    fill = fig.get('placeholder_fill', '#F8FAFC') if isinstance(fig, dict) else '#F8FAFC'
    return [
        {
            'type': 'shape', 'shape': 'rect', 'box': [fx, fy, fw, fh],
            'fill': fill, 'stroke': '#94A3B8', 'stroke_width': 1.2, 'dash': True,
            'text': str(lbl), 'size': 14.0, 'color': '#52657A', 'align': 'center', 'valign': 'middle',
        }
    ]


def build_open_list_block(
    preset_id,
    box,
    *,
    title='',
    items=None,
    pairs=None,
    left_col=None,
    right_col=None,
    kicker='',
    lead='',
    sections=None,
    steps=None,
    meta='',
    columns=None,
    bullet_style=None,
    banner='',
    banner_emphasis=None,
    groups=None,
    root_label='',
    footer_badge='',
    citation='',
    bottom_note='',
    top_scheme=None,
    bottom_scheme=None,
    figures=None,
    main_figure=None,
    inset_figure=None,
    question='',
    conclusion='',
    rows=None,
    stages=None,
    milestones=None,
    branches=None,
    phases=None,
    panels=None,
    links=None,
    tables=None,
    layout_options=None,
    font='Microsoft YaHei',
):
    """Generate PageScene object list for an approved non-AI / authentic lab layout block preset."""
    if preset_id not in LIST_BLOCK_BY_ID:
        raise ValueError(f'Unknown list block preset: {preset_id!r}. Valid: {", ".join(LIST_BLOCK_BY_ID)}')
    bx, by, w, h = (float(v) for v in box)
    box = (bx, by, w, h)
    opts = layout_options or {}
    if preset_id in ('evidence-matrix', 'parallel-evidence-columns', 'figure-detail-callout',
                     'staged-process-lanes', 'milestone-timeline', 'hub-and-spoke',
                     'dashed-badge-groups', 'taxonomy-branch-list'):
        from . import photo_layouts

    if preset_id in ('layered-arch-paired-figs', 'ablation-flow-matrix', 'asymmetric-shift-compare'):
        from . import lab_blue_layouts

        if preset_id == 'layered-arch-paired-figs':
            return lab_blue_layouts.layered_arch_paired_figs(box, sections, figures, font, conclusion=conclusion, **opts)
        if preset_id == 'ablation-flow-matrix':
            return lab_blue_layouts.ablation_flow_matrix(box, steps, columns, font, conclusion=conclusion, **opts)
        return lab_blue_layouts.asymmetric_shift_compare(box, left_col, right_col, font, conclusion=conclusion, **opts)

    if preset_id in ('phase-method-matrix', 'linked-feedback-panels', 'evidence-composition', 'decision-tables'):
        from . import defense_layouts

        if preset_id == 'phase-method-matrix':
            return defense_layouts.phase_method_matrix(box, phases, columns, font, lead=lead, conclusion=conclusion, **opts)
        if preset_id == 'linked-feedback-panels':
            return defense_layouts.linked_feedback_panels(box, panels, links, font, lead=lead, **opts)
        if preset_id == 'evidence-composition':
            return defense_layouts.evidence_composition(box, columns, font, lead=lead, conclusion=conclusion, **opts)
        return defense_layouts.decision_tables(box, tables, rows, font, lead=lead, conclusion=conclusion, **opts)

    if preset_id == 'evidence-matrix':
        return photo_layouts.evidence_matrix(box, rows, font, items=items, conclusion=conclusion, **opts)
    if preset_id == 'parallel-evidence-columns':
        return photo_layouts.parallel_evidence(box, columns, font, conclusion=conclusion, **opts)
    if preset_id == 'figure-detail-callout':
        return photo_layouts.figure_detail(box, main_figure, inset_figure, font, items=items, **opts)
    if preset_id == 'staged-process-lanes':
        return photo_layouts.process_lanes(box, stages, font, **opts)
    if preset_id == 'milestone-timeline':
        return photo_layouts.milestone_timeline(box, milestones, font, main_figure=main_figure,
                                               items=items, **opts)
    if preset_id == 'hub-and-spoke':
        return photo_layouts.hub_and_spoke(box, main_figure, columns, font, conclusion=conclusion, **opts)
    if preset_id == 'dashed-badge-groups':
        group_specs = groups or [{'tag': title or '已完成实验', 'items': items or []}]
        unresolved = any(isinstance(item, dict) and item.get('copy_ref') and not item.get('text')
                         for group in group_specs for key in ('items', 'refs', 'notes')
                         for item in group.get(key) or [])
        if not unresolved or any({'figure', 'dash', 'tag_align'} & group.keys() for group in group_specs):
            return photo_layouts.measured_groups(box, group_specs, font, bullet_style=bullet_style)
    if preset_id == 'taxonomy-branch-list' and branches:
        return photo_layouts.decision_tree(box, root_label or title or '研究方向分类', branches, font)
    objs = []
    if preset_id == 'top-rule-square':
        tag_h = 0.40 if title else 0.0
        if title:
            tag_w = min(w * 0.56, max(1.60, len(str(title)) * 0.24 + 0.52))
            objs.append({
                'type': 'shape', 'shape': 'rect',
                'box': [bx, by, round(tag_w, 3), tag_h],
                'fill': '#2F5597', 'text': str(title),
                'size': 17.0, 'bold': True, 'color': '#FFFFFF',
                'align': 'center', 'valign': 'middle',
            })
        box_y = by + (tag_h + 0.06 if title else 0.0)
        box_h = max(0.80, h - (box_y - by))
        objs.append({
            'type': 'shape', 'shape': 'rect',
            'box': [bx, round(box_y, 3), w, round(box_h, 3)],
            'fill': '#FFFFFF', 'stroke': '#2F5597', 'stroke_width': 1.5, 'dash': True,
        })
        objs.append({'type': 'list', 'box': [bx + 0.16, round(box_y + 0.12, 3), max(0.8, w - 0.32), max(0.6, box_h - 0.20)],
                     'size': 18, 'color': '#182738', 'bullet_style': 'square', 'bullet_color': '#2F5597',
                     'line_spacing': 1.3, 'space_after': 12, 'items': items or []})
    elif preset_id == 'journal-kv-table':
        top_offset = 0.44 if title else 0.02
        if title:
            objs.append({'type': 'text', 'box': [bx, by, w, 0.38], 'text': title, 'size': 17.5, 'bold': True, 'color': '#111827', 'role': 'label'})
        objs.append({'type': 'shape', 'shape': 'rect', 'box': [bx, by + top_offset, w, 0.022], 'fill': '#111827'})
        rows = pairs or []
        row_h = (h - top_offset - 0.12) / max(1, len(rows))
        for ri, (k, v) in enumerate(rows):
            ry = by + top_offset + 0.06 + ri * row_h
            if ri > 0:
                objs.append({'type': 'shape', 'shape': 'rect', 'box': [bx, ry, w, 0.010], 'fill': '#E2E8F0'})
            objs.append({'type': 'text', 'box': [bx, ry + 0.08, min(1.42, w * 0.28), row_h - 0.12], 'text': str(k),
                         'size': 16.5, 'bold': True, 'color': '#8B1E24', 'valign': 'middle', 'role': 'label'})
            objs.append({'type': 'text', 'box': [bx + min(1.48, w * 0.30), ry + 0.08, w - min(1.48, w * 0.30), row_h - 0.12],
                         'text': str(v), 'size': 16.5, 'color': '#182738', 'valign': 'middle', 'line_spacing': 1.25, 'role': 'note'})
        objs.append({'type': 'shape', 'shape': 'rect', 'box': [bx, by + h - 0.04, w, 0.022], 'fill': '#111827'})
    elif preset_id == 'clean-checklist':
        if title:
            objs.append({'type': 'text', 'box': [bx, by, w, 0.38], 'text': title, 'size': 17.5, 'bold': True, 'color': '#002060', 'role': 'label'})
            objs.append({'type': 'shape', 'shape': 'rect', 'box': [bx, by + 0.44, 0.85, 0.04], 'fill': '#C00000'})
        objs.append({'type': 'list', 'box': [bx, by + (0.62 if title else 0.06), w, h - (0.68 if title else 0.10)],
                     'size': 18, 'color': '#182738', 'bullet_style': 'check', 'bullet_color': '#0070C0',
                     'line_spacing': 1.3, 'space_after': 16, 'items': items or []})
    elif preset_id == 'two-col-contrast':
        lc = left_col or {'title': '现有局限', 'items': []}
        rc = right_col or {'title': '改进策略', 'items': []}
        objs.extend([
            {'type': 'shape', 'shape': 'rect', 'box': [bx, by, w, 0.024], 'fill': '#002060'},
            {'type': 'text', 'box': [bx, by + 0.14, w / 2 - 0.14, 0.36], 'text': lc.get('title', ''), 'size': 17, 'bold': True, 'color': '#8B1E24', 'role': 'label'},
            {'type': 'text', 'box': [bx + w / 2 + 0.16, by + 0.14, w / 2 - 0.16, 0.36], 'text': rc.get('title', ''), 'size': 17, 'bold': True, 'color': '#0070C0', 'role': 'label'},
            {'type': 'shape', 'shape': 'rect', 'box': [bx + w / 2, by + 0.14, 0.012, h - 0.24], 'fill': '#CBD5E1'},
            {'type': 'list', 'box': [bx, by + 0.62, w / 2 - 0.14, h - 0.68], 'size': 18, 'color': '#182738',
             'bullet_style': 'hollow_square', 'bullet_color': '#8B1E24', 'line_spacing': 1.3, 'space_after': 14, 'items': lc.get('items', [])},
            {'type': 'list', 'box': [bx + w / 2 + 0.16, by + 0.62, w / 2 - 0.16, h - 0.68], 'size': 18, 'color': '#182738',
             'bullet_style': 'check', 'bullet_color': '#0070C0', 'line_spacing': 1.3, 'space_after': 14, 'items': rc.get('items', [])},
        ])
    elif preset_id == 'vertical-stepper':
        steps = pairs or []
        colors = ['#002060', '#0070C0', '#C00000', '#1B7A8C']
        step_h = h / max(1, len(steps))
        objs.append({'type': 'shape', 'shape': 'rect', 'box': [bx + 0.14, by + 0.22, 0.022, max(0.4, h - step_h * 0.65)], 'fill': '#CBD5E1'})
        for idx, (st, sd) in enumerate(steps):
            col = colors[idx % len(colors)]
            sy = by + idx * step_h
            objs.extend([
                {'type': 'shape', 'shape': 'oval', 'box': [bx + 0.05, sy + 0.14, 0.20, 0.20], 'fill': col},
                {'type': 'text', 'box': [bx + 0.42, sy + 0.04, w - 0.44, 0.36], 'text': str(st), 'size': 17.5, 'bold': True, 'color': col, 'role': 'label'},
                {'type': 'text', 'box': [bx + 0.42, sy + 0.44, w - 0.44, max(0.45, step_h - 0.50)], 'text': str(sd), 'size': 16.5, 'color': '#182738', 'line_spacing': 1.3, 'role': 'note'},
            ])
    elif preset_id == 'kicker-circle-num':
        objs.extend([
            {'type': 'text', 'box': [bx, by, w, 0.28], 'text': kicker or title or 'KEY POINTS', 'size': 12.5, 'bold': True, 'color': '#8B1E24', 'role': 'label'},
            {'type': 'shape', 'shape': 'rect', 'box': [bx, by + 0.34, 0.90, 0.036], 'fill': '#002060'},
            {'type': 'list', 'box': [bx, by + 0.56, w, h - 0.62], 'size': 18, 'color': '#182738',
             'bullet_style': 'circle_num', 'bullet_color': '#002060', 'line_spacing': 1.3, 'space_after': 16, 'items': items or []},
        ])
    elif preset_id == 'lead-arrow-chain':
        objs.extend([
            {'type': 'text', 'box': [bx, by + 0.02, w, 0.72], 'text': lead or title, 'size': 18.5, 'bold': True, 'color': '#002060', 'line_spacing': 1.25, 'role': 'body'},
            {'type': 'shape', 'shape': 'rect', 'box': [bx, by + 0.84, w, 0.016], 'fill': '#0070C0'},
            {'type': 'list', 'box': [bx, by + 1.02, w, h - 1.08], 'size': 18, 'color': '#182738',
             'bullet_style': 'arrow', 'bullet_color': '#0070C0', 'line_spacing': 1.3, 'space_after': 14, 'items': items or []},
        ])
    elif preset_id == 'crimson-tag-stack':
        secs = sections or [{'tag': title or '研究要点', 'items': items or [], 'bullet_style': bullet_style or 'arrow'}]
        weights = [0.85 if sec.get('inline') else max(1, len(sec.get('items') or [])) + 0.95 for sec in secs]
        total_w = sum(weights) or 1.0
        cur_y = by
        for idx, sec in enumerate(secs):
            sh = (h - 0.14 * (len(secs) - 1)) * (weights[idx] / total_w)
            tag_text = str(sec.get('tag') or sec.get('title') or f'要点 {idx + 1}')
            b_style = sec.get('bullet_style') or bullet_style or 'arrow'
            badge_w = _crimson_badge_width(tag_text, min_w=1.28, max_w=min(3.40, w * 0.65))
            if sec.get('inline'):
                objs.append(_crimson_badge(bx, cur_y + 0.04, tag_text, h=0.40, w=badge_w, size=15.5))
                inline_items = sec.get('items') or []
                if len(inline_items) == 1 and isinstance(inline_items[0], str):
                    inline_text = inline_items[0]
                elif len(inline_items) == 1 and isinstance(inline_items[0], dict):
                    inline_text = inline_items[0].get('text', '')
                else:
                    inline_text = '；'.join(
                        it.get('text', '') if isinstance(it, dict) else str(it) for it in inline_items
                    )
                objs.append({
                    'type': 'text', 'box': [bx + badge_w + 0.18, cur_y + 0.02, max(1.0, w - badge_w - 0.18), max(0.46, sh - 0.04)],
                    'text': inline_text, 'size': 16.5, 'color': '#182738', 'valign': 'middle', 'line_spacing': 1.25, 'role': 'body',
                })
            else:
                objs.append(_crimson_badge(bx, cur_y, tag_text, h=0.40, w=badge_w, size=15.5))
                objs.append({
                    'type': 'list', 'box': [bx + 0.04, cur_y + 0.48, w - 0.04, max(0.55, sh - 0.52)],
                    'size': 17, 'color': '#182738', 'bullet_style': b_style, 'bullet_color': '#182738',
                    'line_spacing': 1.28, 'space_after': 8, 'items': sec.get('items') or [],
                })
            cur_y += sh + 0.14
    elif preset_id == 'toc-dotted-agenda':
        entries = items or []
        n = max(1, len(entries))
        row_h = min(1.08, h / n)
        start_y = by + max(0.0, (h - row_h * n) / 2.0)
        lw = min(w, 6.20)
        lx = bx + (w - lw) / 2.0
        for idx, entry in enumerate(entries):
            txt = entry.get('text', '') if isinstance(entry, dict) else str(entry)
            ry = start_y + idx * row_h
            objs.extend([
                {'type': 'text', 'box': [lx, ry, lw, 0.54], 'text': txt,
                 'size': 22, 'bold': False, 'color': '#182738', 'valign': 'bottom', 'role': 'body'},
                {'type': 'line', 'box': [lx, ry + 0.62, lw - 0.14, 0.0],
                 'points': [lx, ry + 0.62, lx + lw - 0.14, ry + 0.62],
                 'stroke': '#C00000', 'stroke_width': 1.6, 'dash': True},
                {'type': 'shape', 'shape': 'oval', 'box': [lx + lw - 0.11, ry + 0.57, 0.10, 0.10], 'fill': '#C00000'},
            ])
    elif preset_id == 'verification-chain':
        step_list = steps or items or []
        if title:
            objs.append(_crimson_badge(bx, by, title, h=0.40, size=15.5))
        chain_y = by + (0.50 if title else 0.04)
        chain_h = max(0.76, h - (0.54 if title else 0.08))
        n = max(1, len(step_list))
        arrow_gap = 0.36
        step_w = (w - arrow_gap * (n - 1)) / n
        for idx, st in enumerate(step_list):
            st_text = st.get('text', '') if isinstance(st, dict) else str(st)
            is_last = idx == n - 1
            sx = bx + idx * (step_w + arrow_gap)
            objs.extend([
                {'type': 'shape', 'shape': 'rect', 'box': [sx, chain_y, step_w, chain_h],
                 'fill': 'none', 'stroke': '#B8381E' if is_last else '#4472C4', 'stroke_width': 1.5},
                {'type': 'text', 'box': [sx + 0.08, chain_y + 0.06, step_w - 0.16, chain_h - 0.12],
                 'text': st_text, 'size': 16, 'bold': is_last,
                 'color': '#890101' if is_last else '#182738',
                 'align': 'center', 'valign': 'middle', 'line_spacing': 1.18, 'role': 'body'},
            ])
            if not is_last:
                objs.append({
                    'type': 'shape', 'shape': 'arrow',
                    'box': [sx + step_w + 0.07, chain_y + chain_h / 2.0 - 0.08, arrow_gap - 0.14, 0.16],
                    'fill': '#4472C4',
                })
    elif preset_id == 'paper-meta-brief':
        kicker_text = kicker or '文献信息'
        badge_w = _crimson_badge_width(kicker_text, min_w=1.28, max_w=2.10)
        objs.append(_crimson_badge(bx, by, kicker_text, h=0.38, w=badge_w, size=15.0))
        if meta:
            objs.append({
                'type': 'text', 'box': [bx + badge_w + 0.16, by + 0.02, max(1.0, w - badge_w - 0.16), 0.34],
                'text': str(meta), 'size': 12.0, 'italic': True, 'color': '#52657A',
                'valign': 'middle', 'role': 'caption',
            })
        title_h = 0.72 if title else 0.0
        if title:
            objs.append({
                'type': 'text', 'box': [bx, by + 0.46, w, title_h], 'text': title,
                'size': 18.5, 'bold': True, 'color': '#182738', 'line_spacing': 1.2, 'role': 'body',
            })
        rule_y = by + (1.24 if title else 0.46)
        objs.extend([
            {'type': 'shape', 'shape': 'rect', 'box': [bx, rule_y, w, 0.018], 'fill': '#B8381E'},
            {'type': 'list', 'box': [bx, rule_y + 0.14, w, max(0.8, h - (rule_y - by) - 0.18)],
             'size': 17, 'color': '#182738', 'bullet_style': bullet_style or 'arrow',
             'bullet_color': '#182738', 'line_spacing': 1.28, 'space_after': 10, 'items': items or []},
        ])
    elif preset_id == 'three-col-method':
        cols = columns or []
        n = max(1, len(cols))
        gap = 0.28
        col_w = (w - gap * (n - 1)) / n
        hdr_h = 0.56
        body_h = max(0.80, h - hdr_h)
        default_styles = ['square_sm', 'arrow', 'check', 'diamond']
        for ci, col in enumerate(cols):
            cx = bx + ci * (col_w + gap)
            acc = col.get('accent') or '#2F5597'
            b_style = col.get('bullet_style') or bullet_style or default_styles[ci % len(default_styles)]
            objs.extend([
                {'type': 'shape', 'shape': 'rect', 'box': [round(cx, 3), by, round(col_w, 3), hdr_h],
                 'fill': acc, 'text': str(col.get('title', '')),
                 'size': 17.5, 'bold': True, 'color': '#FFFFFF', 'align': 'center', 'valign': 'middle'},
                {'type': 'shape', 'shape': 'rect', 'box': [round(cx, 3), round(by + hdr_h, 3), round(col_w, 3), round(body_h, 3)],
                 'fill': '#FFFFFF', 'stroke': acc, 'stroke_width': 1.4},
                {'type': 'list', 'box': [round(cx + 0.14, 3), round(by + hdr_h + 0.14, 3), max(0.6, round(col_w - 0.28, 3)), max(0.6, round(body_h - 0.24, 3))],
                 'size': 16.5, 'color': '#182738', 'bullet_style': b_style, 'bullet_color': acc,
                 'line_spacing': 1.28, 'space_after': 10, 'items': col.get('items') or []},
            ])
    elif preset_id == 'macro-logic-chain':
        # Faithful to 01_周 S02: Top cool-blue summary banner + 4-6 horizontal columns connected by arrows + bottom crimson badge
        cur_y = by
        if banner or title:
            objs.extend(_summary_banner(bx, cur_y, w, banner or title, h=0.52, emphasis=banner_emphasis))
            cur_y += 0.68
        cols = columns or []
        n = max(1, len(cols))
        gap = 0.22
        col_w = (w - gap * (n - 1)) / n
        footer_reserve = 0.78 if (footer_badge or citation) else 0.04
        body_h = max(1.6, h - (cur_y - by) - footer_reserve - 0.46)
        for ci, col in enumerate(cols):
            cx = bx + ci * (col_w + gap)
            objs.append({
                'type': 'text', 'box': [cx, cur_y, col_w, 0.40],
                'text': str(col.get('title', '')), 'size': 17.0, 'bold': True,
                'color': '#182738', 'align': 'center', 'valign': 'middle', 'role': 'label',
            })
            objs.append({
                'type': 'shape', 'shape': 'rect',
                'box': [cx + 0.08, cur_y + 0.40, max(0.4, col_w - 0.16), 0.016],
                'fill': '#B8381E' if ci == 0 else '#CBD5E1',
            })
            if ci < n - 1:
                objs.append({
                    'type': 'shape', 'shape': 'arrow',
                    'box': [cx + col_w + 0.03, cur_y + 0.13, gap - 0.06, 0.14],
                    'fill': '#182738',
                })
            col_items = col.get('items') or []
            b_style = col.get('bullet_style') or ('number' if len(col_items) > 1 else 'none')
            objs.append({
                'type': 'list', 'box': [cx, cur_y + 0.50, col_w, body_h],
                'size': 16.0, 'color': '#182738', 'bullet_style': b_style, 'bullet_color': '#890101',
                'line_spacing': 1.22, 'space_after': 6, 'items': col_items,
            })
        if footer_badge or citation:
            fy = by + h - 0.72
            if footer_badge:
                fw = min(4.20, max(2.60, _crimson_badge_width(footer_badge, min_w=2.40, max_w=4.40)))
                objs.append(_crimson_badge(bx + w - fw, fy, footer_badge, h=0.40, w=fw, size=16.0))
            if citation:
                objs.append({
                    'type': 'text', 'box': [bx + w - 5.80, fy + 0.44, 5.80, 0.28],
                    'text': str(citation), 'size': 11.5, 'italic': True, 'color': '#4472C4',
                    'align': 'right', 'valign': 'middle', 'role': 'caption',
                })
    elif preset_id == 'process-step-spec':
        # Faithful to 01_周 S04: Top one-line summary + numbered bold steps with indented slate-gray parameter sub-lines
        cur_y = by
        if banner or title:
            objs.extend(_summary_banner(bx, cur_y, w, banner or title, h=0.48, fill='#EEF2F8', emphasis=banner_emphasis))
            cur_y += 0.62
        rows = pairs or []
        n = max(1, len(rows))
        avail_h = max(1.2, h - (cur_y - by))
        row_h = avail_h / n
        for idx, (step_head, step_spec) in enumerate(rows):
            ry = cur_y + idx * row_h
            objs.append({
                'type': 'text', 'box': [bx, ry, w, 0.34],
                'text': f'{idx + 1}. {step_head}', 'size': 17.0, 'bold': True,
                'color': '#182738', 'valign': 'bottom', 'line_spacing': 1.1, 'role': 'body',
            })
            objs.append({
                'type': 'text', 'box': [bx + 0.34, ry + 0.38, w - 0.34, max(0.32, row_h - 0.42)],
                'text': str(step_spec), 'size': 16.0, 'bold': False,
                'color': '#44546A', 'valign': 'top', 'line_spacing': 1.18, 'role': 'body',
            })
    elif preset_id == 'dashed-badge-groups':
        # Unresolved legacy copy_ref inputs can only reserve space until scene binding.
        grp_list = groups or [{'tag': title or '已完成实验', 'items': items or []}]
        n = max(1, len(grp_list))
        weights = [max(1.2, len(g.get('items') or g.get('refs') or []) + 0.8) for g in grp_list]
        total_w = sum(weights) or 1.0
        gap_y = 0.24
        cur_y = by
        for gi, grp in enumerate(grp_list):
            gh = (h - gap_y * (n - 1)) * (weights[gi] / total_w)
            tag_text = str(grp.get('tag') or grp.get('title') or f'分组 {gi + 1}')
            box_y = cur_y + 0.20
            box_h = max(0.90, gh - 0.20)
            objs.append({
                'type': 'shape', 'shape': 'rect', 'box': [bx, box_y, w, box_h],
                'fill': '#FBFBFB', 'stroke': '#7F8C9B', 'stroke_width': 1.5, 'dash': True,
            })
            bw = _crimson_badge_width(tag_text, min_w=1.90, max_w=min(4.20, w * 0.55))
            objs.append(_crimson_badge(bx + (w - bw) / 2.0, cur_y, tag_text, h=0.40, w=bw, size=16.0))
            if grp.get('refs') or grp.get('notes'):
                # Two-column literature group (left numbered refs + right arrow summary + attribution)
                left_w = w * 0.58 - 0.24
                right_x = bx + w * 0.58 + 0.06
                right_w = w * 0.42 - 0.22
                objs.append({
                    'type': 'list', 'box': [bx + 0.18, box_y + 0.28, left_w, max(0.50, box_h - 0.34)],
                    'size': 16.0, 'color': '#182738', 'bullet_style': grp.get('ref_style') or 'none',
                    'line_spacing': 1.20, 'space_after': 4, 'items': grp.get('refs') or [],
                })
                note_h = max(0.45, box_h - (0.64 if grp.get('source') else 0.34))
                objs.append({
                    'type': 'list', 'box': [right_x, box_y + 0.28, right_w, note_h],
                    'size': 16.0, 'color': '#182738', 'bullet_style': 'arrow', 'bullet_color': '#182738',
                    'line_spacing': 1.22, 'space_after': 6, 'items': grp.get('notes') or [],
                })
                if grp.get('source'):
                    objs.append({
                        'type': 'text', 'box': [right_x, box_y + box_h - 0.34, right_w, 0.28],
                        'text': str(grp['source']), 'size': 12.0, 'italic': True, 'color': '#52657A',
                        'align': 'right', 'valign': 'middle', 'role': 'caption',
                    })
            else:
                objs.append({
                    'type': 'list', 'box': [bx + 0.32, box_y + 0.32, w - 0.64, max(0.60, box_h - 0.42)],
                    'size': 18.0, 'color': '#182738', 'bullet_style': grp.get('bullet_style') or bullet_style or 'arrow',
                    'bullet_color': '#182738', 'line_spacing': 1.32, 'space_after': 12,
                    'items': grp.get('items') or [],
                })
            cur_y += gh + gap_y
    elif preset_id == 'taxonomy-branch-list':
        # Faithful to 非均匀 S03: Left crimson root badge + branching spine + right arrow items with soft-blue year pills
        root_w = min(3.15, w * 0.28)
        root_h = 0.62
        root_y = by + (h - root_h) / 2.0
        objs.append(_crimson_badge(bx, root_y, root_label or title or '研究方向分类', h=root_h, w=root_w, size=17.5))
        entries = pairs or [(it.get('text', '') if isinstance(it, dict) else str(it), '') for it in (items or [])]
        n = max(1, len(entries))
        row_h = h / n
        spine_x = bx + root_w + 0.36
        item_x = spine_x + 0.32
        tag_w = 1.18
        item_w = max(2.0, w - (item_x - bx) - tag_w - 0.16)
        # Horizontal stem from root badge to spine
        objs.append({'type': 'line', 'box': [bx + root_w, root_y + root_h / 2.0, spine_x - (bx + root_w), 0.0],
                     'points': [bx + root_w, root_y + root_h / 2.0, spine_x, root_y + root_h / 2.0],
                     'stroke': '#8C9BAE', 'stroke_width': 1.4})
        first_cy = by + row_h * 0.5
        last_cy = by + row_h * (n - 0.5)
        if n > 1:
            objs.append({'type': 'line', 'box': [spine_x, first_cy, 0.0, last_cy - first_cy],
                         'points': [spine_x, first_cy, spine_x, last_cy],
                         'stroke': '#8C9BAE', 'stroke_width': 1.4})
        for idx, (label_text, pill_text) in enumerate(entries):
            ry = by + idx * row_h
            cy = ry + row_h * 0.5
            objs.append({'type': 'line', 'box': [spine_x, cy, item_x - 0.06 - spine_x, 0.0],
                         'points': [spine_x, cy, item_x - 0.06, cy],
                         'stroke': '#8C9BAE', 'stroke_width': 1.4})
            objs.append({
                'type': 'list', 'box': [item_x, cy - 0.24, item_w, 0.52],
                'size': 18.0, 'color': '#182738', 'bullet_style': 'arrow', 'bullet_color': '#182738',
                'line_spacing': 1.15, 'space_after': 0,
                'items': [{'text': str(label_text)}],
            })
            if pill_text:
                objs.append({
                    'type': 'shape', 'shape': 'rounded',
                    'box': [bx + w - tag_w, cy - 0.20, tag_w, 0.40],
                    'fill': '#DEEBF7', 'text': str(pill_text),
                    'size': 14.5, 'bold': True, 'color': '#182738', 'align': 'center', 'valign': 'middle',
                })
    elif preset_id == 'three-col-flow':
        # Faithful to 02_周 S11: Top cool-blue idea banner + 3 dashed columns with soft colored top pills + vertical arrow flow + bottom takeaway
        cur_y = by
        if banner or title:
            objs.extend(_summary_banner(bx, cur_y, w, banner or title, h=0.50, emphasis=banner_emphasis))
            cur_y += 0.66
        note_h = 0.50 if bottom_note else 0.0
        col_h = max(2.2, h - (cur_y - by) - note_h - (0.12 if bottom_note else 0.0))
        cols = columns or []
        n = max(1, len(cols))
        gap = 0.26
        col_w = (w - gap * (n - 1)) / n
        pill_fills = ['#C5E0B4', '#BDD7EE', '#FFE699', '#F8CBAD']
        for ci, col in enumerate(cols):
            cx = bx + ci * (col_w + gap)
            box_y = cur_y + 0.20
            box_h = col_h - 0.20
            objs.append({
                'type': 'shape', 'shape': 'rounded', 'box': [cx, box_y, col_w, box_h],
                'fill': '#FBFBFB', 'stroke': '#8C9BAE', 'stroke_width': 1.3, 'dash': True,
            })
            pill_w = min(col_w - 0.36, _crimson_badge_width(col.get('title', ''), min_w=1.80, max_w=col_w - 0.30))
            objs.append({
                'type': 'shape', 'shape': 'rounded',
                'box': [cx + (col_w - pill_w) / 2.0, cur_y, pill_w, 0.42],
                'fill': col.get('accent') or pill_fills[ci % len(pill_fills)],
                'text': str(col.get('title', '')), 'size': 16.5, 'bold': True,
                'color': '#182738', 'align': 'center', 'valign': 'middle',
            })
            col_steps = col.get('steps') or col.get('items') or []
            ns = max(1, len(col_steps))
            inner_top = box_y + 0.38
            inner_h = box_h - 0.56
            arrow_h = 0.26
            step_h = (inner_h - arrow_h * (ns - 1)) / ns
            step_w = col_w - 0.56
            sx = cx + 0.28
            for si, st in enumerate(col_steps):
                st_text = st.get('text', '') if isinstance(st, dict) else str(st)
                sy = inner_top + si * (step_h + arrow_h)
                objs.extend([
                    {'type': 'shape', 'shape': 'rect', 'box': [sx, sy, step_w, step_h],
                     'fill': '#FFFFFF', 'stroke': '#890101', 'stroke_width': 1.2},
                    {'type': 'text', 'box': [sx + 0.08, sy + 0.04, step_w - 0.16, step_h - 0.08],
                     'text': st_text, 'size': 16.0, 'color': '#182738',
                     'align': 'center', 'valign': 'middle', 'line_spacing': 1.15, 'role': 'body'},
                ])
                if si < ns - 1:
                    objs.append({
                        'type': 'line',
                        'box': [cx + col_w / 2.0, sy + step_h, 0.0, arrow_h],
                        'points': [cx + col_w / 2.0, sy + step_h, cx + col_w / 2.0, sy + step_h + arrow_h],
                        'stroke': '#890101', 'stroke_width': 1.5,
                    })
        if bottom_note:
            objs.append({
                'type': 'list', 'box': [bx + 0.40, by + h - 0.46, w - 0.80, 0.44],
                'size': 17.0, 'bold': True, 'color': '#182738', 'bullet_style': 'arrow',
                'bullet_color': '#890101', 'items': [{'text': str(bottom_note)}],
            })
    elif preset_id == 'top-bottom-compare':
        # Faithful to 等离子体 S07: Top crimson comparison badge + upper scheme + bold black dashed divider + lower scheme
        cur_y = by
        if title:
            bw = _crimson_badge_width(title, min_w=2.40, max_w=min(6.40, w * 0.72))
            objs.append(_crimson_badge(bx, cur_y, title, h=0.40, w=bw, size=16.0))
            cur_y += 0.54
        avail_h = max(2.2, h - (cur_y - by))
        mid_y = cur_y + avail_h * 0.48
        ts = top_scheme or {'title': '方案 B：基线方案', 'items': []}
        bs = bottom_scheme or {'title': '方案 A：改进方案', 'items': []}
        objs.extend([
            {'type': 'text', 'box': [bx, cur_y, w, 0.38], 'text': str(ts.get('title', '')),
             'size': 17.5, 'bold': True, 'color': '#3D506C', 'valign': 'middle', 'role': 'label'},
            {'type': 'list', 'box': [bx + 0.08, cur_y + 0.44, w - 0.08, max(0.8, mid_y - cur_y - 0.56)],
             'size': 16.5, 'color': '#182738', 'bullet_style': ts.get('bullet_style') or 'hollow_square',
             'bullet_color': '#3D506C', 'line_spacing': 1.25, 'space_after': 8, 'items': ts.get('items') or []},
            {'type': 'line', 'box': [bx, mid_y, w, 0.0], 'points': [bx, mid_y, bx + w, mid_y],
             'stroke': '#182738', 'stroke_width': 2.0, 'dash': True},
            {'type': 'text', 'box': [bx, mid_y + 0.16, w, 0.38], 'text': str(bs.get('title', '')),
             'size': 17.5, 'bold': True, 'color': '#890101', 'valign': 'middle', 'role': 'label'},
            {'type': 'list', 'box': [bx + 0.08, mid_y + 0.60, w - 0.08, max(0.8, by + h - mid_y - 0.64)],
             'size': 16.5, 'color': '#182738', 'bullet_style': bs.get('bullet_style') or 'arrow',
             'bullet_color': '#890101', 'line_spacing': 1.25, 'space_after': 8, 'items': bs.get('items') or []},
        ])
    elif preset_id == 'text-left-annotated-stack':
        # Faithful to 02_周 S02: Left crimson-tag-stack (red keywords) <-> Right 2-3 stacked annotated figures (red category + blue citation)
        left_w = w * 0.48
        right_x = bx + w * 0.51
        right_w = w * 0.49
        objs.extend(build_open_list_block(
            'crimson-tag-stack', [bx, by, left_w, h],
            sections=sections or [{'tag': title or '研究背景', 'items': items or [], 'bullet_style': bullet_style or 'arrow'}],
        ))
        figs = figures or []
        nf = max(1, len(figs))
        gap_y = 0.14
        slot_h = (h - gap_y * (nf - 1)) / nf
        for fi, fig in enumerate(figs):
            sy = by + fi * (slot_h + gap_y)
            cap_h = 0.34
            img_h = max(0.75, slot_h - cap_h - 0.06)
            img_w = right_w - (1.65 if fig.get('source') else 0.10)
            objs.extend(_figure_slot([right_x, sy, img_w, img_h], fig, default_label=f'示意图 {fi + 1}'))
            if fig.get('source'):
                objs.append({
                    'type': 'text', 'box': [right_x + img_w + 0.08, sy + img_h - 0.38, right_w - img_w - 0.08, 0.36],
                    'text': str(fig['source']), 'size': 13.0, 'italic': True, 'color': '#0070C0',
                    'align': 'left', 'valign': 'bottom', 'role': 'caption',
                })
            if fig.get('label') or fig.get('caption'):
                objs.append({
                    'type': 'text', 'box': [right_x, sy + img_h + 0.04, img_w, cap_h],
                    'text': str(fig.get('label') or fig.get('caption')), 'size': 15.5, 'bold': True,
                    'color': '#C00000', 'align': 'center', 'valign': 'middle', 'role': 'label',
                })
    elif preset_id == 'banner-schematic-spec-inset':
        # Faithful to 02_周 S07: Top cool-blue banner + Left primary schematic + Middle crimson dual-tag specs + Bottom-right inset photo
        cur_y = by
        if banner or title:
            objs.extend(_summary_banner(bx, cur_y, w, banner or title, h=0.52, emphasis=banner_emphasis))
            cur_y += 0.68
        body_h = max(2.6, h - (cur_y - by))
        left_w = w * 0.38
        mid_x = bx + w * 0.41
        mid_w = w * 0.59
        # Left primary schematic + two-line centered caption
        mf = main_figure or {'caption': '主结构示意图', 'subcaption': ''}
        cap_total_h = 0.72 if mf.get('subcaption') else 0.40
        objs.extend(_figure_slot([bx, cur_y + 0.06, left_w, body_h - cap_total_h - 0.14], mf, default_label='主结构示意图'))
        objs.append({
            'type': 'text', 'box': [bx, cur_y + body_h - cap_total_h, left_w, 0.36],
            'text': str(mf.get('caption', '')), 'size': 16.0, 'bold': True,
            'color': '#182738', 'align': 'center', 'valign': 'middle', 'role': 'label',
        })
        if mf.get('subcaption'):
            objs.append({
                'type': 'text', 'box': [bx, cur_y + body_h - 0.36, left_w, 0.34],
                'text': str(mf['subcaption']), 'size': 13.0, 'color': '#52657A',
                'align': 'center', 'valign': 'top', 'role': 'caption',
            })
        # Middle-top full-width section (e.g. 非对称接触)
        secs = sections or []
        top_sec_h = 1.25 if len(secs) >= 2 else 0.0
        if secs:
            s0 = secs[0]
            if len(secs) >= 2:
                objs.append(_crimson_badge(mid_x, cur_y + 0.06, s0.get('tag', '核心特征'), h=0.40, size=15.5))
                objs.append({
                    'type': 'list', 'box': [mid_x + 0.04, cur_y + 0.54, mid_w - 0.04, 0.68],
                    'size': 16.5, 'color': '#182738', 'bullet_style': s0.get('bullet_style') or 'arrow',
                    'bullet_color': '#182738', 'line_spacing': 1.22, 'space_after': 6, 'items': s0.get('items') or [],
                })
        # Lower-middle spec list + bottom-right inset micrograph
        lower_y = cur_y + top_sec_h + 0.08
        lower_h = max(1.8, body_h - top_sec_h - 0.10)
        spec_w = mid_w * 0.56
        inset_x = mid_x + mid_w * 0.59
        inset_w = mid_w * 0.41
        s_lower = secs[1] if len(secs) >= 2 else (secs[0] if secs else {'tag': '结构参数', 'items': items or []})
        objs.append(_crimson_badge(mid_x, lower_y, s_lower.get('tag', '结构参数'), h=0.40, size=15.5))
        objs.append({
            'type': 'list', 'box': [mid_x + 0.04, lower_y + 0.50, spec_w - 0.04, max(1.0, lower_h - 0.52)],
            'size': 16.5, 'color': '#182738', 'bullet_style': s_lower.get('bullet_style') or 'arrow',
            'bullet_color': '#182738', 'line_spacing': 1.28, 'space_after': 8, 'items': s_lower.get('items') or [],
        })
        inf = inset_figure or {'caption': '器件实拍显微照片'}
        objs.extend(_figure_slot([inset_x, lower_y + 0.46, inset_w, max(1.0, lower_h - 0.90)], inf, default_label='实拍显微照片'))
        if inf.get('caption'):
            objs.append({
                'type': 'text', 'box': [inset_x, lower_y + lower_h - 0.40, inset_w, 0.38],
                'text': str(inf['caption']), 'size': 15.0, 'bold': True,
                'color': '#182738', 'align': 'center', 'valign': 'middle', 'role': 'label',
            })
    elif preset_id == 'banner-flow-figure-steps':
        # Faithful to 02_周 S08: Top cool-blue banner + Left 63% process flowchart figure + Right 34% red square_sm synchronized steps
        cur_y = by
        if banner or title:
            objs.extend(_summary_banner(bx, cur_y, w, banner or title, h=0.50, emphasis=banner_emphasis))
            cur_y += 0.66
        body_h = max(2.6, h - (cur_y - by))
        left_w = w * 0.63
        right_x = bx + w * 0.66
        right_w = w * 0.34
        mf = main_figure or {'caption': '器件制造工艺路线'}
        cap_h = 0.42 if mf.get('caption') else 0.0
        objs.extend(_figure_slot([bx, cur_y + 0.04, left_w, body_h - cap_h - 0.12], mf, default_label='工艺流程示意图'))
        if mf.get('caption'):
            objs.append({
                'type': 'text', 'box': [bx, cur_y + body_h - cap_h, left_w, cap_h],
                'text': str(mf['caption']), 'size': 16.5, 'bold': True,
                'color': '#182738', 'align': 'center', 'valign': 'middle', 'role': 'label',
            })
        objs.append({
            'type': 'list', 'box': [right_x, cur_y + 0.04, right_w, body_h - 0.08],
            'size': 17.0, 'color': '#182738', 'bullet_style': bullet_style or 'square_sm',
            'bullet_color': '#C00000', 'line_spacing': 1.32, 'space_after': 14,
            'items': items or [],
        })
    elif preset_id == 'question-panels-mechanism':
        # Faithful to 非均匀 S06: Top crimson tag + inline guiding question -> Middle 2-3 mechanism panels + captions -> Bottom arrow bullets + centered crimson conclusion
        cur_y = by
        tag_text = title or kicker or '物理机制分析'
        bw = _crimson_badge_width(tag_text, min_w=1.80, max_w=3.20)
        objs.append(_crimson_badge(bx, cur_y, tag_text, h=0.42, w=bw, size=16.0))
        if question:
            objs.append({
                'type': 'text', 'box': [bx + bw + 0.22, cur_y + 0.02, max(2.0, w - bw - 0.22), 0.40],
                'text': str(question), 'size': 17.5, 'bold': False, 'color': '#182738',
                'valign': 'middle', 'role': 'body',
            })
        cur_y += 0.56
        # Middle multi-panel figure row + bottom-anchored 18pt list tightly above conclusion
        figs = figures or [{'caption': 'Fig. a 机理示意'}, {'caption': 'Fig. b 能带关系'}, {'caption': 'Fig. c 场强模拟'}]
        nf = max(1, len(figs))
        gap_x = 0.22
        panel_w = (w - gap_x * (nf - 1)) / nf
        conc_y = by + h - 0.34
        list_h = 0.0
        if items:
            chars_per_line = max(16.0, (w - 0.32) / 0.242)
            total_lines = 0
            for it in items:
                txt = it.get('text', '') if isinstance(it, dict) else str(it)
                wlen = sum(1.0 if ord(ch) > 127 else 0.52 for ch in txt)
                total_lines += max(1, int((wlen + chars_per_line - 0.01) // chars_per_line))
            list_h = round(min(2.05, max(0.72, total_lines * 0.30 + max(0, len(items) - 1) * 0.10 + 0.04)), 3)
        list_y = (conc_y - list_h - 0.04) if conclusion else (by + h - list_h - 0.04)
        panel_area_h = max(1.9, (list_y if items else conc_y) - cur_y - 0.10)
        img_h = max(1.4, panel_area_h - 0.38)
        for fi, fig in enumerate(figs):
            px = bx + fi * (panel_w + gap_x)
            objs.extend(_figure_slot([px, cur_y, panel_w, img_h], fig, default_label=f'机理图 {fi + 1}'))
            if fig.get('caption'):
                objs.append({
                    'type': 'text', 'box': [px, cur_y + img_h + 0.04, panel_w, 0.34],
                    'text': str(fig['caption']), 'size': 13.5, 'bold': True,
                    'color': '#182738', 'align': 'center', 'valign': 'middle', 'role': 'label',
                })
        if items:
            objs.append({
                'type': 'list', 'box': [bx, list_y, w, list_h],
                'size': 18.0, 'color': '#182738', 'bullet_style': bullet_style or 'arrow',
                'bullet_color': '#182738', 'line_spacing': 1.22, 'space_after': 6,
                'items': items,
            })
        if conclusion:
            objs.append({
                'type': 'text', 'box': [bx, conc_y, w, 0.34],
                'text': f'□  {conclusion}', 'size': 18.0, 'bold': True,
                'color': '#C00000', 'align': 'center', 'valign': 'middle', 'role': 'body',
            })
    return objs


def resolve_chrome(spec, page):
    """Return active chrome preset id for a page (page overrides theme; defaults to 'default')."""
    if isinstance(page, dict) and page.get('chrome'):
        return str(page['chrome'])
    theme = spec.get('theme') if isinstance(spec, dict) else None
    if isinstance(theme, dict) and theme.get('chrome'):
        return str(theme['chrome'])
    return 'default'


def resolve_chrome_options(spec, page):
    """Merge theme-level and page-level chrome_options."""
    opts = {}
    theme = spec.get('theme') if isinstance(spec, dict) else None
    if isinstance(theme, dict) and isinstance(theme.get('chrome_options'), dict):
        opts.update(theme['chrome_options'])
    if isinstance(page, dict) and isinstance(page.get('chrome_options'), dict):
        opts.update(page['chrome_options'])
    return opts


def chrome_asset_fields(spec):
    """Yield the option dictionaries and fields for active chrome images."""
    theme_options = (spec.get('theme') or {}).get('chrome_options') or {}
    seen = set()
    for page in spec.get('pages', []):
        chrome = resolve_chrome(spec, page)
        keys = ('logo_right', 'logo_footer') if chrome == 'cn-lab-crimson' else (
            ('logo_right',) if chrome in DENSE_HEADER_IDS | {'cn-academic-numbered-band', 'engineering-logo'} else ())
        page_options = page.get('chrome_options') or {}
        for key in keys:
            opts = page_options if key in page_options else theme_options
            identity = id(opts), key
            if opts.get(key) and identity not in seen:
                seen.add(identity)
                yield opts, key


def resolve_chrome_assets(spec, base):
    for options, field in chrome_asset_fields(spec):
        options[field] = str((Path(base) / Path(options[field])).resolve())


def chrome_body_box(spec, page):
    """Return [x, y, w, h] safe body box for whitespace / QA checks."""
    cid = resolve_chrome(spec, page)
    if cid in CHROME_BY_ID:
        box = list(CHROME_BY_ID[cid]['body_box'])
        if cid in DENSE_HEADER_IDS and resolve_chrome_options(spec, page).get('title_lines') == 2:
            box[1] += 0.40
            box[3] -= 0.40
        return box
    if cid == 'none':
        return [0.40, 0.40, PAGE_W - 0.80, PAGE_H - 0.80]
    return [0.72, 2.20, 11.893, 4.80]


def _rect(slide, x, y, w, h, color_rgb):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color_rgb
    shape.line.fill.background()
    shape.shadow.inherit = False
    return shape


def _grad_rect(slide, x, y, w, h, color_hex='#B42E13', *, alpha_right=10000, alpha_left=100000):
    """Add a borderless rectangle with a native horizontal left-solid-to-right-fade gradient."""
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    shape.line.fill.background()
    shape.shadow.inherit = False
    spPr = shape._element.spPr
    for tag in ('a:solidFill', 'a:gradFill', 'a:noFill'):
        for old in spPr.findall(qn(tag)):
            spPr.remove(old)
    hex_clean = str(color_hex).lstrip('#').upper()
    grad_xml = (
        '<a:gradFill xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" flip="none" rotWithShape="1">'
        '<a:gsLst>'
        f'<a:gs pos="0"><a:srgbClr val="{hex_clean}"><a:alpha val="{int(alpha_right)}"/></a:srgbClr></a:gs>'
        f'<a:gs pos="100000"><a:srgbClr val="{hex_clean}"><a:alpha val="{int(alpha_left)}"/></a:srgbClr></a:gs>'
        '</a:gsLst>'
        '<a:lin ang="10800000" scaled="1"/><a:tileRect/>'
        '</a:gradFill>'
    )
    spPr.insert(2, etree.fromstring(grad_xml))
    return shape


def _fmt_page_num(page, index, total, opts):
    num = page.get('page_number', index)
    fmt = opts.get('page_number_style', 'n/total')
    if fmt == 'n':
        return str(num)
    if fmt == 'none':
        return ''
    if isinstance(num, int) and isinstance(total, int) and total < num:
        return str(num)
    return f'{num} / {total}'


def _draw_footer(renderer, slide, page, index, total, opts, *, show_rule=True, rule_color='#D7DEE6', text_size=10.5):
    if page.get('footer') is False:
        return
    if show_rule:
        renderer.add_rule(slide, MARGIN, 7.06, PAGE_W - 2 * MARGIN, renderer._rgb(rule_color), 0.010)
    left_text = page.get('footer_text') or opts.get('footer_left') or ''
    if left_text:
        renderer.add_text(slide, MARGIN, 7.13, 8.60, 0.24, str(left_text), text_size,
                          renderer._rgb(opts.get('footer_color', '#5E7084')), False, align=PP_ALIGN.LEFT)
    date_text = opts.get('footer_date', '')
    pnum = _fmt_page_num(page, index, total, opts)
    right_text = '  |  '.join(part for part in (date_text, pnum) if part)
    if right_text:
        renderer.add_text(slide, PAGE_W - MARGIN - 3.00, 7.13, 3.00, 0.24, right_text, text_size,
                          renderer._rgb(opts.get('footer_color', '#5E7084')), False, align=PP_ALIGN.RIGHT)


def _chrome_logo(renderer, slide, value, box):
    if not value:
        return False
    path = renderer.spec_path.parent / Path(value)
    if not path.is_file():
        return False
    renderer.add_image(slide, {'path': str(path.resolve()), 'box': box, 'fit': 'contain'})
    return True


def chrome_page_image_count(spec, page, base_dir=None):
    """Return how many native picture shapes chrome will render on this page."""
    chrome = resolve_chrome(spec, page)
    keys = ('logo_right', 'logo_footer') if chrome == 'cn-lab-crimson' else (
        ('logo_right',) if chrome in DENSE_HEADER_IDS | {'cn-academic-numbered-band', 'engineering-logo'} else ())
    if not keys:
        return 0
    opts = resolve_chrome_options(spec, page)
    count = 0
    for key in keys:
        val = opts.get(key)
        if not val:
            continue
        path = (Path(base_dir) / Path(val)) if base_dir is not None else Path(val)
        if path.is_file():
            count += 1
    return count


def _render_dense_header(renderer, slide, page, index, total, cid, opts):
    blue = '#105DA3'
    tab = cid == 'cn-defense-section-tab'
    arrow = cid == 'cn-crimson-chevron-header'
    gradient = cid == 'cn-defense-title-band' and opts.get('header_variant') == 'gradient'
    hue = opts.get('chapter_color', '#2359C3' if tab else '#8D0000' if arrow else '#004CBD' if gradient else blue)
    primary = renderer._rgb(hue)
    white = renderer._rgb('#FFFFFF')
    h = (0.74 if tab else 0.71 if arrow else 0.81) + (0.40 if opts.get('title_lines') == 2 else 0)
    chapter = str(opts.get('section_number') or page.get('section') or '')
    tx = 0.40
    if tab:
        _grad_rect(slide, 1.20, 0, 10.6, h, '#D6E1F0', alpha_right=0)
        renderer.add_path(slide, {'box': [0, 0, 1.45, h], 'fill': hue, 'stroke': 'none',
                                  'view_box': [0, 0, 1, 1], 'd': 'M 0 0 L .89 0 L 1 1 L 0 1 Z'})
        tx = 1.64
    elif arrow:
        renderer.add_path(slide, {'box': [0, 0, 1.04, h], 'fill': hue, 'stroke': 'none',
                                  'view_box': [0, 0, 1, 1], 'd': 'M 0 0 L .80 0 L 1 .5 L .80 1 L 0 1 Z'})
        tx = 1.22
    elif gradient:
        _rect(slide, 0, 0, 0.36, h, primary)
        _grad_rect(slide, 1.35, 0, PAGE_W - 1.35, h, hue, alpha_right=12000)
        tx = 1.56
    else:
        _rect(slide, 0, 0, PAGE_W, h, primary)

    org_x = 10.61
    has_logo = _chrome_logo(renderer, slide, opts.get('logo_right'), [org_x, (h - 0.50) / 2, 2.29, 0.50])
    org = opts.get('org_right')
    dark_title = tab or arrow
    title_ink = renderer._rgb(opts.get('title_color', hue if dark_title else '#FFFFFF'))
    if org and not has_logo:
        renderer.add_text(slide, org_x, (h - 0.30) / 2, 2.29, 0.30, str(org), 14,
                          primary if (dark_title or gradient) else white, True,
                          align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE, spacing=1.0)
    if arrow:
        end = org_x - 0.16 if (org or has_logo) else PAGE_W - 0.40
        _rect(slide, 0.90, h - 0.022, end - 0.90, 0.022, primary)
    if chapter and (tab or arrow or gradient):
        cx, cw = (0.11, 1.08) if tab else (0.06, 0.76) if arrow else (0.37, 0.97)
        renderer.add_text(slide, cx, 0, cw, h, chapter, 26, primary if gradient else white, True,
                          valign=MSO_ANCHOR.MIDDLE, align=PP_ALIGN.CENTER, spacing=1.0)
    title = renderer.page_text(page, 'title')
    if chapter and not (tab or arrow or gradient):
        title = f'{chapter} {title}'
    if title:
        right = org_x - 0.17 if (has_logo or org) else PAGE_W - 0.40
        renderer.add_text(slide, tx, 0.02, right - tx, h - 0.05, title,
                          page.get('title_size', 27), title_ink, True,
                          valign=MSO_ANCHOR.MIDDLE, spacing=1.0)
    _draw_footer(renderer, slide, page, index, total, opts, show_rule=False)


def render_chrome(renderer, slide, page, index, total):
    """Render header & footer for a non-default chrome preset. Returns True if handled."""
    cid = resolve_chrome(renderer.spec, page)
    if cid == 'default':
        return False
    if cid == 'none':
        return True
    if cid not in CHROME_BY_ID:
        raise ValueError(f'Unknown chrome preset: {cid!r}. Valid: {", ".join(VALID_CHROME_IDS)}')

    opts = resolve_chrome_options(renderer.spec, page)
    title = renderer.page_text(page, 'title')
    section = page.get('section') or ''
    title_color = renderer._rgb(opts.get('title_color', '#002060'))
    line_primary = renderer._rgb(opts.get('line_color', '#0070C0'))
    line_secondary = renderer._rgb(opts.get('line_secondary', '#BFBFBF'))

    if cid in DENSE_HEADER_IDS:
        _render_dense_header(renderer, slide, page, index, total, cid, opts)
        return True

    if cid == 'cn-academic-numbered-band':
        pad = 0.50
        chapter_color = renderer._rgb(opts.get('chapter_color', '#8A4A2F'))
        footer_color = renderer._rgb(opts.get('footer_bar_color', '#24684E'))
        title_ink = renderer._rgb(opts.get('title_color', '#182738'))
        white = renderer._rgb('#FFFFFF')
        chapter = str(opts.get('section_number') or section or '')
        cap_w = 0.72 if len(chapter) <= 2 else 1.07
        has_org = _chrome_logo(renderer, slide, opts.get('logo_right'), [10.28, 0.18, 2.53, 0.58])
        if not has_org and opts.get('org_right'):
            renderer.add_text(slide, 10.28, 0.31, 2.53, 0.26, str(opts['org_right']), 12, title_ink,
                              True, align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE)
            has_org = True
        _rect(slide, pad, 0.22, cap_w, 0.54, chapter_color)
        if chapter:
            renderer.add_text(slide, pad + 0.04, 0.25, cap_w - 0.08, 0.48, chapter, 16, white, True,
                              align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, spacing=1.0)
        tx = pad + cap_w + 0.18
        if title:
            title_w = (10.08 if has_org else PAGE_W - pad) - tx
            renderer.add_text(slide, tx, 0.18, title_w, 0.58, title, page.get('title_size', 27),
                              title_ink, True, valign=MSO_ANCHOR.MIDDLE, spacing=1.0)
        _rect(slide, pad, 0.83, PAGE_W - 2 * pad, 0.024, chapter_color)
        if page.get('footer') is not False:
            page_w = 0.70
            _rect(slide, pad, 7.02, PAGE_W - 2 * pad - page_w, 0.42, footer_color)
            _rect(slide, PAGE_W - pad - page_w, 7.02, page_w, 0.42,
                  renderer._rgb(opts.get('page_cell_color', '#8A4A2F')))
            foot = page.get('footer_text') or opts.get('footer_left')
            if foot:
                renderer.add_text(slide, pad + 0.15, 7.07, 9.3, 0.32, str(foot), 11.5, white,
                                  valign=MSO_ANCHOR.MIDDLE, spacing=1.0)
            numeral = _fmt_page_num(page, index, total, {'page_number_style': 'n', **opts})
            if numeral:
                renderer.add_text(slide, PAGE_W - pad - page_w, 7.07, page_w, 0.32, numeral, 12,
                                  white, True, align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
        return True

    if cid == 'cn-defense-centered':
        if title:
            t_size = page.get('title_size', 28.0)
            renderer.add_text(slide, MARGIN, 0.14, PAGE_W - 2 * MARGIN, 0.58,
                              title, t_size, title_color, True,
                              align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE, spacing=1.0)
        # Signature two-segment divider line
        left_w = (PAGE_W - 2 * MARGIN) * 0.765
        gap = 0.10
        right_w = (PAGE_W - 2 * MARGIN) - left_w - gap
        _rect(slide, MARGIN, 0.80, left_w, 0.024, line_primary)
        _rect(slide, MARGIN + left_w + gap, 0.80, right_w, 0.024, line_secondary)
        _draw_footer(renderer, slide, page, index, total, opts, show_rule=opts.get('footer_rule', True))
        return True

    if cid == 'cn-defense-nav':
        # Slim top navigation bar highlighting current chapter
        nav_h = 0.38
        filled = opts.get('nav_active_style') == 'solid'
        nav_ink = renderer._rgb(opts.get('nav_text_color', '#6B7C93'))
        active_bg = renderer._rgb(opts.get('nav_active_color', '#8A4C35'))
        _rect(slide, 0.0, 0.0, PAGE_W, nav_h, renderer._rgb(opts.get('nav_bg', '#EFF3F8')))
        _rect(slide, 0.0, nav_h, PAGE_W, 0.012, renderer._rgb('#D4DFEA'))
        sections = opts.get('sections') or ([section] if section else ['01 背景', '02 方法', '03 结果', '04 总结'])
        slot_w = (PAGE_W - 2 * MARGIN) / max(1, len(sections))
        for si, label in enumerate(sections):
            sx = MARGIN + si * slot_w
            active = bool(section and (section == label or section in label or label in section))
            col = title_color if active else nav_ink
            if active and filled:
                _rect(slide, sx, 0, slot_w, nav_h, active_bg)
                col = renderer._rgb('#FFFFFF')
            if si and opts.get('nav_separators'):
                _rect(slide, sx, 0.02, 0.012, nav_h - 0.04,
                      renderer._rgb(opts.get('line_secondary', '#D4DFEA')))
            renderer.add_text(slide, sx, 0.04, slot_w, 0.30, str(label), 11.5, col, active,
                              align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
            if active and not filled:
                _rect(slide, sx + slot_w * 0.16, nav_h - 0.036, slot_w * 0.68, 0.036, line_primary)
        if title:
            t_size = page.get('title_size', 28.0)
            renderer.add_text(slide, MARGIN, 0.48, PAGE_W - 2 * MARGIN, 0.50,
                              title, t_size, title_color, True,
                              align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.MIDDLE, spacing=1.0)
        _rect(slide, MARGIN, 1.04, PAGE_W - 2 * MARGIN, 0.014, renderer._rgb('#CBD7E3'))
        _draw_footer(renderer, slide, page, index, total, opts, show_rule=True)
        return True

    if cid == 'academic-minimal':
        # Ultra-clean Beamer/conference header: pure typography + hairline
        if title:
            t_size = page.get('title_size', 28.0)
            title_w = (PAGE_W - 2 * MARGIN - 2.60) if section else (PAGE_W - 2 * MARGIN)
            renderer.add_text(slide, MARGIN, 0.24, title_w, 0.56,
                              title, t_size, renderer._rgb(opts.get('title_color', '#142735')), True,
                              align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.MIDDLE, spacing=1.0)
        if section:
            renderer.add_text(slide, PAGE_W - MARGIN - 2.50, 0.34, 2.50, 0.34,
                              section, 11.5, renderer._rgb('#64748B'), False,
                              align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE)
        _rect(slide, MARGIN, 0.88, PAGE_W - 2 * MARGIN, 0.012, renderer._rgb(opts.get('line_color', '#1E293B')))
        _draw_footer(renderer, slide, page, index, total, opts, show_rule=False, text_size=10.5)
        return True

    if cid == 'journal-editorial':
        # Editorial kicker + bold title + crisp charcoal rule
        kicker_col = renderer._rgb(opts.get('kicker_color', '#8B1E24'))
        if section:
            renderer.add_text(slide, MARGIN, 0.18, PAGE_W - 2 * MARGIN, 0.24,
                              section.upper() if section.isascii() else section,
                              11.0, kicker_col, True, align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.MIDDLE)
        if title:
            t_size = page.get('title_size', 28.0)
            renderer.add_text(slide, MARGIN, 0.42, PAGE_W - 2 * MARGIN, 0.50,
                              title, t_size, renderer._rgb(opts.get('title_color', '#111827')), True,
                              align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.MIDDLE, spacing=1.0)
        _rect(slide, MARGIN, 0.98, PAGE_W - 2 * MARGIN, 0.018, renderer._rgb('#1F2937'))
        _draw_footer(renderer, slide, page, index, total, opts, show_rule=True, rule_color='#CBD5E1', text_size=10.0)
        return True

    if cid == 'engineering-logo':
        # Top thin brand edge + left title + right logo slot + divider
        _rect(slide, 0.0, 0.0, PAGE_W, 0.06, title_color)
        if title:
            t_size = page.get('title_size', 28.0)
            renderer.add_text(slide, MARGIN, 0.20, 8.60, 0.56,
                              title, t_size, title_color, True,
                              align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.MIDDLE, spacing=1.0)
        has_logo = _chrome_logo(renderer, slide, opts.get('logo_right'), [9.60, 0.16, 3.01, 0.62])
        if not has_logo and opts.get('org_right'):
            renderer.add_text(slide, 9.55, 0.24, 3.06, 0.44, str(opts['org_right']), 12.5,
                              renderer._rgb('#52657A'), True, align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE)
        _rect(slide, MARGIN, 0.88, PAGE_W - 2 * MARGIN, 0.020, title_color)
        _draw_footer(renderer, slide, page, index, total, opts, show_rule=True, rule_color='#CBD7E3')
        return True

    if cid == 'clean-left-bar':
        # Restrained vertical bar + title directly beside it (no pill, no gray take band)
        _rect(slide, MARGIN, 0.24, 0.08, 0.48, line_primary)
        if title:
            t_size = page.get('title_size', 28.0)
            renderer.add_text(slide, MARGIN + 0.20, 0.20, PAGE_W - 2 * MARGIN - 0.20, 0.56,
                              title, t_size, title_color, True,
                              align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.MIDDLE, spacing=1.0)
        _rect(slide, MARGIN, 0.88, PAGE_W - 2 * MARGIN, 0.014, renderer._rgb('#D7DEE6'))
        _draw_footer(renderer, slide, page, index, total, opts, show_rule=True)
        return True

    if cid == 'cn-lab-crimson':
        # University research-group template: crisp crimson hairline + bottom crimson fade bar
        crimson_line = renderer._rgb(opts.get('line_color', '#B8381E'))
        lab_title_col = renderer._rgb(opts.get('title_color', '#182738'))
        t_align_str = page.get('title_align') or opts.get('title_align') or 'left'
        t_align = {'center': PP_ALIGN.CENTER, 'right': PP_ALIGN.RIGHT}.get(t_align_str, PP_ALIGN.LEFT)
        if title:
            t_size = page.get('title_size', 26.0)
            logo = _chrome_logo(renderer, slide, opts.get('logo_right'), [11.52, 0.14, 1.08, 0.60])
            subtitle = (page.get('chrome_options') or {}).get('subtitle')
            usable_w = PAGE_W - 2 * MARGIN - (1.20 if logo else 0)
            title_w = usable_w if not subtitle else usable_w * 0.62
            renderer.add_text(slide, MARGIN, 0.22, title_w, 0.56,
                              title, t_size, lab_title_col, True,
                              align=t_align, valign=MSO_ANCHOR.MIDDLE, spacing=1.0)
            if subtitle:
                renderer.add_text(slide, MARGIN + title_w + 0.12, 0.33, usable_w - title_w - 0.12, 0.36,
                                  str(subtitle), 14.5, lab_title_col, False,
                                  valign=MSO_ANCHOR.MIDDLE, spacing=1.0)
        _rect(slide, MARGIN, 0.89, PAGE_W - 2 * MARGIN, 0.024, crimson_line)
        if page.get('footer') is not False:
            bar_hex = opts.get('footer_bar_color', '#B42E13')
            _grad_rect(slide, 0.0, 7.15, PAGE_W, 0.35, bar_hex, alpha_right=10000, alpha_left=100000)
            left_text = page.get('footer_text') or opts.get('footer_left') or ''
            mid_text = opts.get('footer_mid') or ''
            footer_logo = _chrome_logo(renderer, slide, opts.get('logo_footer'), [0.20, 7.19, 0.27, 0.27])
            if left_text:
                footer_start = 0.55 if footer_logo else 0.45
                renderer.add_text(slide, footer_start, 7.18, 4.55 - footer_start, 0.28, str(left_text), 11.5,
                                  renderer._rgb(opts.get('footer_left_color', '#FFFFFF')), False,
                                  align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.MIDDLE)
            if mid_text:
                renderer.add_text(slide, 4.65, 7.18, 7.45, 0.28, str(mid_text), 11.0,
                                  renderer._rgb(opts.get('footer_mid_color', '#3A1F1B')), False,
                                  align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
            pnum = _fmt_page_num(page, index, total, {**opts, 'page_number_style': opts.get('page_number_style', 'n')})
            if pnum:
                renderer.add_text(slide, PAGE_W - 1.15, 7.17, 0.85, 0.30, pnum, 13.0,
                                  renderer._rgb(opts.get('page_number_color', '#182738')), True,
                                  align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE)
        return True

    if cid == 'cn-journal-club':
        # Literature-review & journal-club header: bold title + italic citation slot + crimson rule
        crimson_line = renderer._rgb(opts.get('line_color', '#B8381E'))
        jc_title_col = renderer._rgb(opts.get('title_color', '#182738'))
        citation = page.get('citation') or opts.get('citation') or ''
        if title:
            t_size = page.get('title_size', 26.0)
            title_w = (PAGE_W - 2 * MARGIN - 3.60) if citation else (PAGE_W - 2 * MARGIN)
            renderer.add_text(slide, MARGIN, 0.22, title_w, 0.56,
                              title, t_size, jc_title_col, True,
                              align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.MIDDLE, spacing=1.0)
        if citation:
            renderer.add_text(slide, PAGE_W - MARGIN - 3.50, 0.30, 3.50, 0.40,
                              str(citation), 12.5, renderer._rgb(opts.get('citation_color', '#52657A')),
                              False, italic=True, align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE)
        _rect(slide, MARGIN, 0.89, PAGE_W - 2 * MARGIN, 0.022, crimson_line)
        _draw_footer(renderer, slide, page, index, total, opts, show_rule=True, rule_color='#D7DEE6', text_size=10.5)
        return True

    if cid == 'cn-lab-blue':
        # Authentic engineering-lab blue rule header: short punchy title + right logo(s) + full-width rule, zero top summary strip
        blue_bar = renderer._rgb(opts.get('line_color', '#2F5597'))
        title_col = renderer._rgb(opts.get('title_color', '#2F5597'))
        has_logo = _chrome_logo(renderer, slide, opts.get('logo_right'), [9.85, 0.14, 3.05, 0.64])
        if not has_logo and opts.get('org_right'):
            renderer.add_text(slide, 9.55, 0.24, 3.33, 0.42, str(opts['org_right']), 12.5,
                              renderer._rgb('#52657A'), False, align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE)
            has_logo = True
        if title:
            t_size = page.get('title_size', 32.0)
            title_w = 9.10 if has_logo else (PAGE_W - 0.90)
            renderer.add_text(slide, 0.45, 0.14, title_w, 0.66,
                              title, t_size, title_col, True,
                              align=PP_ALIGN.LEFT, valign=MSO_ANCHOR.MIDDLE, spacing=1.0)
        _rect(slide, 0.0, 0.88, PAGE_W, 0.08, blue_bar)
        _rect(slide, 0.0, PAGE_H - 0.08, PAGE_W, 0.08, blue_bar)
        if page.get('footer') is True:
            pnum = _fmt_page_num(page, index, total, {**opts, 'page_number_style': opts.get('page_number_style', 'n/total')})
            if pnum:
                renderer.add_text(slide, PAGE_W - 1.15, PAGE_H - 0.36, 0.85, 0.24, pnum, 11.0,
                                  renderer._rgb('#64748B'), False, align=PP_ALIGN.RIGHT, valign=MSO_ANCHOR.MIDDLE)
        return True

    return False


def search_chrome(query, limit=6):
    tokens = [t.lower() for t in (query or '').split() if t.strip()]
    if not tokens:
        return CHROME_CATALOG[:limit]
    scored = []
    for item in CHROME_CATALOG:
        hay = ' '.join([item['id'], item['name'], item['style'], item['summary'], *item['tags']]).lower()
        score = sum(2 if tok in item['id'].lower() else (1 if tok in hay else 0) for tok in tokens)
        if score > 0:
            scored.append((score, item))
    scored.sort(key=lambda pair: (-pair[0], pair[1]['id']))
    return [item for _, item in scored[:limit]]


def _demo_left_block(style_idx, bx, by, w, h):
    """Return 6 distinct non-AI, zero-filled-box text/list layouts with balanced vertical rhythm."""
    objs = []
    if style_idx == 1:
        # Style 1: Open Top-Rule Editorial List (no fill, no side/bottom box)
        objs.extend([
            {'type': 'shape', 'shape': 'rect', 'box': [bx, by, 1.35, 0.045], 'fill': '#002060'},
            {'type': 'shape', 'shape': 'rect', 'box': [bx + 1.35, by + 0.015, w - 1.35, 0.014], 'fill': '#CBD7E3'},
            {'type': 'text', 'box': [bx, by + 0.14, w, 0.38], 'text': '样式一：无框顶线 + 原生实心大方块列表',
             'size': 17.5, 'bold': True, 'color': '#002060', 'role': 'label'},
            {'type': 'list', 'box': [bx, by + 0.62, w, h - 0.68], 'size': 18, 'color': '#182738',
             'bullet_style': 'square', 'bullet_color': '#0070C0', 'line_spacing': 1.3, 'space_after': 14,
             'items': [
                 {'text': '研究生开题与答辩：突出科学问题与技术路线主干。', 'emphasis': ['研究生开题与答辩：'], 'emphasis_color': '#002060'},
                 {'text': '实验室组会汇报：以结论先行组织图表与对照数据。', 'emphasis': ['实验室组会汇报：'], 'emphasis_color': '#002060'},
                 {'text': '项目评审节点：去框留白，避免色块与图表争抢焦点。', 'emphasis': ['项目评审节点：'], 'emphasis_color': '#002060'},
             ]},
        ])
    elif style_idx == 2:
        # Style 2: Open Left-Rule + Native Auto-Numbered List (1. 2. 3.)
        objs.extend([
            {'type': 'shape', 'shape': 'rect', 'box': [bx, by + 0.06, 0.045, h - 0.16], 'fill': '#0070C0'},
            {'type': 'text', 'box': [bx + 0.20, by + 0.02, w - 0.20, 0.38], 'text': '样式二：无填充左竖线 + 原生自动编号',
             'size': 17.5, 'bold': True, 'color': '#002060', 'role': 'label'},
            {'type': 'list', 'box': [bx + 0.20, by + 0.54, w - 0.20, h - 0.60], 'size': 18, 'color': '#182738',
             'bullet_style': 'number', 'bullet_color': '#C00000', 'line_spacing': 1.3, 'space_after': 14,
             'items': [
                 {'text': '相变计算与临界点标定：确定两相区加热窗口边界。', 'emphasis': ['相变计算与临界点标定：'], 'emphasis_color': '#002060'},
                 {'text': '正交热处理与多尺度表征：量化晶粒与残余奥氏体演变。', 'emphasis': ['正交热处理与多尺度表征：'], 'emphasis_color': '#002060'},
                 {'text': '全截面与服役评定：验证表心均匀性与低温抗脆断裕度。', 'emphasis': ['全截面与服役评定：'], 'emphasis_color': '#002060'},
             ]},
        ])
    elif style_idx == 3:
        # Style 3: Minimalist Horizontal Hairline Rows (zero boxes, pure editorial grid)
        objs.append({'type': 'text', 'box': [bx, by, w, 0.38], 'text': '样式三：极简横线分隔条（零色块）',
                     'size': 17.5, 'bold': True, 'color': '#142735', 'role': 'label'})
        rows = [
            ('01', '去框化视觉层次', '用极细横线替代填充矩形，天然消除 AI 卡片味。'),
            ('02', '均衡垂直节奏', '每行固定等高分配，彻底避免框内下方大面积死白。'),
            ('03', '学术高密度表达', '左侧序号锚定视线，右侧两行信息扫读效率最高。'),
        ]
        row_h = (h - 0.52) / 3.0
        for ri, (num, head, desc) in enumerate(rows):
            ry = by + 0.48 + ri * row_h
            objs.append({'type': 'shape', 'shape': 'rect', 'box': [bx, ry, w, 0.012], 'fill': '#CBD5E1'})
            objs.append({'type': 'text', 'box': [bx, ry + 0.14, 0.62, 0.46], 'text': num,
                         'size': 20, 'bold': True, 'color': '#0070C0', 'role': 'label'})
            objs.append({'type': 'text', 'box': [bx + 0.68, ry + 0.10, w - 0.68, row_h - 0.18],
                         'text': f'{head}\n{desc}', 'size': 16.5, 'color': '#182738',
                         'emphasis': [head], 'emphasis_color': '#002060', 'line_spacing': 1.25, 'role': 'note'})
    elif style_idx == 4:
        # Style 4: Journal Three-Line Spec List (Nature/Science editorial feel)
        objs.extend([
            {'type': 'text', 'box': [bx, by, w, 0.38], 'text': '样式四：期刊三线表式键值清单',
             'size': 17.5, 'bold': True, 'color': '#111827', 'role': 'label'},
            {'type': 'shape', 'shape': 'rect', 'box': [bx, by + 0.44, w, 0.022], 'fill': '#111827'},
        ])
        specs = [
            ('研究对象', '92 mm × 3000 mm 超宽特厚高强结构钢'),
            ('核心路径', '低碳微合金化 + 两相区临界调质（QLT）'),
            ('性能目标', '高强低屈强比、−40 ℃ 韧性与全截面均匀'),
            ('验证手段', 'OM/SEM/EBSD/TEM 与 CTOD 断裂韧性评定'),
        ]
        row_h = (h - 0.56) / len(specs)
        for ri, (k, v) in enumerate(specs):
            ry = by + 0.50 + ri * row_h
            if ri > 0:
                objs.append({'type': 'shape', 'shape': 'rect', 'box': [bx, ry, w, 0.010], 'fill': '#E2E8F0'})
            objs.append({'type': 'text', 'box': [bx, ry + 0.10, 1.38, row_h - 0.14], 'text': k,
                         'size': 16.5, 'bold': True, 'color': '#8B1E24', 'valign': 'middle', 'role': 'label'})
            objs.append({'type': 'text', 'box': [bx + 1.44, ry + 0.10, w - 1.44, row_h - 0.14], 'text': v,
                         'size': 16.5, 'color': '#182738', 'valign': 'middle', 'line_spacing': 1.22, 'role': 'note'})
        objs.append({'type': 'shape', 'shape': 'rect', 'box': [bx, by + h - 0.04, w, 0.022], 'fill': '#111827'})
    elif style_idx == 5:
        # Style 5: Metric-Anchored Open List (Big numbers on top + native diamond bullets)
        metrics = [('92 mm', '特厚规格'), ('660 ℃', '最优回火'), ('163 J', '−40 ℃ 冲击')]
        mw = (w - 0.30) / 3.0
        for mi, (val, lbl) in enumerate(metrics):
            mx = bx + mi * (mw + 0.15)
            objs.append({'type': 'text', 'box': [mx, by + 0.02, mw, 0.54], 'text': val,
                         'size': 26, 'bold': True, 'color': '#C00000' if mi == 2 else '#002060', 'align': 'center', 'role': 'body'})
            objs.append({'type': 'text', 'box': [mx, by + 0.58, mw, 0.32], 'text': lbl,
                         'size': 16, 'color': '#52657A', 'align': 'center', 'role': 'label'})
            objs.append({'type': 'shape', 'shape': 'rect', 'box': [mx + 0.15, by + 0.96, mw - 0.30, 0.025], 'fill': '#0070C0'})
        objs.append({'type': 'list', 'box': [bx, by + 1.18, w, h - 1.24], 'size': 18, 'color': '#182738',
                     'bullet_style': 'diamond', 'bullet_color': '#002060', 'line_spacing': 1.3, 'space_after': 12,
                     'items': [
                         {'text': '样式五：无框大字指标 + 原生菱形列表，视觉焦点突出。', 'emphasis': ['样式五：'], 'emphasis_color': '#002060'},
                         {'text': '数据先锚定核心结论，下方要点自然填满剩余垂直空间。'},
                     ]})
    else:
        # Style 6: Pure White Canvas + Native PowerPoint Checkmark List (zero box, generous rhythm)
        objs.extend([
            {'type': 'text', 'box': [bx, by, w, 0.38], 'text': '样式六：纯白底原生对勾清单（无框）',
             'size': 17.5, 'bold': True, 'color': '#002060', 'role': 'label'},
            {'type': 'shape', 'shape': 'rect', 'box': [bx, by + 0.44, 0.85, 0.04], 'fill': '#C00000'},
            {'type': 'list', 'box': [bx, by + 0.62, w, h - 0.68], 'size': 18, 'color': '#182738',
             'bullet_style': 'check', 'bullet_color': '#0070C0', 'line_spacing': 1.35, 'space_after': 16,
             'items': [
                 {'text': '去除外框与底色填充，正文直接落在洁净白底画布上。'},
                 {'text': '使用 PowerPoint 原生对勾符号，演示端可一键切换样式。'},
                 {'text': '1.35 倍行距配 16 pt 段后距，左右图文高度自然齐平。'},
             ]},
        ])
    return objs


def build_showcase_spec(logo_right=None):
    """Build a PageScene spec showcasing all non-AI chrome presets + open list styles."""
    sample_pages = []
    sections_nav = ['01 研究背景', '02 文献综述', '03 研究方案', '04 进度与成果']
    for idx, item in enumerate(CHROME_CATALOG, 1):
        cid = item['id']
        bx, by, bw, bh = item['body_box']
        opts = {
            'footer_left': '示例大学 · 先进材料实验室' if cid == 'cn-lab-crimson' else '示例大学 · 先进材料实验室  |  学术汇报模板展示',
            'footer_mid': 'Advanced Materials & Device Science Center, Example University',
            'page_number_style': 'n' if cid == 'cn-lab-crimson' else 'n/total',
            'sections': sections_nav,
            'footer_date': '2026-12-01' if cid == 'engineering-logo' else '',
            'org_right': '示例大学 · 先进材料实验室',
            'citation': 'Nat. Electron. 2026 · Literature Review' if cid == 'cn-journal-club' else '',
        }
        if logo_right and cid == 'engineering-logo':
            opts['logo_right'] = str(logo_right)
        left_w = bw * 0.48
        block_y = by + 2.15
        block_h = bh - 2.30
        if cid == 'cn-lab-crimson':
            left_objs = build_open_list_block(
                'crimson-tag-stack', [bx, block_y, left_w, block_h],
                sections=[
                    {'tag': '研究背景', 'bullet_style': 'arrow', 'items': [
                        {'text': '去除圆角胶囊与阴影卡片，正文直接落在洁净白底画布。'},
                        {'text': '原生 3D 箭头符号（Wingdings Ø）保持演示端一键可编辑。'},
                    ]},
                    {'tag': '关键结论', 'bullet_style': 'circle_num_outline', 'items': [
                        {'text': '左深红渐变底栏配双语机构名，兼顾课题组辨识度与可读性。'},
                    ]},
                ],
            )
        elif cid == 'cn-journal-club':
            left_objs = build_open_list_block(
                'paper-meta-brief', [bx, block_y, left_w, block_h],
                kicker='文献速览',
                meta='Nat. Electron. 2026 | DOI: 10.1038/example',
                title='面向低功耗边缘推理的可重构器件系统',
                bullet_style='arrow',
                items=[
                    {'text': '提出前端筛选与后端推理协同架构，显著降低冗余激活功耗。'},
                    {'text': '双栅结构在单一平台实现逻辑、神经元与突触三种功能切换。'},
                ],
            )
        else:
            left_objs = _demo_left_block(((idx - 1) % 6) + 1, bx, block_y, left_w, block_h)
        sample_pages.append({
            'id': f'P{idx}',
            'chrome': cid,
            'chrome_options': opts,
            'section': '02 文献综述' if cid != 'journal-editorial' else 'LITERATURE REVIEW · MICROSTRUCTURE',
            'title': f'{item["name"]}',
            'footer': True,
            'notes': f'Chrome preset showcase: {cid}',
            'objects': [
                {
                    'type': 'list',
                    'box': [bx, by + 0.12, bw, 1.90],
                    'size': 18.5,
                    'color': '#002060' if cid not in ('cn-lab-crimson', 'cn-journal-club') else '#182738',
                    'bullet_style': 'square',
                    'bullet_color': '#C00000',
                    'line_spacing': 1.3,
                    'space_after': 8,
                    'items': [
                        {
                            'text': f'页眉预设（{cid}）：{item["summary"]}',
                            'bold': True,
                            'emphasis': [cid],
                            'emphasis_color': '#C00000',
                        },
                        {
                            'text': f'正文安全区 y = {by:.2f} in 起排（高 {bh:.2f} in），左下角同步展示无框非 AI 内容积木。',
                            'bold': True,
                            'emphasis': [f'y = {by:.2f} in', '无框非 AI 内容积木'],
                            'emphasis_color': '#C00000',
                        },
                    ],
                },
                *left_objs,
                {
                    'type': 'chart',
                    'chart_type': 'column',
                    'box': [bx + bw * 0.51, block_y, bw * 0.49, block_h],
                    'title': '不同退火温度下试样冲击功对比（构造示例 / J）',
                    'categories': ['740 ℃', '600 ℃', '660 ℃', '680 ℃'],
                    'series': [{'name': '冲击功', 'values': [14, 86, 163, 40]}],
                    'legend': False,
                    'font_size': 16,
                },
            ],
        })
    return {
        'schema_version': '0.1',
        'deck_id': 'totalpipe-chrome-showcase',
        'provenance': {'mode': 'topic'},
        'theme': {
            'font': 'Microsoft YaHei',
            'ink': '#182738',
            'navy': '#002060',
            'accent': '#0070C0',
            'orange': '#C85A17',
            'gray': '#52657A',
            'light': '#F2F6FA',
        },
        'pages': sample_pages,
    }


def build_lab_crimson_showcase_spec():
    """Build a 10-slide authentic lab-style showcase covering all logic-driven layouts from the 4 reference decks."""
    lab_opts = {
        'footer_left': '示例大学微纳器件实验中心',
        'footer_mid': 'Micro-Nano Device & Materials Center, Example University',
        'page_number_style': 'n',
    }
    jc_opts = {
        'footer_left': '课题组文献研读与进展汇报  |  Total-pipe 学术预设展示',
        'page_number_style': 'n/total',
    }
    bx, by, bw, bh = CHROME_BY_ID['cn-lab-crimson']['body_box']
    pages = [
        {
            'id': 'S1',
            'chrome': 'cn-lab-crimson',
            'chrome_options': lab_opts,
            'title': '目  录',
            'title_align': 'center',
            'footer': True,
            'notes': 'Logic 1: 目录议程 -> toc-dotted-agenda',
            'objects': build_open_list_block(
                'toc-dotted-agenda', [bx + 1.4, by + 0.55, bw - 2.8, 4.6],
                items=[
                    '一、前沿文献精读与全貌梳理',
                    '二、工艺路线、分类与方案对照',
                    '三、并行方法流程与实验验证闭环',
                    '四、上次组会问题排查与文献汇总',
                ],
            ),
        },
        {
            'id': 'S2',
            'chrome': 'cn-lab-crimson',
            'chrome_options': lab_opts,
            'title': '1.0 文献阅读—文章结构梳理',
            'footer': True,
            'notes': 'Logic 2: 文章全貌多步论证链 -> macro-logic-chain',
            'objects': build_open_list_block(
                'macro-logic-chain', [bx, by + 0.08, bw, bh - 0.14],
                banner='围绕集成可重构平台实现的 功能统一、可动态配置、工艺兼容 器件系统',
                banner_emphasis=['功能统一、可动态配置、工艺兼容'],
                columns=[
                    {'title': 'Problem', 'items': [{'text': '高维信息处理过度激活带来极高功耗。'}]},
                    {'title': 'Gap', 'items': [{'text': '现有方案多在后端过滤冗余输入。'}, {'text': '难以兼顾功能统一与工艺兼容。'}]},
                    {'title': 'Idea', 'items': [{'text': '前端筛选与后端推理协同架构。'}, {'text': '双栅铁电单器件实现三态重构。'}]},
                    {'title': 'Proof', 'items': [{'text': '器件电学统计'}, {'text': '逻辑与神经测试'}, {'text': '系统能效仿真'}]},
                    {'title': 'Why', 'items': [{'text': '前端阻断冗余降低动态能耗。'}, {'text': '极化与电荷俘获耦合调控。'}]},
                    {'title': 'Limitation', 'items': [{'text': '外围电路开销尚未计入。'}, {'text': '大面积良率待产线验证。'}]},
                ],
                footer_badge='AI + 半导体器件交叉',
                citation='Example et al., Nat. Electron. (2026)',
            ),
        },
        {
            'id': 'S3',
            'chrome': 'cn-journal-club',
            'chrome_options': {**jc_opts, 'citation': 'Nat. Electron. 2026 · Commentary'},
            'title': '1.1 文献速览：单器件多功能架构要点',
            'footer': True,
            'notes': 'Logic 3: 单篇文献速览 -> paper-meta-brief',
            'objects': [
                *build_open_list_block(
                    'paper-meta-brief', [bx, by + 0.14, bw * 0.52, bh - 0.30],
                    kicker='文献信息',
                    meta='Nat. Electron. 2026 | DOI: 10.1038/example-001',
                    title='面向高能效脉冲计算的集成逻辑-神经形态器件',
                    bullet_style='arrow',
                    items=[
                        {'text': '科学问题：传统方案在后端过滤冗余输入，前端静态与动态能耗高。', 'emphasis': ['科学问题：'], 'emphasis_color': '#890101'},
                        {'text': '核心思路：利用双栅与铁电介质耦合，在单器件实现三态动态重构。', 'emphasis': ['核心思路：'], 'emphasis_color': '#890101'},
                        {'text': '工艺亮点：全流程与后道低温工艺兼容，具备大面积阵列集成潜力。', 'emphasis': ['工艺亮点：'], 'emphasis_color': '#890101'},
                    ],
                ),
                {
                    'type': 'chart',
                    'chart_type': 'column',
                    'box': [bx + bw * 0.55, by + 0.20, bw * 0.45, bh - 0.45],
                    'title': '不同剪枝输入尺寸下的活跃单元占比（构造示例 / %）',
                    'categories': ['28×28', '24×24', '20×20', '16×16'],
                    'series': [{'name': '活跃单元', 'values': [100, 82, 64, 48]}],
                    'legend': False,
                    'font_size': 16,
                },
            ],
        },
        {
            'id': 'S4',
            'chrome': 'cn-lab-crimson',
            'chrome_options': lab_opts,
            'title': '1.2 工艺路线与关键制备参数',
            'footer': True,
            'notes': 'Logic 4: 工艺流程与参数 -> process-step-spec',
            'objects': [
                *build_open_list_block(
                    'process-step-spec', [bx, by + 0.08, bw * 0.62, bh - 0.18],
                    banner='总结：先制备背栅与铁电介质，再转移沟道，最后制备顶栅',
                    pairs=[
                        ('衬底与底栅制备', '285 nm SiO2 / 30 nm W（磁控溅射图形化）'),
                        ('铁电介质沉积与结晶退火', '9 nm HZO（ALD 280 ℃），盖帽后 RTA 400 ℃ 60 s'),
                        ('界面缓冲层与沟道转移', '2 nm Al2O3 界面层，蓝宝石衬底单层沟道干法转移'),
                        ('源漏电极定义', '25 nm Ni（EBL 曝光 + Lift-off，沟道 1 μm × 5 μm）'),
                        ('顶栅介质与顶栅电极', '1 nm 种子层受控氧化 + 4.6 nm HfO2 + Ni/Au 顶栅'),
                    ],
                ),
                *build_open_list_block(
                    'crimson-tag-stack', [bx + bw * 0.65, by + 0.72, bw * 0.35, bh - 0.90],
                    sections=[
                        {
                            'tag': '工艺控制要点',
                            'bullet_style': 'circle_num_outline',
                            'items': [
                                {'text': '背栅退火须在沟道转移前完成，避免高温损伤二维层。'},
                                {'text': '种子层受控氧化保障顶栅高 k 介质致密无针孔。'},
                                {'text': '全流程最高温 ≤ 400 ℃，兼容后道集成热预算。'},
                            ],
                        },
                    ],
                ),
            ],
        },
        {
            'id': 'S5',
            'chrome': 'cn-lab-crimson',
            'chrome_options': lab_opts,
            'title': '2.1 二维逻辑器件非均匀栅介质方向分类',
            'footer': True,
            'notes': 'Logic 5: 总-分树状分类 + 年份标签 -> taxonomy-branch-list',
            'objects': build_open_list_block(
                'taxonomy-branch-list', [bx, by + 0.30, bw, bh - 0.60],
                root_label='非均匀设计方式分类',
                pairs=[
                    ('介电常数（k 值）非均匀（低 k + 高 k 复合介质）', '2007–'),
                    ('栅介质厚度非均匀（阶梯状厚度分区调控）', '2011–'),
                    ('栅介质材料与界面纵向异质叠层结构', '2019–'),
                    ('空间分布非均匀（选区掺杂 / 氧化 / 超晶格）', '2018–'),
                    ('表面形貌非均匀（波浪形貌与局域应变耦合）', '2019–'),
                ],
            ),
        },
        {
            'id': 'S6',
            'chrome': 'cn-lab-crimson',
            'chrome_options': lab_opts,
            'title': '2.2 晶圆级转移方案对比（上下虚线分界）',
            'footer': True,
            'notes': 'Logic 6: 上下方案对比 -> top-bottom-compare',
            'objects': build_open_list_block(
                'top-bottom-compare', [bx, by + 0.12, bw, bh - 0.24],
                title='载体辅助转移（B.） v.s. 直接目标衬底键合（A.）',
                top_scheme={
                    'title': 'B. 现有载体辅助转移（Carrier-Assisted Transfer）',
                    'bullet_style': 'hollow_square',
                    'items': [
                        {'text': '需引入临时刚性载体与释放胶层，经历“粘接 → 剥离 → 清洗”多步中转。'},
                        {'text': '释放胶残留与机械解键合应力易引发原子层褶皱、裂纹与界面污染。'},
                    ],
                },
                bottom_scheme={
                    'title': 'A. 直接目标衬底键合（DTT, Direct Transfer to Target）',
                    'bullet_style': 'arrow',
                    'items': [
                        {'text': '省去中间载体环节，可直接复用晶圆厂现有 3D 封装与 SOI 键合设备。'},
                        {'text': '全程采用介电层保护二维材料表面，显著降低聚合物污染与界面态密度。'},
                    ],
                },
            ),
        },
        {
            'id': 'S7',
            'chrome': 'cn-lab-crimson',
            'chrome_options': lab_opts,
            'title': '3.1 器件神经网络评测：三种并行方法流程',
            'footer': True,
            'notes': 'Logic 7: 三栏虚线框纵向步骤流 -> three-col-flow',
            'objects': build_open_list_block(
                'three-col-flow', [bx, by + 0.08, bw, bh - 0.16],
                banner='核心思想：让网络计算运行在真实 器件 / 器件参数 约束之下',
                banner_emphasis=['器件 / 器件参数'],
                columns=[
                    {
                        'title': '数学模型替代器件',
                        'accent': '#C5E0B4',
                        'steps': ['测量实际器件特性曲线', '拟合紧凑数学解析模型', '软件神经网络训练测试'],
                    },
                    {
                        'title': '状态数据替代器件',
                        'accent': '#BDD7EE',
                        'steps': ['遍历测量器件所有状态', '建立实测统计查找表', '注入噪声开展网络评测'],
                    },
                    {
                        'title': '器件实时参与运算',
                        'accent': '#FFE699',
                        'steps': ['硬件阵列输入测试脉冲', '物理器件实时乘加运算', '采集输出电流完成分类'],
                    },
                ],
                bottom_note='关键关注点：器件在多次循环脉冲通电后的长期稳定性与漂移边界。',
            ),
        },
        {
            'id': 'S8',
            'chrome': 'cn-lab-crimson',
            'chrome_options': lab_opts,
            'title': '3.2 器件电学性能统计与本节验证逻辑',
            'footer': True,
            'notes': 'Logic 8 (01_周 S06): 左实测统计图表 + 右深红标牌局限分析 + 底部横向验证逻辑链 -> chart + crimson-tag-stack + verification-chain',
            'objects': [
                {
                    'type': 'chart',
                    'chart_type': 'column',
                    'box': [bx, by + 0.10, bw * 0.52, 3.62],
                    'title': '50 颗器件关键电学指标统计（构造示例）',
                    'categories': ['开态电流\n(μA/μm)', '亚阈值摆幅\n(mV/dec)', '开关比\n(log10)', '阈值均匀性\n(%)'],
                    'series': [{'name': '实测均值', 'values': [68, 76, 7.2, 94]}],
                    'legend': False,
                    'font_size': 15,
                },
                *build_open_list_block(
                    'crimson-tag-stack', [bx + bw * 0.55, by + 0.12, bw * 0.45, 3.60],
                    sections=[
                        {
                            'tag': '材料验证不能证明',
                            'bullet_style': 'arrow',
                            'items': [
                                {'text': '金属-半导体界面是否存在隐性势垒与缺陷。'},
                                {'text': '栅介质层在循环脉冲下是否存在漏电与不稳定。'},
                                {'text': '同批次多器件电学指标是否具备统计均匀性。'},
                            ],
                        },
                        {
                            'tag': '电学统计补足',
                            'bullet_style': 'arrow',
                            'items': [
                                {'text': '将电学特性曲线转化为可比较、可统计的器件指标。', 'bold': True, 'emphasis': ['可比较、可统计'], 'emphasis_color': '#890101'},
                            ],
                        },
                    ],
                ),
                *build_open_list_block(
                    'verification-chain', [bx, by + 3.92, bw, 1.84],
                    title='本节验证逻辑',
                    steps=[
                        '批量测试 50 颗器件\n转移特性曲线',
                        '提取开态电流、\n阈值电压与摆幅',
                        '开展多器件统计与\n批次一致性分析',
                        '证明工艺可靠且\n性能高度均匀',
                    ],
                ),
            ],
        },
        {
            'id': 'S9',
            'chrome': 'cn-lab-crimson',
            'chrome_options': lab_opts,
            'title': '4.1 上次组会问题排查与实验验证',
            'footer': True,
            'notes': 'Logic 9: 问题-现象-分析-验证纵向递进 -> crimson-tag-stack (with inline final row)',
            'objects': build_open_list_block(
                'crimson-tag-stack', [bx, by + 0.10, bw, bh - 0.18],
                sections=[
                    {
                        'tag': '问题 1',
                        'bullet_style': 'none',
                        'items': [
                            {'text': '两块干法转移样品分别经高功率与低功率氧等离子体处理后，采用相同刻蚀参数处理，刻蚀结果出现显著差异。'},
                        ],
                    },
                    {
                        'tag': '实验现象',
                        'bullet_style': 'arrow',
                        'items': [
                            {'text': '高功率处理样品表面刻蚀停滞，AFM 扫描未检测到明显厚度变化。'},
                            {'text': '低功率温和清洗样品可按预期速率正常刻蚀。'},
                        ],
                    },
                    {
                        'tag': '现象分析',
                        'bullet_style': 'number',
                        'items': [
                            {'text': '高功率等离子体腔室可能引入表面再沉积氧化层，阻挡后续反应离子刻蚀。'},
                            {'text': '高能氧离子易使表面残留聚合物发生交联碳化，与氟基气体形成致密保护膜。'},
                        ],
                    },
                    {
                        'tag': '实验验证',
                        'inline': True,
                        'items': ['1. 更换洁净腔室复测高功率窗口；2. 对比“先低功率清洗再刻蚀”对照组的台阶高度。'],
                    },
                ],
            ),
        },
        {
            'id': 'S10',
            'chrome': 'cn-lab-crimson',
            'chrome_options': lab_opts,
            'title': '4.2 文献研读—分组引用文献汇总',
            'footer': True,
            'notes': 'Logic 10: 虚线分框 + 居中深红骑边标牌 -> dashed-badge-groups',
            'objects': build_open_list_block(
                'dashed-badge-groups', [bx, by + 0.10, bw, bh - 0.18],
                groups=[
                    {
                        'tag': '转移相关理论建模文献',
                        'refs': [
                            {'text': '1. Author A et al., Int. J. Solids Struct. 2025'},
                            {'text': '2. Author B et al., Int. J. Solids Struct. 2017'},
                        ],
                        'notes': [{'text': '从界面力学角度定量建模机械剥离与剥离角临界窗口'}],
                        'source': '—— 理论力学合作课题组',
                    },
                    {
                        'tag': '大面积集成 / 产线工艺文献',
                        'refs': [
                            {'text': '3. Author C et al., IEEE VLSI 2024'},
                            {'text': '4. Author D et al., IEEE IEDM 2020'},
                            {'text': '5. Author E et al., IEEE Trans. Electron Devices 2021'},
                        ],
                        'notes': [{'text': '300 mm 晶圆级键合工艺、良率评估与后道集成兼容方案'}],
                        'source': '—— 微电子工艺研究机构',
                    },
                    {
                        'tag': '转移技术综述与路线图',
                        'refs': [
                            {'text': '6. Author F et al., ACS Nano 2024'},
                            {'text': '7. Author G et al., Nat. Rev. Electr. Eng. 2025'},
                        ],
                        'notes': [{'text': '系统对比不同二维材料转移配方、界面缺陷与发展路线图'}],
                        'source': '—— 领域综述参考',
                    },
                ],
            ),
        },
        {
            'id': 'S11',
            'chrome': 'cn-lab-crimson',
            'chrome_options': lab_opts,
            'title': '5.1 左文右三图：研究背景与分类示意图一一对应',
            'footer': True,
            'notes': 'Logic 11 (02_周 S02): 左文红字分类 ↔ 右侧三图对应红字类别与蓝字出处 -> text-left-annotated-stack',
            'objects': build_open_list_block(
                'text-left-annotated-stack', [bx, by + 0.08, bw, bh - 0.14],
                sections=[
                    {
                        'tag': '研究背景',
                        'bullet_style': 'arrow',
                        'items': [
                            {'text': '研究方向：二维半导体器件的非对称接触工程'},
                            {'text': '非对称接触直接调控器件肖特基势垒与注入效率'},
                            {'text': '漏源非对称接触设计：面积、几何、材料', 'emphasis': ['面积、几何、材料'], 'emphasis_color': '#C00000'},
                        ],
                    },
                    {
                        'tag': '设计目的',
                        'bullet_style': 'arrow',
                        'items': [
                            {'text': '协同改变载流子的输运效率、极性类型与方向'},
                            {'text': '耦合多栅调控机制，实现单器件动态功能切换'},
                        ],
                    },
                    {
                        'tag': '主要关注点',
                        'bullet_style': 'arrow',
                        'items': [
                            {'text': '器件电学性能测试实验设计与标准化评测方法'},
                        ],
                    },
                ],
                figures=[
                    {'placeholder': '器件示意图 1（漏源面积非对称）', 'label': '面积非对称接触', 'source': 'Author A et al.'},
                    {'placeholder': '器件示意图 2（嵌入式 vs 侧向沟道）', 'label': '几何非对称接触', 'source': 'Author B et al.'},
                    {'placeholder': '器件示意图 3（异质金属电极接触）', 'label': '材料非对称接触', 'source': 'Author C et al.'},
                ],
            ),
        },
        {
            'id': 'S12',
            'chrome': 'cn-lab-crimson',
            'chrome_options': lab_opts,
            'title': '5.2 三区图文：主结构图 + 定量参数 + 实拍插图',
            'footer': True,
            'notes': 'Logic 12 (02_周 S07): 浅蓝定位条 + 左主结构图 + 中间双标牌参数 + 右下实拍显微图 -> banner-schematic-spec-inset',
            'objects': build_open_list_block(
                'banner-schematic-spec-inset', [bx, by + 0.08, bw, bh - 0.14],
                banner='单个可重构器件实现可见光视觉分层处理系统（集成传感 + 多级图像处理）',
                banner_emphasis=['可重构'],
                main_figure={'placeholder': '3D 器件结构主示意图\n（电极 / 沟道 / 介电层堆叠）', 'caption': '器件三维结构示意图', 'subcaption': 'WSe2 / h-BN / Gr / SiO2 / Si'},
                sections=[
                    {
                        'tag': '非对称接触',
                        'bullet_style': 'arrow',
                        'items': [{'text': '漏极接触面积 19.27 μm²，源极接触面积 56.72 μm²'}],
                    },
                    {
                        'tag': '结构参数',
                        'bullet_style': 'arrow',
                        'items': [
                            {'text': 'WSe2 沟道材料  4.12 nm'},
                            {'text': 'h-BN 栅介质  17.76 nm'},
                            {'text': 'Gr 浮栅层  5.42 nm'},
                            {'text': 'SiO2 绝缘层 / Si 控制栅'},
                            {'text': 'Au 电极厚度 30 nm'},
                        ],
                    },
                ],
                inset_figure={'placeholder': '光学显微镜实拍图\n（标注 10 μm 标尺）', 'caption': '器件光学显微镜照片'},
            ),
        },
        {
            'id': 'S13',
            'chrome': 'cn-lab-crimson',
            'chrome_options': lab_opts,
            'title': '5.3 工艺流程图解：左全高流程图 ↔ 右红方框步骤',
            'footer': True,
            'notes': 'Logic 13 (02_周 S08): 浅蓝流程条 + 左 63% 工艺流程图 + 右 34% 红方框步骤 -> banner-flow-figure-steps',
            'objects': build_open_list_block(
                'banner-flow-figure-steps', [bx, by + 0.08, bw, bh - 0.14],
                banner='工艺流程',
                main_figure={'placeholder': '完整器件制造工艺流程图\n① 二维材料干法转移  →  ② 无掩膜光刻与电极蒸发', 'caption': '器件制造工艺路线'},
                items=[
                    {'text': '使用丙酮和异丙醇超声清洗 SiO2(300 nm)/Si 衬底，随后用氮气吹干。'},
                    {'text': '机械剥离法制备 Gr、h-BN、WSe2 纳米薄片，并依次干法转移到衬底上。'},
                    {'text': '旋涂光刻胶，利用无掩膜紫外光刻定义电极图案，随后热蒸发与 Lift-off 形成电极。'},
                    {'text': '120 ℃ 真空退火 2 h，有效改善金属与二维材料接触界面质量。'},
                ],
            ),
        },
        {
            'id': 'S14',
            'chrome': 'cn-lab-crimson',
            'chrome_options': lab_opts,
            'title': '5.4 机理读图：顶行设问 + 三图证据 + 耦合结论',
            'footer': True,
            'notes': 'Logic 14 (非均匀 S06): 深红标牌配设问 + 三图并列机理 + 底部 3D 箭头与居中红字总结 -> question-panels-mechanism',
            'objects': build_open_list_block(
                'question-panels-mechanism', [bx, by + 0.08, bw, bh - 0.14],
                title='雪崩增强物理机制',
                question='为何采用阶梯型二维沟道能够比体材料具有更强的雪崩击穿效应？',
                figures=[
                    {'placeholder': 'Fig. 2a 声子散射对比示意', 'caption': 'Fig. 2a 二维与体材料电-声子散射'},
                    {'placeholder': 'Fig. 2b 层数-能带演化图', 'caption': 'Fig. 2b 层数与能带排列关系'},
                    {'placeholder': 'Fig. 2c 局域电场分布模拟', 'caption': 'Fig. 2c 阶梯与平坦结构电场模拟'},
                ],
                items=[
                    {'text': '与块体材料相比，二维材料削弱了对电-声散射贡献更大的面外振动，显著延长电子平均自由程。'},
                    {'text': '在层数突变区域能带剧烈弯曲，根据突变同质结模型形成强局域电场，使区域内电子获得更高加速能量。'},
                ],
                conclusion='以上两个物理机制协同耦合，使器件低温与室温雪崩击穿阈值显著降低',
            ),
        },
    ]
    return {
        'schema_version': '0.1',
        'deck_id': 'totalpipe-lab-crimson-showcase',
        'provenance': {'mode': 'topic'},
        'theme': {
            'font': 'Microsoft YaHei',
            'ink': '#182738',
            'navy': '#002060',
            'accent': '#890101',
            'orange': '#B8381E',
            'gray': '#52657A',
            'light': '#F6F4F3',
        },
        'pages': pages,
    }


def main():
    from .layout_search import RESOURCE_KINDS, search_layout_resources

    parser = argparse.ArgumentParser(description='Total-pipe non-AI header/footer chrome preset library')
    sub = parser.add_subparsers(dest='cmd', required=True)
    sub.add_parser('list')
    sub.add_parser('blocks')
    p_logic = sub.add_parser('logic')
    p_logic.add_argument('query', nargs='?', default='')
    p_logic.add_argument('--limit', type=int, default=10)
    p_resources = sub.add_parser('resources', help='Search shared blocks, chrome, compositions and design patterns')
    p_resources.add_argument('query', nargs='?', default='')
    p_resources.add_argument('--kind', choices=RESOURCE_KINDS, default='all')
    p_resources.add_argument('--limit', type=int, default=12)
    p_search = sub.add_parser('search')
    p_search.add_argument('query')
    p_search.add_argument('--limit', type=int, default=6)
    p_show = sub.add_parser('show')
    p_show.add_argument('preset_id')
    p_showc = sub.add_parser('showcase')
    p_showc.add_argument('--out', required=True)
    p_showc.add_argument('--logo', default=None)
    p_showc.add_argument('--suite', choices=('all', 'lab-crimson', 'photo-layouts', 'defense-layouts'), default='all')
    args = parser.parse_args()

    if args.cmd == 'list':
        print(json.dumps(CHROME_CATALOG, ensure_ascii=False, indent=2))
    elif args.cmd == 'blocks':
        print(json.dumps(LIST_BLOCK_CATALOG, ensure_ascii=False, indent=2))
    elif args.cmd == 'logic':
        print(json.dumps(recommend_layout_by_logic(args.query, args.limit), ensure_ascii=False, indent=2))
    elif args.cmd == 'resources':
        print(json.dumps(search_layout_resources(args.query, kind=args.kind, limit=args.limit),
                         ensure_ascii=False, indent=2))
    elif args.cmd == 'search':
        print(json.dumps(search_chrome(args.query, args.limit), ensure_ascii=False, indent=2))
    elif args.cmd == 'show':
        if args.preset_id not in CHROME_BY_ID:
            raise SystemExit(f'Unknown chrome preset: {args.preset_id}')
        print(json.dumps(CHROME_BY_ID[args.preset_id], ensure_ascii=False, indent=2))
    elif args.cmd == 'showcase':
        out_dir = Path(args.out).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        if args.suite == 'photo-layouts':
            from .photo_showcase import build_photo_showcase
            spec_path = out_dir / 'photo_layouts_showcase.page_scene.json'
            pptx_path = out_dir / 'photo_layouts_showcase.pptx'
            spec = build_photo_showcase(out_dir)
        elif args.suite == 'defense-layouts':
            from .defense_showcase import build_defense_showcase
            spec_path = out_dir / 'defense_layouts_showcase.page_scene.json'
            pptx_path = out_dir / 'defense_layouts_showcase.pptx'
            spec = build_defense_showcase(out_dir)
        elif args.suite == 'lab-crimson':
            spec_path = out_dir / 'lab_crimson_showcase.page_scene.json'
            pptx_path = out_dir / 'lab_crimson_showcase.pptx'
            spec = build_lab_crimson_showcase_spec()
        else:
            spec_path = out_dir / 'chrome_showcase.page_scene.json'
            pptx_path = out_dir / 'chrome_showcase.pptx'
            spec = build_showcase_spec(logo_right=args.logo)
        spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        from .page_scene import Renderer
        renderer = Renderer(spec, spec_path)
        for i, pg in enumerate(spec['pages'], 1):
            renderer.render_page(pg, i, len(spec['pages']))
        renderer.save(pptx_path)
        print(json.dumps({'spec': str(spec_path), 'pptx': str(pptx_path), 'suite': args.suite, 'pages': len(spec['pages'])}, ensure_ascii=False))


if __name__ == '__main__':
    main()
