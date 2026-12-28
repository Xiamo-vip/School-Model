"""Pack an optional static reference for the GPU vegetation benchmark.
It is a layout / depth context mesh, not a replacement for the architectural model.
Python 3.11+ and NumPy. Run after site_extract.py. No hires maps are duplicated.
"""
import numpy as np
from pathlib import Path
import math,struct,os,json,hashlib,time,sys,collections
V=Path(__file__).resolve().parent.parent;G=V/'Game';R=V/'Reports'
def read(p):return json.loads(p.read_bytes())
def align(b,pad=b'\0'):return b+pad*((-len(b))%4)
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def save(p,blob):
    if p.exists():
        if p.read_bytes()==blob:return
        raise ValueError('Write to an unused proxy path')
    tmp=p.with_suffix('.part')
    with tmp.open('xb')as h:h.write(blob)
    os.replace(tmp,p)
def main():
    q=Path(sys.argv[1]);raw=read(q/'input.json')
    assert raw['source']==read(R/'Preservation.json')['sha256'] and raw['cut']==78970
    rgb=np.asarray([m['rgb']for m in raw['palette']],'f')
    role=np.array([{'turf':1,'building':0,'land':0,'water':2,'sprig':3}[x['role']] for x in raw['palette']],'u1')
    sky=np.array([-.45,-.35,.83],'f');sky/=np.linalg.norm(sky)
    packets=collections.defaultdict(list);total=0;ignore=0
    for ix in range(raw['chunks']):
        with np.load(q/('piece_%03d.npz'%ix))as z:
            tri=z['xyz'];tag=z['material']
        total+=len(tag)
        n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
        norm=np.linalg.norm(n,axis=1);n/=np.maximum(1.e-12,norm[:,None])
        center=tri.mean(axis=1);types=role[tag]
        # Never use plant leaves as occluders. Double-sided proxy makes winding independent.
        accept=(types!=3)&(norm>.00001)&np.isfinite(tri).all((1,2))
        ignore+=int((~accept).sum())
        n[n[:,2]<-.25]*=-1
        diffuse=np.maximum(0,np.einsum('ij,j->i',n,sky))
        strength=.51+diffuse*.74+n[:,2]*.06
        color=rgb[tag]*strength[:,None]
        color[types==1]=np.array([.115,.229,.066],'f')
        color[types==2]=np.array([.061,.183,.171],'f')
        # Linear vertex colors. No face displacement or projected terrain approximation.
        code=np.rint(np.clip(color,0.,1.)*255).astype('u4')
        rgba=(code[:,0]|(code[:,1]<<8)|(code[:,2]<<16)|np.uint32(0xff000000))
        pts=tri[:,:,[0,2,1]].copy(order='C');pts[:,:,2]*=-1
        tile=np.floor(center[:,:2]/192).astype('i4')
        keys=(tile[:,0]+32)*512+(tile[:,1]+32)*4+types
        for key in np.unique(keys[accept]):
            use=(keys==key)&accept
            count=int(use.sum());a=np.empty((count,3,4),'u4')
            a[:,:,:3]=pts[use].view('u4');a[:,:,3]=rgba[use,None]
            packets[int(key)].append(a)
    assert total==raw['selected']
    mats=['Site_Envelope','Site_Turf','Site_Water']
    labels=[{'name':k,'extensions':{'KHR_materials_unlit':{}},'doubleSided':True,
           'pbrMetallicRoughness':{'metallicFactor':0,'roughnessFactor':1}}for k in mats]
    doc={'asset':{'version':'2.0','generator':'Hanjiang V20 | Vegetation fit and occlusion context'},
        'scene':0,'scenes':[{'name':'Campus_context','nodes':[]}],'nodes':[],'meshes':[],
        'extensionsUsed':['KHR_materials_unlit'],'materials':labels,'bufferViews':[],'accessors':[],
        'extras':{'purpose':'Optional opaque depth and layout reference only. Derived from static V20 triangles after material and area filtering, with baked vertex hues. Not the high-detail editable scene.',
        'metres':1,'source':raw['source'],'axis':'glTF Y-up; shares the Planting.bin origin.'}}
    buf=bytearray()
    def add(arr,ty,dim,norm=False,bound=False):
        assert not len(buf)%4
        n=len(doc['accessors']);rec=dict(bufferView=n,componentType=ty,count=len(arr),type=dim)
        if bound:rec.update(min=arr.min(0).tolist(),max=arr.max(0).tolist())
        if norm:rec['normalized']=True
        doc['accessors'].append(rec)
        payload=arr.tobytes()
        doc['bufferViews'].append(dict(buffer=0,byteOffset=len(buf),byteLength=len(payload),target=34963 if dim=='SCALAR'else 34962))
        buf.extend(align(payload));return n
    stats={k:dict(cells=0,triangles=0,vertices=0)for k in mats}
    for key in sorted(packets):
        r=key%4;name=mats[r]
        merged=np.concatenate(packets.pop(key)).reshape(-1,4).astype('<u4')
        # Signed zero has identical position; merge it without any coordinate quantization.
        merged[:,:3][merged[:,:3]==0x80000000]=0
        b,inv=np.unique(merged.view('V16').ravel(),return_inverse=True)
        b=b.view('<u4').reshape(-1,4);pos=b[:,:3].copy().view('<f4')
        color=b[:,3].copy().view('u1').reshape(-1,4)
        face=inv.reshape(-1,3)
        assert np.all((face[:,0]!=face[:,1])&(face[:,1]!=face[:,2])&(face[:,2]!=face[:,0]))
        indices=inv.ravel().astype('<u2'if len(pos)<65535 else'<u4')
        prim={'attributes':{'POSITION':add(pos,5126,'VEC3',bound=True),'COLOR_0':add(color,5121,'VEC4',True)},
              'indices':add(indices,5123 if indices.dtype.itemsize==2 else 5125,'SCALAR'),'mode':4,'material':r}
        i=len(doc['meshes']);n=name+'_'+str(key)
        doc['scenes'][0]['nodes'].append(i);doc['nodes'].append({'name':n,'mesh':i})
        doc['meshes'].append({'name':n,'primitives':[prim]})
        stats[name]['cells']+=1;stats[name]['triangles']+=int(len(face));stats[name]['vertices']+=len(pos)
    doc['buffers']=[{'byteLength':len(buf)}]
    js=align(json.dumps(doc,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode(),b' ')
    data=struct.pack('<4sIIII',b'glTF',2,28+len(js)+len(buf),len(js),0x4e4f534a)+js+struct.pack('<II',len(buf),0x004e4942)+buf
    path=G/'Site.glb';save(path,data)
    summary={k:v for k,v in raw.items()if k!='palette'}
    summary.update(bytes=len(data),sha256=sha(path),discarded=ignore,groups=stats,
       triangles=sum(a['triangles']for a in stats.values()),vertices=sum(a['vertices']for a in stats.values()),
       usage='Reference only. First-pass proxy of selected opaque context for vegetation compositing, no animation, collision, fine architectural details or complete ground coverage guarantee. Includes campus and some outlying terrain. Not an authority for building dimensions.',
       scripts={n:sha(V/'Tools'/n)for n in ['site_extract.py','SiteObjects.json','site_proxy.py']})
    save(R/'Site.json',(json.dumps(summary,indent=1,ensure_ascii=False)+'\n').encode())
    print('SITE_OK',summary['triangles'],summary['vertices'],summary['bytes'],len(doc['meshes']),stats)
if __name__=='__main__':main()
