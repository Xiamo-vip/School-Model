"""Export editable root transforms as a partitioned game stream. No face expansion.
Read back from the *saved* V20 file. Partitions are in glTF coordinates (X,Y,Z) = (x,z,-y).
Each block is a contiguous region of little-endian interleaved TRS: 10 floats / 40 bytes per root.
"""
from pathlib import Path
import sys,os,bpy,json,math,numpy as np,hashlib,collections
from mathutils import Matrix,Quaternion,Euler,Vector
T=Path(__file__).resolve().parent;V=T.parent;W=V.parent/'work/v20';G=V/'Game';R=V/'Reports'
D=bpy.data
def pull(m,name):
    a=m.attributes[name];ty=a.data_type
    dim=3 if ty=='FLOAT_VECTOR' else 1
    v=np.empty((len(m.vertices),dim),'i' if ty=='INT' else 'f')
    a.data.foreach_get('vector' if dim==3 else 'value',v.ravel())
    return v
def xf(p,q,size):
    # Rotate Blender basis to glTF; for quaternions this is conjugation by Rx(-pi/2).
    f=np.empty((len(p),10),dtype='<f4')
    f[:,:3]=p[:,[0,2,1]];f[:,2]*=-1
    f[:,3:7]=q[:,[1,3,2,0]];f[:,5]*=-1
    f[:,7:10]=size[:,[0,2,1]]
    return f
def pack(o,scale):
    m=o.data
    assert o.matrix_world==Matrix.Identity(4),o.name
    p=pull(m,'position')
    if 'V20_SeatZ' in m.attributes:p[:,2]+=pull(m,'V20_SeatZ').ravel()
    if 'V20_SeatXY' in m.attributes:p[:,:2]+=pull(m,'V20_SeatXY')[:,:2]
    angles=pull(m,'azimuth')
    extent=pull(m,'size' if 'size' in m.attributes else 'extent')
    sc=extent*np.asarray(scale,'f')[None,:]
    if 'V20_Width' in m.attributes:sc*=pull(m,'V20_Width')
    raw=np.array([tuple(Euler(v).to_quaternion()) for v in angles],'f')
    ids=pull(m,'plot_variant').ravel() if 'plot_variant' in m.attributes else np.zeros(len(p),dtype='i')
    return xf(p,raw,sc),ids
def well(o,scale):
    p,q,s=o.matrix_world.decompose()
    p.z+=float(o.get('V20_SeatZ',0.))
    return xf(np.array([p[:]]),np.array([q[:]]),np.array([np.multiply(s,scale)]))
def main():
    assert bpy.app.background and Path(D.filepath).resolve()==(V/'Campus.blend').resolve()
    found=V/'DIFF_FILE.json'
    report=json.loads((W/'build.json').read_bytes()) if not found.exists() else json.loads(found.read_bytes())['planting']
    index={}
    for path in ['Trees','Hills','Understory']:
        for q in json.loads((G/(path+'.json')).read_bytes())['prototypes']:
            index[q['name']]=path+'.glb'
    blocks=collections.defaultdict(list)
    def add(kind,names,f,extra=None):
        assert all(v in index for v in names)
        typ=index[names[0]]
        assert all(index[v]==typ for v in names)
        assert np.isfinite(f).all() and np.all(f[:,7:]>0)
        assert np.max(np.abs(np.linalg.norm(f[:,3:7],axis=1)-1))<.00001
        blocks[(kind,typ,tuple(names),extra)].append(f)
    def crown(q):return [q+'_LOD'+str(j)for j in range(4)]+[q+'_Impostor']
    for k in ['canopy','ridge']:
        for name,count,taxon,key,scale in report[k]:
            f,ids=pack(D.objects[name],scale);assert len(f)==count
            add(k,crown(key),f,key+'_Collision')
    for name,old,key,xyz,scale in report['direct']:
        add('well',crown(key),well(D.objects[name],scale),key+'_Collision')
    for kind in ['legacy','beds','waterside','new','weave']:
        for row in report[kind]:
            if kind=='new':label=row[0];row=row[1:]
            else:label=kind
            name,count,rows,scale=row
            f,ids=pack(D.objects[name],scale)
            assert len(f)==count and ids.min()>=0 and ids.max()<len(rows[0])
            for j in range(len(rows[0])):
                idx=ids==j
                if idx.any():
                    add(label,[level[j]for level in rows],f[idx],'Meadow_Sward_'+'ABCD'[j] if label=='lawn' else None)
    bank=bytearray();batches=[];members=collections.Counter()
    table=[];patches=[];lakecount=collections.Counter()
    for id,(key,group) in enumerate(sorted(blocks.items(),key=lambda item:(item[0][0]=='weave',item[0]))):
        kind,file,levels,extra=key
        instance=np.vstack(group).astype('<f4')
        members[kind]+=len(instance)
        tile=np.floor(instance[:,[0,2]]/64.).astype('i')
        order=np.lexsort((tile[:,0],tile[:,1]))
        tile=tile[order];instance=instance[order]
        splits=np.r_[0,np.flatnonzero((tile[1:]!=tile[:-1]).any(1))+1,len(tile)]
        row={'id':id,'kind':kind,'file':file,'meshes':levels,'count':len(instance),'offset':len(bank)}
        if extra:
            assert extra in index
            row['collision' if extra.endswith('_Collision') else 'microLayer']=extra
        for start,end in zip(splits[:-1],splits[1:]):
            patches.append([id,*map(int,tile[start]),len(bank)+40*int(start),int(end-start)])
        batches.append(row);bank.extend(instance.tobytes())
        l=instance[(instance[:,0]>=99)&(instance[:,0]<=151)&(instance[:,2]>=-124)&(instance[:,2]<=-68)]
        if len(l):
            lakecount[kind]+=len(l)
            table.append((levels[0],l))
    count=sum(members.values());assert count==287650+report['slope_layout']['records'] and members['weave']==report['counts']['weave'],(count,members)
    assert sum(row[-1] for row in patches)==count and len(bank)==count*40
    corrections=json.loads((T/'RootSeats.json').read_bytes())['records']
    stream=np.frombuffer(bank,dtype='<f4').reshape(-1,10)
    for row in corrections:
        x,y,z=row['xyz']
        target=(x+row.get('delta_x',0.),z+row['delta_z'],-y-row.get('delta_y',0.))
        assert np.allclose(stream[row['row'],:3],target,atol=2e-5,rtol=1e-7),row
    print('ROOT_SEATS_GLB',len(corrections),flush=True)
    result=dict(format='HanjiangRoot/1',axis='glTF, metres, Y up: X=x, Y=z, Z=-y',components=['tx','ty','tz','qx','qy','qz','qw','sx','sy','sz'],recordBytes=40,dtype='float32_LE',
        data='Planting.bin',byteLength=len(bank),hash=hashlib.sha256(bank).hexdigest(),total=count,kinds=members,reference=lakecount,batches=batches,
        tileMetres=64,tileLayout=['batch','tileX','tileZ','byteOffset','count'],tiles=patches)
    p=G/'Planting.tmp';p.write_bytes(bank);os.replace(p,G/'Planting.bin')
    p.write_text(json.dumps(result,ensure_ascii=False,separators=(',',':')),'utf8');os.replace(p,G/'Planting.json')
    # Independent range and transform readback
    dat=(G/'Planting.bin').read_bytes();assert hashlib.sha256(dat).hexdigest()==result['hash']
    acc=0
    for ident,i,j,off,count0 in json.loads((G/'Planting.json').read_bytes())['tiles']:
        assert off==acc*40
        pts=np.frombuffer(dat,dtype='<f4',count=count0*10,offset=off).reshape(-1,10)
        assert (np.floor(pts[:,[0,2]]/64)==(i,j)).all()
        acc+=count0
    assert acc==count
    print('PLACEMENTS',members,count,len(batches),len(patches),'LAKE',lakecount,flush=True)
if __name__=='__main__':main()
