"""Conservative second pass: footprint vs. every obstructing triangle via exact
plane-clipped polygon/disk tests (independent of the 10 cm seed raster).
The disk encloses stems and tilted leaves. Tiny projected faces natively smaller
than 5 cm² were culled when extracting; this is not a game collision simulation.
"""
from scatter import *
@njit(cache=True)
def bucketize(p):
    heads=np.full((H//2,W//2),-1,np.int32); prev=np.full(len(p),-1,np.int32)
    for j in range(len(p)):
        x=int((p[j,0]-X0)//2);y=int((p[j,1]-Y0)//2)
        prev[j]=heads[y,x];heads[y,x]=j
    return heads,prev

@njit(cache=True,inline='always')
def segdist(x,y,u,v,r2):
    dx=u-x;dy=v-y
    k=min(1.,max(0.,-(dx*x+dy*y)/max(1.e-16,dx*dx+dy*dy)))
    return (x+k*dx)**2+(y+k*dy)**2<=r2

@njit(cache=True)
def overlaps(A,p,radius):
    # Clip the obstacle's triangle to the positive halfspace of the root
    # tangent plane with a 6 mm buffer. Test projected intersection.
    r2=radius*radius
    clip=np.empty((4,2),np.float64)
    nc=0
    for k in range(3):
        a=(k+2)%3
        x1=A[a,0]-p[0]; y1=A[a,1]-p[1];z1=A[a,2]-p[2]+.006+(x1*p[3]+y1*p[4])/p[5]
        x2=A[k,0]-p[0]; y2=A[k,1]-p[1];z2=A[k,2]-p[2]+.006+(x2*p[3]+y2*p[4])/p[5]
        if (z1>=0.)!=(z2>=0.):
            f=z1/(z1-z2)
            clip[nc,0]=x1+(x2-x1)*f
            clip[nc,1]=y1+(y2-y1)*f
            nc+=1
        if z2>=0.:
            clip[nc,0]=x2;clip[nc,1]=y2;nc+=1
    if nc==0:return False
    positive=True;negative=True
    for k in range(nc):
        a=(k-1)%nc
        x,y=clip[a,0],clip[a,1];u,v=clip[k,0],clip[k,1]
        if segdist(x,y,u,v,r2):return True
        cross=x*v-y*u
        if cross<=1.e-16:positive=False
        if cross>=-1.e-16:negative=False
    return positive or negative

@njit(cache=True)
def guard(z,b,t,p,r,heads,prev,bad):
    n,m=heads.shape
    for k in range(len(z)):
        if z[k]>=0:continue
        A=t[k]
        x0=min(A[0,0],A[1,0],A[2,0]);x1=max(A[0,0],A[1,0],A[2,0])
        y0=min(A[0,1],A[1,1],A[2,1]);y1=max(A[0,1],A[1,1],A[2,1])
        z1=max(A[0,2],A[1,2],A[2,2])
        if z1<-1.56:continue
        if x1<X0-2. or y1<Y0-2. or x0>X0+W+2. or y0>Y0+H+2.:continue
        left=max(0,int((x0-X0-2.)//2));right=min(m-1,int((x1-X0+2.)//2))
        front=max(0,int((y0-Y0-2.)//2));back=min(n-1,int((y1-Y0+2.)//2))
        for y in range(front,back+1):
            for x in range(left,right+1):
                j=heads[y,x]
                while j>=0:
                    if bad[j]==-1 and x0-r[j]<=p[j,0]<=x1+r[j] and y0-r[j]<=p[j,1]<=y1+r[j] and z1>=p[j,2]-.02-r[j]*.63:
                        if overlaps(A,p[j],r[j]):bad[j]=b[k]
                    j=prev[j]

def run():
    start=time.time();q=np.load(P/'draft.npz')
    out={}
    m=json.loads((P/'data.json').read_bytes())
    mats=m['mats'];names=m['names']
    from raster import identify
    src=np.vstack([q[k] for k in KEYS]).astype('d')
    kind=np.repeat(np.arange(len(KEYS)),[len(q[k]) for k in KEYS])
    ids=np.load(P/'mask.npz')['ids'];g=np.load(P/'ground.npz')
    ground=g['t'].astype('d'); N=normals(ground)
    root=ids[index(src[:,:2])]
    assert np.all(root>0)
    area=np.bincount(ids[ids>0],minlength=len(ground))/100
    areas=np.bincount(g['typ'],weights=area)
    crop=ids[(68-Y0)*K:(124-Y0)*K,(99-X0)*K:(151-X0)*K]
    focus_area=float((crop>0).sum())/K**2
    # Falsification checks: exact triangle inclusion + root stability.
    R=ground[root]
    x=src[:,:2]
    cr=np.cross(R[:,1]-R[:,0],R[:,2]-R[:,0])[:,2]
    inside=np.ones(len(src),bool)
    for j in range(3):
        h=R[:,j,:2]-x; l=R[:,(j+1)%3,:2]-x
        inside&=(h[:,0]*l[:,1]-h[:,1]*l[:,0])/cr>=-1.e-5
    n=N[root]
    err=(R[:,0,:3]-src[:,:3])
    sink=((err*n).sum(1)/n[:,2])
    assert np.max(np.abs(src[:,3:6]-n))<.000001
    vz=src[:,2]>=-.245
    bad=np.full(len(src),-1,'i')
    bad[~inside]=-2;bad[~vz]=-3
    bad[(sink<0.)|(sink>.041)]=-4
    # Re-centre through the measured surface plane, independent of deliberate root sinking.
    test=src.copy();test[:,2]+=sink
    radius=(PARAMS[kind,0]+PARAMS[kind,1]*np.sqrt(np.maximum(0.,1.-n[:,2]**2)))*src[:,7]+.032
    assert radius.max()<2.
    heads,prev=bucketize(test)
    for j in range(m['chunks']):
        a=np.load(P/('projected_%02d.npz'%j))
        t=a['tri']; tags=a['tags']
        tagindex=tags[:,0].astype('i')*len(mats)+tags[:,1]
        lut=np.zeros(tagindex.max()+1,'i1')
        for u in np.unique(tagindex):
            lut[u]=identify(mats[u%len(mats)],names[u//len(mats)])
        code=lut[tagindex]
        # Include near-vertical slices that were excluded in rasterization.
        valid=code>0;g0=t[valid].astype('d')
        NN=np.cross(g0[:,1]-g0[:,0],g0[:,2]-g0[:,0])
        steep=np.abs(NN[:,2])<np.linalg.norm(NN,axis=1)*.85
        code[np.flatnonzero(valid)[steep]]=-1
        guard(code,tagindex,t,test,radius,heads,prev,bad)
        print('batch',j,int((bad!=-1).sum()),round(time.time()-start,2),flush=True)
    c=collections.Counter((names[b//len(mats)],mats[b%len(mats)])for b in bad if b>=0)
    print('most excluded',c.most_common(10),flush=True)
    stats={}
    ok=bad==-1
    for j,k in enumerate(KEYS):
        take=(kind==j)&ok
        kept=src[take].astype('f')
        hi=rect(kept)
        stats[k]=dict(before=int((kind==j).sum()),kept=len(kept),inside_reference=int(hi.sum()),
                      unique_xy=len(np.unique(kept[:,:2],axis=0)),
                      root_sink_mm=np.round(np.quantile(sink[take],[0,.5,1])*1000,3).tolist(),
                      normal_z_min=float(kept[:,5].min()),scale=np.round(np.quantile(kept[:,7],[0,.5,1]),4).tolist(),
                      reference_density_m2=round(float(hi.sum())/focus_area,4),density_m2=round(len(kept)/areas.sum(),4),
                      radius_max=round(float(radius[take].max()),4))
        print(k,len(kept),'focus',hi.sum(),stats[k]['root_sink_mm'])
        assert stats[k]['kept']==stats[k]['unique_xy']
        out[k]=kept
    result=dict(seed=SEED,columns='x y z nx ny nz yaw_radians uniform_scale random_01'.split(),types=stats,
                grid=dict(step_m=.1,origin_m=[X0,Y0],size_m=[W,H],total=float(areas.sum()),
                          visible_area_m2=[round(float(x),2)for x in areas[1:]],reference_xyxy=list(focus),
                          reference_plantable_m2=focus_area),discarded=dict(near_edge_float=int((bad==-2).sum()),
                          below_grade=int((bad==-3).sum()),bad_root=int((bad==-4).sum()),overlap=int((bad>=0).sum()),
                          total=int((bad!=-1).sum())),total=int(ok.sum()),reference_total=int(rect(src[ok]).sum()),
                projection_triangles=sum(len(np.load(P/('projected_%02d.npz'%j))['tri'])for j in range(m['chunks'])),
                max_nz_error=float(np.abs(n[ok]-src[ok,3:6]).max()),
                mean_centre_coverage_m2=float((out['lawn'][:,7]**2*1.6**2).sum()/areas.sum()),
                validation='Instance centres within source triangles, barycentric tolerance 1e-5. Conservative enclosing disks against plane-clipped nonplantable projected triangles, +32 mm lateral and -6 mm height margin. Obstructions smaller than 0.0005 square metre projected area not included.')
    tmp=P/'pending.npz';np.savez_compressed(tmp,**out)
    verify=np.load(tmp)
    assert all(np.array_equal(verify[k],out[k])for k in out)
    verify.close();tmp.replace(P/'points.npz')
    (P/'summary.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),'utf8')
    print('total',result['total'],result['reference_total'],'width',radius.max(),'elapsed',round(time.time()-start,2))
if __name__=='__main__':run()
