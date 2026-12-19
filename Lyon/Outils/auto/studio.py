"""Import des maillages NPZ dans Blender pour les contrôles d'aspect et de visibilité."""
from pathlib import Path
import sys, json, os, math, argparse
import bpy
import numpy as np
from mathutils import Vector

if not bpy.app.background:
    raise RuntimeError("Lancer ce script avec Blender en arrière-plan dans un processus distinct.")

BASE=Path(__file__).resolve().parents[2]/'Cache'/'auto'
parser=argparse.ArgumentParser()
parser.add_argument("--coque",action="store_true")
parser.add_argument("--save",action="store_true")
parser.add_argument("--views",nargs="+",default=["avant","arriere","profil","poste"])
parser.add_argument("--samples",type=int,default=5)
parser.add_argument("--width",type=int,default=1100)
args=parser.parse_args(sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])
if args.coque:BASE=BASE/'essai'
dest=BASE/'previews'
dest.mkdir(exist_ok=True,parents=True)
meta=json.loads((BASE/'auto.json').read_text('utf-8'))
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
# This process writes generated studio files without a desktop thumbnail.
if hasattr(bpy.context.preferences.filepaths,"file_preview_type"):
    bpy.context.preferences.filepaths.file_preview_type="NONE"
sc.render.engine='CYCLES'
sc.cycles.device='CPU'
sc.cycles.samples=args.samples
sc.cycles.use_denoising=True
sc.cycles.max_bounces=5
sc.cycles.glossy_bounces=3
sc.cycles.diffuse_bounces=2
sc.cycles.transmission_bounces=3
sc.render.resolution_x=args.width
sc.render.resolution_y=int(args.width*.5625)
sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGB'
sc.view_settings.view_transform='AgX'
sc.view_settings.look='AgX - Medium High Contrast'
sc.view_settings.exposure=-.25
world=bpy.data.worlds.new("Ciel neutre")
world.use_nodes=True
world.node_tree.nodes["Background"].inputs["Color"].default_value=(.51,.59,.65,1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value=.55
sc.world=world
materials={}
def newmat(typ):
    if typ in materials:return materials[typ]
    m=bpy.data.materials.new(typ)
    materials[typ]=m
    m.use_nodes=True
    nd=m.node_tree.nodes
    lk=m.node_tree.links
    bs=nd.get("Principled BSDF")
    col=nd.new('ShaderNodeVertexColor')
    col.layer_name="Teinte"
    lk.new(col.outputs['Color'],bs.inputs['Base Color'])
    metallic,rough,coat,emiss={
        "carpaint":(.62,.235,.89,0),
        "metal":(.81,.256,.11,0),
        "blackmetal":(.67,.295,.12,0),
        "plastic":(.04,.44,0,0),
        "rubber":(0,.66,0,0),
        "fabric":(0,.53,.012,0),
        "screen":(.1,.24,.1,1.22),
        "light":(.1,.19,.3,4.2),
        "redlight":(.13,.21,.64,4.0),
        "glass":(.08,.084,.31,0)
    }[typ]
    bs.inputs['Metallic'].default_value=metallic
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Coat Weight'].default_value=coat
    bs.inputs['Coat Roughness'].default_value=.103
    if emiss:
        lk.new(col.outputs['Color'],bs.inputs['Emission Color'])
        bs.inputs['Emission Strength'].default_value=emiss
    if typ=="glass":
        bs.inputs['Transmission Weight'].default_value=.39
        bs.inputs['Alpha'].default_value=.61
        bs.inputs['IOR'].default_value=1.48
    return m

vehicle=bpy.data.collections.new("Berline")
sc.collection.children.link(vehicle)
controls=bpy.data.objects.new("Commandes",None)
vehicle.objects.link(controls)
controls.empty_display_type="PLAIN_AXES"
controls.empty_display_size=.22
settings={
    "Vitesse_kmh":(0,meta["speed_max_kmh"],"Aiguille du compteur de vitesse"),
    "Regime_tr_min":(0,meta["rpm_max"],"Aiguille du compte-tours"),
    "Volant_deg":(-428.8,428.8,"Angle du volant, positif vers la droite. Rapport 13,4 et géométrie d’Ackermann."),
    "Avance_m":(-100,100,"Distance déroulée par les pneumatiques en mètres"),
    "Suspension_mm":(-30,30,"Compression des quatre roues en millimètres")
}
for key,(a,b,tip) in settings.items():
    controls[key]=0.0
    controls.id_properties_ui(key).update(min=float(a),max=float(b),description=tip,default=0.)
groups={}
for prefix in sorted(meta['meshes']):
    data=np.load(str(BASE/'meshes'/(prefix+'.npz')),allow_pickle=False)
    v=data['vertices'];f=data['faces']
    g=data['group'].item();typ=data['material'].item()
    if g not in groups:
        root=bpy.data.objects.new(g,None)
        root.empty_display_size=.07
        vehicle.objects.link(root)
        root.parent=controls
        root.location=meta['pivots'].get(g,[0,0,0])
        groups[g]=root
    v=v-np.array(groups[g].location)
    m=bpy.data.meshes.new(prefix)
    m.from_pydata(v.tolist(),[],f.tolist())
    m.update()
    m.polygons.foreach_set('use_smooth',np.ones(len(m.polygons),dtype=bool))
    obj=bpy.data.objects.new(prefix,m)
    vehicle.objects.link(obj)
    obj.parent=groups[g]
    col=np.array(data['color'],float)/255
    col=np.where(col>.04045,((col+.055)/1.055)**2.4,col/12.92)
    attr=m.color_attributes.new(name="Teinte",type='FLOAT_COLOR',domain='POINT')
    attr.data.foreach_set("color",np.ascontiguousarray(np.column_stack([col,np.ones(len(v))]),np.float32).ravel())
    obj.data.materials.append(newmat(typ))
    data.close()

def drive(obj,prop,index,control,expr):
    curve=obj.driver_add(prop,index)
    d=curve.driver
    d.type="SCRIPTED"
    var=d.variables.new()
    var.type="SINGLE_PROP"
    var.name="val"
    var.targets[0].id=controls
    var.targets[0].data_path='["'+control+'"]'
    # Simple expressions only, no Python script, imports or external dependencies in the .blend.
    d.expression=expr

DEG=math.pi/180.
for name,root in groups.items():
    if name.startswith(("wheel","brake")):
        drive(root,"location",2,"Suspension_mm",str(meta["wheel_radius"])+"+val*0.001")
        if name.startswith(("wheelF","brakeF")):
            tangent="tan(val*"+str(DEG/13.4)+")"
            length=meta["wheelbase"]
            offset=meta["pivots"][name][1]
            expr=f"-atan2({length}*{tangent},{length}{offset:+}*{tangent})"
            drive(root,"rotation_euler",2,"Volant_deg",expr)
        if name.startswith("wheel"):
            drive(root,"rotation_euler",1,"Avance_m","val/"+str(meta["wheel_radius"]))
    if name in ("steering","needleSpeed","needleRPM"):
        root.rotation_mode="AXIS_ANGLE"
        root.rotation_axis_angle=(0.,*meta["steering_axis" if name=="steering" else "needle_axis"])
        key,scale={
            "steering":("Volant_deg",1.),
            "needleSpeed":("Vitesse_kmh",meta["needle_sweep_deg"]/meta["speed_max_kmh"]),
            "needleRPM":("Regime_tr_min",meta["needle_sweep_deg"]/meta["rpm_max"])
        }[name]
        drive(root,"rotation_axis_angle",0,key,"val*"+str(DEG*scale))

def pose(speed=0.,rpm=0.,wheel=0.,distance=0.,compression=0.):
    for key,val in zip(settings,(speed,rpm,wheel,distance,compression)):controls[key]=float(val)
    controls.update_tag()
    bpy.context.view_layer.update()
if not args.coque:
    pose(130,4000,134,meta["wheel_radius"],20)
    for k in ("needleRPM","needleSpeed"):
        assert abs(groups[k].rotation_axis_angle[0]-130*DEG)<1e-5,k
    assert abs(groups["steering"].rotation_axis_angle[0]-134*DEG)<1e-5
    assert abs(groups["wheelFL"].rotation_euler.y-1)<1e-5
    for end in ("FL","FR"):
        y=meta["pivots"]["wheel"+end][1]
        steer=-math.atan2(meta["wheelbase"]*math.tan(10*DEG),meta["wheelbase"]+y*math.tan(10*DEG))
        for part in ("wheel","brake"):
            obj=groups[part+end]
            assert abs(obj.rotation_euler.z-steer)<1e-5
            assert all(fc.driver.is_simple_expression for fc in obj.animation_data.drivers)
    assert abs(groups["brakeFL"].rotation_euler.y)<1e-5
    assert abs(groups["brakeRL"].location.z-meta["wheel_radius"]-.020)<1e-5
    pose()
    print("Commandes du modèle vérifiées",flush=True)

def pointat(obj,target):
    obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()
def area(n,pos,power,size,depth,color,target=(0,0,.7)):
    data=bpy.data.lights.new(n,'AREA')
    data.energy=power
    data.shape='RECTANGLE'
    data.size=size
    data.size_y=depth
    data.color=color
    obj=bpy.data.objects.new(n,data)
    sc.collection.objects.link(obj)
    obj.location=pos
    pointat(obj,target)
    return obj

area("Grande boîte",(0,.1,6.1),450,5.1,1.3,(1.,.959,.913))
area("Flanc",(0,3.8,2.85),510,7.1,1.1,(.865,.933,1.))
area("Contre",(-.2,-4.25,3.7),280,6.8,.72,(.896,.952,1.))
area("Avant",(5.4,-1,2.8),440,3.7,1.7,(1.,.929,.817))
area("Arrière",(-4.4,-1.47,2.9),540,2.4,2.8,(1.,.885,.79))
# Neutre clair pour juger la cabine sans dépendre de l'heure dans le jeu.
cabinlight=area("Liseuse",(-.22,.19,1.312),5,.51,.28,(.93,.96,1.),(.55,.28,.84))
bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,-.00075))
floor=bpy.context.object
floor.name="Sol de contrôle"
fm=bpy.data.materials.new("Fond de contrôle")
fm.use_nodes=True
fm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value=(.163,.188,.207,1)
fm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value=.52
floor.data.materials.append(fm)
cam=bpy.data.objects.new('Cadre de contrôle',bpy.data.cameras.new('Objectif'))
sc.collection.objects.link(cam);sc.camera=cam
cam.data.sensor_width=36
cam.data.clip_start=.015
cam.data.clip_end=160
views={
    "avant":((6.22,5.19,2.226),(.077,0,.665),58),
    "troisquarts":((6.956,-4.759,2.77),(.077,0,.635),57),
    "profil":((0,8.5,1.299),(0,0,.722),54),
    "arriere":((-6.18,5.57,2.358),(-.088,0,.722),58),
    "face":((6.52,0,1.16),(1.,0,.694),56),
    "dos":((-6.61,0,1.227),(-1.,0,.694),56),
    "haut":((.001,0,8.88),(0,0,0),57),
    "roue":((1.739,2.697,.546),(1.425,.81,.382),49),
    "poste":(meta['cameras']['driver'],[4.92,.375,1.145+5*math.tan(math.radians(meta['driver_pitch_deg']))],18/math.tan(math.radians(meta['driver_horizontal_fov_deg']*.5))),
    "interieur":((-.372,.10,1.182),(.538,.132,.717),16.7),
    "volant":((-.171,.375,1.183),(.473,.375,.821),24),
    "console":((-.124,.113,1.133),(.58,.073,.74),30),
    "virage":((5.19,6.89,1.53),(.12,0,.648),57),
    "conduite":((-.144,.375,1.198),(.455,.375,.823),24),
    "chasse":(meta["cameras"]["chase"],(.05,0,.713),24)
}
seat=bpy.data.objects.new("Siège conducteur",bpy.data.cameras.new("Champ conducteur"))
sc.collection.objects.link(seat)
seat.parent=controls
seat.location=views["poste"][0]
pointat(seat,views["poste"][1])
seat.data.sensor_width=36
seat.data.lens=views["poste"][2]
seat.data.clip_start=.015
seat.data.clip_end=160
seat.data.display_size=.04
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type=="VIEW_3D":
            sp=area.spaces.active
            sp.shading.color_type='VERTEX'
            sp.overlay.show_extras=False
            sp.region_3d.view_distance=6.5
            sp.region_3d.view_location=(0,0,.7)
            sp.region_3d.view_perspective="CAMERA"
for view in args.views:
    eye,target,lens=views[view]
    interior=view in ("poste","interieur","volant","console","conduite")
    if view=="virage":pose(27,2050,-326,1.1)
    elif view=="conduite":pose(82,3100,12,1.)
    else:pose()
    for child in groups['glazing'].children:child.hide_render=interior
    cabinlight.hide_render=not interior
    cam.location=eye;cam.data.lens=lens
    pointat(cam,target)
    sc.render.filepath=str(dest/(view+".png"))
    if args.save and view==args.views[0]:bpy.ops.wm.save_as_mainfile(filepath=str(BASE/"Berline.blend"),compress=True)
    print("Rendu",view,flush=True)
    bpy.ops.render.render(write_still=True)

