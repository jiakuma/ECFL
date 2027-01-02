"""Regression checks for the optional five-round identity dataset."""
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from engine.verify import verify
from engine.identity_score import score
from simulate import create


class IdentityTests(unittest.TestCase):
    def test_rounds(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/'test'
            result = create(path,'identity',30,261231,[],0,8,lambda *_:None,noise=10)
            self.assertEqual(result['deliveries'],15)
            answers = json.loads((path/'truth'/'answers.json').read_text('utf8'))
            rows = [dict(path=r['path'],patient_id=None if r['case']=='无身份图片' else r['owner'],
                         status=r['expected']) for r in answers['files']]
            perfect = score(path,rows)
            self.assertEqual(perfect['同人文件对召回率'],1)
            self.assertEqual(perfect['同人文件对精确率'],1)
            self.assertEqual(perfect['场景计数']['与补传报告同档'],3)
            first = [r for r in rows if r['path'].startswith('01/')]
            self.assertEqual(score(path,first,1)['场景计数']['过早关联'],3)
            rows[0]['patient_id'] = 'split'
            self.assertEqual(score(path,rows)['一人多档人数'],1)
            for r in rows:
                if r['patient_id']:
                    r['patient_id'] = 'merged'
            self.assertEqual(score(path,rows)['混入多人的档案数'],3)
            with self.assertRaises(ValueError):
                score(path,rows[:-1])
            (path/'input'/rows[0]['path']).write_bytes(b'changed')
            with self.assertRaises(ValueError):
                verify(path)


if __name__=='__main__':
    unittest.main()
