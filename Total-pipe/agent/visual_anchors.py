"""Editable visual anchors extracted from five reference-slide compositions."""

from math import ceil, cos, pi, sin, tan


NAVY = '#0B4E91'
RED = '#B81712'
RAIL = '#7898B3'


def _point(box, x, y):
    bx, by, w, h = box
    return bx + w * x, by + h * y


def _rect(box, x, y, w, h):
    return [*_point(box, x, y), box[2] * w, box[3] * h]


def _line(box, x1, y1, x2, y2, *, color=RAIL, arrow=False):
    px1, py1 = _point(box, x1, y1)
    px2, py2 = _point(box, x2, y2)
    return {'type': 'line', 'box': [min(px1, px2), min(py1, py2), abs(px2 - px1), abs(py2 - py1)],
            'points': [px1, py1, px2, py2],
            'stroke': color, 'stroke_width': 1.1, 'arrow_end': arrow, 'flat': True}


def _shape(box, shape, *, fill='none', stroke='none', stroke_width=1.2):
    return {'type': 'shape', 'shape': shape, 'box': list(box), 'fill': fill,
            'stroke': stroke, 'stroke_width': stroke_width}


def _path(box, *, fill, d=None, commands=None):
    geometry = {'d': d} if d is not None else {'commands': commands}
    return {'type': 'path', 'box': list(box), 'view_box': [0, 0, 1, 1],
            'fill': fill, 'stroke': 'none', **geometry}


def _header_branch(box, fill):
    return [
        _line(box, .165, .21, .835, .21),
        _line(box, .165, .21, .165, .58),
        _line(box, .835, .21, .835, .58),
        _shape(_rect(box, .33, 0, .34, .42), 'rect', fill=fill),
    ]


def _circle_ports(box, fill):
    x, y, w, h = box
    d = min(w * .78, h * .96)
    cx, cy = x + w / 2, y + h / 2
    disk = [cx - d / 2, cy - d / 2, d, d]
    objects = [_shape(disk, 'oval', stroke=fill, stroke_width=2.2),
               _shape(_rect(disk, .045, .045, .91, .91), 'oval', stroke=RAIL)]
    for side in (-1, 1):
        for angle in (-.78, 0, .78):
            sy = cy + d / 2 * sin(angle)
            sx = cx + side * d / 2 * cos(angle)
            tx = sx + side * min(d * .12, (w - d) * .36)
            objects.append(_line(box, (sx - x) / w, (sy - y) / h,
                                 (tx - x) / w, (sy - y) / h, color=RAIL))
            dot = min(d * .073, (w - d) * .22)
            objects.append(_shape([tx - dot / 2, sy - dot / 2, dot, dot], 'oval',
                                  fill='#FFFFFF', stroke=fill, stroke_width=0.85))
    return objects


def _diamond_convergence(box, fill):
    left = [(0.345, 0), (0.50, 0), (0.50, 0.17), (0.225, 0.48), (0.485, 0.78),
            (0.485, 1), (0, 0.48), (0.13, 0.48), (0.13, 0.39)]
    right = [(1 - x, y) for x, y in left]
    return [_path(box, fill=fill, commands=[['M', *points[0]],
                                             *[['L', *p] for p in points[1:]], ['Z']])
            for points in (left, right)]


def _circular_arc(radius, start, stop):
    """Return start and cubic Bézier commands for an oriented arc of at most 90° per segment."""
    count = ceil(abs(stop - start) / (pi / 2))
    step = (stop - start) / count

    def point(a):
        return .5 + radius * cos(a), .5 + radius * sin(a)

    commands = []
    for i in range(count):
        a, b = start + i * step, start + (i + 1) * step
        x1, y1 = point(a)
        x2, y2 = point(b)
        k = 4 / 3 * tan(step / 4) * radius
        commands.append(['C', x1 - k * sin(a), y1 + k * cos(a),
                         x2 + k * sin(b), y2 - k * cos(b), x2, y2])
    return point(start), commands


def _three_ring(box, fill):
    x, y, w, h = box
    d = min(w, h)
    ring = (x + (w - d) / 2, y + (h - d) / 2, d, d)
    objects = []
    for index in range(3):
        a = -pi / 2 + index * 2 * pi / 3 + .035
        b = a + 2 * pi / 3 - .070
        first, outside = _circular_arc(.5, a, b)
        inner, inside = _circular_arc(.285, b, a)
        objects.append(_path(ring, fill=fill, commands=[['M', *first], *outside, ['L', *inner], *inside, ['Z']]))
    return objects


def _open_case_frame(box, fill):
    return [
        _path(_rect(box, 0, 0, 1, .115), fill=fill,
              d='M 0 1 L 0 .32 Q 0 0 .018 0 L .982 0 Q 1 0 1 .32 L 1 1 Z'),
        _line(box, 0, .30, 0, .91, color='#C2D0DD'),
        _line(box, 1, .30, 1, .91, color='#C2D0DD'),
        _shape(_rect(box, .206, .18, .044, .68), 'rect', fill=NAVY),
        _shape(_rect(box, .75, .18, .044, .68), 'rect', fill=NAVY),
        _shape(_rect(box, .29, .88, .42, .115), 'rect', fill=NAVY),
    ]


_VISUAL_ANCHORS = {
    'header-branch-to-three': _header_branch,
    'central-disc-with-ports': _circle_ports,
    'four-sided-diamond-convergence': _diamond_convergence,
    'three-sector-central-ring': _three_ring,
    'open-case-frame': _open_case_frame,
}


def build_visual_anchor(pattern_id, box, *, color=None):
    """Return editable PageScene geometry in a caller-supplied [x, y, w, h] inch footprint."""
    if len(box) != 4 or min(box[2:]) <= 0:
        raise ValueError('A visual anchor needs a positive [x, y, w, h] footprint')
    try:
        build = _VISUAL_ANCHORS[pattern_id]
    except KeyError as error:
        raise ValueError(f'Unknown visual anchor: {pattern_id}') from error
    return build(tuple(box), color or (RED if pattern_id == 'open-case-frame' else NAVY))
