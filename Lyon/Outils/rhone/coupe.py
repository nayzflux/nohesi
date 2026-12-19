"""Coupes métriques du nuage laser pour dénombrer et contrôler les marches."""
from profils import *
from decoupes import axes
import cv2

def section(a,origin,ex,ey,lo,hi,ss,name,px=22,dy=.8):
    n=len(ss)
    ex,ey=unit(np.asarray(ex)),unit(np.asarray(ey))
    p=(a[:,:2]-origin)
    z=a[:,2]
    x=p@ex; y=p@ey
    h=round(14*px)
    w=round((hi-lo)*px)
    result=np.zeros((n*h,w,3),np.uint8)
    for i,s in enumerate(ss):
        im=result[i*h:(i+1)*h]
        for j in range(lo,hi):
            color=(50,40,40) if j%5 else (90,90,90)
            u=round((j-lo)*px)
            cv2.line(im,(u,0),(u,h),color)
            if j%5==0:cv2.putText(im,str(j),(u,h-3),0,.38,(200,210,210))
        for j in range(162,175):
            v=round((175-j)*px)
            cv2.line(im,(0,v),(w,v),(48,42,38))
            if j%2==0:cv2.putText(im,str(j),(1,v),0,.38,(190,190,190))
        b=(abs(y-s)<dy)&(x>lo)&(x<hi)&(z>161.)&(z<175.)
        u=np.round((x[b]-lo)*px).astype('i4').clip(0,w-1)
        v=np.round((175-z[b])*px).astype('i4').clip(0,h-1)
        for ii,jj,k in zip(u,v,a[b,3]):
            cv2.circle(im,(ii,jj),1,(100,230,255) if k==2 else (170,130,80),-1)
        cv2.putText(im,'s='+str(s),(8,15),0,.45,(200,200,200))
    cv2.imwrite(str(OUT/(name+'.png')),result)
def frame(name):
    ori,ex,bounds=axes[name];ex=unit(np.array(ex));ey=np.array([-ex[1],ex[0]])
    return np.array(ori),ex,ey
if __name__=='__main__':
    a=Survey().raw
    for name,lo,hi,ss,px in [
        ('est-1',-30,40,[5,39,73,93],18),
        ('est-2',-35,40,[10,43,82,111],17),
        ('est-sud',-25,40,[5,30,61,78],20),
        ('ouest',-5,25,[-5,11,26,34],33),
        ('ouest-nord',-4,5,[12,29,60],40),
    ]:section(a,*frame(name),lo,hi,ss,'c-'+name,px)
