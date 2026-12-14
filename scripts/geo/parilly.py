"""Survey of the water tower in the Parc de Parilly, Bron.

Run from repository root with python scripts/geo/parilly.py --write.
Sources (the game receives no photos or point cloud):
- OSM way 124814295, © OpenStreetMap contributors (ODbL).
- Métropole de Lyon / CRAIG, 2023 classified LiDAR, tile 8475-65160,
  2023 orthophoto and photomesh sector Tile-141-141-1-1 (Licence Ouverte).
  The orthophoto and mesh were visual cross-checks for the crown, openings,
  concrete finish, path and planted border. The generator needs only LiDAR.
- PLU-H Bron, EBP 8, and Bron Magazine, April 2017, p. 27.
  Published heights differ (45.8 and 53 m). The model uses LiDAR levels.
"""
import argparse
import json
from pathlib import Path
import sys

sys.path[:0]=['scripts','.geo/lib']
from roof_source import RAW, LAMBERT, metres, np, source, block, footprint_key

def points():
    import laspy
    # Invert the Lambert projection locally over the footprint.
    cell=RAW / '8475-65160.laz'
    local=np.array([[5020,3640],[5020,3800],[5180,3640],[5180,3800]])
    grid=metres(local,LAMBERT)
    m=np.linalg.lstsq(grid-grid.mean(0),local-local.mean(0),rcond=None)[0]
    c=local.mean(0)-grid.mean(0)@m
    assert np.abs(grid@m+c-local).max()<.01
    rows=[]
    with laspy.open(cell,laz_backend=laspy.LazBackend.Lazrs) as cloud:
        for p in cloud.chunk_iterator(1000000):
            xy=np.column_stack((p.x,-np.asarray(p.y)))@m+c
            near=np.hypot(*(xy-[5100,3717]).T)<75
            rows.append(np.column_stack((xy[near],np.asarray(p.z)[near],np.asarray(p.classification)[near])))
    return np.concatenate(rows)

def owner():
    tile=21015
    for height,_,_,rings,*_ in block(source('tiles'),tile)[3]:
        x,z=np.mean(np.array(rings[0]).reshape(-1,2),axis=0)*.1
        if height==550 and np.hypot(x-5100,z-3717)<3:
            return dict(tile=tile,handle=footprint_key(rings))
    raise ValueError('Check OSM way 124814295 against latest building stock')


def plants(x,z,r,y):
    # The outer edge of the fence is planted. Keep separated shrubs, not
    # returns from the canopy of the existing woods or the grass itself.
    select=(r>31)&(r<34)
    x,z,y=x[select],z[select],y[select]
    angle=np.arctan2(z,x)
    result=[]
    for a in range(-178,180,4):
        sel=np.cos(angle-np.radians(a))>np.cos(np.radians(1.95))
        if sum(sel)<35:
            continue
        ground,top=np.percentile(y[sel],[15,98])
        if not .6<top-ground<2.6:
            continue
        crown=sel&(y>top-.45)&(y<top+.25)
        if sum(crown)<8:
            continue
        result.append([int(round(10*k)) for k in (x[crown].mean(),z[crown].mean(),top-ground)])
    return result


def survey(p):
    x,z,y,_=p.T
    x=x-5100
    z=z-3717
    # Robust circle fit through the unobstructed upper tank.
    select=(y>249)&(y<255)&(np.hypot(x,z)<17)
    xx,zz=x[select],z[select]
    for _ in range(5):
        design=np.c_[2*xx,2*zz,np.ones_like(xx)]
        dx,dz,s=np.linalg.lstsq(design,xx*xx+zz*zz,rcond=None)[0]
        radius=np.sqrt(s+dx*dx+dz*dz)
        err=np.abs(np.hypot(xx-dx,zz-dz)-radius)
        keep=err<np.quantile(err,.75)
        xx,zz=xx[keep],zz[keep]
    x=x-dx
    z=z-dz
    r=np.hypot(x,z)
    shrubs=plants(x,z,r,y)
    near=r<17
    x,z,r,y=x[near],z[near],r[near],y[near]
    a=np.arctan2(z,x)
    # Detect the rotational period and bearing of the upright supports.
    band=(y>214)&(y<221)&(r>13.8)&(r<15.15)
    peaks={n:np.exp(1j*n*a[band]).mean() for n in range(10,25)}
    count=max(peaks,key=lambda n:abs(peaks[n]))
    phase=np.angle(peaks[count])/count
    local=(a-phase+np.pi/count)%(2*np.pi/count)-np.pi/count
    # Look through the arcade gaps to find the underside of both drums.
    gaps=(abs(r*np.sin(local))>1.3)&(r>13.7)
    lower=gaps&(y>218)&(y<240)
    upper=gaps&(y>242)&(y<253)
    foot=(y>210)&(y<211)&(r>11)&(r<14)
    crown=(y>257)&(y<259)&(r>15)&(r<15.4)
    dome=(r<1.5)&(y>261)
    cap=(r>14.68)&(r<15.15)&(y>245)&(y<250)
    service=(r<13.7)&(y>213.25)&(y<213.8)
    def level(mask,percentile=50):
        return round(float(np.percentile(y[mask],percentile)),2)
    if count!=16 or abs(peaks[count])<.57 or abs(radius-14.1)>.15:
        raise ValueError('Unexpected upper tank or columns')
    return dict(x=round(float(5100+dx),2),z=round(float(3717+dz),2),
                radius=round(float(radius),2),phase=round(float(np.degrees(phase)),2),
                count=count,base=level(foot),lower=level(lower,.5),sill=level(lower,99),
                upper=level(upper,.5),cap=level(cap,99),rim=level(crown),
                dome=level(dome),annex=level(service),plants=shrubs)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args=parser.parse_args()
    data={**owner(),**survey(points())}
    print(data)
    if args.write:
        text=json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False)
        Path('src/map/parilly.js').write_text(
            '// scripts/geo/parilly.py --write. Métropole de Lyon / CRAIG LiDAR 2023 and OSM.\n'
            'export default '+text+'\n',encoding='utf8')


if __name__=='__main__':
    main()
