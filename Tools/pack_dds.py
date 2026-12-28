"""Hanjiang V20: optional GPU-native DDS materials. GLBs and Blender images are never modified.
Use 'python -B Tools/pack_dds.py --out Variants/DDS' with numpy, Pillow, opencv-python-headless,
ispc_texcomp==1.0.1. The output folder is created if missing. Never overwrites a different DDS file.
DX10 texture arrays: split atlas cells first so mip filters cannot cross chart boundaries.
Layout: each slice has its full set of mips, largest to smallest. OpenGL-style tangent Y.
"""
from pathlib import Path
from functools import lru_cache
import json,sys,math,hashlib,struct,time,argparse,os,collections
V=Path(__file__).resolve().parent.parent;T=V/'Textures';G=V/'Game'
codec=V.parent/'work/v20/codec'
if codec.is_dir():sys.path.insert(0,str(codec))
import numpy as np
from PIL import Image
import cv2
import ispc_texcomp as ic
cv2.setNumThreads(1)
@lru_cache(None)
def sha(path):
    with path.open('rb')as h:return hashlib.file_digest(h,'sha256').hexdigest()
def read(path):return json.loads(path.read_bytes())
def publish(path,data):
    b=data if isinstance(data,bytes)else (json.dumps(data,indent=1,ensure_ascii=False,allow_nan=False)+'\n').encode()
    if path.exists():
        if path.read_bytes()!=b:raise ValueError('Choose a fresh DDS output: '+str(path))
        return
    tmp=path.with_suffix('.part')
    with tmp.open('xb')as h:h.write(b)
    os.replace(tmp,path)
def size(n):return ((n+3)//4)**2*16
def header(n,layers,fmt,a):
    count=n.bit_length()
    flags=0x000A1007 # pitch: top-level linear size, count includes tail
    fields=[124,flags,n,n,size(n),0,count]+[0]*11
    fields+=[32,4,0x30315844,0,0,0,0,0,0x401008,0,0,0,0]
    fields+=[fmt,3,0,layers,a]
    return struct.pack('<4s36I',b'DDS ',*fields)
def encode(pix,fmt,profile=None):
    n=len(pix);w=max(4,n)
    if n<4:pix=np.pad(pix,((0,w-n),(0,w-n),(0,0)),'edge')
    if fmt==83:
        # ISPC BC5 reads RG8 (two bytes/texel), not four. Guard wrapper backing length.
        raw=np.ascontiguousarray(pix[:,:,:2]).tobytes()+bytes(w*w*2)
        data=ic.compress_blocks_bc5(ic.RGBASurface(raw,w,w,w*2))
    else:
        img=ic.RGBASurface(pix.tobytes(),w,w,w*4)
        data=ic.compress_blocks_bc7(img,ic.BC7EncSettings.from_profile(profile or 'basic'))
    assert len(data)==size(n)
    return data
def decode(data,n,fmt):
    is5=fmt==83
    return np.array(Image.frombytes('RGB' if is5 else 'RGBA',(max(4,n),)*2,data,'bcn',5 if is5 else 7))[:n,:n]
def sat(x):return np.minimum(1,np.maximum(0,x))
def unorm(x):return np.rint(sat(x)*255).astype(np.uint8)
X=np.arange(256,dtype=np.float32)/255
LINEAR=np.where(X<=.04045,X/12.92,((X+.055)/1.055)**2.4)
def srgb(x):return unorm(np.where(x<=.0031308,12.92*x,1.055*np.maximum(0,x)**(1/2.4)-.055))
def unit(x):return x/np.maximum(np.sqrt((x*x).sum(axis=2,keepdims=True)),1e-8)
def half(x):
    m=len(x)//2
    return cv2.resize(x,(m,m),interpolation=cv2.INTER_AREA)
def RGB(file):
    with Image.open(T/file) as p:return np.array(p.convert('RGBA'))
def mag(p):return p.astype('f')/255
def getimg(file,cell=None,alpha=None):
    a=RGB(file)
    if alpha:
        ss=RGB(alpha)[:,:,0];m=len(ss)//4;n=len(a)//4
        assert ss.shape==(m*4,m*4)
        # Upsample the 1K thickness map within each chart, never across the 4x4 atlas.
        for u in range(4):
            for v in range(4):
                a[u*n:u*n+n,v*n:v*n+n,3]=cv2.resize(ss[u*m:u*m+m,v*m:v*m+m],(n,n),interpolation=cv2.INTER_LINEAR)
    if cell is None:return a
    return cellAt(a,cell)
def cellAt(sheet,index):
    y,x=divmod(index,4)
    return np.ascontiguousarray(sheet[y*512:(y+1)*512,x*512:(x+1)*512])
def sample(a,k):
    return cv2.resize(mag(a),(len(a)*k,)*2,interpolation=cv2.INTER_LINEAR)
def occ(a,c,k=3):return float(np.mean(sample(a,k)>=c))
def scale_mask(src,c,target):
    # Solve mask gain using estimates on an even subtexel lattice, independently on each slice.
    # Area is then measured on a different, odd lattice AFTER BC7 decode.
    n=len(src);k=2 if n>=128 else 4 if n>=32 else 8
    a=sample(src,k);v=a.ravel();i=max(0,min(len(v)-1,round((1.-target)*len(v))))
    x=float(np.partition(v,i)[i]);gain=max(.1,min(7.,c/max(1e-6,x)))
    if gain>1.0001 or n<=64:
        # Account for saturating and 8-bit rounding before bilinear interpolation.
        low,high=max(.1,gain*.68),min(8.,gain*2)
        best=(abs(occ(unorm(mag(src)*gain),c,k)-target),gain)
        for _ in range(10):
            g=.5*(low+high);val=occ(unorm(mag(src)*g),c,k)
            if val>target:high=g
            else:low=g
            best=min(best,(abs(val-target),g))
        gain=best[1]
    return gain,unorm(mag(src)*gain)
def group_metrics(rows):
    v=np.array(rows,np.float64)
    def summary(b):return [float(np.mean(b)),float(np.quantile(b,.95)),float(np.max(b))]
    return dict(samples=len(v),raw_abs_pp=summary(abs(v[:,0]-v[:,1])*100),encoded_abs_pp=summary(abs(v[:,0]-v[:,2])*100))
def slice_data(source,fmt,cut,pack,stats,coverage=None):
    n=len(source);file=bytearray();masked=cut>0
    if masked:
        ref=occ(source[:,:,3],cut);assert .06<ref<.82,ref
        pack['reference']=round(ref,8);pack['mips']=[]
    if fmt==99:
        rgb=LINEAR[source[:,:,:3]]
        if masked:
            wt=mag(source[:,:,3])
            energy=rgb*wt[:,:,None]
    elif fmt==83:
        normal=unit(mag(source[:,:,:3])*2.-1.)
        # Clamp negative JPEG outliers to the tangent hemisphere before BC5 XY.
        orig=normal.copy();normal[:,:,2]=np.maximum(normal[:,:,2],.015);normal=unit(normal)
    else:packed=mag(source)
    if coverage is not None:
        assert fmt!=99
        weights=mag(coverage)[:,:,None]
        weighted=(normal if fmt==83 else packed)*weights
    idx=0
    while n>=1:
        if idx==0:pix=unorm(normal*.5+.5) if fmt==83 else source
        elif fmt==99:
            rgb=half(rgb);pix=np.full((n,n,4),255,np.uint8)
            if not masked:pix[:,:,:3]=srgb(rgb)
            else:
                energy=half(energy);wt=half(wt);safe=wt[:,:,None]
                linear=np.where(safe>1e-5,energy/np.maximum(safe,1e-6),rgb)
                pix[:,:,:3]=srgb(linear)
                a=unorm(wt);raw=occ(a,cut)
                # Smallest 3 levels are present for a complete chain, not camera cut decisions.
                gain,alpha=scale_mask(a,cut,ref)
                pix[:,:,3]=alpha
        else:
            avg=half(normal if fmt==83 else packed)
            if coverage is not None:
                weights=half(weights[:,:,0])[:,:,None];weighted=half(weighted)
                avg=np.where(weights>1e-6,weighted/np.maximum(weights,1.e-7),avg)
            if fmt==83:normal=unit(avg);pix=unorm(normal*.5+.5)
            else:packed=avg;pix=unorm(packed)
        profile='alpha_basic' if masked or (fmt==98 and pack.get('thickness')) else 'basic'
        data=encode(pix,fmt,profile)
        rec=decode(data,n,fmt)
        if idx==0:
            if fmt==83:
                xy=mag(rec[:,:,:2])*2-1
                z=np.sqrt(np.maximum(0,1-(xy*xy).sum(2)))[:,:,None]
                check=unit(np.concatenate((xy,z),axis=-1))
                err=np.degrees(np.arccos(np.clip((orig*check).sum(2),-1,1)))
                if coverage is not None:err=err[coverage>=87]
                pack['angular_samples']=int(err.size)
                pack.update(normal_mean_degrees=round(float(np.mean(err)),5),normal_p99_degrees=round(float(np.quantile(err,.99)),5))
            else:
                if masked:
                    select=source[:,:,3]/255>=cut
                    pack['alpha_xor_ratio']=round(float(np.mean(select!=(rec[:,:,3]/255>=cut))),8)
                    x=pix[select];y=rec[select]
                else:x=pix;y=rec
                pack['mean_abs_code_rgba']=np.round(np.mean(abs(x.astype('f')-y.astype('f')).reshape(-1,4),0),5).tolist()
                if fmt==98:pack['metallic_blue_max']=int(rec[:,:,2].max())
        if masked and idx<=6:
            if idx==0:raw=ref;gain=1.
            encoded=occ(rec[:,:,3],cut)
            # A single small bounded retry for low-mip BC7 code quantisation.
            if idx>0 and abs(encoded-ref)>.006:
                for factor in (1.-.04,1.+.04,1.-.012,1.+.012):
                    x=gain*factor
                    pix[:,:,3]=unorm(mag(a)*x)
                    test=encode(pix,fmt,profile);attempt=occ(decode(test,n,fmt)[:,:,3],cut)
                    if abs(attempt-ref)<abs(encoded-ref):data=test;encoded=attempt;gain=x
            if idx>0:stats[idx].append((ref,raw,encoded))
            pack['mips'].append([round(raw,8),round(gain,7),round(encoded,8)])
        file.extend(data)
        idx+=1;n//=2
    return file
def batch(out,label,files,fmt,cut=0,layers=1,thick=None):
    target=out/(label+'.dds');manifest=out/(label+'.json')
    if manifest.exists():
        meta=read(manifest)
        assert sha(target)==meta['sha256']
        for k,v in meta['inputs'].items():assert sha(T/k)==v
        print('READY',label,flush=True);return
    slices=[];n=512 if layers>1 else Image.open(T/files[0]).width
    assert all((T/f).is_file()for f in files)
    count=len(files)*layers
    whole=bytearray(header(n,count,fmt,1 if cut else (4 if thick else 3)))
    stats=collections.defaultdict(list)
    start=time.perf_counter()
    for i,file in enumerate(files):
        img=getimg(file,alpha=thick[i] if thick else None)
        mask=RGB(file.split('_')[0]+'_Base.png')[:,:,3] if label in ('Leaf_BC5','Leaf_ORMT') else None
        assert img.shape[:2]==((layers//4*n,4*n)if layers>1 else (n,n)),img.shape
        for cell in range(layers):
            data=cellAt(img,cell)if layers>1 else img
            info={'layer':len(slices),'original':file,'cell':cell}
            if thick:info['thickness']=thick[i]
            slices.append(info)
            whole.extend(slice_data(data,fmt,cut,info,stats,None if mask is None else cellAt(mask,cell)))
        if len(files)>3 and (i%4==0 or i+1==len(files)):print('SLICES',len(slices),count,round(time.perf_counter()-start,1),flush=True)
    pixels=sum(size(n>>b)for b in range(n.bit_length()))*count
    assert len(whole)==pixels+148
    meta={'file':target.name,'width':n,'height':n,'mips':n.bit_length(),'layers':count,'format':fmt,'alpha_cutoff':cut,
          'inputs':{f:sha(T/f) for f in files+(thick or [])+(['Canopy_Base.png','Garden_Base.png']if mask is not None else [])},'payload':pixels,'sha256':hashlib.sha256(whole).hexdigest(),
          'surfaces':slices,'coverage_error_percentage_points':{str(i):group_metrics(values)for i,values in stats.items()}}
    publish(target,bytes(whole));publish(manifest,meta)
    assert sha(target)==meta['sha256']
    print('ENCODED',label,count,n,pixels,round(time.perf_counter()-start,2),flush=True)
def run():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--out',type=Path,required=True)
    ap.add_argument('--group',choices=['views','leaves','opaque','terrain','all'],default='all')
    args=ap.parse_args();out=args.out.resolve();out.mkdir(exist_ok=True,parents=True)
    g=args.group
    if g in ('all','views'):
        imp=read(T/'Impostors.json')|read(T/'Uplands.json')
        names=[imp[name]['texture'] for name in sorted(imp)]
        assert len(names)==29
        batch(out,'View_BC7',names,99,.414,8)
    if g in ('all','leaves'):
        suffixes=['Canopy','Garden']
        batch(out,'Leaf_BC7',[s+'_Base.png'for s in suffixes],99,.34,16)
        batch(out,'Leaf_BC5',[s+'_NormalGL.jpg'for s in suffixes],83,0,16)
        batch(out,'Leaf_ORMT',[s+'_ORM.png'for s in suffixes],98,0,16,[s+'_Thickness.png'for s in suffixes])
    if g in ('all','opaque','terrain'):
        surfaces=['Bark','Cherry','PalmBark','PalmLeaf','Shrub','Meadow','Sward']
        for s in surfaces:
            if g=='opaque'and s=='Sward' or g=='terrain'and s!='Sward':continue
            albedo={'Meadow':'_BaseColor.png','Shrub':'_BC.jpg'}.get(s,'_Base.jpg')
            normal={'Meadow':'_NormalGL.png','Shrub':'_N.png'}.get(s,'_NormalGL.jpg')
            for label,ext,fmt in [('BC7',albedo,99),('BC5',normal,83),('ORM','_ORM.png',98)]:
                batch(out,s+'_'+label,[s+ext],fmt)
    print('DDS_OK',g,out)
if __name__=='__main__':run()
