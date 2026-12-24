"""Portable checks for the offline review page and bundled visual guidance."""
import base64
import re
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

SKILL = Path(__file__).resolve().parents[1] / 'skills' / 'pat-ppt-studio'
sys.path.insert(0, str(SKILL / 'scripts'))
from review import build, media_type

BOARDS = SKILL / 'assets' / 'moodboards'


class Review(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / 'proof.html'

    def test_embedded_in_requested_order_without_paths(self):
        pages = [BOARDS / 'technical-advisory.png', BOARDS / 'commercial-product.png']
        build(pages, self.out)
        data = self.out.read_text(encoding='utf-8')
        images = re.findall(r'src="data:image/png;base64,([^"]+)"', data)
        self.assertEqual([base64.b64decode(s) for s in images], [p.read_bytes() for p in pages])
        for path in pages:
            self.assertNotIn(path.name, data)
        self.assertNotIn('https://', data)
        self.assertIn("default-src 'none'", data)

    def test_bad_input_and_empty_list_leave_no_file(self):
        f = self.root / 'wrong.png'
        f.write_text('<svg></svg>', encoding='ascii')
        for inputs in [[f], [], [BOARDS / 'technical-advisory.png', f]]:
            with self.assertRaises(ValueError):
                build(inputs, self.out)
        self.assertFalse(self.out.exists())

    def test_refuses_overwrite(self):
        self.out.write_bytes(b'preserve')
        with self.assertRaises(FileExistsError):
            build([BOARDS / 'investment-editorial.png'], self.out)
        self.assertEqual(self.out.read_bytes(), b'preserve')

    def test_guides_resolve_in_standalone_skill(self):
        docs = list(SKILL.rglob('*.md'))
        refs = set()
        for doc in docs:
            for dest in re.findall(r'\]\(([^)]+)\)', doc.read_text(encoding='utf-8')):
                if '://' in dest:
                    continue
                target = (doc.parent / dest.split('#')[0]).resolve()
                self.assertTrue(target.is_file(), target)
                self.assertIn(SKILL.resolve(), target.parents)
                refs.add(target)
        for doc in docs:
            if doc.name != 'SKILL.md':
                self.assertIn(doc.resolve(), refs)
        files = list(BOARDS.glob('*.png'))
        self.assertGreaterEqual(len(files), 5)
        for path in files:
            self.assertEqual(media_type(path), 'image/png')
            self.assertIn(path.resolve(), refs)
