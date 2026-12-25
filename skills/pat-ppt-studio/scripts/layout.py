"""Pure-Python equivalent of layout.mjs: grid/free scene geometry, CJK text-fit & overlap checks."""
import math
import re

SIDES = ('left', 'right', 'top', 'bottom')
CJK_RE = re.compile(r'[\u3000-\u303f\u3400-\u9fff\uf900-\ufaff\uff00-\uffef]')
WIDE_LATIN_RE = re.compile(r'[A-ZMW@#%&]')
NARROW_RE = re.compile(r"[ilI1.,:;|!'`()\[\]]")
NO_START_PUNCT = set('，。、；：！？）》】」』”’.,;:!?)]}')


def _finite(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _valid_frame(frame):
    if not isinstance(frame, dict):
        return False
    keys = ('left', 'top', 'width', 'height')
    if not all(_finite(frame.get(k)) for k in keys):
        return False
    return frame['left'] >= 0 and frame['top'] >= 0 and frame['width'] > 0 and frame['height'] > 0


def arrange(rows, box, mode='flow', gap=34, row_gap=20, weights=None):
    if mode not in ('flow', 'lanes', 'matrix', 'stack'):
        raise ValueError('Unsupported layout')
    if not isinstance(rows, list) or not rows or not isinstance(rows[0], list) or not rows[0]:
        raise ValueError('Provide a non-empty matrix of object names')
    n = len(rows[0])
    if any(not isinstance(r, list) or len(r) != n for r in rows):
        raise ValueError('Uneven row lengths')
    if (mode == 'flow' and len(rows) != 1) or (mode == 'stack' and n != 1):
        raise ValueError('Flow uses one row, stack uses one column')
    names = [name for row in rows for name in row]
    if len(set(names)) != len(names) or any(not isinstance(v, str) or not v.strip() for v in names):
        raise ValueError('Object names must be unique, non-empty strings')
    if not all(_finite(v) and v >= 0 for v in (box['left'], box['top'], box['width'], box['height'], gap, row_gap)):
        raise ValueError('Use non-negative coordinates')
    widths = [1] * n if weights is None else list(weights)
    if len(widths) != n or any(not _finite(v) or v <= 0 for v in widths):
        raise ValueError('Provide one positive weight per column')
    usable = box['width'] - gap * (n - 1)
    h = (box['height'] - row_gap * (len(rows) - 1)) / len(rows)
    if usable <= 0 or h <= 0:
        raise ValueError('Insufficient space')
    total = sum(widths)
    items, links = [], []
    for i, row in enumerate(rows):
        x = box['left']
        for j, name in enumerate(row):
            w = widths[j] / total * usable
            items.append({'name': name, 'position': {'left': x, 'top': box['top'] + i * (h + row_gap), 'width': w, 'height': h}})
            x += w + gap
            if j and mode in ('flow', 'lanes'):
                links.append({'from': row[j - 1], 'to': name, 'fromSide': 'right', 'toSide': 'left'})
            if i and mode == 'stack':
                links.append({'from': rows[i - 1][0], 'to': name, 'fromSide': 'bottom', 'toSide': 'top'})
    return {'items': items, 'links': links}


def port(frame, side, offset=0.5):
    if not _valid_frame(frame) or side not in SIDES or not (_finite(offset) and 0 <= offset <= 1):
        raise ValueError('Expected a frame, edge and offset between 0 and 1')
    return {
        'x': frame['left'] + frame['width'] * (0 if side == 'left' else 1 if side == 'right' else offset),
        'y': frame['top'] + frame['height'] * (0 if side == 'top' else 1 if side == 'bottom' else offset),
    }


def place_scene(canvas, box, items, links=None):
    links = [] if links is None else links
    width = canvas.get('width') if isinstance(canvas, dict) else None
    height = canvas.get('height') if isinstance(canvas, dict) else None
    if not _valid_frame(box) or not (_finite(width) and width > 0 and _finite(height) and height > 0):
        raise ValueError('Invalid canvas or target box')
    if not isinstance(items, list) or not items or not isinstance(links, list):
        raise ValueError('Supply scene items and an optional list of explicit links')
    scale = min(box['width'] / width, box['height'] / height)
    left = box['left'] + (box['width'] - width * scale) / 2
    top = box['top'] + (box['height'] - height * scale) / 2

    def map_point(pt):
        if not isinstance(pt, dict) or not (_finite(pt.get('x')) and _finite(pt.get('y'))):
            raise ValueError('Invalid waypoint')
        if pt['x'] < 0 or pt['y'] < 0 or pt['x'] > width or pt['y'] > height:
            raise ValueError('Invalid waypoint outside canvas')
        return {'x': left + pt['x'] * scale, 'y': top + pt['y'] * scale}

    positions = {}
    placed = []
    for entry in items:
        name = entry.get('name')
        p = entry.get('position')
        if not isinstance(name, str) or not name.strip() or name in positions:
            raise ValueError('Use unique scene item names')
        if not _valid_frame(p) or p['left'] + p['width'] > width or p['top'] + p['height'] > height:
            raise ValueError('Scene item outside canvas: ' + name)
        pos = {
            'left': left + scale * p['left'],
            'top': top + scale * p['top'],
            'width': scale * p['width'],
            'height': scale * p['height'],
        }
        positions[name] = pos
        placed.append({'name': name, 'position': pos})

    edges = []
    for edge in links:
        frm, to = edge.get('from'), edge.get('to')
        via = edge.get('via', [])
        if frm not in positions or to not in positions or not isinstance(via, list):
            raise ValueError('Link must refer to known items with optional waypoints')
        pts = [
            port(positions[frm], edge['fromSide'], edge.get('fromOffset', 0.5)),
            *[map_point(pt) for pt in via],
            port(positions[to], edge['toSide'], edge.get('toOffset', 0.5)),
        ]
        edges.append({'from': frm, 'to': to, 'fromSide': edge['fromSide'], 'toSide': edge['toSide'], 'points': pts})
    return {'items': placed, 'links': edges, 'scale': scale}


def _char_advance_em(ch):
    if CJK_RE.match(ch):
        return 1.02
    if ch == ' ':
        return 0.30
    if WIDE_LATIN_RE.match(ch):
        return 0.68
    if NARROW_RE.match(ch):
        return 0.34
    return 0.56


def estimate_text_box(text, font_size_pt, max_width_pt, line_height=1.38, padding_x=8, padding_y=6):
    if not isinstance(text, str) or not (_finite(font_size_pt) and font_size_pt > 0) or not (
            _finite(max_width_pt) and max_width_pt > padding_x * 2):
        raise ValueError('Provide text, positive font_size_pt, and max_width_pt > 2*padding_x')
    usable = max_width_pt - padding_x * 2
    lines = []
    warnings = []
    max_line_w = 0.0
    for para in text.split('\n'):
        if not para:
            lines.append('')
            continue
        cur = ''
        cur_w = 0.0
        para_lines = 0
        for ch in para:
            w = _char_advance_em(ch) * font_size_pt
            if cur and cur_w + w > usable:
                lines.append(cur)
                max_line_w = max(max_line_w, cur_w)
                para_lines += 1
                if ch in NO_START_PUNCT:
                    warnings.append({'issue': 'orphan_punctuation', 'line': len(lines) + 1, 'char': ch})
                cur = '' if ch == ' ' else ch
                cur_w = 0.0 if ch == ' ' else w
            else:
                cur += ch
                cur_w += w
        if cur:
            lines.append(cur)
            max_line_w = max(max_line_w, cur_w)
            trimmed = cur.strip()
            if para_lines > 0 and len(trimmed) <= 2 and all(CJK_RE.match(c) or c in NO_START_PUNCT for c in trimmed):
                warnings.append({'issue': 'orphan_tail', 'line': len(lines), 'text': trimmed})
    est_height = round(len(lines) * font_size_pt * line_height + padding_y * 2, 1)
    return {
        'lines': lines,
        'line_count': len(lines),
        'estimated_width_pt': round(max_line_w + padding_x * 2, 1),
        'estimated_height_pt': est_height,
        'warnings': warnings,
    }


def check_scene(canvas, items, min_margin=0):
    width = canvas.get('width') if isinstance(canvas, dict) else None
    height = canvas.get('height') if isinstance(canvas, dict) else None
    if not (_finite(width) and width > 0 and _finite(height) and height > 0 and _finite(min_margin) and min_margin >= 0):
        raise ValueError('Invalid canvas or min_margin')
    if not isinstance(items, list) or not items:
        raise ValueError('Provide non-empty items')
    by_name = {}
    issues = []
    for it in items:
        if not isinstance(it, dict) or not it.get('name') or not _valid_frame(it.get('position')):
            raise ValueError('Invalid item in check_scene')
        by_name[it['name']] = it
        p = it['position']
        if (p['left'] < min_margin or p['top'] < min_margin or
                p['left'] + p['width'] > width - min_margin or p['top'] + p['height'] > height - min_margin):
            issues.append({'issue': 'out_of_bounds', 'item': it['name']})

    def ancestors(name):
        out = set()
        cur = by_name.get(name, {}).get('parent')
        while cur and cur not in out:
            out.add(cur)
            cur = by_name.get(cur, {}).get('parent')
        return out

    for it in items:
        par_name = it.get('parent')
        if par_name:
            par = by_name.get(par_name)
            if not par:
                issues.append({'issue': 'unknown_parent', 'item': it['name'], 'parent': par_name})
            else:
                c, p = it['position'], par['position']
                if (c['left'] < p['left'] or c['top'] < p['top'] or
                        c['left'] + c['width'] > p['left'] + p['width'] or
                        c['top'] + c['height'] > p['top'] + p['height']):
                    issues.append({'issue': 'parent_overflow', 'item': it['name'], 'parent': par_name})

    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            if a.get('allow_overlap') or b.get('allow_overlap'):
                continue
            if b['name'] in ancestors(a['name']) or a['name'] in ancestors(b['name']):
                continue
            pa, pb = a['position'], b['position']
            ix = min(pa['left'] + pa['width'], pb['left'] + pb['width']) - max(pa['left'], pb['left'])
            iy = min(pa['top'] + pa['height'], pb['top'] + pb['height']) - max(pa['top'], pb['top'])
            if ix > 0.5 and iy > 0.5:
                issues.append({'issue': 'overlap', 'items': [a['name'], b['name']], 'area': round(ix * iy)})
    return {'ok': not issues, 'issues': issues}
