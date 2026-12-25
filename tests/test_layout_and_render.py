"""Unit tests for Python layout.py parity and render.py contact/blur sheet builders."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
import errno
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / 'skills' / 'pat-ppt-studio'
sys.path.insert(0, str(SKILL / 'scripts'))
from layout import arrange, check_scene, estimate_text_box, place_scene, port
import render
from render import detect_backend, make_contact_sheet, pptx_to_pdf, render_deck
from svg_asset import parse_svg_size, render_svgs

BOARDS = SKILL / 'assets' / 'moodboards'


class LayoutAndRender(TestCase):
    def test_python_layout_parity(self):
        box = {'left': 10, 'top': 20, 'width': 412, 'height': 210}
        res = arrange(rows=[['a', 'b'], ['c', 'd']], box=box, mode='lanes', gap=12, row_gap=10, weights=[1, 3])
        self.assertEqual(res['items'][-1]['position'], {'left': 122.0, 'top': 130.0, 'width': 300.0, 'height': 100.0})
        self.assertEqual([(e['from'], e['to']) for e in res['links']], [('a', 'b'), ('c', 'd')])

        scene = place_scene(
            canvas={'width': 800, 'height': 400},
            box={'left': 0, 'top': 0, 'width': 400, 'height': 200},
            items=[
                {'name': 'sys', 'position': {'left': 0, 'top': 0, 'width': 300, 'height': 400}},
                {'name': 'mod', 'position': {'left': 100, 'top': 100, 'width': 150, 'height': 150}},
                {'name': 'cloud', 'position': {'left': 500, 'top': 100, 'width': 200, 'height': 150}},
            ],
            links=[
                {'from': 'mod', 'to': 'cloud', 'fromSide': 'right', 'toSide': 'left', 'fromOffset': 0.25, 'toOffset': 0.25},
                {'from': 'cloud', 'to': 'mod', 'fromSide': 'left', 'toSide': 'right', 'fromOffset': 0.75, 'toOffset': 0.75},
            ],
        )
        self.assertEqual(scene['scale'], 0.5)
        self.assertEqual(scene['links'][0]['points'][0]['y'], 68.75)
        self.assertEqual(scene['links'][1]['points'][0]['y'], 106.25)
        self.assertEqual(port({'left': 10, 'top': 20, 'width': 100, 'height': 40}, 'bottom', 0.25), {'x': 35.0, 'y': 60.0})

    def test_cjk_text_estimate_flags_orphan_punct_and_tail(self):
        # Craft width so a Chinese comma lands at the start of line 2
        est = estimate_text_box('一二三四五六，七八九十', font_size_pt=14, max_width_pt=104, padding_x=8)
        self.assertGreaterEqual(est['line_count'], 2)
        issues = {w['issue'] for w in est['warnings']}
        self.assertIn('orphan_punctuation', issues)

        est2 = estimate_text_box('每隔五分钟推送一次钟。', font_size_pt=14, max_width_pt=148, padding_x=8)
        issues2 = {w['issue'] for w in est2['warnings']}
        self.assertIn('orphan_tail', issues2)

    def test_check_scene_nesting_and_overlap(self):
        canvas = {'width': 960, 'height': 540}
        good = check_scene(canvas, [
            {'name': 'host', 'position': {'left': 20, 'top': 20, 'width': 400, 'height': 300}},
            {'name': 'plugin', 'parent': 'host', 'position': {'left': 40, 'top': 60, 'width': 160, 'height': 80}},
            {'name': 'peer', 'position': {'left': 460, 'top': 20, 'width': 300, 'height': 300}},
        ])
        self.assertTrue(good['ok'])

        bad = check_scene(canvas, [
            {'name': 'host', 'position': {'left': 20, 'top': 20, 'width': 400, 'height': 300}},
            {'name': 'plugin', 'parent': 'host', 'position': {'left': 350, 'top': 60, 'width': 160, 'height': 80}},
            {'name': 'peer', 'position': {'left': 380, 'top': 20, 'width': 600, 'height': 300}},
        ])
        self.assertFalse(bad['ok'])
        kinds = {i['issue'] for i in bad['issues']}
        self.assertEqual(kinds, {'parent_overflow', 'overlap', 'out_of_bounds'})

    def test_contact_and_blur_sheets(self):
        with TemporaryDirectory() as tmp:
            imgs = [BOARDS / 'technical-advisory.png', BOARDS / 'consulting-research.png']
            normal = make_contact_sheet(imgs, Path(tmp) / 'sheet.png', cols=2, tile_width=400, blur=False)
            blurred = make_contact_sheet(imgs, Path(tmp) / 'blur.png', cols=2, tile_width=400, blur=True, labels=['A', 'B'])
            self.assertTrue(normal.is_file() and normal.stat().st_size > 1000)
            self.assertTrue(blurred.is_file() and blurred.stat().st_size > 1000)
        with self.assertRaises(ValueError):
            detect_backend('invalid')

    def test_svg_asset_parse_and_rasterize(self):
        with TemporaryDirectory() as tmp:
            svg = Path(tmp) / 'badge.svg'
            png = Path(tmp) / 'badge.png'
            svg.write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 60">'
                '<rect x="6" y="6" width="88" height="48" rx="8" fill="#1B8CA6" stroke="#0E3B5C" stroke-width="4"/>'
                '</svg>',
                encoding='utf-8',
            )
            self.assertEqual(parse_svg_size(svg), (100, 60))
            res = render_svgs([{'input': svg, 'output': png, 'scale': 2, 'trim': True}])
            self.assertTrue(png.is_file() and png.stat().st_size > 200)
            self.assertIn(res['backend'], ('resvg', 'rsvg', 'cairosvg', 'playwright'))

    def test_pptx_to_pdf_protects_existing_and_conflicts(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            deck = root / 'deck.pptx'
            deck.write_bytes(b'original-pptx')
            existing_pdf = root / 'deck.pdf'
            existing_pdf.write_bytes(b'user-pdf')
            existing_dir = root / 'as_dir.pdf'
            existing_dir.mkdir()

            with self.assertRaises(ValueError):
                pptx_to_pdf(deck, deck)
            self.assertEqual(deck.read_bytes(), b'original-pptx')

            with self.assertRaises(FileExistsError):
                pptx_to_pdf(deck, existing_pdf)
            self.assertEqual(existing_pdf.read_bytes(), b'user-pdf')

            with self.assertRaises(IsADirectoryError):
                pptx_to_pdf(deck, existing_dir)

            new_pdf = root / 'fresh.pdf'
            failed = subprocess.CompletedProcess(['soffice'], 1, '', 'convert failed')
            with patch.object(render, 'detect_backend', return_value=('libreoffice', 'soffice')), \
                 patch.object(render.subprocess, 'run', return_value=failed):
                with self.assertRaises(RuntimeError):
                    pptx_to_pdf(deck, new_pdf, backend='libreoffice')
            self.assertFalse(new_pdf.exists())

    def test_powerpoint_applescript_never_falls_back_to_active_presentation(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            deck = root / 'deck.pptx'
            deck.write_bytes(b'pptx-data')
            out_pdf = root / 'out.pdf'
            captured = {}

            def fake_run(cmd, **kwargs):
                captured['cmd'] = cmd
                return subprocess.CompletedProcess(cmd, 1, '', 'Staged presentation not found')

            with patch.object(render, 'detect_backend', return_value=('powerpoint', '/Applications/Microsoft PowerPoint.app')), \
                 patch.object(render.shutil, 'which', return_value=None), \
                 patch.object(render.subprocess, 'run', side_effect=fake_run):
                with self.assertRaises(RuntimeError):
                    pptx_to_pdf(deck, out_pdf, backend='powerpoint')

            script = captured['cmd'][2]
            self.assertNotIn('active presentation', script)
            self.assertIn('set targetPres to missing value', script)
            self.assertIn('if targetPres is missing value then', script)
            self.assertIn('_pat_stage_', script)
            self.assertFalse(out_pdf.exists())
            self.assertEqual(list(root.glob('_pat_ppt_render_*')), [])

    def test_render_deck_protects_existing_pdf_html_and_storyboard_dir(self):
        with TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            deck = out_dir / 'deck.pptx'
            deck.write_bytes(b'original-pptx')
            user_pdf = out_dir / 'deck.pdf'
            user_pdf.write_bytes(b'keep-my-pdf')
            user_html = out_dir / 'review.html'
            user_html.write_text('keep-my-html', encoding='utf-8')
            user_sb_dir = out_dir / '_tmp_storyboard_1'
            user_sb_dir.mkdir()
            user_sb_file = user_sb_dir / 'notes.txt'
            user_sb_file.write_text('keep-my-storyboard', encoding='utf-8')

            pdf_targets = []

            def fake_pptx_to_pdf(src, pdf_path, backend='auto', timeout=45):
                pdf_targets.append(Path(pdf_path))
                Path(pdf_path).write_bytes(b'%PDF-1.4\n')
                return 'libreoffice'

            def fake_pdf_to_pngs(pdf_path, dest_dir, prefix='slide', dpi=150):
                out = Path(dest_dir) / f'{prefix}-01.png'
                out.write_bytes(b'png-bytes')
                return [out], 'pymupdf'

            def fake_build_storyboard(source, page_num, sb_pptx):
                Path(sb_pptx).write_bytes(b'storyboard-pptx')
                return ['Frame 0']

            fake_motion = SimpleNamespace(build_storyboard_deck=fake_build_storyboard)

            with patch.object(render, 'pptx_to_pdf', side_effect=fake_pptx_to_pdf), \
                 patch.object(render, 'pdf_to_pngs', side_effect=fake_pdf_to_pngs), \
                 patch.object(render, 'make_contact_sheet', side_effect=lambda imgs, out, **kw: Path(out)), \
                 patch.dict(sys.modules, {'motion': fake_motion}):
                report = render_deck(deck, out_dir, click_frames=[1], keep_pdf=False)

            self.assertEqual(report['backend'], 'libreoffice')
            self.assertEqual(user_pdf.read_bytes(), b'keep-my-pdf')
            self.assertEqual(user_sb_file.read_text(encoding='utf-8'), 'keep-my-storyboard')
            self.assertNotIn(user_pdf.resolve(), [p.resolve() for p in pdf_targets])

            with self.assertRaises(FileExistsError):
                render_deck(deck, out_dir, keep_pdf=True)
            self.assertEqual(user_pdf.read_bytes(), b'keep-my-pdf')

            with self.assertRaises(FileExistsError):
                render_deck(deck, out_dir, html='review.html')
            self.assertEqual(user_html.read_text(encoding='utf-8'), 'keep-my-html')

            with self.assertRaises(ValueError):
                render_deck(deck, out_dir, html=str(deck))
            self.assertEqual(deck.read_bytes(), b'original-pptx')

            with patch.object(render, 'pptx_to_pdf', side_effect=fake_pptx_to_pdf), \
                 patch.object(render, 'pdf_to_pngs', side_effect=fake_pdf_to_pngs), \
                 patch.object(render, 'build_review_html', side_effect=RuntimeError('boom')):
                with self.assertRaises(RuntimeError):
                    render_deck(deck, out_dir, html='new_review.html')
            self.assertFalse((out_dir / 'new_review.html').exists())
            self.assertEqual(list(out_dir.glob('_pat_html_*.tmp.html')), [])

    def test_render_deck_rejects_non_html_before_conversion(self):
        with TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            deck = out_dir / 'deck.pptx'
            deck.write_bytes(b'original-pptx')
            with patch.object(render, 'pptx_to_pdf') as mock_pdf, \
                 patch.object(render, 'pdf_to_pngs') as mock_pngs, \
                 patch.object(render, 'build_review_html') as mock_html:
                with self.assertRaises(ValueError):
                    render_deck(deck, out_dir, html='other.pptx')
            mock_pdf.assert_not_called()
            mock_pngs.assert_not_called()
            mock_html.assert_not_called()

    def test_move_new_file_exclusive_preserves_competing_target(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / 'tmp.pdf'
            src.write_bytes(b'new-data')
            dst = root / 'target.pdf'
            dst.write_bytes(b'competitor-data')

            with self.assertRaises(FileExistsError):
                render._move_new_file(src, dst)
            self.assertEqual(dst.read_bytes(), b'competitor-data')
            self.assertTrue(src.exists())

            exdev = OSError(errno.EXDEV, 'Cross-device link')
            with patch.object(render.os, 'link', side_effect=exdev):
                with self.assertRaises(FileExistsError):
                    render._move_new_file(src, dst)
            self.assertEqual(dst.read_bytes(), b'competitor-data')
            self.assertTrue(src.exists())
