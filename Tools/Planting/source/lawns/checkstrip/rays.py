"""Two-pixel inspection: only the recorded V18.1 projections, reference pose and points."""
from pathlib import Path
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
import json,numpy as np
A=Path(__file__).resolve().parent;P=A.parent
m=json.loads((P/'data.json').read_bytes())
cam=json.loads((P.parent/'survey'/'matched.json').read_bytes())['1']
eye=np.array(cam['pos'])
forward=np.array(cam['forward']);forward/=np.linalg.norm(forward)
right=np.cross(forward,[0.,0.,1]);right/=np.linalg.norm(right)
up=np.cross(right,forward);fpx=1920*cam['lens_mm']/cam['sensor_width']
def ray(px,py):
 return forward+right*((px+.5-960)/fpx)+up*((540-py-.5)/fpx)
sub=[];keys=[]
for j in range(m['chunks']):
 with np.load(P/('projected_%02d.npz'%j))as h:
  t=h['tri'];tag=h['tags']
  s=(t[:,:,0].max(1)>77)&(t[:,:,0].min(1)<132)&(t[:,:,1].min(1)<80)&(t[:,:,1].max(1)>29)&(t[:,:,2].min(1)<8.2)&(t[:,:,2].max(1)>-0.2)
  sub.append(t[s]);keys.append(tag[s])
tri=np.vstack(sub).astype('d')
ik=np.vstack(keys).astype('i')
def title(j):
 n,w=ik[j];return m['names'][n]+' / '+m['mats'][w]
def make(A):
 a,b,c=A.transpose(1,0,2)
 e=b-a;g=c-a;norm=np.cross(e,g)
 return a,e,g,norm
a,e,g,norm=make(tri)
def hit(r,origin=eye):
 o=origin-a
 denom=norm@r
 numerator=np.einsum('ij,ij->i',norm,o)
 t=-numerator/(denom+1e-22)
 j=np.flatnonzero((t>.01)&(t<48))
 pt=o[j]+t[j,None]*r
 v=np.einsum('ij,ij->i',np.cross(pt,g[j]),norm[j])/(norm[j]**2).sum(1)
 u=np.einsum('ij,ij->i',np.cross(e[j],pt),norm[j])/(norm[j]**2).sum(1)
 k=j[(u>=-.00001)&(v>=-.00001)&(u+v<=1.00001)]
 k=k[t[k].argsort()]
 return origin+t[k,None]*r,k
lawn=np.load(P/'points.npz')['lawn'].astype('d')
def counts(x,lawn):
 dx,dy=lawn[:,0]-x[0],lawn[:,1]-x[1]
 good=dx**2+dy**2<2**2
 near=lawn[good]
 d=x[:2]-near[:,:2]
 nx,ny,nz=near[:,3:6].T
 gain=(d[:,0]*nx+d[:,1]*ny)/(nz*(nz+1.))
 tx=d[:,0]+nx*gain;ty=d[:,1]+ny*gain
 s=np.sin(near[:,6]);c=np.cos(near[:,6])
 keep=np.maximum(np.abs(tx*c+ty*s),np.abs(ty*c-tx*s))<.8*near[:,7]
 z=near[:,2]-(d[:,0]*nx+d[:,1]*ny)/nz
 return near[keep],(z[keep]-x[2])*1e3
print('number of triangles',len(tri))

new=np.load(A/'points.npz')['lawn'].astype('d')
summary=[]
for x,y in [(200,810),(320,800),(458,813),(536,774),(584,750)]:
    xyz,parts=hit(ray(x,y));pt=xyz[0]
    before=len(counts(pt,lawn)[0]);plus=len(counts(pt,new)[0])
    print(x,y,pt.round(6),title(parts[0]),before,plus)
    if x<400: assert before==0 and plus>0
    summary.append(dict(pixel_xy=[x,y],first_hit=pt.tolist(),surface=title(parts[0]),base_tiles=before,extra_tiles=plus))
(A/'rays.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False),'utf8')
