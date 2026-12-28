"""Final canopy-island thinning, geometric replay and release. Run after compose.py.
Uses read-only parent terrain, occupancy mask and frozen cloud; only writes here.
"""
import compose as c
from site20 import *
from audit import probe
from scipy.sparse.csgraph import connected_components
from scipy.spatial.distance import cdist
from collections import Counter
from hashlib import sha256
def checksum(path):
    return sha256(path.read_bytes()).hexdigest()
def prune():
    plan=json.loads((A/'plan.json').read_bytes())
    a=np.load(A/'trial.npz');b=np.load(A/'island_ids.npz')
    # Candidate index stays aligned with the exported separate group label file.
    allp=np.vstack([np.column_stack([a[k],np.full(len(a[k]),i),b[k],np.arange(len(a[k]))])for i,k in enumerate(c.KEYS)])
    keep=np.ones(len(allp),bool)
    for j,site in enumerate(plan['sites']):
        if not site['design']:continue
        z=np.where((allp[:,10]==j)&(allp[:,9]>=4))[0]
        if not len(z):continue
        xy0=allp[z,:2]
        _,component=connected_components(cdist(xy0,xy0)<=1.65)
        m,n=Counter(component).most_common(1)[0]
        if n<3:
            keep[allp[:,10]==j]=False
        else:
            keep[z[component!=m]]=False
    # Compact wildflower & shaded herb drifts: no accidental far-flung single stem.
    herbs=np.where((allp[:,9]<4)&keep)[0];xy0=allp[herbs,:2]
    nn=cKDTree(xy0).query(xy0,k=2)[0][:,1]
    keep[herbs[nn>1.20]]=False
    pts=allp[keep]
    print('thinned',int((~keep).sum()),'final',len(pts),'RSS',rss(),flush=True)
    for path,record in [('groups.npz',{k:pts[pts[:,9]==i,10].astype('i')for i,k in enumerate(c.KEYS)}),
                        ('points.npz',{k:pts[pts[:,9]==i,:9].astype('f')for i,k in enumerate(c.KEYS)})]:
        np.savez_compressed(A/('pending_'+path),**record)
    return plan
def qa(plan):
    out=dict(np.load(A/'pending_points.npz',allow_pickle=False))
    ids=dict(np.load(A/'pending_groups.npz',allow_pickle=False))
    assert list(out)==list(c.KEYS) and list(ids)==list(c.KEYS)
    for k in c.KEYS:
        assert out[k].shape==(len(ids[k]),9) and out[k].dtype=='float32' and np.isfinite(out[k]).all()
    full=np.vstack([np.column_stack([out[k],np.full(len(out[k]),i),ids[k],np.arange(len(out[k]))])for i,k in enumerate(c.KEYS)])
    assert np.all((full[:,7]>0)&(full[:,8]>=0)&(full[:,8]<1))
    assert np.max(np.abs(np.linalg.norm(full[:,3:6],axis=1)-1))<1e-6
    assert np.all((full[:,6]>=0)&(full[:,6]<=np.pi*2+1e-6))
    valid,skipped=c.exact(full)
    assert not skipped and len(valid)==len(full),skipped
    print('guard passed',len(full),rss(),flush=True)
    checks=miss=invalid=0;high=low=0.
    for take,mm,cc,ij,off in tilegroups(full):
        used=np.unique(mm[mm>0]);local=full[take].copy()
        c.origin[used,:2]-=off;local[:,:2]-=off
        for kind,rad in ((1,.05),(2,.112),(3,.022),(4,.142),(5,.142)):
            a=local[local[:,9]==kind]
            if not len(a):continue
            cnt,mc,ic,mx,mn=probe(a,mm,c.typ,c.gn,c.origin,rad,np.zeros((1,1),'uint8'))
            checks+=cnt;miss+=mc;invalid+=ic
            high=max(high,mx);low=min(low,mn)
        c.origin[used,:2]+=off
    assert not miss and not invalid and high<.0001 and checks==len(full)*192
    mm,cc=sample(full);normal_err=float(np.abs(c.gn[mm]-full[:,3:6]).max())
    assert normal_err<1e-6 and np.isin(c.typ[mm],[1,2]).all()
    print('root profile',checks,miss,invalid,high,low,'RSS',rss(),flush=True)
    wood=full[full[:,9]>=4];herb=full[full[:,9]<4]
    isles=Counter(wood[:,10].astype(int))
    assert 3<=min(isles.values())<=max(isles.values())<=7
    h=[]
    for key,heights in [('shrub',(.941,1.327,.769)),('azalea',(.806,.925,.752))]:
        a=out[key];v=(a[:,8]*3).astype(int)
        h.extend(np.asarray(heights)[v]*a[:,7])
    regions={'campus':(-672,-272,496,544),'reference':(99,68,151,124),'east_lake':(75,-32,161,155),'west_lake':(-164,-62,-50,143)}
    sizes={}
    for label,(x0,y0,x1,y1)in regions.items():
        d={k:int(np.count_nonzero((p[:,0]>=x0)&(p[:,0]<=x1)&(p[:,1]>=y0)&(p[:,1]<=y1)))for k,p in out.items()}
        sizes[label]=dict(xyxy=regions[label],woody=d['shrub']+d['azalea'],herbs=d['tussock']+d['fern']+d['flower'],count=d)
    assert 75<=sizes['reference']['woody']<=110 and 1500<=sizes['reference']['herbs']<=2300
    assert 900<=len(wood)<=2000 and 10000<=len(herb)<=20000
    spacing={}
    for key,p,limit in [('woody',wood,[.843,.787,.265]),('herbs',herb,[.404,.430,.208])]:
        nn=cKDTree(p[:,:2]).query(p[:,:2],k=2)[0][:,1]
        d=[float(dist(kd,p).min())for kd in (c.KT,c.KB,c.KH)]
        assert np.all(np.array(d)+.00005>=limit)
        spacing[key]=dict(distance_to_old_trees_bushes_herbs_m=d,nearest_neighbour_min_median_max_m=np.quantile(nn,[0,.5,1]).tolist())
    spacing['woody_to_herbs_m']=float(dist(cKDTree(wood[:,:2]),herb).min())
    assert spacing['woody_to_herbs_m']>=.493
    q=dict(sha256=checksum(A/'pending_points.npz'),groups_sha256=checksum(A/'pending_groups.npz'),frozen_base_sha256=checksum(P/'points.npz'),
           trial_before_exact=plan['raw_count'],trial_after_guard_and_group_check=plan['final_count'],final=len(full),
           combined_point_count=len(full)+sum(len(a)for a in np.load(P/'points.npz').values()),regions=sizes,
           profile=dict(probes=checks,root_misses=miss,profile_invalid=invalid,max_profile_gap_mm=high*1e3,max_profile_sink_mm=-low*1e3,
                        max_normal_error=normal_err,min_vertical_component=float(full[:,5].min()),guard_recheck_rejections=skipped,
                        groups=len(isles),woody_per_group={str(k):v for k,v in sorted(Counter(isles.values()).items())},
                        pure_herb_groups=len(set(herb[:,10])-set(wood[:,10])),woody_est_height_min_median_max_m=np.quantile(h,[0,.5,1]).tolist()),
           spacing=spacing,frustum_at_16_9={})
    assert q['frozen_base_sha256']==c.sha
    matched=P.parent/'survey'/'matched.json'
    if matched.exists():
        for label,d in json.loads(matched.read_bytes()).items():
            eye=np.asarray(d['pos']);forward=np.asarray(d['forward'])
            right=np.cross(forward,[0.,0.,1.]);right/=np.linalg.norm(right);up=np.cross(right,forward)
            rel=full[:,:3]-eye;z=rel@forward
            x=z*.5*d['sensor_width']/d['lens_mm']
            inside=(np.abs(rel@right)<x)&(np.abs(rel@up)<x*9/16)&(z>0.)
            radius=np.linalg.norm(rel,axis=1)
            q['frustum_at_16_9'][label]={str(r):[int(np.sum(inside&(radius<=r)&(full[:,9]>=4))),int(np.sum(inside&(radius<=r)&(full[:,9]<4)))]for r in (20,30,40,60,100,160)}
    base_shot('reference.png',False,out)
    for k in ('groups.npz','points.npz'):
        p=A/k;src=A/('pending_'+k)
        if p.exists():
            assert checksum(p)==checksum(src), 'Refusing to change an already released file: '+k
            src.unlink()
        else:src.replace(p)
    assert checksum(A/'points.npz')==q['sha256'] and checksum(A/'groups.npz')==q['groups_sha256']
    assert sum(map(len,np.load(A/'points.npz').values()))==len(full)
    q['qa_peak_MB']=rss()
    (A/'review.json').write_text(json.dumps(q,ensure_ascii=False,indent=2),'utf8')
    print(json.dumps(q,ensure_ascii=False),flush=True)
if __name__=='__main__':
    qa(prune())
