"""Tests indépendants du réseau et des bâtiments réels."""
import unittest
from collections import Counter
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import numpy as np
from shapely.geometry import Polygon
from shell import geometry,footprint
from enveloppe import Builder
from export import wall_info,median_rgb

class SurfaceTests(unittest.TestCase):
    def setUp(self):
        # Toit avec une cour de 2 m sur 2 et mur exposé plein sud.
        self.xyz=np.asarray([(0.,0.,12.),(10.,0.,12.),(10.,8.,12.),(0.,8.,12.),
                        (2.,2.,12.),(2.,4.,12.),(4.,4.,12.),(4.,2.,12.),
                        (0.,0.,0.),(10.,0.,0.),(10.,0.,12.),(0.,0.,12.)])
        self.ends=[np.array([4,8],np.uint32),np.array([4],np.uint32)]
        self.off=np.array([0,8,12])
        self.kinds=np.array([b'Roof',b'Wall'])
    def test_roof_hole(self):
        tri,src,uv,n,idx=geometry(self.xyz,self.kinds,self.ends,self.off,Counter())
        pts=self.xyz[tri[src==0]]
        area=.5*np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0])[:,2]
        self.assertTrue((area>0).all())
        self.assertAlmostEqual(float(area.sum()),76.)
        fp,source=footprint(self.xyz,self.kinds,self.ends,self.off,Counter())
        self.assertEqual(source,'Roof')
        self.assertAlmostEqual(fp.area,76.)
        self.assertEqual(len(fp.interiors),1)
    def test_wall_orientation(self):
        tri,src,uv,n,idx=geometry(self.xyz,self.kinds,self.ends,self.off,Counter())
        pts=self.xyz[tri[src==1]]
        norm=np.cross(pts[:,1]-pts[:,0],pts[:,2]-pts[:,0])
        self.assertTrue((norm[:,1]<0).all())
        np.testing.assert_array_equal(uv[8:],[[0,0],[10,0],[10,12],[0,12]])
    def test_ground_start(self):
        data=self.xyz.copy()
        data[:,0]+=842500;data[:,1]+=6519200;data[:,2]+=166.293
        tri,src,uv,n,idx=geometry(data,self.kinds,self.ends,self.off,Counter())
        np.testing.assert_allclose(uv[8:],[[0,0],[10,0],[10,12],[0,12]],atol=1e-5)
    def test_reverse_roof(self):
        pts=self.xyz.copy()
        pts[:4]=pts[:4][::-1]
        stats=Counter()
        tri,src,uv,n,idx=geometry(pts,self.kinds,self.ends,self.off,stats)
        self.assertEqual(stats['roof_flips'],1)
        self.assertGreater(n[0,2],.999)
    def test_builder(self):
        g=Polygon([(0,0),(10,0),(10,8),(0,8)],holes=[[(2,2),(4,2),(4,4),(2,4)]])
        b=Builder();b.begin(99,4);b.extrusion(g,5,17,'stone',(188,173,149),('roof',(120,90,80)))
        d=dict(b.arrays())
        self.assertEqual(len(d['stone']['faces']),16)
        p=d['roof']['vertices'][d['roof']['faces']]
        self.assertAlmostEqual(float(.5*np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])[:,2].sum()),76.)
        self.assertTrue(np.all(d['stone']['levels']==4))
    def test_wall_attributes(self):
        d=dict(vertices=self.xyz[8:],faces=np.array([[0,1,2],[0,2,3]],np.int32),
               uv=np.asarray([[0,0],[10,0],[10,12],[0,12]],np.float32),building_id=np.array([178000004]*2,np.int32),
               surface_id=np.array([2,2],np.int32),color=np.zeros((4,3),np.uint8))
        wall_info(d,{178000004:4},{(178000004<<32)+2:[174,112,74,2]},Counter())
        np.testing.assert_array_equal(d['wall_size'],np.array([[10,12]]*4))
        np.testing.assert_array_equal(d['color'],[[174,112,74]]*4)
        self.assertTrue(np.all(d['levels']==4))
    def test_rgb(self):
        colors,n=median_rgb(np.array([[120,100,80],[250,60,55],[142,80,40]],np.uint8),np.array([0,0,0]),2)
        np.testing.assert_array_equal(colors,[[142,80,55],[0,0,0]])
        np.testing.assert_array_equal(n,[3,0])

if __name__=='__main__':unittest.main()

