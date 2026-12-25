"""Generated, intentionally minimal XML fixtures test the file-level contracts."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile
import sys

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / 'skills' / 'pat-ppt-studio'
sys.path.insert(0, str(SKILL / 'scripts'))
from deck import audit, check, compare, inspect, load_json
from motion import apply, build_storyboard_deck
from package import A, P, R, click_steps, objects, slide_transition, slides, xml


def fixture(path, label='入库复核', names=None, include_theme=False, out_of_bounds=False):
    ns = f'xmlns:p="{P[1:-1]}" xmlns:a="{A[1:-1]}" xmlns:r="{R[1:-1]}"'
    names = names or ['scan-inbound', 'check-stock', 'check-address', 'print-label']
    shape_xml = []
    for i, n in enumerate(names, 3):
        x_emu = 12800000 if (out_of_bounds and i == 3) else 635000 * (i - 2)
        shape_xml.append(
            f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="{n}"/></p:nvSpPr>'
            f'<p:spPr><a:xfrm><a:off x="{x_emu}" y="1270000"/><a:ext cx="1905000" cy="635000"/></a:xfrm></p:spPr></p:sp>'
        )
    objs = ''.join(shape_xml)
    with ZipFile(path, 'w') as z:
        z.writestr(
            '[Content_Types].xml',
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/ppt/slides/slide1.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
            '<Override PartName="/ppt/slides/slide2.xml" ContentType="application/vnd.openxmlformats-officedocument.presentationml.slide+xml"/>'
            '</Types>',
        )
        z.writestr(
            'ppt/presentation.xml',
            f'<p:presentation {ns}><p:sldIdLst>'
            '<p:sldId id="256" r:id="b"/><p:sldId id="257" r:id="a"/></p:sldIdLst>'
            '<p:sldSz cx="12192000" cy="6858000"/></p:presentation>',
        )
        z.writestr(
            'ppt/_rels/presentation.xml.rels',
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="a" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide1.xml"/>'
            '<Relationship Id="b" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide2.xml"/>'
            '</Relationships>',
        )
        for i, title in [(1, label), (2, 'Warehouse')]:
            z.writestr(
                f'ppt/slides/slide{i}.xml',
                f'<p:sld {ns}><p:cSld><p:spTree>'
                f'<p:sp><p:nvSpPr><p:cNvPr id="2" name="slide-title"/></p:nvSpPr>'
                f'<p:spPr><a:xfrm><a:off x="457200" y="381000"/><a:ext cx="10160000" cy="508000"/></a:xfrm></p:spPr>'
                f'<p:txBody><a:p><a:r><a:t>{title}</a:t></a:r></a:p></p:txBody></p:sp>'
                f'{objs}</p:spTree></p:cSld><p:extLst/></p:sld>',
            )
        if include_theme:
            z.writestr(
                'ppt/theme/theme1.xml',
                f'<a:theme xmlns:a="{A[1:-1]}" name="PolarisTheme"><a:themeElements>'
                '<a:clrScheme name="Polaris">'
                '<a:dk1><a:srgbClr val="0E3B5C"/></a:dk1>'
                '<a:lt1><a:srgbClr val="F4F6F8"/></a:lt1>'
                '<a:accent1><a:srgbClr val="1B8CA6"/></a:accent1>'
                '<a:accent2><a:srgbClr val="D9532F"/></a:accent2>'
                '</a:clrScheme>'
                '<a:fontScheme name="PolarisFonts">'
                '<a:majorFont><a:latin typeface="DIN Alternate"/><a:ea typeface="Microsoft YaHei"/></a:majorFont>'
                '<a:minorFont><a:latin typeface="Helvetica Neue"/><a:ea typeface="Microsoft YaHei"/></a:minorFont>'
                '</a:fontScheme></a:themeElements></a:theme>',
            )
            z.writestr(
                'ppt/slideLayouts/slideLayout1.xml',
                f'<p:sldLayout {ns} type="obj"><p:cSld name="内容标准页"><p:spTree>'
                '<p:sp><p:nvSpPr><p:cNvPr id="2" name="Title 1"/><p:nvPr><p:ph type="title"/></p:nvPr></p:nvSpPr>'
                '<p:spPr><a:xfrm><a:off x="609600" y="381000"/><a:ext cx="10972800" cy="635000"/></a:xfrm></p:spPr></p:sp>'
                '</p:spTree></p:cSld></p:sldLayout>',
            )


class Studio(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.orig, self.out, self.extra = [Path(self.temp.name) / f'{k}.pptx' for k in 'abc']
        fixture(self.orig)
        self.plan = load_json(SKILL / 'assets/plan.json')
        self.spec = load_json(SKILL / 'assets/checks.json')
        self.groups = self.plan['pages']['2']['clicks']

    def reject(self):
        with self.assertRaises(ValueError):
            apply(self.orig, self.plan, self.out)
        self.assertFalse(self.out.exists())

    def test_native_and_order(self):
        before = self.orig.read_bytes()
        apply(self.orig, self.plan, self.out)
        self.assertEqual(check(self.out, self.spec)[1], [])
        self.assertEqual(self.orig.read_bytes(), before)
        self.assertEqual(compare(self.orig, self.out, '2', True)[1], [])
        with ZipFile(self.out) as z:
            root = xml(z.read('ppt/slides/slide1.xml'))
            self.assertEqual(root[-1].tag, P + 'extLst')
            nodes = list(root.iter(P + 'cTn'))
            self.assertEqual(len(nodes), len({n.get('id') for n in nodes}))
            self.assertEqual(len(list(root.iter(P + 'animEffect'))), 4)

    def test_mistimed(self):
        self.groups[2].append(self.groups[1].pop())
        apply(self.orig, self.plan, self.out)
        self.assertIn('clicks', check(self.out, self.spec)[1][0])

    def test_missing(self):
        self.groups[0][0] = 'absent'
        self.reject()

    def test_repeated(self):
        self.groups[2] += self.groups[0]
        self.reject()

    def test_ambiguous(self):
        fixture(self.orig, names=['scan-inbound'] * 2 + ['check-stock', 'check-address', 'print-label'])
        self.reject()

    def test_bounds(self):
        self.plan['pages']['3'] = self.plan['pages'].pop('2')
        self.reject()

    def test_existing_animation(self):
        apply(self.orig, self.plan, self.out)
        with self.assertRaisesRegex(ValueError, 'Existing timeline'):
            apply(self.out, self.plan, self.extra)

    def test_existing_animation_explicit_replace(self):
        apply(self.orig, self.plan, self.out)
        plan2 = {'pages': {'2': {'replace': True, 'clicks': [['scan-inbound'], ['print-label']]}}}
        apply(self.out, plan2, self.extra)
        self.assertEqual(check(self.extra, {'pages': {'2': {'min_clicks': 2, 'max_clicks': 2}}})[1], [])

    def test_existing_file(self):
        with self.assertRaisesRegex(ValueError, 'overwrite'):
            apply(self.orig, self.plan, self.orig)

    def test_scope(self):
        fixture(self.out, 'Changed')
        self.assertEqual(len(compare(self.orig, self.out, '1', True)[1]), 2)

    def test_trace(self):
        fixture(self.out, 'TODO')
        self.assertTrue(check(self.out, {'clean': True})[1])
        self.assertEqual(inspect(self.out, False)[0]['review'][0]['issue'], 'TODO')

    def test_unknown_check(self):
        with self.assertRaises(ValueError):
            check(self.orig, {'clan': True})

    def test_rich_effects_morph_and_storyboard(self):
        rich_plan = {
            'pages': {
                '2': {
                    'duration_ms': 300,
                    'transition': {'type': 'morph', 'duration_ms': 650, 'option': 'byObject'},
                    'clicks': [
                        [{'target': 'scan-inbound', 'effect': 'wipe', 'direction': 'right', 'duration_ms': 400}],
                        [
                            {'target': 'scan-inbound', 'effect': 'fade-out'},
                            {'target': 'check-stock', 'effect': 'appear', 'trigger': 'with'},
                            {'target': 'check-address', 'effect': 'fly', 'direction': 'from_bottom', 'trigger': 'after', 'delay_ms': 100},
                        ],
                        [{'target': 'print-label', 'effect': 'wipe', 'direction': 'left'}],
                    ],
                }
            }
        }
        apply(self.orig, rich_plan, self.out)
        with ZipFile(self.out) as z:
            root = xml(z.read('ppt/slides/slide1.xml'))
            steps = click_steps(root)
            self.assertEqual(len(steps), 3)
            self.assertEqual(steps[0][0]['effect'], 'wipe')
            self.assertEqual(steps[0][0]['direction'], 'right')
            self.assertEqual(steps[1][0]['effect'], 'fade-out')
            self.assertEqual(steps[1][1]['effect'], 'appear')
            self.assertEqual(steps[1][2]['effect'], 'fly')
            self.assertEqual(steps[1][2]['trigger'], 'after')
            self.assertEqual(steps[2][0]['direction'], 'left')
            tr = slide_transition(root)
            self.assertEqual(tr['type'], 'morph')
            self.assertEqual(tr['option'], 'byObject')

        # Flexible check rules
        ok_spec = {'pages': {'2': {'min_clicks': 3, 'max_clicks': 4, 'transition': 'morph', 'forbid': ['禁止词']}}}
        self.assertEqual(check(self.out, ok_spec)[1], [])
        fail_spec = {'pages': {'2': {'min_clicks': 4, 'transition': 'fade'}}}
        self.assertEqual(len(check(self.out, fail_spec)[1]), 2)

        # Storyboard expansion: Frame 0 + 3 clicks = 4 slides
        labels = build_storyboard_deck(self.out, 2, self.extra)
        self.assertEqual(len(labels), 4)
        with ZipFile(self.extra) as z:
            parts = slides(z)
            self.assertEqual(len(parts), 4)
            self.assertFalse(any(p.startswith('ppt/notesSlides/') for p in z.namelist()))
            # Frame 0: all entr targets hidden, slide-title remains
            f0 = set(objects(xml(z.read(parts[0]))).values())
            self.assertEqual(f0, {'slide-title'})
            # Click 1: scan-inbound enters
            f1 = set(objects(xml(z.read(parts[1]))).values())
            self.assertIn('scan-inbound', f1)
            self.assertNotIn('check-stock', f1)
            # Click 2: scan-inbound exits, check-stock & check-address enter
            f2 = set(objects(xml(z.read(parts[2]))).values())
            self.assertNotIn('scan-inbound', f2)
            self.assertIn('check-stock', f2)
            self.assertIn('check-address', f2)
            # Click 3: print-label enters
            f3 = set(objects(xml(z.read(parts[3]))).values())
            self.assertIn('print-label', f3)

    def test_exit_before_enter_rejected(self):
        bad_plan = {
            'pages': {
                '2': {
                    'clicks': [
                        [{'target': 'scan-inbound', 'effect': 'fade-out'}],
                        [{'target': 'scan-inbound', 'effect': 'fade'}],
                    ]
                }
            }
        }
        with self.assertRaisesRegex(ValueError, 'enter after exiting'):
            apply(self.orig, bad_plan, self.out)

    def test_inspect_theme_and_geometry(self):
        fixture(self.out, include_theme=True, out_of_bounds=True)
        res, errs = inspect(self.out, names=True, theme=True, geometry=True)
        self.assertEqual(errs, [])
        self.assertEqual(res['theme']['canvas']['aspect'], '16:9')
        self.assertEqual(res['theme']['canvas']['width_pt'], 960.0)
        t0 = res['theme']['themes'][0]
        self.assertEqual(t0['colors']['dk1'], '#0E3B5C')
        self.assertEqual(t0['fonts']['major']['ea'], 'Microsoft YaHei')
        self.assertEqual(t0['fonts']['major']['latin'], 'DIN Alternate')
        self.assertEqual(res['theme']['layouts'][0]['name'], '内容标准页')
        self.assertEqual(res['theme']['layouts'][0]['placeholders'][0]['type'], 'title')
        # Out-of-bounds detection on shape 3 (x=12800000 EMU > 12192000 EMU)
        self.assertEqual(len(res['pages'][0]['bounds_warnings']), 1)
        self.assertEqual(res['pages'][0]['bounds_warnings'][0]['shape'], 'scan-inbound')

    def test_audit_catches_text_wall_echo_and_isolated_animation(self):
        # Create a 3-slide deck with: text wall + repeated phrase across 3 shapes + only 1 animated slide + 0 transitions
        ns = f'xmlns:p="{P[1:-1]}" xmlns:a="{A[1:-1]}" xmlns:r="{R[1:-1]}"'
        wall = '这是一段不断堆砌的文字内容用于测试文字墙检测规则' * 25
        with ZipFile(self.orig, 'w') as z:
            z.writestr(
                'ppt/presentation.xml',
                f'<p:presentation {ns}><p:sldIdLst>'
                '<p:sldId id="256" r:id="a"/><p:sldId id="257" r:id="b"/><p:sldId id="258" r:id="c"/></p:sldIdLst>'
                '<p:sldSz cx="12192000" cy="6858000"/></p:presentation>',
            )
            z.writestr(
                'ppt/_rels/presentation.xml.rels',
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="a" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide1.xml"/>'
                '<Relationship Id="b" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide2.xml"/>'
                '<Relationship Id="c" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/slide" Target="slides/slide3.xml"/>'
                '</Relationships>',
            )
            for idx in (1, 2, 3):
                body = (
                    f'<p:sp><p:nvSpPr><p:cNvPr id="2" name="s{idx}-a"/></p:nvSpPr>'
                    f'<p:spPr><a:xfrm><a:off x="500000" y="500000"/><a:ext cx="8000000" cy="2000000"/></a:xfrm></p:spPr>'
                    f'<p:txBody><a:p><a:r><a:t>{wall if idx == 1 else "华东三条干线试点四周"}</a:t></a:r></a:p></p:txBody></p:sp>'
                    f'<p:sp><p:nvSpPr><p:cNvPr id="3" name="s{idx}-b"/></p:nvSpPr>'
                    f'<p:spPr><a:xfrm><a:off x="500000" y="2600000"/><a:ext cx="4000000" cy="1000000"/></a:xfrm></p:spPr>'
                    f'<p:txBody><a:p><a:r><a:t>华东三条干线试点四周</a:t></a:r></a:p></p:txBody></p:sp>'
                    f'<p:sp><p:nvSpPr><p:cNvPr id="4" name="s{idx}-c"/></p:nvSpPr>'
                    f'<p:spPr><a:xfrm><a:off x="5000000" y="2600000"/><a:ext cx="4000000" cy="1000000"/></a:xfrm></p:spPr>'
                    f'<p:txBody><a:p><a:r><a:t>华东三条干线试点四周</a:t></a:r></a:p></p:txBody></p:sp>'
                )
                z.writestr(f'ppt/slides/slide{idx}.xml', f'<p:sld {ns}><p:cSld><p:spTree>{body}</p:spTree></p:cSld></p:sld>')
        apply(self.orig, {'pages': {'2': {'clicks': [['s2-a']]}}}, self.out)
        rep, errs = audit(self.out, mode='present')
        self.assertTrue(any('text_wall' in e for e in errs))
        self.assertTrue(any('isolated_animation' in e for e in errs))
        self.assertTrue(any('in_slide_echo' in w for w in rep['warnings']))
        self.assertTrue(any('zero_deck_visuals' in w for w in rep['warnings']))
        self.assertTrue(any('missing_transitions' in w for w in rep['warnings']))
