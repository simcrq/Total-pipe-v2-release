"""Measured native PageScene blocks derived from academic slide photos."""

from functools import lru_cache

from PIL import ImageFont

from deck_compiler.fonts import discover_fonts, find_font_file, get_default_font
from deck_compiler.layout import break_lines

from .chrome_presets import BADGE_CORNER_RATIO, _figure_slot

INK = '#182738'
RED = '#890101'
BLUE = '#1D5AA0'
LINE = '#7F8C9B'
PALE = '#DAE3F3'
GAP = 0.12


@lru_cache(maxsize=128)
def _font(family, size, bold):
    faces = discover_fonts().get(family, {})
    path = faces.get('bold' if bold else 'regular') or faces.get('regular')
    path = path or find_font_file(family) or get_default_font()[0]
    # Measure at 4 px per point to keep fractional glyph widths.
    return ImageFont.truetype(path, round(size * 4))


def _lines(value, width, size, family, bold=False):
    if width <= 0.08:
        raise ValueError('Text slot is too narrow for the requested preset')
    font = _font(family, size, bold)
    # PowerPoint single spacing for the default PageScene face occupies 1.2 em.
    # For other faces use the loaded face's metrics rather than assuming the same height.
    line_pt = size * 1.2 if family == 'Microsoft YaHei' else sum(font.getmetrics()) / 4
    available = (width - 0.065) * 288
    value = str(value).replace('\r\n', '\n').replace('\v', '\n')
    if '$' in value or '\\(' in value:
        from totalpipe_layout.inline_math import measure_inline
        math = measure_inline(value, available, font, size * 4, line_height=1.2)
        # Keep the source TeX intact and let native OMML perform the final wrapping.
        return [], math['height'] / 4
    lines = [line.strip() for line in break_lines(value, font, available) if line.strip()]
    if any(font.getlength(line) > (width - 0.04) * 288 for line in lines):
        raise ValueError('Text contains a glyph wider than the slot')
    return lines, line_pt * max(1, len(lines))


def _text(value, width, family, *, size=17.5, role='body', bold=False, color=INK, align='left'):
    if not value:
        return None
    if role == 'label' and len(str(value).strip()) > 30:
        role, size = 'body', max(16, size)
    lines, height_pt = _lines(value, width, size, family, bold)
    return {'type': 'text', 'box': [0, 0, width, (height_pt + 1.5) / 72],
            'text': str(value), **({'wrap_lines': lines} if len(lines) > 1 else {}),
            'size': size, 'role': role, 'color': color,
            'bold': bold, 'align': align, 'line_spacing': 1.0}


def _list(items, width, family, *, style='arrow', color=RED, size=17.5):
    packed = []
    height_pt = 2.0
    for value in items or ():
        item = dict(value) if isinstance(value, dict) else {'text': str(value)}
        if item.get('copy_ref') and not item.get('text'):
            raise ValueError('Supply the approved text with copy_ref when building a measured preset')
        if not item.get('text'):
            continue
        level = max(0, min(3, int(item.get('level', 0))))
        point = max(16, item.get('size', size))
        lines, paragraph_pt = _lines(item['text'], width - 0.28 * (1 + level), point,
                                     family, bool(item.get('bold') or item.get('emphasis')))
        if len(lines) > 1:
            item['wrap_lines'] = lines
        item.update(size=point, line_spacing=1.0, space_after=0)
        height_pt += paragraph_pt
        packed.append(item)
    if not packed:
        return None
    for paragraph in packed[:-1]:
        paragraph['space_after'] = 4
    height_pt += 4 * (len(packed) - 1)
    return {'type': 'list', 'box': [0, 0, width, height_pt / 72], 'size': size,
            'bullet_style': style, 'bullet_color': color, 'color': INK, 'items': packed}


def _height(obj):
    return obj['box'][3] if obj else 0


def _put(objects, obj, x, y):
    if obj:
        objects.append({**obj, 'box': [x, y, *obj['box'][2:]]})


def _shape(box, *, fill='none', stroke='none', dash=False, kind='rect'):
    return {'type': 'shape', 'shape': kind, 'box': list(box), 'fill': fill,
            'stroke': stroke, 'dash': dash}


def _line(x1, y1, x2, y2, *, stroke=LINE, dash=False, arrow=False):
    return {'type': 'line', 'box': [min(x1, x2), min(y1, y2), abs(x2 - x1), abs(y2 - y1)],
            'points': [x1, y1, x2, y2], 'stroke': stroke,
            'stroke_width': 1.2, 'dash': dash, 'arrow_end': arrow, 'flat': True}


def _caption(figure, width, family):
    figure = figure or {}
    caption = _text(figure.get('caption'), width, family, size=14, role='label',
                    bold=True, align='center')
    source = _text(figure.get('source'), width, family, size=11.5, role='caption',
                   color=BLUE, align='center')
    return [obj for obj in (caption, source) if obj]


def _stack_height(objects, gap=0.05):
    return sum(_height(obj) for obj in objects) + max(0, len(objects) - 1) * gap


def _stack(objects, stack, x, y, gap=0.05):
    for obj in stack:
        _put(objects, obj, x, y)
        y += _height(obj) + gap


def _slot(objects, x, y, w, h, figure=None):
    if w < 0.50 or h < 0.48:
        raise ValueError('Figure slot is too small; use fewer panels or a larger body box')
    data = dict(figure or {})
    data.update(data.pop('image', {}) or {})
    # Captions below the figures already carry the title.
    data.setdefault('placeholder', '图')
    objects.extend(_figure_slot([x, y, w, h], data))


def _figure_bounds(box, figure):
    """Visible image bounds for anchored geometry when the asset aspect is known."""
    x, y, w, h = box
    data = dict(figure or {})
    data.update(data.get('image') or {})
    ratio = data.get('aspect')
    if ratio is None or data.get('fit') == 'cover':
        return box
    if ratio <= 0:
        raise ValueError('Figure aspect must be a positive width/height ratio')
    visible_w, visible_h = min(w, h * ratio), min(h, w / ratio)
    return x + (w - visible_w) / 2, y + (h - visible_h) / 2, visible_w, visible_h


def _bar(objects, x, y, w, obj, fill, *, min_height=0.33, badge=True):
    h = max(min_height, _height(obj) + 0.10)
    background = _shape([x, y, w, h], fill=fill, kind='rounded' if badge else 'rect')
    if badge:
        background['corner_ratio'] = BADGE_CORNER_RATIO
    objects.append(background)
    _put(objects, obj, x + 0.09, y + (h - _height(obj)) / 2)
    return h


def _badge_width(text, size, family, max_width):
    font = _font(family, size, bold=True)
    width = max(font.getlength(line) for line in str(text).splitlines()) / 288
    return min(max_width, max(1.30, width + 0.35))


def _room(available, minimum, message):
    if available < minimum - 1e-6:
        raise ValueError(message)


def evidence_matrix(box, rows, family, *, headers=None, placement='right', items=None,
                    conclusion='', tag='证据判读', figure_weights=None, readout_fraction=0.29):
    x, y, w, h = box
    if not rows or not 1 <= len(rows) <= 3:
        raise ValueError('An evidence matrix needs 1–3 rows')
    cols = len(rows[0]['figures'])
    if not 1 <= cols <= 4 or any(len(row['figures']) != cols for row in rows):
        raise ValueError('Use the same 1–4 figure columns in each evidence row')
    if headers and len(headers) != cols:
        raise ValueError('Evidence column headers must match the grid')
    if placement not in ('right', 'row', 'bottom'):
        raise ValueError('Evidence readout placement must be right, row or bottom')
    if not 0.24 <= readout_fraction <= 0.36:
        raise ValueError('Evidence readout width must be between 24% and 36% of the body')

    objects = []
    row_label_w = min(1.52, w * 0.14) if any(row.get('label') for row in rows) else 0
    side = placement in ('right', 'row') and (items or conclusion or any(row.get('items') for row in rows))
    side_w = w * readout_fraction if side else 0
    side_gap = 0.19 if side else 0
    grid_w = w - row_label_w - side_w - side_gap
    side_x = x + w - side_w
    weights = figure_weights or [1] * cols
    if len(weights) != cols or min(weights) <= 0:
        raise ValueError('figure_weights must contain one positive weight per column')
    widths = [(grid_w - GAP * (cols - 1)) * weight / sum(weights) for weight in weights]
    col_x = [x + row_label_w + sum(widths[:i]) + i * GAP for i in range(cols)]
    tops = [_text(label, cw - 0.18, family, size=15, role='label', bold=True,
                  color='#FFFFFF', align='center') for label, cw in zip(headers or (), widths)]
    top_h = max((_height(t) + 0.10 for t in tops), default=0)
    for px, cw, label in zip(col_x, widths, tops):
        _bar(objects, px, y, cw, label, RED, min_height=top_h)
    if tops:
        top_h = max(0.33, top_h) + GAP

    read_w = (side_w if side else w) - 0.32
    pooled_items = items or ([item for row in rows for item in row.get('items', [])] if placement != 'row' else [])
    note = _list(pooled_items, read_w, family, style='square_sm')
    end = _text(conclusion, read_w, family, bold=True, color=RED)
    readout = [obj for obj in (note, end) if obj]
    if placement == 'row' and readout:
        raise ValueError('Use row items for per-row readout, or choose a shared readout placement')
    tag_w = _badge_width(tag or '证据判读', 15, family, min((side_w if side else w) - 0.20, 2.45))
    badge = (_text(tag, tag_w - 0.18, family, size=15, role='label', bold=True,
                   color='#FFFFFF') if readout else None)
    readout_h = _stack_height(readout, 0.08) + max(0.33, _height(badge) + 0.10) + 0.22 if readout else 0
    bottom_h = readout_h + GAP if placement == 'bottom' and readout else 0
    if side and placement == 'right':
        _room(h - top_h, readout_h, 'Right readout does not fit; shorten or move it below the figures')

    caps = [[_caption(fig, cw, family) for fig, cw in zip(row['figures'], widths)] for row in rows]
    caps_h = [max(map(_stack_height, row_caps)) for row_caps in caps]
    captions_total = sum(ch + (0.05 if ch else 0) for ch in caps_h)
    image_h = (h - top_h - bottom_h - captions_total - (len(rows) - 1) * GAP) / len(rows)
    cur_y = y + top_h
    for row, row_caps, ch in zip(rows, caps, caps_h):
        rh = image_h + ch + (0.05 if ch else 0)
        if row.get('label'):
            label = _text(row['label'], row_label_w - GAP - 0.18, family, size=15, role='label',
                          bold=True, align='center')
            label_h = max(0.36, _height(label) + 0.16)
            _room(rh, label_h, 'An evidence row label is taller than its row')
            _bar(objects, x, cur_y + (rh - label_h) / 2, row_label_w - GAP,
                 label, PALE, min_height=label_h)
        for px, cw, fig, fig_caps in zip(col_x, widths, row['figures'], row_caps):
            _slot(objects, px, cur_y, cw, image_h, fig)
            _stack(objects, fig_caps, px, cur_y + image_h + 0.05)
        if side and placement == 'row':
            row_note = _list(row.get('items'), read_w, family, style='arrow')
            _room(rh, _height(row_note) + 0.12, 'Evidence row readout is taller than the row')
            _put(objects, row_note, side_x + 0.16, cur_y + (rh - _height(row_note)) / 2)
        cur_y += rh + GAP

    if readout:
        rx, ry, rw = ((x, y + h - readout_h, w) if placement == 'bottom'
                      else (side_x, y + top_h, side_w))
        frame = _shape([rx, ry + 0.14, rw, readout_h - 0.14], stroke=LINE, kind='rounded')
        frame['corner_ratio'] = 0.06
        objects.append(frame)
        # A short opaque tag rides on the top rule, as in the source reports.
        bar_h = _bar(objects, rx + 0.09, ry, tag_w, badge, RED)
        _stack(objects, readout, rx + 0.16, ry + bar_h + 0.10, 0.08)
    return objects


def parallel_evidence(box, columns, family, *, conclusion='', column_weights=None, header_style='bar',
                      riding_shape='trapezoid', order='default'):
    if (column_weights is not None or header_style != 'bar' or order != 'default' or
            len(columns or ()) == 4 or any('figure_rows' in col or 'question' in col for col in columns or ())):
        from .defense_layouts import arranged_evidence
        return arranged_evidence(box, columns, family, conclusion=conclusion, weights=column_weights,
                                 header_style=header_style, riding_shape=riding_shape, order=order)
    x, y, w, h = box
    if not columns or len(columns) not in (2, 3):
        raise ValueError('Use two or three parallel evidence columns')
    objects = []
    cw = (w - 0.21 * (len(columns) - 1)) / len(columns)
    titles = [_text(col.get('title'), cw - 0.18, family, size=16, role='label', bold=True,
                    color='#FFFFFF', align='center') for col in columns]
    title_h = max(0.35, max(map(_height, titles)) + 0.10)
    caps = [_caption(col.get('figure'), cw, family) for col in columns]
    cap_h = max(map(_stack_height, caps))
    lists = [_list(col.get('items'), cw - 0.16, family, style=col.get('bullet_style', 'arrow'))
             for col in columns]
    end = _text(conclusion, w - 0.18, family, bold=True, color='#FFFFFF', align='center')
    end_h = _height(end) + 0.20 if end else 0
    cap_gap = 0.05 if cap_h else 0
    list_gap = 0.10 if any(lists) else 0
    image_y = y + title_h + GAP
    image_h = h - title_h - GAP - cap_gap - cap_h - list_gap - max(map(_height, lists)) - end_h
    colors = (RED, BLUE, '#24684E')
    for i, (col, label, cap, read) in enumerate(zip(columns, titles, caps, lists)):
        px = x + i * (cw + 0.21)
        _bar(objects, px, y, cw, label, col.get('color', colors[i]), min_height=title_h)
        _slot(objects, px, image_y, cw, image_h, col.get('figure'))
        _stack(objects, cap, px, image_y + image_h + cap_gap)
        _put(objects, read, px + 0.08, image_y + image_h + cap_gap + cap_h + list_gap)
    if end:
        _bar(objects, x, y + h - end_h + 0.08, w, end, RED, min_height=0, badge=False)
    return objects


def figure_detail(box, main, inset, family, *, items=None, focus=None):
    x, y, w, h = box
    objects = []
    mw, iw = w * 0.61, w * 0.34
    ix = x + w - iw
    main_caps, inset_caps = _caption(main, mw, family), _caption(inset, iw, family)
    cap_h = max(_stack_height(main_caps), _stack_height(inset_caps))
    note = _list(items, w, family, style='arrow')
    image_h = h - (_height(note) + 0.17 if note else 0) - (cap_h + 0.05 if cap_h else 0)
    inset_h = image_h * 0.78
    iy = y + (image_h - inset_h) / 2
    _slot(objects, x, y, mw, image_h, main)
    _slot(objects, ix, iy, iw, inset_h, inset)
    ax, ay, aw, ah = _figure_bounds([x, y, mw, image_h], main)
    detail_x, detail_y, _, detail_h = _figure_bounds([ix, iy, iw, inset_h], inset)
    fx, fy, fw, fh = (focus or {}).get('box', [0.67, 0.34, 0.20, 0.28])
    if min(fx, fy) < 0 or min(fw, fh) <= 0 or fx + fw > 1 or fy + fh > 1:
        raise ValueError('The focus box is relative to the main figure slot and must lie within it')
    sx, sy, sw, sh = ax + aw * fx, ay + ah * fy, aw * fw, ah * fh
    objects.append(_shape([sx, sy, sw, sh], stroke=RED, dash=True,
                          kind='oval' if (focus or {}).get('kind') == 'oval' else 'rect'))
    for start, end in ((sy, detail_y), (sy + sh, detail_y + detail_h)):
        objects.append(_line(sx + sw, start, detail_x, end, stroke=RED, dash=True))
    _stack(objects, main_caps, x, y + image_h + 0.05)
    _stack(objects, inset_caps, ix, detail_y + detail_h + 0.07)
    _put(objects, note, x, y + h - _height(note))
    return objects


def process_lanes(box, stages, family, *, legend=''):
    x, y, w, h = box
    if not stages or not 2 <= len(stages) <= 5:
        raise ValueError('Use two to five process stages')
    cols = max(len(stage['figures']) for stage in stages)
    if cols > 6 or any(not stage['figures'] for stage in stages):
        raise ValueError('Each stage needs one to six process frames')
    objects = []
    has_readouts = any(stage.get('text') for stage in stages)
    label_w = w * (0.184 if has_readouts else 0.157)
    gap_x = 0.25
    fw = (w - label_w - (cols - 1) * gap_x) / cols
    key = _text(legend, w - label_w, family, role='caption', size=12, color=BLUE)
    cap_rows = [[_caption(frame, fw, family) for frame in stage['figures']] for stage in stages]
    cap_heights = [max(map(_stack_height, captions)) for captions in cap_rows]
    key_h = _height(key) + 0.08 if key else 0
    hh = (h - key_h - sum(ch + (0.05 if ch else 0) for ch in cap_heights)
          - (len(stages) - 1) * GAP) / len(stages)
    sx = x + 0.09
    cur_y = y
    centers = []
    for ch in cap_heights:
        centers.append(cur_y + hh / 2)
        cur_y += hh + ch + (0.05 if ch else 0) + GAP
    objects.append(_line(sx, centers[0], sx, centers[-1]))
    for stage, stage_caps, cy in zip(stages, cap_rows, centers):
        text_width = label_w - 0.32
        label = _text(stage.get('title'), text_width, family, size=15.5, role='label', bold=True, color=RED)
        readout = _text(stage.get('text'), text_width, family, size=17)
        labels = [obj for obj in (label, readout) if obj]
        label_h = _stack_height(labels, gap=0.04)
        _room(hh, label_h, 'Process stage label and readout do not fit')
        objects.append(_shape([sx - 0.06, cy - 0.06, 0.12, 0.12], fill=RED, kind='oval'))
        _stack(objects, labels, x + 0.23, cy - label_h / 2, gap=0.04)
        for index, (frame, captions) in enumerate(zip(stage['figures'], stage_caps)):
            px = x + label_w + index * (fw + gap_x)
            _slot(objects, px, cy - hh / 2, fw, hh, frame)
            _stack(objects, captions, px, cy + hh / 2 + 0.05)
            if index:
                objects.append(_line(px - gap_x + 0.03, cy, px - 0.03, cy, stroke=BLUE, arrow=True))
    _put(objects, key, x + label_w, y + h - _height(key))
    return objects


def milestone_timeline(box, milestones, family, *, axis='center', main_figure=None, items=None, phase_columns=False):
    if phase_columns or any('span' in node or 'metric' in node for node in milestones or ()):
        from .defense_layouts import illustrated_phases
        if main_figure is not None or items:
            raise ValueError('Phase columns use per-milestone evidence and notes')
        return illustrated_phases(box, milestones, family)
    x, y, w, h = box
    if not milestones or not 2 <= len(milestones) <= 11:
        raise ValueError('Use two to eleven milestones')
    if axis not in ('top', 'center', 'bottom'):
        raise ValueError('Timeline axis must be top, center or bottom')
    states = {'done': RED, 'current': BLUE, 'pending': LINE}
    if any(node.get('state', 'done') not in states for node in milestones):
        raise ValueError('Timeline state must be done, current or pending')
    images = any('figure' in node for node in milestones)
    if len(milestones) > 6 and images:
        raise ValueError('Use at most six illustrated milestones')
    objects = []
    cw = (w - GAP * (len(milestones) - 1)) / len(milestones)
    xs = [x + i * (cw + GAP) for i in range(len(milestones))]
    node_labels = [_text(node.get('label'), cw, family, size=14, role='label',
                         color=states[node.get('state', 'done')], bold=True, align='center')
                   for node in milestones]
    notes = [_text(node.get('text'), cw, family, align='center') for node in milestones]
    captions = [_caption(node.get('figure'), cw, family) for node in milestones]
    label_h = max(map(_height, node_labels))
    note_h = max(map(_height, notes))
    cap_h = max(map(_stack_height, captions))
    summary = _list(items, w * 0.35 if main_figure is not None else w, family, style='check')
    detail_gap = 0.20 if main_figure is not None or summary else 0
    top_h = label_h + 0.19
    bottom_h = 0.20 + note_h + (0.08 if note_h else 0)
    if main_figure is not None:
        detail_h = h * 0.40 if images else h - top_h - bottom_h - detail_gap
    else:
        detail_h = _height(summary)
    picture_h = h - detail_h - detail_gap - top_h - bottom_h - cap_h - 0.06 if images else 0
    axis_group_h = top_h + bottom_h + picture_h + cap_h + (0.06 if images else 0)
    _room(h - detail_h - detail_gap, axis_group_h, 'Timeline and supporting evidence do not fit')
    if axis == 'bottom':
        start_y = y + h - axis_group_h
    elif axis == 'center' and main_figure is None and not images and not summary:
        start_y = y + (h - axis_group_h) / 2
    else:
        start_y = y
    ay = start_y + top_h
    for i, (px, node, label, note, caps) in enumerate(zip(xs, milestones, node_labels, notes, captions)):
        cx = px + cw / 2
        state = node.get('state', 'done')
        if i:
            objects.append(_line(xs[i - 1] + cw / 2 + 0.08, ay, cx - 0.08, ay,
                                 stroke=LINE, dash=state == 'pending'))
        objects.append(_shape([cx - 0.075, ay - 0.075, 0.15, 0.15],
                              fill='#FFFFFF' if state == 'pending' else states[state],
                              stroke=states[state], kind='oval'))
        _put(objects, label, px, ay - 0.14 - _height(label))
        _put(objects, note, px, ay + 0.15)
        if images:
            img_y = ay + bottom_h
            _slot(objects, px, img_y, cw, picture_h, node.get('figure'))
            _stack(objects, caps, px, img_y + picture_h + 0.06)
    detail_y = y if axis == 'bottom' else y + h - detail_h
    if main_figure is not None:
        mw = w * 0.62 if summary else w
        caps = _caption(main_figure, mw, family)
        cap_space = _stack_height(caps) + (0.05 if caps else 0)
        _slot(objects, x, detail_y, mw, detail_h - cap_space, main_figure)
        _stack(objects, caps, x, detail_y + detail_h - _stack_height(caps))
        _room(detail_h, _height(summary), 'Timeline detail readout does not fit')
    _put(objects, summary, x + w * 0.65 if main_figure is not None else x,
         detail_y + (detail_h - _height(summary)) / 2)
    return objects


def hub_and_spoke(box, main, columns, family, *, conclusion='', modules=None):
    if modules or 'figures' in (main or {}) or any('relation' in item for side in columns or () for item in side):
        from .defense_layouts import system_modules
        return system_modules(box, main, columns, family, conclusion=conclusion, modules=modules)
    x, y, w, h = box
    if not columns or len(columns) != 2 or any(not 1 <= len(col) <= 3 for col in columns):
        raise ValueError('Use two spokes columns, each with one to three callouts')
    objects = []
    side_w, mw = w * 0.285, w * 0.35
    mx = x + (w - mw) / 2
    note = _text(conclusion, w, family, bold=True, color=RED, align='center')
    usable_h = h - (_height(note) + 0.20 if note else 0)
    cap = _caption(main, mw, family)
    cap_space = _stack_height(cap) + (0.06 if cap else 0)
    mh = min(mw * 0.92, usable_h - cap_space)
    my = y + (usable_h - mh - cap_space) / 2
    hx, hy, hw, hh = _figure_bounds([mx, my, mw, mh], main)
    left, right = x, x + w - side_w
    panels = []
    for col_x, callouts in zip((left, right), columns):
        rh = (usable_h - (len(callouts) - 1) * GAP) / len(callouts)
        for index, callout in enumerate(callouts):
            py = y + index * (rh + GAP)
            left_side = col_x == left
            port_x = col_x + side_w if left_side else col_x
            hub_x = hx if left_side else hx + hw
            hub_y = hy + hh * (index + 1) / (len(callouts) + 1)
            objects.append(_line(port_x, py + rh / 2, hub_x, hub_y))
            panels.append((col_x, py, rh, callout, hub_x, hub_y))
    _slot(objects, mx, my, mw, mh, main)
    _stack(objects, cap, mx, hy + hh + 0.06)
    for col_x, py, rh, callout, hub_x, hub_y in panels:
        objects.append(_shape([hub_x - 0.06, hub_y - 0.06, 0.12, 0.12], fill=RED, kind='oval'))
        label = _text(callout.get('title'), side_w - 0.32, family, size=16, role='label',
                      color=RED, bold=True)
        read = _text(callout.get('text'), side_w - 0.32, family)
        stack = [t for t in (label, read) if t]
        th = _stack_height(stack)
        card_h = rh - 0.14 if 'figure' in callout else th + 0.32
        _room(rh, card_h, 'Spoke readout does not fit; use a shorter callout')
        card_y = py + (rh - card_h) / 2
        objects.append(_shape([col_x, card_y, side_w, card_h], fill='#F8FAFC',
                              stroke=LINE, kind='rounded'))
        _stack(objects, stack, col_x + 0.16, card_y + 0.16)
        if 'figure' in callout:
            _slot(objects, col_x + 0.16, card_y + th + 0.24, side_w - 0.32,
                  card_h - th - 0.38, callout['figure'])
    _put(objects, note, x, y + h - _height(note))
    return objects


def measured_groups(box, groups, family, *, bullet_style=None):
    x, y, w, h = box
    prepared = []
    for group in groups:
        figure = 'figure' in group
        refs = bool(group.get('refs') or group.get('notes'))
        lw = (w * (0.45 if figure else 0.58) - 0.25) if figure or refs else w - 0.42
        rw = w - lw - 0.64
        left = _list(group.get('refs') if refs else group.get('items'), lw, family,
                     style=(group.get('ref_style', 'none') if refs else
                            group.get('bullet_style') or bullet_style or 'arrow'))
        right = _list(group.get('notes'), rw, family, style='arrow') if refs else None
        source_w = rw if refs else lw
        source = _text(group.get('source'), source_w, family, role='caption', size=12, color=BLUE)
        tag_text = group.get('tag') or group.get('title') or '实验记录'
        tag_w = _badge_width(tag_text, 16, family, min(w - 0.42, 3.20))
        tag = _text(tag_text, tag_w - 0.18,
                    family, size=16, role='label', bold=True, color='#FFFFFF', align='center')
        badge_h = max(0.35, _height(tag) + 0.10)
        caps = _caption(group.get('figure'), rw, family) if figure else []
        cap_h = _stack_height(caps) + (0.05 if caps else 0)
        source_h = _height(source) + (0.06 if source else 0)
        left_h = _height(left) + (source_h if not refs else 0)
        right_h = _height(right) + (source_h if refs else 0)
        figure_h = 0.85 + cap_h + (0.10 if right_h else 0) if figure else 0
        body_h = max(left_h, right_h + figure_h, 0.24)
        prepared.append((group, lw, rw, left, right, source, tag_w, tag, badge_h, caps, cap_h, body_h))
    used = sum(entry[8] + entry[11] + 0.27 for entry in prepared) + max(0, len(prepared) - 1) * GAP
    _room(h, used, 'Grouped text and figures exceed the available body height')
    figure_count = sum('figure' in group for group in groups)
    extra = (h - used) / figure_count if figure_count else 0

    objects = []
    for group, lw, rw, left, right, source, tag_w, tag, badge_h, caps, cap_h, body_h in prepared:
        figure = 'figure' in group
        if figure:
            body_h += extra
        overall = badge_h + body_h + 0.27
        objects.append(_shape([x, y + badge_h / 2, w, overall - badge_h / 2],
                              fill='#FBFBFB', stroke=LINE, dash=group.get('dash', True)))
        tag_x = x + (0.21 if group.get('tag_align') == 'left' else (w - tag_w) / 2)
        _bar(objects, tag_x, y, tag_w, tag, RED, min_height=badge_h)
        ty = y + badge_h + 0.12
        lx, rx = x + 0.21, x + w - rw - 0.21
        on_right = bool(group.get('refs') or group.get('notes'))
        content_h = _height(left) + (_height(source) + 0.06 if source and not on_right else 0)
        left_y = ty + max(0, (body_h - content_h) / 2) if figure else ty
        _put(objects, left, lx, left_y)
        _put(objects, right, rx, ty)
        if on_right:
            _put(objects, source, rx, ty + _height(right) + 0.06)
        else:
            _put(objects, source, lx, left_y + _height(left) + 0.06)
        if figure:
            offset = _height(right) + (_height(source) + 0.06 if on_right and source else 0)
            if offset:
                offset += 0.10
            fx, fy, fw, fh = rx, ty + offset, rw, body_h - offset - cap_h
            _slot(objects, fx, fy, fw, fh, group.get('figure'))
            _, actual_y, _, actual_h = _figure_bounds([fx, fy, fw, fh], group.get('figure'))
            _stack(objects, caps, rx, actual_y + actual_h + 0.05)
        y += overall + GAP
    return objects


def decision_tree(box, root, branches, family):
    x, y, w, h = box
    if not 1 <= len(branches) <= 4:
        raise ValueError('A decision tree needs one to four first-level branches')
    leaves = [branch.get('children') or [branch] for branch in branches]
    count = sum(map(len, leaves))
    if count > 8 or any(child.get('children') for branch in branches for child in branch.get('children', [])):
        raise ValueError('Decision trees support two decision levels and up to eight endpoints')
    objects = []
    node_w = w * 0.23
    branch_x, leaf_x = x + w * 0.36, x + w * 0.70
    label_w = x + w - leaf_x - 0.26
    root_obj = _text(root, node_w - 0.18, family, size=16, role='label', color='#FFFFFF',
                     bold=True, align='center')
    cy = y + h / 2
    rh = h / count
    cursor = 0
    spine_x = x + w * 0.30
    branch_centers = []
    for branch, children in zip(branches, leaves):
        by = y + (cursor + len(children) / 2) * rh
        branch_centers.append(by)
        internal = bool(branch.get('children'))
        first_end = branch_x - 0.05 if internal else leaf_x - 0.05
        objects.append(_line(spine_x, by, first_end, by, arrow=True))
        condition_w = branch_x - spine_x + 0.08 if internal else 1.42
        condition = _text(branch.get('condition'), condition_w, family,
                          size=12, role='label', color=BLUE, align='center')
        _room(rh * 0.5 - 0.08, _height(condition), 'Decision condition needs a shorter label')
        _put(objects, condition, spine_x - 0.13, by - _height(condition) - 0.07)
        joint = leaf_x - 0.23
        if internal:
            label = _text(branch.get('text'), node_w - 0.18, family, size=15, role='label',
                          color='#FFFFFF', bold=True, align='center')
            bh = max(0.33, _height(label) + 0.10)
            _room(len(children) * rh - GAP, bh, 'Decision node exceeds its allotted rows')
            _bar(objects, branch_x, by - bh / 2, node_w, label, BLUE)
            if len(children) > 1:
                objects.extend([
                    _line(branch_x + node_w, by, joint, by),
                    _line(joint, y + (cursor + 0.5) * rh, joint, y + (cursor + len(children) - 0.5) * rh),
                ])
        for child in children:
            ey = y + (cursor + 0.5) * rh
            if internal:
                start = joint if len(children) > 1 else branch_x + node_w
                objects.append(_line(start, ey, leaf_x - 0.05, ey, arrow=True))
            edge = (_text(child.get('condition'), label_w, family, size=12, role='label', color=BLUE)
                    if internal else None)
            read = _list([child.get('text', '')], label_w, family, style='arrow')
            ty = ey - _height(read) / 2
            _room(rh - 0.14 - 2 * _height(edge), _height(read), 'Decision endpoint exceeds its allotted row')
            _put(objects, edge, leaf_x + 0.13, ty - _height(edge) - 0.06)
            _put(objects, read, leaf_x + 0.08, ty)
            cursor += 1
    root_h = max(0.38, _height(root_obj) + 0.10)
    _room(h, root_h, 'Decision root does not fit')
    _bar(objects, x, cy - root_h / 2, node_w, root_obj, RED, min_height=root_h)
    objects.append(_line(x + node_w, cy, spine_x, cy))
    low, high = min(cy, *branch_centers), max(cy, *branch_centers)
    if high > low:
        objects.append(_line(spine_x, low, spine_x, high))
    return objects
