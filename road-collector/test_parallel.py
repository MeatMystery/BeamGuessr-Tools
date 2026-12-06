import unittest, tempfile, threading, time, json
from pathlib import Path
from unittest.mock import patch
import collector as c
class ParallelTests(unittest.TestCase):
    def test_parallel_order_and_dedup(self):
        anchors=[dict(region='eu',name=str(i),lat=40,lon=10) for i in range(12)]
        lock=threading.Lock(); active=0; peak=0
        def fetch(b):
            nonlocal active,peak
            with lock:active+=1;peak=max(peak,active)
            time.sleep(.03)
            with lock:active-=1
            return [dict(id='road',name='',osm='',coords=[(9.999,40),(10.001,40)],**{'class':'primary'})]
        with tempfile.TemporaryDirectory() as d, patch.object(c,'load_anchors',return_value=anchors):
            c.run_collection(dict(folder=d,source='Overture',release='fixture',radius=2500,points=1,limit=0,region='all',workers=4),threading.Event(),lambda *x:None,fetch)
            state=json.loads((Path(d)/'progress.json').read_text())
            self.assertEqual(len(state['done']),12);self.assertEqual(len(state['rows']),1);self.assertGreater(peak,1)
if __name__=='__main__':unittest.main()
