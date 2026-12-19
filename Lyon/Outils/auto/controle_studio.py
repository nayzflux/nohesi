"""Vérification géométrique indépendante avec Blender, hors ligne et sans rendu."""
from pathlib import Path
from math import *
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from collections import Counter
import json, sys
import bpy
import numpy as np

if not bpy.app.background:
    raise RuntimeError("Lancer ce contrôle avec Blender en arrière-plan dans un processus distinct.")

BASE=Path(__file__).resolve().parents[2]/"Cache"/"auto"
if "--essai" in sys.argv:BASE=BASE/"essai"/"version"
meta=json.loads((BASE/"auto.json").read_text("utf-8"))
meshes={}
names=[]
for name in meta["meshes"]:
    with np.load(str(BASE/"meshes"/(name+".npz")),allow_pickle=False) as data:
        g=data["group"].item()
        meshes[name]=(g,data["vertices"],data["faces"])
if bpy.data.filepath:
    assert Path(bpy.data.filepath).resolve()==(BASE/"Berline.blend").resolve(),"Fichier inattendu"
    for name,(g,v,f) in meshes.items():
        obj=bpy.data.objects[name]
        assert obj.parent.name==g and obj.parent.parent.name=="Commandes",name
        assert len(obj.data.polygons)==len(f),name
        co=np.empty(v.size,dtype=np.float32)
        obj.data.vertices.foreach_get("co",co)
        mat=np.array(obj.matrix_world)
        world=co.reshape(-1,3)@mat[:3,:3].T+mat[:3,3]
        assert np.allclose(v,world,rtol=0,atol=.000002),name
        assert len(obj.data.color_attributes["Teinte"].data)==len(v),name
    controller=bpy.data.objects["Commandes"]
    controller["Volant_deg"]=134.
    controller["Avance_m"]=.352
    controller["Vitesse_kmh"]=130.
    controller["Regime_tr_min"]=4000.
    controller["Suspension_mm"]=20.
    controller.update_tag()
    bpy.context.view_layer.update()
    assert abs(bpy.data.objects["needleRPM"].rotation_axis_angle[0]-radians(130))<1e-5
    assert abs(bpy.data.objects["needleSpeed"].rotation_axis_angle[0]-radians(130))<1e-5
    for group in ("wheelFL","wheelFR","brakeFL","brakeFR"):
        y=meta["pivots"][group][1]
        d=tan(radians(10))
        angle=atan2(meta["wheelbase"]*d,meta["wheelbase"]+y*d)
        assert abs(bpy.data.objects[group].rotation_euler.z+angle)<1e-5,group
    assert abs(bpy.data.objects["wheelFR"].rotation_euler.y-1)<1e-5
    assert abs(bpy.data.objects["brakeFR"].rotation_euler.y)<1e-5
    assert abs(bpy.data.objects["steering"].rotation_axis_angle[0]-radians(134))<1e-5
    assert abs(bpy.data.objects["wheelRR"].location.z-.372)<1e-5
    print("Réseau de commandes et objets Blender vérifiés après réouverture",flush=True)

def assemble(groups):
    v=[]
    f=[]
    names=[]
    offset=0
    for name,(g,co,tri) in meshes.items():
        if g not in groups:continue
        v.append(co)
        f.append(tri+offset)
        names.extend([name]*len(tri))
        offset+=len(co)
    return np.vstack(v),np.vstack(f),names

fixed,faces,names=assemble(["cabin","body","glazing"])
car=BVHTree.FromPolygons(fixed,faces,all_triangles=True)
def query(q,tri,labels):
    tree=BVHTree.FromPolygons(q,tri,all_triangles=True)
    intersections=car.overlap(tree)
    return Counter(names[i]+" / "+labels[j] for i,j in intersections)
def rotate(v,axis,degrees):
    return v@np.array(Matrix.Rotation(radians(degrees),3,Vector(axis))).T

# Detect when an interior panel protrudes through a window or the upper body skin.
def trim_test():
    v,tri,labels=assemble(["cabin"])
    interior=BVHTree.FromPolygons(v,tri,all_triangles=True)
    stats={}
    for skin in ("glazing_glass","body_carpaint"):
        _,p,t=meshes[skin]
        outer=BVHTree.FromPolygons(p,t,all_triangles=True)
        summary=Counter()
        for i,j in outer.overlap(interior):
            cen=p[t[i]].mean(axis=0)
            if cen[2]<.945 and skin=="body_carpaint":continue
            summary[(labels[j],int(np.floor(cen[0]*5)),int(np.floor(abs(cen[1])*10)),int(np.floor(cen[2]*10)))]+=1
        stats[skin]={"intersections":sum(summary.values()),"sectors":[[k,*[str(x) for x in coords],n] for (k,*coords),n in summary.most_common(24)]}
    return stats
trim=trim_test()
issues={}
wheel_tests=0
for ax in ("FL","FR","RL","RR"):
    p=np.asarray(meta["pivots"]["wheel"+ax])
    v,t,l=assemble(["wheel"+ax,"brake"+ax])
    d=tan(radians(meta["steering_lock_deg"]))
    length=meta["wheelbase"]
    lock=degrees(atan2(length*d,length-abs(p[1])*d))
    outer=degrees(atan2(length*d,length+abs(p[1])*d))
    steer_options=(-lock,-32,-outer,0,outer,32,lock) if ax.startswith("F") else (0,)
    for steer in steer_options:
        for lift in (-.03,0.,.03):
            q=rotate(v-p,(0,0,1),steer)+p+np.asarray([0,0,lift])
            bad=query(q,t,l)
            if bad:issues[f"{ax} {steer}° {lift:+.2f} m"]=dict(bad)
            wheel_tests+=1

control_tests=0
for part in ("steering","needleRPM","needleSpeed"):
    p=np.array(meta["pivots"][part])
    v,t,l=assemble([part])
    ax=meta["steering_axis" if part=="steering" else "needle_axis"]
    angles=range(0,360,30) if part=="steering" else range(0,261,20)
    for angle in angles:
        q=rotate(v-p,ax,angle)+p
        bad=query(q,t,l)
        if bad:issues[f"{part} {angle}°"]=dict(bad)
        control_tests+=1
summary={"blend_reopened":bool(bpy.data.filepath),"wheel_positions":wheel_tests,"steering_and_instrument_positions":control_tests,"overlaps":issues,"trim":trim}
print(json.dumps(summary,indent=2,ensure_ascii=False),flush=True)
(BASE/"controle_studio.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding="utf-8")
if issues:raise ValueError("Intersections des équipements mobiles à examiner")
if any(x["intersections"] for x in trim.values()):raise ValueError("Intersections des garnitures avec les vitrages ou la tôle haute")

