"""Inspect, compare, audit and check local PPTX files. All operations are read-only."""
import argparse
from collections import Counter
import json
import re
import sys
from pathlib import Path
from zipfile import ZipFile, BadZipFile
from lxml import etree as ET
from package import extract_theme, read, require, slide_size, slides, text, xml

MARKS = re.compile(r'TODO\b|FIXME\b|TBD\b|待替换|此处换图|本轮修改|制作批注|占位符|'
                   r'insert (?:text|image) here|file:/+|/Users/|[a-z]:\\Users\\', re.I)

PAGE_RULE_KEYS = {
    'contains', 'forbid', 'clicks', 'min_clicks', 'max_clicks',
    'images', 'min_images', 'tables', 'min_tables', 'charts', 'min_charts',
    'hidden', 'notes', 'transition',
}

# Match meaningful CJK or mixed clauses for in-slide echo repetition detection
CLAUSE_RE = re.compile(r'[\u4e00-\u9fffA-Za-z0-9%–\-]{6,}')


def load_json(path):
    data = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    require(isinstance(data, dict), 'Expected a JSON object')
    return data


def scan(path):
    findings = []
    with ZipFile(path) as z:
        for part in z.namelist():
            if not part.endswith('.xml'):
                continue
            if part.startswith(('ppt/comments/', 'ppt/threadedComments/')):
                findings.append({'part': part, 'issue': 'comment part'})
            if not part.startswith(('ppt/', 'docProps/')):
                continue
            doc = xml(z.read(part))
            material = [text(doc)] + [a for node in doc.iter() for a in node.attrib.values()]
            if part.startswith('docProps/'):
                material.extend(doc.itertext())
            for match in sorted(set(MARKS.findall('\n'.join(material)))):
                findings.append({'part': part, 'issue': match})
    return findings


def inspect(path, names=False, theme=False, geometry=False):
    rows = read(path, include_geometry=geometry)
    for page in rows:
        for key in ['structure', 'notes_xml', 'rels', 'media']:
            page.pop(key)
        page['has_notes'] = bool(page.pop('notes').strip())
        page['characters'] = len(page.pop('text'))
        if not names:
            page.pop('objects')
            page.pop('click_steps')
            page['clicks'] = len(page['clicks'])
    result = {'pages': rows, 'review': scan(path)}
    if theme:
        with ZipFile(path) as z:
            result['theme'] = extract_theme(z)
    return result, []


def compare(old, new, only=None, lock_text=False):
    a, b = read(old), read(new)
    if len(a) != len(b):
        return {'lengths': [len(a), len(b)]}, ['Align inserted or removed pages by content first']
    keys = ['text', 'structure', 'notes', 'notes_xml', 'media', 'hidden',
            'clicks', 'click_steps', 'transition', 'rels', 'layout', 'master']
    changes = {key: [x['page'] for x, y in zip(a, b) if x[key] != y[key]] for key in keys}
    issues = []
    if lock_text and changes['text']:
        issues.append('Text changed on pages ' + str(changes['text']))
    if only is not None:
        allowed = {int(v) for v in only.split(',')}
        require(allowed <= set(range(1, len(a) + 1)), 'Unknown allowed page')
        extra = set().union(*changes.values()) - allowed
        if extra:
            issues.append('Review changes outside scope ' + str(sorted(extra)))
    return {'by_position': changes}, issues


def _find_in_slide_echoes(slide_root):
    """Detect the same 6+ char phrase repeated across >= 3 distinct top-level shapes on one slide."""
    from package import P
    sp_tree = slide_root.find(P + 'cSld/' + P + 'spTree')
    if sp_tree is None:
        return []
    shape_chunks = []
    for item in sp_tree:
        if item.tag.split('}')[-1] not in ('sp', 'pic', 'graphicFrame', 'grpSp', 'cxnSp'):
            continue
        t = text(item)
        if not t.strip():
            continue
        norm = re.sub(r'\s+', '', t)
        grams = set()
        for clause in CLAUSE_RE.findall(norm):
            if len(clause) <= 10:
                grams.add(clause)
            else:
                for i in range(0, len(clause) - 7):
                    grams.add(clause[i:i + 8])
        if grams:
            shape_chunks.append(grams)
    freq = Counter()
    for grams in shape_chunks:
        for g in grams:
            freq[g] += 1
    repeated = [g for g, c in freq.most_common() if c >= 3]
    # Deduplicate overlapping/shifted substrings so output stays crisp
    kept = []
    for cand in repeated:
        if any(cand in k or k in cand or len(set(cand) & set(k)) >= min(len(cand), len(k)) - 2 for k in kept):
            continue
        kept.append(cand)
        if len(kept) >= 5:
            break
    return kept


def audit(path, mode='present', style='auto'):
    """Quantitatively audit density, visual footprint, in-slide echo, and deck-wide motion continuity."""
    require(mode in ('present', 'read'), 'mode must be "present" or "read"')
    require(style in ('auto', 'editorial'), 'style must be "auto" or "editorial"')

    pages = read(path, include_geometry=True)
    with ZipFile(path) as z:
        canvas = slide_size(z)
        parts = slides(z)
        echoes_by_page = [_find_in_slide_echoes(xml(z.read(p))) for p in parts]

    canvas_area = (canvas['width_pt'] or 960.0) * (canvas['height_pt'] or 540.0)
    char_warn = 320 if mode == 'present' else 480
    char_err = 480 if mode == 'present' else 700

    warnings = []
    errors = []
    page_reports = []
    total_images = 0
    total_charts = 0
    animated_slides = 0
    transition_slides = 0

    for page, echoes in zip(pages, echoes_by_page):
        pnum = page['page']
        chars = len(page['text'])
        geom = page.get('geometry', [])
        vis_area = 0.0
        txt_area = 0.0
        for item in geom:
            box = item.get('box_pt')
            if not box:
                continue
            area = max(0.0, box['width']) * max(0.0, box['height'])
            # Ignore empty backdrop/card container shapes covering > 15% of canvas so
            # white card rectangles behind text do not masquerade as visual content.
            if item['kind'] == 'sp' and item['characters'] == 0:
                if area < canvas_area * 0.15:
                    vis_area += area
                continue
            if item['kind'] in ('pic', 'cxnSp'):
                vis_area += area
            elif item['kind'] == 'graphicFrame':
                if page['charts'] > 0 and item['characters'] == 0:
                    vis_area += area
                else:
                    txt_area += area
            elif item['kind'] == 'grpSp':
                # Groups with low char density act as genuine diagrams; text-packed groups count mostly as text
                density = item['characters'] / max(area / 1000.0, 1.0)
                if density < 0.7:
                    vis_area += area
                elif density < 1.5:
                    vis_area += area * 0.4
                    txt_area += area * 0.6
                else:
                    txt_area += area
            elif item['kind'] == 'sp':
                txt_area += area

        vis_pct = round(min(100.0, vis_area / canvas_area * 100.0), 1)
        txt_pct = round(min(100.0, txt_area / canvas_area * 100.0), 1)
        n_clicks = len(page['clicks'])
        has_tr = page['transition'] is not None
        total_images += page['images']
        total_charts += page['charts']
        if n_clicks > 0:
            animated_slides += 1
        if has_tr:
            transition_slides += 1

        p_warns = []
        p_errs = []
        if chars > char_err:
            msg = f'Page {pnum}: text_wall ({chars} chars > {char_err} limit for {mode} mode)'
            p_errs.append(msg); errors.append(msg)
        elif chars > char_warn:
            msg = f'Page {pnum}: text_heavy ({chars} chars > {char_warn} target for {mode} mode)'
            p_warns.append(msg); warnings.append(msg)

        if echoes:
            msg = f'Page {pnum}: in_slide_echo (repeated across >=3 shapes: {echoes})'
            p_warns.append(msg); warnings.append(msg)

        if style != 'editorial' and vis_pct < 18.0 and page['images'] == 0 and page['charts'] == 0 and page['connectors'] < 3:
            msg = f'Page {pnum}: low_visual_footprint (visual_area={vis_pct}%, images=0, charts=0)'
            p_warns.append(msg); warnings.append(msg)

        if page.get('bounds_warnings'):
            msg = f"Page {pnum}: out_of_bounds ({len(page['bounds_warnings'])} shape(s))"
            p_errs.append(msg); errors.append(msg)

        page_reports.append({
            'page': pnum,
            'characters': chars,
            'images': page['images'],
            'charts': page['charts'],
            'tables': page['tables'],
            'connectors': page['connectors'],
            'visual_area_pct': vis_pct,
            'text_area_pct': txt_pct,
            'clicks': n_clicks,
            'transition': (page['transition'] or {}).get('type'),
            'echo_phrases': echoes,
            'warnings': p_warns,
            'errors': p_errs,
        })

    n_pages = len(pages)
    if style != 'editorial' and n_pages >= 2 and total_images == 0 and total_charts == 0:
        warnings.append(
            f'Deck: zero_deck_visuals (0 images and 0 native charts across {n_pages} slides; '
            'add custom illustrations, SVG diagrams/icons, or charts)'
        )

    if mode == 'present' and n_pages >= 2:
        if n_pages >= 3 and animated_slides == 1:
            errors.append(
                f'Deck: isolated_animation (only 1 of {n_pages} slides has click animations; '
                'design deck-wide continuous pacing instead of animating a single slide)'
            )
        elif n_pages >= 3 and (animated_slides / n_pages) < 0.65:
            warnings.append(
                f'Deck: low_animation_coverage ({animated_slides}/{n_pages} slides animated; '
                'aim for >= 65% of slides in live presentation mode)'
            )
        if transition_slides == 0:
            warnings.append(
                f'Deck: missing_transitions (0 of {n_pages} slides define a transition; '
                'add subtle fade or Morph transitions for deck continuity)'
            )

    summary = {
        'slides': n_pages,
        'avg_characters': round(sum(p['characters'] for p in page_reports) / n_pages, 1) if n_pages else 0,
        'max_characters': max((p['characters'] for p in page_reports), default=0),
        'total_images': total_images,
        'total_charts': total_charts,
        'animated_slides': animated_slides,
        'animated_ratio': round(animated_slides / n_pages, 2) if n_pages else 0,
        'transition_slides': transition_slides,
    }
    return {'mode': mode, 'style': style, 'summary': summary, 'pages': page_reports, 'warnings': warnings}, errors


def _require_nonneg_int(value, label):
    require(type(value) is int and value >= 0, f'Invalid {label}')


def check(path, spec):
    pages = read(path)
    findings = scan(path)
    errors = []
    require(spec and not set(spec) - {'count', 'clean', 'forbid', 'pages'}, 'Unknown or empty check')
    if 'count' in spec:
        require(type(spec['count']) is int and spec['count'] > 0, 'Invalid count')
        if len(pages) != spec['count']:
            errors.append('Unexpected slide count')
    require(type(spec.get('clean', False)) is bool, 'Invalid clean flag')
    if spec.get('clean') and findings:
        errors.append('Review detected production traces')
    forbid = spec.get('forbid', [])
    require(isinstance(forbid, list) and all(isinstance(t, str) and t for t in forbid), 'Invalid forbid')
    for p in pages:
        if any(t in p['text'] + '\n' + p['notes'] for t in forbid):
            errors.append(f"Page {p['page']}: forbidden text")
    rules = spec.get('pages', {})
    require(isinstance(rules, dict), 'Invalid pages')
    for key, rule in rules.items():
        require(str(int(key)) == key and 1 <= int(key) <= len(pages), 'Invalid page ' + key)
        p = pages[int(key) - 1]
        require(isinstance(rule, dict) and rule and not set(rule) - PAGE_RULE_KEYS,
                'Unknown page check')
        expected = rule.get('contains', [])
        require(isinstance(expected, list) and all(isinstance(t, str) and t for t in expected),
                'Invalid required text')
        for term in expected:
            if term not in p['text']:
                errors.append(f'Page {key}: missing {term!r}')
        page_forbid = rule.get('forbid', [])
        require(isinstance(page_forbid, list) and all(isinstance(t, str) and t for t in page_forbid),
                'Invalid page forbid')
        for term in page_forbid:
            if term in p['text'] + '\n' + p['notes']:
                errors.append(f'Page {key}: forbidden text {term!r}')
        if 'min_clicks' in rule:
            _require_nonneg_int(rule['min_clicks'], 'min_clicks')
            if len(p['clicks']) < rule['min_clicks']:
                errors.append(f"Page {key}: clicks count {len(p['clicks'])} < min_clicks {rule['min_clicks']}")
        if 'max_clicks' in rule:
            _require_nonneg_int(rule['max_clicks'], 'max_clicks')
            if len(p['clicks']) > rule['max_clicks']:
                errors.append(f"Page {key}: clicks count {len(p['clicks'])} > max_clicks {rule['max_clicks']}")
        for min_key, field in (('min_images', 'images'), ('min_tables', 'tables'), ('min_charts', 'charts')):
            if min_key in rule:
                _require_nonneg_int(rule[min_key], min_key)
                if p[field] < rule[min_key]:
                    errors.append(f"Page {key}: {field} count {p[field]} < {min_key} {rule[min_key]}")
        if 'transition' in rule:
            require(isinstance(rule['transition'], str) and rule['transition'], 'Invalid transition')
            actual_tr = (p['transition'] or {}).get('type')
            if actual_tr != rule['transition']:
                errors.append(f"Page {key}: transition expected {rule['transition']!r}, found {actual_tr!r}")
        for item in ('clicks', 'images', 'tables', 'charts', 'hidden', 'notes'):
            if item not in rule:
                continue
            actual = bool(p[item].strip()) if item == 'notes' else p[item]
            if type(actual) != type(rule[item]) or actual != rule[item]:
                errors.append(f'Page {key}: {item} expected {rule[item]!r}, found {actual!r}')
    return {'count': len(pages), 'review': findings}, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='cmd', required=True)
    for cmd in ['inspect', 'check', 'diff', 'audit']:
        sub = subs.add_parser(cmd)
        sub.add_argument('deck')
        if cmd == 'inspect':
            sub.add_argument('--names', action='store_true', help='Include shape names and click sequences')
            sub.add_argument('--theme', action='store_true', help='Include canvas size, theme palette/fonts and slide layouts')
            sub.add_argument('--geometry', action='store_true', help='Include top-level bounding boxes and out-of-bounds checks')
        if cmd == 'check':
            sub.add_argument('checks')
        if cmd == 'diff':
            sub.add_argument('revision')
            sub.add_argument('--only', help='1-based page numbers, comma separated')
            sub.add_argument('--lock-text', action='store_true')
        if cmd == 'audit':
            sub.add_argument('--mode', choices=['present', 'read'], default='present',
                             help='present (default live presentation) or read (standalone reading deck)')
            sub.add_argument('--style', choices=['auto', 'editorial'], default='auto')
            sub.add_argument('--strict', action='store_true', help='Fail with exit code 1 on warnings as well as errors')
    args = parser.parse_args()
    try:
        if args.cmd == 'inspect':
            result, errors = inspect(args.deck, names=args.names, theme=args.theme, geometry=args.geometry)
        elif args.cmd == 'diff':
            result, errors = compare(args.deck, args.revision, args.only, args.lock_text)
        elif args.cmd == 'audit':
            result, errors = audit(args.deck, mode=args.mode, style=args.style)
            print(json.dumps(dict(result, errors=errors), ensure_ascii=False, indent=2))
            return int(bool(errors) or (args.strict and bool(result['warnings'])))
        else:
            result, errors = check(args.deck, load_json(args.checks))
        print(json.dumps(dict(result, errors=errors), ensure_ascii=False, indent=2))
        return int(bool(errors))
    except (ValueError, KeyError, TypeError, ET.XMLSyntaxError, OSError, BadZipFile) as exc:
        parser.error(str(exc))


if __name__ == '__main__':
    sys.exit(main())
