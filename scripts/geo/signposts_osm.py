"""Reconstruct the controlled direction on the OSM source way, in game metres."""
from collections import Counter,defaultdict
import json
import math
import sys
from signposts_panoramax import WORK

sys.path.insert(0,'.geo/lib')
import osmium

ROADS=set('motorway motorway_link trunk trunk_link primary primary_link secondary secondary_link '
          'tertiary tertiary_link residential unclassified road living_street service'.split())


def local(n):
    return (n.lon-4.83365)*77800,(45.7578-n.lat)*111140


class Register(osmium.SimpleHandler):
    def __init__(self):
        super().__init__()
        self.marker={}
        self.headings=defaultdict(list)

    def node(self,n):
        if not n.tags:
            return
        x,z=local(n)
        if not (-5760<=x<7200 and -5760<=z<7680):
            return
        t=n.tags
        kind=t.get('highway')
        if kind not in ('traffic_signals','stop','give_way'):
            if not t.get('traffic_sign'):
                return
            kind='sign'
        if t.get('traffic_signals') in ('pedestrian_crossing','crossing_only','tram','bus','bicycle'):
            return
        sense=t.get('traffic_signals:direction') or t.get('traffic_sign:direction') or t.get('direction')
        if sense in ('forward','backward'):
            self.marker[n.id]=(kind,x,z,1 if sense=='forward' else -1)

    def way(self,w):
        if w.tags.get('highway') not in ROADS or w.tags.get('motor_vehicle')=='no':
            return
        if w.tags.get('tunnel','no')!='no' or w.tags.get('area')=='yes':
            return
        for i,node in enumerate(w.nodes):
            item=self.marker.get(node.ref)
            if not item:
                continue
            _,x,z,sense=item
            # A node shared by two ways has two possible definitions of
            # forward. Only keep it when their headings agree.
            for step in (1,-1):
                j=i+step
                while 0<=j<len(w.nodes):
                    if not w.nodes[j].location.valid():
                        break
                    X,Z=local(w.nodes[j])
                    dist=math.hypot(X-x,Z-z)
                    if dist>=2 or j in (0,len(w.nodes)-1):
                        if dist>.35:
                            self.headings[node.ref].append(math.atan2(
                                (X-x)*step*sense,(z-Z)*step*sense))
                        break
                    j+=step

    def directions(self):
        for marker,headings in self.headings.items():
            theta=math.atan2(sum(map(math.sin,headings)),sum(map(math.cos,headings)))
            if any(math.cos(a-theta)<.96 for a in headings):
                continue
            kind,x,z,_=self.marker[marker]
            yield [kind,round(x*10),round(z*10),round(theta,5)]


if __name__=='__main__':
    register=Register()
    register.apply_file('.geo/lyon.osm.pbf',locations=True)
    rows=sorted(register.directions())
    WORK.mkdir(exist_ok=True,parents=True)
    (WORK/'directions.json').write_text(json.dumps(rows,separators=(',',':')))
    print(Counter(r[0] for r in rows))
