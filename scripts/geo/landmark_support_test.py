"""Run with python -B scripts/geo/landmark_support_test.py. No survey needed."""
import unittest
from types import SimpleNamespace
from landmark_scan import np
from landmark_schools import supported


class TestReturns(unittest.TestCase):
    def setUp(self):
        # A setback on the top storey, in an arbitrary local wall plane.
        self.F=SimpleNamespace(origin=np.array([42.,14.,87.]),
                               rot=np.array([[.6,0,-.8],[0,1,0],[.8,0,.6]]))
        self.pts=np.array([[0,0],[17,0],[17,7],[13,7],[13,9],[0,9]],float)
        self.wall=self.F.origin+self.pts[[[0,1,2],[0,2,3],[0,3,4],[0,4,5]]]@self.F.rot[:,:2].T

    def aperture(self,x,y,w,h,kind=60):
        start=self.F.origin+self.F.rot@np.array([x,y,.3])
        return start,w*self.F.rot[:,0],h*self.F.rot[:,1],.46,kind,6

    def test_return(self):
        fits=self.aperture(11.9,7.23,1.,1.62)
        floats=self.aperture(14.1,7.3,1.,1.51)
        clips=self.aperture(12.08,6.21,1.3,2.)
        ornament=self.aperture(8.,8.81,1.,2.,62)
        result=list(supported([fits,floats,clips,ornament],self.wall,self.F))
        self.assertEqual(len(result),2)
        self.assertIs(result[0],fits)
        self.assertIs(result[1],ornament)


    def test_packed(self):
        from landmark_districts import check_openings

        def packet(x):
            start,u,h,*_=self.aperture(x,7.23,1.,1.62,79)
            body=np.rint(np.stack([start-self.F.origin,u,h])*100).astype('<i2').tobytes()
            return body+bytes([46,79,6])

        v=self.F.origin+self.pts@self.F.rot[:,:2].T
        f=np.array([[0,1,2],[0,2,3],[0,3,4],[0,4,5]])
        self.assertEqual(check_openings(1422,v,f,[packet(11.9)]),1)
        with self.assertRaisesRegex(ValueError,'Unsupported aperture'):
            check_openings(1422,v,f,[packet(13.4)])

    def test_inner_notch(self):
        # The endpoints and centre have support, but the upper edge would
        # cross a gap. This is intentionally invisible to a five-point test.
        pts=np.array([[0,0],[8,0],[8,3],[3,3],[2,3],[0,3],
                      [8,6],[3,6],[2,6],[0,6]],float)
        tri=pts[[[0,1,2],[0,2,5],[2,6,7],[2,7,3],[4,8,9],[4,9,5]]]
        wall=self.F.origin+tri@self.F.rot[:,:2].T
        spans=self.aperture(.5,1.21,6.51,3.42)
        self.assertFalse(list(supported([spans],wall,self.F)))


class TestPortico(unittest.TestCase):
    def test_insert(self):
        from landmark_extra import footprint,groups,spatial_index,tile
        from landmark_address import DISTRICTS
        from collections import Counter
        source=spatial_index('models.js')
        key,index,_=DISTRICTS[1418][0]
        _,p,f=tile(source,key)[index]
        raw=np.asarray(p).reshape(-1,3)/10
        original=footprint(raw,np.asarray(f).reshape(-1,3))
        p,f=next((p,f) for ident,p,f in groups(source,tile) if ident==1418)
        v=np.asarray(p).reshape(-1,3)/10
        f=np.asarray(f).reshape(-1,3)
        new=footprint(v,f)
        # A new return point is rounded to the source decimetre grid.
        # Limit the maximum lateral drift instead of the area of its long sliver.
        self.assertLess(original.hausdorff_distance(new),.05)
        self.assertTrue(new.buffer(.05).covers(original))
        self.assertTrue(original.buffer(.05).covers(new))
        # Each structural seam and each of the eight shafts is closed.
        edge_counts=Counter(tuple(sorted((a,b))) for a,b,c in f
                            for a,b in ((a,b),(b,c),(c,a)))
        self.assertFalse(any(n!=2 and max(pair)>=len(raw) for pair,n in edge_counts.items()))
        normal=np.cross([0.,1.,0.],v[4]-v[0])
        normal/=np.linalg.norm(normal)
        triangle=v[f]
        delta=triangle-v[0]
        # At eye level the old full-width panel must be absent. Intersect
        # the column shafts in a horizontal slice parallel to the façade.
        y=delta[:,:,1]
        cut=delta[(y.min(1)<3.)&(y.max(1)>3.)]
        depth=cut@normal
        self.assertTrue(np.all(depth.min(1)>.72))
        self.assertEqual(len(cut[depth.max(1)<2.5]),6*16)
        self.assertEqual(len(cut[depth.max(1)<7.8]),8*16)

    def test_stale(self):
        from landmark_extra import groups,spatial_index,tile
        from landmark_address import DISTRICTS
        source=spatial_index('models.js')
        key,index,_=DISTRICTS[1418][0]
        def shifted(src,k):
            rows=tile(src,k)
            if k==key:rows[index][1][0]+=1
            return rows
        with self.assertRaisesRegex(ValueError,'Stale CityGML record'):
            list(groups(source,shifted))


if __name__=='__main__':unittest.main()
