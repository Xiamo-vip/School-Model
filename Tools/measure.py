"""V20. Standalone scan of serialized GLBs, not Blender meshes.
python -B Tools/measure.py [--dest OUTPUT]. Needs numpy, Pillow, numba.
Coordinate convention: glTF, metres, Y up, looking from +Z first. No GPU/timing claims.
"""
from pathlib import Path
import sys, json, io, hashlib, csv, math, struct, argparse, time, os, shutil
V=Path(__file__).resolve().parent.parent
G=V/'Game'
local=V.parent/'work/v14/numdeps'
if local.is_dir():sys.path.insert(0,str(local))
import numpy as np
from numba import njit
from PIL import Image
SIZE=384
def load(p):return json.loads(p.read_bytes())
def sha(raw):return hashlib.sha256(raw).hexdigest()
def rounded(q):return round(float(q),6)
def trio(arr):
    return dict(min=rounded(min(arr)),median=rounded(np.median(arr)),max=rounded(max(arr)))
def atomic(p,data):
    p.parent.mkdir(parents=True,exist_ok=True)
    if p.exists():
        if p.read_bytes()==data:return
        hold=V.parent/'work/v20/bak'
        hold.mkdir(parents=True,exist_ok=True)
        shutil.copy2(p,hold/(p.name+'.'+str(time.time_ns())))
    temp=p.with_suffix('.assembling')
    temp.write_bytes(data);os.replace(temp,p)
def mip(w,h):
    raw=bc=0
    while True:
        raw+=4*w*h;bc+=16*((w+3)//4)*((h+3)//4)
        if w*h==1:return raw,bc
        w=max(1,w//2);h=max(1,h//2)
@njit
def draw(screen,x,y,uv,tri,two,alpha,cut,ux,vy):
    """Centre sampling + bilinear alpha, mip 0; no depth, early-z or quad/triplet assumptions."""
    h,w=screen.shape;th,tw=alpha.shape
    total=passed=0
    for f in range(len(tri)):
        k,l,m=tri[f,0],tri[f,1],tri[f,2]
        x1,x2,x3=x[k],x[l],x[m]
        y1,y2,y3=y[k],y[l],y[m]
        a=x2-x1;b=x3-x1;c=y2-y1;d=y3-y1
        area=a*d-b*c
        if abs(area)<1.e-10 or (not two and area>0.):continue
        i0=max(0,math.ceil(min(x1,x2,x3)-.5));i1=min(w,math.floor(max(x1,x2,x3)-.5)+1)
        j0=max(0,math.ceil(min(y1,y2,y3)-.5));j1=min(h,math.floor(max(y1,y2,y3)-.5)+1)
        for j in range(j0,j1):
            for i in range(i0,i1):
                u=((i+.5-x1)*d-(j+.5-y1)*b)/area
                v=((j+.5-y1)*a-(i+.5-x1)*c)/area
                if u<0 or v<0 or u+v>1:continue
                total+=1
                if cut>0.:
                    tu=(ux+uv[k,0]*(1-u-v)+uv[l,0]*u+uv[m,0]*v)*tw-.5
                    tv=(vy+uv[k,1]*(1-u-v)+uv[l,1]*u+uv[m,1]*v)*th-.5
                    uu=math.floor(tu);vv=math.floor(tv)
                    fu=tu-uu;fv=tv-vv
                    aa=((alpha[vv%th,uu%tw]*(1-fu)+alpha[vv%th,(uu+1)%tw]*fu)*(1-fv)
                       +(alpha[(vv+1)%th,uu%tw]*(1-fu)+alpha[(vv+1)%th,(uu+1)%tw]*fu)*fv)
                    if aa<cut:continue
                passed+=1
                screen[j,i]+=1
    return total,passed

def iou(a,b):
    return rounded(np.count_nonzero(a&b)/max(np.count_nonzero(a|b),1))
def coverage(mesh,az,h,w,impostor=False):
    a=az*math.pi/4
    scale=SIZE*.935/max(w,h)
    buffer=np.zeros((SIZE,SIZE),np.uint16)
    shaded=masked=kept=0
    for (p,uv,tri,two,mask,cut) in mesh:
        x=SIZE*.5+scale*(p[:,0] if impostor else math.cos(a)*p[:,0]-math.sin(a)*p[:,2])
        y=SIZE*.5-scale*(p[:,1]-h*.5)
        seen,active=draw(buffer,x,y,uv,tri,two,mask,cut*255,(az%4)*.25 if impostor else 0.,(az//4)*.5 if impostor else 0.)
        shaded+=seen
        if cut>0:masked+=seen;kept+=active
    visible=buffer>0
    n=np.count_nonzero(visible);assert n>1800,n
    coarse=visible.reshape(48,8,48,8).sum((1,3))>=2
    return (visible,coarse,dict(px=n,raster_fragments=int(shaded),masked_fragments=int(masked),mask_pass=int(kept),preZ_ratio=rounded(shaded/n),postMask_ratio=rounded(buffer.sum()/n)))
class Reader:
    def __init__(self,key):
        self.name=key
        self.stats=load(G/(key+'.json'))
        self.file=(G/(key+'.glb')).read_bytes()
        assert sha(self.file)==self.stats['sha256']
        magic,version,num,js,mark=struct.unpack_from('<4sIIII',self.file)
        assert magic==b'glTF' and version==2 and num==len(self.file) and mark==0x4e4f534a
        self.d=json.loads(self.file[20:20+js]);self.base=28+js
        self.table={r['name']:r for r in self.stats['prototypes']}
        self.alpha={}
        self.texture={}
        for im in self.d['images']:
            n=im['name'];v=self.view(im['bufferView']);assert sha((V/'Textures'/n).read_bytes())==sha(v)
            pix=Image.open(io.BytesIO(v))
            assert list(pix.size)==self.stats['textures'][n]
            b,bc=mip(*pix.size)
            self.texture[n]=dict(bytes=len(v),size=list(pix.size),rgba8_mips=b,bc7_mips=bc,sha256=sha(v))
            if 'A' in pix.getbands():self.alpha[n]=np.array(pix.getchannel('A'))
        self.geo={};self.names={};self.assets=[]
        root=self.d['scenes'][0];assert root['name']=='AssetLibrary' and len(root['nodes'])==len(self.table)
        for j in root['nodes']:
            n=self.d['nodes'][j];me=self.d['meshes'][n['mesh']]
            assert not set(n).intersection(['rotation','matrix','translation','scale'])
            assert me['name']==n['name'] and n['name'] in self.table
            self.parse(me)
        assert len(self.assets)==len(self.table)
    def view(self,k):
        b=self.d['bufferViews'][k];off=self.base+b.get('byteOffset',0)
        assert 'byteStride' not in b
        return memoryview(self.file)[off:off+b['byteLength']]
    def acc(self,k):
        ac=self.d['accessors'][k]
        assert 'sparse' not in ac
        view=self.view(ac['bufferView']);dtype={5123:'<u2',5125:'<u4',5126:'<f4',5121:'u1'}[ac['componentType']]
        cols={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[ac['type']]
        return np.frombuffer(view,dtype=dtype,offset=ac.get('byteOffset',0),count=ac['count']*cols).reshape(-1,cols)
    def parse(self,me):
        name=me['name'];data=self.table[name]
        tree=name.startswith('Tree_');proxy=name.endswith('Collision')
        prop=[];used=set();norm_err=dot_err=root=0.;triangles=vertices=geo=0
        y0=1.e8;y1=-1.e8;mt=[];zero=0
        for pr in me['primitives']:
            assert pr['mode']==4
            att={k:self.acc(j)for k,j in pr['attributes'].items()}
            assert all(np.isfinite(x).all() for x in att.values())
            p=att['POSITION'];normal=att['NORMAL'];faces=self.acc(pr['indices']).reshape(-1,3)
            assert faces.max()<len(p) and min(len(x)for x in att.values())==max(len(x)for x in att.values())
            geo+=sum(x.nbytes for x in att.values())+faces.nbytes
            a,b,c=p[faces].transpose(1,0,2)
            zero+=int((np.linalg.norm(np.cross(b-a,c-a),axis=1)<2.e-11).sum())
            norm_err=max(norm_err,float(np.abs(np.linalg.norm(normal,axis=1)-1).max()))
            y0=min(y0,float(p[:,1].min()));y1=max(y1,float(p[:,1].max()))
            vertices+=len(p);triangles+=len(faces)
            if proxy:continue
            uv=att['TEXCOORD_0'];wind=att['_WIND'];tan=att['TANGENT']
            assert wind.shape[1]==4 and wind.min()>=0 and wind.max()<=1
            assert (abs(tan[:,3])==1).all()
            dot_err=max(dot_err,float(abs((normal*tan[:,:3]).sum(1)).max()))
            norm_err=max(norm_err,float(np.abs(np.linalg.norm(tan[:,:3],axis=1)-1).max()))
            if tree:root=max(root,float(wind[p[:,1]<.05,:3].max(initial=0)))
            m=self.d['materials'][pr['material']];mt.append(m['name'])
            pbr=m['pbrMetallicRoughness']
            assert pbr['metallicFactor']==0
            def tex(t):
                key=self.d['textures'][t['index']]['name'];used.add(key);return key
            base=tex(pbr['baseColorTexture'])
            if 'occlusionTexture'in m:
                assert tex(m['occlusionTexture'])==tex(pbr['metallicRoughnessTexture'])
                tex(m['normalTexture'])
            cut=m.get('alphaCutoff',0.)
            assert m.get('alphaMode','OPAQUE')==('MASK' if cut else 'OPAQUE')
            if tree:
                mask=self.alpha[base] if cut else np.zeros((1,1),np.uint8)
                prop.append((p,uv,faces,m['doubleSided'],mask,cut))
        if tree and not proxy:self.geo[name]=prop
        assert (triangles,vertices,geo)==(data['triangles'],data['render_vertices'],data['geometry_bytes']),name
        assert not zero and norm_err<.0001 and dot_err<.0001 and not root and data['uv_faults']==0,(name,norm_err,dot_err,zero)
        assert len(mt)==data['slots']
        if tree:
            assert abs(y0)<.5 and (abs(y0)<1.e-4 if proxy else True)
            if not proxy:assert len(mt)==(1 if name.endswith('_Impostor') else 2)
        row=dict(name=name,source=self.name,triangles=triangles,blender_verts=data['vertices'],render_verts=vertices,slots=len(mt),
                 geometry_bytes=geo,rgba8_mips=sum(self.texture[t]['rgba8_mips']for t in used),
                 bc7_mips=sum(self.texture[t]['bc7_mips']for t in used),root_max=root,
                 normal_error=norm_err,tangent_dot_error=dot_err,minY=rounded(y0),maxY=rounded(y1),
                 material_names=';'.join(mt),textures=';'.join(sorted(used)))
        self.assets.append(row);self.names[name]=row
def scan(dest):
    stages=['LOD0','LOD1','LOD2','LOD3','Impostor'];rows=[];atlases={};views=[];total={}
    maps=load(V/'Textures/Impostors.json')|load(V/'Textures/Uplands.json')
    for key in ('Trees','Hills','Understory'):
        t0=time.monotonic();r=Reader(key)
        for k,obj in r.texture.items():
            if k in atlases:assert atlases[k]['sha256']==obj['sha256']
            atlases[k]=obj
        rows+=r.assets
        total[key]=dict(meshes=len(r.assets),images=len(r.texture),geometry_bytes=sum(x['geometry_bytes']for x in r.assets),
             rgba8_mips=sum(q['rgba8_mips'] for q in r.texture.values()),bc7_mips=sum(q['bc7_mips']for q in r.texture.values()))
        if key!='Understory':
            for n in sorted(x[:-5]for x in r.geo if x.endswith('_LOD0')):
                spec=maps[n];h=spec['height'];w=spec['width']
                for i in range(8):
                    prev=None
                    for s in stages:
                        k=n+'_'+s;a,b,count=coverage(r.geo[k],i,h,w,s=='Impostor')
                        v=dict(tree=n,view=i*45,level=s,**count)
                        if prev:v.update(iou=iou(prev[0],a),iou48=iou(prev[1],b))
                        views.append(v);prev=(a,b)
        del r
        print('SCAN',key,total[key],round(time.monotonic()-t0,2),flush=True)
    assert len(views)==1160
    total['merged']=dict(meshes=len(rows),images=len(atlases),geometry_bytes=sum(x['geometry_bytes']for x in rows),
             rgba8_mips=sum(q['rgba8_mips'] for q in atlases.values()),bc7_mips=sum(q['bc7_mips']for q in atlases.values()))
    bounds={};stat={}
    for level in stages+['Collision']:
        items=[q for q in rows if q['name'].startswith('Tree_') and q['name'].endswith('_'+level)]
        assert len(items)==29
        bounds[level]={k:trio([x[k]for x in items])for k in ('triangles','blender_verts','render_verts','slots','geometry_bytes','rgba8_mips','bc7_mips')}
        group=[v for v in views if v['level']==level]
        if not group:continue
        stat[level]={col:trio([v[col]for v in group])for col in ('preZ_ratio','postMask_ratio')}
        stat[level]['mask_retained']=rounded(sum(v['mask_pass']for v in group)/sum(v['masked_fragments']for v in group))
        if 'iou' in group[0]:
            stat[level].update(iou=trio([v['iou']for v in group]),iou48=trio([v['iou48']for v in group]))
            worst=min(group,key=lambda x:x['iou48'])
            stat[level]['low']=[worst['tree'],worst['view']]
        print(level,stat[level])
    qa=dict(method='GLB memory + texture byte audit. 384x384, glTF +Z to +X by 45 deg, centre sampling, base mip bilinear, static. preZ_ratio includes alpha rejects; postMask_ratio excludes them. Both before depth and not GPU timings. 48x48 occupancy = 2+ pixels per 8x8. IoU relative to previous tier. UV2 not required for dynamic shadowing.',total=total,models=bounds,statistics=stat,atlases=atlases,assets=rows)
    atomic(dest/'Performance.json',json.dumps(qa,ensure_ascii=False,indent=1).encode())
    for name,data in [('Meshes.csv',rows),('Silhouettes.csv',views)]:
        s=io.StringIO();writer=csv.DictWriter(s,fieldnames=list(data[1]))
        writer.writeheader();writer.writerows(data);atomic(dest/name,s.getvalue().encode('utf-8-sig'))
    print('VERIFIED',len(rows),len(views),total['merged'])
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--dest',type=Path,default=V/'Reports')
    scan(ap.parse_args().dest)
