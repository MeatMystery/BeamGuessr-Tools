import unittest, tempfile, threading, json, csv
from pathlib import Path
from unittest.mock import patch
import collector as c

class CollectorTests(unittest.TestCase):
    def test_anchors(self):
        a=c.load_anchors(); self.assertEqual(len(a),10000)
        self.assertEqual(len({x['region'] for x in c.ordered(a,'all')[:6]}),6)
    def test_filters(self):
        r={'id':'x','class':'primary','subtype':'road'}
        self.assertTrue(c.eligible_overture(r))
        for prop,val in [('road_flags',[{'values':['is_bridge']}]),('road_flags',['is_tunnel']),('level_rules',[{'value':-1}]),('access_restrictions',[{'access_type':'denied'}]),('class','footway')]:
            self.assertFalse(c.eligible_overture(dict(r,**{prop:val})))
        self.assertTrue(c.eligible_osm({'highway':'primary'}))
        for tags in [{'bridge':'yes'},{'tunnel':'culvert'},{'motorcar':'private'},{'layer':'1'},{'highway':'footway'}]:
            self.assertFalse(c.eligible_osm(dict({'highway':'primary'},**tags)))
    def test_geometry(self):
        a={'region':'eu','name':'Fixture','lat':40,'lon':10}
        f=[{'id':str(i),'class':'primary','name':'','osm':'','coords':[(9.99,40+i*.004),(10.01,40+i*.004)]} for i in range(3)]
        rows=c.choose(a,f,2500,3,[],'Overture','fixture')
        self.assertEqual(len(rows),3)
        for r in rows:
            self.assertAlmostEqual(float(r['lat']),float(r['segment_start_lat']))
            self.assertGreater(float(r['lon']),float(r['segment_start_lon']))
            self.assertLess(float(r['lon']),float(r['segment_end_lon']))
            self.assertLess(c.distance(40,10,float(r['lat']),float(r['lon'])),2500)
        for r in c.choose(a,f,2500,3,rows,'Overture','fixture'):
            self.assertTrue(all(c.distance(float(r['lat']),float(r['lon']),float(x['lat']),float(x['lon']))>=249.99 for x in rows))
    def test_dateline(self):
        self.assertEqual(len(c.boxes(0,179.999,2500)),2)
        self.assertLess(c.distance(0,179.999,0,-179.999),230)
    def test_resume(self):
        with tempfile.TemporaryDirectory() as d:
            settings=dict(folder=d,source='Overture',release='fixture',radius=2500,points=1,limit=6,region='all')
            def fetch(b):
                w,s,e,n=b;x=(w+e)/2;y=(s+n)/2
                return [{'id':f'{x},{y}','class':'primary','name':'','osm':'','coords':[(x-.002,y),(x+.002,y)]}]
            messages=[];emit=lambda k,v:messages.append((k,v))
            c.run_collection(settings,threading.Event(),emit,fetch)
            p=Path(d);state=json.loads((p/'progress.json').read_text());self.assertEqual(len(state['rows']),6);self.assertEqual(len(state['done']),6)
            c.run_collection(settings,threading.Event(),emit,fetch)
            state=json.loads((p/'progress.json').read_text());self.assertEqual(len(state['rows']),12);self.assertEqual(len(state['done']),12)
            with (p/'beamguessr_roads.csv').open() as f:self.assertEqual(len(list(csv.DictReader(f))),12)
            c.run_collection(dict(settings,points=2),threading.Event(),emit,fetch)
            state=json.loads((p/'progress.json').read_text());self.assertEqual(len(state['done']),18)
            self.assertGreaterEqual(len(state['rows']),18)
            with self.assertRaises(ValueError):c.run_collection(dict(settings,release='other'),threading.Event(),emit,fetch)
    def test_errors_pending(self):
        with tempfile.TemporaryDirectory() as d:
            def fetch(b):raise OSError('fixture failure')
            c.run_collection(dict(folder=d,source='Overture',release='fixture',radius=2500,points=1,limit=12,region='all'),threading.Event(),lambda k,v:None,fetch)
            state=json.loads((Path(d)/'progress.json').read_text());self.assertEqual(state['done'],[]);self.assertEqual(state['rows'],[])
    def test_auto_release(self):
        with patch.object(c,'latest_release',return_value='2026-11-18.0') as latest:
            self.assertEqual(c.resolve_release('Auto',None,lambda *x:None),'2026-11-18.0')
            self.assertEqual(c.resolve_release('Auto',{'rows':[{}],'config':{'source':'Overture','release':'2026-10-21.0'}},lambda *x:None),'2026-10-21.0')
            self.assertEqual(latest.call_count,1)
    def test_empty_checkpoint_reset(self):
        with tempfile.TemporaryDirectory() as d:
            settings=dict(folder=d,source='Overture',release='expired',radius=2500,points=1,limit=1,region='all')
            def fail(b):raise OSError('fixture failure')
            c.run_collection(settings,threading.Event(),lambda *x:None,fail)
            with patch.object(c,'latest_release',return_value='2026-11-18.0'):
                c.run_collection(dict(settings,release='Auto'),threading.Event(),lambda *x:None,lambda b:[])
            state=json.loads((Path(d)/'progress.json').read_text())
            self.assertEqual(state['config']['release'],'2026-11-18.0')
            self.assertEqual(len(state['done']),1)
    def test_expanded_catalog(self):
        from collections import Counter
        a=c.load_anchors();self.assertEqual(Counter(r['region'] for r in a),{'na':2200,'eu':2200,'sa':1400,'af':1400,'as':1400,'oc':1400})
        self.assertEqual(len({(r['lat'],r['lon']) for r in a}),10000)
        first=Counter(r['region'] for r in c.ordered(a,'all')[:1000]);self.assertGreater(first['na'],first['af']);self.assertGreater(first['eu'],first['as'])
    def test_broad_search(self):
        a={'region':'eu','name':'Fixture','lat':40,'lon':10};requests=[]
        def fetch(b):
            requests.append(b);w,s,e,n=b;x=(w+e)/2;y=(s+n)/2
            self.assertLess(c.distance(y,w,y,e),10500)
            return [{'id':str(len(requests)),'class':'primary','name':'','osm':'','coords':[(x-.002,y),(x+.002,y)]}]
        rows,total=c.collect_anchor(a,dict(radius=100000,points=5,source='Overture',release='fixture'),threading.Event(),lambda *x:None,fetch,c.PointIndex())
        self.assertEqual(len(rows),5);self.assertEqual(len(requests),5)
        self.assertEqual([r['slot'] for r in rows],list(range(1,6)))
        distances=[c.distance(40,10,float(r['lat']),float(r['lon'])) for r in rows]
        self.assertLess(max(distances),100000);self.assertGreater(max(distances),70000)
        self.assertGreater(min(distances),15000)
    def test_stop_and_failure_do_not_commit(self):
        a={'region':'eu','name':'Fixture','lat':40,'lon':10};stop=threading.Event();idx=c.PointIndex()
        def fetch(b):stop.set();return []
        rows,total=c.collect_anchor(a,dict(radius=100000,points=5,source='Overture',release='fixture'),stop,lambda *x:None,fetch,idx)
        self.assertIsNone(rows);self.assertEqual(len(idx.buckets),0)
    def test_journal_recovery(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d);a=c.load_anchors()[0];state={'config':{},'done':[],'rows':[]}
            c.save(p,state);c.journal_anchor(p,a,[])
            with (p/'progress.journal.jsonl').open('a') as f:f.write('{partial')
            c.replay_journal(p,state);self.assertEqual(state['done'],[c.key(a)])
            c.replay_journal(p,state);self.assertEqual(len(state['done']),1)
            c.checkpoint(p,state);self.assertFalse((p/'progress.journal.jsonl').exists())
    def test_spatial_index_dateline(self):
        idx=c.PointIndex();idx.add(0,179.9998);self.assertTrue(idx.near(0,-179.9998));self.assertFalse(idx.near(0,-179.99))
if __name__=='__main__':unittest.main()
