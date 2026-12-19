"""Vérification locale du véhicule et des lignes de visée. Aucun moteur de jeu requis."""
from pathlib import Path
from math import *
from collections import Counter, defaultdict
import hashlib, json
import numpy as np
from forme import CACHE, unit
from coque import ARCH, CHEEK_FRONT, CHEEK_REAR

AXLES=("FL","FR","RL","RR")
GROUPS={"body","cabin","glazing","steering","needleRPM","needleSpeed"}|{g+ax for g in ("wheel","brake") for ax in AXLES}
MATERIALS={"carpaint","metal","glass","rubber","fabric","plastic","light","redlight","blackmetal","screen"}
def check(cond,message):
    if not cond: raise ValueError(message)
def report_assemblage(meta):
    data=CACHE/"meshes"
    declared=meta["meshes"]
    check(set(declared)=={f.stem for f in data.glob("*.npz")},"Archives manquantes ou surnuméraires")
    vertices=defaultdict(list)
    tris=defaultdict(list)
    mats=Counter()
    digest=hashlib.sha256()
    for name in sorted(declared):
        with np.load(data/(name+".npz"),allow_pickle=False) as record:
            group=record["group"].item()
            material=record["material"].item()
            role=record["role"].item()
            check(group in GROUPS and material in MATERIALS and role=="decor" and group+"_"+material==name,name)
            check((group=="glazing")== (material=="glass"),"Le pare-brise doit pouvoir être masqué séparément")
            v,f,c=record["vertices"],record["faces"],record["color"]
            check(v.dtype==np.float64 and v.shape==(declared[name]["vertices"],3),name+" sommets")
            check(c.dtype==np.uint8 and c.shape==v.shape,name+" couleurs")
            check(f.dtype==np.int32 and f.shape==(declared[name]["faces"],3),name+" faces")
            check(np.isfinite(v).all() and f.min()>=0 and f.max()<len(v),name+" indices")
            check(np.allclose([v.min(axis=0),v.max(axis=0)],declared[name]["bounds"]),name+" limites")
            check(len(np.unique(f))==len(v),name+" sommets sans face")
            t=v[f]
            area2=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
            check(np.min(np.linalg.norm(area2,axis=1))>1.e-10,name+" triangles dégénérés")
            mats[material]+=len(f)
            vertices[group].append(v)
            tris[group].append(t)
            digest.update(name.encode("ascii"))
            for arr in (v,c,f):digest.update(arr.tobytes(order="C"))
    check(set(vertices)==GROUPS,"Groupes")
    check(set(mats)==MATERIALS,"Matériaux")
    vs={k:np.vstack(blocks) for k,blocks in vertices.items()}
    fs={k:np.vstack(blocks) for k,blocks in tris.items()}
    v=np.vstack(list(vs.values()))
    check(len(v)==meta["vertices"] and sum(mats.values())==meta["triangles"],"Total")
    bounds=np.array([v.min(axis=0),v.max(axis=0)])
    check(np.allclose(bounds,meta["bounds"]),"Enveloppe")
    check(abs(bounds[0,2])<1e-8,"Plan de roulement")
    check(np.allclose(np.diff(bounds,axis=0),[meta["length"],meta["width_with_mirrors"],meta["height"]]),"Dimensions")
    # Seuls les vitrages sont transparents. La normale extérieure doit pointer vers le ciel.
    glass=fs["glazing"]
    gnormals=np.cross(glass[:,1]-glass[:,0],glass[:,2]-glass[:,0])
    check(np.all(gnormals[:,2]>0),"Normales des vitrages")
    return vs,fs,{"sha256_geometry":digest.hexdigest(),"groups":len(vs),"objects":len(declared),"vertices":len(v),"triangles":sum(mats.values()),"triangles_by_material":mats}

def report_wheels(vs,meta):
    details={}
    piv=meta["pivots"]
    for ax in AXLES:
        p=np.array(piv["wheel"+ax])
        check(np.allclose(p,piv["brake"+ax]),"Étrier "+ax)
        v=vs["wheel"+ax]-p
        b=vs["brake"+ax]-p
        radial=np.linalg.norm(v[:,[0,2]],axis=1)
        radius=float(np.max(radial))
        check(abs(radius-meta["wheel_radius"])<1.e-6,"Rayon "+ax)
        check(np.min(v[:,2])+p[2]>-1.e-7 and np.min(v[:,2])+p[2]<1.e-7,"Contact "+ax)
        check(abs(np.ptp(v[:,1])-meta["wheel_width"])<.002,"Largeur "+ax)
        check(float(np.max(np.linalg.norm(b[:,[0,2]],axis=1)))<.229,"Étrier hors jante")
        # Bornes conservatrices valables pour toute rotation autour du moyeu et toute
        # orientation intermédiaire de la roue. L'arc de tôle a un ourlet de 5,8 mm.
        arch_gap=float(ARCH-.0058-np.linalg.norm(v,axis=1).max())
        yaw=radians(meta["steering_lock_deg"]) if ax.startswith("F") else 0
        # Déport axial maximal possible de chaque sommet, borné à l'angle de butée.
        stop=np.minimum(np.arctan2(radial,np.abs(v[:,1])),yaw)
        lateral=radial*np.sin(stop)+np.abs(v[:,1])*np.cos(stop)
        inner=CHEEK_FRONT if ax.startswith("F") else CHEEK_REAR
        inside_gap=float(abs(p[1])-inner-lateral.max())
        check(arch_gap>.025 and inside_gap>.015,"Dégagement "+ax)
        # The in-game steering angle is specified at the middle of the axle.
        # The inside wheel has a larger yaw under the Ackermann construction.
        yaw_inner=atan2(meta["wheelbase"]*tan(yaw),meta["wheelbase"]-abs(p[1])*tan(yaw))
        yaw_outer=atan2(meta["wheelbase"]*tan(yaw),meta["wheelbase"]+abs(p[1])*tan(yaw))
        def lateral_limit(angle):
            bound=np.minimum(np.arctan2(radial,np.abs(v[:,1])),angle)
            return float(np.max(radial*np.sin(bound)+np.abs(v[:,1])*np.cos(bound)))
        ack_gap=float(abs(p[1])-inner-lateral_limit(yaw_inner))
        check(ack_gap>.015,"Ackermann "+ax)
        # 68 coupled pitch and roll cases on the edge of the visual travel envelope,
        # independent from the handling model. Full spin is bounded analytically.
        arch_dynamic=side_dynamic=inf
        for rp in (-1,1):
            for rr in (-1,1):
                for f in np.linspace(0,1,17):
                    pitch=rp*.034*f/1.80
                    roll=rr*.034*(1-f)/1.15
                    cp,sp,cr,sr=cos(pitch),sin(pitch),cos(roll),sin(roll)
                    body=np.array([[cp,sp*sr,sp*cr],[0,cr,-sr],[-sp,cp*sr,cp*cr]])
                    local=p@body
                    displacement=np.linalg.norm((local-p)[[0,2]])
                    arch_dynamic=min(arch_dynamic,float(arch_gap-displacement))
                    normal=body[:,1]
                    worst=acos(np.clip(normal[1]*cos(yaw_inner)-abs(normal[0])*sin(yaw_inner),0.,1.))
                    side_dynamic=min(side_dynamic,float(abs(local[1])-inner-lateral_limit(worst)))
        check(arch_dynamic>.001 and side_dynamic>.001,"Inclinaison "+ax)
        details[ax]={"radius_m":round(radius,6),"axial_extent_m":round(float(np.ptp(v[:,1])),6),
            "arch_lower_bound_mm":round(arch_gap*1000,1),"inner_lower_bound_mm":round(inside_gap*1000,1),
            "ackermann_inner_yaw_deg":round(degrees(yaw_inner),4),"ackermann_outer_yaw_deg":round(degrees(yaw_outer),4),
            "ackermann_inner_gap_mm":round(ack_gap*1000,1),"inclined_arch_gap_mm":round(arch_dynamic*1000,1),
            "inclined_inner_gap_mm":round(side_dynamic*1000,1)}
    check(abs(piv["wheelFL"][0]-piv["wheelRL"][0]-meta["wheelbase"])<1.e-8,"Empattement")
    check(abs(piv["wheelFL"][1]-piv["wheelFR"][1]-meta["track"])<1.e-8,"Voie")
    return details

def dot(a,b):
    return np.einsum("ij,ij->i",a,b)

class Ray:
    def __init__(self,triangles,origin):
        # Intersection rayon-triangle double face, réduite aux triangles devant l'observateur.
        groups=[]
        numbers=[]
        for group,t in triangles.items():
            if group=="glazing":continue
            t=t[t[:,:,0].max(axis=1)>origin[0]]
            groups.append(t)
            numbers.extend([group]*len(t))
        t=np.vstack(groups)
        self.names=numbers
        self.edge=t[:,1]-t[:,0]
        self.f=t[:,2]-t[:,0]
        self.q=np.cross(origin-t[:,0],self.edge)
        self.c=np.cross(self.f,origin-t[:,0])
        self.n=np.cross(self.f,self.edge)
        self.t=dot(self.f,self.q)
    def cast(self,direction):
        d=unit(direction)
        det=np.einsum("ij,j->i",self.n,d)
        inv=np.divide(1.,det,out=np.zeros_like(det),where=abs(det)>1.e-14)
        u=np.einsum("ij,j->i",self.c,d)*inv
        v=np.einsum("ij,j->i",self.q,d)*inv
        distance=self.t*inv
        ok=(u>=0)&(v>=0)&(u+v<=1)&(distance>1.e-5)
        if not ok.any():return (None,inf)
        nearest=int(np.argmin(np.where(ok,distance,np.inf)))
        return (self.names[nearest],float(distance[nearest]))

def report_view(fs,meta):
    eye=np.array(meta["cameras"]["driver"])
    ray=Ray(fs,eye)
    sight={}
    for yaw in (-20,-10,0,10,20):
        h=np.array([cos(radians(yaw)),sin(radians(yaw)),0])
        for angle in (0,-3,-5,4,8):
            group,d=ray.cast(h+[0,0,tan(radians(angle))])
            check(group is None,f"Champ masqué par {group}, {yaw}°, {angle}° à {d:.3f} m")
        lo,hi=5.,35.
        for _ in range(13):
            mid=(lo+hi)*.5
            blocked=ray.cast(h-[0,0,tan(radians(mid))])[0] is not None
            if blocked:hi=mid
            else:lo=mid
        sight[str(yaw)]={"pitch_to_obstruction_deg":round(-lo,3),"ground_at_driver_distance_m":round(float(eye[2]/tan(radians(lo))),3)}
    check(sight["0"]["ground_at_driver_distance_m"]<7,"Visibilité du sol")
    dials={}
    for name in ("needleRPM","needleSpeed"):
        p=np.array(meta["pivots"][name])
        target=p-.0096*np.array(meta["needle_axis"])
        g,d=ray.cast(target-eye)
        check(g==name,f"Centre du cadran {name} masqué par {g}")
        dials[name]={"center_visible":True,"range_m":round(d,4)}
    return {"windshield_clear_deg":[-20,20],"horizon_sectors":sight,"instruments":dials}

def main():
    meta=json.loads((CACHE/"auto.json").read_text("utf-8"))
    vs,fs,report=report_assemblage(meta)
    report["wheels"]=report_wheels(vs,meta)
    report["driver"]=report_view(fs,meta)
    (CACHE/"controle.json").write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding="utf-8")
    print(json.dumps(report,indent=2,ensure_ascii=False))
if __name__=="__main__":main()

