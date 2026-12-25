"""Apply native PowerPoint click animations & Morph transitions, and build click-frame preview decks."""
import argparse
from collections import Counter
from copy import deepcopy
from io import BytesIO
from itertools import count
from pathlib import Path
from posixpath import basename
from zipfile import ZipFile, BadZipFile
from lxml import etree as ET

from deck import load_json
from package import (
    MC, P, P14, P159, R,
    click_groups, click_steps, objects, relpart, require, slide_transition, slides, xml,
)

CT_NS = "{http://schemas.openxmlformats.org/package/2006/content-types}"
REL_NS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
SLIDE_REL_TYPE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide"
SLIDE_CONTENT_TYPE = "application/vnd.openxmlformats-officedocument.presentationml.slide+xml"

WIPE_DIRS = {'up': '4', 'right': '8', 'down': '1', 'left': '2'}
FLY_DIRS = {
    'from_bottom': ('4', None, '1+#ppt_h/2'),
    'from_top': ('1', None, '0-#ppt_h/2'),
    'from_left': ('8', '0-#ppt_w/2', None),
    'from_right': ('2', '1+#ppt_w/2', None),
}
ENTR_EFFECTS = {'fade', 'wipe', 'appear', 'fly'}
EXIT_EFFECTS = {'fade-out', 'disappear', 'wipe-out'}
ALL_EFFECTS = ENTR_EFFECTS | EXIT_EFFECTS


def add(parent, tag, **attrs):
    return ET.SubElement(parent, P + tag, **attrs)


def delay(node, value='0'):
    add(add(node, 'stCondLst'), 'cond', delay=str(value))


def _normalize_step(raw, index, default_ms):
    if isinstance(raw, str):
        spec = {'target': raw}
    elif isinstance(raw, dict):
        spec = dict(raw)
    else:
        raise ValueError('Each animation entry must be an object name or spec dict')
    allowed = {'target', 'effect', 'direction', 'duration_ms', 'delay_ms', 'trigger'}
    require(set(spec) <= allowed and 'target' in spec, 'Unknown or missing animation step field')
    target = spec['target']
    require(isinstance(target, str) and target.strip(), 'Empty target')
    effect = spec.get('effect', 'fade')
    require(effect in ALL_EFFECTS, f'Unsupported effect: {effect}')
    ms = spec.get('duration_ms', default_ms)
    require(type(ms) is int and 80 <= ms <= 4000, 'Expected 80..4000 milliseconds')
    wait_ms = spec.get('delay_ms', 0)
    require(type(wait_ms) is int and 0 <= wait_ms <= 10000, 'Expected 0..10000 delay_ms')
    default_trigger = 'click' if index == 0 else 'with'
    trigger = spec.get('trigger', default_trigger)
    if index == 0:
        require(trigger == 'click', 'First item in a click group must use trigger="click"')
    else:
        require(trigger in ('with', 'after'), 'Subsequent items in a click group must use trigger="with" or "after"')
    direction = spec.get('direction')
    if effect in ('wipe', 'wipe-out'):
        direction = direction or 'right'
        require(direction in WIPE_DIRS, f'Unsupported wipe direction: {direction}')
    elif effect == 'fly':
        direction = direction or 'from_bottom'
        require(direction in FLY_DIRS, f'Unsupported fly direction: {direction}')
    else:
        require(direction is None, f'Effect {effect} does not accept direction')
    return {
        'target': target,
        'effect': effect,
        'class': 'exit' if effect in EXIT_EFFECTS else 'entr',
        'direction': direction,
        'duration_ms': ms,
        'delay_ms': wait_ms,
        'trigger': trigger,
    }


def _normalize_transition(raw):
    if isinstance(raw, str):
        spec = {'type': raw}
    elif isinstance(raw, dict):
        spec = dict(raw)
    else:
        raise ValueError('Transition must be a string or dict')
    require(set(spec) <= {'type', 'duration_ms', 'option'}, 'Unknown transition option')
    ttype = spec.get('type')
    require(ttype in ('morph', 'fade', 'wipe'), f'Unsupported transition: {ttype}')
    dur = spec.get('duration_ms', 700)
    require(type(dur) is int and 100 <= dur <= 5000, 'Expected transition duration_ms in 100..5000')
    option = spec.get('option')
    if ttype == 'morph':
        option = option or 'byObject'
        require(option in ('byObject', 'byWord', 'byChar'), f'Unsupported morph option: {option}')
    elif ttype == 'wipe':
        option = option or 'l'
        require(option in ('l', 'r', 'u', 'd'), f'Unsupported wipe transition option: {option}')
    else:
        require(option is None, 'Fade transition does not take option')
    return {'type': ttype, 'duration_ms': dur, 'option': option}


def _add_visibility_set(parent, tn_fn, spid, val, wait='0'):
    setter = add(parent, 'set')
    behavior = add(setter, 'cBhvr')
    delay(tn_fn(behavior, dur='1', fill='hold'), wait)
    add(add(behavior, 'tgtEl'), 'spTgt', spid=spid)
    add(add(behavior, 'attrNameLst'), 'attrName').text = 'style.visibility'
    add(add(setter, 'to'), 'strVal', val=val)


def make_timing(normalized_clicks, ids):
    seq_ids = count(1)

    def tn(parent, **options):
        return add(parent, 'cTn', id=str(next(seq_ids)), **options)

    def parallel(parent, wait='0', **attrs):
        node = tn(add(parent, 'par'), fill='hold', **attrs)
        delay(node, wait)
        return add(node, 'childTnLst')

    timing = ET.Element(P + 'timing')
    root = tn(add(add(timing, 'tnLst'), 'par'), dur='indefinite',
              restart='never', nodeType='tmRoot')
    seq = add(add(root, 'childTnLst'), 'seq', concurrent='1', nextAc='seek')
    main = add(tn(seq, dur='indefinite', nodeType='mainSeq'), 'childTnLst')

    trigger_map = {'click': 'clickEffect', 'with': 'withEffect', 'after': 'afterEffect'}

    for group in normalized_clicks:
        step = parallel(parallel(main, 'indefinite'))
        for item in group:
            spid = ids[item['target']]
            eff = item['effect']
            pcls = item['class']
            ms = item['duration_ms']
            wait = str(item['delay_ms'])
            ntype = trigger_map[item['trigger']]

            if eff == 'fade':
                fx = parallel(step, wait, presetID='10', presetClass='entr', presetSubtype='0', nodeType=ntype)
                _add_visibility_set(fx, tn, spid, 'visible')
                ae = add(fx, 'animEffect', transition='in', filter='fade')
                bh = add(ae, 'cBhvr')
                tn(bh, dur=str(ms))
                add(add(bh, 'tgtEl'), 'spTgt', spid=spid)
            elif eff == 'appear':
                fx = parallel(step, wait, presetID='1', presetClass='entr', presetSubtype='0', nodeType=ntype)
                _add_visibility_set(fx, tn, spid, 'visible')
            elif eff == 'wipe':
                sub = WIPE_DIRS[item['direction']]
                fx = parallel(step, wait, presetID='22', presetClass='entr', presetSubtype=sub, nodeType=ntype)
                _add_visibility_set(fx, tn, spid, 'visible')
                ae = add(fx, 'animEffect', transition='in', filter=f"wipe({item['direction']})")
                bh = add(ae, 'cBhvr')
                tn(bh, dur=str(ms))
                add(add(bh, 'tgtEl'), 'spTgt', spid=spid)
            elif eff == 'fly':
                sub, fx_x, fx_y = FLY_DIRS[item['direction']]
                fx = parallel(step, wait, presetID='2', presetClass='entr', presetSubtype=sub, nodeType=ntype)
                _add_visibility_set(fx, tn, spid, 'visible')
                for attr_name, start_expr, end_expr in (
                    ('ppt_x', fx_x, '#ppt_x'),
                    ('ppt_y', fx_y, '#ppt_y'),
                ):
                    if start_expr is None:
                        continue
                    anim = add(fx, 'anim', calcmode='lin', valueType='num')
                    bh = add(anim, 'cBhvr', additive='base')
                    tn(bh, dur=str(ms), decel='100000')
                    add(add(bh, 'tgtEl'), 'spTgt', spid=spid)
                    add(add(bh, 'attrNameLst'), 'attrName').text = attr_name
                    tav_lst = add(anim, 'tavLst')
                    t0 = add(tav_lst, 'tav', tm='0')
                    add(add(t0, 'val'), 'strVal', val=start_expr)
                    t1 = add(tav_lst, 'tav', tm='100000')
                    add(add(t1, 'val'), 'strVal', val=end_expr)
            elif eff == 'fade-out':
                fx = parallel(step, wait, presetID='10', presetClass='exit', presetSubtype='0', nodeType=ntype)
                ae = add(fx, 'animEffect', transition='out', filter='fade')
                bh = add(ae, 'cBhvr')
                tn(bh, dur=str(ms))
                add(add(bh, 'tgtEl'), 'spTgt', spid=spid)
                _add_visibility_set(fx, tn, spid, 'hidden', wait=str(max(1, ms - 1)))
            elif eff == 'wipe-out':
                sub = WIPE_DIRS[item['direction']]
                fx = parallel(step, wait, presetID='22', presetClass='exit', presetSubtype=sub, nodeType=ntype)
                ae = add(fx, 'animEffect', transition='out', filter=f"wipe({item['direction']})")
                bh = add(ae, 'cBhvr')
                tn(bh, dur=str(ms))
                add(add(bh, 'tgtEl'), 'spTgt', spid=spid)
                _add_visibility_set(fx, tn, spid, 'hidden', wait=str(max(1, ms - 1)))
            elif eff == 'disappear':
                fx = parallel(step, wait, presetID='1', presetClass='exit', presetSubtype='0', nodeType=ntype)
                _add_visibility_set(fx, tn, spid, 'hidden')

    for label, evt in [('prevCondLst', 'onPrev'), ('nextCondLst', 'onNext')]:
        cond = add(add(seq, label), 'cond', evt=evt, delay='0')
        add(add(cond, 'tgtEl'), 'sldTgt')
    return timing


def _make_transition_element(spec):
    dur = str(spec['duration_ms'])
    if spec['type'] == 'morph':
        ac = ET.Element(MC + 'AlternateContent', nsmap={'mc': MC[1:-1]})
        ch = ET.SubElement(ac, MC + 'Choice', Requires='p159', nsmap={'p159': P159[1:-1]})
        tr = ET.SubElement(ch, P + 'transition', spd='med', nsmap={'p14': P14[1:-1]})
        tr.set(P14 + 'dur', dur)
        ET.SubElement(tr, P159 + 'morph', option=spec['option'])
        fb = ET.SubElement(ac, MC + 'Fallback')
        tr_fb = ET.SubElement(fb, P + 'transition', spd='med')
        ET.SubElement(tr_fb, P + 'fade')
        return ac
    tr = ET.Element(P + 'transition', spd='med', nsmap={'p14': P14[1:-1]})
    tr.set(P14 + 'dur', dur)
    if spec['type'] == 'fade':
        ET.SubElement(tr, P + 'fade')
    elif spec['type'] == 'wipe':
        ET.SubElement(tr, P + 'wipe', dir=spec['option'])
    return tr


def _remove_existing_transitions(root):
    for child in list(root):
        if child.tag == P + 'transition':
            root.remove(child)
        elif child.tag == MC + 'AlternateContent' and child.find('.//' + P + 'transition') is not None:
            root.remove(child)


def prepare(root, plan):
    require(isinstance(plan, dict) and set(plan) <= {'clicks', 'duration_ms', 'transition', 'replace'},
            'Unknown animation options')
    require('clicks' in plan or 'transition' in plan,
            'Specify clicks and/or transition for each animated page')
    replace = plan.get('replace', False)
    require(type(replace) is bool, 'replace must be boolean')

    expected_groups = None
    if 'clicks' in plan:
        has_timing = root.find(P + 'timing') is not None or bool(root.findall('.//' + P + 'timing'))
        if has_timing:
            require(replace, 'Existing timeline: preserve it, or set "replace": true on an approved copy')
            for node in list(root.findall(P + 'timing')):
                root.remove(node)
        raw_clicks = plan['clicks']
        ms = plan.get('duration_ms', 320)
        require(type(ms) is int and 80 <= ms <= 4000, 'Expected 80..4000 milliseconds')
        require(isinstance(raw_clicks, list) and raw_clicks, 'Expected at least one click')
        names = objects(root)
        freq = Counter(names.values())
        targets = {}
        seen_entr = {}
        seen_exit = set()
        normalized = []
        for click_idx, row in enumerate(raw_clicks):
            require(isinstance(row, list) and row, 'Every click must have targets')
            norm_row = []
            for j, entry in enumerate(row):
                step = _normalize_step(entry, j, ms)
                name = step['target']
                require(freq[name] == 1, f'Missing or ambiguous top-level object: {name}')
                if step['class'] == 'entr':
                    require(name not in seen_entr, f'Repeated target entrance: {name}')
                    require(name not in seen_exit, f'Target cannot enter after exiting: {name}')
                    seen_entr[name] = click_idx
                else:
                    require(name not in seen_exit, f'Repeated target exit: {name}')
                    seen_exit.add(name)
                targets[name] = next(k for k, v in names.items() if v == name)
                norm_row.append(step)
            normalized.append(norm_row)
        anim = make_timing(normalized, targets)
        ext = root.find(P + 'extLst')
        root.insert(root.index(ext) if ext is not None else len(root), anim)
        expected_groups = [[s['target'] for s in g] for g in normalized]
        require(click_groups(root) == expected_groups, 'Click compilation mismatch')

    if 'transition' in plan:
        if slide_transition(root) is not None:
            require(replace, 'Existing transition: preserve it, or set "replace": true on an approved copy')
            _remove_existing_transitions(root)
        tr_spec = _normalize_transition(plan['transition'])
        tr_el = _make_transition_element(tr_spec)
        idx_ins = 1
        for k, child in enumerate(root):
            if child.tag in (P + 'cSld', P + 'clrMapOvr'):
                idx_ins = k + 1
        root.insert(idx_ins, tr_el)
        actual_tr = slide_transition(root)
        require(actual_tr and actual_tr.get('type') == tr_spec['type'], 'Transition compilation mismatch')

    return ET.tostring(root, encoding='UTF-8', xml_declaration=True, standalone=True), expected_groups


def apply(source, plan, output):
    require(set(plan) == {'pages'} and isinstance(plan['pages'], dict) and plan['pages'],
            'Provide a non-empty pages mapping')
    require(Path(output).suffix.lower() == '.pptx', 'Use a new .pptx file')
    require(not Path(output).exists(), 'Will not overwrite a file')
    data = BytesIO()
    expected = {}
    with ZipFile(source) as z:
        require(not any(p.lower().startswith('_xmlsignatures/') for p in z.namelist()),
                'Signed deck: edit an unsigned copy')
        parts = slides(z)
        patches = {}
        for key, page in plan['pages'].items():
            require(str(int(key)) == key and 1 <= int(key) <= len(parts), 'Invalid page ' + key)
            part = parts[int(key) - 1]
            patched_xml, groups = prepare(xml(z.read(part)), page)
            patches[part] = patched_xml
            expected[key] = (groups, page.get('transition'))
        with ZipFile(data, 'w') as out:
            for item in z.infolist():
                out.writestr(item, patches[item.filename] if item.filename in patches else z.read(item))
    with ZipFile(data) as archive:
        require(archive.testzip() is None, 'Damaged output')
        for key, (groups, tr) in expected.items():
            root = xml(archive.read(parts[int(key) - 1]))
            if groups is not None:
                require(click_groups(root) == groups, 'Saved sequence differs from plan')
            if tr is not None:
                want_type = tr if isinstance(tr, str) else tr.get('type')
                actual = slide_transition(root)
                require(actual and actual.get('type') == want_type, 'Saved transition differs from plan')
    with Path(output).open('xb') as dest:
        dest.write(data.getbuffer())


def _strip_shapes_and_timing(slide_root, hidden_names):
    clone = deepcopy(slide_root)
    for node in list(clone.findall(P + 'timing')):
        clone.remove(node)
    _remove_existing_transitions(clone)
    sp_tree = clone.find(P + 'cSld/' + P + 'spTree')
    if sp_tree is not None:
        for item in list(sp_tree):
            if item.tag not in {P + s for s in ('sp', 'pic', 'graphicFrame', 'grpSp', 'cxnSp')}:
                continue
            cnv = item.find('./*/' + P + 'cNvPr')
            if cnv is not None and cnv.get('name', '') in hidden_names:
                sp_tree.remove(item)
    return ET.tostring(clone, encoding='UTF-8', xml_declaration=True, standalone=True)


def build_storyboard_deck(source, page_num, output):
    """Expand one animated slide into Frame 0 + Click 1..N static slides for visual inspection."""
    require(Path(output).suffix.lower() == '.pptx', 'Use a new .pptx file')
    require(not Path(output).exists(), 'Will not overwrite a file')
    with ZipFile(source) as z:
        parts = slides(z)
        require(1 <= page_num <= len(parts), f'Invalid page number: {page_num}')
        src_part = parts[page_num - 1]
        src_root = xml(z.read(src_part))
        steps = click_steps(src_root)
        require(steps, f'Slide {page_num} has no readable click animation sequence')

        # Compute hidden sets per frame: Frame 0 hides all objects with an entrance animation.
        all_entr = {s['target'] for g in steps for s in g if s['class'] == 'entr'}
        hidden = set(all_entr)
        states = [('Frame 00 / Initial', set(hidden))]
        for idx, group in enumerate(steps, 1):
            for s in group:
                if s['class'] == 'entr':
                    hidden.discard(s['target'])
                elif s['class'] == 'exit':
                    hidden.add(s['target'])
            summary = ', '.join(s['target'] for s in group[:2])
            if len(group) > 2:
                summary += f' +{len(group) - 2}'
            states.append((f'Click {idx:02d} / {summary}', set(hidden)))

        pres_root = xml(z.read('ppt/presentation.xml'))
        pres_rels = xml(z.read('ppt/_rels/presentation.xml.rels'))
        ct_root = xml(z.read('[Content_Types].xml'))

        # Find highest existing rId and sldId and slide index
        existing_rids = {r.get('Id') for r in pres_rels}
        rid_num = 1
        for r in existing_rids:
            if r and r.startswith('rId') and r[3:].isdigit():
                rid_num = max(rid_num, int(r[3:]) + 1)

        sld_id_lst = pres_root.find(P + 'sldIdLst')
        for child in list(sld_id_lst):
            sld_id_lst.remove(child)

        # Remove old slide rels from presentation.xml.rels & slide/notes overrides from [Content_Types].xml
        old_slide_parts = set(parts)
        note_parts = {p for p in z.namelist() if p.startswith('ppt/notesSlides/')}
        for rel in list(pres_rels):
            if rel.get('Type') == SLIDE_REL_TYPE:
                pres_rels.remove(rel)
        for ov in list(ct_root):
            part_name = ov.get('PartName', '').lstrip('/')
            if ov.tag == CT_NS + 'Override' and (part_name in old_slide_parts or part_name in note_parts):
                ct_root.remove(ov)

        src_rels_part = relpart(src_part)
        src_rels_root = None
        if src_rels_part in z.NameToInfo:
            # Strip notesSlide/comment rels: OOXML forbids multiple cloned slides sharing one notesSlide.
            src_rels_root = xml(z.read(src_rels_part))
            for rel in list(src_rels_root):
                rtype = (rel.get('Type') or '').lower()
                if rtype.endswith('/notesslide') or rtype.endswith('/comments') or rtype.endswith('/threadedcomments'):
                    src_rels_root.remove(rel)

        # Track existing chart & embedding indices so cloned frames get independent OPC parts.
        chart_indices = []
        for p in z.namelist():
            if p.startswith('ppt/charts/chart') and p.endswith('.xml'):
                stem = p[len('ppt/charts/chart'):-4]
                if stem.isdigit():
                    chart_indices.append(int(stem))
        next_chart_num = max(chart_indices, default=0) + 1
        next_embed_num = sum(1 for p in z.namelist() if p.startswith('ppt/embeddings/')) + 1

        new_entries = {}
        labels = []
        for idx, (label, hidden_set) in enumerate(states, 1):
            labels.append(label)
            new_part = f'ppt/slides/slide{idx}.xml'
            new_rel_id = f'rId{rid_num}'
            rid_num += 1
            ET.SubElement(sld_id_lst, P + 'sldId', id=str(255 + idx), **{R + 'id': new_rel_id})
            ET.SubElement(pres_rels, REL_NS + 'Relationship',
                          Id=new_rel_id, Type=SLIDE_REL_TYPE, Target=f'slides/slide{idx}.xml')
            ET.SubElement(ct_root, CT_NS + 'Override',
                          PartName='/' + new_part, ContentType=SLIDE_CONTENT_TYPE)
            new_entries[new_part] = _strip_shapes_and_timing(src_root, hidden_set)
            if src_rels_root is not None:
                frame_rels = deepcopy(src_rels_root)
                if idx > 1:
                    for rel in frame_rels:
                        if (rel.get('Type') or '').lower().endswith('/chart'):
                            tgt = rel.get('Target', '')
                            old_chart = ('ppt/' + tgt.lstrip('./')) if tgt.startswith('../') else ('ppt/slides/' + tgt)
                            if old_chart in z.NameToInfo:
                                new_chart = f'ppt/charts/chart{next_chart_num}.xml'
                                next_chart_num += 1
                                new_entries[new_chart] = z.read(old_chart)
                                old_chart_rels = relpart(old_chart)
                                if old_chart_rels in z.NameToInfo:
                                    cr_root = xml(z.read(old_chart_rels))
                                    for crel in cr_root:
                                        ctgt = crel.get('Target', '')
                                        if ctgt.startswith('../embeddings/'):
                                            old_emb = 'ppt/' + ctgt.lstrip('./')
                                            if old_emb in z.NameToInfo:
                                                ext = Path(old_emb).suffix or '.xlsx'
                                                new_emb = f'ppt/embeddings/chart_sheet_{next_embed_num}{ext}'
                                                next_embed_num += 1
                                                new_entries[new_emb] = z.read(old_emb)
                                                crel.set('Target', '../embeddings/' + basename(new_emb))
                                    new_entries[relpart(new_chart)] = ET.tostring(
                                        cr_root, encoding='UTF-8', xml_declaration=True, standalone=True)
                                ET.SubElement(
                                    ct_root, CT_NS + 'Override',
                                    PartName='/' + new_chart,
                                    ContentType='application/vnd.openxmlformats-officedocument.drawingml.chart+xml',
                                )
                                rel.set('Target', '../charts/' + basename(new_chart))
                new_entries[f'ppt/slides/_rels/slide{idx}.xml.rels'] = ET.tostring(
                    frame_rels, encoding='UTF-8', xml_declaration=True, standalone=True)

        new_entries['ppt/presentation.xml'] = ET.tostring(
            pres_root, encoding='UTF-8', xml_declaration=True, standalone=True)
        new_entries['ppt/_rels/presentation.xml.rels'] = ET.tostring(
            pres_rels, encoding='UTF-8', xml_declaration=True, standalone=True)
        new_entries['[Content_Types].xml'] = ET.tostring(
            ct_root, encoding='UTF-8', xml_declaration=True, standalone=True)

        skip = set(old_slide_parts) | {relpart(p) for p in old_slide_parts} | note_parts
        buf = BytesIO()
        with ZipFile(buf, 'w') as out:
            for item in z.infolist():
                if item.filename in skip or item.filename in new_entries:
                    continue
                out.writestr(item, z.read(item.filename))
            for fn, raw in new_entries.items():
                out.writestr(fn, raw)

    with Path(output).open('xb') as dest:
        dest.write(buf.getbuffer())
    return labels


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='action', required=True)

    p_apply = subs.add_parser('apply', help='Apply native click animations and/or slide transitions')
    p_apply.add_argument('source')
    p_apply.add_argument('plan')
    p_apply.add_argument('output')

    p_prev = subs.add_parser('preview-deck', help='Expand an animated slide into Frame 0..N static slides')
    p_prev.add_argument('source')
    p_prev.add_argument('page', type=int)
    p_prev.add_argument('output')

    args = parser.parse_args()
    try:
        if args.action == 'apply':
            apply(args.source, load_json(args.plan), args.output)
        else:
            labels = build_storyboard_deck(args.source, args.page, args.output)
            for lbl in labels:
                print(lbl)
    except (OSError, ValueError, TypeError, KeyError, ET.XMLSyntaxError, BadZipFile) as exc:
        parser.error(str(exc))
