"""Seed reproducibility and negative tests against disposable output only."""
from pathlib import Path
import tempfile,unittest
from copy import deepcopy
from engine.facts import person,ROUTES,scenario
from engine.checks import check
from engine.verify import verify
from simulate import create

class Tests(unittest.TestCase):
    def test_clinical(self):
        from engine.narrative import enrich
        from engine.verify import clinical_checks
        for i,route in enumerate(ROUTES):
            p=person(220,i,route)
            enrich(p)
            clinical_checks(p)
            self.assertEqual(check(p),[])
            if route=='repeat':
                admission=next(e for e in p['events'] if e['kind']=='入院')
                history=dict(admission['sections'])['现病史']
                for s in p['specimens'][1:3]:self.assertIn(s['id'],history)
                self.assertNotIn('另一取材点',dict(next(e for e in p['events'] if e['kind']=='手术')['sections'])['术前诊断'])
        next(e for e in p['events'] if 'panel' in e)['labs'][0]['上次结果']='999'
        with self.assertRaises(ValueError):clinical_checks(p)
        with tempfile.TemporaryDirectory() as td:
            res=create(Path(td)/'demo','clinical',3,112,['surgery'],0,4,lambda *a:None)
            self.assertGreater(res['labs'],200)
    def test_routes(self):
        for seed in [0,77,142811]:
            routes=[scenario(seed,i,list(ROUTES)) for i in range(16)]
            self.assertEqual(set(routes),set(ROUTES))
            for i,r in enumerate(routes):
                a=person(seed,i,r)
                self.assertEqual(a,person(seed,i,r))
                self.assertEqual(check(a),[])
                self.assertNotEqual(a,person(seed+1,i,r))
    def test_broken_times(self):
        p=person(1,2,'surgery')
        p['events'][0]['available']='2000-01-01T00:00'
        self.assertIn('可见时间逆序',check(p))
        p=person(1,2,'drug')
        p['events'][0]['kind']='手术'
        self.assertIn('治疗路径冲突',check(p))
    def test_storage(self):
        with tempfile.TemporaryDirectory() as td:
            f=Path(td)/'first'
            def make(path):return create(path,'standard',2,77,['repeat','neo'],2,4,lambda *a:None)
            a=make(f)
            self.assertGreater(a['series'],0)
            with self.assertRaises(FileExistsError):make(f)
            g=Path(td)/'second'
            make(g)
            self.assertEqual((f/'truth/patients.jsonl').read_bytes(),(g/'truth/patients.jsonl').read_bytes())
            next(f.rglob('*.dcm')).write_bytes(b'bad')
            with self.assertRaises(ValueError):verify(f)
    def test_injection(self):
        with tempfile.TemporaryDirectory() as td:
            res=create(Path(td)/'fault','fault',12,106,list(ROUTES),0,2,lambda *a:None)
            self.assertEqual(res['faults'],12)
if __name__=='__main__':unittest.main()
