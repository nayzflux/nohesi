"""Contrôle du sens vertical aux croisements de deux axes qui ne partagent pas de nœud."""
import csv,json,io
import numpy as np
import shapely as sh
from collecte import C,atomic,save

def elevation(road,line,point):
    points=np.array(road['points'])
    station=np.r_[0,np.cumsum(np.linalg.norm(np.diff(points[:,:2],axis=0),axis=1))]
    return float(np.interp(line.project(point),station,points[:,2]))

def croiser(roads):
    lines=np.array([sh.LineString(r['points']) for r in roads])
    pairs=sh.STRtree(lines).query(lines,predicate='crosses').T
    for i,j in pairs:
        if i>=j:continue
        if roads[i]['level']<roads[j]['level']:i,j=j,i
        r,s=roads[i],roads[j]
        g=lines[i].intersection(lines[j])
        for pt in sh.get_parts(g):
            if pt.geom_type!='Point':continue
            if (r['from'] in (s['from'],s['to']) and np.linalg.norm(np.asarray(r['points'][0][:2])-np.array([pt.x,pt.y]))<.01 or
                r['to'] in (s['from'],s['to']) and np.linalg.norm(np.asarray(r['points'][-1][:2])-np.array([pt.x,pt.y]))<.01):continue
            h=elevation(r,lines[i],pt)
            l=elevation(s,lines[j],pt)
            yield dict(x=round(pt.x,2),y=round(pt.y,2),index1=int(i),index2=int(j),
                       route1=r['name'],route2=s['name'],id1=r['id'],id2=s['id'],niveau1=r['level'],niveau2=s['level'],
                       h1=round(h,3),h2=round(l,3),ecart_m=round(h-l,3))

def verifier():
    roads=json.loads((C/'reseau.json').read_bytes())['roads']
    rows=list(croiser(roads))
    rows.sort(key=lambda r:r['ecart_m'])
    text=io.StringIO()
    writer=csv.DictWriter(text,fieldnames=rows[0].keys(),delimiter=';',lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
    atomic(C/'croisements.csv',text.getvalue().encode('utf-8-sig'))
    distinct=[r for r in rows if r['niveau1']!=r['niveau2']]
    d=np.array([r['ecart_m'] for r in distinct])
    stats=dict(total=len(rows),same_level=len(rows)-len(d),different_level=len(d),inverted=int((d<0).sum()),
               below_250cm=int((d<2.5).sum()),below_350cm=int((d<3.5).sum()),
               interval_m=np.percentile(d,[0,1,5,50,95,99,100]).round(3).tolist())
    print(stats)
    for r in distinct[:8]:print(r['index1'],r['index2'],r['route1'],r['route2'],r['ecart_m'],r['niveau1'],r['niveau2'])
    save(C/'statistiques-croisements.json',stats)

if __name__=='__main__':verifier()

