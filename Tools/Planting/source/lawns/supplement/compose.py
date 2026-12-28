"""Understorey composition for the two V20 camera angles. No original records edited.
All local coordinates are metres; U runs along the front path and V heads to the lake.
This is a separate layer for concatenation at installation time.
"""
from site20 import *
from scatter import KEYS, normals, fitsurface, PARAMS, poisson
from raster import identify
from guard import bucketize, guard
from scipy.spatial.distance import cdist
from collections import Counter
import hashlib,math,time
seed=20273161
rng=np.random.default_rng(seed)
# Quadratic controls in the reference's horizontal frame. A zero count means
# a break in the evergreen tier, with only a ribbon of pollinator flowers.
PROMENADE=[
('South • path return',5,(-19.6,8.46),(-17.2,8.65),(-16.35,5.61)),
('South • camphor wing',5,(-8.74,8.61),(-7.19,6.70),(-5.46,6.05)),
('South • low hook',0,(-4.75,5.74),(-3.3,5.25),(-1.46,6.19)),
('South • camphor head',5,(-2.34,8.47),(-.92,9.23),(1.49,8.09)),
('South • grass window',0,(1.46,7.78),(3.17,6.61),(5.67,7.62)),
('South • golden fringe',0,(6.04,8.22),(7.80,7.48),(9.19,8.88)),
('South • ginkgo apron',6,(9.68,6.55),(11.74,5.69),(14.25,7.53)),
('South • broken flank',0,(14.15,8.03),(15.90,8.23),(16.65,9.42)),
('South • sakura crescent',6,(17.09,5.14),(16.23,7.93),(20.6,8.03)),
('South • raised end',0,(22.33,6.34),(23.73,8.51),(26.15,8.43)),
('West • corner toe',5,(-19.9,18.51),(-18.27,17.04),(-16.48,18.9)),
('West • cherry fan',6,(-18.53,20.98),(-16.72,22.5),(-13.52,21.75)),
('West • petal tip',0,(-12.72,20.52),(-10.84,20.47),(-9.56,18.12)),
('West • echoes',0,(-11.47,17.71),(-9.86,16.38),(-6.36,17.41)),
('South edge • daisies',0,(-3.74,18.56),(-1.41,17.60),(1.50,18.47)),
('Elm • west bank',0,(-5.47,24.15),(-4.15,21.86),(-2.48,22.08)),
('Elm • bright lip',4,(-1.86,21.66),(.01,21.69),(1.32,23.07)),
('East • cherry wing',5,(7.11,24.19),(8.61,23.18),(10.79,24.73)),
('East • deep curve',6,(11.25,22.73),(13.61,21.17),(15.97,23.09)),
('East • amber break',0,(14.54,19.88),(15.66,18.22),(18.83,18.37)),
('East • long tail',6,(17.8,21.77),(19.23,19.49),(22.46,19.98)),
('East • day line',0,(24.15,23.84),(22.68,23.03),(21.52,24.66)),
('East • road shoulder',5,(25.34,24.32),(27.46,26.44),(28.55,25.2)),
('East • shade at gate',0,(21.36,28.61),(23.44,27.87),(25.73,29.45)),
('Rear • cherries',6,(-18.18,30.45),(-15.61,29.66),(-14.44,32.31)),
('Rear • two dawn redwoods',6,(-12.86,34.11),(-10.52,35.27),(-8.54,32.98)),
('Rear • pine line',0,(-6.38,35.58),(-3.67,34.06),(-1.95,35.93)),
('Rear • lawn window',0,(-1.42,37.33),(.68,36.47),(3.31,37.7)),
('Rear • Cinnamomum',5,(.32,39.66),(2.55,40.41),(3.79,41.85)),
('Rear • hanging wing',6,(5.37,31.62),(7.37,30.15),(9.88,31.62)),
('Rear • jacaranda edge',6,(12.91,34.83),(13.45,37.59),(16.44,37.03)),
('Rear • path dogleg',0,(17.82,39.44),(20.24,38.71),(21.51,41.53)),
('Rear • cherries 02',4,(22.64,43.27),(24.37,44.56),(25.94,42.45)),
('Opposite • rose',6,(-23.14,41.62),(-21.32,40.61),(-18.83,42.83)),
('Opposite • willow',4,(-15.01,44.82),(-13.73,43.00),(-11.93,43.62)),
('Opposite • wave',0,(-10.96,46.62),(-9.17,47.19),(-6.94,46.72)),
('Opposite • planting',5,(-4.42,49.19),(-2.04,48.19),(-.21,48.31))]
sha='e8a2fe7315ffa788a68eeb5406c89faaedd96c289915b91f2a78ba3cd7a83efd'
assert hashlib.sha256((P/'points.npz').read_bytes()).hexdigest()==sha
oldtree,oldbush,oldherb=oldlayers()
KT=cKDTree(oldtree);KB=cKDTree(oldbush);KH=cKDTree(oldherb)
ground=np.load(P/'ground.npz')
gt=ground['t'];typ=ground['typ']
gn=normals(gt.astype('d'));origin=gt[:,0].astype('d')
data=json.loads((P/'data.json').read_bytes())
conf=PARAMS.copy()
conf[1,1]=.49 # account for height modulation in campus_plants.field()
conf[4,2]=.72;conf[5,2]=.73
def surface(raw):
    # candidates: x,y,scale,kind,group,random,rank. Keep the original local
    # surface formula; shift only XY indexing for each 64 m tile.
    raw[:,:2]=snap(raw)
    out=np.zeros((len(raw),12))
    for take,mm,cc,ij,offset in tilegroups(raw[:,:2]):
        k=mm[ij[:,0],ij[:,1]]
        allowed=np.isin(typ[np.maximum(k,0)],[1,2])&(k>0)
        if not allowed.any():continue
        # A shift of both world origin and triangle origins preserves heights.
        used=np.unique(mm[mm>0])
        origin[used,:2]-=offset
        for kind in np.unique(raw[take,3]).astype('i'):
            if kind<=0:continue
            use=(raw[take,3]==kind)&allowed
            inds=take[use]
            if not len(inds):continue
            good=fitsurface(mm,typ,origin,gn,cc,kind,ij[use],raw[inds,2],conf)
            out[inds,:2]=raw[inds,:2]
            out[inds,2:6]=good[:,:4]
            out[inds,6]=rng.random(len(inds))*math.tau
            out[inds,7]=good[:,4];out[inds,8]=raw[inds,5]
            out[inds,9]=kind;out[inds,10]=raw[inds,4];out[inds,11]=raw[inds,6]
        origin[used,:2]+=offset
    return out[(out[:,7]>0.)&(out[:,2]>-.04)&(out[:,5]>.956)]
def exact(p):
    # Reuse previous geometric guard with unchanged source triangles and
    # margins. Only non-plantable terrain may mask a planting site.
    p=p.astype('f').astype('d')
    mm,_=sample(p)
    bad=np.full(len(p),-1,'i')
    assert mm.min()>0
    tri=gt[mm].astype('d')
    inside=np.ones(len(p),bool)
    D=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])[:,2]
    for j in range(3):
        h=tri[:,j,:2]-p[:,:2];l=tri[:,(j+1)%3,:2]-p[:,:2]
        inside&=(h[:,0]*l[:,1]-h[:,1]*l[:,0])/D>=-1.e-5
    bad[~inside]=-2
    n=gn[mm];sink=((tri[:,0]-p[:,:3])*n).sum(1)/n[:,2]
    bad[(sink<0)|(sink>.041)]=-3
    test=p.copy();test[:,2]+=sink
    k=p[:,9].astype('i')
    radii=(conf[k,0]+conf[k,1]*np.sqrt(np.maximum(0.,1.-n[:,2]**2)))*p[:,7]+.032
    heads,prev=bucketize(test)
    mats=data['mats'];names=data['names']
    table={}
    for j in range(data['chunks']):
        with np.load(P/('projected_%02d.npz'%j)) as a:
            t=a['tri'];tags=a['tags']
        key=tags[:,0].astype('i')*len(mats)+tags[:,1]
        lut=np.zeros(key.max()+1,'i1')
        for ident in np.unique(key):
            lut[ident]=identify(mats[ident%len(mats)],names[ident//len(mats)])
        z=lut[key];idx=np.flatnonzero(z>0)
        for a in range(0,len(idx),50000):
            sel=idx[a:a+50000];g=t[sel].astype('d')
            N=np.cross(g[:,1]-g[:,0],g[:,2]-g[:,0])
            steep=np.abs(N[:,2])<np.linalg.norm(N,axis=1)*.85
            z[sel[steep]]=-1
        guard(z,key,t,test,radii,heads,prev,bad)
    for i,j in Counter(bad[bad!=-1]).items():
        table[names[i//len(mats)]+' '+mats[i%len(mats)] if i>=0 else 'base']='%d'%j
    return p[bad==-1],table
def site_list():
    base=[(name,n,xy([a,b,c]),1.)for name,n,a,b,c in PROMENADE]
    # Additional islands on lake shoulders, in residential groves and on quiet
    # stretches of the campus's outer avenue. Keep sight lines through the plaza.
    lawn=np.load(P/'points.npz')['lawn']
    lawn=lawn[(lawn[:,5]>.978)&(lawn[:,2]>.02)&(lawn[:,2]<9.5)&(lawn[:,7]>.78)]
    p=lawn[:,:2].astype('d');u,v=uv(p).T;x,y=p.T
    d,it=KT.query(p)
    eligible=(d>1.35)&(d<3.15)&(dist(KB,p)>1.08)&(dist(KH,p)>.35)
    eligible&=~((u>-28)&(u<32)&(v>-4)&(v<53))
    eligible&=~((x>58)&(x<190)&(y>-155)&(y<-47)) # the near-field MX walk is kept open
    eligible&=~((x>-30)&(x<30)&(y<-60))
    eligible&=~((x<-370)&(x>-510)&(y>45)&(y<268))
    eligible&=~((x<-210)&(x>-335)&(y>20)&(y<218))
    candidates=p[eligible]
    nearest=oldtree[it[eligible]]; x,y=candidates.T
    lake=((x>-164)&(x<158)&(y>-69)&(y<155))
    mid=((x>-236)&(x<240)&(y>-194)&(y<245))
    r=np.where(lake,2.05,np.where(mid,2.91,3.51))
    priority=rng.random(len(r))/(1.+3.*lake+1.35*mid)
    ordered=np.argsort(priority)
    keep=ordered[poisson(candidates[ordered],r[ordered],7.04,X0,Y0,1168,816)]
    parts=(keep[lake[keep]][:100],keep[mid[keep]&~lake[keep]][:96],keep[~mid[keep]][:122])
    for label,selection in zip(('Lake','Court','Avenue'),parts):
        for j,k in enumerate(selection):
            c=candidates[k]; normal=nearest[k]-c;normal/=np.linalg.norm(normal)
            target=int(rng.integers(4,8));length=(target-1)*rng.uniform(.74,.94)
            theta=rng.uniform(-.48,.48)
            tangent=np.array([normal[1],-normal[0]])*np.cos(theta)+normal*np.sin(theta)
            arc=normal*rng.uniform(.29,.71)
            control=np.stack([c-.56*length*tangent+arc,c-arc,c+.51*length*tangent+arc])
            base.append((label+' %03d'%j,target,control,1. if label=='Lake'else .78))
    return base
def evaluate(controls,u):
    a,b,c=controls
    u=u[:,None]
    t=((1.-u)*(b-a)+u*(c-b))
    t/=np.maximum(.0001,np.linalg.norm(t,axis=1)[:,None])
    normal=np.stack((t[:,1],-t[:,0]),1)
    p=(1.-u)**2*a+2.*u*(1.-u)*b+u**2*c
    return p,normal
def sample_wood(paths):
    raw=[]
    for j,(label,count,b,strength)in enumerate(paths):
        if count==0:continue
        # Juvenile shoots fan out around the mature centre. Shorter plants sit
        # on the side facing the viewer, not at random points all over the lawn.
        u0=np.linspace(.04,.96,count)
        flower=(np.arange(count)+int(rng.integers(0,count)))%count<rng.integers(1,1+int(math.ceil(count*.51)))
        order=rng.permutation(count)
        phase=rng.uniform(0,math.tau)
        for r in range(10):
            u=u0+rng.normal(0,.018+min(.074,r*.017),count)
            p,front=evaluate(b,u)
            side=np.sin(u*7.43+phase)*.16+np.where(flower,.236,-.186)+rng.normal(0,.066+min(.40,r*.064),count)
            p+=side[:,None]*front
            kind=4+flower.astype('i')
            # Measured A/B/C prototype heights, kept near 0.6–1.1 metres.
            variant=rng.integers(0,3,count)
            heights=np.where(flower,np.array([.806,.925,.752])[variant],np.array([.941,1.327,.769])[variant])
            wanted=rng.uniform(.728,.988,count)+np.where(flower,-.067,.045)+np.sin(np.pi*np.clip(u,0,1))*.085
            sc=np.clip(wanted/heights,.735,1.205)
            rand=(variant+rng.uniform(.04,.96,count))/3.
            rank=j*100+order+r*.048
            raw.append(np.column_stack((p,sc,kind,np.full(count,j),rand,rank)))
    raw=np.vstack(raw);raw[:,:2]=snap(raw)
    ok=(dist(KT,raw)>.843)&(dist(KB,raw)>.787)&(dist(KH,raw)>.265)
    raw=surface(raw[ok])
    raw=raw[np.argsort(raw[:,11])]
    # Keep one candidate per requested crown. Adjacent shrubs may touch but
    # their structural centres are never stacked.
    used=set();chosen=[];buckets={}
    for i,p in enumerate(raw):
        ident=int(p[11])
        if ident in used:continue
        x,y=map(int,np.floor(p[:2]/1.35));r=.342*p[7]+.071
        bad=False
        for a in range(x-1,x+2):
            for b in range(y-1,y+2):
                for bx,by,br in buckets.get((a,b),()):
                    if (p[0]-bx)**2+(p[1]-by)**2<(r+br)**2:bad=True;break
        if bad:continue
        buckets.setdefault((x,y),[]).append((p[0],p[1],r))
        chosen.append(i);used.add(ident)
    return raw[chosen]
def sample_herb(paths,wood):
    kw=cKDTree(wood[:,:2])
    rows=[];nwood=Counter(wood[:,10].astype(int))
    for j,(label,count,b,strength)in enumerate(paths):
        hero=j<len(PROMENADE)
        if not hero and nwood[j]<3:continue
        factor=(1.68 if hero else strength)*rng.uniform(.91,1.12)
        if not count:factor*=.87
        # A broken exterior flower ribbon, a stratum of sedges and a shaded
        # fern cluster at one end. Match wavelengths at both ends of one island.
        phase=rng.uniform(0,math.tau);fern_side=rng.uniform(.05,.96)
        for kind,n0 in ((1,38),(2,70),(3,15)):
            if kind==3 and rng.random()<.18:continue
            n=int(n0*factor)
            if kind==1:
                u=rng.uniform(-.25,1.25,n)
                side=np.where(rng.random(n)<.33,rng.normal(-.84,.225,n),rng.normal(.78,.25,n))
                sc=rng.uniform(.82,1.21,n)
            elif kind==2:
                parts=rng.integers(2,4)
                humps=np.linspace(-.04,1.07,parts)+rng.normal(0,.056,parts)
                u=humps[rng.integers(0,parts,n)]+rng.normal(0,.142,n)
                side=rng.normal(1.4,.332,n)
                sc=rng.uniform(.87,1.31,n)
            else:
                u=fern_side+rng.normal(0,.215,n)
                side=rng.normal(-.79,.39,n)
                sc=rng.uniform(.81,1.23,n)
            p,front=evaluate(b,u)
            side+=np.sin(6.54*u+phase)*.17+np.sin(12.75*u+phase)*.096
            p+=side[:,None]*front
            nd=len(p)
            rank=rng.uniform(size=nd)
            rows.append(np.column_stack((p,sc,np.full(nd,kind),np.full(nd,j),rng.random(nd),rank)))
    all0=np.vstack(rows);all0[:,:2]=snap(all0)
    valid=(dist(KT,all0)>.404)&(dist(KB,all0)>.43)&(dist(KH,all0)>.208)&(dist(kw,all0)>.493)
    all1=surface(all0[valid])
    all1=all1[np.argsort(all1[:,11])]
    r=np.choose(all1[:,9].astype('i')-1,[.145,.105,.195])*all1[:,7]+.015
    return all1[poisson(all1[:,:2],r,1.,X0,Y0,1168,816)]
def plan():
    paths=site_list()
    print('paths',len(paths),rss(),flush=True)
    wood=sample_wood(paths)
    wood=wood.astype('f').astype('d')
    active=Counter(wood[:,10].astype(int))
    wood=wood[np.array([active[int(i)]>=3 for i in wood[:,10]])]
    print('wood before validation',len(wood),focus(wood).sum(),rss(),flush=True)
    herb=sample_herb(paths,wood)
    print('herbs before validation',len(herb),focus(herb).sum(),rss(),flush=True)
    whole=np.vstack((wood,herb))
    valid,skip=exact(whole)
    nwood=Counter(int(i)for i in valid[valid[:,9]>3,10])
    valid=valid[np.array([(nwood[int(i)]>=3 or paths[int(i)][1]==0)for i in valid[:,10]])]
    data={}; ids={};sizes={}
    for i,k in enumerate(KEYS):
        pick=valid[valid[:,9]==i]
        rng.shuffle(pick)
        data[k]=pick[:,:9].astype('f')
        ids[k]=pick[:,10].astype('i')
        sizes[k]=[len(pick),int(focus(pick).sum())]
    print('RESULT',sizes,'drops',len(whole)-len(valid),rss(),flush=True)
    for j in range(len(PROMENADE)):
        sel=valid[:,10]==j
        print(paths[j][0],nwood[j],int(sel.sum()-nwood[j]))
    np.savez_compressed(A/'trial.npz',**data)
    np.savez_compressed(A/'island_ids.npz',**ids)
    info=dict(seed=seed,base_sha256=sha,sizes=sizes,guard_reject=skip,raw_count=len(whole),final_count=len(valid),
              sites=[dict(label=name,design=count,control=ctrl.tolist(),density=strength)for name,count,ctrl,strength in paths])
    (A/'plan.json').write_text(json.dumps(info,indent=1,ensure_ascii=False),'utf8')
    base_shot('trial.png',False,data)
    print('OK',rss(),flush=True)
if __name__=='__main__':plan()
