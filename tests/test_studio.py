"""Generated, intentionally minimal XML fixtures test the file-level contracts."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile
import sys

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT/'skills'/'pat-ppt-studio'
sys.path.insert(0,str(SKILL/'scripts'))
from deck import check, compare, inspect, load_json
from motion import apply
from package import P,A,R,xml


def fixture(path, label='入库复核', names=None):
    ns = f'xmlns:p="{P[1:-1]}" xmlns:a="{A[1:-1]}" xmlns:r="{R[1:-1]}"'
    names = names or ['scan-inbound','check-stock','check-address','print-label']
    objects = ''.join(f'<p:sp><p:nvSpPr><p:cNvPr id="{i}" name="{n}"/></p:nvSpPr></p:sp>'
                      for i,n in enumerate(names, 3))
    with ZipFile(path,'w') as z:
        z.writestr('ppt/presentation.xml',f'<p:presentation {ns}><p:sldIdLst>'
                   '<p:sldId r:id="b"/><p:sldId r:id="a"/></p:sldIdLst></p:presentation>')
        z.writestr('ppt/_rels/presentation.xml.rels','<Relationships>'
                   '<Relationship Id="a" Target="slides/slide1.xml"/>'
                   '<Relationship Id="b" Target="slides/slide2.xml"/></Relationships>')
        for i, title in [(1,label),(2,'Warehouse')]:
            z.writestr(f'ppt/slides/slide{i}.xml',f'<p:sld {ns}><p:cSld><p:spTree>'
                       f'<p:sp><p:txBody><a:p><a:r><a:t>{title}</a:t></a:r></a:p></p:txBody></p:sp>'
                       f'{objects}</p:spTree></p:cSld><p:extLst/></p:sld>')


class Studio(TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.orig,self.out,self.extra = [Path(self.temp.name)/f'{k}.pptx' for k in 'abc']
        fixture(self.orig)
        self.plan = load_json(SKILL/'assets/plan.json')
        self.spec = load_json(SKILL/'assets/checks.json')
        self.groups = self.plan['pages']['2']['clicks']

    def reject(self):
        with self.assertRaises(ValueError):
            apply(self.orig,self.plan,self.out)
        self.assertFalse(self.out.exists())

    def test_native_and_order(self):
        before = self.orig.read_bytes()
        apply(self.orig,self.plan,self.out)
        self.assertEqual(check(self.out,self.spec)[1],[])
        self.assertEqual(self.orig.read_bytes(),before)
        self.assertEqual(compare(self.orig,self.out,'2',True)[1],[])
        with ZipFile(self.out) as z:
            root=xml(z.read('ppt/slides/slide1.xml'))
            self.assertEqual(root[-1].tag,P+'extLst')
            nodes=list(root.iter(P+'cTn'))
            self.assertEqual(len(nodes),len({n.get('id') for n in nodes}))
            self.assertEqual(len(list(root.iter(P+'animEffect'))),4)

    def test_mistimed(self):
        self.groups[2].append(self.groups[1].pop())
        apply(self.orig,self.plan,self.out)
        self.assertIn('clicks',check(self.out,self.spec)[1][0])

    def test_missing(self):
        self.groups[0][0]='absent'
        self.reject()

    def test_repeated(self):
        self.groups[2]+=self.groups[0]
        self.reject()

    def test_ambiguous(self):
        fixture(self.orig,names=['scan-inbound']*2+['check-stock','check-address','print-label'])
        self.reject()

    def test_bounds(self):
        self.plan['pages']['3']=self.plan['pages'].pop('2')
        self.reject()

    def test_existing_animation(self):
        apply(self.orig,self.plan,self.out)
        with self.assertRaisesRegex(ValueError,'Existing timeline'):
            apply(self.out,self.plan,self.extra)

    def test_existing_file(self):
        with self.assertRaisesRegex(ValueError,'overwrite'):
            apply(self.orig,self.plan,self.orig)

    def test_scope(self):
        fixture(self.out,'Changed')
        self.assertEqual(len(compare(self.orig,self.out,'1',True)[1]),2)

    def test_trace(self):
        fixture(self.out,'TODO')
        self.assertTrue(check(self.out,{'clean':True})[1])
        self.assertEqual(inspect(self.out,False)[0]['review'][0]['issue'],'TODO')

    def test_unknown_check(self):
        with self.assertRaises(ValueError):
            check(self.orig,{'clan':True})
