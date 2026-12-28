"""Foliage profiles used by bake_atlas.py for small diagnostic cultivars.
Metrically scaled by the caller. The x origin is the petiole, +y grows toward the tip.
Create custom masks and fine vein relief from species-specific radial / axial functions.
"""
import numpy as np
import cv2
from functools import lru_cache
@lru_cache(16)
def profile(name,seed):
    g=np.random.default_rng(14352+seed)
    y,x=np.mgrid[0:256,0:256].astype('f')
    xx=x/128.-1.;yy=1.-(y/255.);eps=1.e-5
    dx=xx+.042*np.sin(yy*5)*np.sin(yy*np.pi)
    stem=(np.abs(dx)<.012)&(yy<=.205)
    rr=np.hypot(dx*.68,yy-.172)
    phi=np.arctan2(dx*.68,yy-.172)
    central=np.exp(-np.abs(dx)*85)
    veins=np.cos((yy-.25*np.abs(dx)**1.23)*42)**20
    ax=abs(dx)
    detail=.021*np.cos(yy*62+dx*21)
    if name=='ginkgo':
        gap=.185*np.exp(-np.abs(phi-.075)*23)
        edge=.785-.09*phi**2+.036*np.cos(6*phi+seed)+.012*np.sin(42*phi)+.017*np.sin(19*phi)
        inside=(rr<edge-gap)&(np.abs(phi)<1.18+.13*np.sin(rr*5))
        veins=np.cos(phi*74+rr*4)**20;central*=.3
        detail=.047*np.sin(phi*13)
    elif name=='maple':
        rz=np.hypot(dx*.80,yy-.30)
        th=np.arctan2(dx*.80,yy-.30)
        inside=(np.abs(dx)<.015)&(yy<.31)
        veins=np.zeros_like(dx)
        for i,a in enumerate((0.,.75,-.75,1.405,-1.405,1.99,-1.99)):
            z=th-a+g.uniform(-.042,.042);r=(.67-abs(a)**2*.099)*g.uniform(.94,1.02)
            k=rz*np.cos(z)/r;p=abs(rz*np.sin(z))
            w=(.145-.019*abs(a))*(.69+.48*np.sin(k*np.pi))*(1.-k*k)*(.95+.084*np.cos(56*k))
            valid=(k>.0)&(k<=1)&(p<w)
            inside|=valid
            veins=np.maximum(veins,np.exp(-p*144)*valid)
        central*=.47
    elif name=='bauhinia':
        # Bilobed orchid-tree leaf; cleft at the apical end, radial venation.
        lobe=((ax-.39)/.542)**2+((yy-.642-.086*ax)/.301)**2
        base=(xx/.89)**2+((yy-.46-.05*ax)/.29)**2
        inside=(lobe<1)|(base<1)
        veins=np.cos(phi*10+.5*np.sin(4*rr))**38
        detail=.021*np.cos(phi*10)
    elif name=='tallow':
        w=np.maximum(.0,np.sin(np.pi*np.clip((yy-.16)/.827,0,1)))**.95
        w*=1.2-.69*yy
        w*=1-.58*np.clip((yy-.70)/.16,0,1)
        inside=(ax<w)&(yy>.16)&(yy<.989)
    elif name=='strap':
        inside=(ax<.77*(np.sin(yy*3.14))**.58)&(yy<.99)
        veins=.24*np.cos(xx*23+yy*3.5)**10
    else:raise KeyError(name)
    a=inside|stem
    bump=.44*central+.19*veins+detail+.05*g.normal(size=dx.shape)
    shine=.68+.19*(1.-ax)+.097*yy+.037*np.sin(31*yy+xx)+bump*.41
    col=np.stack([87*shine,134*shine,65*shine],axis=2)
    h=cv2.GaussianBlur((-.66*ax+.07*yy+bump)*a,(5,5),.9)
    dy,dx=np.gradient(h);n=np.stack([-dx*3,dy*3,np.ones_like(dx)],axis=2)
    n/=np.maximum(.0001,np.linalg.norm(n,axis=2)[...,None])
    return np.dstack((col,(n+1)*127.5,215+shine*20,168+detail*132,yy*0,255*a)).clip(0,255).astype('uint8')
