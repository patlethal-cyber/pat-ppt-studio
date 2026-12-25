"""Read standard (transitional) PowerPoint slide parts without unpacking files."""
from collections import Counter
from hashlib import sha256
from math import gcd
from posixpath import basename, dirname, join, normpath
from zipfile import ZipFile
from lxml import etree as ET

P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
P14 = "{http://schemas.microsoft.com/office/powerpoint/2010/main}"
P159 = "{http://schemas.microsoft.com/office/powerpoint/2015/09/main}"
DOC = 'ppt/presentation.xml'
EMU_PER_PT = 12700.0

PRESET_EFFECTS = {
    ('entr', '1'): 'appear',
    ('entr', '2'): 'fly',
    ('entr', '10'): 'fade',
    ('entr', '22'): 'wipe',
    ('exit', '1'): 'disappear',
    ('exit', '10'): 'fade-out',
    ('exit', '22'): 'wipe-out',
}

WIPE_SUBTYPE_DIRS = {'4': 'up', '8': 'right', '1': 'down', '2': 'left'}
FLY_SUBTYPE_DIRS = {'4': 'from_bottom', '8': 'from_left', '1': 'from_top', '2': 'from_right'}


def require(test, message):
    if not test:
        raise ValueError(message)


def xml(raw):
    parser = ET.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    root = ET.fromstring(raw, parser=parser)
    require(not root.getroottree().docinfo.doctype, 'Unexpected DOCTYPE')
    return root


def relpart(part):
    return join(dirname(part), '_rels', basename(part) + '.rels')


def relations(z, part):
    filename = relpart(part)
    if filename not in z.NameToInfo:
        return {}
    return {r.get('Id'): normpath(join(dirname(part), r.get('Target'))).lstrip('/')
            for r in xml(z.read(filename)) if r.get('TargetMode') != 'External'}


def slides(z):
    require(len(z.namelist()) == len(set(z.namelist())), "Duplicate ZIP entry")
    pres = xml(z.read(DOC))
    links = relations(z, DOC)
    ids = pres.findall(P + 'sldIdLst/' + P + 'sldId')
    require(ids, 'Expected a transitional PPTX with slides')
    return [links[s.get(R + 'id')] for s in ids]


def slide_size(z):
    pres = xml(z.read(DOC))
    sz = pres.find(P + 'sldSz')
    if sz is None or not sz.get('cx') or not sz.get('cy'):
        return {'width_pt': None, 'height_pt': None, 'aspect': None}
    cx, cy = int(sz.get('cx')), int(sz.get('cy'))
    w_pt = round(cx / EMU_PER_PT, 2)
    h_pt = round(cy / EMU_PER_PT, 2)
    ratio = w_pt / h_pt if h_pt else 0
    if abs(ratio - 16 / 9) < 0.02:
        aspect = '16:9'
    elif abs(ratio - 4 / 3) < 0.02:
        aspect = '4:3'
    elif abs(ratio - 16 / 10) < 0.02:
        aspect = '16:10'
    else:
        g = gcd(int(round(w_pt)), int(round(h_pt))) or 1
        aspect = f"{int(round(w_pt)) // g}:{int(round(h_pt)) // g}"
    return {'width_pt': w_pt, 'height_pt': h_pt, 'aspect': aspect}


def objects(root):
    nodes = {}
    sp_tree = root.find(P + 'cSld/' + P + 'spTree')
    if sp_tree is None:
        return nodes
    for item in sp_tree:
        if item.tag not in {P + s for s in ('sp', 'pic', 'graphicFrame', 'grpSp', 'cxnSp')}:
            continue
        node = item.find('./*/' + P + 'cNvPr')
        if node is not None:
            key = node.get('id')
            require(key and key not in nodes, 'Invalid or duplicate shape ID')
            nodes[key] = node.get('name', '')
    return nodes


def _extract_xfrm_pt(item):
    xfrm = None
    for path in (P + 'spPr/' + A + 'xfrm', P + 'grpSpPr/' + A + 'xfrm', P + 'xfrm'):
        xfrm = item.find(path)
        if xfrm is not None:
            break
    if xfrm is None:
        return None
    off = xfrm.find(A + 'off')
    ext = xfrm.find(A + 'ext')
    if off is None or ext is None:
        return None
    try:
        left = round(int(off.get('x', '0')) / EMU_PER_PT, 1)
        top = round(int(off.get('y', '0')) / EMU_PER_PT, 1)
        width = round(int(ext.get('cx', '0')) / EMU_PER_PT, 1)
        height = round(int(ext.get('cy', '0')) / EMU_PER_PT, 1)
    except ValueError:
        return None
    return {'left': left, 'top': top, 'width': width, 'height': height}


def shape_geometry(root, canvas_pt=None, tolerance_pt=2.0):
    items = []
    warnings = []
    sp_tree = root.find(P + 'cSld/' + P + 'spTree')
    if sp_tree is None:
        return items, warnings
    w_lim = canvas_pt.get('width_pt') if canvas_pt else None
    h_lim = canvas_pt.get('height_pt') if canvas_pt else None
    for item in sp_tree:
        tag_local = item.tag.split('}')[-1]
        if tag_local not in ('sp', 'pic', 'graphicFrame', 'grpSp', 'cxnSp'):
            continue
        cnv = item.find('./*/' + P + 'cNvPr')
        if cnv is None:
            continue
        name = cnv.get('name', '')
        box = _extract_xfrm_pt(item)
        entry = {
            'id': cnv.get('id'),
            'name': name,
            'kind': tag_local,
            'box_pt': box,
            'characters': len(text(item)),
        }
        items.append(entry)
        if box and w_lim and h_lim:
            right = round(box['left'] + box['width'], 1)
            bottom = round(box['top'] + box['height'], 1)
            if (box['left'] < -tolerance_pt or box['top'] < -tolerance_pt or
                    right > w_lim + tolerance_pt or bottom > h_lim + tolerance_pt):
                warnings.append({
                    'shape': name or '#' + str(cnv.get('id')),
                    'issue': 'out_of_bounds',
                    'box_pt': box,
                    'canvas_pt': {'width': w_lim, 'height': h_lim},
                })
    return items, warnings


def _infer_effect(tn_node):
    pcls = tn_node.get('presetClass') or 'entr'
    pid = tn_node.get('presetID') or ''
    psub = tn_node.get('presetSubtype') or '0'
    effect = PRESET_EFFECTS.get((pcls, pid))
    direction = None
    anim_fx = tn_node.find('.//' + P + 'animEffect')
    if anim_fx is not None:
        flt = anim_fx.get('filter') or ''
        tr = anim_fx.get('transition') or ''
        if flt.startswith('wipe(') and flt.endswith(')'):
            direction = flt[5:-1]
            effect = 'wipe-out' if (tr == 'out' or pcls == 'exit') else 'wipe'
        elif flt == 'fade':
            effect = 'fade-out' if (tr == 'out' or pcls == 'exit') else 'fade'
    if effect is None:
        effect = f'{pcls}:{pid}' if pid else pcls
    if effect in ('wipe', 'wipe-out') and direction is None:
        direction = WIPE_SUBTYPE_DIRS.get(psub)
    elif effect == 'fly' and direction is None:
        direction = FLY_SUBTYPE_DIRS.get(psub)
    return pcls, effect, direction


def click_steps(root):
    """Read entrance/exit animation steps grouped by click trigger, in XML order."""
    names = objects(root)
    groups = []
    for t in root.iter(P + 'cTn'):
        kind = t.get('nodeType')
        if kind == 'clickEffect':
            groups.append([])
            trigger = 'click'
        elif kind == 'withEffect' and groups:
            trigger = 'with'
        elif kind == 'afterEffect' and groups:
            trigger = 'after'
        else:
            continue
        target = t.find('.//' + P + 'spTgt')
        if target is not None:
            key = target.get('spid')
            pcls, effect, direction = _infer_effect(t)
            step = {
                'target': names.get(key, '#' + key),
                'class': pcls,
                'effect': effect,
                'trigger': trigger,
            }
            if direction:
                step['direction'] = direction
            groups[-1].append(step)
    return groups


def click_groups(root):
    """Read target names grouped by click trigger, in XML order."""
    return [[step['target'] for step in group] for group in click_steps(root)]


def slide_transition(root):
    """Detect native slide transition (including PowerPoint p159:morph)."""
    tr = None
    ac = root.find(MC + 'AlternateContent')
    if ac is not None:
        choice = ac.find(MC + 'Choice')
        if choice is not None:
            tr = choice.find(P + 'transition')
        if tr is None:
            fb = ac.find(MC + 'Fallback')
            if fb is not None:
                tr = fb.find(P + 'transition')
    if tr is None:
        tr = root.find(P + 'transition')
    if tr is None:
        return None
    kind = 'none'
    option = None
    for child in tr:
        local = child.tag.split('}')[-1]
        if local == 'sndAc':
            continue
        kind = local
        option = child.get('option') or child.get('dir')
        break
    info = {'type': kind}
    if option:
        info['option'] = option
    dur = tr.get(P14 + 'dur')
    if dur and dur.isdigit():
        info['duration_ms'] = int(dur)
    elif tr.get('spd'):
        info['speed'] = tr.get('spd')
    return info


def _color_hex(node):
    if node is None:
        return None
    srgb = node.find(A + 'srgbClr')
    if srgb is not None and srgb.get('val'):
        return '#' + srgb.get('val').upper()
    sys_clr = node.find(A + 'sysClr')
    if sys_clr is not None and sys_clr.get('lastClr'):
        return '#' + sys_clr.get('lastClr').upper()
    return None


def _font_group(node):
    if node is None:
        return {}
    out = {}
    for key in ('latin', 'ea', 'cs'):
        el = node.find(A + key)
        if el is not None and el.get('typeface'):
            out[key] = el.get('typeface')
    for f in node.findall(A + 'font'):
        if f.get('script') == 'Hans' and f.get('typeface'):
            out.setdefault('hans', f.get('typeface'))
    return out


def extract_theme(z):
    """Extract slide canvas dimensions, theme palette/fonts, and layout placeholders."""
    size = slide_size(z)
    themes = []
    for part in sorted(p for p in z.namelist() if p.startswith('ppt/theme/theme') and p.endswith('.xml')):
        root = xml(z.read(part))
        colors = {}
        clr_scheme = root.find('.//' + A + 'clrScheme')
        if clr_scheme is not None:
            for slot in ('dk1', 'lt1', 'dk2', 'lt2', 'accent1', 'accent2',
                         'accent3', 'accent4', 'accent5', 'accent6', 'hlink', 'folHlink'):
                val = _color_hex(clr_scheme.find(A + slot))
                if val:
                    colors[slot] = val
        fonts = {}
        font_scheme = root.find('.//' + A + 'fontScheme')
        if font_scheme is not None:
            major = _font_group(font_scheme.find(A + 'majorFont'))
            minor = _font_group(font_scheme.find(A + 'minorFont'))
            if major:
                fonts['major'] = major
            if minor:
                fonts['minor'] = minor
        themes.append({
            'part': part,
            'name': root.get('name', ''),
            'colors': colors,
            'fonts': fonts,
        })

    layouts = []
    for part in sorted(p for p in z.namelist() if p.startswith('ppt/slideLayouts/slideLayout') and p.endswith('.xml')):
        root = xml(z.read(part))
        csld = root.find(P + 'cSld')
        name = csld.get('name', '') if csld is not None else ''
        ltype = root.get('type', '')
        links = relations(z, part)
        master = one(links, 'ppt/slideMasters/')
        placeholders = []
        sp_tree = root.find(P + 'cSld/' + P + 'spTree')
        if sp_tree is not None:
            for sp in sp_tree.findall(P + 'sp'):
                ph = sp.find('./' + P + 'nvSpPr/' + P + 'nvPr/' + P + 'ph')
                if ph is None:
                    continue
                cnv = sp.find('./' + P + 'nvSpPr/' + P + 'cNvPr')
                placeholders.append({
                    'type': ph.get('type', 'body'),
                    'idx': ph.get('idx'),
                    'name': cnv.get('name', '') if cnv is not None else '',
                    'box_pt': _extract_xfrm_pt(sp),
                })
        layouts.append({
            'part': part,
            'name': name,
            'type': ltype,
            'master': master,
            'placeholders': placeholders,
        })
    return {'canvas': size, 'themes': themes, 'layouts': layouts}


def digest(raw):
    return sha256(raw).hexdigest()


def text(root):
    chunks = []
    for para in root.iter(A + 'p'):
        tokens = [node.text or '' if node.tag == A + 't' else '\n'
                  for node in para.iter() if node.tag in (A + 't', A + 'br')]
        if tokens:
            chunks.append(''.join(tokens))
    return '\n'.join(chunks)


def one(links, prefix):
    return next((x for x in links.values() if x.startswith(prefix)), None)


def read_page(z, part, n, canvas_pt=None, include_geometry=False):
    raw = z.read(part)
    root = xml(raw)
    links = relations(z, part)
    layout = one(links, 'ppt/slideLayouts/')
    master = one(relations(z, layout), 'ppt/slideMasters/') if layout else None
    note = one(links, 'ppt/notesSlides/')
    note_raw = z.read(note) if note else b''
    body = []
    if note_raw:
        for shape in xml(note_raw).iter(P + 'sp'):
            ph = shape.find('./*/' + P + 'nvPr/' + P + 'ph')
            if ph is None or ph.get('type') == 'body':
                body.append(text(shape))
    fonts = Counter(e.get('typeface') for e in root.iter() if e.get('typeface'))
    colors = Counter(e.get('val') for e in root.iter(A + 'srgbClr') if e.get('val'))
    media = sorted(digest(z.read(t)) for t in links.values() if t.startswith('ppt/media/'))
    steps = click_steps(root)
    page = dict(
        page=n, part=part, layout=layout, master=master,
        explicit_fonts=dict(fonts.most_common(8)), explicit_rgb=dict(colors.most_common(8)),
        hidden=root.get('show') in ('0', 'false', 'off'), objects=objects(root),
        charts=len(root.findall('.//{*}chart')), tables=len(list(root.iter(A + 'tbl'))),
        connectors=len(list(root.iter(P + 'cxnSp'))), images=len(list(root.iter(P + 'pic'))),
        clicks=[[s['target'] for s in g] for g in steps],
        click_steps=steps,
        transition=slide_transition(root),
        media=media, notes='\n'.join(body),
        text=text(root), structure=digest(raw), notes_xml=digest(note_raw),
        rels=digest(z.read(relpart(part))) if relpart(part) in z.NameToInfo else None,
    )
    if include_geometry:
        geom, warnings = shape_geometry(root, canvas_pt)
        page['geometry'] = geom
        page['bounds_warnings'] = warnings
    return page


def read(path, include_geometry=False):
    with ZipFile(path) as z:
        canvas_pt = slide_size(z) if include_geometry else None
        return [read_page(z, p, i, canvas_pt=canvas_pt, include_geometry=include_geometry)
                for i, p in enumerate(slides(z), 1)]
