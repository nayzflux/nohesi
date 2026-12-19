"""Contrôles des maillages NPZ sur fond neutre avec Cycles en mode non interactif.
Exemple: blender --background --factory-startup --python Outils/hotel/controle.py -- rue dôme
"""
import bpy
import sys
import numpy as np
from pathlib import Path
from mathutils import Vector
from math import radians
root=Path(__file__).resolve().parents[2]
cache=root/'Cache/hotel'
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'
sc.cycles.samples=6
sc.cycles.use_denoising=True
sc.cycles.max_bounces=2
sc.cycles.diffuse_bounces=1
sc.render.threads_mode='FIXED'
sc.render.threads=3
sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG'
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=.29
world=bpy.data.worlds.new('Contrôle')
sc.world=world
world.use_nodes=True
nodes=world.node_tree.nodes
nodes.get('Background').inputs[0].default_value=(.53,.71,1.,1.)
nodes.get('Background').inputs[1].default_value=.67
for p in (cache/'meshes').glob('hotel*.npz'):
 a=np.load(p,allow_pickle=False)
 pos=a['vertices']-[842000.,6519000.,0.]
 data=bpy.data.meshes.new(p.stem)
 data.from_pydata(pos.tolist(),[],a['faces'].tolist())
 data.update()
 obj=bpy.data.objects.new(p.stem,data)
 sc.collection.objects.link(obj)
 col=data.color_attributes.new(name='rgb',domain='POINT',type='BYTE_COLOR')
 srgb=np.column_stack([a['color']/255.,np.ones(len(pos))]).astype('f')
 col.data.foreach_set('color_srgb',srgb.ravel())
 mat=bpy.data.materials.new(str(a['material']))
 mat.use_nodes=True
 bsdf=mat.node_tree.nodes.get('Principled BSDF')
 vc=mat.node_tree.nodes.new('ShaderNodeVertexColor');vc.layer_name='rgb'
 mat.node_tree.links.new(vc.outputs['Color'],bsdf.inputs['Base Color'])
 bsdf.inputs['Roughness'].default_value={'glass':.195,'metal':.353,'stone':.79}.get(mat.name,.72)
 if mat.name=='glass':bsdf.inputs['Metallic'].default_value=.61
 if mat.name=='metal':bsdf.inputs['Metallic'].default_value=.46
 obj.data.materials.append(mat)
def point(obj,desc):obj.rotation_euler=Vector(desc).to_track_quat('-Z','Y').to_euler()
bpy.ops.object.light_add(type='SUN')
sun=bpy.context.object
sun.data.energy=3.1
sun.data.angle=radians(2.1)
sun.data.color=(1.,.884,.745)
point(sun,(-.84,.7,-.99))
bpy.ops.mesh.primitive_plane_add(size=2000,location=(739,343,167.51))
plane=bpy.context.object
mat=bpy.data.materials.new('Contexte fictif')
mat.diffuse_color=(.217,.209,.191,1)
plane.data.materials.append(mat)
bpy.ops.object.camera_add()
cam=bpy.context.object
sc.camera=cam
cam.data.clip_end=1600
cam.data.sensor_width=36
cam.data.clip_start=.038
vues={
 'dome':((831.3,338.7,169.6),(785.3,349.7,192.34),24,1144,1144,167.50),
 'detail':((812,336.1,169.1),(784.8,349.5,179.91),28,1344,966,167.52),
 'croix':((828,322.9,192.18),(777.,352.,210.03),49,1056,1044,167.51),
 'pont':((894,164,170.32),(757,275,187.33),37,1584,879,167.57),
 'sud':((776.3,198.8,171.51),(744,220.3,180.7),25,1372,895,167.76),
 'barre':((729,185,171.13),(716,201.1,179.86),21,1344,962,168.83),
 'rue':((762,220,171.29),(747.5,227.6,176.86),20,1344,844,167.804),
 'rhône':((1003,288,176.23),(771,345,188.),25,1740,727,167.6),
 'toits':((945,130,438),(742,343,186.),37,1332,1386,167.50)
}
demandes=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['dome','pont','sud']
for nom in demandes:
 origine,cible,focale,W,H,sol=vues[nom]
 plane.location.z=sol
 cam.location=origine
 cam.data.lens=focale
 point(cam,Vector(cible)-Vector(origine))
 sc.render.resolution_x=W;sc.render.resolution_y=H
 sc.render.filepath=str(cache/('controle-'+nom+'.png'))
 bpy.ops.render.render(write_still=True)
