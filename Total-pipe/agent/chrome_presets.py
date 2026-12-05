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

from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

PAGE_W, PAGE_H = 13.333, 7.5
MARGIN = 0.72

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
]

CHROME_BY_ID = {item['id']: item for item in CHROME_CATALOG}
VALID_CHROME_IDS = ('default', 'none', *CHROME_BY_ID.keys())

LIST_BLOCK_CATALOG = [
    {
        'id': 'top-rule-square',
        'name': '无框顶线 + 原生实心大方块列表',
        'tags': ['无框', '顶线', '大方块', 'square', 'editorial'],
        'summary': '无背景填充，顶部粗/细双段线引出小节标题，下方接 PowerPoint 原生实心大方块列表（Wingdings n）。',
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
]

LIST_BLOCK_BY_ID = {item['id']: item for item in LIST_BLOCK_CATALOG}


def build_open_list_block(preset_id, box, *, title='', items=None, pairs=None, left_col=None, right_col=None, kicker='', lead=''):
    """Generate zero-filled-box PageScene object list for one of the 7 approved non-AI list block presets."""
    if preset_id not in LIST_BLOCK_BY_ID:
        raise ValueError(f'Unknown list block preset: {preset_id!r}. Valid: {", ".join(LIST_BLOCK_BY_ID)}')
    bx, by, w, h = (float(v) for v in box)
    objs = []
    if preset_id == 'top-rule-square':
        objs.extend([
            {'type': 'shape', 'shape': 'rect', 'box': [bx, by, min(1.35, w * 0.3), 0.045], 'fill': '#002060'},
            {'type': 'shape', 'shape': 'rect', 'box': [bx + min(1.35, w * 0.3), by + 0.015, w - min(1.35, w * 0.3), 0.014], 'fill': '#CBD7E3'},
        ])
        if title:
            objs.append({'type': 'text', 'box': [bx, by + 0.14, w, 0.38], 'text': title, 'size': 17.5, 'bold': True, 'color': '#002060', 'role': 'label'})
        objs.append({'type': 'list', 'box': [bx, by + (0.62 if title else 0.20), w, h - (0.68 if title else 0.24)],
                     'size': 18, 'color': '#182738', 'bullet_style': 'square', 'bullet_color': '#0070C0',
                     'line_spacing': 1.3, 'space_after': 14, 'items': items or []})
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
            {'type': 'list', 'box': [bx, by + 0.62, w / 2 - 0.14, h - 0.68], 'size': 17, 'color': '#182738',
             'bullet_style': 'hollow_square', 'bullet_color': '#8B1E24', 'line_spacing': 1.3, 'space_after': 14, 'items': lc.get('items', [])},
            {'type': 'list', 'box': [bx + w / 2 + 0.16, by + 0.62, w / 2 - 0.16, h - 0.68], 'size': 17, 'color': '#182738',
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
            {'type': 'list', 'box': [bx, by + 1.02, w, h - 1.08], 'size': 17.5, 'color': '#182738',
             'bullet_style': 'arrow', 'bullet_color': '#0070C0', 'line_spacing': 1.3, 'space_after': 14, 'items': items or []},
        ])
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


def chrome_body_box(spec, page):
    """Return [x, y, w, h] safe body box for whitespace / QA checks."""
    cid = resolve_chrome(spec, page)
    if cid in CHROME_BY_ID:
        return list(CHROME_BY_ID[cid]['body_box'])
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
        _rect(slide, 0.0, 0.0, PAGE_W, nav_h, renderer._rgb(opts.get('nav_bg', '#EFF3F8')))
        _rect(slide, 0.0, nav_h, PAGE_W, 0.012, renderer._rgb('#D4DFEA'))
        sections = opts.get('sections') or ([section] if section else ['01 背景', '02 方法', '03 结果', '04 总结'])
        slot_w = (PAGE_W - 2 * MARGIN) / max(1, len(sections))
        for si, label in enumerate(sections):
            sx = MARGIN + si * slot_w
            active = bool(section and (section == label or section in label or label in section))
            col = title_color if active else renderer._rgb('#6B7C93')
            renderer.add_text(slide, sx, 0.04, slot_w, 0.30, str(label), 11.5, col, active,
                              align=PP_ALIGN.CENTER, valign=MSO_ANCHOR.MIDDLE)
            if active:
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
        logo_path = opts.get('logo_right')
        if logo_path and Path(logo_path).is_file():
            renderer.add_image(slide, {'path': str(logo_path), 'box': [9.60, 0.16, 3.01, 0.62], 'fit': 'contain'})
        elif opts.get('org_right'):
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
    """Build a 6-slide PageScene spec showcasing all 6 non-AI chrome presets + 6 non-AI list styles."""
    sample_pages = []
    sections_nav = ['01 研究背景', '02 文献综述', '03 研究方案', '04 进度与成果']
    for idx, item in enumerate(CHROME_CATALOG, 1):
        cid = item['id']
        bx, by, bw, bh = item['body_box']
        opts = {
            'footer_left': '示例大学 · 先进材料实验室  |  学术汇报模板展示',
            'page_number_style': 'n/total',
            'sections': sections_nav,
            'footer_date': '2026-12-01' if cid == 'engineering-logo' else '',
            'org_right': '示例大学 · 先进材料实验室',
        }
        if logo_right and cid == 'engineering-logo':
            opts['logo_right'] = str(logo_right)
        left_w = bw * 0.48
        block_y = by + 2.15
        block_h = bh - 2.30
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
                    'color': '#002060',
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
                            'text': f'正文安全区 y = {by:.2f} in 起排（高 {bh:.2f} in），左下角同步展示第 {idx} 种无框非 AI 列表排法。',
                            'bold': True,
                            'emphasis': [f'y = {by:.2f} in', f'第 {idx} 种无框非 AI 列表排法'],
                            'emphasis_color': '#C00000',
                        },
                    ],
                },
                *_demo_left_block(idx, bx, block_y, left_w, block_h),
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


def main():
    parser = argparse.ArgumentParser(description='Total-pipe non-AI header/footer chrome preset library')
    sub = parser.add_subparsers(dest='cmd', required=True)
    sub.add_parser('list')
    sub.add_parser('blocks')
    p_search = sub.add_parser('search')
    p_search.add_argument('query')
    p_search.add_argument('--limit', type=int, default=6)
    p_show = sub.add_parser('show')
    p_show.add_argument('preset_id')
    p_showc = sub.add_parser('showcase')
    p_showc.add_argument('--out', required=True)
    p_showc.add_argument('--logo', default=None)
    args = parser.parse_args()

    if args.cmd == 'list':
        print(json.dumps(CHROME_CATALOG, ensure_ascii=False, indent=2))
    elif args.cmd == 'blocks':
        print(json.dumps(LIST_BLOCK_CATALOG, ensure_ascii=False, indent=2))
    elif args.cmd == 'search':
        print(json.dumps(search_chrome(args.query, args.limit), ensure_ascii=False, indent=2))
    elif args.cmd == 'show':
        if args.preset_id not in CHROME_BY_ID:
            raise SystemExit(f'Unknown chrome preset: {args.preset_id}')
        print(json.dumps(CHROME_BY_ID[args.preset_id], ensure_ascii=False, indent=2))
    elif args.cmd == 'showcase':
        out_dir = Path(args.out).resolve()
        out_dir.mkdir(parents=True, exist_ok=True)
        spec_path = out_dir / 'chrome_showcase.page_scene.json'
        pptx_path = out_dir / 'chrome_showcase.pptx'
        spec = build_showcase_spec(logo_right=args.logo)
        spec_path.write_text(json.dumps(spec, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        from .page_scene import Renderer
        renderer = Renderer(spec, spec_path)
        for i, pg in enumerate(spec['pages'], 1):
            renderer.render_page(pg, i, len(spec['pages']))
        renderer.save(pptx_path)
        print(json.dumps({'spec': str(spec_path), 'pptx': str(pptx_path), 'presets': [p['id'] for p in CHROME_CATALOG]}, ensure_ascii=False))


if __name__ == '__main__':
    main()
