"""Academic defense layouts with measured native PageScene objects."""

from .photo_layouts import (
    BLUE, GAP, INK, LINE, RED, _bar, _caption, _figure_bounds, _font, _height, _line, _lines,
    _list, _put, _room, _shape, _slot, _stack, _stack_height, _text,
)

WHITE = '#FFFFFF'


def _band(objects, box, family, text, *, fill=BLUE, color=WHITE):
    x, y, w = box
    obj = _text(text, w - 0.18, family, color=color, bold=True, align='center')
    return _bar(objects, x, y, w, obj, fill, badge=False) + 0.12 if obj else 0


def _figure_row(objects, box, figures, family):
    x, y, w, h = box
    if not 1 <= len(figures) <= 4:
        raise ValueError('Supply one to four figures in a row')
    cw = (w - (len(figures) - 1) * GAP) / len(figures)
    caps = [_caption(fig, cw, family) for fig in figures]
    caption_space = max(map(_stack_height, caps))
    ih = h - (caption_space + 0.06 if caption_space else 0)
    slots = [(x + i * (cw + GAP), y, cw, ih) for i in range(len(figures))]
    visible = [_figure_bounds(slot, fig) for slot, fig in zip(slots, figures)]
    caption_y = max(fy + fh for _, fy, _, fh in visible) + 0.06
    for slot, fig, stack in zip(slots, figures, caps):
        _slot(objects, *slot, {'placeholder_fill': WHITE, **(fig or {})})
        _stack(objects, stack, slot[0], caption_y)


def phase_method_matrix(box, phases, columns, family, *, lead='', conclusion='', focus_column=None):
    x, y, w, h = box
    if len(phases or ()) != 3 or not 2 <= len(columns or ()) <= 4:
        raise ValueError('Use three phase labels and two to four routes')
    if focus_column is not None and not 0 <= focus_column < len(columns):
        raise ValueError('Focus column is zero-based')
    objects = []
    top = _band(objects, (x, y, w), family, lead, fill='#F2F6FB', color=INK)
    end = _text(conclusion, w, family, bold=True, color=RED, align='center')
    bottom = _height(end) + (0.12 if end else 0)
    axis_w, gap = 1.24, 0.16
    cw = (w - axis_w - gap * len(columns)) / len(columns)
    titles = [_text(col['title'], cw - 0.24, family, bold=True, color=BLUE, align='center')
              for col in columns]
    subt = [_text(col.get('method'), cw - 0.24, family, size=16, bold=True, color=BLUE, align='center')
            for col in columns]
    lists = [_list(col.get('items'), cw - 0.28, family, style=col.get('bullet_style', 'square_sm'))
             for col in columns]
    row1 = max(0.52, max(map(_height, titles)) + 0.20)
    row2 = max(map(_height, subt)) + max(map(_height, lists)) + 0.23
    first_y = y + top + 0.08
    second_y = first_y + row1 + 0.54
    figure_y = second_y + row2 + 0.20
    fh = y + h - bottom - figure_y - 0.08
    marks = [first_y + row1 / 2, second_y + row2 / 2, figure_y + fh / 2]
    axis_x = x + 0.55
    objects.append(_line(axis_x, marks[0], axis_x, marks[-1], stroke='#A3B3C5'))
    for i, (mark, phase) in enumerate(zip(marks, phases)):
        fill = RED if i == 2 else BLUE
        obj = _text(phase, 0.76, family, size=15, role='label', bold=True, color=WHITE, align='center')
        diameter = max(0.86, _height(obj) + 0.23)
        _room(axis_w, diameter, 'Phase marker does not fit the axis')
        objects.append(_shape([axis_x - diameter / 2, mark - diameter / 2, diameter, diameter],
                              fill=fill, kind='oval'))
        _put(objects, obj, axis_x - 0.38, mark - _height(obj) / 2)
        objects.append(_line(x + 1.02, mark, x + axis_w + 0.09, mark, stroke=fill, arrow=True))

    for index, (col, title, method, read) in enumerate(zip(columns, titles, subt, lists)):
        px = x + axis_w + gap + index * (cw + gap)
        if focus_column == index:
            objects.append(_shape([px - 0.055, first_y - 0.075, cw + 0.11,
                                   figure_y + fh - first_y + 0.15], stroke=RED, dash=True))
        objects.append(_shape([px, first_y, cw, row1], fill='#F3F6FA', stroke='#CBD7E3'))
        _put(objects, title, px + 0.12, first_y + (row1 - _height(title)) / 2)
        relation = _text(col.get('transition'), cw * 0.65, family, size=14, role='label',
                         align='center', color=BLUE)
        cx = px + cw / 2
        objects.append(_line(cx, first_y + row1 + 0.03, cx, second_y - 0.06, stroke=BLUE, arrow=True))
        if relation:
            _put(objects, relation, px + cw * 0.32, first_y + row1 + 0.08)
        objects.append(_shape([px, second_y, cw, row2], stroke='#CBD7E3'))
        if method:
            objects.append(_shape([px, second_y, cw, _height(method) + 0.12], fill='#EAF1F8'))
        _put(objects, method, px + 0.12, second_y + 0.06)
        _put(objects, read, px + 0.14, second_y + _height(method) + 0.15)
        _figure_row(objects, (px, figure_y, cw, fh), col.get('figures') or [col.get('figure')], family)
    _put(objects, end, x, y + h - _height(end))
    return objects


def _panel_port(rect, side, fraction):
    x, y, w, h = rect
    if not 0 <= fraction <= 1:
        raise ValueError('Panel port fraction must be between zero and one')
    return {
        'left': (x, y + h * fraction), 'right': (x + w, y + h * fraction),
        'top': (x + w * fraction, y), 'bottom': (x + w * fraction, y + h),
    }[side]


def linked_feedback_panels(box, panels, links, family, *, lead=''):
    x, y, w, h = box
    if not 2 <= len(panels or ()) <= 8 or not links:
        raise ValueError('Provide two to eight panels and their explicit links')
    objects = []
    top = _band(objects, (x, y, w), family, lead, fill='#F0F5FA', color=RED)
    y, h = y + top, h - top
    areas = {}
    panel_objects = []
    for panel in panels:
        pid = panel['id']
        if pid in areas:
            raise ValueError('Panel IDs must be unique')
        rx, ry, rw, rh = panel['area']
        if min(rx, ry) < 0 or min(rw, rh) <= 0 or max(rx + rw, ry + rh) > 1.000001:
            raise ValueError('Panel area must be inside the available body')
        px, py, pw, ph = areas[pid] = (x + rx * w, y + ry * h, rw * w, rh * h)
        panel_objects.append(_shape([px, py, pw, ph], stroke=panel.get('stroke', '#CBD7E3')))
        bar = _band(panel_objects, (px, py, pw), family, panel.get('title'), fill=panel.get('color', BLUE))
        pad = 0.10
        figures = panel.get('figures')
        steps = panel.get('steps') or []
        cursor = py + bar + (0.04 if bar else pad)
        read = _list(panel.get('items'), pw - 2 * pad, family, style=panel.get('bullet_style', 'arrow'))
        if figures:
            ih = py + ph - cursor - _height(read) - (0.14 if read else 0.07)
            _figure_row(panel_objects, (px + pad, cursor, pw - 2 * pad, ih), figures, family)
            cursor += ih + 0.07
        if steps:
            blocks = [_text(step, pw - 0.42, family, size=16, align='center') for step in steps]
            if any(not obj for obj in blocks):
                raise ValueError('Panel steps cannot be empty')
            step_heights = [_height(obj) + 0.20 for obj in blocks]
            step_gap = min(0.23, (py + ph - cursor - sum(step_heights) - _height(read) - 0.13)
                           / max(1, len(steps) - 1))
            if len(steps) > 1:
                _room(step_gap, 0.08, 'Feedback steps do not fit')
            for i, (obj, sh) in enumerate(zip(blocks, step_heights)):
                panel_objects.append(_shape([px + pad, cursor, pw - 2 * pad, sh],
                                            stroke=LINE, dash=True))
                _put(panel_objects, obj, px + 0.21, cursor + 0.10)
                cursor += sh
                if i + 1 < len(steps):
                    panel_objects.append(_line(px + pw / 2, cursor, px + pw / 2, cursor + step_gap,
                                               stroke=panel.get('color', RED), arrow=True))
                    cursor += step_gap
            cursor += 0.08 if read else 0
        _room(py + ph - cursor, _height(read), 'Feedback panel text does not fit')
        _put(panel_objects, read, px + pad, cursor)
    for link in links:
        source, source_side, start = link['from']
        target, target_side, stop = link['to']
        vertices = [_panel_port(areas[source], source_side, start)]
        vertices.extend((x + vx * w, y + vy * h) for vx, vy in link.get('via', ()))
        vertices.append(_panel_port(areas[target], target_side, stop))
        color = link.get('color', BLUE)
        segments = [(a, b) for a, b in zip(vertices, vertices[1:]) if a != b]
        for i, (a, b) in enumerate(segments):
            objects.append(_line(*a, *b, stroke=color, dash=link.get('dash', False),
                                 arrow=i == len(segments) - 1 and link.get('arrow', True)))
        if link.get('label'):
            lx, ly, lw = link['label_at']
            label = _text(link['label'], lw * w, family, size=14.5, role='label', color=color, bold=True)
            _put(objects, label, x + lx * w, y + ly * h)
    return panel_objects + objects


def evidence_composition(box, columns, family, *, lead='', conclusion='', mode='equation', operators=None):
    if not 2 <= len(columns or ()) <= 4 or mode not in ('equation', 'validation'):
        raise ValueError('Use two to four components and an equation or validation mode')
    x, y, w, h = box
    objects = []
    top = _band(objects, (x, y, w), family, lead, fill='#F0F5FA', color=BLUE)
    bottom_text = _text(conclusion, w - 0.18, family, bold=True, color=WHITE, align='center')
    bottom = _height(bottom_text) + 0.22 if bottom_text else 0
    operators = operators if operators is not None else ['+'] * (len(columns) - 2) + ['=']
    if len(operators) != len(columns) - 1:
        raise ValueError('Supply one operator between each pair')
    chart_w = w * 0.65 if mode == 'validation' else w
    bridge = 0.47
    cw = (chart_w - bridge * (len(columns) - 1)) / len(columns)
    judgment = [_text(c.get('title'), cw - 0.26, family, bold=True, color=RED, align='center')
                for c in columns]
    reasons = [_text(c.get('text'), cw - 0.26, family, align='center') for c in columns]
    jh = max(map(_height, judgment)) + 0.18
    rh = max(map(_height, reasons)) + 0.22
    ih = h - top - bottom - jh - rh - 0.35
    _room(ih, 1.10, 'Evidence composition needs more vertical space')
    py = y + top + 0.10
    objects.append(_shape([x, py - 0.07, chart_w, ih + 0.14], stroke='#CBD7E3'))
    for i, (col, title, reason) in enumerate(zip(columns, judgment, reasons)):
        px = x + i * (cw + bridge)
        _figure_row(objects, (px + 0.06, py, cw - 0.12, ih), [col.get('figure')], family)
        ty = py + ih + 0.15
        objects.append(_shape([px, ty, cw, jh], fill='#F4F7FA', stroke='#CAD5E1', kind='rounded'))
        _put(objects, title, px + 0.13, ty + (jh - _height(title)) / 2)
        ty += jh + 0.08
        objects.append(_shape([px, ty, cw, rh], stroke=LINE, dash=True))
        _put(objects, reason, px + 0.13, ty + (rh - _height(reason)) / 2)
        if i < len(operators):
            operator = _text(operators[i], bridge, family, size=27, role='label', color=BLUE, bold=True,
                             align='center')
            _put(objects, operator, px + cw, py + (ih - _height(operator)) / 2)
    if mode == 'validation':
        checks = [c['result'] for c in columns if c.get('result')]
        if not checks:
            raise ValueError('Validation mode requires at least one result')
        vx, vw = x + chart_w + 0.18, w - chart_w - 0.18
        stride = (h - top - bottom - 0.10) / len(checks)
        for i, check in enumerate(checks):
            vy = py + i * stride
            tag = _text(check['title'], vw - 0.18, family, size=16, bold=True, color=WHITE, align='center')
            used = _bar(objects, vx, vy, vw, tag, RED if i else BLUE)
            read = _text(check.get('text'), vw * 0.42, family, size=16)
            _put(objects, read, vx, vy + used + 0.12)
            _room(stride - used - 0.12, _height(read), 'Validation result does not fit')
            _figure_row(objects, (vx + vw * 0.47, vy + used + 0.08, vw * 0.53,
                                  stride - used - 0.19), [check.get('figure')], family)
    if bottom_text:
        _bar(objects, x, y + h - bottom + 0.08, w, bottom_text, BLUE, badge=False)
    return objects


def decision_tables(box, tables, pairs, family, *, lead='', conclusion=''):
    if not 1 <= len(tables or ()) <= 3:
        raise ValueError('Use one to three independent decision tables')
    x, y, w, h = box
    objects = []
    top = _band(objects, (x, y, w), family, lead, fill='#F0F5FA', color=INK)
    bottom = _text(conclusion, w - 0.64, family, bold=True, color=WHITE, align='center')
    bottom_h = _height(bottom) + 0.26 if bottom else 0
    if len(pairs or ()) > 5:
        raise ValueError('Use up to five aligned difficulty/action pairs')
    pair_w = (w - 1.50 - GAP * len(pairs or ())) / max(1, len(pairs or ()))
    pair_rows = [[_text(pair[k], pair_w - 0.18, family, size=16, align='center')
                  for pair in pairs] for k in ('difficulty', 'action')] if pairs else []
    pair_heights = [max(0.60, max(map(_height, row)) + 0.18) for row in pair_rows]
    pair_h = sum(pair_heights) + (0.32 if pairs else 0)
    table_y = y + top + 0.12
    available = y + h - bottom_h - pair_h - table_y - 0.10
    cw = (w - 0.21 * (len(tables) - 1)) / len(tables)
    heading = [_text(table.get('title'), cw - 0.40, family, size=17.5, bold=True, color=WHITE, align='center')
               for table in tables]
    hh = max(map(_height, heading)) + 0.18 if any(heading) else 0
    tables_end = table_y
    for i, (table, label) in enumerate(zip(tables, heading)):
        px = x + i * (cw + 0.21)
        if label:
            objects.append(_shape([px + 0.14, table_y, cw - 0.28, hh], fill=BLUE, kind='trapezoid'))
            _put(objects, label, px + 0.20, table_y + (hh - _height(label)) / 2)
        rows = table['rows']
        weights = table.get('col_widths', [1] * len(rows[0]))
        if len(rows) < 2 or len(weights) < 2 or min(weights) <= 0 or any(len(row) != len(weights) for row in rows):
            raise ValueError('Decision table rows must match at least two positive column weights')
        widths = [cw * weight / sum(weights) for weight in weights]
        height = []
        for ri, row in enumerate(rows):
            values = [_lines(value, width - 0.16, 16, family, not ri or ri in table.get('accent_rows', ()))[1]
                      for value, width in zip(row, widths)]
            height.append(max(values) / 72 + 0.13)
        intro = _text(table.get('intro'), cw - 0.26, family, size=16, align='center')
        intro_h = _height(intro) + 0.18 if intro else 0
        extra = available - hh - intro_h - sum(height) - 0.03
        _room(extra, 0, 'Decision table needs more space for its measured rows')
        padding = min(0.10, extra / len(rows))
        height = [value + padding for value in height]
        if intro:
            iy = table_y + hh + 0.04
            objects.append(_shape([px, iy, cw, intro_h - 0.04], fill='#F0F5FA'))
            _put(objects, intro, px + 0.13, iy + 0.06)
        ty = table_y + hh + intro_h + 0.03
        tables_end = max(tables_end, ty + sum(height))
        cell_colors = dict(table.get('cell_colors', {}))
        if table.get('severity'):
            for ri, row in enumerate(rows[1:], 1):
                color = {'高': RED, '中': '#A45312', '低': '#176047'}.get(row[-1])
                if color:
                    cell_colors[f'{ri},{len(row) - 1}'] = color
        native = {'type': 'table', 'box': [px, ty, cw, sum(height)], 'rows': rows, 'col_widths': weights,
                  'font_size': 16, 'row_heights': height, 'header_fill': table.get('header_fill', BLUE),
                  'accent_rows': table.get('accent_rows', []), 'cell_colors': cell_colors,
                  'group_rows': table.get('group_rows', [])}
        objects.append(native)
        if table.get('outline_rows'):
            for ri in table['outline_rows']:
                objects.append(_shape([px, ty + sum(height[:ri]), cw, height[ri]], stroke=RED, kind='rounded'))
    if pairs:
        py = min(tables_end + 0.22, y + h - bottom_h - pair_h + 0.13)
        for index, (row, row_h, title) in enumerate(zip(pair_rows, pair_heights, ('主要难点', '研究举措'))):
            for ci, item in enumerate(row):
                px = x + 1.50 + GAP + ci * (pair_w + GAP)
                objects.append(_shape([px, py, pair_w, row_h], fill='#EEF4FA', stroke='#C9D8E6', kind='rounded'))
                _put(objects, item, px + 0.09, py + (row_h - _height(item)) / 2)
            sign = _text(title, 1.32, family, size=16, bold=True, color=WHITE, align='center')
            objects.append(_shape([x, py, 1.50, row_h], fill=BLUE, kind='rounded'))
            _put(objects, sign, x + 0.09, py + (row_h - _height(sign)) / 2)
            if not index:
                objects.append(_line(x + 0.75, py + row_h + 0.01, x + 0.75, py + row_h + 0.16,
                                     stroke=BLUE, arrow=True))
            py += row_h + 0.19
    if bottom:
        content_end = py - 0.19 if pairs else tables_end
        by, bh = min(content_end + 0.20, y + h - bottom_h + 0.05), bottom_h - 0.06
        objects.append({'type': 'path', 'box': [x, by, w, bh], 'view_box': [0, 0, 1, 1],
                        'd': 'M 0 0 L 0.978 0 L 1 0.5 L 0.978 1 L 0 1 Z',
                        'fill': BLUE, 'stroke': 'none'})
        _put(objects, bottom, x + 0.20, by + (bh - _height(bottom)) / 2)
    return objects



def arranged_evidence(box, columns, family, *, conclusion='', weights=None, header_style='bar',
                      riding_shape='trapezoid', order='default'):
    if not 2 <= len(columns or ()) <= 4 or header_style not in ('bar', 'riding'):
        raise ValueError('Use two to four columns and bar or riding headers')
    if riding_shape not in ('trapezoid', 'pill', 'slanted'):
        raise ValueError('Unknown riding label shape')
    if order not in ('default', 'text-first', 'figure-first'):
        raise ValueError('Unknown evidence order')
    x, y, w, h = box
    count = len(columns)
    weights = weights if weights is not None else [1] * count
    if len(weights) != count or min(weights) <= 0:
        raise ValueError('Column weights must match the columns and be positive')
    widths = [(w - 0.20 * (count - 1)) * v / sum(weights) for v in weights]
    titles = [_text(col.get('title'), cw - 0.40, family, size=16, bold=True, color=WHITE, align='center')
              for col, cw in zip(columns, widths)]
    questions = [_text(col.get('question'), cw - 0.40, family, size=16, bold=True, color=WHITE, align='center')
                 for col, cw in zip(columns, widths)]
    reads = [_list(col.get('items'), cw - 0.24, family, style=col.get('bullet_style', 'arrow'))
             for col, cw in zip(columns, widths)]
    groups = [col.get('figure_rows') or [[col.get('figure')]] for col in columns]
    row_count = max(map(len, groups))
    if row_count > 3:
        raise ValueError('Use up to three stacked rows of figures')
    th = max(map(_height, titles)) + 0.16 if any(titles) else 0
    qh = max(map(_height, questions)) + 0.14 if any(questions) else 0
    lh = max(map(_height, reads)) + 0.12 if any(reads) else 0
    end = _text(conclusion, w - 0.18, family, bold=True, color=WHITE, align='center')
    eh = _height(end) + 0.24 if end else 0
    figure_top = y + th + 0.14 + (lh if order == 'text-first' else 0)
    figure_h = h - th - qh - lh - eh - (0.69 if qh else 0.34)
    row_h = (figure_h - 0.11 * (row_count - 1)) / row_count
    objects = []
    px = x
    for col, cw, title, question, read, blocks in zip(columns, widths, titles, questions, reads, groups):
        hue = col.get('color', BLUE)
        if header_style == 'riding':
            frame_y = y + th / 2
            objects.append(_shape([px, frame_y, cw, h - eh - frame_y + y - 0.10], stroke='#CBD7E3'))
        if title:
            if header_style == 'riding':
                lines = title.get('wrap_lines', [title['text']])
                font = _font(family, 16, True)
                badge_w = min(cw - 0.15, max(1.42, max(map(font.getlength, lines)) / 288 + 0.45))
                badge_box = [px + (cw - badge_w) / 2, y, badge_w, th]
                if riding_shape == 'slanted':
                    objects.append({'type': 'path', 'box': badge_box, 'view_box': [0, 0, 1, 1],
                                    'd': 'M .07 0 L 1 0 L .93 1 L 0 1 Z', 'fill': hue, 'stroke': 'none'})
                else:
                    badge = _shape(badge_box, fill=hue, kind='rounded' if riding_shape == 'pill' else 'trapezoid')
                    if riding_shape == 'pill':
                        badge['corner_ratio'] = 0.5
                    objects.append(badge)
                _put(objects, title, px + 0.20, y + (th - _height(title)) / 2)
            else:
                _bar(objects, px, y, cw, {**title, 'box': [0, 0, cw - 0.18, _height(title)]},
                     hue, min_height=th, badge=False)
        if order == 'text-first':
            _put(objects, read, px + 0.12, y + th + 0.08)
        for row, figures in enumerate(blocks):
            span = figure_h if len(blocks) == 1 else row_h
            _figure_row(objects, (px + 0.09, figure_top + row * (row_h + 0.11), cw - 0.18, span),
                        figures, family)
        next_y = figure_top + figure_h + 0.09
        if qh:
            if question:
                cx = px + cw / 2
                objects.append(_line(cx, next_y, cx, next_y + 0.23, stroke=RED, arrow=True))
                objects.append(_shape([px + 0.08, next_y + 0.28, cw - 0.16, qh], fill=hue))
                _put(objects, question, px + 0.20, next_y + 0.28 + (qh - _height(question)) / 2)
            next_y += qh + 0.36
        if order != 'text-first':
            _put(objects, read, px + 0.12, next_y)
        px += cw + 0.20
    if end:
        _bar(objects, x, y + h - eh + 0.10, w, end, BLUE, badge=False)
    return objects


def illustrated_phases(box, milestones, family):
    if not 2 <= len(milestones or ()) <= 6:
        raise ValueError('Use two to six illustrated milestones')
    x, y, w, h = box
    cw = (w - GAP * (len(milestones) - 1)) / len(milestones)
    name = [_text(node.get('label'), cw - 0.65, family, size=16, bold=True, color=node.get('color', BLUE))
            for node in milestones]
    spans = [_text(node.get('span'), cw - 0.3, family, size=15, role='label', bold=True, color=BLUE,
                   align='center') for node in milestones]
    notes = [_text(node.get('text'), cw - 0.16, family, size=16, align='center') for node in milestones]
    metrics = [_text(node.get('metric'), cw - 0.45, family, size=16, role='label', bold=True,
                     color=RED, align='center') for node in milestones]
    top = max(0.48, max(map(_height, name))) + 0.22
    sh, nh, mh = max(map(_height, spans)), max(map(_height, notes)), max(map(_height, metrics))
    footer = mh + 0.30 if mh else 0
    image_h = h - top - sh - nh - footer - 0.48
    objects = []
    if footer:
        objects.append(_shape([x, y + h - footer, w, footer], fill=BLUE))
    for i, (node, label, span, note, metric) in enumerate(zip(milestones, name, spans, notes, metrics)):
        px = x + i * (cw + GAP)
        color = node.get('color', BLUE if i % 2 == 0 else RED)
        marker = _text(str(i + 1), 0.40, family, size=16, role='label', bold=True, color=WHITE, align='center')
        objects.append(_shape([px + 0.06, y, 0.46, 0.46], fill=color, kind='oval'))
        _put(objects, marker, px + 0.09, y + (0.46 - _height(marker)) / 2)
        _put(objects, label, px + 0.57, y + (0.46 - _height(label)) / 2)
        if i < len(milestones) - 1:
            objects.append(_line(px + cw - 0.12, y + 0.23, px + cw + GAP + 0.015, y + 0.23,
                                 stroke=LINE, arrow=True))
        evidence = node.get('figure_rows') or [[node.get('figure')]]
        rh = (image_h - GAP * (len(evidence) - 1)) / len(evidence)
        for j, row in enumerate(evidence):
            _figure_row(objects, (px + 0.04, y + top + j * (rh + GAP), cw - 0.08, rh), row, family)
        sy = y + top + image_h + 0.14
        if span:
            endpoints = ((px + 0.07, px + 0.24), (px + cw - 0.24, px + cw - 0.07))
            for a, b in endpoints:
                objects.append(_line(a, sy + sh / 2, b, sy + sh / 2, stroke=BLUE))
                objects.append(_line(a if a < px + cw / 2 else b, sy + sh / 2 - 0.07,
                                     a if a < px + cw / 2 else b, sy + sh / 2 + 0.07, stroke=BLUE))
            _put(objects, span, px + 0.15, sy + (sh - _height(span)) / 2)
        _put(objects, note, px + 0.08, sy + sh + 0.10)
        if metric:
            badge = _shape([px + 0.14, y + h - footer + 0.06, cw - 0.28, footer - 0.12],
                           fill=WHITE, kind='rounded')
            badge['corner_ratio'] = 0.5
            objects.append(badge)
            _put(objects, metric, px + 0.225, y + h - (footer + _height(metric)) / 2)
    return objects


def system_modules(box, main, columns, family, *, conclusion='', modules=None):
    if len(columns or ()) != 2 or not all(1 <= len(c) <= 3 for c in columns):
        raise ValueError('Supply one to three callouts on each side')
    if modules and not 2 <= len(modules) <= 4:
        raise ValueError('Use two to four subsystem modules')
    x, y, w, h = box
    objects = []
    sw, mw = w * 0.285, w * 0.37
    mx = x + (w - mw) / 2
    end = _text(conclusion, w - 0.18, family, bold=True, color=RED, align='center')
    eh = _height(end) + 0.14 if end else 0
    module_h = h * 0.40 if modules else 0
    top_h = h - eh - module_h - (0.22 if modules else 0)
    main = main or {}
    main_rows = main.get('figures')
    if main_rows:
        if not 1 <= len(main_rows) <= 4:
            raise ValueError('Center accepts up to four figures')
        rh = (top_h - GAP) / 2 if len(main_rows) > 2 else top_h
        for row, pos in enumerate(range(0, len(main_rows), 2)):
            _figure_row(objects, (mx, y + row * (rh + GAP), mw, rh), main_rows[pos:pos + 2], family)
    else:
        _figure_row(objects, (mx, y, mw, top_h), [main], family)
    for side, calls in enumerate(columns):
        sx = x if side == 0 else x + w - sw
        row_h = (top_h - GAP * (len(calls) - 1)) / len(calls)
        for i, item in enumerate(calls):
            ay = y + i * (row_h + GAP)
            tx = sx + 0.08
            heading = _text(item.get('title'), sw - 0.18, family, size=16, bold=True, color=WHITE, align='center')
            read = _text(item.get('text'), sw - 0.18, family, size=16)
            title_h = _bar(objects, sx, ay, sw, heading, BLUE) if heading else 0
            _put(objects, read, tx, ay + title_h + 0.08)
            used = title_h + _height(read) + 0.16
            if 'figure' in item:
                _figure_row(objects, (tx, ay + used, sw - 0.16, row_h - used), [item['figure']], family)
            else:
                _room(row_h, used, 'Subsystem callout does not fit')
            edge, core = (sx + sw, mx) if side == 0 else (sx, mx + mw)
            cy = ay + row_h / 2
            objects.append(_line(edge, cy, core, cy, stroke=BLUE, arrow=bool(item.get('relation'))))
            if item.get('relation'):
                tag = _text(item['relation'], sw - 0.16, family, size=14, role='label',
                            color=BLUE, align='right' if side == 0 else 'left')
                _put(objects, tag, tx, ay + row_h - _height(tag))
                if item.get('figure'):
                    raise ValueError('A side with a relation label may use the center or lower modules for extra figures')
                _room(row_h, used + _height(tag), 'Side relation and readout do not fit')
    if modules:
        sy = y + top_h + 0.22
        cw = (w - 0.17 * (len(modules) - 1)) / len(modules)
        rail_y = sy - 0.10
        centers = [x + i * (cw + 0.17) + cw / 2 for i in range(len(modules))]
        objects.append(_line(mx + mw / 2, y + top_h, mx + mw / 2, rail_y, stroke=BLUE))
        objects.append(_line(centers[0], rail_y, centers[-1], rail_y, stroke=BLUE))
        for i, (module, cx) in enumerate(zip(modules, centers)):
            px = x + i * (cw + 0.17)
            objects.append(_line(cx, rail_y, cx, sy, stroke=BLUE, arrow=True))
            head = _band(objects, (px, sy, cw), family, module.get('title'))
            note = _text(module.get('text'), cw - 0.10, family, size=16, align='center')
            ih = module_h - head - _height(note) - (0.08 if note else 0)
            _figure_row(objects, (px, sy + head, cw, ih),
                        module.get('figures') or [module.get('figure')], family)
            _put(objects, note, px + 0.05, sy + module_h - _height(note))
    _put(objects, end, x + 0.09, y + h - _height(end))
    return objects
