"""Separate a ramp from the bore it will join, until both are level."""
from collections import defaultdict
import numpy as np


def portal_offsets(data,alt,merges):
    x,z,_,X,Z,_,s,length,width,route,order,_,serial,*_=data.T
    indices=serial.astype(int)
    rise=(alt[indices+1]-alt[indices])/length
    dx,dz=(X-x)/length,(Z-z)/length
    choices=defaultdict(list)
    for i,j in sorted(merges):
        if route[i]==0 or order[j]!=0 or dx[i]*dx[j]+dz[i]*dz[j]<.97:
            continue
        # Probe the entire shared length, not only the ends of the ribbons.
        for along in np.linspace(0,length[i],int(np.ceil(length[i]))+1):
            u,v=x[i]+along*dx[i]-x[j],z[i]+along*dz[i]-z[j]
            t=u*dx[j]+v*dz[j]
            if not 0<=t<=length[j]:continue
            h=alt[indices[j]]+rise[j]*t-alt[indices[i]]-rise[i]*along
            side=v*dx[j]-u*dz[j]
            if not (1.2<h<4.6 and .2<abs(side)<width[i]+width[j]):continue
            # Reserve space for the liner and the shoulder.
            amount=width[i]+width[j]+1.65-abs(side)
            choices[int(route[i])].append((s[i]+along,np.copysign(amount,side)))
    offsets={}
    for rid,controls in choices.items():
        positions,amounts=np.array(controls).T
        if np.ptp(positions) < 5 or amounts.min()*amounts.max()<0:continue
        ways=np.flatnonzero(route==rid)
        values=[]
        for k in ways[1:]:
            if order[k]>=0 or order[k]!=order[k-1]:continue
            # Ease in and out over the run, pinning both portal ends.
            fade=np.clip((np.abs(s[k]-positions)-8)/32,0,1)
            offset=np.max(np.abs(amounts)*(1-fade*fade*(3-2*fade)))
            offset*=np.sign(amounts[0])*min(1,(s[k]-s[ways[0]])/32,
                                            (s[ways[-1]]+length[ways[-1]]-s[k])/32)
            if abs(offset)<.01:continue
            values.append([int(k-ways[0]),round(-offset*dz[k],3),round(offset*dx[k],3)])
        if values:offsets[rid]=values
    return offsets
