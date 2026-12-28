"""Build a zero-expansion leaf array stream from the exact exported GLB draw vertices.
Use python -B Tools/bind_dds.py --out Game/TexturesDX [--refresh]. Only NumPy is needed.
Never classify using floor(4*vertexUV): root and tip vertices often lie on an atlas boundary.
"""
import numpy as np
import json,hashlib,struct,sys,argparse
from pathlib import Path
V=Path(__file__).resolve().parent.parent; G=V/'Game'
def sha(b):return hashlib.sha256(b).hexdigest()
def read(p):return json.loads(p.read_bytes())
def build():
    order=sorted(list(read(V/'Textures/Impostors.json'))+list(read(V/'Textures/Uplands.json')))
    mapping={'format':'HJ20-DDS/1','cellSize':512,'viewFirst':{n:i*8 for i,n in enumerate(order)},
             'viewArray':'View_BC7','leafArrays':['Leaf_BC7','Leaf_BC5','Leaf_ORMT'],
             'sheets':{'Canopy':0,'Garden':16},'libraries':{}}
    out=bytearray()
    for base in ['Trees','Hills','Understory','LakeEast']:
        path=G/(base+'.glb')
        with path.open('rb')as f:
            signal,ver,total,length,kind=struct.unpack('<4sIIII',f.read(20))
            assert signal==b'glTF' and kind==0x4e4f534a and ver==2 and total==path.stat().st_size
            doc=json.loads(f.read(length));off=f.tell()+8
            def get(i):
                a=doc['accessors'][i];v=doc['bufferViews'][a['bufferView']];assert 'byteStride' not in v
                f.seek(off+v.get('byteOffset',0)+a.get('byteOffset',0))
                dtype=np.dtype({5126:'<f4',5123:'<u2',5125:'<u4'}[a['componentType']])
                n=a['count']*{'VEC2':2,'SCALAR':1}[a['type']]
                return np.frombuffer(f.read(n*dtype.itemsize),dtype)
            with path.open('rb') as obj:source=hashlib.file_digest(obj,'sha256').hexdigest()
            draw={};mats=[]
            for m in doc['materials']:
                slot=m['pbrMetallicRoughness'].get('baseColorTexture')
                if slot is None:mats.append({'mode':'factor'});continue
                name=doc['images'][doc['textures'][slot['index']]['source']]['name']
                if name.endswith('_Views.png'):
                    k=name.removesuffix('_Views.png')
                    mats.append({'mode':'view','base':mapping['viewFirst'][k]})
                    assert abs(m['alphaCutoff']-.414)<1.e-5
                elif name.split('_')[0] in mapping['sheets']:
                    mats.append({'mode':'blade','base':mapping['sheets'][name.split('_')[0]]})
                    assert abs(m['alphaCutoff']-.34)<1.e-5
                else:
                    p=name.split('_')[0];assert p in ['Bark','Cherry','PalmLeaf','PalmBark','Shrub','Meadow','Sward']
                    mats.append({'mode':'surface','color':p+'_BC7','normal':p+'_BC5','packed':p+'_ORM'})
            count=edges=faces=0
            for mesh in doc['meshes']:
                for pi,p in enumerate(mesh['primitives']):
                    if 'material' not in p:continue
                    indexing=mats[p['material']]
                    if indexing['mode']!='blade':continue
                    uv=get(p['attributes']['TEXCOORD_0']).reshape(-1,2)*4.
                    tri=get(p['indices']).reshape(-1,3)
                    cell=np.floor(uv[tri].mean(1)).astype('i2');assert cell.min()>=0 and cell.max()<=3
                    per=np.full(uv.shape,-1,dtype='i2');per[tri]=cell[:,None,:]
                    assert (per>=0).all() and np.all(per[tri]==cell[:,None,:])
                    local=uv-per
                    assert np.all(local>=-1e-6)and np.all(local<=1.000001)
                    packed=(per[:,0]+per[:,1]*4+indexing['base']).astype(np.uint8)
                    count+=len(packed);faces+=len(tri)
                    edges+=int(np.count_nonzero((uv==np.rint(uv)).any(1)))
                    draw.setdefault(mesh['name'],{})[str(pi)]={'byteOffset':len(out),'count':len(packed)}
                    out.extend(packed.tobytes())
            mapping['libraries'][base]={'sha256':source,'materials':mats,'leafVertices':count,
                'leafTriangles':faces,'edgeVertices':edges,'layers':draw}
            print('MAP',base,len(mats),count,faces,edges)
    mapping['layers']={'file':'LeafLayer.bin','format':'R8_UINT','bytes':len(out),'sha256':sha(out)}
    return mapping,bytes(out)
if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__);arg.add_argument('--out',type=Path,default=G/'TexturesDX')
    arg.add_argument('--refresh',action='store_true');opts=arg.parse_args()
    table,data=build()
    for name,b in [('Bindings.json',(json.dumps(table,indent=1,ensure_ascii=False)+'\n').encode()),('LeafLayer.bin',data)]:
        p=opts.out/name
        if opts.refresh and not p.exists():
            opts.out.mkdir(exist_ok=True,parents=True);s=p.with_suffix('.tmp')
            with s.open('xb')as f:f.write(b)
            s.replace(p)
        assert p.read_bytes()==b,name
    print('DDS_MAPPING_OK',len(data))
