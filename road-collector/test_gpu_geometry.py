import unittest
from collector import candidates
from gpu_geometry import vector_candidates, GeometryBackend
class GeometryTest(unittest.TestCase):
    def test_vector_parity(self):
        import numpy as np
        a={'lat':0,'lon':179.999}
        fs=[{'id':'a','coords':[(179.998,0),(-179.998,.001),None,(179.999,0),(179.999,0)]}]
        x=candidates(a,fs,5000);y=vector_candidates(a,fs,5000,np)
        self.assertEqual(len(x),len(y))
        for p,q in zip(x,y):
            for i in range(4):self.assertAlmostEqual(p[i],q[i],places=7)
    def test_cpu(self):
        b=GeometryBackend('CPU',lambda *a:None,candidates)
        self.assertEqual(b({'lat':0,'lon':0},[],100),[])
