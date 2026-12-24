"""Read standard (transitional) PowerPoint slide parts without unpacking files."""
from collections import Counter
from hashlib import sha256
from posixpath import basename, dirname, join, normpath
from zipfile import ZipFile
from lxml import etree as ET

P = "{http://schemas.openxmlformats.org/presentationml/2006/main}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
DOC = 'ppt/presentation.xml'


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


def objects(root):
    nodes = {}
    for item in root.find(P + 'cSld/' + P + 'spTree'):
        if item.tag not in {P+s for s in ('sp','pic','graphicFrame','grpSp','cxnSp')}:
            continue
        node = item.find('./*/' + P + 'cNvPr')
        if node is not None:
            key = node.get('id')
            require(key and key not in nodes, 'Invalid or duplicate shape ID')
            nodes[key] = node.get('name', '')
    return nodes


def click_groups(root):
    """Read our simple click/with-previous entrance subset, in XML order."""
    names = objects(root)
    groups = []
    for t in root.iter(P + 'cTn'):
        kind = t.get('nodeType')
        if kind == 'clickEffect':
            groups.append([])
        elif kind != 'withEffect' or not groups:
            continue
        target = t.find('.//' + P + 'spTgt')
        if target is not None:
            key = target.get('spid')
            groups[-1].append(names.get(key, '#' + key))
    return groups


def digest(raw):
    return sha256(raw).hexdigest()


def text(root):
    chunks = []
    for para in root.iter(A + 'p'):
        tokens = [node.text or '' if node.tag == A+'t' else '\n'
                  for node in para.iter() if node.tag in (A+'t', A+'br')]
        if tokens:
            chunks.append(''.join(tokens))
    return '\n'.join(chunks)


def one(links, prefix):
    return next((x for x in links.values() if x.startswith(prefix)), None)


def read_page(z, part, n):
    raw = z.read(part)
    root = xml(raw)
    links = relations(z, part)
    layout = one(links, 'ppt/slideLayouts/')
    master = one(relations(z, layout), 'ppt/slideMasters/') if layout else None
    note = one(links, 'ppt/notesSlides/')
    note_raw = z.read(note) if note else b''
    body = []
    if note_raw:
        for shape in xml(note_raw).iter(P+'sp'):
            ph = shape.find('./*/' + P + 'nvPr/' + P + 'ph')
            if ph is None or ph.get('type') == 'body':
                body.append(text(shape))
    fonts = Counter(e.get('typeface') for e in root.iter() if e.get('typeface'))
    colors = Counter(e.get('val') for e in root.iter(A+'srgbClr') if e.get('val'))
    media = sorted(digest(z.read(t)) for t in links.values() if t.startswith('ppt/media/'))
    return dict(page=n, part=part, layout=layout, master=master,
                explicit_fonts=dict(fonts.most_common(8)), explicit_rgb=dict(colors.most_common(8)),
                hidden=root.get('show') in ('0','false','off'), objects=objects(root),
                charts=len(root.findall('.//{*}chart')), tables=len(list(root.iter(A+'tbl'))),
                connectors=len(list(root.iter(P+'cxnSp'))), images=len(list(root.iter(P+'pic'))),
                clicks=click_groups(root), media=media, notes='\n'.join(body),
                text=text(root), structure=digest(raw), notes_xml=digest(note_raw),
                rels=digest(z.read(relpart(part))) if relpart(part) in z.NameToInfo else None)


def read(path):
    with ZipFile(path) as z:
        return [read_page(z, p, i) for i, p in enumerate(slides(z),1)]
