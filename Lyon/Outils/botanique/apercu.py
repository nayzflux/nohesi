"""Vues de contrôle Blender des seules géométries publiées dans Cache/botanique."""
from pathlib import Path
import math,sys,argparse,json,hashlib
import numpy as np
import bpy
import mathutils

parser=argparse.ArgumentParser()
parser.add_argument('--vues',nargs='+',choices=['massif','fleurs','arbuste','herbe1','herbe2','comparaison'],default=['massif'])
parser.add_argument('--largeur',type=int,default=950)
parser.add_argument('--samples',type=int,default=4)
parser.add_argument('--bibliotheque',action='store_true',help='Enregistrer une scène Blender éditable des douze objets.')
parser.add_argument('--sans-sous-couche',action='store_true',help='Laisser le bruit de contrôle sous la pelouse.')
parser.add_argument('--densite',type=float,default=12.,help='Nombre de touffes au m² du massif de contrôle.')
args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
cache=Path(__file__).resolve().parents[2]/'Cache'/'botanique'
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'
sc.render.threads_mode='FIXED'
sc.render.threads=1
sc.cycles.device='CPU'
sc.cycles.samples=args.samples
sc.cycles.use_denoising=args.samples>=3
sc.cycles.max_bounces=2
sc.cycles.diffuse_bounces=1
sc.cycles.glossy_bounces=1
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGB'
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=.12
sc.render.resolution_percentage=100
sc.world=bpy.data.worlds.new('Ciel')
bg=sc.world.node_tree.nodes.get('Background')
bg.inputs['Color'].default_value=(.62,.76,1.,1.)
bg.inputs['Strength'].default_value=1.1
bpy.ops.object.light_add(type='SUN',rotation=(.62,-.51,1.51))
sun=bpy.context.object
sun.name='Soleil'
sun.data.energy=4.21
sun.data.angle=math.radians(4.)
sun.data.color=(1.,.945,.84)
bpy.ops.object.camera_add(location=(1.,-1.,1.))
cam=bpy.context.object
sc.camera=cam
cam.data.clip_start=.001
cam.data.clip_end=160
def cadrer(position,cible,champ=42.,ortho=None):
    cam.location=position
    cam.rotation_euler=(mathutils.Vector(cible)-mathutils.Vector(position)).to_track_quat('-Z','Y').to_euler()
    cam.data.type='ORTHO' if ortho else 'PERSP'
    if ortho:cam.data.ortho_scale=ortho
    else:cam.data.angle=math.radians(champ)

feuille=bpy.data.materials.new('Feuillage souple')
nd=feuille.node_tree.nodes
link=feuille.node_tree.links.new
base=nd.get('Principled BSDF')
base.inputs['Roughness'].default_value=.63
base.inputs['Specular IOR Level'].default_value=.204
vert=nd.new('ShaderNodeVertexColor')
vert.layer_name='sRGB'
link(vert.outputs['Color'],base.inputs['Base Color'])
diff=nd.new('ShaderNodeBsdfTranslucent')
link(vert.outputs['Color'],diff.inputs['Color'])
mix=nd.new('ShaderNodeMixShader')
mix.inputs[0].default_value=.23
link(base.outputs[0],mix.inputs[1])
link(diff.outputs[0],mix.inputs[2])
link(mix.outputs[0],nd.get('Material Output').inputs[0])
bpy.ops.mesh.primitive_plane_add(size=70,location=(0,0,0))
sol=bpy.context.object
sol.name='Sol de test'
fond=bpy.data.materials.new('Papier')
fond.node_tree.nodes.get('Principled BSDF').inputs['Base Color'].default_value=(.36,.346,.321,1)
sol.data.materials.append(fond)
herbe=bpy.data.materials.new('Sous-couche')
sol.data.materials.append(herbe)
nd=herbe.node_tree.nodes
link=herbe.node_tree.links.new
coord=nd.new('ShaderNodeTexCoord')
bruit=nd.new('ShaderNodeTexNoise')
bruit.inputs['Scale'].default_value=18.
bruit.inputs['Detail'].default_value=7.
link(coord.outputs['Object'],bruit.inputs['Vector'])
tons=nd.new('ShaderNodeValToRGB')
r=tons.color_ramp
r.elements[0].position=.25
r.elements[0].color=(.035,.069,.021,1.)
r.elements[1].position=.755
r.elements[1].color=(.158,.202,.048,1.)
link(bruit.outputs['Fac'],tons.inputs['Fac'])
# Seul le sol du témoin reçoit éventuellement la carte de gazon déjà présente dans le jeu.
pelouse=cache.parent/'matieres'/'grass'
if not args.sans_sous_couche and (pelouse/'color.jpg').exists():
    metre=float(json.loads((pelouse/'meta.json').read_text('utf-8-sig'))['scale'])
    mapping=nd.new('ShaderNodeMapping')
    mapping.inputs['Scale'].default_value=(1./metre,1./metre,1.)
    link(coord.outputs['Object'],mapping.inputs['Vector'])
    texture=nd.new('ShaderNodeTexImage')
    texture.image=bpy.data.images.load(str(pelouse/'color.jpg'))
    link(mapping.outputs['Vector'],texture.inputs['Vector'])
    link(texture.outputs['Color'],nd.get('Principled BSDF').inputs['Base Color'])
else:link(tons.outputs['Color'],nd.get('Principled BSDF').inputs['Base Color'])
nd.get('Principled BSDF').inputs['Roughness'].default_value=.95
charge={}
def mesh(k,lod):
    if (k,lod) in charge:return charge[(k,lod)]
    p=cache/('modeles','lod1','lod2')[lod]/k/'vegetation.npz'
    with np.load(p,allow_pickle=False) as a:
        v=a['vertices'].astype('f4')
        f=a['faces']
        m=bpy.data.meshes.new(k+str(lod))
        m.vertices.add(len(v))
        m.vertices.foreach_set('co',v.ravel())
        m.loops.add(len(f)*3)
        m.loops.foreach_set('vertex_index',f.ravel())
        m.polygons.add(len(f))
        m.polygons.foreach_set('loop_start',np.arange(0,len(f)*3,3,dtype='i4'))
        m.update(calc_edges=True)
        m.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
        uv=m.uv_layers.new(name='Vent')
        uv.data.foreach_set('uv',a['uv'][f.ravel()].ravel())
        m.normals_split_custom_set_from_vertices(a['normals'].tolist())
        attr=m.color_attributes.new(name='sRGB',type='FLOAT_COLOR',domain='POINT')
        rgb=a['color'].astype('f4')/255.
        rgb=np.where(rgb<=.04045,rgb/12.92,((rgb+.055)/1.055)**2.4)
        attr.data.foreach_set('color',np.column_stack([rgb,np.ones(len(v),'f4')]).ravel())
        m.materials.append(feuille)
    charge[(k,lod)]=m
    return m

def ajouter(k,x,y,taille=1.,angle=0.,lod=0):
    ob=bpy.data.objects.new(k+'_L'+str(lod),mesh(k,lod))
    sc.collection.objects.link(ob)
    ob.location=(x,y,0.)
    ob.scale=(taille,)*3
    ob.rotation_euler[2]=angle
    return ob
def afficher(vue):
    for ob in list(sc.objects):
        if ob.type=='MESH' and ob!=sol:bpy.data.objects.remove(ob,do_unlink=True)
    sol.data.polygons[0].material_index=int(vue=='massif')
    rng=np.random.default_rng(411)
    u=rng.uniform
    sc.render.resolution_x=args.largeur
    sc.render.resolution_y=int(args.largeur*.64)
    if vue=='massif':
        # Témoin de densité, sans modifier la géométrie des modèles ou la couleur de leurs sommets.
        pas=1./math.sqrt(max(1.,args.densite))
        for ix in range(-15,16):
            for iy in range(-5,18):
                if abs(ix)*pas>.76*(1.9+iy*pas)+.47:continue
                ajouter('herbe1',(ix+u(-.24,.24))*pas,(iy+u(-.22,.22))*pas,u(.92,1.18),u(0,math.tau))
        for x,y in [(-.6,.02),(.26,.26),(.49,.26),(-.28,.08),(.81,.03),(-.88,-.15)]:
            ajouter('herbe2',x,y,u(.79,1.01),u(0,math.tau))
        for x,y in [(-.31,-.34),(.03,-.21),(.39,-.31),(-.62,-.22),(.64,-.07),(.26,.09)]:
            ajouter('fleurs',x,y,u(.85,1.16),u(0,math.tau))
        for x,y,s in [(-.66,.47,1.1),(.85,.76,.93),(-.1,1.1,.78)]:
            ajouter('arbuste',x,y,s,u(0,math.tau))
        cadrer((.16,-1.90,1.63),(0,0,.298),60.)
    elif vue=='comparaison':
        for j,k in enumerate(['herbe1','herbe2','fleurs','arbuste']):
            for i in range(3):
                ajouter(k,(i-1)*1.34,[2.03,.73,-.73,-2.36][j],[2.32,1.37,2.1,1.02][j],.48,i)
        sc.render.resolution_y=int(args.largeur*.97)
        cadrer((0.,-7.5,7.85),(0.,0.,.15),ortho=4.30)
    else:
        ajouter(vue,0,0,1.,.52)
        if vue=='fleurs':
            cadrer((.108,-.423,.308),(0.,0.,.049),51.)
        elif vue=='herbe1':
            cadrer((.18,-.494,.234),(0.,0.,.028),48.)
        elif vue=='herbe2':
            cadrer((.32,-.947,.596),(.0,0.,.211),50.)
        else:
            cadrer((.56,-1.73,.94),(0,0,.436),44.)
    sc.render.filepath=str(cache/(vue+'.png'))
    bpy.ops.render.render(write_still=True)

def bibliotheque():
    # Version de travail autonome. Aucun lien vers un dossier de données de terrain.
    fiches=json.loads((cache/'botanique.json').read_text('utf-8'))['models']
    sc.unit_settings.system='METRIC'
    sc.unit_settings.scale_length=1.
    sc.name='Botanique de Lyon'
    sol.data.materials.pop(index=1)
    if herbe.users==0:bpy.data.materials.remove(herbe)
    for texture in list(bpy.data.images):
        if not texture.users and texture.source=='FILE':bpy.data.images.remove(texture)
    for lod in range(3):
        coll=bpy.data.collections.new(['01 • Proche','02 • Intermédiaire','03 • Lointain'][lod])
        sc.collection.children.link(coll)
        coll.hide_render=lod!=0
        coll.hide_viewport=lod!=0
        for i,k in enumerate(('herbe1','herbe2','fleurs','arbuste')):
            geo=mesh(k,lod)
            geo.name='SM_'+k+'_LOD'+str(lod)
            obj=bpy.data.objects.new(geo.name,geo)
            coll.objects.link(obj)
            obj.location=([-.981,-.392,.174,.954][i],0.,0.)
            fiche=fiches[k]
            lot=fiche['lods'][lod]
            obj['identifiant']=k
            obj['niveau']=lod
            obj['retrait_m']=fiche['cull_m']
            obj['densite_m2']=fiche['density_m2']
            obj['sha256_source']=lot['sha256']
            if hashlib.sha256((cache/lot['path']).read_bytes()).hexdigest()!=lot['sha256']:
                raise ValueError(lot['path'])
            obj['materiau_ue']='M_Botanique'
            obj['vent_uv']='Vent.V'
            if not lod:
                obj.asset_mark()
                obj.asset_data.description=fiche['label']+' • Lyon • modèle en mètres'
                for tag in ('Lyon','Végétation','PCG'):obj.asset_data.tags.new(tag)
    cadrer((.112,-3.39,1.49),(.112,0.,.342),46.)
    sc.render.resolution_x=args.largeur
    sc.render.resolution_y=int(args.largeur*.51)
    sc.render.filepath='//plantes.png'
    for ecran in bpy.data.screens:
        for zone in ecran.areas:
            if zone.type=='VIEW_3D':
                vue=zone.spaces.active
                vue.region_3d.view_distance=2.86
                vue.region_3d.view_location=(.1,0.,.31)
                vue.region_3d.view_rotation=cam.rotation_euler.to_quaternion()
                vue.overlay.show_overlays=False
                vue.shading.type='SOLID'
                vue.shading.color_type='VERTEX'
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.file_preview_type='NONE'
    bpy.ops.wm.save_as_mainfile(filepath=str(cache/'Botanique.blend'),compress=True)
    bpy.ops.wm.open_mainfile(filepath=str(cache/'Botanique.blend'),load_ui=False)
    plantes=[o for o in bpy.context.scene.objects if 'identifiant' in o]
    assert len(plantes)==12
    assert len([o for o in plantes if o.asset_data])==4
    for o in plantes:
        lot=fiches[o['identifiant']]['lods'][o['niveau']]
        assert len(o.data.polygons)==lot['triangles']
        assert len(o.data.vertices)==lot['vertices']
        assert o.data.uv_layers['Vent'] and o.data.color_attributes['sRGB']
    assert not [m for m in bpy.data.images if m.source=='FILE' and m.users>0]
    print('LYON_BOTANIQUE_OK 12 maillages, 4 ressources, aucune image liée')

if args.bibliotheque:bibliotheque()
else:
    for nom in args.vues:afficher(nom)

