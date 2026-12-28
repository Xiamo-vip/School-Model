"""Recheck actual ground under the full conservative root disks, not just centres."""
from eastern import *
watched=[(117.078,61.6141),(116.2042,63.2403)]
def roots(v):
    # Use 9 concentric rings and 48 angular locations, plus the root centre.
    radius=(np.arange(1,10)[:,None]*np.ones((1,48))/9.).ravel()
    angle=(math.tau*(np.arange(48)[None,:]+np.arange(9)[:,None]*.379)/48.).ravel()
    DX=np.r_[0.,1.15*radius*np.cos(angle)];DY=np.r_[0.,1.15*radius*np.sin(angle)]
    trs=tri[np.isin(tag[:,0],objects)&(tag[:,1]==slot)]
    lo=trs[:,:,:2].min(1);hi=trs[:,:,:2].max(1)
    result=[]
    for x,y,h,nx,ny,nz,yaw,s,rnd in v:
        dx=DX*s;dy=DY*s
        select=(lo[:,0]<x+1.16*s)&(lo[:,1]<y+1.16*s)&(hi[:,0]>x-1.16*s)&(hi[:,1]>y-1.16*s)
        aa,bb,cc=trs[select].transpose(1,0,2)
        u=bb-aa;w=cc-aa
        D=u[:,0]*w[:,1]-u[:,1]*w[:,0]
        xx=x+dx[:,None]-aa[:,0];yy=y+dy[:,None]-aa[:,1]
        i=(xx*w[:,1]-yy*w[:,0])/D
        j=(yy*u[:,0]-xx*u[:,1])/D
        floor=np.where((i>=-1e-7)&(j>=-1e-7)&(i+j<=1.0000001),aa[:,2]+i*u[:,2]+j*w[:,2],-1000.).max(1)
        delta=h-(dx*nx+dy*ny)/nz-floor
        result.append([delta.min(),delta.max(),delta[0]])
    return np.asarray(result)
def counts(points):
    out=[]
    for x,y in watched:
        dx=x-points[:,0];dy=y-points[:,1]
        nx,ny,nz=points[:,3:6].T
        gain=(dx*nx+dy*ny)/(nz*(nz+1))
        tx=dx+nx*gain;ty=dy+ny*gain
        c=np.cos(points[:,6]);s=np.sin(points[:,6])
        r=np.maximum(abs(tx*c+ty*s),abs(ty*c-tx*s))/points[:,7]
        out.append([int((r<.8).sum()),float(r.min())])
    return out
def run():
    v=np.load(A/'preview.npz')['lawn'].astype('d')
    # Local infill under the grade transition near the first sample. The
    # staggered orientation keeps the extreme edge within the lower terrace.
    i,j=np.nonzero((abs(X-117.15)<.01)&(abs(Y-61.95)<.01))
    fit=grade(i,j,np.array([.67]),near,n,z)
    psi=math.atan2(watched[0][1]-61.95,watched[0][0]-117.15)+math.pi*.25+math.tau
    add=np.column_stack((X[i,j],Y[i,j],z[i,j]-fit[:,1],n[i,j],np.array([psi]),fit[:,0],np.array([.692376])))
    v=np.vstack((v,add)).astype('f').astype('d')
    assert np.unique(v[:,:2],axis=0).shape[0]==len(v)
    test=roots(v)
    print('first profiles',np.quantile(test,[0,.5,1],axis=0)*1e3)
    v[:,2]-=np.maximum(0.,test[:,1]+.0009)
    v=v.astype('f').astype('d')
    v=v[validate(v)]
    test=roots(v)
    assert test[:,1].max()<.0001 and test[:,0].min()>-.044
    print('final profiles',np.quantile(test,[0,.5,1],axis=0)*1e3)
    orig=base_mask();before=report(old,orig)
    h=orig.copy()
    occupy(v,h,allowed,0.,0.)
    assert not ((h>orig)&~allowed).any()
    after=report(v,h)
    print('watch',counts(old),counts(v),len(v),rss())
    assert all(a>0 for a,b in counts(v))
    areas={}
    for lo,hi in [((112.,60.),(119.,65.)),((112.,58.),(122.,65.)),((90.,54.),(122.,65.))]:
        r=allowed&(X>lo[0])&(X<hi[0])&(Y>lo[1])&(Y<hi[1])
        areas[str((lo,hi))]=dict(plantable_m2=float(r.sum()/100),before_m2=float((orig[r]>0).sum()/100),after_m2=float((h[r]>0).sum()/100))
    out={k:np.empty((0,9),'f')for k in KEYS};out['lawn']=v.astype('f')
    np.savez_compressed(A/'pending.npz',**out)
    pending=np.load(A/'pending.npz')
    assert all(np.array_equal(pending[k],out[k]) for k in KEYS)
    pending.close()
    (A/'pending.npz').replace(A/'points.npz')
    info=dict(sha256=hashlib.sha256((A/'points.npz').read_bytes()).hexdigest(),added=len(v),ground_probes=len(v)*433,
              max_above_mm=max(0.,float(test[:,1].max()*1e3)),max_sink_mm=float(-test[:,0].min()*1e3),
              max_root_sink_mm=float(-test[:,2].min()*1e3),new_max_y=float(v[:,1].max()),max_disk_y=float((v[:,1]+1.25*v[:,7]).max()),
              xy_sample=watched,old_hits=counts(old),new_hits=counts(v),before=before,after=after,area=areas,peakMB=rss())
    (A/'review.json').write_text(json.dumps(info,indent=1,ensure_ascii=False),'utf8')
    print('verified',info['sha256'],areas)
if __name__=='__main__':run()
