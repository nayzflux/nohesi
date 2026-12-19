"""Petites inscriptions géométriques propres au modèle, sans fichiers de police."""
from forme import *
# Tracés de 6 unités sur 10, axe vertical positif vers le haut.
strokes={
   "L":[[(0,10),(0,0),(6,0)]],
   "Y":[[(0,10),(3,5),(6,10)],[(3,5),(3,0)]],
   "O":[[(0,2),(0,8),(1.6,10),(4.4,10),(6,8),(6,2),(4.4,0),(1.6,0),(0,2)]],
   "N":[[(0,0),(0,10)],[(0,9.7),(6,.3)],[(6,0),(6,10)]],
   "F":[[(0,0),(0,10),(6,10)],[(0,5),(5,5)]],
   "6":[[(5.5,9),(4.2,10),(2.1,10),(0,8),(0,1.8),(1.9,0),(4.3,0),(6,1.7),(6,3.8),(4.3,5.4),(1.7,5.4),(0,4)]],
   "9":[[(.6,1),(1.9,0),(4,0),(6,2),(6,8.2),(4.1,10),(1.7,10),(0,8.3),(0,6.2),(1.7,4.6),(4.3,4.6),(6,6)]],
   "1":[[(1,8),(4,10),(4,0)],[(1,0),(6,0)]],
   "2":[[(0,8),(1.6,10),(4.4,10),(6,8),(6,6.7),(0,1),(0,0),(6,0)]],
   "4":[[(4.6,0),(4.6,10),(0,3.5),(6,3.5)]],
   "5":[[(6,10),(0,10),(0,5.6),(4.3,5.6),(6,4),(6,1.8),(4.3,0),(1.7,0),(0,1.6)]],
   "/":[[(0,0),(6,10)]],
   "R":[[(0,0),(0,10),(4.4,10),(6,8.7),(6,6),(4.4,4.8),(0,4.8)],[(2.4,4.8),(6,0)]],
   "K":[[(0,0),(0,10)],[(0,4),(6,10)],[(2,6),(6,0)]],
   "M":[[(0,0),(0,10),(3,4.6),(6,10),(6,0)]],
   "H":[[(0,0),(0,10)],[(0,5),(6,5)],[(6,0),(6,10)]],
   "P":[[(0,0),(0,10),(4.4,10),(6,8.7),(6,6),(4.4,4.8),(0,4.8)]],
   "D":[[(0,0),(0,10),(3,10),(6,7.5),(6,2.5),(3,0),(0,0)]],
   "X":[[(0,0),(6,10)],[(6,0),(0,10)]],
   " ":[]
}
strokes["0"]=strokes["O"]

def text_curved(st,word,map_to,facing,height,space=.997,weight=.151):
    """Text is centred at the mapping's origin. Mitred joints keep the signs crisp."""
    for i,letter in enumerate(word):
        for poly in strokes[letter]:
            p=(a(poly,dtype=float)-[3,5])*.1
            closed=np.linalg.norm(p[-1]-p[0])<1e-8
            if closed:p=p[:-1]
            p[:,0]+=(i-.5*(len(word)-1))*space
            dirs=norm(np.roll(p,-1,axis=0)-p)
            normals=np.column_stack([-dirs[:,1],dirs[:,0]])
            prev=np.roll(normals,1,axis=0)
            if not closed:
                prev[0]=normals[0]
                normals[-1]=prev[-1]
                p[0]-=dirs[0]*weight*.35
                p[-1]+=dirs[-2]*weight*.35
            mean=norm(normals+prev)
            half=weight*.5*mean/np.maximum(np.sum(mean*normals,axis=1,keepdims=True),.55)
            grid(st,[[map_to(*(v*height)) for v in q] for q in (p+half,p-half)],facing,wrapv=closed)

