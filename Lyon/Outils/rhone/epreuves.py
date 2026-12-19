"""Épreuves de raccord en vue perspective, sans interaction avec une scène ouverte."""
from pathlib import Path
import bpy,sys,json
import numpy as np
from mathutils import Vector
ROOT=Path(__file__).resolve().parents[2]
C=ROOT/'Cache'
OUT=C/'rhone'/'epreuves'
scene_args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
context='--contexte' in scene_args
if context:
    scene_args.remove('--contexte')
    OUT=OUT/'contexte'
OUT.mkdir(exist_ok=True,parents=True)
OR=np.array([843000.,6519000.,160.])
if not bpy.app.background:raise RuntimeError('Utiliser une instance Blender en arrière-plan pour les épreuves.')
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.name='Rhône — assemblage'
sc.render.engine='CYCLES'
sc.cycles.samples=6
sc.cycles.use_denoising=True
sc.cycles.device='CPU'
sc.cycles.max_bounces=3
sc.cycles.diffuse_bounces=2
sc.cycles.glossy_bounces=2
sc.cycles.transparent_max_bounces=8
sc.render.resolution_x=1280
sc.render.resolution_y=720
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGB'
sc.render.resolution_percentage=100
sc.view_settings.view_transform='AgX'
sc.world=bpy.data.worlds.new('Atmosphère')
bg=sc.world.node_tree.nodes.get('Background')
bg.inputs[0].default_value=(.51,.64,.82,1.)
bg.inputs[1].default_value=.88
bpy.ops.object.light_add(type='SUN')
sun=bpy.context.object
sun.data.energy=3.0
sun.data.color=(1.,.945,.84)
sun.data.angle=.07
sun.rotation_euler=Vector((.37,.68,-.75)).to_track_quat('-Z','Y').to_euler()
library={}
def material(k):
    if k in library:return library[k]
    m=bpy.data.materials.new(k)
    nt=m.node_tree;link=nt.links.new;new=nt.nodes.new
    s=nt.nodes.get('Principled BSDF')
    vc=new('ShaderNodeVertexColor');vc.layer_name='sRGB'
    source=vc.outputs['Color']
    s.inputs['Roughness'].default_value={'glass':.085,'metal':.37,'water':.115,'basin':.106}.get(k,.71)
    s.inputs['Metallic'].default_value={'glass':.42,'metal':.25,'water':.32,'basin':.39}.get(k,.02)
    s.inputs['IOR'].default_value=1.332 if k=='water' else 1.48
    pos=new('ShaderNodeTexCoord').outputs['Object']
    tex=C/'matieres'/k/'color.jpg'
    if k=='leaf':
        image=new('ShaderNodeTexImage');image.image=bpy.data.images.load(str(C/'arbres/leaf.png'),check_existing=True)
        link(new('ShaderNodeTexCoord').outputs['UV'],image.inputs[0])
        color=new('ShaderNodeMixRGB');color.blend_type='MULTIPLY';color.inputs[0].default_value=1.
        link(source,color.inputs[1]);link(image.outputs[0],color.inputs[2])
        diffuse=new('ShaderNodeBsdfDiffuse')
        trans=new('ShaderNodeBsdfTranslucent')
        link(color.outputs[0],diffuse.inputs[0]);link(color.outputs[0],trans.inputs[0])
        sides=new('ShaderNodeMixShader');sides.inputs[0].default_value=.21
        link(diffuse.outputs[0],sides.inputs[1]);link(trans.outputs[0],sides.inputs[2])
        cut=new('ShaderNodeMath');cut.operation='GREATER_THAN';cut.inputs[1].default_value=.38
        link(image.outputs['Alpha'],cut.inputs[0])
        alpha=new('ShaderNodeMixShader')
        link(cut.outputs[0],alpha.inputs[0]);link(new('ShaderNodeBsdfTransparent').outputs[0],alpha.inputs[1])
        link(sides.outputs[0],alpha.inputs[2]);link(alpha.outputs[0],nt.nodes['Material Output'].inputs[0])
        library[k]=m
        return m
    if tex.exists() and k!='metal':
        data=json.loads((tex.parent/'meta.json').read_text('utf8'))
        factor=float(data.get('scale',3.))
        img=new('ShaderNodeTexImage');img.projection='BOX';img.projection_blend=.16
        img.image=bpy.data.images.load(str(tex),check_existing=True)
        coord=new('ShaderNodeVectorMath');coord.operation='SCALE';coord.inputs['Scale'].default_value=1./max(.1,factor)
        link(pos,coord.inputs[0]);link(coord.outputs[0],img.inputs[0])
        gain=new('ShaderNodeMath');gain.operation='MULTIPLY';gain.inputs[1].default_value=2.65
        link(img.outputs[0],gain.inputs[0])
        mix=new('ShaderNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.46
        link(source,mix.inputs[1]);link(gain.outputs[0],mix.inputs[2])
        source=mix.outputs[0]
        bump=new('ShaderNodeBump');bump.inputs['Distance'].default_value=.017;bump.inputs['Strength'].default_value=.43
        link(img.outputs[0],bump.inputs['Height']);link(bump.outputs[0],s.inputs['Normal'])
    elif k=='water':
        ripples=new('ShaderNodeTexNoise');ripples.inputs['Scale'].default_value=2.4;ripples.inputs['Detail'].default_value=4.
        coord=new('ShaderNodeVectorMath');coord.operation='MULTIPLY';coord.inputs[1].default_value=(.39,1.,1.)
        link(pos,coord.inputs[0]);link(coord.outputs[0],ripples.inputs[0])
        bump=new('ShaderNodeBump');bump.inputs['Distance'].default_value=.036;bump.inputs['Strength'].default_value=.52
        link(ripples.outputs['Fac'],bump.inputs['Height']);link(bump.outputs['Normal'],s.inputs['Normal'])
    link(source,s.inputs['Base Color'])
    geom=new('ShaderNodeNewGeometry')
    alpha=new('ShaderNodeBsdfTransparent')
    mix=new('ShaderNodeMixShader')
    link(geom.outputs['Backfacing'],mix.inputs[0])
    link(s.outputs[0],mix.inputs[1]);link(alpha.outputs[0],mix.inputs[2])
    link(mix.outputs[0],nt.nodes['Material Output'].inputs[0])
    library[k]=m
    return m
def mesh(p,model=False):
    with np.load(p,allow_pickle=False) as d:
        v=d['vertices']-OR;f=d['faces'];col=d['color'];k=str(d['material'])
        if model:
            v=d['vertices']
            uv=d['uv'].astype('f4');uv[:,1]=1-uv[:,1]
            normals=d['normals']
    g=bpy.data.meshes.new(p.stem)
    g.vertices.add(len(v));g.vertices.foreach_set('co',np.ascontiguousarray(v,'f4').ravel())
    g.loops.add(3*len(f));g.loops.foreach_set('vertex_index',np.ascontiguousarray(f,'i4').ravel())
    g.polygons.add(len(f));g.polygons.foreach_set('loop_start',np.arange(0,3*len(f),3,dtype='i4'))
    g.update(calc_edges=True)
    m=material(k)
    g.materials.append(m)
    rgb=col[:,:3].astype('f4')/255.
    vc=g.color_attributes.new(name='sRGB',type='BYTE_COLOR',domain='POINT')
    data=np.ascontiguousarray(np.column_stack([rgb,np.ones(len(v))]),dtype='f4')
    vc.data.foreach_set('color_srgb',data.ravel())
    g.update()
    if model:
        layer=g.uv_layers.new(name='Arbres')
        layer.data.foreach_set('uv',np.ascontiguousarray(uv[f.ravel()],'f4').ravel())
        g.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
        g.normals_split_custom_set_from_vertices(normals.tolist())
        return g
    obj=bpy.data.objects.new(p.stem,g)
    sc.collection.objects.link(obj)
    obj['CRS']='EPSG:2154 / IGN69'
    obj['origine']=OR.tolist()
    return obj
for pkg in ['rhone','pont']:
    for path in sorted((C/pkg/'meshes').glob('*.npz')):mesh(path)
if context:
    for pkg in ['voirie','facades','hotel','mobilier']:
        for path in sorted((C/pkg/'meshes').glob('*.npz')):mesh(path)
    prototypes={}
    for instance in json.loads((C/'arbres/instances.json').read_text('utf-8-sig')):
        xyh=np.array([instance[k] for k in ('e','n','h')])-OR
        if not (-380.<xyh[0]<195. and -120.<xyh[1]<475.):continue
        quality='modeles' if (-240.<xyh[0]<100. and -35.<xyh[1]<260.) else 'lod1'
        for part in ('leaf','bark'):
            path=C/'arbres'/quality/instance['id']/(part+'.npz')
            if path not in prototypes:prototypes[path]=mesh(path,True)
            ob=bpy.data.objects.new(instance['id']+'_'+part,prototypes[path])
            sc.collection.objects.link(ob)
            ob.location=xyh;ob.scale=instance['scale'];ob.rotation_euler[2]=np.deg2rad(instance['yaw'])
    sky=sc.world.node_tree
    vector=sky.nodes.new('ShaderNodeTexCoord')
    split=sky.nodes.new('ShaderNodeSeparateXYZ')
    horizon=sky.nodes.new('ShaderNodeValToRGB')
    ramp=horizon.color_ramp
    ramp.elements[0].color=(.81,.89,.97,1.)
    ramp.elements[1].position=.70;ramp.elements[1].color=(.19,.41,.8,1.)
    sky.links.new(vector.outputs['Normal'],split.inputs[0])
    sky.links.new(split.outputs['Z'],horizon.inputs[0])
    sky.links.new(horizon.outputs['Color'],bg.inputs[0])
    sc.cycles.transparent_max_bounces=22
bpy.ops.object.camera_add()
sc.camera=bpy.context.object
sc.camera.data.clip_start=.10
sc.camera.data.clip_end=1600
def render(name,pos,target,lens):
    sc.camera.location=Vector(pos)
    sc.camera.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
    sc.camera.data.lens=lens
    sc.render.filepath=str(OUT/(name+'.png'))
    bpy.ops.render.render(write_still=True)
VIEWS={
    'hotel':((3.,196.,9.2),(-212.,203.,18.),35),
    'belvedere':((34.,152.,15.4),(-104.,124.,8.5),30),
    'riverain':((-8.,163.,5.63),(-33.,100.,8.7),25),
    'bassin':((4.,196.,6.2),(15.,156.,7.1),29),
    'gradins':((-26,129,17),(25,178,6),24),
    'bowls':((-38,85,21),(-5,31,7.3),35),
    'perre':((-209,-20,32),(-278,23,5.),42),
    'ensemble':((-125,-136,123),(-97,117,6),30),
    'pont':((-83,140,13.2),(-3,160,6),30),
    'cyclable':((-7,145,5.51),(-17,96,4.),24),
    'embranchement':((3,231,20),(34,260,5.),35),
    'nord':((-6,188,18),(33,231,6.),33),
    'jardin':((-14,310,24),(49,336,5.),35)
}
for name in (scene_args or ['gradins','bowls','perre']):
    render(name,*VIEWS[name])


