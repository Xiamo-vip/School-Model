"""Read-only shared raster inputs and horizontal composition axes for the reference shot."""
import os,sys
from pathlib import Path
A=Path(__file__).resolve().parent;P=A.parent
os.environ.update(NUMBA_CACHE_DIR=str(A/'cache'),OMP_NUM_THREADS='1',OPENBLAS_NUM_THREADS='1')
sys.path.insert(0,str(P))
import json,numpy as np,cv2,psutil
from scipy.spatial import cKDTree
from tiles import X0,Y0,L,K,pad
cv2.setNumThreads(1)
O=np.array([147.67409598,85.43527180])
Q=np.array([[.35261771,-.93576747],[.93576747,.35261771]])
def xy(p):return np.asarray(p)@Q.T+O
def uv(p):return (np.asarray(p)[:,:2]-O)@Q
def dist(kd,xy):return kd.query(xy[:,:2],workers=1,distance_upper_bound=20)[0]
def focus(p):
    return (p[:,0]>=99)&(p[:,0]<=151)&(p[:,1]>=68)&(p[:,1]<=124)
def snap(p):
    return (np.floor(p[:,:2]*K)+.5)/K
def tilegroups(p):
    ij=np.floor((p[:,:2]-[X0,Y0])*K).astype('i')
    key=np.floor_divide(ij[:,1],L)*100+np.floor_divide(ij[:,0],L)
    for k in np.unique(key):
        x,y=int(k%100),int(k//100)
        file=A/'cache'/('%02d_%02d.npz'%(x,y))
        if not file.is_file():continue
        take=np.flatnonzero(key==k)
        shift=np.array([x*L-pad,y*L-pad])
        local=(ij[take]-shift)
        with np.load(file,allow_pickle=False)as data:
            yield take,data['ids'],data['cm'],local[:,::-1].copy(),shift/K
def sample(p):
    ids=np.zeros(len(p),'i');cm=np.zeros(len(p),'uint8')
    for take,mm,cc,ij,off in tilegroups(p):
        i,j=ij.T;ids[take]=mm[i,j];cm[take]=cc[i,j]
    return ids,cm
def oldlayers():
    data=json.loads((P/'data.json').read_bytes())
    anc=np.load(P/'anchors.npz')
    trees=np.vstack((anc['trees'],np.array([o[1:3]for o in data['trees']])))
    base=np.load(P/'points.npz')
    bushes=np.vstack((anc['shrub'],base['shrub'][:,:2],base['azalea'][:,:2]))
    herb=np.vstack((base['tussock'][:,:2],base['flower'][:,:2],base['fern'][:,:2]))
    # Distinguish woody blockers from low V13/V14 flowers and groundcover.
    # Old turf sheets occupy the same ground deliberately; reserve live stems only.
    if (A/'oldherb.npz').is_file():
        additional=np.load(A/'oldherb.npz')['p']
    else:
        points=np.load(P.parent/'survey'/'xyz.npz')
        additional=np.vstack([points[k][:,:2]for k in points if any(w in k for w in (
            '芒草','麦冬','野禾','肾蕨','一串红','金鸡菊','滨菊','鸢尾','秋海棠'))])
        np.savez_compressed(A/'oldherb.npz',p=additional)
    return trees,bushes,np.vstack((herb,additional))
def rss():
    m=psutil.Process().memory_info()
    return round((getattr(m,'peak_wset',m.rss))/1.e6,1)
def base_shot(out='shot_labels.png',draw_grid=True,new=None):
    u0=-27;v0=-2;u1=32;v1=50;sz=20
    x,y=np.meshgrid(np.arange(u0,u1,.1),np.arange(v1,v0,-.1))
    p=xy(np.c_[x.ravel(),y.ravel()])
    t,cm=sample(p)
    color=np.array([[232,231,229],[155,159,156],[170,120,62],[210,225,231],[243,245,241],[118,138,114],[138,181,138],[106,154,112],[99,155,109]],'uint8')
    k=-t;k[t>0]=6;k[cm>=76]=7;k[cm>=177]=8
    src=cv2.resize(color[k].reshape(x.shape+(3,)),None,fx=sz/10,fy=sz/10,interpolation=cv2.INTER_NEAREST)
    def pt(a,b):
        return int(round((a-u0)*sz)),int(round((v1-b)*sz))
    if draw_grid:
        for u in range(-25,31,5):
            cv2.line(src,pt(u,v0),pt(u,v1),(132,153,150),1)
            for v in [0,16,41,49]:cv2.putText(src,str(u),pt(u,v),cv2.FONT_HERSHEY_SIMPLEX,.37,(40,40,40),1,cv2.LINE_AA)
        for v in range(0,51,5):
            cv2.line(src,pt(u0,v),pt(u1,v),(132,153,150),1)
            for u in [-26.5,0.6,31]:cv2.putText(src,str(v),pt(u,v),cv2.FONT_HERSHEY_SIMPLEX,.37,(40,40,40),1,cv2.LINE_AA)
    trees,bushes,herb=oldlayers()
    def dots(p,r,c):
        for u,v in uv(p):
            if u0-1<u<u1+1 and v0-1<v<v1+1:
                cv2.circle(src,pt(u,v),max(1,round(r*sz)),c,-1,cv2.LINE_AA)
    dots(herb,.064,(94,132,88));dots(bushes,.352,(106,103,74));dots(trees,.27,(45,48,74))
    if new is not None:
        for k,r,c in [('shrub',.47,(70,100,40)),('azalea',.44,(145,119,212)),('tussock',.165,(80,133,109)),('fern',.183,(98,101,26)),('flower',.11,(163,229,251))]:
            dots(new[k],r,c)
    cv2.imencode('.png',src)[1].tofile(A/out)
if __name__=='__main__':
    base_shot();print('peak',rss())
