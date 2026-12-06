import unittest,tempfile,threading,csv
from pathlib import Path
import collector as c
class Paths(unittest.TestCase):
    def test_custom_output(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); a=p/'input.csv'; a.write_text('region,name,lat,lon,source\nna,Test,40,-120,test\n')
            out=p/'custom.csv'; settings=dict(anchors=str(a),output=str(out),source='Overture',release='fixture',radius=2500,points=1,limit=1,region='all')
            c.run_collection(settings,threading.Event(),lambda *x:None,lambda *x:[])
            self.assertTrue(out.exists());self.assertTrue((p/'custom.csv.progress'/'progress.json').exists())
            c.run_collection(settings,threading.Event(),lambda *x:None,lambda *x:[])
            settings['output']=str(a)
            with self.assertRaises(ValueError):c.run_collection(settings,threading.Event(),lambda *x:None)
