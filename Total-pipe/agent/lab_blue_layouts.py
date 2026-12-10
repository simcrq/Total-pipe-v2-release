"""Authentic Chinese engineering-lab PageScene layout builders.

Distilled from real graduate lab-meeting / defense decks:
- Clean white canvas, deep engineering blue (#2F5597) structural rules & headers
- Zero top light-blue/gray AI summary strips under the slide title
- Bottom white-fill dashed-border conclusion boxes ("上证下结")
- Inline red (#D92121) keyword emphasis inside 18-20 pt body text
- KaiTi (楷体) figure & column captions
"""

BLUE = '#2F5597'
DARK_BLUE = '#124278'
RED = '#D92121'
INK = '#1A2433'
GRAY_FILL = '#F2F4F7'
MUTED_HEADER = '#E6E5E5'
MUTED_BORDER = '#BFBFBF'
WHITE = '#FFFFFF'
ROW_PALETTE = ('#F8CECC', '#B4C7E7', '#FFE699', '#C5E0B4')


def _norm_items(items):
    out = []
    for it in (items or []):
        if isinstance(it, str):
            out.append({'text': it})
        elif isinstance(it, dict):
            out.append(dict(it))
    return out


def _dashed_box(x, y, w, h, text, *, size=18.0, emphasis=None, color=INK, border=BLUE, align='center'):
    objs = [
        {
            'type': 'shape',
            'shape': 'rect',
            'box': [round(x, 3), round(y, 3), round(w, 3), round(h, 3)],
            'fill': WHITE,
            'stroke': border,
            'stroke_width': 1.6,
            'dash': True,
        }
    ]
    if text:
        t_obj = {
            'type': 'text',
            'box': [round(x + 0.16, 3), round(y + 0.06, 3), round(w - 0.32, 3), round(h - 0.12, 3)],
            'text': text,
            'size': size,
            'color': color,
            'align': align,
            'valign': 'middle',
            'line_spacing': 1.25,
        }
        if emphasis:
            t_obj['emphasis'] = list(emphasis)
            t_obj['emphasis_color'] = RED
        objs.append(t_obj)
    return objs


def _figure_slot(x, y, w, h, fig, *, caption_font='楷体'):
    objs = []
    fig = fig or {}
    path = fig.get('path') or (fig.get('image') or {}).get('path')
    caption = fig.get('caption') or ''
    cap_h = 0.30 if caption else 0.0
    img_h = max(0.50, h - cap_h)
    if path:
        objs.append({
            'type': 'image',
            'box': [round(x, 3), round(y, 3), round(w, 3), round(img_h, 3)],
            'path': path,
            'fit': fig.get('fit', 'contain'),
        })
    else:
        objs.append({
            'type': 'shape',
            'shape': 'rect',
            'box': [round(x, 3), round(y, 3), round(w, 3), round(img_h, 3)],
            'fill': '#F8FAFC',
            'stroke': MUTED_BORDER,
            'stroke_width': 1.0,
            'dash': True,
            'text': fig.get('placeholder') or caption or '图示区',
            'size': 15.0,
            'color': '#64748B',
            'align': 'center',
            'valign': 'middle',
        })
    if caption:
        objs.append({
            'type': 'text',
            'role': 'caption',
            'box': [round(x, 3), round(y + img_h + 0.02, 3), round(w, 3), round(cap_h, 3)],
            'text': caption,
            'size': 14.5,
            'color': INK,
            'align': 'center',
            'valign': 'middle',
        })
    return objs


def layered_arch_paired_figs(box, sections, figures=None, font='Microsoft YaHei', *,
                             conclusion='', conclusion_emphasis=None, **opts):
    """Left stacked layers (blue tag + soft gray text strip) aligned with right figures + bottom dashed conclusion."""
    bx, by, w, h = (float(v) for v in box)
    layers = list(sections or [])
    if not layers:
        layers = [
            {'tag': '制导层', 'text': '根据当前位置与目标轴线生成期望进场方向', 'emphasis': ['期望进场方向']},
            {'tag': '策略层', 'text': '远场预偏抵抗干扰，接近终端平滑回正', 'emphasis': ['预偏', '终端回正']},
            {'tag': '执行层', 'text': '底层闭环平滑跟踪并按接触力判定安全捕获', 'emphasis': ['接触力']},
        ]
    figs = list(figures or [])
    concl_h = 0.62 if conclusion else 0.0
    concl_gap = 0.20 if conclusion else 0.0
    body_h = h - concl_h - concl_gap

    left_w = w * float(opts.get('left_fraction', 0.50))
    gap_x = 0.34
    right_x = bx + left_w + gap_x
    right_w = w - left_w - gap_x

    n = len(layers)
    row_gap = 0.18
    row_h = (body_h - row_gap * max(0, n - 1)) / max(1, n)
    tag_h = min(0.40, row_h * 0.28)
    objs = []

    for i, layer in enumerate(layers):
        ry = by + i * (row_h + row_gap)
        tag = layer.get('tag') or layer.get('title') or f'层级 {i + 1}'
        tag_w = min(left_w * 0.48, max(1.45, len(tag) * 0.24 + 0.46))
        objs.append({
            'type': 'shape',
            'shape': 'rect',
            'box': [round(bx, 3), round(ry, 3), round(tag_w, 3), round(tag_h, 3)],
            'fill': layer.get('color') or BLUE,
            'text': tag,
            'size': 17.0,
            'bold': True,
            'color': WHITE,
            'align': 'center',
            'valign': 'middle',
        })
        strip_y = ry + tag_h + 0.04
        strip_h = max(0.60, row_h - tag_h - 0.06)
        objs.append({
            'type': 'shape',
            'shape': 'rect',
            'box': [round(bx, 3), round(strip_y, 3), round(left_w, 3), round(strip_h, 3)],
            'fill': GRAY_FILL,
        })
        t_obj = {
            'type': 'text',
            'box': [round(bx + 0.14, 3), round(strip_y + 0.06, 3), round(left_w - 0.28, 3), round(strip_h - 0.12, 3)],
            'text': layer.get('text') or '',
            'size': float(opts.get('body_size', 17.5)),
            'color': INK,
            'valign': 'middle',
            'line_spacing': 1.32,
        }
        if layer.get('emphasis'):
            t_obj['emphasis'] = list(layer['emphasis'])
            t_obj['emphasis_color'] = RED
        objs.append(t_obj)

        fig = layer.get('figure') or (figs[i] if i < len(figs) else None)
        if fig is not None:
            objs.extend(_figure_slot(right_x, ry, right_w, row_h, fig))

    if conclusion:
        cw = min(w * 0.78, max(6.8, len(conclusion) * 0.26 + 0.9))
        cx = bx + (w - cw) / 2.0
        cy = by + body_h + concl_gap
        objs.extend(_dashed_box(cx, cy, cw, concl_h, conclusion, size=18.0, emphasis=conclusion_emphasis))
    return objs


def ablation_flow_matrix(box, steps, columns, font='Microsoft YaHei', *,
                         conclusion='', conclusion_emphasis=None, **opts):
    """Left dashed vertical flow + right 3 color-coded comparison columns + bottom dashed conclusion."""
    bx, by, w, h = (float(v) for v in box)
    flow_steps = list(steps or ['输入 / 约束', '核心方法', '参数调控', '反馈优化', '性能判定'])
    cols = list(columns or [])
    if not cols:
        cols = [
            {'title': '基线策略', 'rows': ['策略 A1', '策略 A2', '策略 A3']},
            {'title': '改进策略', 'rows': ['策略 B1', '策略 B2', '策略 B3']},
            {'title': '经验总结', 'rows': ['结论 1', '结论 2', '结论 3']},
        ]
    n_cols = len(cols)
    n_rows = max((len(c.get('rows') or []) for c in cols), default=3)

    left_w = w * float(opts.get('flow_fraction', 0.22))
    gap_lr = 0.34
    right_x = bx + left_w + gap_lr
    right_w = w - left_w - gap_lr

    # Left vertical flow in dashed blue box
    flow_cap = opts.get('flow_caption') or ''
    flow_cap_h = 0.34 if flow_cap else 0.0
    flow_h = h - flow_cap_h - 0.06
    objs = [{
        'type': 'shape',
        'shape': 'rect',
        'box': [round(bx, 3), round(by, 3), round(left_w, 3), round(flow_h, 3)],
        'fill': WHITE,
        'stroke': BLUE,
        'stroke_width': 1.5,
        'dash': True,
    }]
    step_n = len(flow_steps)
    inner_top = by + 0.16
    inner_h = flow_h - 0.32
    step_slot = inner_h / max(1, step_n)
    step_box_h = min(0.46, step_slot * 0.64)
    for si, st in enumerate(flow_steps):
        sy = inner_top + si * step_slot + (step_slot - step_box_h) / 2.0
        objs.append({
            'type': 'text',
            'box': [round(bx + 0.10, 3), round(sy, 3), round(left_w - 0.20, 3), round(step_box_h, 3)],
            'text': st if isinstance(st, str) else st.get('text', ''),
            'size': 16.0,
            'bold': True,
            'color': INK,
            'align': 'center',
            'valign': 'middle',
        })
        if si < step_n - 1:
            ay1 = sy + step_box_h + 0.02
            ay2 = inner_top + (si + 1) * step_slot + (step_slot - step_box_h) / 2.0 - 0.02
            if ay2 > ay1 + 0.06:
                objs.append({
                    'type': 'line',
                    'points': [round(bx + left_w / 2.0, 3), round(ay1, 3), round(bx + left_w / 2.0, 3), round(ay2, 3)],
                    'stroke': INK,
                    'stroke_width': 1.4,
                    'arrow_end': True,
                })
    if flow_cap:
        objs.append({
            'type': 'text',
            'role': 'caption',
            'box': [round(bx, 3), round(by + flow_h + 0.04, 3), round(left_w, 3), round(flow_cap_h, 3)],
            'text': flow_cap,
            'size': 14.5,
            'color': INK,
            'align': 'center',
            'valign': 'middle',
        })

    # Right 3 columns + bottom dashed conclusion
    concl_h = 1.08 if conclusion else 0.0
    concl_gap = 0.22 if conclusion else 0.0
    col_cap_h = 0.34
    matrix_h = h - concl_h - concl_gap - col_cap_h - 0.06

    arrow_gap = 0.44
    col_w = (right_w - arrow_gap * max(0, n_cols - 1)) / max(1, n_cols)
    row_pad_y = 0.16
    row_gap = 0.14
    cell_h = (matrix_h - 2 * row_pad_y - row_gap * max(0, n_rows - 1)) / max(1, n_rows)

    for ci, col in enumerate(cols):
        cx = right_x + ci * (col_w + arrow_gap)
        objs.append({
            'type': 'shape',
            'shape': 'rect',
            'box': [round(cx, 3), round(by, 3), round(col_w, 3), round(matrix_h, 3)],
            'fill': WHITE,
            'stroke': MUTED_BORDER,
            'stroke_width': 1.6,
        })
        c_rows = col.get('rows') or []
        for ri in range(n_rows):
            ry = by + row_pad_y + ri * (cell_h + row_gap)
            txt = c_rows[ri] if ri < len(c_rows) else ''
            fill = ROW_PALETTE[ri % len(ROW_PALETTE)]
            objs.append({
                'type': 'shape',
                'shape': 'rect',
                'box': [round(cx + 0.10, 3), round(ry, 3), round(col_w - 0.20, 3), round(cell_h, 3)],
                'fill': fill,
                'stroke': '#94A3B8',
                'stroke_width': 0.8,
                'text': txt,
                'size': 16.0,
                'color': INK,
                'align': 'center',
                'valign': 'middle',
                'line_spacing': 1.18,
            })
        objs.append({
            'type': 'text',
            'role': 'caption',
            'box': [round(cx, 3), round(by + matrix_h + 0.04, 3), round(col_w, 3), round(col_cap_h, 3)],
            'text': col.get('title') or '',
            'size': 15.0,
            'color': INK,
            'align': 'center',
            'valign': 'middle',
        })
        if ci < n_cols - 1:
            ax = cx + col_w + 0.06
            ay = by + matrix_h / 2.0 - 0.16
            objs.append({
                'type': 'shape',
                'shape': 'arrow',
                'box': [round(ax, 3), round(ay, 3), round(arrow_gap - 0.12, 3), 0.32],
                'fill': '#3B6EC2',
                'stroke': DARK_BLUE,
                'stroke_width': 0.8,
            })

    # Optional red pointer arrows from left flow to first column rows
    for src_idx, dst_row in (opts.get('step_links') or []):
        if 0 <= src_idx < step_n and 0 <= dst_row < n_rows:
            sy = inner_top + src_idx * step_slot + step_slot / 2.0
            ry = by + row_pad_y + dst_row * (cell_h + row_gap) + cell_h / 2.0
            objs.append({
                'type': 'line',
                'points': [round(bx + left_w - 0.08, 3), round(sy, 3), round(right_x + 0.04, 3), round(ry, 3)],
                'stroke': RED,
                'stroke_width': 2.0,
                'arrow_end': True,
            })

    if conclusion:
        cy = by + matrix_h + col_cap_h + 0.06 + concl_gap
        objs.extend(_dashed_box(right_x, cy, right_w, concl_h, conclusion,
                                size=17.5, emphasis=conclusion_emphasis, align='left'))
    return objs


def asymmetric_shift_compare(box, left_col, right_col, font='Microsoft YaHei', *,
                             conclusion='', conclusion_emphasis=None, **opts):
    """Left muted-gray old focus vs right dominant deep-blue new focus + bottom dual dashed boxes."""
    bx, by, w, h = (float(v) for v in box)
    lc = left_col or {}
    rc = right_col or {}
    bottom_right_items = _norm_items(opts.get('bottom_right_items') or rc.get('benefits') or [])
    has_bottom = bool(conclusion or bottom_right_items)
    bot_h = 1.24 if has_bottom else 0.0
    bot_gap = 0.22 if has_bottom else 0.0
    top_h = h - bot_h - bot_gap

    left_w = w * float(opts.get('left_fraction', 0.37))
    gap_x = 0.32
    right_x = bx + left_w + gap_x
    right_w = w - left_w - gap_x
    hdr_h = 0.78

    objs = []
    # Left muted panel (old focus)
    objs.extend([
        {
            'type': 'shape',
            'shape': 'rect',
            'box': [round(bx, 3), round(by, 3), round(left_w, 3), round(hdr_h, 3)],
            'fill': MUTED_HEADER,
            'text': lc.get('title') or '原有研究重点',
            'size': 18.0,
            'bold': True,
            'color': DARK_BLUE,
            'align': 'center',
            'valign': 'middle',
            'line_spacing': 1.15,
        },
        {
            'type': 'shape',
            'shape': 'rect',
            'box': [round(bx, 3), round(by + hdr_h, 3), round(left_w, 3), round(top_h - hdr_h, 3)],
            'fill': WHITE,
            'stroke': MUTED_HEADER,
            'stroke_width': 1.4,
        },
    ])
    l_items = _norm_items(lc.get('items') or [])
    l_list_h = min(1.50, max(0.85, len(l_items) * 0.44)) if l_items else 0.0
    l_fig_h = top_h - hdr_h - l_list_h - 0.10
    if lc.get('figure') is not None and l_fig_h > 0.60:
        objs.extend(_figure_slot(bx + 0.08, by + hdr_h + 0.06, left_w - 0.16, l_fig_h, lc['figure']))
    if l_items:
        ly = by + top_h - l_list_h
        objs.append({
            'type': 'shape',
            'shape': 'rect',
            'box': [round(bx, 3), round(ly, 3), round(left_w, 3), round(l_list_h, 3)],
            'fill': MUTED_HEADER,
        })
        objs.append({
            'type': 'list',
            'box': [round(bx + 0.14, 3), round(ly + 0.08, 3), round(left_w - 0.28, 3), round(l_list_h - 0.14, 3)],
            'size': 16.0,
            'bold': True,
            'color': DARK_BLUE,
            'bullet_style': 'dot',
            'bullet_color': DARK_BLUE,
            'space_after': 6,
            'items': l_items,
        })

    # Right dominant panel (new focus)
    objs.extend([
        {
            'type': 'shape',
            'shape': 'rect',
            'box': [round(right_x, 3), round(by, 3), round(right_w, 3), round(hdr_h, 3)],
            'fill': BLUE,
            'text': rc.get('title') or '修订后研究重点',
            'size': 19.0,
            'bold': True,
            'color': WHITE,
            'align': 'center',
            'valign': 'middle',
            'line_spacing': 1.15,
        },
        {
            'type': 'shape',
            'shape': 'rect',
            'box': [round(right_x, 3), round(by + hdr_h, 3), round(right_w, 3), round(top_h - hdr_h, 3)],
            'fill': WHITE,
            'stroke': BLUE,
            'stroke_width': 1.6,
        },
    ])
    if rc.get('figure') is not None:
        objs.extend(_figure_slot(right_x + 0.10, by + hdr_h + 0.08, right_w - 0.20, top_h - hdr_h - 0.16, rc['figure']))
    elif rc.get('items'):
        objs.append({
            'type': 'list',
            'box': [round(right_x + 0.24, 3), round(by + hdr_h + 0.20, 3), round(right_w - 0.48, 3), round(top_h - hdr_h - 0.36, 3)],
            'size': 17.5,
            'color': INK,
            'bullet_style': 'square_sm',
            'bullet_color': BLUE,
            'space_after': 10,
            'items': _norm_items(rc['items']),
        })

    # Bottom dual dashed boxes
    if has_bottom:
        by_bot = by + top_h + bot_gap
        if bottom_right_items:
            bl_w = w * 0.68
            br_w = w - bl_w - 0.26
            objs.extend(_dashed_box(bx, by_bot, bl_w, bot_h, conclusion,
                                    size=17.0, emphasis=conclusion_emphasis, align='left'))
            objs.append({
                'type': 'shape',
                'shape': 'rect',
                'box': [round(bx + bl_w + 0.26, 3), round(by_bot, 3), round(br_w, 3), round(bot_h, 3)],
                'fill': WHITE,
                'stroke': BLUE,
                'stroke_width': 1.6,
                'dash': True,
            })
            objs.append({
                'type': 'list',
                'box': [round(bx + bl_w + 0.40, 3), round(by_bot + 0.10, 3), round(br_w - 0.26, 3), round(bot_h - 0.18, 3)],
                'size': 16.5,
                'color': INK,
                'bullet_style': 'dot',
                'bullet_color': BLUE,
                'space_after': 4,
                'items': bottom_right_items,
            })
        else:
            objs.extend(_dashed_box(bx, by_bot, w, bot_h, conclusion,
                                    size=17.5, emphasis=conclusion_emphasis, align='left'))
    return objs
