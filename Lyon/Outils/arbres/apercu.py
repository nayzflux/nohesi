"""Headless Blender turntable to inspect the actual exported game geometry.

Example:
 blender -b --factory-startup --disable-autoexec -t 3 -P Outils/arbres/apercu.py -- --mode compare
"""
import sys,json,argparse,math
from pathlib import Path
import bpy
import mathutils
import numpy as np
SYS=Path(__file__).resolve().parent
sys.path.insert(0,str(SYS))
from sources import ROOT,CACHE,load
from specimens import SPEC
parser=argparse.ArgumentParser()
parser.add_argument('--mode',choices=('trees','compare','close','quai','vignette'),default='trees')
parser.add_argument('--tree',default='platane_ancien')
parser.add_argument('--samples',type=int,default=5)
parser.add_argument('--width',type=int,default=1000)
parser.add_argument('--out',default='')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'
sc.cycles.device='CPU';sc.cycles.samples=args.samples
sc.cycles.use_denoising=args.samples>=3
sc.cycles.max_bounces=2;sc.cycles.diffuse_bounces=1
sc.cycles.glossy_bounces=1;sc.cycles.transparent_max_bounces=24
sc.render.resolution_x=args.width
sc.render.resolution_y=int(args.width*(.62 if args.mode in ('close','quai','vignette') else .47))
sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGB'
sc.render.filepath=str(CACHE/((args.out or 'apercu-'+args.mode)+'.png'))
sc.render.use_persistent_data=False
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=.3
sc.world=bpy.data.worlds.new('Atmosphère')
if bpy.app.version<(5,0): sc.world.use_nodes=True
world=sc.world.node_tree
nodes=world.nodes
bg=nodes.get('Background')
bg.inputs['Color'].default_value=(.51,.72,.95,1.)
bg.inputs['Strength'].default_value=1.28
# Soft sun with pale blue fill.
bpy.ops.object.light_add(type='SUN',rotation=(math.radians(26),-math.radians(40),math.radians(7)))
sun=bpy.context.object
sun.name='Soleil';sun.data.energy=4.25;sun.data.color=(1,.904,.78);sun.data.angle=math.radians(2.4)

def material(tag):
    mat=bpy.data.materials.new(tag)
    if bpy.app.version<(5,0): mat.use_nodes=True
    nd=mat.node_tree.nodes
    link=mat.node_tree.links.new
    def new(t): return nd.new('ShaderNode'+t)
    output=nd.get('Material Output')
    vertex=new('VertexColor');vertex.layer_name='teinte'
    uv=new('TexCoord').outputs['UV']
    if tag=='leaf':
        path=CACHE/'leaf.png'
        compensation=[1,1,1]
    else:
        folder=ROOT/'Cache'/'matieres'/tag
        path=folder/'color.jpg'
        description=load(folder/'meta.json')
        compensation=1/np.array(description['linear'])
        uvscale=new('VectorMath');uvscale.operation='SCALE'
        uvscale.inputs['Scale'].default_value=1./description['scale']
        link(uv,uvscale.inputs[0]);uv=uvscale.outputs[0]
    tex=new('TexImage')
    tex.image=bpy.data.images.load(str(path),check_existing=True)
    tex.interpolation='Linear'
    link(uv,tex.inputs['Vector'])
    diffuse=new('BsdfDiffuse')
    prod=new('MixRGB');prod.blend_type='MULTIPLY';prod.inputs[0].default_value=1.
    link(tex.outputs['Color'],prod.inputs[1]);link(vertex.outputs['Color'],prod.inputs[2])
    gain=new('VectorMath');gain.operation='MULTIPLY'
    gain.inputs[1].default_value=compensation
    link(prod.outputs[0],gain.inputs[0])
    link(gain.outputs[0],diffuse.inputs['Color'])
    shader=diffuse.outputs[0]
    if tag=='leaf':
        # The same alpha test as the UE5 material; mix in front-to-back
        # transmittance for backlit branches.
        cut=new('Math');cut.operation='GREATER_THAN';cut.inputs[1].default_value=.38
        link(tex.outputs['Alpha'],cut.inputs[0])
        trans=new('BsdfTranslucent')
        link(gain.outputs[0],trans.inputs['Color'])
        mix=new('MixShader')
        mix.inputs[0].default_value=.29
        link(shader,mix.inputs[1]);link(trans.outputs[0],mix.inputs[2])
        full=new('MixShader')
        link(cut.outputs[0],full.inputs[0])
        link(new('BsdfTransparent').outputs[0],full.inputs[1])
        link(mix.outputs[0],full.inputs[2])
        shader=full.outputs[0]
    link(shader,output.inputs['Surface'])
    return mat
materials={k:material(k) for k in ('leaf','bark','planebark')}

def mesh_npz(path):
    with np.load(path) as a:
        v=a['vertices'].astype(np.float32)
        f=a['faces'];tag=str(a['material'])
        mesh=bpy.data.meshes.new(path.parent.name+'-'+path.stem)
        mesh.vertices.add(len(v));mesh.vertices.foreach_set('co',v.ravel())
        mesh.loops.add(len(f)*3);mesh.loops.foreach_set('vertex_index',f.ravel())
        mesh.polygons.add(len(f));mesh.polygons.foreach_set('loop_start',np.arange(0,len(f)*3,3,dtype=np.int32))
        mesh.update(calc_edges=True)
        layer=mesh.uv_layers.new(name='tex')
        uvs=a['uv'].copy();uvs[:,1]=1-uvs[:,1]
        layer.data.foreach_set('uv',uvs[f.ravel()].ravel())
        cl=mesh.color_attributes.new(name='teinte',type='FLOAT_COLOR',domain='POINT')
        rgb=a['color'].astype(np.float32)/255
        linear=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
        cl.data.foreach_set('color',np.column_stack([linear,np.ones(len(v),np.float32)]).ravel())
        mesh.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
        mesh.normals_split_custom_set_from_vertices(a['normals'].tolist())
        mesh.materials.append(materials[tag])
        return mesh
loaded={}
def tree(k,xy,scale=(1,1,1),yaw=0,lod=0):
    for part in ('bark','leaf'):
        path=CACHE/('modeles','lod1','lod2')[lod]/k/(part+'.npz')
        if path not in loaded: loaded[path]=mesh_npz(path)
        ob=bpy.data.objects.new(k+'_'+part,loaded[path])
        sc.collection.objects.link(ob)
        ob.scale=scale;ob.location=(*xy,0.)
        ob.rotation_euler[2]=math.radians(yaw)
def camera(position,target,angle=46,ortho=None):
    bpy.ops.object.camera_add(location=position)
    cam=bpy.context.object
    cam.rotation_euler=(mathutils.Vector(target)-mathutils.Vector(position)).to_track_quat('-Z','Y').to_euler()
    if ortho is not None:
        cam.data.type='ORTHO';cam.data.ortho_scale=ortho
    else:
        cam.data.angle=math.radians(angle)
    cam.data.clip_end=1600
    sc.camera=cam

bpy.ops.mesh.primitive_plane_add(size=420,location=(0,0,-.015))
floor=bpy.context.object
mat=bpy.data.materials.new('Sol')
if bpy.app.version<(5,0): mat.use_nodes=True
mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=(.33,.30,.253,1.)
floor.data.materials.append(mat)
if args.mode=='trees':
    items=('chene_couronne','platane_ancien','platane_quai','tilleul_allee','marronnier','sophora')
    widths=[SPEC[i].d for i in items]
    x=-.5*sum(widths)-3
    for i,k in enumerate(items):
        w=widths[i]
        tree(k,(x+w*.5,0),yaw=27*i)
        x+=w+1.12
    camera((0,-69,10),(0,0,12.5),angle=51)
elif args.mode=='compare':
    s=SPEC[args.tree]
    for i in range(3): tree(s.id,((i-1)*s.d*1.17,0),lod=i)
    camera((0,-3*s.h,.49*s.h),(0,0,.49*s.h),ortho=max(3.55*s.d,2.4*s.h))
elif args.mode=='close':
    s=SPEC[args.tree]
    tree(s.id,(0,0))
    camera((1.38,-.48*s.d,1.67),(0,0,s.stem+.10*(s.h-s.stem)),angle=74)
elif args.mode=='quai':
    inst=load(CACHE/'instances.json')
    subset=[t for t in inst if t['voie'] in ('QUAI VICTOR AUGAGNEUR','QUAI CLAUDE BERNARD')]
    origin=np.array([843060,6519228])
    nearest=sorted(subset,key=lambda t:(t['e']-origin[0])**2+(t['n']-origin[1])**2)
    origin=np.array([nearest[0]['e'],nearest[0]['n']])
    for t in nearest:
        delta=np.array([t['e'],t['n']])-origin
        if np.linalg.norm(delta)<147: tree(t['id'],tuple(delta),t['scale'],t['yaw'],lod=0 if np.linalg.norm(delta)<75 else 1)
    camera((-13,-28,1.65),(4,7,9.3),angle=67)
elif args.mode=='vignette':
    s=SPEC[args.tree]
    tree(s.id,(0,0))
    camera((0,-1.69*s.h,.063*s.h),(0,0,.48*s.h),angle=58)
bpy.ops.render.render(write_still=True)
print('OUTPUT:',sc.render.filepath)

