"""V20 palm atlas generator, stand-alone Python with numpy and Pillow.
Take the three original CC0 1k palm_tree_bark maps from PalmSources.json in
$PALM_SOURCES, or use the cached originals in work/v20/palms. Does not access the network.
"""
from pathlib import Path
import json, hashlib, os
import numpy as np
from PIL import Image

D=Path(__file__).resolve().parent
ROOT=D.parent
W=Path(os.environ.get("PALM_SOURCES",ROOT.parent/"work/v20/palms"))
T=ROOT/"Textures"
T.mkdir(exist_ok=True)
manifest=W/'palm_tree_bark.json'
if manifest.is_file():
    meta=json.loads(manifest.read_text('utf-8-sig'))
    maps={k:meta[k]['1k']['jpg'] for k in ('Diffuse','nor_gl','arm')}
else:
    maps=json.loads((D/'PalmSources.json').read_text('utf8'))['bark']['maps']

def get(name):
    row=maps[name]
    path=W/row['url'].split('/')[-1]
    payload=path.read_bytes()
    assert len(payload)==row['size'] and hashlib.md5(payload).hexdigest()==row['md5']
    row['sha256']=hashlib.sha256(payload).hexdigest()
    return np.array(Image.open(path).convert('RGB')).astype(np.float32)

def save(a,name):
    Image.fromarray(np.clip(a+.5,0,255).astype(np.uint8)).save(T/name,quality=92,subsampling=0,optimize=True)

def normalize(a):
    return a/np.maximum(np.linalg.norm(a,axis=-1,keepdims=True),1.e-6)

def sampler(im):
    """Remove the dark repeat-prone gouge from the left by borrowing clean bark on the same ring."""
    f=np.zeros((2048,1024,1),np.float32)
    y,x=np.mgrid[:2048,:1024]
    f[...,0]=np.clip((.27-x/1024)*28,0.,1.)*np.clip((.247-np.abs(y/2048-.501))*39,0.,1.)*np.clip(x/41,0.,1.)
    tex=im*(1-f)+np.roll(im,-512,axis=1)*f
    # Leave 14 pixels of horizontal seam padding. V tiles, U is baked once round the trunk.
    xs=np.rint((np.arange(1024)-14)*1024/996).astype(int)%1024
    return tex[:,xs,:]

def bark():
    diff=sampler(get('Diffuse'))
    n=sampler(get('nor_gl'))/127.5-1
    orm=sampler(get('arm'))
    y=np.mgrid[:2048].astype(np.float32)[:,None,None]
    # Warm fibrous Livistona, then the cooler smoother shaft of Roystonea.
    fan=diff*[.754,.695,.647]
    royal=diff*.67 + np.array((56.,59.,62.))
    save(np.hstack((fan,royal)),'PalmBark_Base.jpg')
    nf=normalize(n*[.90,.90,1])
    nr=normalize(n*[.55,.55,1])
    save((np.hstack((nf,nr))+1.)*127.5,'PalmBark_NormalGL.jpg')
    orm[...,2]=0
    orm[...,1]=np.clip(orm[...,1]*.73+58,118,216)
    royal=orm.copy()
    royal[...,1]=royal[...,1]*.77+24
    royal[...,0]=.65*royal[...,0]+255*.35
    save(np.hstack((orm,royal)),'PalmBark_ORM.png')

def ramp(z):
    z=np.clip(z,0,1)
    return z*z*(3.-2.*z)

def leaves():
    """Parallel longitudinal venation. 6 leaf lanes, one rachis, one striated crownshaft."""
    rng=np.random.default_rng(280432)
    n=1024
    tiles=[(53,102,54),(66,114,54),(94,130,52),(128,153,71),(98,117,40),(77,105,41),(151,157,72),(103,145,60)]
    al=np.zeros((n,n,3),np.float32)
    norm=al.copy()
    orm=al.copy()
    for k,tint in enumerate(tiles):
        size=100 if k!=7 else 324
        y,x=np.mgrid[:n,:size].astype(np.float32)
        u=np.clip((x-10)/(size-20),0.,1.)*2.-1.
        v=np.clip((1012.-y)/1000.,0.,1.)
        theta=rng.uniform(0,6)
        wave=u+.011*np.sin(9*v+theta)*(1-u*u)+.005*np.sin(15*v)
        cell=rng.normal(0,1,(n,size)).astype(np.float32)
        f=np.sin(wave*58+theta)+.54*np.sin(wave*177+theta)+.27*np.sin(wave*232+2.*theta)
        ribs=np.exp(-np.square(wave/.045))
        fine=.04*f+.017*cell+.028*np.sin(wave*12+theta)*np.cos(v*4+theta)
        stripe=np.interp(x,np.arange(size),rng.uniform(-1.,1.,size)).astype(np.float32)
        brightness=(.82+.16*ramp(v*2.)+.051*v+.04*np.sin(v*7+theta)+fine+.023*stripe)
        if k==7:
            # Transition from the pale collar to the waxy green sheath.
            collar=ramp((.125-v)*8.0)
            wave=u+.038*v+.006*np.sin(v*8)
            streak=.075*np.sin(wave*15)+.022*np.cos(wave*39)+.019*np.sin(wave*79)
            brightness=.86+.19*v+.018*f+streak+.026*stripe+.011*cell
            color=brightness[...,None]*np.array(tint)
            color=color*(1-collar[...,None])+np.array((192.,185.,140.))*collar[...,None]
            h=.079*f+.088*np.sin(wave*31)+.11*stripe+.026*cell
            rough=120+10*f+8*stripe+8*cell
            occl=235+5*f+6*cell
        else:
            sun=ramp((v-.73)*4.)
            dry=ramp((v-.80+.03*np.sin(wave*5.4+.18*cell))*6.3) if k in (4,5) else np.zeros_like(u)
            if k==5: dry*=.57
            brightness+=ribs*.17-.043*np.abs(wave)+sun*.029
            color=brightness[...,None]*np.array(tint)
            color+=ribs[...,None]*np.array((35.,26.,4.))
            color=color*(1.-dry[...,None])+dry[...,None]*(.96+fine[...,None])*np.array((182.,142.,71.))
            h=.147*f+1.68*ribs+.052*cell+.125*stripe
            rough=150+fine*126-17*ribs+12*stripe+dry*28-10*v
            occl=221+19*v+5*f+16*ribs+5*cell
        dy,dx=np.gradient(h)
        packed_n=normalize(np.stack((-dx,dy,np.ones_like(dx)),axis=-1))
        sl=np.s_[:,100*k:100*k+size]
        al[sl]=color
        norm[sl]=(packed_n+1.)*127.5
        orm[sl]=np.stack((occl,rough,np.zeros_like(occl)),axis=-1)
    save(al,'PalmLeaf_Base.jpg')
    save(norm,'PalmLeaf_NormalGL.jpg')
    save(orm,'PalmLeaf_ORM.png')

if __name__=="__main__":
    bark()
    leaves()
    notes={'bark':dict(page='https://polyhaven.com/a/palm_tree_bark',license='https://polyhaven.com/license',credit='Palm Tree Bark, Dimitrios Savva & Rico Cilliers, Poly Haven, CC0',maps=maps),
    'leaf':'Original seamless longitudinal vein and crownshaft shading. PalmAtlas.py, procedural synthesis. No alpha sheets.',
    'morphology':{'Livistona chinensis':['https://www.nparks.gov.sg/florafaunaweb/flora/2/6/2649','https://edis.ifas.ufl.edu/publication/ST365/pdf'],'Roystonea regia':['https://www.nparks.gov.sg/florafaunaweb/flora/2/6/2682']}}
    (D/'PalmSources.json').write_text(json.dumps(notes,indent=2),encoding='utf8')
    print('V20 Palm textures',[(f.name,f.stat().st_size) for f in sorted(T.glob('Palm*'))])
