"""Crée les matériaux natifs UE, avec textures critiques conditionnées en contenu.
Lancer avec Outils/Moteur.ps1 matiere, éditeur fermé."""
from pathlib import Path
import os,json,shutil
import unreal as u
ROOT=Path(__file__).resolve().parents[2]
A=u.EditorAssetLibrary
G=u.MaterialEditingLibrary
T=u.AssetToolsHelpers.get_asset_tools()
DEST='/Game/Rives'
STAGE=ROOT/'Cache'/'Import'
STAGE.mkdir(exist_ok=True,parents=True)
def write(a,/,**kw):
    for k,v in kw.items():a.set_editor_property(k,v)
    return a
def persist(obj):
    assert A.save_loaded_asset(obj,only_if_is_dirty=False),obj
def bitmap(path,name,usage='Color'):
    out=DEST+'/Textures'
    asset=out+'/'+name
    if not os.getenv('LYON_REFRESH_MAPS') and A.does_asset_exist(asset):
        return A.load_asset(asset)
    dest=STAGE/(name+path.suffix)
    shutil.copyfile(path,dest)
    task=write(u.AssetImportTask(),filename=str(dest),destination_path=out,automated=True,replace_existing=True,save=False)
    T.import_asset_tasks([task])
    tex=A.load_asset(task.imported_object_paths[0])
    if not tex:raise ValueError(name)
    if usage=='Normal':
        write(tex,compression_settings=u.TextureCompressionSettings.TC_NORMALMAP,srgb=False,flip_green_channel=False)
    if usage=='Mask':
        write(tex,compression_settings=u.TextureCompressionSettings.TC_MASKS,srgb=False)
    if usage=='Color':
        write(tex,compression_settings=u.TextureCompressionSettings.TC_DEFAULT,srgb=True)
    persist(tex)
    return tex

class Graph:
    def __init__(self,name,**kw):
        path=DEST+'/'+name
        if A.does_asset_exist(path):
            self.m=A.load_asset(path)
            G.delete_all_material_expressions(self.m)
        else:
            self.m=T.create_asset(name,DEST,u.Material,u.MaterialFactoryNew())
        write(self.m,two_sided=True,**kw)
        self.v=self.node('VertexColor')
        self.scale=0
    def node(self,typ,**params):
        return write(G.create_material_expression(self.m,getattr(u,'MaterialExpression'+typ),-600,0),**params)
    def param(self,name,val):
        return self.node('ScalarParameter',parameter_name=name,default_value=float(val))
    def vector(self,name,rgb):
        return self.node('VectorParameter',parameter_name=name,default_value=u.LinearColor(*rgb,1))
    def tex(self,name,asset,kind='COLOR',uv=None):
        n=self.node('TextureSampleParameter2D',parameter_name=name,texture=asset,
                   sampler_type=getattr(u.MaterialSamplerType,'SAMPLERTYPE_'+kind))
        if uv is not None:self.link(uv,n,'UVs')
        return n
    def value(self,x):
        if isinstance(x,(float,int)): x=self.node('Constant',r=float(x))
        return x if isinstance(x,tuple) else (x,'')
    def link(self,x,y,pin):
        a,b=self.value(x)
        assert G.connect_material_expressions(a,b,y,pin),(a,b,y,pin)
    def out(self,x,channel):
        a,b=self.value(x)
        assert G.connect_material_property(a,b,getattr(u.MaterialProperty,'MP_'+channel)),(channel,b)
    def op(self,kind,left,right):
        n=self.node(kind); self.link(left,n,'A'); self.link(right,n,'B'); return n
    def mul(self,a,b):return self.op('Multiply',a,b)
    def add(self,a,b):return self.op('Add',a,b)
    def lerp(self,a,b,f):
        n=self.node('LinearInterpolate');self.link(a,n,'A');self.link(b,n,'B');self.link(f,n,'Alpha');return n
    def finish(self):
        G.set_material_usage(self.m,u.MaterialUsage.MATUSAGE_INSTANCED_STATIC_MESHES)
        G.recompile_material(self.m)
        G.layout_material_expressions(self.m)
        persist(self.m)
        u.log('RIVES_SHADER '+self.m.get_name())

def base(g):
    return g.mul(g.v,g.vector('Tint',(1,1,1)))
def surface(g,diff):
    wet=g.param('Wet',0)
    g.out(g.mul(diff,g.lerp(1.,.64,wet)),'BASE_COLOR')
    g.out(g.lerp(g.param('Rough',.66),.20,wet),'ROUGHNESS')
    g.out(g.param('Metal',0),'METALLIC')
    g.out(g.param('Spec',.38),'SPECULAR')
    g.out(g.mul(diff,g.param('Lit',0)),'EMISSIVE_COLOR')

def simple():
    g=Graph('M_Couleur')
    surface(g,base(g))
    g.finish()
    g=Graph('M_Atlas')
    tex=g.tex('Carte',A.load_asset('/Engine/EngineResources/WhiteSquareTexture'))
    surface(g,g.mul(base(g),(tex,'RGB')))
    g.finish()
    g=Graph('M_Vitre',blend_mode=u.BlendMode.BLEND_TRANSLUCENT,translucency_lighting_mode=u.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
    g.out(base(g),'BASE_COLOR')
    g.out(g.param('Opacity',.35),'OPACITY')
    g.out(.08,'ROUGHNESS')
    g.out(.67,'SPECULAR')
    g.finish()

def leaf():
    leaves=ROOT/'Cache/arbres/leaf.png'
    if not leaves.exists():return
    g=Graph('M_Feuilles',dithered_lod_transition=True,blend_mode=u.BlendMode.BLEND_MASKED,shading_model=u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE,opacity_mask_clip_value=.38)
    tex=g.tex('Carte',bitmap(leaves,'T_Feuilles'))
    color=g.mul(base(g),(tex,'RGB'))
    g.out(color,'BASE_COLOR'); g.out((tex,'A'),'OPACITY_MASK');g.out(g.mul(color,.65),'SUBSURFACE_COLOR')
    g.out(.72,'ROUGHNESS');g.out(.27,'SPECULAR')
    g.finish()

def water():
    tex=bitmap(ROOT/'Cache/ville/T_Courant_N.png','T_Courant_N','Normal')
    g=Graph('M_Fleuve')
    coord=g.node('TextureCoordinate')
    def wave(speedx,speedy,scale):
        n=g.node('Panner',speed_x=speedx,speed_y=speedy,fractional_part=True)
        g.link(g.mul(coord,scale),n,'Coordinate')
        return (g.tex('Courant',tex,'NORMAL',n),'RGB')
    normal=g.node('Normalize');g.link(g.add(wave(.006,.026,.064),wave(-.011,.05,.22)),normal,'')
    g.out(normal,'NORMAL')
    fres=g.node('Fresnel',exponent=4.2,base_reflect_fraction=.03)
    water=g.vector('Deep',(.012,.065,.066))
    g.out(g.lerp(water,g.vector('Sky',(.08,.15,.18)),fres),'BASE_COLOR')
    g.out(.13,'ROUGHNESS');g.out(.48,'SPECULAR');g.out(.20,'METALLIC')
    g.finish()

def textures():
    bank=ROOT/'Cache'/'matieres'
    maps={}
    for path in sorted(bank.glob('*/meta.json')):
        meta=json.loads(path.read_text(encoding='utf-8-sig'))
        name=path.parent.name
        a=bitmap(path.parent/'color.jpg','T_'+name+'_D')
        n=bitmap(path.parent/'normal.png','T_'+name+'_N','Normal')
        m=bitmap(path.parent/'roughness.png','T_'+name+'_R','Mask')
        maps[name]=(a,n,m,meta)
    if not maps:return
    g=Graph('M_Surface')
    a,n,m,meta=maps['asphalt']
    coord=g.mul(g.node('TextureCoordinate'),g.param('Tiling',.4))
    diffuse=g.tex('Albedo',a,'COLOR',coord)
    normal=g.tex('Relief',n,'NORMAL',coord)
    rough=g.tex('Matite',m,'MASKS',coord)
    diff=g.mul(base(g),g.mul((diffuse,'RGB'),g.vector('Correct',(1,1,1))))
    wet=g.param('Wet',0)
    g.out(g.mul(diff,g.lerp(1.,.58,wet)),'BASE_COLOR')
    g.out(g.lerp(g.op('Max',(rough,'R'),g.param('Minimum',.47)),.18,wet),'ROUGHNESS')
    g.out(g.param('Metal',0),'METALLIC');g.out(.37,'SPECULAR')
    flat=g.node('Constant3Vector',constant=u.LinearColor(0,0,1,1))
    g.out(g.lerp(flat,(normal,'RGB'),g.param('Strength',.62)),'NORMAL')
    g.finish()
    for name,(a,n,m,meta) in maps.items():
        key='MI_'+name
        if A.does_asset_exist(DEST+'/'+key):mi=A.load_asset(DEST+'/'+key)
        else:mi=T.create_asset(key,DEST,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
        G.set_material_instance_parent(mi,g.m)
        for k,t in [('Albedo',a),('Relief',n),('Matite',m)]:G.set_material_instance_texture_parameter_value(mi,k,t)
        inv=[1/max(x,.013) for x in meta['linear']]
        G.set_material_instance_vector_parameter_value(mi,'Correct',u.LinearColor(*inv,1))
        for k,v in [('Tiling',1./meta['scale']),('Strength',meta['normal_strength']),('Metal',.64 if name in ['metal','zinc'] else 0),('Minimum',.29 if name in ['metal','zinc'] else .51)]:
            G.set_material_instance_scalar_parameter_value(mi,k,v)
        G.update_material_instance(mi);persist(mi)

def fenetres():
    code=Path(__file__).with_name('fenetres.ush').read_text(encoding='utf-8-sig')
    for nom,param in [('M_Fenetre',0.),('M_Facade',1.)]:
        g=Graph(nom)
        vue=g.node('Transform',transform_source_type=u.MaterialVectorCoordTransformSource.TRANSFORMSOURCE_WORLD,transform_type=u.MaterialVectorCoordTransform.TRANSFORM_TANGENT)
        g.link(g.node('CameraVectorWS'),vue,'')
        variables={'UV':g.node('TextureCoordinate'),'Vue':vue,'Generic':param,'Colour':(g.v,'RGBA')}
        # The vertex node has no combined output on older engines
        rgba=g.node('AppendVector')
        g.link(g.v,rgba,'A'); g.link((g.v,'A'),rgba,'B');variables['Colour']=rgba
        n=g.node('Custom',description='Vitrage en parallaxe',code=code,output_type=u.CustomMaterialOutputType.CMOT_FLOAT4,
                 inputs=[write(u.CustomInput(),input_name=k) for k in variables])
        for k,v in variables.items():g.link(v,n,k)
        rgb=g.node('ComponentMask',r=True,g=True,b=True,a=False)
        mask=g.node('ComponentMask',r=False,g=False,b=False,a=True)
        g.link(n,rgb,'');g.link(n,mask,'')
        g.out(rgb,'BASE_COLOR')
        g.out(g.lerp(.76,.118,mask),'ROUGHNESS')
        g.out(g.lerp(.28,.65,mask),'SPECULAR')
        # Faire varier la lumière par baie sans introduire de bruit animé.
        lumiere=g.node('Custom',description='Occupation des fenêtres',code="""
float2 cellule=floor(UV+float2(0.,-.0001))*Generic;
float choix=frac(17.317*frac(Grain*9.23445+dot(cellule,float2(.176371,.734985)))+.225);
float rideau=1.-.32*smoothstep(.75,1.,frac(UV.y));
float richesse=choix<.49?.017:(.40+1.00*(choix-.49))*rideau;
return lerp(richesse,.29,Generic*smoothstep(.65,1.9,max(fwidth(UV.x),fwidth(UV.y))));
""",output_type=u.CustomMaterialOutputType.CMOT_FLOAT1,
                      inputs=[write(u.CustomInput(),input_name=k) for k in ('UV','Generic','Grain')])
        g.link(variables['UV'],lumiere,'UV')
        g.link(variables['Generic'],lumiere,'Generic')
        g.link((g.v,'A'),lumiere,'Grain')
        g.out(g.mul(g.mul(mask,g.mul(g.param('Lit',0),lumiere)),g.vector('Warm',(.45,.264,.127))),'EMISSIVE_COLOR')
        g.finish()

def automobiles():
    g=Graph('M_Carrosserie',shading_model=u.MaterialShadingModel.MSM_CLEAR_COAT)
    surface(g,base(g))
    g.out(.885,'CUSTOM_DATA0')
    g.out(.096,'CUSTOM_DATA1')
    g.finish()

def botanique():
    g=Graph('M_Botanique',shading_model=u.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE,dithered_lod_transition=True)
    color=base(g)
    g.out(color,'BASE_COLOR');g.out(g.mul(color,.49),'SUBSURFACE_COLOR')
    g.out(.69,'ROUGHNESS');g.out(.22,'SPECULAR')
    code="""float p=dot(Lieu.xy,float2(.0043,.0021));
float q=dot(Lieu.xy,float2(.0024,-.014));
float w=(.55+.38*sin(Temps*1.35+p)+.17*sin(Temps*3.4+q)+.073*sin(Temps*5.1+q*2.7));
float force=saturate(Feuille.y)*saturate(Feuille.y)*w*Vent;
return float3(force,force*.37,force*-.145);"""
    variables={'Lieu':g.node('WorldPosition'),'Temps':g.node('Time'),'Feuille':g.node('TextureCoordinate'),'Vent':g.param('Vent',2.4)}
    n=g.node('Custom',description='Oscillation liée au vent en cm',code=code,output_type=u.CustomMaterialOutputType.CMOT_FLOAT3,inputs=[write(u.CustomInput(),input_name=k) for k in variables])
    for k,v in variables.items():g.link(v,n,k)
    g.out(n,'WORLD_POSITION_OFFSET')
    g.finish()
    for nom,amplitude in [('herbe1',.48),('herbe2',2.35),('fleurs',.85),('arbuste',1.70)]:
        key='MI_'+nom
        if A.does_asset_exist(DEST+'/'+key):mi=A.load_asset(DEST+'/'+key)
        else:mi=T.create_asset(key,DEST,u.MaterialInstanceConstant,u.MaterialInstanceConstantFactoryNew())
        G.set_material_instance_parent(mi,g.m)
        G.set_material_instance_scalar_parameter_value(mi,'Vent',amplitude)
        G.update_material_instance(mi);persist(mi)
def miroirs():
    # Valeurs linéaires issues d'une capture HDR de la même scène, sans double éclairage.
    g=Graph('M_Retroviseur',shading_model=u.MaterialShadingModel.MSM_UNLIT)
    rendu=g.tex('Arriere',A.load_asset('/Engine/EngineResources/WhiteSquareTexture'))
    g.out(g.mul((rendu,'RGB'),g.param('Gain',.80)),'EMISSIVE_COLOR')
    g.finish()
def main():
    selection=os.getenv('LYON_SHADER','simple,water,textures,leaf,fenetres,botanique,automobiles,miroirs').split(',')
    for k,f in [('simple',simple),('water',water),('textures',textures),('leaf',leaf),('fenetres',fenetres),('botanique',botanique),('automobiles',automobiles),('miroirs',miroirs)]:
        if k in selection:f()
    u.log('RIVES_MAT_OK')

main()


