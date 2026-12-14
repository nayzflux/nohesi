"""Run with python -B scripts/geo/mesh_test.py. Offline, no external fixtures required."""
import unittest
import io
import json
import hashlib
import tempfile
import pickle
from pathlib import Path
from unittest.mock import MagicMock, patch
from contextlib import redirect_stdout
from mesh_rectify import corridor, rectify, render
from mesh_survey import choose_gaps, depth_center, distribute, distinct_walls
from mesh_municipal import changed
from types import SimpleNamespace
from mesh_tiles import Frame, CACHE, uncertain_span, Store, BudgetExhausted
import mesh_stream
from mesh_stream import SharedLeaves, live_set, select_fronts
import numpy as np


def wall(name,depth,colour,x0=0.,x1=4.,reverse=False):
    points=np.array([[x0,0,depth],[x1,0,depth],[x1,3,depth],[x0,3,depth]])
    triangles=np.array([[0,1,2],[0,2,3]])
    if reverse: triangles=triangles[:,::-1]
    uv=np.array([[0.,1.],[1.,1.],[1.,0.],[0.,0.]])
    texture=np.full((24,32,3),colour,dtype='u1')
    return name,(points,triangles,uv,texture)


def project(*parts):
    return render(parts,(32,24),(0.,0.,1.,0.,3.,1),8,.9)


class TestProjection(unittest.TestCase):
    def test_municipal_keeps_old_ids_and_reprojects_only_changed_frames(self):
        face=(1.,0.,4.,5.,8.,160.,170.,-1.,30.,161.)
        new=dict(id=1,walls=[face])
        fp=dict(key=45,base=160.,eave=171.,walls=[
            [0,0.,0.,3.,0.,160.],[0,3.,0.,0.,3.,160.],[0,0.,3.,0.,0.,160.]])
        other=dict(fp,key=67)
        tile=dict(models=[dict(new,id=0),new],footprints=[fp,other])
        prior=dict(footprints=[dict(fp,walls=[row[:5]+[170.] for row in fp['walls']])])
        data=dict(changed(tile,1,prior))
        self.assertEqual(len(data),4)
        self.assertEqual(data['models',1,0],((5.,4.),(1.,0.),3.,160.,170.,-1,.9))
        self.assertEqual(data['footprints',67,0],((0.,0.),(1.,0.),3.,160.,171.,-1,2.5))
        prior['footprints'][0]['eave']=180.
        self.assertEqual(len(dict(changed(tile,1,prior))),7)
        tile['footprints'].append(dict(fp,walls=fp['walls'][:2]))
        self.assertNotIn(('footprints',45,1),dict(changed(tile,1,prior)))

    def test_partial_excludes_every_possible_occluder_not_geometry_behind(self):
        front=wall('main',0,(10,35,90))
        holes=[(0,1,.4,0,3),(1,3,-.4,0,3),(3,4,.9,1,3)]
        image,mask,used,depth=render([front],(32,24),(0.,0.,1.,0.,3.,1),8,.9,
                                     with_depth=True,holes=holes)
        self.assertEqual(used,['main'])
        self.assertTrue((mask[:,:8]==0).all() and (mask[:16,24:]==0).all())
        self.assertTrue((mask[:,8:24]==255).all() and (mask[16:,24:]==255).all())
        self.assertTrue((image[mask==0]==0).all())
        self.assertTrue(((depth>0)==(mask>0)).all())

    def test_leaf_box_projection_respects_orientation_and_slab(self):
        span=uncertain_span(0,0,1,0,-1,(1,-2,3,-1),(-5,1.5))
        self.assertEqual(span,(.8,3.2,2.2))
        self.assertIsNone(uncertain_span(0,0,1,0,1,(0,-5,1,-2),(-1.5,5)))
        # A long leaf can cross the whole corridor with every corner outside.
        self.assertEqual(uncertain_span(0,0,1,0,1,(0,-10,1,10),(-1.5,5)),(-.2,1.2,5.4))

    def test_spatial_priority_spreads_a_limited_budget(self):
        a=dict(origin=(1,1),direction=(1,0),width=10)
        b=dict(origin=(100,1),direction=(1,0),width=10)
        choices=[(10,('models',1,1),a),(9,('models',1,2),a),
                 (8,('models',2,1),b),(2,('models',2,2),b)]
        self.assertEqual(distribute(choices,2),[choices[0],choices[2]])

    def test_precise_search_old_uv_and_depth(self):
        old=dict(origin=(0.,0.),direction=(1.,0.),facing=1)
        current=dict(origin=(.2,1.4),direction=(1.,0.),width=4.)
        center=depth_center(old,current)
        self.assertAlmostEqual(center,1.4)
        self.assertEqual(corridor((0.,0.),(1.,0.),1,center),(0.,1.4))
        city=SimpleNamespace(store=SimpleNamespace(fetch=True),
            candidates=lambda *args: ['one'],
            parts=lambda name:[wall('main',1.45,(2,4,8),1.,4.)[1]])
        _,mask,used,mm=rectify(city,(0.,0.),(1.,0.),4.,0.,3.,1,.9,8,True,center)
        self.assertEqual(used,['one'])
        self.assertTrue((mask[:,:8]==0).all() and (mm[:,:8]==0).all())
        self.assertTrue((mm[:,8:]==32768+1450).all())
        # A rounded axis is not of unit length.
        dx,dz=.923,.384
        x,z=corridor((0.,0.),(dx,dz),-1,center)
        self.assertAlmostEqual(x*dx+z*dz,0)
        self.assertAlmostEqual(x*dz-z*dx,center)

    def test_fill_prefers_shared_leaves_and_never_partially_funds_a_wall(self):
        gaps=[(0,(6,1),{'a'}),(1,(4,2),{'a'}),(2,(9,3),{'b'}),
              (3,(10,4),{'c','d'})]
        batches,chosen=choose_gaps(gaps,1)
        self.assertEqual(chosen,{'a'})
        self.assertEqual(set(batches),{0,1})
        self.assertEqual(choose_gaps(gaps,3)[1],{'a','b'})
        self.assertEqual(choose_gaps(gaps,4)[1],{'a','b','c','d'})

    def test_stream_lifetime_and_checksum(self):
        batches={1:[(0,None,{'a','b'},1),(1,None,{'c'},2)],2:[(2,None,{'a','c'},1)]}
        uses,peak=live_set(batches)
        self.assertEqual(uses,{'a':2,'b':1,'c':2})
        self.assertEqual(peak,2)
        source=SimpleNamespace(read=MagicMock(side_effect=lambda n,persist: n.encode()))
        log=io.StringIO()
        stream=SharedLeaves(source,uses,log,10)
        for rows in batches.values():
            for _,_,names,_ in rows:
                for n in names: self.assertEqual(stream.read(n),n.encode())
                stream.release(names)
        self.assertEqual(source.read.call_count,3)
        self.assertTrue(all(call.kwargs==dict(persist=False) for call in source.read.call_args_list))
        self.assertEqual(stream.peak,2)
        self.assertEqual(stream.size,0)
        self.assertFalse(stream.raw)
        with self.assertRaises(ValueError): stream.read('a')
        for line in log.getvalue().splitlines():
            name,size,digest=json.loads(line)
            self.assertEqual((size,digest),(1,hashlib.sha256(name.encode()).hexdigest()))

    def test_fragment_uses_only_already_funded_leaves(self):
        wall=dict(base=0,top=10,width=7)
        fragment=dict(wall,covered=12)
        requests={1:[(1,wall,{'a','b'},120),(2,fragment,{'b','c'},500)],
                  2:[(3,fragment,{'a'},100),(4,wall,{'c'},70)]}
        selected=select_fronts(requests,100,.65)
        self.assertEqual([r[0] for rows in selected.values() for r in rows],[1,3])
        self.assertEqual(live_set(selected)[0],{'a':2,'b':1})

    def test_same_footprint_corner_rejects_conflicting_frames(self):
        w=dict(origin=(0.,0.),direction=(1.,0.),width=4,base=0,top=3,facing=1)
        survey=dict(models=[],footprints=[dict(key=8,walls=[w,w]),
                                          dict(key=8,walls=[w,dict(w,top=4)])])
        self.assertEqual([key for key,_,_ in distinct_walls(survey)],[('footprints',8,0)])

    def test_stream_joint_wall_and_municipal_write(self):
        source=SimpleNamespace(read=MagicMock(return_value=b'leaf'),calls=0,downloaded=0)
        city=SimpleNamespace(store=source,candidates=lambda *args: ['one'])
        def parts(name):
            city.store.read(name)
            return [wall('one',0,(60,10,20))[1]]
        city.parts=parts
        w=dict(origin=(0.,0.),direction=(1.,0.),width=4,base=0,top=3,
               facing=1,reach=.9,center=0.)
        queues={(7,group):[(('models',group,0),w,{'one'},100)] for group in (0,1)}
        args=SimpleNamespace(memory_mb=1,megabytes=1,interval=.5,municipal=True,
                             output_mb=1,reserve_gb=0)
        log=io.StringIO()
        reader=source.read
        with tempfile.TemporaryDirectory() as tmp:
            local,extra=Path(tmp)/'old',Path(tmp)/'new'
            with patch.object(mesh_stream,'CACHE',local),patch.object(mesh_stream,'MUNICIPAL',extra):
                with redirect_stdout(io.StringIO()):
                    mesh_stream.project(city,queues,live_set(queues)[0],log,args)
            for group,(root,views) in enumerate(((local,'walls'),(extra,'mesh'))):
                for folder in (views,'depth'):
                    data=pickle.loads((root/folder/'7.pkl').read_bytes())
                    self.assertEqual(set(data),{('models',group,0)})
        self.assertEqual(reader.call_count,1)
        self.assertEqual(len(log.getvalue().splitlines()),3)

    def test_resume_only_remembers_completed_rejections(self):
        key=('models',8,7)
        stamp='exact-geometry'
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'stream-test.jsonl'
            path.write_text('\n'.join(json.dumps(item) for item in (
                {'version':1}, ['one',48,'0'*64],
                [1,key,25,100,['one'],stamp,.30],
                [2,key,25,100,['one'],stamp,.12],
                [3,key,0,100,['one'],stamp,.30],
            )),encoding='utf8')
            # Last line is incomplete. An accepted but uncommitted view must
            # also be eligible for a retry if colour/depth did not publish.
            self.assertEqual(mesh_stream.examined(path.parent),{(1,key,stamp)})

    def test_pause_between_walls_publishes_last_pair(self):
        source=SimpleNamespace(read=MagicMock(return_value=b'leaf'),calls=0,downloaded=0)
        city=SimpleNamespace(store=source,candidates=lambda *args: ['one'])
        w=dict(origin=(0.,0.),direction=(1.,0.),width=4,base=0,top=3,
               facing=1,reach=.9,center=0.)
        queues={(7,0):[(('models',i,0),w,{'one'},100) for i in range(2)]}
        with tempfile.TemporaryDirectory() as tmp:
            local=Path(tmp)
            args=SimpleNamespace(memory_mb=1,megabytes=1,interval=.5,municipal=False,
                                 output_mb=1,reserve_gb=0,pause_file=local/'stop')
            def parts(name):
                city.store.read(name)
                args.pause_file.touch()
                return [wall('one',0,(60,10,20))[1]]
            city.parts=parts
            with patch.object(mesh_stream,'CACHE',local),redirect_stdout(io.StringIO()):
                mesh_stream.project(city,queues,live_set(queues)[0],io.StringIO(),args)
            for folder in ('walls','depth'):
                data=pickle.loads((local/folder/'7.pkl').read_bytes())
                self.assertEqual(set(data),{('models',0,0)})

    def test_transient_mesh_skips_disk_not_budget(self):
        with tempfile.TemporaryDirectory() as folder:
            store=Store(folder,True,requests_limit=1)
            store.session=MagicMock()
            resp=store.session.get.return_value.__enter__.return_value
            data=b'b3dm'+b'\1\0\0\0'+b'\x0c\0\0\0'
            resp.headers={'Content-Length':len(data)}
            resp.iter_content.return_value=[data]
            with self.assertRaises(ValueError): store.read('root.json',persist=False)
            self.assertEqual(store.read('Tile-1/m-1.b3dm',persist=False),data)
            self.assertEqual(store.downloaded,len(data))
            self.assertEqual(store.size,0)
            self.assertFalse(list(store.path.iterdir()))
            with self.assertRaises(BudgetExhausted): store.read('Tile-1/m-2.b3dm',persist=False)

    def test_stream_waits_for_public_source_and_does_not_charge_a_cached_leaf_twice(self):
        with tempfile.TemporaryDirectory() as folder, patch('mesh_tiles.time.sleep') as wait:
            store=Store(folder,True,requests_limit=2)
            busy=MagicMock(status_code=429,headers={'Retry-After':'60'})
            data=b'b3dm'+(1).to_bytes(4,'little')+(12).to_bytes(4,'little')
            ok=MagicMock(status_code=200,headers={'Content-Length':len(data)})
            ok.iter_content.return_value=[data]
            store.session=MagicMock()
            store.session.get.return_value.__enter__.side_effect=[busy,ok]
            self.assertEqual(store.read('Tile-1/m-1.b3dm',persist=False),data)
            wait.assert_any_call(60)
            self.assertEqual(store.calls,2)
            self.assertEqual(store.downloaded,len(data))
            self.assertEqual(store.size,0)

    def test_occluded_mask(self):
        main=wall('main',0,(10,35,90))
        object_in_front=wall('blocker',2,(20,100,80),1,3)
        for parts in ((main,object_in_front),(object_in_front,main)):
            image,mask,used=project(*parts)
            self.assertEqual(used,['main'])
            self.assertTrue((mask[:,:8]==255).all())
            self.assertTrue((mask[:,8:24]==0).all())
            self.assertTrue((image[:,8:24]==0).all())
            self.assertTrue((image[:,24:]==[10,35,90]).all())

    def test_no_backfaces_or_wrong_levels(self):
        for part in (wall('reversed',0,95,reverse=True),wall('too far',-1.6,95)):
            _,mask,used=project(part)
            self.assertFalse(mask.any())
            self.assertEqual(used,[])

    def test_no_seam_and_texture_orientation(self):
        main=wall('sheet',0,90)
        main[1][3][:12,:16]=[10,40,90]
        image,mask,used=project(main)
        self.assertTrue((mask==255).all())
        self.assertTrue((image[:12,:16]==[10,40,90]).all())
        self.assertTrue((image[12:]==90).all())

    def test_depth_tracks_recessed_windows_but_not_occluders(self):
        # A facade on the edge of the game footprint tolerance. The recessed
        # glazing is still part of that facade, beyond the nominal tolerance.
        glazing=wall('glass',-1.10,80)
        main=wall('front',-.80,125,0,3)
        tree=wall('obstacle',2.,15,1,2)
        image,mask,used,depth=render([main,glazing,tree],(32,24),(0.,0.,1.,0.,3.,1),
                                     8,.9,with_depth=True)
        self.assertEqual(used,['front','glass'])
        self.assertTrue(np.all((depth==0)==(mask==0)))
        self.assertTrue((depth[:,8:16]==0).all())
        self.assertTrue((depth[:,:8]==32768-800).all())
        self.assertTrue((depth[:,24:]==32768-1100).all())
        self.assertTrue((image[:,24:]==80).all())

    @unittest.skipUnless((CACHE/'RAF20.tac').is_file(),'No offline IGN grid')
    def test_height_reference(self):
        frame=Frame((CACHE/'RAF20.tac').read_bytes())
        self.assertAlmostEqual(frame.geoid(4.83365,45.7578),49.4,delta=.2)
        p=frame.local(np.array([[4441581.953155,377483.619826,4546861.016039]]*2))[0]
        self.assertTrue(1871<p[0]<1888 and -295<p[2]<-274 and 166<p[1]<171)


if __name__=='__main__':
    unittest.main()
