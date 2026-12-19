"""Générer le véhicule. Python 3.13 + numpy et scipy, hors ligne."""
from forme import *
import coque, roues
import argparse

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--coque",action="store_true",help="Essai sans habitacle dans Cache/auto/essai.")
    parser.add_argument("--essai",action="store_true",help="Tester une version complète dans un sous-dossier.")
    args=parser.parse_args()
    base=CACHE/"essai"/"version" if args.essai else CACHE/"essai" if args.coque else CACHE
    group("body")
    coque.generate()
    roues.generate()
    if not args.coque:
        import interieur
        interieur.generate()
    info=export(base)
    arr_bounds=np.array([entry["bounds"] for entry in info.values()])
    vmin=np.min(arr_bounds[:,0],axis=0)
    vmax=np.max(arr_bounds[:,1],axis=0)
    meta={
        "format":1,
        "mirrors":glaces,
        "units":"m",
        "basis":"ENU: x front, y left, z up. Wheels and steering in absolute vehicle space at rest.",
        "wheelbase":2*coque.AF,
        "track":2*coque.HALFTRACK,
        "wheel_radius":coque.R,
        "wheel_width":.244,
        "pivots":{**roues.WHEEL_PIVOTS,**{g.replace("wheel","brake"):v for g,v in roues.WHEEL_PIVOTS.items()},"steering":[.365,.375,.862],"needleSpeed":[.625,.466,.850],"needleRPM":[.625,.284,.850]},
        "needle_axis":unit([.95,0,-.31224989991991997]).tolist(),"needle_sweep_deg":260,"speed_max_kmh":260,"rpm_max":8000,"steering_axis":unit([.944,0,-.330]).tolist(),
        "cameras":{"driver":[-.08,.375,1.145],"hood":[.946,0,1.013],"chase":[-6.64,0,2.38],"rear":[-2.382,0,.802]},
        "driver_pitch_deg":-4.8,
        "driver_horizontal_fov_deg":95,
        "steering_lock_deg":32.,
        "length":float(vmax[0]-vmin[0]),
        "width":1.916,
        "width_with_mirrors":float(vmax[1]-vmin[1]),
        "roof_height":1.42,
        "height":float(vmax[2]-vmin[2]),
        "bounds":[vmin.tolist(),vmax.tolist()],
        "meshes":info,
        "triangles":sum(item["faces"] for item in info.values()),
        "vertices":sum(item["vertices"] for item in info.values())
    }
    tmp=base/"auto.json.tmp"
    tmp.write_text(json.dumps(meta,indent=2,ensure_ascii=False),encoding="utf-8")
    tmp.replace(base/"auto.json")
    print(f"{len(info)} maillages, {meta['triangles']:,} triangles, {meta['vertices']:,} sommets.")
    for g in sorted(set(k[0] for k in parts)):
        print(g, sum(len(f) for k,items in parts.items() if k[0]==g for _,f,_ in items))
if __name__=="__main__":main()


