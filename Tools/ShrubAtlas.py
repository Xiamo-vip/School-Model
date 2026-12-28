"""Offline geometry-texture packer for the V20 shrub PBR set.
Run with workstation Python/numpy/Pillow/opencv. Runtime shrub.py needs no external Python dependencies.
Example: python hanjiang_v20/Tools/ShrubAtlas.py
Expects 2k sources as catalogued by ShrubSources.json, relative to the project root.
"""
from pathlib import Path
from functools import lru_cache
import json, hashlib, os
import numpy as np
from PIL import Image
import cv2 as cv

HOME = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parents[1] / "Textures"
REF = HOME / "work/v20/shrub"
OLD = HOME / "work/v14/assets"
SOURCES = Path(__file__).with_name("ShrubSources.json")
SOURCE_DIR = os.environ.get('SHRUB_SOURCES')
N, P = 256, 12
Y, X = np.mgrid[:N, :N].astype('float32')
U = np.clip((X - P + .5)/(N-P*2), 0, 1)
V = np.clip(1 - (Y - P + .5)/(N-P*2), 0, 1)
ATLAS = np.empty((3,4*N,4*N,3), np.uint8)
RNG = np.random.default_rng(20260)
RAW = {}
PH = 'https://polyhaven.com/a/'
def read(p, gray=False):
    return np.asarray(Image.open(p).convert('L' if gray else 'RGB'))

@lru_cache(maxsize=5)
def source(name):
    is04 = name=='shrub_04'
    root = REF if is04 else OLD / name / 'textures'
    manifest = REF / 's04.json' if is04 else OLD / (name+'.json')
    if SOURCE_DIR:
        root = Path(SOURCE_DIR)
        saved = json.loads(SOURCES.read_text('utf-8-sig'))['source'][name]['files']
    else:
        data = json.loads(manifest.read_text('utf-8-sig'))
    maps = {}
    files = []
    for key in ('diff','nor_gl','arm','opacity' if name=='periwinkle_plant' else 'alpha'):
        ext = 'png' if key in ['opacity','alpha'] else 'jpg'
        p = root / f'{name}_{key}_2k.{ext}'
        blob = p.read_bytes()
        md5 = hashlib.md5(blob).hexdigest()
        # Check against the original Poly Haven file manifest, not a generated checksum.
        if SOURCE_DIR:
            candidates = [i for i in saved if i['md5']==md5 and i['sha256']==hashlib.sha256(blob).hexdigest()]
        else:
            candidates = [i for i in data['gltf']['2k']['gltf']['include'].values() if i.get('md5')==md5]
            candidates += [m['2k'][ext] for m in data.values() if isinstance(m,dict) and '2k' in m and ext in m['2k'] and m['2k'][ext].get('md5')==md5]
        if not candidates:
            raise ValueError(f'No matching source checksum for {p}')
        files.append(dict(url=candidates[0]['url'], md5=md5, sha256=hashlib.sha256(blob).hexdigest()))
        maps[key] = read(p,ext=='png')
    RAW[name] = dict(page=PH+name, license='CC0', files=files, fresh=is04)
    return maps

def sample(im,x,y):
    return cv.remap(im, np.float32(x), np.float32(y), cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE).astype('float32')

def normal(im,xx,yy,rot=0,scale=1.0):
    n = sample(im,xx,yy) / 127.5 - 1
    xt,yt = n[...,0].copy(),n[...,1].copy()
    c,s = np.cos(rot), np.sin(rot)
    n[...,0]=(c*xt-s*yt)*scale
    n[...,1]=(s*xt+c*yt)*scale
    n[...,2]=np.maximum(.2,n[...,2])
    n /= np.maximum(.1,np.linalg.norm(n,axis=-1,keepdims=True))
    return (n+1)*127.5

def store(i,col,n,orm):
    y,x = i//4*N,i%4*N
    orm[...,2]=0
    ATLAS[:,y:y+N,x:x+N,:]=np.clip([col,n,orm],0,255).round().astype(np.uint8)

def leaf(i, name, start, end, tint):
    """Warp a masked, rotated CC0 leaf to an opaque 6-point mesh with a folded central rib."""
    src=source(name)
    x0,y0=np.array(start)*4
    x1,y1=np.array(end)*4
    dx,dy=x1-x0,y1-y0
    length=np.hypot(dx,dy)
    a,b=-dy/length,dx/length
    # Trace the actual leaf contour perpendicular to its midrib. Discard petiole and border pixels.
    t,z=np.mgrid[.016:.992:241j, -length*.45:length*.45:221j]
    mask=sample(src['alpha'],x0+dx*t+a*z,y0+dy*t+b*z)>154
    rows=[]
    for row, zz in zip(mask,z):
        ranges=np.diff(np.r_[0,row.astype('int32'),0])
        intervals=[(zz[l],zz[r-1]) for l,r in zip(np.nonzero(ranges==1)[0],np.nonzero(ranges==-1)[0])]
        if not intervals:
            rows.append((0.,0.))
        else:
            rows.append(min(intervals,key=lambda iv:abs((iv[0]+iv[1])*.5)-.18*(iv[1]-iv[0])))
    left,right=np.transpose(rows)
    wh=(right-left)
    usable=np.where(wh>wh.max()*.23)[0]
    if not len(usable):
        raise RuntimeError('failed leaf scan')
    f0,f1=t[usable[[0,-1]],0]
    v=f0+(f1-f0)*V
    l,r=(np.interp(v,t[:,0],ar) for ar in (left,right))
    # UV widths: 0 at apex/base and full across the widest span
    geo=np.minimum(1.,np.minimum(V/.30,(1-V)/.32))
    bias=(r+l)*.5
    off=bias+np.clip((U-.5)/np.maximum(.012,geo),-.485,.485)*(r-l)*.95
    xx,yy=x0+v*dx+off*a,y0+v*dy+off*b
    col=sample(src['diff'],xx,yy)
    n=normal(src['nor_gl'],xx,yy,np.arctan2(b,a),.87)
    orm=sample(src['arm'],xx,yy)
    orm[...,0]=np.clip(orm[...,0],125,255)*(.76+.24*V)
    orm[...,1]=np.clip(orm[...,1],106,183)
    mid=np.median(col[geo>.9],axis=0)
    light=(col.mean(axis=2)+5)/(mid.mean()+5)
    # Preserve interveinal mottling from the scan; modulate exposure for young/old leaves.
    col=(.63*light[...,None]+.37*col/np.maximum(12,mid))*tint
    col*= (.79+.26*V[...,None])*(.88+.12*orm[...,0,None]/255)
    store(i,col,n,orm)

def corolla(i,tint):
    """Retain the CC0 petal veins and tissue normals, give petals an azalea-like maculated throat."""
    data=source('periwinkle_plant')
    x,y=(U-.5)*2,(V-.5)*2
    a=np.arctan2(y,x)
    r=np.hypot(x,y)
    petal=(a-np.pi*.5+np.pi*.2)%(np.pi*.4)-np.pi*.2
    # Re-use a large scanned petal in 5 sectors to avoid black interpolation beyond the star's sinuses.
    angle=2.185+petal*.48
    l=7+209*np.minimum(1.,r*.98)
    xx,yy=207.4*4+l*np.cos(angle),184.8*4-l*np.sin(angle)
    c=sample(data['diff'],xx,yy)
    n=normal(data['nor_gl'],xx,yy,a-angle,.72)
    orm=sample(data['arm'],xx,yy)
    col=(.33+.67*c.mean(axis=2,keepdims=True)/149)*np.array(tint)
    col*=np.clip((.74+.3*r+.09*np.cos(petal*6))[...,None],.67,1.12)
    # Dark flecks on the upper lobe are part of the material, never separate flat decals.
    for k in range(45):
        tx=RNG.normal(0,.122)
        ty=RNG.uniform(.14,.64)
        d=((x-tx)**2+((y-ty)*.76)**2)/RNG.uniform(.009,.025)**2
        col*=1.-np.exp(-d[...,None])*[.33,.65,.55]
    col=np.where((r<.085)[...,None],(252,197,89),col)
    orm[...,0]=np.maximum(orm[...,0],140)*np.minimum(1,.67+r)
    orm[...,1]=np.clip(orm[...,1],134,205)
    store(i,col,n,orm)

def wood():
    data=source('searsia_lucida')
    x,y=4*(348+138*U),4*(493-390*V)
    store(15,sample(data['diff'],x,y)*[1.02,.88,.72],normal(data['nor_gl'],x,y,0,.87),sample(data['arm'],x,y))

if __name__=='__main__':
    for i,(name,base,tip,tint) in enumerate([
        ('shrub_04',(219,460),(216,360),(63,100,51)),
        ('shrub_04',(151,442),(147,330),(75,109,48)),
        ('shrub_04',(72,153),(108,52),(57,99,48)),
        ('shrub_03',(89,306),(84,165),(78,116,57)),
        ('shrub_04',(311,446),(291,350),(108,143,59)),
        ('shrub_04',(219,460),(216,360),(92,132,60)),
        ('shrub_04',(151,442),(147,330),(135,158,59)),
        ('shrub_03',(313,449),(303,314),(125,157,75)),
        ('shrub_04',(311,446),(291,350),(43,85,46)),
        ('shrub_04',(72,153),(108,52),(45,91,52)),
        ('shrub_04',(219,460),(216,360),(51,93,56)),
        ('shrub_04',(151,442),(147,330),(48,78,41))]):
        leaf(i,name,base,tip,np.array(tint))
    corolla(12,(233,82,108))
    corolla(13,(253,217,218))
    corolla(14,(234,74,66))
    wood()
    OUT.mkdir(parents=True,exist_ok=True)
    for data,filename in zip(ATLAS,('Shrub_BC.jpg','Shrub_N.png','Shrub_ORM.png')):
        Image.fromarray(data).save(OUT / filename,quality=95,subsampling=0,optimize=True)
    meta=dict(license='https://polyhaven.com/license',source=RAW,
        notes='CC0 texture samples only. Original V20 procedural meshes and UVs. No third-party meshes. See ShrubGuide.md')
    Path(__file__).with_name('ShrubSources.json').write_text(json.dumps(meta,indent=2),encoding='utf8')
    print('Packed',list(RAW))
