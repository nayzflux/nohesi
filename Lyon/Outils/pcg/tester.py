"""Tests unitaires des conventions géométriques et binaires, sans sources géographiques."""
import sys
sys.dont_write_bytecode=True
import unittest
from verifier import *

class Paquet(unittest.TestCase):
    def setUp(self):
        self.data=np.array([(0,15,115,[16000,16015,16020,16050]),
                            (62499,63,74,[18000,18000,18000,18000])],dtype=RECORD)
    def test_hash_entiers_ue(self):
        self.assertEqual([h(k) for k in (0,1,-1,0x12345678)],[0,1753845952,1734902346,4125564054])
        self.assertEqual(h(-12000*0xa3d99741^-22172*0xdf17c3ef^69001),1880125160)
    def test_entete(self):
        for recs in (self.data,self.data[:0]):
            blob=encode(-250,-750,recs)
            self.assertEqual(HEADER.size,24)
            self.assertEqual(RECORD.itemsize,12)
            self.assertEqual(blob[:4],b'BGV1')
            x,y,a=decode(blob)
            self.assertEqual((x,y),(-250,-750))
            np.testing.assert_array_equal(a,recs)
    def test_invalide(self):
        blob=bytearray(encode(-250,0,self.data))
        for index in (0,12,16,20):
            bad=blob.copy();bad[index]^=1
            self.assertRaises(ValueError,decode,bad)
        self.assertRaises(ValueError,decode,encode(-250,0,self.data[::-1]))
        self.data[1]['flags']=16
        self.assertRaises(ValueError,decode,encode(-250,0,self.data))
    def test_quadrants(self):
        row=self.data[0]
        for q in range(4):
            row['flags']=1<<q
            for y in range(2):
                for x in range(2):
                    p=position(row,-1,-1,.5*x,.5*y)
                    self.assertEqual(p is not None,2*y+x==q)
    def test_pentes(self):
        row=self.data[0]
        for bits in (15,31):
            row['flags']=bits
            for u,v,cm in [(0,0,16000),(0,1,16020),(1,0,16015),(1,1,16050),
                           (.5,.5,16025 if bits==31 else 16017.5)]:
                self.assertAlmostEqual(position(row,-1,-1,u,v)[2],cm*.01,places=7)
            for t in (.15,.45,.75,.9):
                v=t if bits==31 else 1.-t
                z=position(row,0,0,t,v)[2]
                for delta in (-.000001,.000001):
                    self.assertLess(abs(z-position(row,0,0,t,v+delta)[2]),.000001)
    def test_raccord_et_rejeu(self):
        row=self.data[0]
        def points(x0,x1):
            return [(k,p) for x in range(x0,x1) for y in range(-65,-62)
                    for k,p in grainer(row,x,y) if p is not None]
        zone=points(-34,-30)
        gauche=points(-34,-32);droite=points(-32,-30)
        self.assertTrue(len(gauche)>0 and len(droite)>0)
        self.assertEqual(gauche+droite,zone)
        self.assertTrue(all(p[0]<-32 for k,p in gauche))
        self.assertTrue(all(p[0]>=-32 for k,p in droite))
        self.assertEqual(len(zone),len(set(zone)))
if __name__=='__main__':unittest.main(verbosity=2)
