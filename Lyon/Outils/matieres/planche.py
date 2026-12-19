"""Cycles proof of the cache, rebuilt with Blender -b --factory-startup --python planche.py."""
from pathlib import Path
import json
import os
import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "Cache" / "matieres"
ORDER = ("asphalt","smoothroad","paving","concrete","metal","zinc",
         "stone","brick","roof","wood","bark","planebark","earth","grass")
LABELS = ("Enrobé granuleux","Enrobé lisse","Pavés en arcs","Béton brut","Fer mat","Acier zingué",
          "Pierre blonde","Brique rouge","Tuile patinée","Bois veiné",
          "Écorce rugueuse","Écorce claire","Terre de berge","Gazon")
META = {k:json.loads((CACHE/k/"meta.json").read_bytes()) for k in ORDER}
WIDTH, HEIGHT = 20.48,13.68
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine="CYCLES"
sc.cycles.device="CPU"
sc.cycles.samples=48
sc.cycles.use_denoising=False
sc.cycles.use_adaptive_sampling=False
sc.cycles.max_bounces=2
sc.cycles.diffuse_bounces=1
sc.cycles.glossy_bounces=1
sc.cycles.seed=19
sc.render.resolution_percentage=100
sc.render.resolution_x=2048
sc.render.resolution_y=1368
sc.render.image_settings.file_format='PNG'
sc.render.image_settings.color_mode='RGB'
sc.render.image_settings.color_depth='8'
sc.render.filter_size=1.1
sc.view_settings.view_transform="Standard"
sc.render.filepath=str(CACHE/"Planche-matieres.png")
sc.world=bpy.data.worlds.new("Studio")
if bpy.app.version < (5,0,0): sc.world.use_nodes=True
sc.world.node_tree.nodes["Background"].inputs[0].default_value=(.38,.405,.46,1)
sc.world.node_tree.nodes["Background"].inputs[1].default_value=.79
bpy.ops.object.camera_add(location=(WIDTH/2,-HEIGHT/2,25))
sc.camera=bpy.context.object
sc.camera.data.type='ORTHO'
sc.camera.data.ortho_scale=WIDTH

def lin(rgb):
    return tuple(((v/255+.055)/1.055)**2.4 if v>10 else v/3294.6 for v in bytes.fromhex(rgb))+(1,)

def emissive(name,color=None,img=None):
    mat=bpy.data.materials.new(name)
    if bpy.app.version < (5,0,0): mat.use_nodes=True
    nd, links = mat.node_tree.nodes, mat.node_tree.links
    n=nd.new('ShaderNodeEmission')
    if color:
        n.inputs[0].default_value=lin(color)
    else:
        tex=nd.new('ShaderNodeTexImage')
        tex.image=img
        links.new(tex.outputs['Color'],n.inputs[0])
    links.new(n.outputs[0],nd.get('Material Output').inputs[0])
    return mat

def plane(name,x,y,w,h,z,mat,repeat=1,center=.5):
    verts=[(x,-y-h,z),(x+w,-y-h,z),(x+w,-y,z),(x,-y,z)]
    me=bpy.data.meshes.new(name)
    me.from_pydata(verts,[],[(0,1,2,3)])
    layer=me.uv_layers.new()
    for i,(u,v) in enumerate(((-1,-1),(1,-1),(1,1),(-1,1))):
        layer.data[i].uv=(center+.5*repeat*u,center+.5*repeat*v*h/w)
    ob=bpy.data.objects.new(name,me)
    sc.collection.objects.link(ob)
    ob.data.materials.append(mat)
    if z<0:
        ob.visible_diffuse=ob.visible_glossy=ob.visible_shadow=False
    return ob

def fontfile(filename):
    path=Path(os.environ.get("WINDIR","C:/Windows"))/"Fonts"/filename
    return bpy.data.fonts.load(str(path)) if path.exists() else bpy.data.fonts.get("Bfont")

bold=fontfile('segoeuib.ttf')
light=fontfile('segoeui.ttf')
fonts={}
def title(text,x,y,size,color,heavy=False,align="LEFT",maxw=50):
    if color not in fonts:
        fonts[color]=emissive(color,color)
    data=bpy.data.curves.new("Texte","FONT")
    data.body=text
    font=bold if heavy else light
    if font: data.font=font
    data.size=size
    data.align_x=align
    data.align_y="CENTER"
    obj=bpy.data.objects.new("Texte",data)
    obj.location=(x,-y,-.02)
    sc.collection.objects.link(obj)
    obj.data.materials.append(fonts[color])
    obj.visible_shadow=obj.visible_diffuse=obj.visible_glossy=False
    bpy.context.view_layer.update()
    if obj.dimensions.x>maxw:
        data.size*=maxw/obj.dimensions.x

def surface(key):
    mat=bpy.data.materials.new(key)
    if bpy.app.version < (5,0,0): mat.use_nodes=True
    nodes=mat.node_tree.nodes
    link=mat.node_tree.links.new
    shader=nodes["Principled BSDF"]
    if key in ('metal','zinc'): shader.inputs['Metallic'].default_value=1
    maps=[]
    for file in ("color.jpg","normal.png","roughness.png"):
        img=bpy.data.images.load(str(CACHE/key/file))
        if file!="color.jpg": img.colorspace_settings.name="Non-Color"
        node=nodes.new("ShaderNodeTexImage")
        node.image=img
        maps.append(node)
    link(maps[0].outputs['Color'], shader.inputs['Base Color'])
    link(maps[2].outputs['Color'], shader.inputs['Roughness'])
    # DirectX to Blender tangent space. This only changes the proof shader.
    flip=nodes.new("ShaderNodeVectorMath")
    flip.operation="MULTIPLY_ADD"
    flip.inputs[1].default_value=(1,-1,1)
    flip.inputs[2].default_value=(0,1,0)
    link(maps[1].outputs['Color'],flip.inputs[0])
    nm=nodes.new("ShaderNodeNormalMap")
    nm.inputs['Strength'].default_value=META[key]['normal_strength']
    link(flip.outputs[0],nm.inputs["Color"])
    link(nm.outputs["Normal"],shader.inputs["Normal"])
    return mat,[m.image for m in maps]

def scale(k):
    val=META[k]
    return ("~ " if val["scale_source"]=="estimated" else "")+f"{val['scale']:.2f} m".replace(".",",")

def sun(position,energy,color):
    bpy.ops.object.light_add(type="SUN",location=position)
    lamp=bpy.context.object
    lamp.data.energy=energy
    lamp.data.angle=.13
    lamp.data.color=color
    lamp.rotation_euler=(-Vector(position)).to_track_quat("-Z","Y").to_euler()

sun((-5,3,3.8),4.3,(1.,.959,.912))
sun((3,4,2.1),.47,(.77,.88,1.))
bg=emissive("Fond","13181D")
rule=emissive("Ligne","414951")
accent=emissive("Accent","E9B977")
fg,muted,highlight="F7F5EF","A8B5C0","E9B977"
plane("Fond",-.5,-.5,WIDTH+1,HEIGHT+1,-.3,bg)
plane("Accent",.54,.48,.056,1.03,-.05,accent)
title("LYON",.81,.77,.71,fg,True)
title("Bibliothèque de matières",.82,1.35,.355,muted)
title("ÉCHANTILLONS  /  01",19.94,.76,.345,highlight,True,"RIGHT")
title("14 surfaces    ·    2 048 px    ·    PBR",19.94,1.34,.295,fg,False,"RIGHT")
plane("Ligne",.54,1.8,19.4,.012,-.05,rule)
for i,k in enumerate(ORDER):
    mat,images=surface(k)
    if i==0:
        x=.54
        plane(k,x,2.08,6.06,6.06,0,mat,.44)
        title(LABELS[i],x,8.52,.46,fg,True)
        title("01    /    "+META[k]["asset"],x+6.06,8.52,.235,highlight,True,"RIGHT")
        title("Photogrammétrie   ·   dalle de "+scale(k),x,9.045,.289,muted)
        title("Détail agrandi    /    "+str(round(100*.44*META[k]['scale']))+" cm de large",x,9.445,.267,muted)
        for t,(img,label) in enumerate(zip(images,["Couleur","Normales DX","Rugosité"])):
            # Use a second file datablock to display non-color bytes as RGB in the proof.
            preview=bpy.data.images.load(img.filepath)
            preview.colorspace_settings.name='sRGB'
            x2=x+t*2.08
            plane('Carte',x2,9.94,1.90,1.90,0,emissive(label,img=preview))
            title(label,x2,12.12,.245,fg,True)
    else:
        col=i-1 if i<=5 else (i-6)%4
        row=0 if i<=5 else 1+(i-6)//4
        w=2.424 if i<=5 else 3.0925
        x=6.91+col*(w+.25)
        y=2.08+row*3.59
        plane(k,x,y,w,2.425,0,mat,1.05,center=0.)
        title(LABELS[i],x,y+2.72,.295,fg,True,maxw=w-.835)
        title(scale(k),x+w,y+2.72,.218,highlight,True,'RIGHT',.79)
        title(META[k]["asset"],x,y+3.035,.217,muted,maxw=2.42)
        title(f"{i+1:02d}",x+w,y+3.035,.211,muted,True,'RIGHT')
plane("Ligne",.54,12.69,19.4,.012,-.05,rule)
title("13 ambientCG  /  CC0 1.0     +     Zinc10  /  création originale",.54,13.065,.247,highlight,True)
title("Éclairage rasant   ·   Couleurs sources   ·   Largeur de répétition en mètres   ·   ~ estimation",19.94,13.065,.246,muted,False,'RIGHT')
bpy.ops.render.render(write_still=True)
print('Saved',sc.render.filepath)


