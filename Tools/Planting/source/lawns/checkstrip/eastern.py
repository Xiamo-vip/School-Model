"""Targeted grade-aware repair for L34 and the contiguous LK17G lawn. No Blender edits."""
from pathlib import Path
import os,sys,json
A=Path(__file__).parent.resolve();P=A.parent
os.environ.update(NUMBA_CACHE_DIR=str(A/'cache'),OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1')
sys.path.insert(0,str(P))
from scatter import normals,njit,KEYS
from guard import guard,bucketize
from raster import identify
import numpy as np,cv2,math,psutil,hashlib
from collections import Counter
cv2.setNumThreads(1)
def rss():
    m=psutil.Process().memory_info()
    return round(getattr(m,'peak_wset',m.rss)/1e6,1)
m=json.loads((P/'data.json').read_bytes())
names=m['names'];mats=m['mats']
objects=[names.index(v)for v in ('V14 · L34｜东岸 · 双层步道、缓坡和柳树坪','V17 · LK17G｜东湖岸线与双梯草坡')]
slot=mats.index('MW · grass')
g=np.load(P/'ground.npz')
tri=g['t'].astype('d');tag=g['tag'];gn=normals(tri)
x0,y0,x1,y1=87,20,126,70
ids=np.zeros(((y1-y0)*10,(x1-x0)*10),'i')
I,J=np.indices(ids.shape)
X=x0+(J+.5)/10;Y=y0+(I+.5)/10
for i in (11,12):
    for j in (4,5):
        lo=i*64-672;bot=j*64-272
        sel=(X>=lo)&(X<lo+64)&(Y>=bot)&(Y<bot+64)
        data=np.load(P/('supplement/cache/%02d_%02d.npz'%(i,j)))
        ids[sel]=data['ids'][(I[sel]+(y0-bot)*10+32),(J[sel]+(x0-lo)*10+32)]
tr=np.maximum(0,ids)
kind=tag[tr,0]
allowed=(ids>0)&np.isin(kind,objects)&(tag[tr,1]==slot)
near=cv2.distanceTransform(allowed.astype('u1'),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)*.1
n=gn[tr];o=tri[tr,0]
z=o[:,:,2]-((X-o[:,:,0])*n[:,:,0]+(Y-o[:,:,1])*n[:,:,1])/n[:,:,2]
old=np.load(P/'points.npz')['lawn'].astype('d')
old=old[(old[:,0]>x0+1.7)&(old[:,0]<x1-1.7)&(old[:,1]>y0+1.7)&(old[:,1]<y1-1.7)]
@njit(cache=True)
def grade(ii,jj,sizes,near,n,z):
    out=np.zeros((len(ii),3))
    for l in range(len(ii)):
        i,j=ii[l],jj[l];nx,ny,nz=n[i,j]
        if nz<.969:continue
        r0=1.19+.16*math.sqrt(max(0.,1.-nz*nz))
        s=min(sizes[l],(near[i,j]-.135)/r0)
        while s>.357:
            radius=1.155*s+.075;reach=math.ceil(radius*10)
            high=0.;low=0.;ok=True
            for dy in range(-reach,reach+1):
                if not ok:break
                for dx in range(-reach,reach+1):
                    if dx*dx+dy*dy>radius**2*100:continue
                    delta=z[i,j]-(dx*nx+dy*ny)*.1/nz-z[i+dy,j+dx]
                    high=max(high,delta);low=min(low,delta)
                    if high>.0097*max(s,.58) or high-low>.025*max(s,.54):
                        ok=False;break
            if ok:
                out[l,0]=s;out[l,1]=high+.0021+.001*s;out[l,2]=high-low
                break
            s*=.889
    return out
@njit(cache=True)
def occupy(pts,hit,only,free,level):
    keep=np.zeros(len(pts),np.bool_)
    centers=np.zeros_like(hit)
    for k in range(len(pts)):
        x,y,zz,nx,ny,nz,yaw,s,rnd=pts[k]
        r=int(math.ceil(1.14*s*10))
        i=int((y-y0)*10);j=int((x-x0)*10)
        cos=math.cos(yaw);sin=math.sin(yaw)
        if level>0 and centers[i,j]:continue
        house=np.zeros((980,2),np.int32)
        new=0;cnt=0;over=0
        for dy in range(-r,r+1):
            for dx in range(-r,r+1):
                dot=(dx*nx+dy*ny)/(nz*(nz+1.))
                tx=(dx+nx*dot)*.1;ty=(dy+ny*dot)*.1
                if max(abs(tx*cos+ty*sin),abs(ty*cos-tx*sin))<.8*s:
                    house[cnt,0]=i+dy;house[cnt,1]=j+dx;cnt+=1
                    if only[i+dy,j+dx] and not hit[i+dy,j+dx]:new+=1
                    if hit[i+dy,j+dx]>=2:over+=1
        if level==0 or (new>=max(free,cnt*level) and over<cnt*.27):
            keep[k]=True
            for h in range(cnt):hit[house[h,0],house[h,1]]+=1
            if level>0:
                spacing=(.51*s+.10)*10
                m=int(math.ceil(spacing))
                for dy in range(-m,m+1):
                    for dx in range(-m,m+1):
                        if dx*dx+dy*dy<spacing*spacing:centers[i+dy,j+dx]=1
    return keep
def validate(pts):
    # Retest the selected grade profile against all archived static obstructions.
    i=((pts[:,1]-y0)*10).astype('i');j=((pts[:,0]-x0)*10).astype('i')
    assert allowed[i,j].all() and not np.any(pts[:,1]>=68)
    chosen=ids[i,j];trg=tri[chosen];N=gn[chosen]
    # The measured centre normal or a smoothed neighbourhood normal (terrain
    # stair-stepping only) is allowed, provided the angular correction is tiny.
    assert (N*pts[:,3:6]).sum(1).min()>math.cos(math.radians(3.4))
    sink=((trg[:,0]-pts[:,:3])*N).sum(1)/N[:,2]
    test=pts.copy();test[:,2]+=sink
    radius=(1.19+.16*np.sqrt(np.maximum(0.,1.-pts[:,5]**2)))*pts[:,7]+.032
    assert np.all(pts[:,1]+radius<68)
    bad=np.full(len(pts),-1,'i')
    det=np.cross(trg[:,1]-trg[:,0],trg[:,2]-trg[:,0])[:,2]
    for u in range(3):
        h=trg[:,u,:2]-pts[:,:2];l=trg[:,(u+1)%3,:2]-pts[:,:2]
        bad[(h[:,0]*l[:,1]-h[:,1]*l[:,0])/det<-.00001]=-2
    bad[(sink<0.)|(sink>.016)]=-3
    heads,prev=bucketize(test)
    for chunk in range(m['chunks']):
        with np.load(P/('projected_%02d.npz'%chunk))as data:
            T=data['tri'];a=data['tags']
        # Extent of every planted envelope is inside this explicit XY range.
        sel=(T[:,:,0].max(1)>x0)&(T[:,:,0].min(1)<x1)&(T[:,:,1].max(1)>y0)&(T[:,:,1].min(1)<y1)
        if not sel.any():continue
        T=T[sel];a=a[sel]
        key=a[:,0].astype('i')*len(mats)+a[:,1]
        lut=np.zeros(key.max()+1,'i1')
        for b in np.unique(key):lut[b]=identify(mats[b%len(mats)],names[b//len(mats)])
        code=lut[key];g0=T[code>0].astype('d')
        NN=np.cross(g0[:,1]-g0[:,0],g0[:,2]-g0[:,0])
        steep=np.abs(NN[:,2])<np.linalg.norm(NN,axis=1)*.85
        code[np.flatnonzero(code>0)[steep]]=-1
        guard(code,key,T,test,radius,heads,prev,bad)
    print('guard rejected',int((bad!=-1).sum()),'centre sink mm',np.quantile(sink,[0,.5,1])*1e3,flush=True)
    return bad==-1
def base_mask():
    hit=np.zeros_like(ids)
    occupy(old,hit,allowed,0.,0.)
    return hit
def report(a,h):
    out={}
    for k in objects:
        patch=allowed&(kind==k)
        interior=patch&(near>=.63)
        i=((a[:,1]-y0)*10).astype('i');j=((a[:,0]-x0)*10).astype('i')
        use=a[kind[i,j]==k]
        out[names[k]]=dict(plantable=float(patch.sum()/100),nominal_m2=float((h[patch]>0).sum()/100),interior_m2=float(interior.sum()/100),covered_inside_m2=float((h[interior]>0).sum()/100),points=len(use))
        print(k,out[names[k]],flush=True)
    print('pixel hits',[(x,y,int(h[round((y-y0)*10-.5),round((x-x0)*10-.5)]))for x,y in [(117.078,61.614),(116.204,63.24)]])
    return out
def run():
    rng=np.random.default_rng(20273204)
    II,JJ=np.nonzero(allowed&(near>.556))
    scales=rng.uniform(.915,1.13,len(II))
    fit=grade(II,JJ,scales,near,n,z)
    normals_here=n[II,JJ].copy()
    # Compare unsmoothed and 10-cm ground-profile slope estimates. All centres
    # still come from actual original faces; never smooth across grade breaks.
    for width in (3,5,8):
        tx=(np.roll(z,width,axis=1)-np.roll(z,-width,axis=1))/(.2*width)
        ty=(np.roll(z,width,axis=0)-np.roll(z,-width,axis=0))/(.2*width)
        alt=np.stack((tx,ty,np.ones_like(z)),axis=2)
        alt/=np.linalg.norm(alt,axis=2)[:,:,None]
        smooth=grade(II,JJ,scales,near,alt,z)
        use=(smooth[:,0]>fit[:,0]*1.09)&(near[II,JJ]>=width*.1+.1)&((alt[II,JJ]*n[II,JJ]).sum(1)>math.cos(math.radians(3.38)))
        fit[use]=smooth[use];normals_here[use]=alt[II[use],JJ[use]]
    c=np.column_stack((X[II,JJ],Y[II,JJ],z[II,JJ]-fit[:,1],normals_here,rng.random(len(II))*math.tau,fit[:,0],rng.random(len(II))))
    c=c[(fit[:,0]>.0)].astype('f').astype('d')
    print('candidates',len(c),rss(),flush=True)
    h=base_mask();before=report(old,h)
    order=np.argsort(-(c[:,7]*rng.uniform(.83,1.21,len(c))))
    c=c[order]
    added=[]
    for limit,mincells in ((.65,28.),(.31,23.),(.175,16.)):
        keep=occupy(c,h,allowed,mincells,limit)
        print('tier',limit,int(keep.sum()),flush=True)
        added.append(c[keep])
    v=np.vstack(added)
    print('Before guard',len(v),rss());report(v,h)
    v=v[validate(v)];rng.shuffle(v)
    h=base_mask()
    use=occupy(v,h,allowed,0.,0.)
    assert use.all() and not ((h>base_mask())&~allowed).any()
    after=report(v,h)
    np.savez_compressed(A/'preview.npz',lawn=v.astype('f'))
    print('OK',len(v),'scale',np.quantile(v[:,7],[0,.25,.5,.75,1]),'rss',rss(),flush=True)
    (A/'trial.json').write_text(json.dumps(dict(before=before,after=after),indent=1,ensure_ascii=False),'utf8')
if __name__=='__main__':run()
