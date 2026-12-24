"""Inspect, compare and check local PPTX files. All operations are read-only."""
import argparse
import json
import re
import sys
from pathlib import Path
from zipfile import ZipFile, BadZipFile
from lxml import etree as ET
from package import read, require, xml, text

MARKS = re.compile(r'TODO\b|FIXME\b|TBD\b|待替换|此处换图|本轮修改|制作批注|占位符|'
                   r'insert (?:text|image) here|file:/+|/Users/|[a-z]:\\Users\\', re.I)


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


def inspect(path, names):
    rows = read(path)
    for page in rows:
        for key in ['structure','notes_xml','rels','media']:
            page.pop(key)
        page['has_notes'] = bool(page.pop('notes').strip())
        page['characters'] = len(page.pop('text'))
        if not names:
            page.pop('objects')
            page['clicks'] = len(page['clicks'])
    return {'pages':rows, 'review':scan(path)}, []


def compare(old, new, only=None, lock_text=False):
    a, b = read(old), read(new)
    if len(a) != len(b):
        return {'lengths':[len(a),len(b)]}, ['Align inserted or removed pages by content first']
    keys = ['text','structure','notes','notes_xml','media','hidden','clicks','rels','layout','master']
    changes = {key:[x['page'] for x,y in zip(a,b) if x[key] != y[key]] for key in keys}
    issues = []
    if lock_text and changes['text']:
        issues.append('Text changed on pages ' + str(changes['text']))
    if only is not None:
        allowed = {int(v) for v in only.split(',')}
        require(allowed <= set(range(1,len(a)+1)), 'Unknown allowed page')
        extra = set().union(*changes.values()) - allowed
        if extra:
            issues.append('Review changes outside scope ' + str(sorted(extra)))
    return {'by_position':changes}, issues


def check(path, spec):
    pages = read(path)
    findings = scan(path)
    errors = []
    require(spec and not set(spec)-{'count','clean','forbid','pages'}, 'Unknown or empty check')
    if 'count' in spec:
        require(type(spec['count']) is int and spec['count'] > 0,'Invalid count')
        if len(pages) != spec['count']:
            errors.append('Unexpected slide count')
    require(type(spec.get('clean',False)) is bool, 'Invalid clean flag')
    if spec.get('clean') and findings:
        errors.append('Review detected production traces')
    forbid = spec.get('forbid',[])
    require(isinstance(forbid,list) and all(isinstance(t,str) and t for t in forbid),'Invalid forbid')
    for p in pages:
        if any(t in p['text'] + '\n' + p['notes'] for t in forbid):
            errors.append(f"Page {p['page']}: forbidden text")
    rules = spec.get('pages',{})
    require(isinstance(rules,dict),'Invalid pages')
    for key,rule in rules.items():
        require(str(int(key))==key and 1 <= int(key) <= len(pages), 'Invalid page '+key)
        p = pages[int(key)-1]
        require(isinstance(rule,dict) and rule and not set(rule)-{
            'contains','clicks','images','tables','charts','hidden','notes'}, 'Unknown page check')
        expected = rule.get('contains',[])
        require(isinstance(expected,list) and all(isinstance(t,str) and t for t in expected),
                'Invalid required text')
        for term in expected:
            if term not in p['text']:
                errors.append(f'Page {key}: missing {term!r}')
        for item in ('clicks','images','tables','charts','hidden','notes'):
            if item not in rule:
                continue
            actual = bool(p[item].strip()) if item=='notes' else p[item]
            if type(actual) != type(rule[item]) or actual != rule[item]:
                errors.append(f'Page {key}: {item} expected {rule[item]!r}, found {actual!r}')
    return {'count':len(pages),'review':findings}, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest='cmd',required=True)
    for cmd in ['inspect','check','diff']:
        sub = subs.add_parser(cmd)
        sub.add_argument('deck')
        if cmd=='inspect':
            sub.add_argument('--names',action='store_true')
        if cmd=='check':
            sub.add_argument('checks')
        if cmd=='diff':
            sub.add_argument('revision')
            sub.add_argument('--only',help='1-based page numbers, comma separated')
            sub.add_argument('--lock-text',action='store_true')
    args = parser.parse_args()
    try:
        if args.cmd=='inspect':
            result, errors = inspect(args.deck,args.names)
        elif args.cmd=='diff':
            result, errors = compare(args.deck,args.revision,args.only,args.lock_text)
        else:
            result, errors = check(args.deck,load_json(args.checks))
        print(json.dumps(dict(result,errors=errors),ensure_ascii=False,indent=2))
        return int(bool(errors))
    except (ValueError,KeyError,TypeError,ET.XMLSyntaxError,OSError,BadZipFile) as exc:
        parser.error(str(exc))


if __name__=='__main__':
    sys.exit(main())
