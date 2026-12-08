"""Generate the second photo study showcase from synthetic, relocatable assets."""

from .chrome_presets import build_open_list_block, chrome_body_box
from .photo_showcase import _make_assets


def build_defense_showcase(out_dir):
    assets = _make_assets(out_dir, frame_diagrams=False)

    def fig(stem, caption=''):
        return {'path': f'{assets}/{stem}.png', 'caption': caption}

    def curve(idx, title=''):
        return fig(f'curve_compact_{idx}', title)

    def wide(idx, title=''):
        return fig(f'curve_wide_{idx}', title)

    def section(idx, title=''):
        return fig(f'section_{idx}', title)

    spec = {
        'schema_version': '0.1', 'deck_id': 'academic-defense-layouts',
        'provenance': {'mode': 'topic'}, 'theme': {'font': 'Microsoft YaHei',
                                                 'chrome': 'cn-defense-title-band'},
        'pages': [],
    }

    def page(slug, number, title, block, *, chrome=None, variant='solid', **inputs):
        pg = {'id': slug, 'title': title, 'section': number, 'footer': False,
              'chrome_options': {'header_variant': variant, 'org_right': '学术排版示例'}}
        if chrome:
            pg['chrome'] = chrome
        pg['objects'] = build_open_list_block(block, chrome_body_box(spec, pg), **inputs)
        spec['pages'].append(pg)

    tab = 'cn-defense-section-tab'
    red_header = 'cn-crimson-chevron-header'
    page('phase-matrix', '2.1', '研究阶段与技术路线', 'phase-method-matrix', chrome=tab,
         lead='用同一试验对象贯穿结构设计、样品制备与独立验证。',
         phases=['结构\n设计', '样品\n制备', '独立\n验证'], layout_options={'focus_column': 1},
         columns=[
             {'title': '几何一致性', 'transition': '尺寸', 'method': '确定测量位置',
              'items': ['每件样品保留中心与边缘位置。', '比较同一区域的厚度和覆盖范围。'],
              'figures': [section(1, '基准结构'), curve(0, '重复性')]},
             {'title': '界面连续性', 'transition': '连续性', 'method': '保持同一截面方向',
              'items': ['记录加工前后的接触边界。', '用独立样品复测界面变化。'],
              'figures': [section(2, '对照截面'), section(3, '复核截面')]},
             {'title': '响应稳定性', 'transition': '信号', 'method': '统一采样条件',
              'bullet_style': 'check',
              'items': ['按同一触发规则对齐曲线。', '分别报告峰值与末段响应。'],
              'figures': [curve(2, '载入阶段'), curve(3, '稳定阶段')]},
         ], conclusion='三条路线共用样品编号，便于对照每条证据的来源。')

    page('feedback-loop', '2.2', '样品设计与验证反馈', 'linked-feedback-panels',
         lead='两类波形分别检查边界与响应，复测结果回到下一轮样品设计。',
         panels=[
             {'id': 'measure', 'area': [0, 0.08, 0.68, 0.40], 'title': '参考条件与扰动条件',
              'figures': [wide(0, '参考响应'), wide(1, '扰动响应')],
              'items': ['统一量程与触发位置，提高两条波形的可比性。']},
             {'id': 'apply', 'area': [0, 0.56, 0.68, 0.40], 'title': '将对照结果用于独立复测',
              'figures': [section(2, '装配结构'), wide(3, '复测结果')],
              'items': ['若偏差重现，回查配对记录和引线接触状态。']},
             {'id': 'design', 'area': [0.75, 0.18, 0.25, 0.66], 'title': '调整样品设计', 'color': '#8D0000',
              'steps': ['根据参考曲线设定工作区间。', '保持采样窗口与触发条件。', '将变更记录写入样品台账。']},
         ],
         links=[
             {'from': ['design', 'top', 0.76], 'to': ['measure', 'top', 0.95],
              'via': [[0.94, 0.04], [0.646, 0.04]], 'color': '#8D0000',
              'label': '更新构型', 'label_at': [0.72, 0, 0.16]},
             {'from': ['measure', 'right', 0.70], 'to': ['design', 'left', 0.42], 'color': '#105DA3'},
             {'from': ['apply', 'bottom', 0.96], 'to': ['design', 'bottom', 0.76],
              'via': [[0.6528, 0.985], [0.94, 0.985]], 'color': '#105DA3'},
         ])

    page('evidence-sum', '3.1', '结构证据与响应证据合读', 'evidence-composition', chrome=tab,
         lead='验证结果须同时回答结构是否一致、响应能否重复。',
         columns=[
             {'title': '样品结构一致', 'figure': fig('array', '阵列位置和结构'),
              'text': '对照同排相邻单元的边界和层次，保留中心与边缘的取样记录。'},
             {'title': '参考响应可重复', 'figure': curve(2, '模拟响应曲线'),
              'text': '统一触发和采样时间，比较相同时间点的幅值及末段变化。'},
             {'title': '交叉验证成立', 'figure': fig('curve_wide_2', '模拟复测汇总'),
              'text': '将截面图、参考波形和复测结果归入同一编号，保留数据链。'},
         ], conclusion='汇总时并列保留结构依据和测量依据。')

    page('risk-actions', '5.2', '按风险分类，逐项对应举措', 'decision-tables',
         lead='风险等级按影响程度记录，关键难点逐项配对研究举措。',
         tables=[
             {'title': '技术风险', 'col_widths': [3, 1], 'severity': True, 'rows': [['风险因素', '影响'], ['响应随工况波动', '高'],
                                        ['图像边缘难定位', '中'], ['样品制备离散', '中']]},
             {'title': '实施风险', 'col_widths': [3, 1], 'severity': True, 'rows': [['风险因素', '影响'], ['复测设备排期冲突', '中'],
                                        ['记录字段不一致', '高'], ['跨组培训进度', '低']]},
             {'title': '应用风险', 'col_widths': [3, 1], 'severity': True, 'rows': [['风险因素', '影响'], ['有效窗口较窄', '高'],
                                        ['现场接口变化', '中'], ['样品移交耗时', '低']]},
         ],
         rows=[{'difficulty': '参考信号易随外界条件变化', 'action': '补采空白样品并统一温度窗口'},
               {'difficulty': '采样记录字段不一致', 'action': '按编号建立一套校验字段'},
               {'difficulty': '系统有效窗口偏窄', 'action': '增加临界条件附近的取样'},
               {'difficulty': '关键仪器排期紧张', 'action': '提前保留独立复测时段'}],
         conclusion='等级随验证进展更新，措施落实到不同责任环节。')

    page('progress-targets', '4.1', '研究进度与验收指标', 'decision-tables', chrome=tab,
         lead='进度记录工作何时发生，成果表记录完成后用什么证据验收。',
         tables=[
             {'title': '研究进度', 'col_widths': [1, 0.82, 1.85],
              'intro': '对每个阶段记录工作范围、时间与复核节点。',
              'rows': [['阶段', '时段', '主要工作'],
                       ['基线准备', '第 1 季度', '完成样品编号，核对结构尺寸及参考曲线。'],
                       ['方法确认', '第 2 季度', '统一工具参数、采样区间及触发规则。'],
                       ['独立复测', '第 3 季度', '更换批次复测，记录偏差和失效条件。'],
                       ['归档交付', '第 4 季度', '锁定数据版本、图例说明和验证记录。']],
              'outline_rows': [3]},
             {'title': '成果指标', 'col_widths': [1, 1.32, 1.60],
              'intro': '逐项核对交付内容、检查条件和记录去向。',
              'rows': [['类别', '预期交付', '验收依据'],
                       ['样品', '对照与处理样品', '尺寸、参考工况与加工批次均可追溯'],
                       ['数据', '原始波形及汇总', '统一采样时长和量程，保留完整时间戳'],
                       ['方法', '复测操作记录', '由独立人员按原始记录复算关键读数'],
                       ['说明', '成果汇总及限制', '包含适用边界、未覆盖工况和版本号']],
              'outline_rows': [2]},
         ], conclusion='阶段顺序依时间安排，验收项分别按交付件核对。')

    page('questions-from-evidence', '2.3', '从图证提出可检验问题', 'parallel-evidence-columns', chrome=red_header,
         layout_options={'order': 'figure-first', 'header_style': 'riding', 'riding_shape': 'pill'},
         columns=[
             {'title': '同批结构证据', 'color': '#8D0000',
              'figure_rows': [[section(1, '中心截面'), section(2, '边缘截面')],
                              [curve(0, '相同取样条件下的参考数据')]],
              'question': '边缘形貌差异是否超出工艺窗口？', 'bullet_style': 'circle_num_outline',
              'items': ['在相同放大倍率下核对两处边缘。', '用独立样品重复定位并记录极值。']},
             {'title': '跨批复测证据', 'color': '#8D0000',
              'figure_rows': [[curve(1, '第一批测量'), curve(3, '第二批测量')],
                              [section(3, '独立样品截面')]],
              'question': '批次差异是否来自测量条件？', 'bullet_style': 'hollow_square',
              'items': ['分析前统一参考条件和采样窗口。', '回查相同位置的接触区实际状态。']},
         ])

    page('phased-budget', '5.1', '工作阶段、图证与预算', 'milestone-timeline',
         layout_options={'phase_columns': True},
         milestones=[
             {'label': '样品准备', 'span': '第 1–3 月', 'text': '核对材料批次、图样与尺寸记录。',
              'figure_rows': [[fig('array', '设计图样')], [section(0, '初始截面')]], 'metric': '示例预算 12 万元'},
             {'label': '参考测量', 'span': '第 4–6 月', 'text': '统一装配状态并保存参考曲线。',
              'figure_rows': [[section(1, '参考样品')], [curve(0, '基准曲线')]], 'metric': '示例预算 18 万元'},
             {'label': '复测验证', 'span': '第 7–9 月', 'text': '用独立设备复测异常条件。',
              'figure_rows': [[curve(2, '参考工况')], [section(2, '复核位置')]], 'metric': '示例预算 15 万元'},
             {'label': '资料归档', 'span': '第 10–12 月', 'text': '记录适用范围和未确认的条目。',
              'figure_rows': [[curve(3, '复测曲线')], [section(3, '存档截面')]], 'metric': '示例预算 10 万元'},
         ])

    page('system-modules', '2.4', '从系统对象展开验证职责', 'hub-and-spoke', variant='gradient',
         main_figure={'figures': [section(0, '截面示意'), fig('array', '阵列示意'),
                                 curve(1, '参考波形'), section(3, '工况结构')]},
         columns=[
             [{'title': '结构与加工', 'text': '核对不同位置的边界和层厚，按图样记录观察方向。'},
              {'title': '材料与装配', 'text': '保留材料批次、打样步骤及装配位置。'}],
             [{'title': '测量与质量', 'text': '对齐信号起点、量程和采样周期，便于复核。'},
              {'title': '模型与验证', 'text': '独立评估形貌参数和响应变化。'}],
         ],
         layout_options={'modules': [
             {'title': '截面核验', 'figures': [section(1), section(2)], 'text': '比较边缘与中心'},
             {'title': '响应对照', 'figures': [curve(2), curve(3)], 'text': '统一独立复测条件'},
         ]}, conclusion='各模块共享测量对象、位置索引和样品编号。')
    page('task-dependencies', '2.5', '跨课题依赖与双支路汇入', 'linked-feedback-panels', variant='gradient',
         lead='左端确定样品条件，右端整合结构与响应两路验证。',
         panels=[
             {'id': 'start', 'area': [0, 0.05, 0.25, 0.39], 'title': '样品条件',
              'figures': [fig('array')], 'items': ['统一取样位置和装配基准。']},
             {'id': 'design', 'area': [0.31, 0.05, 0.31, 0.39], 'title': '结构验证',
              'figures': [section(0), section(2)], 'items': ['提供加工前后的截面对照。']},
             {'id': 'log', 'area': [0, 0.53, 0.25, 0.39], 'title': '配对记录',
              'figures': [section(3)], 'items': ['锁定样品批次与记录字段。']},
             {'id': 'measure', 'area': [0.31, 0.53, 0.31, 0.39], 'title': '独立测试',
              'figures': [wide(1), wide(3)], 'items': ['报告独立测量的重复性。']},
             {'id': 'end', 'area': [0.70, 0.19, 0.30, 0.62], 'title': '交叉验证', 'color': '#8D0000',
              'steps': ['关联两路的样品编号。', '核对偏差和边界条件。', '列出下一轮检验。']},
         ],
         links=[
             {'from': ['start', 'right', 0.48], 'to': ['design', 'left', 0.48]},
             {'from': ['start', 'bottom', 0.5], 'to': ['log', 'top', 0.5], 'dash': True},
             {'from': ['log', 'right', 0.52], 'to': ['measure', 'left', 0.52]},
             {'from': ['design', 'right', 0.48], 'to': ['end', 'left', 0.075]},
             {'from': ['measure', 'right', 0.48], 'to': ['end', 'left', 0.85], 'color': '#8D0000'},
         ])

    page('composite-acceptance', '3.2', '组件合成与独立验收', 'evidence-composition', chrome=tab,
         lead='先对齐结构与采样条件，再分别验收测量质量和结果可复算性。',
         layout_options={'mode': 'validation', 'operators': ['+']},
         columns=[
             {'title': '结构位置可追溯', 'figure': fig('array', '阵列取样位置'),
              'text': '保存样品编号、配对位置和原始截面，统一记录方向。',
              'result': {'title': '测量条件复核', 'text': '核对采样时间与响应量程。',
                         'figure': curve(0)}},
             {'title': '波形记录可比', 'figure': curve(1, '统一时间轴后的波形'),
              'text': '记录触发条件、原始码值和时间戳，便于复算。',
              'result': {'title': '独立批次结果', 'text': '独立复测结果关联同一位置索引。',
                         'figure': curve(3)}},
         ], conclusion='按两类结果留档，并保留回到原始图证的索引。')

    page('grouped-deliverables', '5.3', '分组成果与可量化验收', 'decision-tables', chrome=red_header,
         lead='所有行共享验收项目，类别合并单元格标明统计范围。',
         tables=[{'title': '交付验证表', 'col_widths': [1, 2.0, 3.5],
                  'intro': '验收以可追溯的样品编号、版本和可复现的测量条件为基础。',
                  'rows': [['类别', '交付项', '验收依据'],
                           ['数据记录', '参考波形与原始导出', '逐条核对采样时间、工况、仪器量程和基准零点。'],
                           ['', '独立测量记录', '包含样品位置、重复次数与有效信号判断的依据。'],
                           ['', '采样位置与时间索引', '每次测量都能回到对应样品、取样位置及原始时间段。'],
                           ['方法文件', '样品制备记录', '用样品编号连接每种材料批次和关键加工参数。'],
                           ['', '验证图表与解释', '图表保留数据索引、单位与限制条件，可复算目标读数。'],
                           ['', '复测差异说明', '保留未能复现的观测、对应工况和复核所用的材料版本。'],
                           ['归档', '交付清单及用途', '原始与处理后文件分开归档，标明可用于复查的版本。']],
                  'group_rows': [[1, 3], [4, 6]], 'accent_rows': [7]}],
         conclusion='汇总输出由可追溯记录支撑，并对每项交付单独验收。')

    return spec
