"""Tests hors réseau du découpage, des protections de collecte et de la continuité d'un sous-lot."""
import hashlib
from io import BytesIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock,patch
import laspy
import numpy as np
from pyproj import CRS
import rasterio
from rasterio.windows import from_bounds
import collecte
from domaine import CACHE,ZONE,RETOUR,ALLER,grille,secteur,fichier,lire

MINI=(842869,6519097,842933,6519161)
WINDOW=CACHE/'842869_6519097_842933_6519161'

class Cadre(unittest.TestCase):
    def test_decoupage(self):
        self.assertEqual(set(grille(ZONE)),{(x,y) for x in range(18420,18440,5) for y in range(51740,51755,5)})
        self.assertEqual(set(grille(MINI)),{(18425,51745),(18430,51745)})
        self.assertLess(np.linalg.norm(np.array(ALLER.transform(*RETOUR.transform(*ZONE[:2])))-ZONE[:2]),.0001)

    def test_bornes(self):
        for bbox in [(4,45,5,46),(842000,6519000,846000,6519100),(842000,6519000,844000,6520200),
                     (843000,6519000,842000,6519100)]:
            with self.assertRaises(ValueError): secteur(bbox)

    def test_reference(self):
        ref=lire(collecte.PIN)
        self.assertEqual(tuple(ref['bbox_epsg2154']), ZONE)
        self.assertEqual(sum(it['size'] for it in ref['fichiers'].values()),3_814_704_481)
        for k in ('nuage','dalles'):
            for ij in grille(ZONE):
                name=fichier(k,ij).name
                it=ref['fichiers'][name]
                self.assertEqual(it['url'],collecte.BASE+collecte.PREFIX[k]+name)
                self.assertRegex(it['sha256'],r'^[0-9a-f]{64}$')
                self.assertEqual(it['campagne'],'2023')

class Collecte(unittest.TestCase):
    def setUp(self):
        CACHE.mkdir(parents=True,exist_ok=True)
        self.temp=tempfile.TemporaryDirectory(dir=CACHE,prefix='test-collecte-')
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name)
        self.ij=(18425,51745)
        self.dest=self.root/'18425_51745.laz'
        self.info=dict(feature_id='test.1',url=collecte.BASE+collecte.PREFIX['nuage']+self.dest.name)
        header=laspy.LasHeader(point_format=3,version='1.2')
        header.offsets=[1842500.,5174500.,0.]
        header.add_crs(CRS.from_epsg(3946))
        data=laspy.LasData(header)
        data.x=np.array([1842510.,1842510.04]);data.y=np.array([5174501.,5174502.])
        data.z=np.array([171.,171.01])
        stream=BytesIO()
        data.write(stream,do_compress=True)
        self.blob=stream.getvalue()
        self.pin={self.dest.name:dict(url=self.info['url'],size=len(self.blob),
                                     sha256=hashlib.sha256(self.blob).hexdigest())}
        self.client=Mock()
        from contextlib import nullcontext
        self.response=Mock(status_code=200,headers={'Content-Length':str(len(self.blob))})
        self.response.iter_content.return_value=[self.blob[:100],self.blob[100:]]
        self.client.get.return_value=nullcontext(self.response)

    def fetch(self,budget=2_000_000):
        with patch.object(collecte,'DONNEES',self.root),patch.object(collecte,'RESERVE',0):
            return collecte.telecharger(self.client,self.dest,self.info,'nuage',self.ij,self.pin,budget)

    def test_succes(self):
        data=self.fetch()
        self.assertEqual(data['sha256'],self.pin[self.dest.name]['sha256'])
        self.assertEqual(lire(self.dest.with_suffix('.laz.json')),data)
        self.assertEqual(self.dest.read_bytes(),self.blob)
        with self.assertRaises(ValueError): self.fetch()
        self.assertEqual(self.dest.read_bytes(),self.blob)

    def test_budget(self):
        self.assertIsNone(self.fetch(1))
        self.response.iter_content.assert_not_called()
        self.assertEqual(list(self.root.iterdir()),[])

    def test_tronque(self):
        self.response.iter_content.return_value=[self.blob[:-1]]
        with self.assertRaises(ValueError):self.fetch()
        self.assertEqual(list(self.root.iterdir()),[])

    def test_divergence(self):
        self.pin[self.dest.name]['sha256']='0'*64
        with self.assertRaises(ValueError):self.fetch()
        self.assertEqual(list(self.root.iterdir()),[])

    def test_redirection(self):
        self.response.status_code=302
        with self.assertRaises(ValueError):self.fetch()
        self.assertEqual(list(self.root.iterdir()),[])

@unittest.skipUnless((WINDOW/'sol.tif').exists() and (CACHE/'sol.tif').exists(),
                     "Générer le lot de contrôle de 64 m pour la comparaison croisée.")
class Recouvrement(unittest.TestCase):
    def test_jonction(self):
        for name,threshold in [('sol.tif',0.),('sol_naturel.tif',0.),('qualite.tif',0.),('ortho.tif',1.)]:
            with self.subTest(name=name),rasterio.open(CACHE/name)as a,rasterio.open(WINDOW/name)as b:
                self.assertEqual(tuple(b.bounds),MINI)
                source=a.read(window=from_bounds(*b.bounds,a.transform))
                delta=np.abs(source.astype(float)-b.read())
                self.assertLessEqual(float(delta.max()),threshold)

if __name__=='__main__':unittest.main(verbosity=2)
