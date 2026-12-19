"""Épreuve autonome sous Blender 5.3. Les objets du pont correspondent exactement aux NPZ.
Les plans d'eau, les lumières et les vues ne sont présents que pour le contrôle visuel.
"""
import bpy
import sys,json
import numpy as np
from pathlib import Path
from mathutils import Vector

ROOT=Path(__file__).resolve().parents[2]
CACHE=ROOT/'Cache/pont'
LIBRARY=ROOT/'Cache/matieres'
ORIGIN=np.array([842796.72434068,6519167.43631219,162.30])
DIRECTION=np.array([842987.40045640,6519090.87539539])-ORIGIN[:2]
DIRECTION/=np.linalg.norm(DIRECTION)
TRANSFORM=np.array([[*DIRECTION,0],[-DIRECTION[1],DIRECTION[0],0],[0.,0.,1.]])

bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.name='Pont de la Guillotière'
sc['origine_E_N_H']=ORIGIN.tolist()
sc['axe_s_E_N']=DIRECTION.tolist()
sc['CRS']='EPSG:2154 + IGN69'
sc.unit_settings.system='METRIC'
sc.render.engine='CYCLES'
sc.cycles.device='CPU'
sc.cycles.samples=6 if '--test' in sys.argv else 18
sc.cycles.use_denoising=True
sc.cycles.use_adaptive_sampling=True
sc.cycles.max_bounces=3
sc.cycles.diffuse_bounces=2
sc.cycles.glossy_bounces=2
sc.cycles.seed=1958
sc.render.resolution_x=1920
sc.render.resolution_y=1080
sc.render.resolution_percentage=60 if '--test' in sys.argv else 100
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGB'
sc.view_settings.view_transform='AgX'
sc.world=bpy.data.worlds.new('Ciel')
sc.world.node_tree.nodes['Background'].inputs[0].default_value=(.489,.669,.970,1.)
sc.world.node_tree.nodes['Background'].inputs[1].default_value=.94
bpy.ops.object.light_add(type='SUN',location=(22,-78,91))
sun=bpy.context.object
sun.name='Soleil'
sun.data.energy=3.65
sun.data.angle=.060
sun.data.color=(1.,.945,.862)
sun.rotation_euler=Vector((.37,.78,-.77)).to_track_quat('-Z','Y').to_euler()
materials={}

def material(key):
    if key in materials:return materials[key]
    m=bpy.data.materials.new(key)
    nodes=m.node_tree.nodes
    link=m.node_tree.links.new
    shader=nodes['Principled BSDF']
    vc=nodes.new('ShaderNodeVertexColor')
    vc.layer_name='sRGB'
    vc.location=(-850,400)
    source=vc.outputs['Color']
    shader.inputs['Roughness'].default_value={'glass':.18,'metal':.432,'paint':.69}.get(key,.73)
    if key=='metal':shader.inputs['Metallic'].default_value=.14
    if key=='glass':shader.inputs['Metallic'].default_value=.06
    reference={'paint':'asphalt'}.get(key,key)
    root=LIBRARY/reference
    scale=1.
    if (root/'meta.json').exists():
        data=json.loads((root/'meta.json').read_bytes())
        scale=data['scale']
        maps=[]
        for i,name in enumerate(('color.jpg','normal.png','roughness.png')):
            img=bpy.data.images.load(str(root/name),check_existing=True)
            if i:img.colorspace_settings.name='Non-Color'
            node=nodes.new('ShaderNodeTexImage')
            node.image=img
            node.location=(-1410,400-375*i)
            maps.append(node.outputs['Color'])
        div=nodes.new('ShaderNodeVectorMath')
        div.operation='DIVIDE'
        div.inputs[1].default_value=data['linear']
        div.location=(-1080,473)
        link(maps[0],div.inputs[0])
        modulation=nodes.new('ShaderNodeMixRGB')
        modulation.blend_type='MULTIPLY'
        modulation.inputs[0].default_value={'paint':.21,'metal':.48,'stone':.31}.get(key,.84)
        modulation.location=(-447,311)
        link(source,modulation.inputs[1])
        link(div.outputs[0],modulation.inputs[2])
        source=modulation.outputs[0]
        flip=nodes.new('ShaderNodeVectorMath')
        flip.operation='MULTIPLY_ADD'
        flip.location=(-986,-69)
        flip.inputs[1].default_value=(1,-1,1)
        flip.inputs[2].default_value=(0,1,0)
        link(maps[1],flip.inputs[0])
        normal=nodes.new('ShaderNodeNormalMap')
        normal.location=(-489,-69)
        normal.inputs['Strength'].default_value=data['normal_strength']*(.5 if key in ['stone','paint'] else .92)
        link(flip.outputs[0],normal.inputs['Color'])
        link(normal.outputs['Normal'],shader.inputs['Normal'])
        link(maps[2],shader.inputs['Roughness'])
    link(source,shader.inputs['Base Color'])
    materials[key]=(m,scale)
    return m,scale

def draw(path):
    f=np.load(path,allow_pickle=False)
    role=str(f['role'])
    name=str(f['material'])
    colors=f['color'].astype(float)/255.
    colors=np.where(colors<.04045,colors/12.92,((colors+.055)/1.055)**2.4)
    colors=np.column_stack([colors,np.ones(len(colors))]).astype('f')
    p=(f['vertices']-ORIGIN)@TRANSFORM.T
    faces=f['faces']
    mesh=bpy.data.meshes.new(path.stem)
    mesh.from_pydata(p.tolist(),[],faces.tolist())
    mesh.update()
    obj=bpy.data.objects.new(path.stem,mesh)
    sc.collection.objects.link(obj)
    obj['role']=role
    if role=='decal':obj.visible_shadow=False
    mat,scale=material(name)
    mesh.materials.append(mat)
    layer=mesh.color_attributes.new(name='sRGB',type='FLOAT_COLOR',domain='POINT')
    layer.data.foreach_set('color',colors.ravel())
    tris=p[faces]
    normals=np.cross(tris[:,1]-tris[:,0],tris[:,2]-tris[:,0])
    axis=np.argmax(np.abs(normals),axis=1)
    uv=np.zeros((len(faces),3,2),'f')
    for k in range(3):
        sel=axis==k
        uv[sel]=tris[sel][:,:,[1,2] if k==0 else [0,2] if k==1 else [0,1]]/scale
    layer=mesh.uv_layers.new(name='metres')
    layer.data.foreach_set('uv',uv.ravel())
    mesh.update()

for path in sorted((CACHE/'meshes').glob('guillotiere*.npz')):draw(path)

# Un seul plan neutre à la cote de l'eau observée pour lire les appuis.
bpy.ops.mesh.primitive_plane_add(size=6400,location=(100,0,0))
river=bpy.context.object
river.name='Repère du Rhône • contrôle seulement'
m=bpy.data.materials.new('Eau de contrôle')
nodes=m.node_tree.nodes
link=m.node_tree.links.new
shader=nodes['Principled BSDF']
shader.inputs['Base Color'].default_value=(.012,.077,.081,1.)
shader.inputs['Roughness'].default_value=.15
shader.inputs['IOR'].default_value=1.333
noise=nodes.new('ShaderNodeTexNoise')
noise.inputs['Scale'].default_value=2.61
noise.inputs['Detail'].default_value=3.3
noise.location=(-480,0)
uv=nodes.new('ShaderNodeTexCoord')
uv.location=(-880,0)
link(uv.outputs['Object'],noise.inputs['Vector'])
bump=nodes.new('ShaderNodeBump')
bump.location=(-225,0)
bump.inputs['Distance'].default_value=.074
bump.inputs['Strength'].default_value=.56
link(noise.outputs['Fac'],bump.inputs['Height'])
link(bump.outputs[0],shader.inputs['Normal'])
river.data.materials.append(m)

def camera(name,location,target,lens):
    bpy.ops.object.camera_add(location=location)
    ob=bpy.context.object
    ob.name=name
    ob.data.lens=lens
    ob.data.clip_end=7000.
    ob.rotation_euler=(Vector(target)-Vector(location)).to_track_quat('-Z','Y').to_euler()
    return ob

views={
    'ouvrage':camera('01  •  Tablier et appuis',(274.,-127.,69.),(128.,-6.,3.2),36),
    'conduite':camera('02  •  Vers Bellecour',(173.,4.47,11.02),(95.,2.,9.67),23),
    'aval':camera('03  •  Depuis le quai bas',(192.,-32.,3.55),(153.,-6.,6.15),27),
    'cycliste':camera('04  •  Bande cyclable',(28.,-9.78,11.04),(72.,-7.4,8.74),25)}
sc.camera=views['ouvrage']
if '--test' not in sys.argv:
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(CACHE/'Guillotiere.blend'),compress=True,relative_remap=True)
    bpy.ops.file.make_paths_relative()
    bpy.ops.wm.save_as_mainfile(filepath=str(CACHE/'Guillotiere.blend'),compress=True,relative_remap=False)
for key,view in views.items():
    if '--one' in sys.argv and key!=sys.argv[sys.argv.index('--one')+1]:continue
    sc.camera=view
    sc.render.filepath=str(CACHE/f'vue3d-{key}.png')
    bpy.ops.render.render(write_still=True)

