"""Construction géoréférencée du Grand Hôtel-Dieu de Lyon."""
from ouvrages import *
SOL={
 'ouest':[168.43,168.63],'galerie':[168.83,168.86,169.,169.17,169.3,169.4],
 'est':[169.48,169.56], 'angle':[169.78],'pan':[169.87],'sud':[169.81]+[167.91]*9,
 'sud3':[167.9,167.83,167.79],'quaiS':[167.74]*11,'pilierS':[167.75],
 'porte':[167.72,167.71,167.69],'pilierN':[167.69],'quaiN':[167.67]*11,'nord3':[167.57,167.57,167.5],
 'nord':[167.52,167.50,167.49,167.47,168.11,168.28,168.5],'panN':[168.65],
 'retourN':[168.34,168.22,168.16]}
def facades(M):
 ailes={}
 for a in AILES:
  style=a.variante
  P=a.plan(M)
  xs=a.positions()
  if style=='porte':
   z,portes=portique(P,xs)
   couverture(P)
  else:z,portes=courante(P,0,P.L,xs,style,SOL[style])
  print(style,'L =',round(P.L,2),'cote',z,flush=True)
  ailes[style]=(P,xs,z,portes)
 return ailes
if __name__=='__main__':
 M=Atelier()
 ailes=facades(M)
 data=extract()
 print('murs',murs(M,data,ailes))
 print('toits',toits(M,data))
 masque=liaison(M,ailes,data)
 finitions(M,ailes,data)
 ecrire_masque(masque)
 M.export()

