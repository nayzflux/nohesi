"""Small offline regression set for the LiDAR and colour survey.

Run python -B scripts/roof-tests.py using the same local dependencies as
ortho.py. No map files, elevation rasters or network connections are used.
"""
import base64
import gzip
import json
import pickle
import struct
import unittest
import zlib
from collections import Counter
from pathlib import Path
from runpy import run_path
from unittest.mock import Mock, patch

from roof_source import Patch, cv, np, footprint_key
from roof_geometry import fit, fitted_height, plan
from roof_wings import offset_ridge, wings
from roof_analysis import features, swatches
from roof_multi import measure
from roof_municipal import cached, extension
from roof_calibration import assess, shape, steps
from roof_level import encode, checksum


class RoofSurvey(unittest.TestCase):
    def setUp(self):
        self.ring = np.array([[0,0],[24,0],[24,12],[0,12]], dtype=float)
        self.contours = [(self.ring*10).astype('i').ravel().tolist()]
        self.patch = Patch(self.ring,.25)
        self.mask = self.patch.region([self.ring])
        self.inner = cv.erode(self.mask,np.ones((5,5),'B'))
        self.z,self.x = np.indices(self.patch.shape)*.25-.5

    def test_templates_reject_outliers_and_recover_all_slopes(self):
        xz = np.column_stack([self.x.ravel(),self.z.ravel()])
        for kind in range(12):
            with self.subTest(kind=kind):
                height = fitted_height(xz,[self.ring],0,(kind,2.4,184.,0))
                laser = np.rint(height*100).astype('H').reshape(self.patch.shape)
                laser[10:15,12:17] += 160  # chimney
                laser[::7] = 0  # missing returns
                form = fit(self.patch,[self.ring],laser,self.inner,0)
                self.assertIsNotNone(form)
                self.assertEqual(form[0],kind)
                self.assertAlmostEqual(form[1],2.4 if kind else 0,places=1)
        self.assertIsNone(fit(self.patch,[self.ring],laser*0,self.inner,0))

    def test_crest_and_valley_are_distinct(self):
        triangles = np.array([[0,1,2],[0,2,3],[3,2,4],[3,4,5]])
        for ridge in [True,False]:
            y = 188 if ridge else 184
            points = np.array([[0,186,0],[24,186,0],[24,y,6],[0,y,6],[24,186,12],[0,186,12],[0,165,0]],'d')
            planes,_,_,_,edges = plan(self.patch,points,triangles)
            self.assertEqual(len(planes)-1,2)
            self.assertEqual(len(edges),int(ridge))

    def test_cyan_requires_matching_surface_returns(self):
        image = np.full((*self.patch.shape,3),(146,140,91),'B')
        groups = (self.mask>0).astype('i')
        planes = [None,(0,.35,[])]
        surface = 180+.35*self.z
        lidar = np.rint(surface*100).astype('H')
        self.assertIsNone(swatches(image,groups,planes)[0])
        self.assertIsNone(swatches(image,groups,planes,(lidar+150,surface))[0])
        colour, values = swatches(image,groups,planes,(lidar,surface))
        self.assertGreater(colour[0]&31,colour[0]>>11)
        self.assertEqual(values[1],colour)
        image[:,:,:] = (87,145,98)
        self.assertIsNone(swatches(image,groups,planes,(lidar,surface))[0])

    def test_absolute_roof_level_excludes_reserved_heights(self):
        xz = np.column_stack([self.x.ravel(),self.z.ravel()])
        fold = ((np.floor(xz[:,0])+2*np.floor(xz[:,1]))%5).astype('i')
        profile = ((0,0),0,(1,2.4,184.,0.),[])
        kind,depth,relative = shape([self.ring],True,profile,None,None)
        dz = relative(xz)
        measured = 186.4+dz
        measured[(fold==3)&(xz[:,0]<3)] += 4
        a = assess(165.,17.,kind,depth,dz,measured,fold,.95)
        self.assertEqual(a['level'],186.4)
        self.assertLess(a['mae'],.001)
        measured[fold==0] += 5
        b = assess(165.,17.,kind,depth,dz,measured,fold,.95)
        self.assertEqual(a['level'],b['level'])
        self.assertAlmostEqual(b['mae'],5)
        # A missing tower must never collapse to a ground return.
        bad = assess(165.,22.,'flat',0.,dz*0,dz*0+166.,fold,.99)
        self.assertEqual(bad['level'],187.)
        # Two large wings of similar size need their own volume profiles.
        stairs = np.where(xz[:,0]<11.4,175.,185.)
        self.assertEqual(steps(stairs)['upper'],185.)
        self.assertEqual(steps(stairs)['lower'],175.)
        mixed = assess(165.,10.,'unknown',0.,dz*0,stairs,fold,.95)
        self.assertNotEqual(mixed['status'],'level')
        stamp = checksum(self.contours)
        encoded = base64.b64decode(encode({0xffffff:(186.4,stamp)}))
        self.assertEqual(encoded,struct.pack('<3sHB',b'\xff\xff\xff',1864,stamp))

    def test_two_wings_with_different_eaves_have_one_absolute_peak(self):
        wings_data = (0,120,[(0,1,0,1,24,0),(0,0,0,0,0,40)],.1)
        kind,depth,relative = shape([self.ring],False,None,wings_data,None)
        self.assertEqual((kind,depth),('wings',4.))
        # A point exactly under the dividing wall sees the higher wing.
        np.testing.assert_allclose(relative(np.array([[6.,0],[6.,6],[12.,0],[18.,0]])),[-4.,-1.6,0.,0.])
        offset = (0,102,24,16,.1)
        kind,depth,relative = shape([self.ring],True,None,None,offset)
        self.assertEqual(kind,'offset')
        np.testing.assert_allclose(relative(np.array([[6.,0],[6.,4.8],[6.,12]])),[-2.4,0.,-1.6],atol=1.e-10)

    def test_municipal_mesh_preserves_fallback_but_counts_it_only_once(self):
        survey = run_path(str(Path(__file__).with_name('roof-survey.py')))
        pack = run_path(str(Path(__file__).with_name('roof-pack.py')))['pack']
        mesh = [0,[0,1860,0,240,1860,0,240,1880,60,0,1880,60,
                   240,1860,120,0,1860,120,0,1650,0],[0,1,2,0,2,3,3,2,4,3,4,5]]
        def encoded(data):
            return {1: base64.b64encode(zlib.compress(json.dumps(data).encode())).decode()}
        key = footprint_key(self.contours)
        tiles = encoded([[],[],[],[[210,0,1,self.contours,0]]])
        original = encoded([mesh,[1,[],[]]])
        def load(version=1, start=2, handle=key, extra=None):
            return extension(1,encoded([version,start,[[0,handle]],
                                        [mesh] if extra is None else extra]),tiles,original)
        ext = load()
        self.assertEqual(ext.skipped,{key})
        with self.assertRaises(ValueError):
            load(start=1)
        with self.assertRaises(ValueError):
            load(handle=key+1)
        with self.assertRaises(ValueError):
            load(version=2)
        photo = np.full((self.patch.h*2,self.patch.w*2,3),(90,110,175),'B')
        laser = np.rint(18600+np.minimum(self.z,12-self.z)*100/3).astype('H')
        with patch.object(Patch,'get',lambda _,lidar=False:laser if lidar else photo):
            city = survey['survey_models'](ext.meshes,ext.start)
        self.assertEqual(set(city),{2})
        self.assertEqual(len(city[2][2]),2)
        self.assertEqual(len(city[2][3]),1)
        path = Mock()
        path.read_bytes.return_value = gzip.compress(pickle.dumps((ext.stamp,city)))
        self.assertEqual(cached(path,ext),city)
        self.assertIsNone(cached(path,load(extra=[mesh,mesh])))
        self.assertEqual(cached(path,load(extra=[])),{})
        shell = {key:((0x8c21,1),33,(1,1.8),[])}
        active, added, fallback = Counter(), Counter(), Counter()
        result = pack(1,{},shell,{},{},{},city,ext.skipped,active,added,fallback)
        raw = zlib.decompress(base64.b64decode(result))
        self.assertEqual(struct.unpack_from('<HHH',raw),(1,1,2))
        self.assertEqual(raw[-10:-7],key.to_bytes(3,'little'))
        self.assertEqual(struct.unpack_from('<HBBBBB',raw,len(raw)-7),(0x8c21,1,33,1,18,0))
        self.assertEqual((active+added)['footprints'],0)
        self.assertEqual(added['models'],1)
        self.assertEqual(added['pans'],2)
        self.assertEqual(fallback['sloped'],1)
        with self.assertRaises(ValueError):
            pack(1,city,shell,{},{},{},city,ext.skipped,active,added,fallback)

    def test_opposite_slopes_need_not_share_an_eave(self):
        roof = np.minimum(184+self.z*.4,186+(12-self.z)*.2)
        laser = np.rint(roof*100).astype('H')
        with patch.object(Patch,'get',return_value=laser):
            _,fraction,left,right,error = offset_ridge(self.contours,10)
        self.assertLess(error,.12)
        self.assertAlmostEqual(abs(left-right)*.1,2,delta=.2)
        self.assertGreater(abs(fraction/255-.5),.05)

    def test_stepped_wings_and_unsupported_stacks(self):
        photo = np.zeros((*self.patch.shape,3),'B')
        photo[:,:] = (85,110,167)
        z = self.z
        roof = np.where(self.x<12,185+np.minimum(z,12-z)*.3,188.)
        laser = np.rint(roof*100).astype('H')
        with patch.object(Patch,'get',lambda _,lidar=False:laser if lidar else photo):
            normal,distance,parts,error = wings(self.contours,0,10)
        self.assertEqual(normal,0)
        self.assertAlmostEqual(distance*.1,12,delta=.3)
        self.assertEqual(parts[1][3],0)
        self.assertIn(parts[0][3],(1,2))
        # If the clipped wing is a little wider than long, the local basis
        # rotates a quarter-turn. Its reconstructed ridge is still east-west.
        self.assertEqual((parts[0][2]+64*(parts[0][3]-1))%128,0)
        self.assertLess(error,.12)
        planes = [None,(0,.3,[])]
        groups = (self.mask>0).astype('i')
        _,colours = swatches(photo,groups,planes)
        self.assertEqual(colours[1][1]&3,1)
        laser[18:23,21:26] += 165
        image = cv.resize(photo,None,fx=2,fy=2)
        seen = features(self.patch,image,planes,groups,roof,laser,groups,colours)
        self.assertEqual(len(seen),1)
        self.assertAlmostEqual(seen[0][6],1.65,delta=.1)
        groups[20,23] = 0  # an unsupported centre invalidates the whole fitting
        self.assertFalse(features(self.patch,image,planes,groups,roof,laser,groups,colours))

    def test_multiple_ridges_use_no_withheld_height(self):
        x = self.x
        roof = np.where(x<12,184.5+np.minimum(x,12-x)*.31,184+np.minimum(x-12,24-x)*.33)
        laser = np.rint(roof*100).astype('H')
        row,col = np.indices(laser.shape)
        record = (0,42,110,0,0,self.contours,(12345,1),0)
        def replay(source):
            with patch.object(Patch,'get',return_value=source):
                return measure(record,lambda _:176.,Counter())
        fit = replay(laser)
        self.assertIsNotNone(fit)
        self.assertEqual(len(fit[0]),4)
        self.assertLess(fit[4][2],.04)
        corrupt = laser.copy()
        corrupt[(row+2*col)%5==0] += 150
        other = replay(corrupt)
        np.testing.assert_array_equal(fit[0],other[0])
        self.assertEqual(fit[1],other[1])
        self.assertGreater(other[4][2],1.4)
        self.assertIsNone(replay(np.full_like(laser,18600)))


if __name__ == '__main__':
    unittest.main()
