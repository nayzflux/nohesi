"""Aperçus de contrôle hors éditeur, dans une instance Blender sans interface."""
from pathlib import Path
import argparse, sys
from math import radians
import bpy
import numpy as np
from mathutils import Vector

cache=Path(__file__).resolve().parents[2]/'Cache'/'parc'
(cache/'apercus').mkdir(parents=True,exist_ok=True)
p=argparse.ArgumentParser()
p.add_argument('modeles',nargs='*',default=['citadine','break','suv','utilitaire','bus'])
p.add_argument('--source',default='modeles')
p.add_argument('--angles',default='avant,arriere')
p.add_argument('--ensemble',action='store_true')
p.add_argument('--taille',type=int,default=1280)
p.add_argument('--samples',type=int,default=16)
args=p.parse_args(sys.argv[sys.argv.index('--')+1:])

bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'
sc.render.threads_mode='FIXED'
sc.render.threads=1
sc.render.resolution_x=args.taille
sc.render.resolution_y=int(args.taille*.585)
sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGB'
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.cycles.samples=args.samples
sc.cycles.max_bounces=4
sc.cycles.transparent_max_bounces=5
sc.cycles.use_denoising=True
sc.cycles.use_adaptive_sampling=True
sc.cycles.adaptive_threshold=.04

world=bpy.data.worlds.new('Studio')
sc.world=world
if bpy.app.version<(5,0,0):world.use_nodes=True
sky=world.node_tree.nodes.get('Background')
sky.inputs[0].default_value=(.51,.64,.8,1)
sky.inputs[1].default_value=1.1

def aim(obj,src,dst):
    obj.location=src
    obj.rotation_euler=(Vector(dst)-Vector(src)).to_track_quat('-Z','Y').to_euler()

def area(name,src,w,h,power,color):
    lamp=bpy.data.lights.new(name,type='AREA')
    lamp.shape='RECTANGLE'; lamp.size=w; lamp.size_y=h
    lamp.energy=power
    lamp.color=color
    obj=bpy.data.objects.new(name,lamp)
    sc.collection.objects.link(obj)
    aim(obj,src,(0,0,.9))
area('Key',(6,-4,8),8,3,830,(1,.93,.82))
area('Rim',(-4,6,6),12,2,1270,(.86,.94,1))
area('Strip',(-3,-8,3.8),11,1.3,790,(1,.98,.90))
bpy.ops.mesh.primitive_plane_add(size=280,location=(0,0,-.00075))
floor=bpy.context.object
mat=bpy.data.materials.new('Sol')
if bpy.app.version<(5,0,0):mat.use_nodes=True
mat.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.235,.256,.282,1)
floor.data.materials.append(mat)
data=bpy.data.cameras.new('Camera')
cam=bpy.data.objects.new('Camera',data)
sc.collection.objects.link(cam);sc.camera=cam

tints={'citadine':'f6aa40','break':'285488','suv':'a62930','utilitaire':'edf0ee','bus':'ffffff'}
finishes={'blackmetal':(.41,.44),'metal':(.69,.31),'rubber':(.04,.70),'plastic':(.08,.38),
          'carpaint':(.34,.235),'glass':(.24,.153),'redlight':(.19,.178),
          'light':(.26,.205),'screen':(.03,.25),'fabric':(.01,.78)}

def import_part(model,path):
    with np.load(path,allow_pickle=False) as pack:
        v=pack['vertices']
        mesh=bpy.data.meshes.new(path.stem)
        mesh.from_pydata(v.tolist(),[],pack['faces'].tolist())
        mesh.update()
        for f in mesh.polygons: f.use_smooth=True
        mesh.normals_split_custom_set_from_vertices(pack['normals'].tolist())
        cc=mesh.color_attributes.new(name='Teinte',type='BYTE_COLOR',domain='POINT')
        colors=pack['color'].astype(np.float32)/255
        name=str(pack['material'])
        if name=='carpaint':colors*=np.array(list(bytes.fromhex(tints[model])))/255
        rgba=np.column_stack([colors,np.ones(len(colors),dtype=np.float32)])
        cc.data.foreach_set('color_srgb',rgba.ravel())
    obj=bpy.data.objects.new(path.stem,mesh)
    sc.collection.objects.link(obj)
    mat=bpy.data.materials.new(path.stem)
    if bpy.app.version<(5,0,0):mat.use_nodes=True
    nd=mat.node_tree.nodes; link=mat.node_tree.links.new
    rgb=nd.new('ShaderNodeVertexColor');rgb.layer_name='Teinte'
    bsdf=nd.get('Principled BSDF')
    link(rgb.outputs['Color'],bsdf.inputs['Base Color'])
    metallic,rough=finishes.get(name,(.08,.38))
    bsdf.inputs['Metallic'].default_value=metallic
    bsdf.inputs['Roughness'].default_value=rough
    if name in ('carpaint','glass'):
        bsdf.inputs['Coat Weight'].default_value=.595
        bsdf.inputs['Coat Roughness'].default_value=.145
    if name in ('redlight','screen','light'):
        link(rgb.outputs['Color'],bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value=.77 if name!='light' else 1.52
    if name=='glass':
        bsdf.inputs['Alpha'].default_value=.58
    mesh.materials.append(mat)
    return obj,v


def group_view():
    # Même échelle métrique pour les cinq modèles. Seuls changent les emplacements et les rotations.
    from math import atan2, cos, sin
    sc.render.resolution_y=int(args.taille*.632)
    direction=atan2(-2,1)
    right=np.array([-sin(direction),cos(direction),0])
    away=np.array([-cos(direction),-sin(direction),0])
    points=[]
    lineup=[
        ('bus',-.17,4.432,.092),
        ('utilitaire',-5.548,-2.671,direction+radians(16)),
        ('suv',-1.727,-3.767,direction+radians(19)),
        ('break',2.073,-4.275,direction+radians(163)),
        ('citadine',5.784,-5.24,direction-radians(24))]
    for model,x,y,yaw in lineup:
        offset=right*x+away*y
        rot=np.array([[cos(yaw),-sin(yaw),0],[sin(yaw),cos(yaw),0],[0,0,1]])
        for path in sorted((cache/args.source/model).glob('*.npz')):
            obj,v=import_part(model,path)
            obj.location=offset
            obj.rotation_euler=(0,0,yaw)
            points.append(v@rot.T+offset)
    aim(cam,(14,-28,16),(0,0,0))
    mat=np.array(cam.rotation_euler.to_matrix())
    xy=np.concatenate(points)@mat
    mid=(xy.max(0)+xy.min(0))/2;mid[2]=0
    size=np.ptp(xy,axis=0)
    data.type='ORTHO'
    cam.location+=Vector(mat@mid)
    data.ortho_scale=max(size[0],size[1]*sc.render.resolution_x/sc.render.resolution_y)*1.111
    sc.render.filepath=str(cache/'apercus'/'parc.png')
    bpy.ops.render.render(write_still=True)

if args.ensemble:group_view()
for model in ([] if args.ensemble else args.modeles):
    loaded=[import_part(model,k) for k in sorted((cache/args.source/model).glob('*.npz'))]
    verts=np.concatenate([q[1] for q in loaded])
    h=verts[:,2].max();center=(0,0,h*.48)
    aspect=sc.render.resolution_y/sc.render.resolution_x
    for view in args.angles.split(','):
        src={'avant':(9,-10,3.5),'arriere':(-8.5,10,3.2),'flanc':(0,-14,1.82),
             'face':(11,0,1.67),'dos':(-11,0,1.6),'toit':(2,-7,15),'route':(-11,-3,1.4)}[view]
        xyz=Vector(src)
        if model=='bus' and view!='route': xyz*=1.83
        if view=='route' and model=='bus': xyz.x-=4
        aim(cam,xyz,center)
        mat=np.array(cam.rotation_euler.to_matrix())
        xy=(verts-np.asarray(center))@mat
        mid=(xy.max(0)+xy.min(0))/2;mid[2]=0
        sz=np.ptp(xy,axis=0)
        data.type='PERSP' if view=='route' else 'ORTHO'
        if view=='route':
            lens_limit=.44*data.sensor_width
            projected=xy[:,:2]/((xyz-Vector(center)).length-xy[:,2,None])
            data.lens=min(64.,lens_limit/max(abs(projected[:,0]).max(),abs(projected[:,1]).max()/aspect))
        else:
            cam.location+=Vector(mat@mid)
            data.ortho_scale=max(sz[0],sz[1]/aspect)*1.13
        sc.render.filepath=str(cache/'apercus'/f'{model}_{view}.png')
        bpy.ops.render.render(write_still=True)
    for obj,v in loaded:
        bpy.data.objects.remove(obj,do_unlink=True)

