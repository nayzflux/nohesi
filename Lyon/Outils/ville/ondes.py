"""Normale périodique de l'eau en repère tangent DirectX."""
from pathlib import Path
import cv2,numpy as np
rng=np.random.default_rng(42)
n=1024
y,x=np.mgrid[0:n,0:n]/n
a=np.zeros_like(x)
for f,amp in [(6,.15),(13,.11),(26,.08),(45,.045),(90,.015),(160,.007)]:
    for _ in range(10):
        u,v=np.round(rng.normal(0,f/2)),np.round(rng.normal(f,f/2))
        a+=amp*np.cos(2*np.pi*(u*x+v*y)+rng.uniform(0,6.28))
grad=np.dstack([(np.roll(a,1,i)-np.roll(a,-1,i)) for i in [1,0]]+[np.ones_like(a)])
norm=grad/np.linalg.norm(grad,axis=2,keepdims=True)
out=Path(__file__).resolve().parents[2]/'Cache'/'ville'/'T_Courant_N.png'
out.parent.mkdir(parents=True,exist_ok=True)
assert cv2.imwrite(str(out),np.rint((norm[:,:,::-1]+1)*127.5).astype('u1'))

