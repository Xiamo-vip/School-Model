"""52 x 56 m planting exhibit using EXT_mesh_gpu_instancing; opaque geometry + masks only.
T, Q, S come from the released game stream, not synthetic positions. The ground is cut from
the actual archive terrain and circulation surfaces. A removable dark edge closes the slice.
Blender is not required to package the sample after projection and root extraction.
"""
from pathlib import Path
import hashlib,struct,os,sys,copy,math,json,collections,time
import numpy as np
from scipy.spatial.transform import Rotation
V=Path(__file__).resolve().parent.parent;W=V.parent/'work/v20';G=V/'Game';X=V/'Textures';R=V/'Reports'
ROOT=np.array((125.,1.86,-96.))
EXT='EXT_mesh_gpu_instancing'
raw=bytearray()
j=dict(asset=dict(version='2.0',generator='Hanjiang V20 / Lake East planting · 1 m'),scene=0,scenes=[dict(name='LakeEast',nodes=[])],
       extensionsUsed=[EXT],extensionsRequired=[EXT],buffers=[],bufferViews=[],accessors=[],materials=[],images=[],textures=[],
       samplers=[dict(magFilter=9729,minFilter=9987,wrapS=10497,wrapT=10497)],nodes=[],meshes=[],cameras=[])
def put(k,u):
    i=len(j[k]);j[k].append(u);return i
def node(n):
    i=put('nodes',n);j['scenes'][0]['nodes'].append(i);return i
def block(b,target=None):
    raw.extend(b'\0'*(-len(raw)%4));v=dict(buffer=0,byteOffset=len(raw),byteLength=len(b))
    raw.extend(b)
    if target:v['target']=target
    return put('bufferViews',v)
def attr(a,pos=False,idx=False,inst=False):
    a=np.ascontiguousarray(a)
    if idx:a=a.astype('<u2' if a.max()<65535 else '<u4')
    else:a=a.astype('<f4')
    assert np.isfinite(a).all()
    ac=dict(bufferView=block(a.tobytes(),None if inst else 34963 if idx else 34962),count=len(a),
            type='SCALAR' if idx else 'VEC'+str(a.shape[1]),componentType={'uint16':5123,'uint32':5125,'float32':5126}[a.dtype.name])
    if pos:ac.update(min=a.min(0).tolist(),max=a.max(0).tolist())
    return put('accessors',ac)
def source(path):
    with (G/path).open('rb')as f:
        assert f.read(4)==b'glTF'
        ver,l,n,id=struct.unpack('<4I',f.read(16));assert ver==2 and id==0x4E4F534A
        js=json.loads(f.read(n));skip=28+n
    return js,skip,{m['name']:m for m in js['meshes']}
def read(path):return json.loads(path.read_bytes())
wanted=collections.defaultdict(list);main=collections.Counter();micro=0
def arrange():
    global micro
    manifest=read(G/'Planting.json')
    allrows=np.memmap(G/'Planting.bin',dtype='<f4',mode='r').reshape(-1,10)
    rng=np.random.default_rng(82917)
    for batch in manifest['batches']:
        offset=batch['offset']//40
        a=allrows[offset:offset+batch['count']]
        clip=a[(a[:,0]>=99)&(a[:,0]<=151)&(a[:,2]>=-124)&(a[:,2]<=-68)].copy()
        if not len(clip):continue
        main[batch['kind']]+=len(clip)
        d=np.linalg.norm(clip[:,[0,2]]-(130.6,-83.15),axis=1)
        clip[:,:3]-=ROOT
        base=batch['meshes'][0]
        # A static inspection level for generic loaders. The interactive LOD client uses the original library.
        if base.startswith('Tree_'):
            wanted[base].append(clip)
        elif len(batch['meshes'])>1:
            far=d>(28. if base.startswith('Shrub_') else 22.)
            for i,flag in enumerate([~far,far]):
                if np.any(flag):wanted[batch['meshes'][i]].append(clip[flag])
        else:wanted[base].append(clip)
        if 'microLayer' in batch:
            keep=d<(13.+rng.random(len(d))*10.)
            if keep.any():wanted[batch['microLayer']].append(clip[keep])
            micro+=int(keep.sum())
    assert main==manifest['reference'] and sum(main.values())==6999,main
def geo():
    texmap={};materials={};stats=[]
    for name in ['Trees.glb','Understory.glb']:
        doc,start,ms=source(name)
        with (G/name).open('rb')as f:
            def view(v):
                q=doc['bufferViews'][v]
                assert 'byteStride' not in q
                f.seek(start+q.get('byteOffset',0))
                return block(f.read(q['byteLength']),q.get('target'))
            def acc(id):
                n=doc['accessors'][id].copy();n['bufferView']=view(n['bufferView'])
                return put('accessors',n)
            def texture(i):
                im=doc['images'][doc['textures'][i]['source']].copy()
                fn=im['name']
                if fn not in texmap:
                    im['bufferView']=view(im['bufferView'])
                    texmap[fn]=put('textures',dict(source=put('images',im),name=fn,sampler=0))
                return texmap[fn]
            def mat(i):
                m=copy.deepcopy(doc['materials'][i])
                if m['name'] in materials:return materials[m['name']]
                if 'extras' in m:
                    # The portable preview does not reference an external thickness map.
                    m['extras'].pop('thickness',None)
                for s in (m,m['pbrMetallicRoughness']):
                    for k,t in s.items():
                        if k.endswith('Texture') and isinstance(t,dict):t['index']=texture(t['index'])
                materials[m['name']]=put('materials',m)
                return materials[m['name']]
            for key in sorted(set(wanted).intersection(ms)):
                rows=np.vstack(wanted[key]);idx=[]
                m=ms[key];ntri=0
                for p in m['primitives']:
                    idx.append(dict(mode=4,indices=acc(p['indices']),material=mat(p['material']),
                                    attributes={k:acc(i)for k,i in p['attributes'].items()}))
                    ntri+=doc['accessors'][p['indices']]['count']//3
                bind=dict(TRANSLATION=attr(rows[:,:3],pos=True,inst=True),ROTATION=attr(rows[:,3:7],inst=True),SCALE=attr(rows[:,7:],inst=True))
                node(dict(mesh=put('meshes',dict(name=key,primitives=idx)),name=key,
                          extensions={EXT:{'attributes':bind}},extras={'Hanjiang_count':len(rows),'micro':key.startswith('Meadow_Sward_')}))
                stats.append(dict(name=key,count=len(rows),triangles=ntri,draws=len(idx),trianglesInstanced=ntri*len(rows)))
    assert sum(s['count']for s in stats)==6999+micro
    return stats
def frame(key,eye,look,lens):
    a=np.array(eye)-ROOT;x=np.array(look)-eye
    z=-x/np.linalg.norm(x);side=np.cross([0.,1.,0.],z);side/=np.linalg.norm(side)
    up=np.cross(z,side)
    q=Rotation.from_matrix(np.column_stack((side,up,z))).as_quat().tolist()
    pers=dict(yfov=2*math.atan(36*.5*9/16/lens),znear=.042,zfar=280.,aspectRatio=16/9)
    node(dict(name=key,camera=put('cameras',dict(type='perspective',name=key,perspective=pers)),rotation=q,translation=a.tolist()))
def coords(p):
    p=np.asarray(p)
    return np.stack((p[...,0],p[...,2],-p[...,1]),axis=-1)
def cameras():
    ref=read(V/'Tools/Lake/matched.json')
    for key in ('2','1'):
        k=ref[key];eye=coords(k['pos']);frame('Ref'+key,eye,eye+coords(k['forward']),k['lens_mm'])
    for k,p,t,l in [('Lake',(130.6,83.15,3.32),(113.4,77.65,5.36),27.),('Bed',(127.18,82.15,2.49),(123.6,79.44,2.6),39.),
        ('Grove',(139.9,89.82,9.47),(116.,92.,3.5),25.),('Overview',(168.,54.,54.),(125.,96.,2.97),22.)]:
        frame(k,coords(p),coords(t),l)

def patchdata():
    f=V/'Tools/Lake/lakegeo.npz'
    if f.is_file():
        with np.load(f) as z:return z['tri'].astype('d'),z['tags'],read(V/'Tools/Lake/mats.json')
    f=W/'lakegeo.npz';cache=W/'lawns'
    if not f.is_file():
        j0=[];k0=[]
        for file in sorted(cache.glob('projected_*.npz')):
            with np.load(file)as inp:
                t=inp['tri']
                keep=((t[:,:,0].max(1)>=99)&(t[:,:,0].min(1)<=151)&(t[:,:,1].max(1)>=68)&(t[:,:,1].min(1)<=124)&(t[:,:,2].min(1)<4.9))
                j0.append(t[keep]);k0.append(inp['tags'][keep])
        np.savez_compressed(f,tri=np.concatenate(j0),tags=np.concatenate(k0))
    with np.load(f) as z:return z['tri'].astype('d'),z['tags'],read(cache/'data.json')['mats']
def cut(poly):
    for axis,value,positive in [(0,99.,True),(0,151.,False),(1,68.,True),(1,124.,False)]:
        if not len(poly):break
        ret=[]
        for a,b in zip(poly,[*poly[1:],poly[0]]):
            inside=lambda f: (f[axis]>=value) if positive else (f[axis]<=value)
            if inside(a):ret.append(a)
            if inside(a)!=inside(b):
                p=a+(b-a)*((value-a[axis])/(b[axis]-a[axis]));p[axis]=value
                ret.append(p)
        poly=ret
    for i in range(1,len(poly)-1):
        t=coords(np.array((poly[0],poly[i],poly[i+1])))
        n=np.cross(t[1]-t[0],t[2]-t[0])
        if np.linalg.norm(n)>1.e-6:yield t if n[1]>=0 else t[::-1]
def flat(key,palette,texture=False):
    r=np.asarray(palette,'f')
    mat={'baseColorFactor':r.tolist()+[1.],'roughnessFactor':.91,'metallicFactor':0.}
    out=dict(name='Ground_'+key,doubleSided=True,pbrMetallicRoughness=mat)
    if texture:
        def tex(fn):
            b=(X/fn).read_bytes()
            i=put('images',dict(name=fn,mimeType='image/jpeg' if fn.endswith('jpg') else 'image/png',bufferView=block(b)))
            return {'index':put('textures',dict(name=fn,source=i,sampler=0))}
        mat['baseColorTexture']=tex('Sward_Base.jpg');mat['metallicRoughnessTexture']=tex('Sward_ORM.png')
        out['normalTexture']=dict(**tex('Sward_NormalGL.jpg'),scale=.54)
        out['occlusionTexture']=dict(**mat['metallicRoughnessTexture'],strength=.45)
    return put('materials',out)
def terrain():
    t,tags,mats=patchdata()
    shade={'Sward':(.63,.82,.82),'Paving':(.51,.492,.437),'Shade':(.19,.198,.204),'Curb':(.39,.35,.285),
           'Asphalt':(.133,.14,.16),'Lime':(.81,.802,.71),'Brick':(.38,.165,.103),'Base':(.071,.092,.087),'Edge':(.155,.131,.091)}
    lookup={'grass':'Sward','plaza':'Paving','ash':'Shade','stone':'Curb','verge':'Brick','paver':'Paving','warm':'Curb','rim':'Curb',
            'lane':'Lime','mark14':'Lime','tarmac':'Asphalt','rolled':'Curb','graphite':'Shade','rubber':'Shade','shadow':'Asphalt'}
    geo=collections.defaultdict(list)
    def wall(a,b,y,name):
        c=b.copy();d=a.copy();c[1]=d[1]=y
        geo[name].extend([np.array([a,c,b]),np.array([a,d,c])])
    for tr,(ob,m) in zip(t,tags):
        k=mats[m].split(' · ')[-1]
        if ob not in (335,1331,1332,1333,1334,1523,2221) or k not in lookup:continue
        if ob==335 and k!='grass':continue
        key=lookup[k]
        for piece in cut(tr):
            geo[key].append(piece)
            if key!='Sward':continue
            for a,b in zip(piece,np.roll(piece,-1,axis=0)):
                if (a[0]==b[0] and a[0] in (99.,151.)) or (a[2]==b[2] and a[2] in (-124.,-68.)):
                    wall(a,b,1.49,'Edge')
    box=np.array([[99.,1.49,-68.],[151.,1.49,-68.],[151.,1.49,-124.],[99.,1.49,-124.]])
    for a,b in zip(box,np.roll(box,-1,axis=0)):wall(a,b,.72,'Base')
    box[:,1]=.72;geo['Base'].extend([box[[0,2,1]],box[[0,3,2]]])
    counts={};area=0.
    for key,pieces in geo.items():
        p=np.asarray(pieces,'d')-ROOT
        n=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
        if key=='Sward':area=float(n[:,1].sum()*.5)
        keep=np.linalg.norm(n,axis=1)>1.e-5
        p=p[keep];n=n[keep];n/=np.linalg.norm(n,axis=1)[:,None]
        rows=np.column_stack((p.reshape(-1,3),np.repeat(n,3,axis=0))).astype('<f4')
        _,ii,idx=np.unique(rows.round(6),axis=0,return_inverse=True,return_index=True)
        rows=rows[ii]
        pdata={'POSITION':attr(rows[:,:3],pos=True),'NORMAL':attr(rows[:,3:])}
        if key=='Sward':
            uv=(rows[:,[0,2]]+ROOT[[0,2]])*.313
            tang=np.zeros((len(rows),4),'f');tang[:,0]=1.
            tang[:,:3]-=rows[:,3:]*rows[:,3:4]
            tang[:,:3]/=np.linalg.norm(tang[:,:3],axis=1)[:,None];tang[:,3]=-1.
            pdata.update(TEXCOORD_0=attr(uv),TANGENT=attr(tang))
        prim=dict(mode=4,indices=attr(idx.ravel(),idx=True),material=flat(key,shade[key],key=='Sward'),attributes=pdata)
        node(dict(mesh=put('meshes',dict(name='Ground_'+key,primitives=[prim])),name='Ground_'+key))
        counts[key]=len(p)
    print('TERRAIN',counts,area)
    assert abs(area-52*56)<.05,area
    return counts
def emit():
    arrange()
    stats=geo();t=terrain();cameras()
    while len(raw)%4:raw.append(0)
    j['buffers']=[dict(byteLength=len(raw))]
    j['extras']={'rootInGameMetres':ROOT.tolist(),'count':6999,'secondaryShortGrass':micro,'region':[99,68,151,124]}
    enc=json.dumps(j,separators=(',',':'),ensure_ascii=False).encode('utf8');enc+=b' '*(-len(enc)%4)
    total=28+len(enc)+len(raw)
    if '--check' in sys.argv:
        digest=hashlib.sha256()
        for part in (struct.pack('<4sIIII',b'glTF',2,total,len(enc),0x4e4f534a),enc,struct.pack('<II',len(raw),0x004e4942),raw):digest.update(part)
        actual=hashlib.sha256((G/'LakeEast.glb').read_bytes()).hexdigest()
        assert digest.hexdigest()==actual==read(R/'LakeEast.json')['sha256'],(digest.hexdigest(),actual)
        print('LAKE_REBUILD_OK',total,actual)
        return
    out=V/'Variants'/'LakeEast'
    out.mkdir(parents=True,exist_ok=True)
    dst=out/'LakeEast.glb';tmp=out/'LakeEast.saving'
    assert not dst.exists() and not tmp.exists(),'Choose a fresh output path'
    with tmp.open('wb')as f:
        f.write(struct.pack('<4sIIII',b'glTF',2,total,len(enc),0x4e4f534a));f.write(enc);f.write(struct.pack('<II',len(raw),0x004e4942));f.write(raw)
    assert tmp.stat().st_size==total
    os.replace(tmp,dst)
    evidence=dict(file=dst.name,bytes=total,sha256=hashlib.sha256(dst.read_bytes()).hexdigest(),roots=main,baseCount=sum(main.values()),secondaryShortGrass=micro,
        batches=len(stats),instances=6999+micro,sections=sum(i['draws']for i in stats),triangles=sum(i['trianglesInstanced']for i in stats),
        ground=t,cameras=[x['name']for x in j['cameras']],stats=stats,tex=len(j['images']))
    (out/'LakeEast.json').write_text(json.dumps(evidence,ensure_ascii=False,indent=1),'utf-8')
    print('LAKE',total,len(stats),6999+micro,evidence['triangles'],len(j['images']))
if __name__=='__main__':emit()
