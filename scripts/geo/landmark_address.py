"""Identify the ordinary CityGML components of multi-building institutions.

Names and locations were checked against the OSM sites listed below and
the official directories. No scene-space offsets or contact exceptions.
An upstream reindex must not silently replace a neighbouring block.
    https://www.auxlazaristeslasalle.fr/contact/
    https://collegialesaintjust.fr/informations-pratiques/
    https://mairie1.lyon.fr/lieu/ecoles-et-instituts-denseignement-superieur/institution-des-chartreux-saint-just
    https://www.leschartreux.com/
"""
from hashlib import sha256
import json

# (tile, model index, signed geometry). An index may package annexes:
# retain *all* original faces, even outside the area occupied by the school.
CAMPUS = {
    # Collégiale Saint-Just, 41 rue des Farges. OSM way 40550808.
    1401: [(-5000,5,'96873bb04b065bd4')],
    # Prépa CPE Saint-Just, 8 place Abbé-Larue. OSM node 14255510503.
    # Includes the adjacent wing between the two courtyards.
    1402: [(-4999,5,'b481da3547d45153'),(-4999,6,'1f61e4d9e8f0d286')],
    # Aux Lazaristes Fourvière, collège 4e/3e and lycée. OSM way 439626404.
    1403: [(-3004,1,'6ea9f66288ac84ac'),(-3004,3,'140fa3b9f220a3dc')],
    # Aux Lazaristes Saint-Jean, collège 6e/5e. OSM node 1425774740.
    1404: [(-3002,20,'7dd374e7037c9e97')],
    # Institution des Chartreux, 58 rue Pierre Dupont. OSM way 675854442.
    # The adjacent Saint-Bruno church has a separate dedicated model, 297.
    1405: [(-4006,10,'dba7f143afa8defc'),(-4007,4,'0014cdff0fe1cdf0'),(-3007,7,'395359f07d1f0a2c')],
    # Aux Lazaristes La Salle, lycée Croix-Rousse, 1 rue Neyret. OSM way 926303377.
    1406: [(-2007,29,'ffc80d69b181d1b6'),(-2007,32,'6b2b6c27117e5a13')]
}


# Additional listed and historic buildings, matching the OSM envelopes.
DISTRICTS = {
    # Saint-Irénée, way 40553093.
    1411: [(-6999,10,'adc7aae4d738f6ca')],
    # Musée Gadagne, historic houses, way 700244364.
    1412: [(-3003,63,'66a8f857c4d855b0')],
    # Notre-Dame Saint-Vincent, way 84629829.
    1414: [(-2005,32,'9db4dfe8eb6b7c7d')],
    # Bon-Pasteur, way 85639095.
    1415: [(-2007,27,'b490b9f452aaada8')],
    # Saint-François de Sales, way 82260098.
    1416: [(-999,38,'7b554ba0f3714dfc')],
    # Loge du Change, way 125782865.
    1417: [(-2004,2,'19bbb0be31502e02')],
    # Saint-Pothin, way 60809446.
    1418: [(3996,18,'d24ddc90775beb7d')],
    # Immaculée Conception, way 60807892.
    1419: [(2999,37,'3e392361bb76ab1d')],
    # Grand Temple, way 62265899.
    1420: [(1998,9,'c43fe3b9d31a52e0')],
    # Saint-Augustin, way 86972629.
    1421: [(-3009,21,'69f0c29f306e42a1')],
    # Maison des Avocats, musée Cinéma et Miniature, node 1421012868.
    1422: [(-3002,43,'ba49f5e233a06bfb'),(-3002,42,'b315dc1741d41fc5'),(-3002,39,'cba3840346d789e9')],
    # Musée de l'Imprimerie et de la Communication graphique, way 62271798.
    1423: [(-4,0,'95d3c2a01db87b7d')],
    # Saint-Polycarpe, way 84631832.
    1424: [(-6,103,'f1111ad663f1de71')],
}

def open_portico(points,indices):
    """Saint-Pothin's six-column portico, filled by the cadastral envelope.

    Topology belongs to the single signed source above. Preserve all old
    boundary vertices and the projected footprint. Inset the doors from
    the temple front, keeping the solid stone base, soffit and both returns.
    The bundled low-detail shell contains the shafts too, even offline.
    """
    import numpy as np
    from collections import Counter

    vertices=list(np.asarray(points).reshape(-1,3)*.1)
    triangles=np.asarray(indices).reshape(-1,3)
    front=triangles[250:258]
    if set(front.ravel())!={0,1,2,3,4,5,8,9,18,19}:
        raise ValueError('Portico topology has changed')
    left,right=vertices[0],vertices[4]
    width=np.linalg.norm(right-left)
    u=(right-left)/width
    inward=np.cross([0.,1.,0.],u)

    def new(u0,y,d):
        vertices.append(left+u*u0+inward*d+[0.,y,0.])
        return len(vertices)-1

    def frame(y):
        return [new(0,y,0),new(width,y,0),new(width,y,8.35),new(0,y,8.35)]

    def edge_counts(faces):
        return Counter(tuple(sorted(pair)) for a,b,c in faces for pair in [(a,b),(b,c),(c,a)])

    low,high=1.46,14.2
    a,b,c,d=frame(low)
    e,f,g,h=frame(high)
    faces=[(0,2,a),(2,b,a),(2,4,b),      # Front plinth
           (1,e,3),(e,f,3),(3,f,5),      # Architrave and gable
           (a,b,c),(a,c,d),              # Floor
           (e,g,f),(e,h,g),              # Soffit
           (d,c,g),(d,g,h),              # Doors and back wall
           (8,0,a),(8,a,d),(8,d,h),(8,h,9),(9,h,e),(9,e,1),
           (4,18,b),(b,18,c),(18,g,c),(18,19,g),(g,19,f),(f,19,5)]
    before,after=edge_counts(front),edge_counts(faces)
    if {a for a,n in before.items() if n==1}!={a for a,n in after.items() if n==1}:
        raise ValueError('Portico seam')
    # Both return shafts and the six front columns use the same order.
    # Fine fluting and capitals are added from these shaft sections later.
    for depth,xs in [(1.48,np.linspace(1.48,width-1.48,6)),(5.39,[1.48,width-1.48])]:
        for x in xs:
            rings=[[new(x+.62*np.cos(a),y,depth+.62*np.sin(a)) for a in np.arange(8)*np.pi/4]
                   for y in (low,high)]
            for j in range(8):
                A,B=rings[0][j-1],rings[0][j]
                D,C=rings[1][j-1],rings[1][j]
                faces.extend([(A,B,C),(A,C,D)])
            for j in range(2,8):
                faces.extend([(rings[0][0],rings[0][j],rings[0][j-1]),
                              (rings[1][0],rings[1][j-1],rings[1][j])])
    points=np.rint(np.asarray(vertices)*10).astype(int).ravel()
    faces=np.vstack([triangles[:250],faces,triangles[258:]])
    return points.tolist(),faces.ravel().tolist()


def groups(source,tile):
    for ident,parts in {**CAMPUS, **DISTRICTS}.items():
        p,f=[],[]
        for key,index,digest in parts:
            bridge,xyz,faces=tile(source,key)[index]
            data=json.dumps([xyz,faces],separators=(',',':')).encode()
            if bridge or sha256(data).hexdigest()[:16]!=digest:
                raise ValueError(f'Stale CityGML record {key}/{index} for landmark {ident}')
            f.extend(i+len(p)//3 for i in faces)
            p.extend(xyz)
        if ident==1418:p,f=open_portico(p,f)
        yield ident,p,f
