"""Synthetic evidence fixtures for the photo-layout Showcase."""

from math import exp, sin

from .chrome_presets import build_open_list_block, chrome_body_box


def _make_assets(out_dir, *, frame_diagrams=True):
    from matplotlib.backends.backend_agg import FigureCanvasAgg
    from matplotlib.figure import Figure
    from matplotlib.patches import Rectangle, Circle

    assets = out_dir / 'photo_assets'
    assets.mkdir(parents=True, exist_ok=True)

    def figure(name, size, draw, *, transparent=False):
        fig = Figure(figsize=size, dpi=144, facecolor='#FFFFFF')
        FigureCanvasAgg(fig)
        draw(fig)
        fig.savefig(assets / (name + '.png'), transparent=transparent)

    def curve(fig, variant, *, wide=False):
        ax = fig.add_axes([0.10, 0.34, 0.85, 0.60] if wide else [0.15, 0.22, 0.79, 0.68])
        xs = [i / 10 for i in range(81)]
        for i, color in enumerate(('#1D5AA0', '#B8381E')):
            values = [0.10 + (0.92 - i * 0.12) * (1 - exp(-t / (1.35 + variant * 0.55 + i * 0.45)))
                      + 0.012 * sin(3.8 * t + i + variant) for t in xs]
            ax.plot(xs, values, color=color, lw=2.6, label=('A', 'B')[i])
        ax.set(xlim=(0, 8), ylim=(0, 1.15), xlabel='Time (s)', ylabel='' if wide else 'Response (a.u.)')
        ax.xaxis.label.set_size(17 if wide else 15)
        if wide:
            ax.xaxis.labelpad = 0
        ax.yaxis.label.set_size(15)
        ax.tick_params(labelsize=17 if wide else 13)
        ax.grid(alpha=0.23)
        ax.spines[['top', 'right']].set_visible(False)
        ax.legend(loc='lower right', frameon=False, fontsize=15 if wide else 12)

    def cross_section(fig, variant):
        ax = fig.add_axes([0.02, 0.02, 0.96, 0.96], xlim=(0, 12), ylim=(0, 7))
        ax.set_axis_off()
        if frame_diagrams:
            ax.add_patch(Rectangle((0, 0), 12, 7, facecolor='#F0F4F7', edgecolor='#CBD7E3', lw=1.4))
        ax.add_patch(Rectangle((0.65, 0.85), 10.7, 1.8, facecolor='#536C89'))
        ax.add_patch(Rectangle((0.65, 2.65), 10.7, 0.64, facecolor='#70AFAE'))
        width = 8.9 if variant < 2 else 5.9
        ax.add_patch(Rectangle((6 - width / 2, 3.29), width, 0.95, facecolor='#E1A543'))
        if variant:
            ax.add_patch(Rectangle((2.0 + variant * 0.29, 4.24), 2.2, 0.55, facecolor='#A25254'))
        if variant > 1:
            ax.add_patch(Rectangle((7.40, 4.24), 2.2, 0.55, facecolor='#A25254'))
        ax.text(0.76, 6.08, f'SAMPLE  /  {variant + 1:02}', fontsize=14, weight='bold', color='#182738')

    def array(fig):
        ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 100), ylim=(0, 100))
        ax.set_axis_off()
        if frame_diagrams:
            ax.add_patch(Rectangle((0, 0), 100, 100, facecolor='#EDF2F7', edgecolor='#8FA2B5', lw=2))
        for i in range(6):
            ax.add_patch(Rectangle((8, 14 + 12 * i), 79, 2.3, facecolor='#486B94'))
            ax.add_patch(Rectangle((14 + 12 * i, 11), 2.6, 75, facecolor='#86AD8E', alpha=0.85))
        for i in range(5):
            for j in range(5):
                ax.add_patch(Circle((15 + 12 * i, 15 + 12 * j), 1.9, color='#C78833'))
        ax.text(6, 92, 'ARRAY  /  PLAN VIEW', fontsize=19, weight='bold', color='#182738')

    def mark(fig):
        ax = fig.add_axes([0, 0, 1, 1], xlim=(0, 1), ylim=(0, 1))
        ax.set_axis_off()
        ax.add_patch(Circle((0.50, 0.50), 0.42, facecolor='#24684E', edgecolor='#E7D49A', lw=3))
        ax.plot([0.24, 0.40, 0.51, 0.61, 0.75], [0.39, 0.54, 0.36, 0.70, 0.49],
                color='#FFFFFF', lw=4, solid_capstyle='round')

    substrate = (0.8, 0.50, 10.4, 1.55, '#536C89')
    dielectric = (0.8, 2.05, 10.4, 0.45, '#70AFAE')
    film = (1.55, 2.50, 8.9, 0.55, '#E1A543')
    channel = (2.8, 2.50, 6.4, 0.55, '#E1A543')
    resist = '#A598BF'
    metal = '#A25254'
    optical = '#1D5AA0'
    mask = ((1.45, 3.05, 1.35, 0.55, resist), (9.2, 3.05, 1.35, 0.55, resist))
    contacts = ((2.5, 3.05, 1.9, 0.42, metal), (7.6, 3.05, 1.9, 0.42, metal))
    device = (substrate, dielectric, channel, *contacts)
    process_frames = (
        (substrate,),
        (substrate, dielectric),
        (substrate, dielectric, film),
        (substrate, dielectric, film, (5.7, 3.2, 0.6, 0.65, optical)),
        (substrate, dielectric, film, (1.45, 3.05, 9.1, 0.55, resist)),
        (substrate, dielectric, film, *mask),
        (substrate, dielectric, channel, *mask),
        (substrate, dielectric, channel),
        (substrate, dielectric, channel, (2.5, 3.2, 0.4, 0.68, optical),
         (9.1, 3.2, 0.4, 0.68, optical)),
        (substrate, dielectric, channel, contacts[0]),
        device,
        (*device, (3.2, 3.60, 0.50, 0.65, optical), (8.3, 3.60, 0.50, 0.65, optical)),
        (*device, (5.55, 3.25, 0.90, 0.50, optical)),
        (substrate, dielectric, (2.65, 2.50, 6.70, 0.49, '#E1A543'),
         (2.5, 2.99, 1.9, 0.48, metal), (7.6, 2.99, 1.9, 0.48, metal)),
        (*device, (4.15, 3.58, 3.70, 0.21, optical)),
    )

    def process_frame(fig, index, layers):
        ax = fig.add_axes([0.015, 0.015, 0.97, 0.97], xlim=(0, 12), ylim=(0, 5.7))
        ax.set_axis_off()
        if frame_diagrams:
            ax.add_patch(Rectangle((0, 0), 12, 5.7, facecolor='#F0F4F7', edgecolor='#CBD7E3', lw=1.4))
        for x, y, w, h, color in layers:
            ax.add_patch(Rectangle((x, y), w, h, facecolor=color))
        ax.text(0.64, 4.44, f'{index:02}', fontsize=15, weight='bold', color='#182738')

    for i in range(4):
        figure(f'curve_{i}', (5.3, 2.65), lambda fig: curve(fig, i))
        figure(f'curve_compact_{i}', (4.35, 3.25), lambda fig: curve(fig, i))
        figure(f'curve_wide_{i}', (5.3, 1.88), lambda fig: curve(fig, i, wide=True))
        figure(f'section_{i}', (4.5, 2.1), lambda fig: cross_section(fig, i))
    for index, layers in enumerate(process_frames, 1):
        figure(f'lane_{index:02}', (4.5, 2.04), lambda fig: process_frame(fig, index, layers))
    figure('array', (6.9, 4.4), array)
    figure('lab_mark', (1, 1), mark, transparent=True)
    return assets.name


def build_photo_showcase(out_dir):
    """Materialize sample PNGs and the scene spec with relocatable image paths."""
    assets = _make_assets(out_dir)
    mark = f'{assets}/lab_mark.png'

    def fig(name, caption='', source=''):
        if name == 'array':
            aspect = 6.9 / 4.4
        elif name.startswith('section_'):
            aspect = 4.5 / 2.1
        elif name.startswith('lane_'):
            aspect = 4.5 / 2.04
        elif name.startswith('curve_compact_'):
            aspect = 4.35 / 3.25
        elif name.startswith('curve_wide_'):
            aspect = 5.3 / 1.88
        else:
            aspect = 2
        return {'path': f'{assets}/{name}.png', 'caption': caption, 'source': source, 'aspect': aspect}

    def placeholder(caption, description):
        return {'caption': caption, 'placeholder': description}

    spec = {
        'schema_version': '0.1', 'deck_id': 'academic-photo-layouts',
        'provenance': {'mode': 'topic'}, 'theme': {'font': 'Microsoft YaHei', 'chrome': 'cn-lab-crimson',
                                                 'chrome_options': {'footer_left': '学术排版演示 · 示例数据'}},
        'pages': [],
    }

    def page(pid, title, block, *, chrome=None, section='', options=None, **inputs):
        item = {'id': pid, 'title': title, 'section': section, 'chrome_options': options or {}}
        if chrome:
            item['chrome'] = chrome
        box = chrome_body_box(spec, item)
        item['objects'] = build_open_list_block(block, box, **inputs)
        spec['pages'].append(item)

    pages = [
        {'label': '参考样品', 'figures': [fig('curve_compact_0'), fig('curve_compact_1')]},
        {'label': '处理样品', 'figures': [fig('curve_compact_2'), fig('curve_compact_3')]},
    ]
    page('matrix-side', '以双维矩阵比较实验工况', 'evidence-matrix',
         options={'logo_right': mark, 'logo_footer': mark, 'subtitle': '读图按工况与样品定位'},
         rows=pages, layout_options={'headers': ['基准工况', '扰动工况'], 'tag': '证据判读',
                                     'readout_fraction': 0.33},
         items=['逐行对照两种工况。参考样品在扰动下爬升较缓，先比较达到同一读数所需的时间。',
                '沿同一工况列对照参考样品与处理样品，确认响应延迟是否随样品条件一起变化。',
                '分开记录起始斜率、末段响应与批内两条曲线的差值，分别汇报速度与稳定性。',
                '横纵坐标共用尺度。复测时记录采样起点、归一化基准与原始波形。'],
         conclusion='结论依据整段曲线和复测记录。')
    page('matrix-bottom', '形貌与响应的同行对应', 'evidence-matrix',
         rows=[{'label': '初测', 'figures': [fig('section_0'), fig('curve_wide_0'), fig('curve_wide_1')]},
               {'label': '复测', 'figures': [fig('section_2'), fig('curve_wide_1'), fig('curve_wide_2')]},
               {'label': '独立样品', 'figures': [placeholder('', '待补：独立显微图'),
                                                   fig('curve_wide_2'), fig('curve_wide_3')]}],
         layout_options={'headers': ['形貌截面', '参考组响应 (a.u.)', '处理组响应 (a.u.)'], 'placement': 'bottom',
                         'figure_weights': [0.91, 1, 1]},
         items=['沿同一行核对形貌和两组响应。初测与复测用同一采样基准，逐列比较上升段与稳定区。',
                '独立样品的响应已列出，形貌仍待补采。该行用于核对响应重复性和定位下次取证位置。'],
         conclusion='材料差异需由同一编号的形貌与响应共同支持。')
    page('parallel-columns', '在同一指标上比较两条路线', 'parallel-evidence-columns',
         chrome='cn-defense-nav', section='证据',
         options={'sections': ['背景', '方案', '证据', '计划'], 'nav_active_style': 'solid',
                  'nav_separators': True, 'nav_bg': '#F3E9E1'},
         columns=[{'title': '路线 A · 缓升条件', 'figure': fig('curve_1', '参考组响应', '模拟曲线 A'),
                   'bullet_style': 'check',
                   'items': ['先记录基线噪声，再沿加载段检查斜率是否连续。',
                             '在同一读数处比较达到目标所需时间。',
                             '将加载速率写入记录，复测后报出批内离散范围。']},
                  {'title': '路线 B · 阶跃条件', 'figure': fig('curve_3', '处理组响应', '模拟曲线 B'),
                   'bullet_style': 'square_sm',
                   'items': ['对齐阶跃触发与采样零点，保留最早几个采样点。',
                             '分别读出上升时间与末段稳定响应。',
                             '核对过冲和基线恢复，保存原始时序以备复核。']}],
         conclusion='统一时间轴和坐标量程，分别报告动力学与稳定值。')
    page('detail-callout', '从阵列位置追踪局部结构', 'figure-detail-callout',
         main_figure=fig('array', '阵列俯视'),
         inset_figure=fig('section_3', '所选区域的截面'),
         layout_options={'focus': {'box': [0.63, 0.35, 0.18, 0.21]}},
         items=['在阵列俯视图中标出选区，沿双虚线核对局部截面。为俯视位置、截面方向和采样位置建立同一编号。',
                '从底向上核对基底、介质层及局部电极；对照同排相邻单元，区分阵列共性与局部差异。'])
    page('process-lanes', '沿阶段读制备截面的变化', 'staged-process-lanes',
         stages=[
             {'title': '样品准备', 'text': '核对层厚与覆盖范围',
              'figures': [fig('lane_01', '检查基底'), fig('lane_02', '形成介质层'),
                          fig('lane_03', '覆盖功能层'), fig('lane_04', '记录层厚')]},
             {'title': '图形转移', 'text': '查看功能层边缘',
              'figures': [fig('lane_05', '涂覆掩膜'), fig('lane_06', '形成开口'),
                          fig('lane_07', '转移图形'), fig('lane_08', '去除残余掩膜')]},
             {'title': '接触形成', 'text': '检查界面连续性',
              'figures': [fig('lane_09', '定位接触区'), fig('lane_10', '形成第一电极'),
                          fig('lane_11', '完成双侧接触'), fig('lane_12', '检查接触边界')]},
             {'title': '对照复测', 'text': '以截面对照响应',
              'figures': [fig('lane_13', '标记参考截面'), fig('lane_14', '对比处理截面'),
                          fig('lane_15', '定位重复测试区'), fig('curve_wide_0', '比较复测响应')]}],
         layout_options={'legend': '深蓝：基底　青绿：介质层　橙黄：功能层　淡紫：掩膜　暗红：电极　亮蓝：检查位置'})
    page('timeline', '在进度轴定位当前一项', 'milestone-timeline',
         chrome='cn-academic-numbered-band', options={'section_number': '04', 'logo_right': mark,
                                                     'footer_bar_color': '#59634A'},
         milestones=[
             {'label': '准备', 'text': '已登记样品编号', 'state': 'done'},
             {'label': '对照', 'text': '已建立参考曲线', 'state': 'done'},
             {'label': '复测', 'text': '当前：同批重复', 'state': 'current'},
             {'label': '统计', 'text': '待汇总偏差范围', 'state': 'pending'},
             {'label': '归档', 'text': '待复核数据版本', 'state': 'pending'},
         ],
         layout_options={'axis': 'top'}, main_figure=fig('curve_compact_2', '当前工作 · 批内重复性'),
         items=['复测使用 8 s 窗口，统一触发点，逐条比较起始斜率与末段稳定响应。',
                '每次采样沿用同一编号体系，记录预处理和归一化系数便于追溯。',
                '如果两条曲线明显分离，回查样品条件并保留完整时序。',
                '完成复测后再汇总均值、离散范围和原始数据位置。'])
    page('hub', '围绕同一结构安排五组验证', 'hub-and-spoke',
         chrome='cn-academic-numbered-band', options={'section_number': '05', 'org_right': '示例实验组'},
         main_figure=fig('array', '研究对象'),
         columns=[[{'title': '结构一致性', 'text': '分别核对中心与边缘单元的层次、线宽和接触区尺寸。'},
                   {'title': '选区可追溯性', 'text': '用阵列行列号关联定位图、截面与测试记录。'},
                   {'title': '测量稳定性', 'text': '统一触发点和采样窗口；用同批复测判断漂移。'}],
                  [{'title': '工艺兼容性', 'text': '检查加工前后关键层的厚度以及局部接触是否保持连续。'},
                   {'title': '跨样品复用', 'text': '用相同制程和判读规则复测独立样品，记录失效的具体工况。'}]],
         conclusion='各组验证共享同一器件定义与样品编号。')
    page('framed-evidence', '用骑边实标归组证据', 'dashed-badge-groups',
         groups=[{'tag': '读图与证据', 'tag_align': 'left', 'dash': False,
                  'figure': fig('curve_compact_0', '参考条件'),
                  'bullet_style': 'circle_num_outline',
                  'items': ['在起始段读出基线、斜率和首次分离位置，核对两次触发点是否一致。',
                            '在中段比较相同读数的到达时间，同时记录波形是否出现短时波动。',
                            '在末段按相同窗口求平均响应，避免把局部尖峰当成稳定值。',
                            '保留样品编号、归一化系数与未经平滑的原始时序，供独立复核。']},
                 {'tag': '后续核验', 'items': ['按同一采样协议补齐独立样品，逐项对照基线、上升时间和末段响应。',
                                                  '若偏差集中在同一位置，补录该位置对应的截面和接触状态。'],
                  'bullet_style': 'number'}])
    page('decision-tree', '按测量结果分流复核动作', 'taxonomy-branch-list',
         root_label='首次测量',
         branches=[{'condition': '信号稳定', 'text': '检查重复性',
                    'children': [{'condition': '通过', 'text': '保留本组样品，按相同时间窗口分析响应。'},
                                 {'condition': '未通过', 'text': '重新核对触发和接触条件，再重复测试。'}]},
                   {'condition': '信号漂移', 'text': '逐项排查接触与时间基准，并重测空白波形。'},
                   {'condition': '记录缺失', 'text': '补采原始曲线与样品工况，确认两份记录同号。'}])
    return spec
