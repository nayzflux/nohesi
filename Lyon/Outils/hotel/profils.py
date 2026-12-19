"""Relevés métriques des élévations par projection des points 3D sur le plan de façade."""
from releves import *
from toiture import nuage
from functools import lru_cache
import cv2 as cv
q=extract()['Ground'][1][0][:,:2]
def repere(start,end):
 t=end-start
 L=np.linalg.norm(t);t=t/L
 n=np.array([t[1],-t[0]])
 return L,t,n
@lru_cache(maxsize=48)
def proj(i,j):
 p=nuage()
 a,b=q[i],q[j]
 L,t,n=repere(a,b)
 sel=(p[:,0]>min(a[0],b[0])-32)&(p[:,0]<max(a[0],b[0])+32)&(p[:,1]>min(a[1],b[1])-32)&(p[:,1]<max(a[1],b[1])+32)
 pp=p[sel]; xy=pp[:,:2]-a
 mat=xy@np.column_stack([t,n])
 return np.column_stack([mat[:,0],pp[:,2],mat[:,1],pp[:,3:]])
def masque(i,j):
 p=proj(i,j)
 L,_,_=repere(q[i],q[j])
 x,y,d=p.T[:3]
 sel=(d>-2.25)&(d<2.5)&(x>-.5)&(x<L+.5)&(y<200)
 rows=p[sel]
 print(i,j,round(L,2),len(rows))
 for l,h in [(166,167.9),(168,174),(174,188),(188,195)]:
  valid=rows[(rows[:,1]>l)&(rows[:,1]<h)]
  if len(valid):
   print(l,len(valid),'z',np.quantile(valid[:,1],[.02,.98]).round(2),'d',np.quantile(valid[:,2],[.02,.5,.98]).round(2))
 return rows
def elev(i,j,res=18,top=200):
 rows=masque(i,j)
 L,_,_=repere(q[i],q[j])
 zmin=165
 H,W=round((top-zmin)*res),round((L+2)*res)
 im=Image.new('RGB',(W,H),(15,24,31)); pen=ImageDraw.Draw(im)
 def t(x,z): return round((x+1)*res), round((top-z)*res)
 for x in range(0,int(L)+2,2):
  pen.line([t(x,zmin),t(x,top)],fill='#2b3c4b')
  pen.text(t(x,top),str(x));pen.text(t(x,zmin+.8),str(x))
 for z in range(zmin+1,top):
  pen.line([t(-1,z),t(L+1,z)],fill=('#2b3c4b' if z%5 else '#446478'))
  pen.text(t(-1,z+.35),str(z))
 im=np.asarray(im).copy()
 for x,z,d,*rest in rows:
  u,v=t(x,z)
  value=(255,175,110) if d>.35 else ((198,225,230) if d>-.4 else (99,149,192))
  cv.circle(im,(u,v),1,value,-1)
 Image.fromarray(im).save(CACHE/f'el-{i}-{j}.png')
def profil(i,j,start,end,res=14,top=200,left=26,right=8,name=''):
 rows=proj(i,j)
 rows=rows[(rows[:,0]>start)&(rows[:,0]<end)&(rows[:,2]>-left)&(rows[:,2]<right)&(rows[:,1]<top)]
 zmin=165
 H,W=round((top-zmin)*res),round((left+right)*res)
 im=Image.new('RGB',(W,H),(15,24,31)); pen=ImageDraw.Draw(im)
 def t(d,z): return round((d+left)*res),round((top-z)*res)
 for x in range(-left,right):
  pen.line([t(x,zmin),t(x,top)],fill=('#2b3c4b'if x else '#4c7776'));pen.text(t(x,top),str(x))
 for z in range(zmin+1,top):
  pen.line([t(-left,z),t(right,z)],fill=('#2b3c4b' if z%5 else '#446478'))
  pen.text(t(right-1.6,z+.35),str(z))
 im=np.asarray(im).copy()
 for x,z,d,cls,intensity in rows:
  u,v=t(d,z)
  value=(255,175,110) if cls==6 else ((198,225,230) if cls==2 else (99,149,192))
  cv.circle(im,(u,v),1,value,-1)
 Image.fromarray(im).save(CACHE/f'sect-{i}-{j}{name}.png')
if __name__=='__main__':
 for i,j in [(42,37),(34,33),(32,31),(30,27),(26,25),(24,22)]:
  elev(i,j)
  L,t,n=repere(q[i],q[j])
  profil(i,j,L*.20,L*.50)
 profil(29,28,8,17,res=17,top=228)
 profil(38,37,4,11,res=23)

