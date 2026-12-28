"""V20 | UV atlas baking for real-time vegetation. Run under Python with OpenCV, NumPy, Pillow & SciPy.
Build derived textures, not renders. Coordinates in this module are in texels, origin upper left.
Online texture manifest work/v20/ref/sources.json. CC0 asset sources are credited in the project."""
from pathlib import Path
from math import sin,cos,pi,sqrt,tau
import random,json,math
from PIL import Image
import cv2 as cv
import numpy as np
from scipy.ndimage import distance_transform_edt
cv.setNumThreads(2)
ROOT=Path(__file__).resolve().parents[2]
SRC=ROOT/'work/v20/ref'; OUT=ROOT/'hanjiang_v20/Textures'
OLD=ROOT/'work/v14/assets'
def read(p):return np.array(Image.open(p).convert('RGB'))
def luma(x):return x[...,0]*.25+x[...,1]*.59+x[...,2]*.16
def sat(x):return np.clip(x,0,255).astype('uint8')
def save(name,rgb,q=94):
    im=Image.fromarray(sat(rgb))
    im.save(OUT/name,quality=q,subsampling=0,compress_level=6)
def renorm(vec):return vec/np.maximum(np.linalg.norm(vec,axis=2,keepdims=True),.001)
def bark():
    # Multi-scale normal/AO transfer in tangent space: 2K relief sampled into a tileable low-poly material.
    for stem,src,res in [('Bark','tree_bark_03','2k'),('Cherry','sakura_bark','1k'),('Sward','grass_ground','2k')]:
        get=lambda k:read(SRC/f'{src}_{k}_{res}.jpg').astype('f')
        c=get('diff');n=get('nor_gl')/127.5-1;orm=get('arm');orm[:,:,2]=0
        lum=luma(c)
        if stem=='Bark':
            h=get('disp')[...,0]/255
            # Height-derived fine normals and a horizon occlusion integral in eight directions.
            gradX=(np.roll(h,1,axis=1)-np.roll(h,-1,axis=1))
            gradY=(np.roll(h,-1,axis=0)-np.roll(h,1,axis=0))
            n[...,0]+=gradX*1.36;n[...,1]+=gradY*1.36
            occ=h*0
            for i,j in [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]:
                values=0.
                for t in [1,2,4,9,18,36]:
                    rise=(np.roll(h,(i*t,j*t),axis=(0,1))-h)*31
                    slope=rise/(t*sqrt(i*i+j*j))
                    values=np.maximum(values,slope/np.sqrt(1+slope*slope))
                occ+=values/8
            orm[...,0]=np.maximum(55,orm[...,0]*(1-occ*.30))
            c=(c*.49+lum[:,:,None]*.51)*[.79,.735,.69]
        if stem=='Cherry': c*=np.array([.84,.825,.83])
        if stem=='Sward':
            # Turf is living ground, rather than a second layer of uniform green plastic.
            patch=cv.GaussianBlur(lum,(0,0),11)
            c=c*[.34,.52,.35]+lum[:,:,None]*[.58,.77,.28]+(patch-98)[:,:,None]*[.47,.34,.20]
            orm[...,1]=np.maximum(181,orm[...,1])
            n[...,:2]*=.68
        save(stem+'_Base.jpg',c);save(stem+'_NormalGL.jpg',(renorm(n)+1)*127.5,96)
        save(stem+'_ORM.png',orm)
def cut(path,first,fmt='leaves'):
    get=lambda k:next(path.glob(first+'_'+fmt+'_'+k+'_2k.*'))
    c=read(get('diff'));n=read(get('nor_gl'));o=read(get('arm'));a=np.array(Image.open(get('alpha')).convert('L'))
    cnt,label,stats,_=cv.connectedComponentsWithStats((a>105).astype('uint8'))
    res=[]
    for i,(x,y,w,h,t) in enumerate(stats):
        if not i or t<48000 or w>1950:continue
        sec=(slice(y,y+h),slice(x,x+w))
        mask=sat((label[sec]==i)*a[sec]);r=np.dstack((c[sec],n[sec],o[sec],mask))
        if first=='jacaranda_tree':r=np.rot90(r)
        res.append(r.copy())
    return res
L=cut(SRC,'island_tree_02')
J=cut(OLD/'jacaranda_tree/textures','jacaranda_tree')[:2]
P=cut(SRC,'pine_tree_01','twig')[:1]
# The first three channels of the image are visible albedo. Alpha is stored separately and edge-dilated for filtering.
S=512
def setpixel(p):
    return tuple(int(x) for x in p)
def tint_leaf(src,w,h,angle,color,light):
    tex=np.dstack([cv.resize(src[:,:,i:i+3],(w,h),interpolation=cv.INTER_AREA) for i in (0,3,6,9)])
    col=tex[...,:3].astype('f');mu=luma(col);ok=tex[...,9]>0
    shade=(mu/np.maximum(30,np.mean(mu[ok]))).clip(.30,1.65)
    tex[:,:,:3]=sat(np.array(color)*(shade[...,None]**.82)*light*.88+col*.12)
    # Rotate tangent X,Y with the blade; preserve visible veins but soften surface response.
    n=(tex[...,3:6].astype('f')/127.5-1)
    x,y=n[:,:,0]*.61,n[:,:,1]*.61
    n[:,:,0]=x*cos(angle)+y*sin(angle)
    n[:,:,1]=-x*sin(angle)+y*cos(angle)
    tex[...,3:6]=sat((renorm(n)+1)*127.5)
    tex[...,6]=sat(tex[...,6]*.32+171);tex[...,7]=np.clip(tex[...,7],128,207);tex[...,8]=0
    return tex
from leaf_profiles import profile
class Tile:
    def __init__(self,i,extra=False):
        self.extra=extra
        self.i=i;self.r=random.Random(4091+i*29);self.a=np.zeros((S,S,10),'uint8');self.al=self.a[...,9]
        self.a[:,:,:]=[83,108,50,128,128,255,255,177,0,0]
    def stamp(self,src,base,direction,length,ratio,col,light=1):
        w,h=max(4,int(length*ratio)),max(4,int(length))
        ang=math.atan2(direction[0],-direction[1])
        pic=tint_leaf(src,w,h,ang,col,light)
        m=cv.getRotationMatrix2D((w*.5,h-.75),-ang*180/pi,1)
        box=np.array([[0,0,1],[w,0,1],[w,h,1],[0,h,1]])@m.T
        m[:,2]+=base-[w*.5,h-.75];box+=base-[w*.5,h-.75]
        lo=np.maximum(0,np.floor(box.min(0)-1).astype(int));hi=np.minimum(S,np.ceil(box.max(0)+1).astype(int))
        if np.any(lo>=hi):return
        m[:,2]-=lo
        # Warp contiguous planes for portable OpenCV channel support.
        dab=np.concatenate([cv.warpAffine(pic[:,:,i:i+3],m,tuple(hi-lo),flags=cv.INTER_LINEAR,borderMode=cv.BORDER_CONSTANT).reshape(hi[1]-lo[1],hi[0]-lo[0],-1) for i in (0,3,6,9)],axis=2)
        dst=self.a[lo[1]:hi[1],lo[0]:hi[0]]
        np.copyto(dst,dab,where=(dab[:,:,9:]>85))
    def stroke(self,a,b,t,c):
        pt,qt=setpixel(a),setpixel(b)
        lo=np.maximum(np.minimum(pt,qt)-np.int32(t+2),0);hi=np.minimum(np.maximum(pt,qt)+np.int32(t+3),S)
        if min(hi-lo)<1:return
        m=np.zeros((hi[1]-lo[1],hi[0]-lo[0]),'uint8')
        cv.line(m,tuple(pt-lo),tuple(qt-lo),255,max(1,int(t)),cv.LINE_AA)
        dst=self.a[lo[1]:hi[1],lo[0]:hi[0]];dst[m>80]=[*c,127,133,254,213,195,0,255]
    def floret(self,x,y,r,c,double=True):
        g=self.r;lo=np.maximum(np.floor([x-r-1,y-r-1]).astype(int),0);hi=np.minimum(np.ceil([x+r+1,y+r+1]).astype(int),S)
        if min(hi-lo)<1:return
        sub=self.a[lo[1]:hi[1],lo[0]:hi[0]]
        yy,xx=np.mgrid[lo[1]:hi[1],lo[0]:hi[0]];xx=(xx-x)/r;yy=(yy-y)/r
        radius=np.sqrt(xx*xx+yy*yy);theta=np.arctan2(yy,xx)+g.random()*2*pi
        for f in ([1.,.75,.49] if double else [1.]):
            t=theta*5+f*17.3
            inside=radius<f*(.83+.138*np.cos(t)-.057*np.cos(2*t))
            oc=np.clip(radius*.55+.60-.09*np.cos(t+1)+g.uniform(-.04,.07),.45,1.14)
            sub[inside,:3]=sat(oc[inside,None]*np.array(c))
            sub[inside,3]=sat((xx*59+125+np.sin(t)*12)[inside]);sub[inside,4]=sat((124-yy*58+np.cos(t)*15)[inside]);sub[inside,5:]=[238,234,173,0,255]
        sub[radius<.16,:3]=[227,150,69];sub[radius<.09,:3]=[125,66,40]
        if r>8:
            for j in range(8):
                a=j*tau/8+.05
                u=round(y+r*.235*cos(a)-lo[1]);v=round(x+r*.235*sin(a)-lo[0])
                if 0<=u<sub.shape[0] and 0<=v<sub.shape[1]:sub[u,v,:3]=[255,229,151]
    def make(self):
        i=self.i;g=self.r;U=g.uniform
        if i==14:self.stamp(L[1],np.array([256.,500.]),[0,-1],488,.74,(94,134,54),1.05);return
        if i==15:self.floret(256,256,245,(250,188,198));return
        foliage=[(76,116,58),(113,149,58),(64,108,67),(154,160,55),(122,150,67),(92,139,64),(83,134,62),(55,91,62),(94,116,48),(107,119,55),(81,111,55),(139,61,39),(84,127,65),(112,128,46)]
        blossom={8:(242,153,169),9:(254,220,216),10:(168,142,220),11:(220,89,57),13:(249,195,56)}
        shape=None
        c0=foliage[i];pine=i in (7,12);willow=i in (4,5);jaca=i in (6,10)
        if self.extra:
            shape={0:'tallow',1:'tallow',3:'ginkgo',7:'strap',10:'bauhinia',11:'maple',12:'strap'}.get(i)
            c0={0:(82,128,55),1:(132,153,59),2:(61,102,53),3:(169,177,57),6:(72,114,60),7:(44,83,56),10:(77,120,60),11:(168,64,38),12:(73,113,60)}.get(i,c0)
            blossom={2:(247,218,125),6:(239,79,43),8:(221,90,163),9:(254,243,229),10:(213,87,145),13:(255,202,52)}
            pine=False;jaca=i==6
        rate={8:.55,9:.48,10:.57,13:.51}.get(i,.33)
        if self.extra:rate={2:.18,6:.31,8:.32,9:.14,10:.20,13:.66}.get(i,rate)
        spr=[];flower=[];legs=[];root=np.array([256.,505.]);side0=g.choice([-1,1])
        tip=np.array([256+U(-45,45),87.])
        K=9 if willow else (9 if pine else 8)
        def pt(t):
            return root+(tip-root)*t+np.array([sin(pi*t)*U(-5,2)+sin(t*5)*18*side0,0])
        prev=root;self.rib=[root.tolist()]
        for j in range(K+1):
            t=(j+1)/(K+1);b=pt(t);legs.append((prev,b,5.8-2.9*t));prev=b;self.rib.append(b.tolist())
            if j<K: 
                gs=side0*(-1)**j
                xmag=(1-t*.44)*U(127,194)
                goal=np.array([256+gs*xmag+U(-11,14),max(74,b[1]-U(25,135))])
                if willow:goal[0]=256+gs*U(82,150);goal[1]-=19
            else:
                gs=1;goal=np.array([254+U(-25,31),56]);goal[1]=max(goal[1],b[1]-29)
            v=goal-b;v/=max(.001,np.linalg.norm(v));last=b
            num=6 if jaca else (7 if pine else g.randint(9,14))
            for m in range(num):
                t1=(m+1)/num
                a=b+(goal-b)*t1+[sin(4*t1)*3,4*sin(pi*t1)]
                legs.append((last,a,3.4-t1*1.5));last=a
                side=gs*(-1)**m
                ang=U(.41,1.12)*side if m!=num-1 else U(-.15,.15)
                d=np.array([v[0]*cos(ang)-v[1]*sin(ang),v[0]*sin(ang)+v[1]*cos(ang)])
                if willow:d[0]*=.82;d[1]=min(-.28,d[1]-.32)
                if pine or jaca: d[1]=min(-.22,d[1]-.06)
                d/=np.linalg.norm(d)
                ll=U(42,77)
                if i in [2,3]:ll*=1.09
                if shape in ('maple','ginkgo','bauhinia'):ll*=.91
                if willow:ll=U(64,105)
                if pine:ll=U(69,110)
                if jaca:ll=U(85,125)
                ll=min(ll,(a[1]-9)/max(.15,-d[1]), (a[0]-13)/max(.15,-d[0]),(492-a[0])/max(.15,d[0]))
                if i in blossom and (g.random()<rate or (m>num*.53 and g.random()<rate)):
                    scale=U(12,19) if i in (8,9,13) else U(9,14)
                    if self.extra:scale*={2:.34,6:1.12,8:.74,9:1.34,10:1.62}.get(i,1)
                    flower.append((a,scale))
                if i in (8,9) and g.random()<(.38 if self.extra else .58):continue
                if ll>12:
                    ratio=(.46 if pine else .62 if jaca else .19 if willow else U(.39,.54))
                    if shape is not None:
                        tex=profile(shape,g.randrange(3))
                        ratio={'maple':1.22,'ginkgo':1.04,'tallow':.79,'bauhinia':1.01,'strap':.159}[shape]
                    else:tex=g.choice(P if pine else (J if jaca else L))
                    spr.append((a,d,ll,ratio,tex,U(.75,1.14)*(1.03-a[1]*.00014)))
        for k,a in enumerate(legs):self.stroke(*a,(107,81,55)if not pine else(85,66,44))
        for a,d,ll,ww,tex,l in spr:
            self.stamp(tex,a,d,ll,ww,c0,l)
        for a,rr in flower:
            count=g.randint(3,6)
            if self.extra and i in (9,10):count=g.randint(1,2)
            for j in range(count):
                dx=U(-1.31,1.31);dy=U(-1.45,.95)
                pt=(a[0]+dx*rr,a[1]+dy*rr)
                self.stroke(a,pt,1.6,(139,101,67))
                self.floret(*pt,rr*U(.64,1.18),np.array(blossom[i])*U(.86,1.04),i==8)
    def pad(self):
        a=self.a
        a[:9,:,9]=0;a[-6:,:,9]=0;a[:,:10,9]=0;a[:,-10:,9]=0
        ok=a[:,:,9]>107
        a[:,:,9]=sat(ok.astype('f')*255)
        dis,near=distance_transform_edt(~ok,return_indices=True)
        use=(dis>0)&(dis<16)
        a[use,:9]=a[near[0][use],near[1][use],:9]
        return np.mean(ok)

def sprays(role='Canopy'):
    a=np.zeros((S*4,S*4,10),'uint8');details={}
    for i in range(16):
        tile=Tile(i,role=='Garden');tile.make();occ=tile.pad()
        y=i//4*S;x=i%4*S;a[y:y+S,x:x+S]=tile.a
        # Integrate per-mip alpha area. Each cell sampled independently so adjacent silhouettes cannot bleed.
        scaled=[];mip=tile.al.astype('f')/255
        limits={}
        for n in [512,256,128,64,32,16,8,4]:
            m=cv.resize(mip,(n,n),interpolation=cv.INTER_AREA)
            scaled.append(round(float(np.quantile(m,1-occ)),4))
        # alpha-tested, cell-local tight convex support; store measured hull for geometry generation
        for seg in (1,2,3,4,5):
            rw=[0,1] if seg==1 else ([0,.48,1] if seg==2 else ([0,.33,.70,1] if seg==3 else ([0,.24,.55,.79,1] if seg==4 else [0,.16,.35,.62,.84,1])))
            xx,yy=np.nonzero(mip>.5);u=np.abs((yy+.5)/512-.5);v=1-(xx+.5)/512
            # linear envelope minimizing total transparent pixels
            from scipy.optimize import linprog
            span=np.linspace(0,1,513);rows=np.arange(512);c=np.zeros((512,seg+1));z=np.zeros(512)
            np.maximum.at(z,511-xx,u)
            for j,t in enumerate((rows+.5)/S):
                k=min(np.searchsorted(rw,t)-1,seg-1);std=(t-rw[k])/(rw[k+1]-rw[k]);c[j,k:k+2]=[1-std,std]
            sol=linprog(c.mean(0), -c,-np.minimum(.493,z+.009),bounds=(.026,.497),method='highs')
            assert sol.success
            radii=sol.x if i<14 else np.ones_like(sol.x)*.494
            limits[seg]=[[round(t,5),round(r,5)] for t,r in zip(rw,radii)]
        details[i]={'area':round(float(occ),4),'thresholds':scaled,'strips':limits,'rib':np.round(getattr(tile,'rib',[]),3).tolist()}
        print(i,round(occ,3),round(occ/np.mean(2*c@sol.x),3))
    save(role+'_Base.png',np.dstack((a[:,:,:3],a[:,:,9])))
    save(role+'_NormalGL.jpg',a[:,:,3:6],96)
    save(role+'_ORM.png',a[:,:,6:9])
    # Optical thickness in the alpha of the normal companion can be packed into blue if reconstructed in-engine.
    shade=luma(a[:,:,:3].astype('f'));thickness=np.clip((.66-shade/580)*a[:,:,9],0,255)
    save(role+'_Thickness.png',cv.resize(thickness,(1024,1024),interpolation=cv.INTER_AREA))
    (OUT/(role+'.json')).write_text(json.dumps(details,indent=1))
    pv=np.where(a[:,:,9:]>=128,a[:,:,:3],np.array([43,47,50],'uint8'))
    Image.fromarray(cv.resize(pv,(1024,1024),interpolation=cv.INTER_AREA)).save(SRC/(role+'_QA.jpg'),quality=94)
if __name__=='__main__':bark();sprays();sprays('Garden')
