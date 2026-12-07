import copy
import json
import tempfile
import unittest
from pathlib import Path
import benchmark_config as b

ROOT=Path(__file__).resolve().parent
SEED='BG3:08_qADFprGtGUY3D3632nGAGxUltQxiv5krVYJX7Jo-TUYt0OEzpZEZ1Q5HLOu_Jfkd7nAOWU'
class ConfigTests(unittest.TestCase):
    def cfg(self):
        return b.parse((ROOT/'examples/paired-cache-comparison.json').read_text())
    def test_examples(self):
        for p in (ROOT/'examples').glob('*.json'):
            q=b.parse(p.read_text());pretty,code=b.export_texts(q)
            self.assertEqual(b.parse(pretty),q);self.assertEqual(b.parse(code),q)
    def test_plan(self):
        p=b.plan(self.cfg());self.assertEqual([r['case']['mode'] for r in p],['off','data','world','data','world','off']);self.assertEqual([r['seed'] for r in p],['Generated 1']*3+['Generated 2']*3)
        self.assertEqual(sum(r['rounds'] for r in p),30)
    def test_inheritance(self):
        q=self.cfg();q['timingPreset']='quick';q['defaults']['drive']=45;q['cases'][0]['drive']=60;p=b.plan(q);self.assertEqual(p[0]['case']['drive'],60);self.assertEqual(p[1]['case']['drive'],45);self.assertEqual(p[0]['case']['lobby'],15)
    def test_seeds(self):
        self.assertEqual(b.seed_rounds(SEED),5)
        with self.assertRaises(ValueError):b.seed_rounds(SEED[:-1]+'B')
        q=self.cfg();q.update(seedPolicy='listed',gameSeeds=[SEED]*6);self.assertEqual([r['seed'] for r in b.plan(q)],[f'Listed {i}' for i in range(1,7)])
        q['gameSeeds'].pop();self.assertRaises(ValueError,b.validate,q)
        q.update(seedPolicy='fixed',gameSeeds=[]);self.assertIsNone(b.plan(q)[0]['rounds'])
        q.update(seedPolicy='random');self.assertEqual([r['seed'] for r in b.plan(q)],[f'Generated {i}' for i in range(1,7)])
    def test_legacy(self):
        import base64
        points=[dict(lat=1,lon=2)];data=dict(schema=1,config=dict(rounds=1),locations=points)
        self.assertEqual(b.seed_rounds('BG1:'+base64.b64encode(json.dumps(data).encode()).decode()),1)
        v=[1500,1,'world',57,64,0,1,1,0,1,2]
        self.assertEqual(b.seed_rounds('BG2:'+base64.urlsafe_b64encode(json.dumps(v).encode()).decode().rstrip('=')),1)
    def test_invalid(self):
        for changes in [dict(repeats=6),dict(rounds=2),dict(gap=-1),dict(locationRng=0),dict(rotate=1),dict(region='invalid'),dict(extra=1),dict(defaults={'drive':0}),dict(cases=[dict(label='bad!',mode='data')]),dict(cases=[dict(label='bad',mode='data',radius=6)])]:
            q=self.cfg();q.update(changes)
            with self.subTest(changes=changes):self.assertRaises(ValueError,b.validate,q)
    def test_export_and_summary(self):
        q=self.cfg()
        self.assertEqual(b.parse(json.dumps({'configuration':q,'runs':['x'*25000]})),q)
        with tempfile.TemporaryDirectory() as tmp:
            a,c=b.write_pair(q,tmp,'test');self.assertEqual(b.parse(a.read_text()),q);self.assertEqual(b.parse(c.read_text()),q);self.assertRaises(ValueError,b.write_pair,q,tmp,'test');self.assertRaises(ValueError,b.write_pair,q,tmp,'../bad')
if __name__=='__main__':unittest.main()
