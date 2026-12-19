"""Génération locale. Le manifeste rend les dimensions réelles une fois le modèle centré."""
import json
from parc import Vehicle, MODELS, OUT
from controle import check

def write_json(path,payload):
    tmp=path.with_suffix('.building.json')
    tmp.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    tmp.replace(path)

def produce(models):
    manifest=[];checks={}
    for spec in models:
        vehicle=Vehicle(spec)
        folder=OUT/'modeles'/spec.kind
        mesh=vehicle.build()
        dimensions,offset,materials,faces=mesh.export(folder)
        length,width,height=[round(float(t),6) for t in dimensions]
        item=dict(id=spec.kind,longueur=length,largeur=width,hauteur=height,bus=vehicle.bus,
                  largeur_caisse=spec.width,empattement=round(spec.xf-spec.xr,4),
                  essieux_x_m=[round(float(x-offset[0]),6) for x in (spec.xr,spec.xf)],rayon_roue=spec.radius)
        # Ordre des pivots en correspondance avec les valeurs 1 à 4 de roue.
        y=spec.width*.5-(.062 if vehicle.bus else .036)-spec.tire*.5
        item['pivots_roues_m']=[[round(float(q-ofs),6) for q,ofs in zip((x,s*y,spec.radius),offset)]
                                for x in (spec.xr,spec.xf) for s in (1,-1)]
        qa=check(folder,item)
        assert faces==qa['triangles'] and set(materials)==set(qa['triangles_par_matiere'])
        print(spec.kind,faces,'triangles',length,width,height,'m',qa['normales_invalides'],qa['normales_inversees'])
        checks[spec.kind]=qa
        manifest.append(item)
    write_json(OUT/'controle.json',checks)
    write_json(OUT/'parc.json',manifest)

if __name__=='__main__':produce(MODELS)

