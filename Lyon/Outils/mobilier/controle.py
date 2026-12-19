"""Contrôle des NPZ importés indépendamment dans Blender en arrière-plan.
Lumière de travail et couleurs de sommet. Ces vues ne préjugent pas du rendu UE.
"""
from pathlib import Path
import math,sys
import bpy
import numpy as np
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[2]
C=ROOT/'Cache'/'mobilier'
DIR=C/'controles';DIR.mkdir(exist_ok=True,parents=True)
O=np.array([842000.,6519000.,170.])
def rgb(x):
    k=x/255.
    return np.where(k<.04045,k/12.92,((k+.055)/1.055)**2.4)
def mesh(p):
    with np.load(p,allow_pickle=False)as data:
        v=(data['vertices']-O).astype(np.float32)
        f=data['faces']
        col=rgb(data['color'].astype(np.float32))
        mat=str(data['material'])
        tex=str(data['texture']) if 'texture'in data else ''
        group=str(data['group']) if 'group'in data else ''
        uv=data['uv'].astype('float32')if tex else None
    if not len(f):return
    if mat=='glass':col=.82+.17*col
    if group:
        on=('greenlight'if '_axe'in group else 'redlight')==mat
        if not on:col*=.024
    geo=bpy.data.meshes.new(p.stem)
    geo.vertices.add(len(v));geo.vertices.foreach_set('co',v.ravel())
    geo.loops.add(3*len(f));geo.loops.foreach_set('vertex_index',f.astype('int32').ravel())
    geo.polygons.add(len(f));geo.polygons.foreach_set('loop_start',np.arange(0,3*len(f),3,dtype=np.int32))
    geo.update(calc_edges=True)
    if hasattr(geo,'set_sharp_from_angle'):
        geo.set_sharp_from_angle(angle=math.radians(44.))
    else:
        geo.polygons.foreach_set('use_smooth',np.zeros(len(f),bool))
    obj=bpy.data.objects.new(p.stem,geo)
    bpy.context.scene.collection.objects.link(obj)
    shader=bpy.data.materials.new(p.stem)
    shader.use_nodes=True
    nodes=shader.node_tree.nodes;links=shader.node_tree.links
    bs=nodes.get('Principled BSDF')
    if tex:
        ts=nodes.new('ShaderNodeTexImage');ts.image=bpy.data.images.load(str(p.parents[1]/'textures'/(tex+'.jpg')),check_existing=True)
        layer=geo.uv_layers.new(name='UVMap')
        uv[:,1]=1-uv[:,1]
        layer.data.foreach_set('uv',np.ascontiguousarray(uv[f]).ravel())
        source=ts.outputs['Color']
    else:
        colors=geo.color_attributes.new(name='surface',type='FLOAT_COLOR',domain='POINT')
        colors.data.foreach_set('color',np.c_[col,np.ones(len(v),'float32')].astype('float32').ravel())
        node=nodes.new('ShaderNodeVertexColor');node.layer_name='surface'
        source=node.outputs['Color']
    links.new(source,bs.inputs['Base Color'])
    bs.inputs['Roughness'].default_value={'metal':.45,'paint':.55,'glass':.18,'asphalt':.84}.get(mat,.68)
    bs.inputs['Metallic'].default_value={'metal':.25,'glass':.01}.get(mat,.02)
    if mat=='glass':
        bs.inputs['Transmission Weight'].default_value=.94
        bs.inputs['Roughness'].default_value=.054
    if group and on:
        links.new(source,bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value=2.8
    elif mat=='light':
        links.new(source,bs.inputs['Emission Color']);bs.inputs['Emission Strength'].default_value=.21
    geo.materials.append(shader)
def load():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.render.engine='CYCLES';sc.cycles.samples=6;sc.cycles.max_bounces=6
    sc.cycles.use_denoising=True
    sc.render.threads_mode='FIXED';sc.render.threads=3
    sc.render.resolution_x=1440;sc.render.resolution_y=900;sc.render.resolution_percentage=100
    sc.render.image_settings.file_format='JPEG';sc.render.image_settings.quality=94
    sc.render.film_transparent=False
    w=bpy.data.worlds.new('Fond');w.use_nodes=True
    bg=w.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value=(.64,.77,.96,1)
    bg.inputs['Strength'].default_value=.65;sc.world=w
    bpy.ops.object.light_add(type='SUN')
    sun=bpy.context.object;sun.data.energy=3.1;sun.data.angle=math.radians(1.67)
    sun.data.color=(1.,.945,.84)
    sun.rotation_euler=Vector((.56,.74,-1.16)).to_track_quat('-Z','Y').to_euler()
    bpy.ops.object.camera_add();sc.camera=bpy.context.object
    sc.camera.data.clip_start=.1;sc.camera.data.clip_end=160.
    for name in ['mobilier','voirie','pont']:
        for p in (ROOT/'Cache'/name/'meshes').glob('*.npz'):
            if name=='pont' and 'metal_decor'in p.name:continue
            mesh(p)
    return sc
CAMS={
    'parking':((1204.3,4.6,1.04),(1195.9,10.32,2.38),50),
    'gailleton':((740.0,170.8,2.89),(739.35,134.5,2.63),31),
    'abri':((1174.8,13.1,1.28),(1182.47,16.53,1.0),43),
    'abri_face':((1179.3,9.3,1.15),(1182.1,16.66,1.03),43),
    'carrousel':((1055.2,69.3,3.43),(1071.5,77.7,4.76),40),
    'feu':((1017.48,73.85,2.67),(1031.,72.5,3.73),60),
    'ouest':((805.3,169.24,2.49),(786.,177.3,4.26),27),
    'est':((1011.,73.4,2.63),(1051.2,67.1,4.38),33),
    'direction':((1044.4,70.6,2.97),(1042.2,54.1,3.68),42),
    'courmont':((770.4,186.4,2.5),(789.9,211.6,3.2),36),
    'station':((1061.4,102.2,3.15),(1050.,116.5,2.21),33),
    'tremie':((758.7,179.1,4.83),(771.6,207.8,2.93),32),
    'guillotiere':((1096.5,40.5,2.35),(1056.8,59.9,4.68),38),
}
if __name__=='__main__':
    sc=load()
    for name in sys.argv[sys.argv.index('--')+1:]:
        pos,goal,focal=CAMS[name]
        cam=sc.camera;cam.location=pos;cam.rotation_euler=(Vector(goal)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
        cam.data.lens=focal;sc.render.filepath=str(DIR/(name+'.jpg'))
        bpy.ops.render.render(write_still=True)

