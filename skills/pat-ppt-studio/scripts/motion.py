"""Add a small set of native fade-in sequences to previously static slides."""
from collections import Counter
from itertools import count
import argparse
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile, BadZipFile
from lxml import etree as ET
from deck import load_json
from package import P, require, xml, slides, objects, click_groups


def add(parent, tag, **attrs):
    return ET.SubElement(parent, P + tag, **attrs)


def delay(node, value='0'):
    add(add(node, 'stCondLst'), 'cond', delay=value)


def make_timing(clicks, ids, milliseconds):
    seq_ids = count(1)

    def tn(parent, **options):
        return add(parent, 'cTn', id=str(next(seq_ids)), **options)

    def parallel(parent, wait='0', **attrs):
        node = tn(add(parent, 'par'), fill='hold', **attrs)
        delay(node, wait)
        return add(node, 'childTnLst')

    timing = ET.Element(P+'timing')
    root = tn(add(add(timing, 'tnLst'), 'par'), dur='indefinite',
              restart='never', nodeType='tmRoot')
    seq = add(add(root, 'childTnLst'), 'seq', concurrent='1', nextAc='seek')
    main = add(tn(seq, dur='indefinite', nodeType='mainSeq'), 'childTnLst')
    for group in clicks:
        step = parallel(parallel(main,'indefinite'))
        for j, name in enumerate(group):
            fx = parallel(step, presetID='10', presetClass='entr', presetSubtype='0',
                          nodeType='clickEffect' if j==0 else 'withEffect')
            setter = add(fx,'set')
            behavior = add(setter,'cBhvr')
            delay(tn(behavior, dur='1', fill='hold'))
            add(add(behavior,'tgtEl'),'spTgt', spid=ids[name])
            add(add(behavior,'attrNameLst'),'attrName').text = 'style.visibility'
            add(add(setter,'to'),'strVal',val='visible')
            fade = add(fx,'animEffect',transition='in',filter='fade')
            anim = add(fade,'cBhvr')
            tn(anim,dur=str(milliseconds))
            add(add(anim,'tgtEl'),'spTgt',spid=ids[name])
    for label, evt in [('prevCondLst','onPrev'),('nextCondLst','onNext')]:
        cond = add(add(seq,label),'cond',evt=evt,delay='0')
        add(add(cond,'tgtEl'),'sldTgt')
    return timing


def prepare(root, plan):
    require(isinstance(plan,dict) and set(plan) <= {'clicks','duration_ms'},
            'Unknown animation options')
    require(root.find(P+'timing') is None and not root.findall('.//'+P+'timing'),
            'Existing timeline: preserve it, or use a separately approved static source')
    clicks = plan['clicks']
    ms = plan.get('duration_ms',320)
    require(type(ms) is int and 80 <= ms <= 4000,'Expected 80..4000 milliseconds')
    require(isinstance(clicks,list) and clicks,'Expected at least one click')
    names = objects(root)
    freq = Counter(names.values())
    targets = {}
    for row in clicks:
        require(isinstance(row,list) and row, 'Every click must have targets')
        for name in row:
            require(isinstance(name,str) and name.strip(), 'Empty target')
            require(freq[name]==1, f'Missing or ambiguous top-level object: {name}')
            require(name not in targets, f'Repeated target: {name}')
            targets[name] = next(k for k,v in names.items() if v==name)
    anim = make_timing(clicks,targets,ms)
    ext = root.find(P+'extLst')
    root.insert(root.index(ext) if ext is not None else len(root),anim)
    require(click_groups(root)==clicks, 'Click compilation mismatch')
    return ET.tostring(root,encoding='UTF-8',xml_declaration=True,standalone=True)


def apply(source, plan, output):
    require(set(plan)=={'pages'} and isinstance(plan['pages'],dict) and plan['pages'],
            'Provide a non-empty pages mapping')
    require(Path(output).suffix.lower()=='.pptx','Use a new .pptx file')
    require(not Path(output).exists(), 'Will not overwrite a file')
    data = BytesIO()
    with ZipFile(source) as z:
        require(not any(p.lower().startswith('_xmlsignatures/') for p in z.namelist()),
                'Signed deck: edit an unsigned copy')
        parts = slides(z)
        patches = {}
        for key, page in plan['pages'].items():
            require(str(int(key))==key and 1 <= int(key) <= len(parts),'Invalid page '+key)
            part = parts[int(key)-1]
            patches[part] = prepare(xml(z.read(part)),page)
        with ZipFile(data,'w') as out:
            for item in z.infolist():
                out.writestr(item,patches[item.filename] if item.filename in patches else z.read(item))
    with ZipFile(data) as archive:
        require(archive.testzip() is None, 'Damaged output')
        for key, page in plan['pages'].items():
            root = xml(archive.read(parts[int(key)-1]))
            require(click_groups(root)==page['clicks'], 'Saved sequence differs from plan')
    with Path(output).open('xb') as dest:
        dest.write(data.getbuffer())


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['apply'])
    parser.add_argument('source')
    parser.add_argument('plan')
    parser.add_argument('output')
    args=parser.parse_args()
    try:
        apply(args.source,load_json(args.plan),args.output)
    except (OSError,ValueError,TypeError,KeyError,ET.XMLSyntaxError,BadZipFile) as exc:
        parser.error(str(exc))
