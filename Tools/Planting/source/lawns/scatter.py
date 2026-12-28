"""Deterministic meadow tiles and mixed shade beds for the Hanjiang V20 campus.
After extract.py and raster.py. Meters, Z up. Rightmost field is an independent
uniform random number for LOD thinning; row axis labels in summary.json.
No Blender state is modified. Bed distribution obeys original GN vegetation anchors.
"""
from pathlib import Path
import numpy as np, json, sys, os, time, math, collections
P=Path(__file__).resolve().parent
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='2')
sys.path.append(str(P.parents[1]/'v14'/'numdeps'))
from numba import njit
import cv2
cv2.setNumThreads(2)
from scipy.spatial import cKDTree
from raster import X0,Y0,W,H,K, map_preview
SEED=20271227
KEYS=('lawn','tussock','flower','fern','shrub','azalea')
# Conservative maximal horizontal radius, vertical extent, minimum scale,
# footprint to test for vertical deviations, maximum allowable vertical gap, sink at straight roots.
PARAMS=np.array([[1.19,.14,.32,1.14,.008,.0035],
                 [.30,.43,.51,.09,.015,.004],
                 [.22,.31,.52,.127,.012,.003],
                 [.38,.32,.59,.08,.014,.005],
                 [.63,1.35,.64,.20,.026,.012],
                 [.58,.96,.63,.18,.024,.011]],'d')
focus=(99.,68.,151.,124.)
def rect(p,r=focus):
    return (p[:,0]>=r[0])&(p[:,1]>=r[1])&(p[:,0]<=r[2])&(p[:,1]<=r[3])
def proximity(p,r,pad):
    d=np.maximum(0.,np.maximum(p-np.array(r[2:]),np.array(r[:2])-p))
    q=1.-np.clip(np.hypot(d[:,0],d[:,1])/pad,0,1)
    return q*q*(3.-2.*q)
def zones(p):
    focal=proximity(p,focus,17.)
    lake=np.maximum(proximity(p,(-152,-63,149,148),18.),proximity(p,(69,-142,185,-60),11.))
    return focal,lake
def index(p):
    q=((p-[X0,Y0])*K).astype('i')
    np.clip(q[:,0],0,W*K-1,out=q[:,0]);np.clip(q[:,1],0,H*K-1,out=q[:,1])
    return q[:,1],q[:,0]
def cell(p):
    i,j=index(p)
    return np.stack(((j+.5)/K+X0,(i+.5)/K+Y0),axis=1)
def clearances(ids):
    # Exact pixel-centre distance to a non-plantable ray. Cap at 2 m for tile overlap.
    out=np.zeros(ids.shape,'uint8')
    chunk=720
    for a in range(0,len(ids),chunk):
        y0=max(0,a-24);y1=min(len(ids),a+chunk+24)
        D=cv2.distanceTransform((ids[y0:y1]>0).astype('uint8'),cv2.DIST_L2,cv2.DIST_MASK_PRECISE)
        d=np.minimum(D[a-y0:a-y0+chunk]*10,200)
        out[a:a+chunk]=d.astype('uint8')
    out[:,0]=out[:,-1]=out[0]=out[-1]=0
    # Capped centimetres, rounded down to be conservative.
    return out
def normals(t):
    n=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0])
    n/=np.maximum(1e-16,np.linalg.norm(n,axis=1)[:,None])
    n[n[:,2]<0]*=-1
    n[0]=[0,0,1]
    return n
@njit(cache=True)
def fitsurface(ids,v,o,n,c,kind,ij,scale,conf):
    # Evaluate neighbouring original triangle planes over the root disk. Shrink
    # the tuft if a break in grade would leave a hanging edge or bury its blades.
    out=np.zeros((len(scale),7),np.float64)
    for l in range(len(scale)):
        i,j=ij[l,0],ij[l,1]
        k=ids[i,j]
        if k<=0:continue
        nx,ny,nz=n[k,0],n[k,1],n[k,2]
        x=(j+.5)/K+X0;y=(i+.5)/K+Y0
        z=o[k,2]-((x-o[k,0])*nx+(y-o[k,1])*ny)/nz
        width=conf[kind,0]+conf[kind,1]*math.sqrt(max(0.,1.-nz*nz))
        s=min(scale[l],(c[i,j]*.01-.13)/width)
        if v[k]==3:
            if kind>0:continue
            s=min(.64,s)
        if kind>3 and nz<.944:continue
        if kind>0 and nz<.89:continue
        for it in range(6):
            if s<conf[kind,2]:break
            r=conf[kind,3]*s+.074
            m=int(math.ceil(r*K))
            if i-m<0 or j-m<0 or i+m>=ids.shape[0] or j+m>=ids.shape[1]:break
            below=0.;above=0.;stop=False
            lim=conf[kind,4]
            if kind==0:lim*=max(.57,s)
            for di in range(-m,m+1):
                if stop:break
                for dj in range(-m,m+1):
                    if di*di+dj*dj>r*r*K*K:continue
                    b=ids[i+di,j+dj]
                    if b<=0:
                        stop=True;break
                    if b==k:continue
                    test=z-(di*ny+dj*nx)/K/nz
                    ground=o[b,2]-(((x+dj/K)-o[b,0])*n[b,0]+((y+di/K)-o[b,1])*n[b,1])/n[b,2]
                    sag=test-ground
                    below=max(below,sag);above=max(above,-sag)
                    if below>lim or above+below>lim*1.91:
                        stop=True;break
            if not stop:
                out[l,0]=z-conf[kind,5]*s-below
                out[l,1]=nx;out[l,2]=ny;out[l,3]=nz
                out[l,4]=s;out[l,5]=below;out[l,6]=z-out[l,0]
                break
            s*=.756
    return out
@njit(cache=True)
def poisson(x,r,g,x0,y0,w,h):
    # Variable-radius disk packing, preserving the order of hand-drawn hero groups.
    bucket=np.full((int(math.ceil(h/g))+2,int(math.ceil(w/g))+2),-1,np.int32)
    back=np.full(len(x),-1,np.int32);accept=np.zeros(len(x),np.bool_)
    for i in range(len(x)):
        col=int(math.floor((x[i,0]-x0)/g))+1;row=int(math.floor((x[i,1]-y0)/g))+1
        if col<=0 or row<=0 or col>=bucket.shape[1]-1 or row>=bucket.shape[0]-1:continue
        bad=False
        for a in range(row-1,row+2):
            if bad:break
            for b in range(col-1,col+2):
                p=bucket[a,b]
                while p>=0:
                    if (x[i,0]-x[p,0])**2+(x[i,1]-x[p,1])**2<(r[i]+r[p])**2:
                        bad=True;break
                    p=back[p]
                if bad:break
        if not bad:
            accept[i]=True;back[i]=bucket[row,col];bucket[row,col]=i
    return accept
def separate(a,r):
    return poisson(a[:,:2],r,2.001*float(r.max()),X0,Y0,W,H)
def load_existing(data):
    if (P/'anchors.npz').is_file():
        buf=np.load(P/'anchors.npz',allow_pickle=False)
        return np.vstack([buf['trees'],np.asarray([q[1:3]for q in data['trees']])]),buf['shrub']
    m=json.loads((P.parent/'survey'/'modifiers.json').read_bytes())
    pts=np.load(P.parent/'survey'/'xyz.npz')
    t=np.vstack([pts[k][:,:2]for k in pts if '乔木四档' in m[k]['group'] or '混交林'in m[k]['group']]+[np.asarray([q[1:3]for q in data['trees']])])
    b=np.vstack([pts[k][:,:2]for k in pts if any(w in k for w in ('黄杨','檵木','春鹃','绣球','紫红篱','小叶篱','变叶木'))])
    return t,b
def dists(kd,xy):
    return kd.query(xy[:,:2],workers=2,distance_upper_bound=16)[0]
def neighbours(rng,centres,min_n,max_n,width,depth,curve,angle=None):
    # Broken drifts, not one flower at uniformly distributed random anchors.
    if angle is None: angle=rng.uniform(0,math.tau,len(centres))
    count=rng.integers(min_n,max_n+1,len(centres))
    j=np.repeat(np.arange(len(centres)),count)
    width=width*rng.uniform(.62,1.24,len(centres))[j]
    phase=rng.uniform(-1.15,1.15,len(j))
    a=angle[j]
    u=phase*width
    v=depth*rng.normal(0,.8,len(j))+curve*(phase**2-.22)*width
    return centres[j,:2]+np.stack((u*np.cos(a)-v*np.sin(a),u*np.sin(a)+v*np.cos(a)),1)
def make():
    tic=time.time()
    rng=np.random.default_rng(SEED)
    data=json.loads((P/'data.json').read_bytes())
    g=np.load(P/'ground.npz'); t=g['t'].astype('d');v=g['typ'];o=t[:,0].copy();n=normals(t)
    ids=np.load(P/'mask.npz')['ids']
    print('Loaded',ids.shape,flush=True)
    c=clearances(ids)
    tree,existing=load_existing(data)
    Kt=cKDTree(tree);Kb=cKDTree(existing)
    def fit(kind,p,sc,angle=None):
        i,j=index(p)
        A=fitsurface(ids,v,o,n,c,kind,np.stack((i,j),1),sc,PARAMS)
        ok=A[:,4]>0
        if angle is None:angle=rng.uniform(0,math.tau,len(p))
        return np.column_stack((cell(p[ok]),A[ok,:4],angle[ok],A[ok,4],rng.random(ok.sum())))
    # A diffuse, warped jitter lattice avoids striping while keeping plant density even.
    # Additional edge candidates restore coverage when the road clearance forces small tiles.
    bases=[]
    for y in range(Y0,Y0+H,64):
        x0=np.arange(X0,X0+W,1.02); y0=np.arange(y,min(y+64,Y0+H),1.02)
        xh,yh=np.meshgrid(x0,y0)
        p=np.column_stack((xh.ravel()+.19*np.sin(yh.ravel()*.81+xh.ravel()*.19),yh.ravel()+.23*np.sin(xh.ravel()*.78+yh.ravel()*.23)))
        p+=rng.uniform(-.345,.345,p.shape)
        i,j=index(p); p=p[c[i,j]>.0]
        bases.append(p)
    base=np.vstack(bases)
    f,lake=zones(base);i,j=index(base)
    pattern=np.sin(base[:,0]*.38+np.cos(base[:,1]*.1))*np.cos(base[:,1]*.257+np.sin(base[:,0]*.17))
    rules=v[ids[i,j]]; keep=rng.random(len(base))<.96+.08*lake+.058*pattern-(rules==4)*.33
    scale=rng.uniform(.83,1.18,len(base))*(.99+.086*pattern+.065*f)
    lawn=fit(0,base[keep],scale[keep])
    print('Core lawn',len(lawn),flush=True)
    # Extra anchors along road edges, breaks in grade and selected walk-on sites.
    KD=cKDTree(lawn[:,:2])
    pool=[]
    for a in range(0,len(c),520):
        i,j=np.nonzero(c[a:a+520:4,::4]>=52)
        i=i*4+a;j=j*4
        q=np.column_stack(((j+.5)/K+X0,(i+.5)/K+Y0))
        rr,ll=zones(q); edge=c[i,j]<136
        distance,near=KD.query(q,workers=2)
        thresh=.68*lawn[near,7]+.16-.07*ll
        forest=v[ids[i,j]]==4
        keep=((distance>thresh)&(rng.random(len(q))<.35+.12*ll+.11*edge-.27*forest))|((distance>.49)&(rng.random(len(q))<rr*.064))
        pool.append(q[keep])
    add=np.vstack(pool);rng.shuffle(add)
    add=fit(0,add,rng.uniform(.62,1.,len(add)))
    add=add[separate(add,.43*add[:,7]+.027)]
    lawn=np.vstack((lawn,add))
    print('With edge tiles',len(lawn),'at',round(time.time()-tic,1),flush=True)
    f,lake=zones(lawn[:,:2]); q=lawn[:,:2]
    dist_tree=dists(Kt,q);dist_old=dists(Kb,q)
    ix=index(q)
    interior=c[ix]>=131
    soil=v[ids[ix]]
    # Natural groupings around the lake, not across the deliberate ornamental lawn patterns.
    quality=(soil!=3)&(soil!=4)
    good=(dist_tree>1.23)&(dist_tree<3.94)&(dist_old>1.16)&quality&interior
    centres=q[good & (rng.random(len(q))<(.0048+.013*lake+.023*f))]
    rng.shuffle(centres)
    hand=np.array([[123.42,92.91],[118.3,100.77],[129.68,106.94],[124.85,80.06],[123.3,81.49],[139.66,83.48],[144.8,98.8],[115.7,111.71],[108.83,117.17],[131.18,117.44],[111.44,80.47],[112.16,103.52],[116.93,121.02],[148.41,77.0],[101.2,82.3],[102.82,88.9]])
    centres=np.vstack((hand,centres))
    centres=centres[separate(centres,np.full(len(centres),2.38))]
    th=rng.uniform(0,math.tau,len(centres))
    gxy=neighbours(rng,centres,3,7,1.51,.65,.25,th)
    gxy=np.vstack((centres,gxy)); gxy=cell(gxy)
    gxy=gxy[(dists(Kt,gxy)>.94)&(dists(Kb,gxy)>.88)]
    sc=rng.uniform(.66,1.12,len(gxy))
    kind=rng.random(len(gxy))<.427
    wood=[]
    for j in (0,1):
        take=(kind==j)
        w=fit(4+j,gxy[take],sc[take])
        wood.append(np.column_stack((w,np.full(len(w),j))))
    wood=np.vstack(wood);rng.shuffle(wood)
    wood=wood[separate(wood,.521*wood[:,7]+.041)]
    shrub=wood[wood[:,-1]==0,:9]; azalea=wood[wood[:,-1]==1,:9]
    Ks=cKDTree(wood[:,:2]);dw=dists(Ks,q)
    print('Understorey',len(centres),len(shrub),len(azalea),flush=True)
    # Under-canopy sedge and fern masses have a preference for shade; low wildflower
    # drifts are offset from dense shrubs, with deliberate open green glades.
    border=(c[ix]<140)
    crowded=(dist_old<.37)|(dist_tree<.38)|(dw<.41)
    eligible=(soil!=3)&~crowded
    in_shade=(dist_tree<3.41)|(dw<1.45)|(dist_old<1.65)
    # Hand-shaped focal drifts mark the foreground in the two reference frames.
    hero=np.array([[124.4,89.7],[126.85,93.52],[121.1,80.57],[123.71,82.33],[122.45,76.89],[128.3,106.38],[120.36,100.32],[115.25,109.15],[133.44,113.81],[119.43,117.68],[110.76,97.72],[121.91,92.32],[137.23,84.31],[143.66,97.02],[146.66,103.08],[111.63,89.71],[141.26,89.26],[112.28,84.17],[131.24,102.93],[131.9,97.15],[118.6,83.07],[118.7,87.21],[116.08,94.08],[120.76,109.2],[115.15,103.9],[110.27,109.14],[114.17,114.69],[111.1,116.94],[132.03,105.64]])
    buds=[]
    for k in range(1,4):
        if k==1:
            chance=(.014+.012*lake+.062*f)*(.55+.64*in_shade+.48*border)
            basepts=np.vstack((hero,centres))
            g_args=(3,9,1.39,.52,.21)
        elif k==2:
            chance=(.0057+.012*lake+.028*f)*(.84+.33*border+.13*in_shade)*(soil!=4)
            basepts=np.vstack((hero+rng.normal(0,.53,hero.shape),centres[::3]))
            g_args=(6,15,1.48,.45,.26)
        else:
            chance=(.008+.008*lake+.016*f)*in_shade
            basepts=centres[::2];g_args=(3,7,1.16,.57,.32)
        seeds=np.vstack((basepts,q[eligible & (rng.random(len(q))<chance)]))
        p=cell(neighbours(rng,seeds,*g_args))
        it=index(p)
        has=c[it]>35
        p=p[has]
        ok=(dists(Kt,p)>.43)&(dists(Kb,p)>.37)&(dists(Ks,p)>.43)
        p=p[ok]
        scale=rng.uniform(.69,1.17,len(p))
        arr=fit(k,p,scale)
        buds.append(np.column_stack((arr,np.full(len(arr),k))))
    allp=np.vstack(buds);rng.shuffle(allp)
    radii=np.choose(allp[:,-1].astype('i')-1,[.148,.116,.201])*allp[:,7]
    allp=allp[separate(allp,radii)]
    pts={'lawn':lawn,'shrub':shrub,'azalea':azalea}
    for k in (1,2,3):
        pts[KEYS[k]]=allp[allp[:,-1]==k,:9]
    for k,arr in pts.items():
        print(k,len(arr),'focus',rect(arr).sum(), 'height scale',np.round(np.quantile(arr[:,7],[0,.1,.5,.9,1]),3),flush=True)
        assert np.isfinite(arr).all() and arr.shape[1]==9 and len(arr)
        rng.shuffle(arr)
        pts[k]=arr.astype('f')
    np.savez_compressed(P/'draft.npz',**pts)
    print('seconds',round(time.time()-tic,2),flush=True)
if __name__=='__main__':make()
