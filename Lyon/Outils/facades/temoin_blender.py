"""Contrôle visuel hors moteur, en lecture seule. Blender en tâche de fond.
Les matériaux de contrôle diffèrent de ceux du jeu. Vitrage réfléchissant simplifié.
"""
from pathlib import Path
import bpy, math, sys, os
import numpy as np
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[2]
CACHE=ROOT/'Cache'
TARGET=CACHE/'facades'
ORIGIN=np.array([843000.,6519000.,165.])
VUES={
 'angle':((-239.,186.,171.53),(-282.,174.,183.90),27),
 'mezzanine':((-386.,234.,169.4),(-354.,232.,178.5),26),
 'enseigne':((-269.,195.,171.25),(-298.,187.,177.6),32),
 'ligne':((-309.,204.,170.84),(-363.,222.,175.19),28),
 'barre':((-391.0,233.0,169.45),(-352.,211.,176.10),24),
 'boutiques':((-339.,215.,170.30),(-344.,205.,173.32),21),
 'nord':((-412.,240.5,168.90),(-382.,239.,179.48),25),
 'jutard':((43.,66.,172.42),(115.,55.,181.3),35),
 'gambetta':((181.,4.,171.44),(219.,6.,176.29),26),
 'haute':((-323.,245.,210.),(-341.,200.,179.),26),
}
def charger(path):
    with np.load(path,allow_pickle=False) as mesh:
        p=np.asarray(mesh['vertices'],dtype=np.float64)-ORIGIN
        f=mesh['faces']
        color=mesh['color'][:,:3].astype('f')/255.
        m=str(mesh['material'])
        tex=str(mesh['texture']) if 'texture' in mesh else None
        uv=mesh['uv'] if tex else None
    if len(p)==0 or len(f)==0:return
    g=bpy.data.meshes.new(path.stem)
    g.vertices.add(len(p));g.vertices.foreach_set('co',p.astype('f').ravel())
    g.loops.add(f.size);g.loops.foreach_set('vertex_index',f.astype('i').ravel())
    g.polygons.add(len(f));g.polygons.foreach_set('loop_start',np.arange(0,f.size,3,dtype='i'))
    g.update(calc_edges=True)
    obj=bpy.data.objects.new(path.stem,g);bpy.context.scene.collection.objects.link(obj)
    mat=bpy.data.materials.new(path.stem);mat.use_nodes=True
    nd=mat.node_tree; nodes=nd.nodes; links=nd.links; shader=nodes.get('Principled BSDF')
    if tex:
        layer=g.uv_layers.new(name='Atlas')
        values=uv[f.ravel()].copy(); values[:,1]=1-values[:,1]
        layer.data.foreach_set('uv',values.astype('f').ravel())
        img=nodes.new('ShaderNodeTexImage');img.image=bpy.data.images.load(str(path.parents[1]/'textures'/(tex+'.jpg')))
        links.new(img.outputs[0],shader.inputs['Base Color'])
    elif m=='glass':
        shader.inputs['Base Color'].default_value=(.042,.059,.073,1.)
        shader.inputs['Metallic'].default_value=.31
        shader.inputs['Roughness'].default_value=.133
    else:
        attr=g.color_attributes.new(name='Teinte',type='FLOAT_COLOR',domain='POINT')
        rgba=np.c_[np.power(color,2.2),np.ones(len(color))].astype('f')
        attr.data.foreach_set('color',rgba.ravel())
        source=nodes.new('ShaderNodeAttribute');source.attribute_name='Teinte'
        links.new(source.outputs[0],shader.inputs['Base Color'])
    if m!='glass': shader.inputs['Roughness'].default_value=.42 if m=='metal' else .74
    if m=='metal':shader.inputs['Metallic'].default_value=.36
    obj.data.materials.append(mat)

def main(names):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene=bpy.context.scene
    scene.render.engine='CYCLES'; scene.cycles.device='CPU'
    scene.cycles.samples=6
    scene.cycles.use_denoising=True
    scene.cycles.max_bounces=3
    scene.cycles.diffuse_bounces=2
    scene.render.resolution_x=1232;scene.render.resolution_y=756;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='JPEG';scene.render.image_settings.quality=95
    scene.render.film_transparent=False
    scene.render.use_persistent_data=True
    scene.view_settings.view_transform='AgX'; scene.view_settings.exposure=-.25
    world=bpy.data.worlds.new('Ciel');scene.world=world;world.use_nodes=True
    sky=world.node_tree.nodes.get('Background')
    sky.inputs[0].default_value=(.50,.68,.91,1.);sky.inputs[1].default_value=1.04
    lamp=bpy.data.lights.new(name='Soleil',type='SUN');lamp.energy=3.85;lamp.angle=.026;lamp.color=(1.,.884,.71)
    sun=bpy.data.objects.new('Soleil',lamp);scene.collection.objects.link(sun)
    lens=bpy.data.cameras.new('Vue');cam=bpy.data.objects.new('Vue',lens);scene.collection.objects.link(cam);scene.camera=cam
    for layer in ['facades','voirie','hotel','mobilier','axes','pont']:
        for path in sorted((CACHE/layer/'meshes').glob('*.npz')):
            if path.stat().st_size>6e6 and layer!='facades':continue
            charger(path)
    for name in names:
        pos,centre,focale=VUES[name]
        lens.lens=focale;lens.clip_end=1600
        cam.location=Vector(np.array(pos)-[0.,0.,165.])
        cam.rotation_euler=(Vector(centre)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
        light=(-.81,.61,-.87) if name in ('nord','jutard','gambetta') else (-.94,-.67,-1.03)
        sun.rotation_euler=Vector(light).to_track_quat('-Z','Y').to_euler()
        scene.render.filepath=str(TARGET/f'temoin_{name}.jpg')
        bpy.ops.render.render(write_still=True)

if __name__=='__main__':main(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else ['barre','angle','jutard'])
