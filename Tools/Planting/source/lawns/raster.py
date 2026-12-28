"""V20: top-surface raster, world XY and Z metres. No virtual terrain or external data.
Requires NumPy, Numba and OpenCV. Run after extract.py in the same folder.
"""
from pathlib import Path
import numpy as np, json, sys, time, os
P=Path(__file__).resolve().parent
os.environ.update(OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='2')
sys.path.append(str(P.parents[1]/'v14'/'numdeps'))
from numba import njit
import cv2
cv2.setNumThreads(2)

X0=-672; Y0=-272; W=1168; H=816; K=10
@njit(cache=True)
def raster(t, code, ids, zmap, idmap):
    h,w=zmap.shape
    for i in range(len(t)):
        ax=(float(t[i,0,0])-X0)*K-0.5
        ay=(float(t[i,0,1])-Y0)*K-0.5
        bx=(float(t[i,1,0])-X0)*K-0.5
        by=(float(t[i,1,1])-Y0)*K-0.5
        cx=(float(t[i,2,0])-X0)*K-0.5
        cy=(float(t[i,2,1])-Y0)*K-0.5
        az=float(t[i,0,2])
        bz=float(t[i,1,2])-az
        cz=float(t[i,2,2])-az
        x0=max(0,int(np.ceil(min(ax,bx,cx))))
        x1=min(w-1,int(np.floor(max(ax,bx,cx))))
        y0=max(0,int(np.ceil(min(ay,by,cy))))
        y1=min(h-1,int(np.floor(max(ay,by,cy))))
        if x1<x0 or y1<y0:continue
        bx-=ax;by-=ay;cx-=ax;cy-=ay
        D=bx*cy-by*cx
        if abs(D)<1e-10:continue
        xx=cy/D;xy=-cx/D;yx=-by/D;yy=bx/D
        ddx=xx*bz+yx*cz
        ddy=xy*bz+yy*cz
        # Avoid hardscape at coplanar seams, including lines painted on grade.
        bias=0.008 if code[i]<0 else 0.
        idx=ids[i]
        for y in range(y0,y1+1):
            v=y-ay
            a=v*xy; b=v*yy; row=v*ddy+az+bias
            for x in range(x0,x1+1):
                u=x-ax
                p=u*xx+a; q=u*yx+b
                if p>=-1e-8 and q>=-1e-8 and p+q<=1.00000001:
                    z=u*ddx+row
                    if z>zmap[y,x]:
                        zmap[y,x]=z;idmap[y,x]=idx

def identify(m,n):
    # Existing hand-placed 2–9 cm blades at the MX water court are ground cover,
    # not blockers or a surface from which another plant should grow.
    if m=='MW · grass' and n.startswith('V17 · MW04｜'):return 0
    if m=='MW · grass':return 1
    if m=='MW · herb' and not n.startswith(('PITCH','TRACK','校前区','运动区','路网')):return 2
    if m in ('V17 · 秋草 · 斜院','V17 · 秋草 · 卷纹'):return 3
    if m.startswith('V17 · 林坡｜苔草与落叶'):return 4
    if m=='V14 · loam'and any(w in n for w in ('绿岛','花坛','草坡','林下','植床','树池','种植池')):return 2
    if m in ('MW · water','MW · pool')or '水面'in m:return -2
    if m in ('MW · tarmac','MW · paver','MW · verge','MW · plaza','MW · stone','V14 · brickPath','V14 · kerb','MW · track','MW · rubber','MW · court'):return -3
    if m in ('V14 · 山村草木','MW · edge','MW · rim','MW · cliff'):return -4
    if m in ('V14 · 林缘','V14 · 次生林'):return -5
    return -1
def map_preview(ids,gs):
    cols=np.array([[250,245,235],[170,180,177],[58,124,166],[236,224,206],[250,245,235],[112,134,115],[131,163,94],[147,186,129],[123,157,87],[90,128,87]],'uint8')
    k=-ids
    ok=ids>0
    k[ok]=gs[ids[ok]]+5
    return cols[k][::-1,:,::-1].copy()
if __name__=='__main__':
    m=json.loads((P/'data.json').read_bytes())
    t0=time.time()
    mats=m['mats'];names=m['names']
    zmap=np.full((H*K,W*K),-1000,'f')
    idmap=np.zeros_like(zmap,dtype='i')
    gtri=[np.zeros((1,3,3),'f')]; gtyp=[np.zeros(1,'i1')]; gtag=[np.zeros((1,2),'u2')]
    offset=1
    for j in range(m['chunks']):
        a=np.load(P/('projected_%02d.npz'%j))
        t=a['tri']; tags=a['tags']
        tagindex=tags[:,0].astype('i')*len(mats)+tags[:,1]
        lut=np.zeros(tagindex.max()+1,'i1')
        for u in np.unique(tagindex):
            lut[u]=identify(mats[u%len(mats)],names[u//len(mats)])
        code=lut[tagindex]
        valid=(code>0)
        # Conservative normal test: only upward-facing terrain (either vertex winding).
        ground=t[valid].astype('d')
        N=np.cross(ground[:,1]-ground[:,0],ground[:,2]-ground[:,0])
        ok=(np.abs(N[:,2])>=np.linalg.norm(N,axis=1)*.85)&(np.abs(N[:,2])>.00099)
        code[np.flatnonzero(valid)[~ok]]=-1
        valid=(code>0)
        ids=code.astype('i')
        ids[valid]=np.arange(offset,offset+int(valid.sum()),dtype='i')
        gtri.append(t[valid]); gtyp.append(code[valid]);gtag.append(tags[valid])
        offset+=int(valid.sum())
        keep=code!=0
        raster(t[keep],code[keep],ids[keep],zmap,idmap)
        print('chunk',j,offset,round(time.time()-t0,2),flush=True)
    del t,tags,ground,N,valid,keep,code,tagindex,lut,ids
    idmap[(zmap<-.225)&(idmap>0)]=-4
    gs=np.concatenate(gtyp);gt=np.concatenate(gtri);gk=np.concatenate(gtag)
    del gtri,gtyp,gtag
    # Save integer surface references. Reconstruct height from original measured triangle.
    np.savez_compressed(P/'ground.npz',t=gt,typ=gs,tag=gk)
    np.savez_compressed(P/'mask.npz',ids=idmap)
    del zmap
    img=map_preview(idmap[K//2::K,K//2::K],gs)
    cv2.imencode('.png',img)[1].tofile(P/'map.png')
    x0,y0,x1,y1=88,56,166,137
    crop=idmap[(y0-Y0)*K:(y1-Y0)*K,(x0-X0)*K:(x1-X0)*K]
    img=map_preview(crop,gs)
    cv2.imencode('.png',img)[1].tofile(P/'focus.png')
    for key,mk in [('all',idmap),('shot',idmap[(68-Y0)*K:(124-Y0)*K,(99-X0)*K:(151-X0)*K])]:
        a=np.bincount(gs[mk[mk>0]],minlength=5)/K**2
        print(key,'plantable m2 per type',a,a.sum(),flush=True)
    print('raster complete',round(time.time()-t0,2),flush=True)
