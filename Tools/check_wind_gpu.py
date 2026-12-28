"""Verify the shipped GLSL vertex motion against the TRS in the campus stream.
Offline test only.  Requires a hardware WebGL2 device, NumPy and Playwright Chromium.
Run with 'python -B Tools/check_wind_gpu.py'; --refresh writes the receipt after all checks.
"""
import hashlib,struct,sys,os,json,time,shutil,base64,re
from pathlib import Path
import numpy as np
from playwright.sync_api import sync_playwright
from check_wind import V,G,T,read,pins,sha

def transform(t):
    x,y,z,w=t[:,3:7].astype(np.float64).T
    assert max(abs(x*x+y*y+z*z+w*w-1))<1e-5
    # Column-major matrix expected by the WebGL attribute. Scales are per-axis.
    q=np.zeros((len(t),4,4),np.float32)
    q[:,3,:3]=t[:,:3];q[:,3,3]=1
    q[:,0,:3]=np.array([1-2*(y*y+z*z),2*(x*y+w*z),2*(x*z-w*y)]).T*t[:,7,None]
    q[:,1,:3]=np.array([2*(x*y-w*z),1-2*(x*x+z*z),2*(y*z+w*x)]).T*t[:,8,None]
    q[:,2,:3]=np.array([2*(x*z+w*y),2*(y*z-w*x),1-2*(x*x+y*y)]).T*t[:,9,None]
    return q.reshape((-1,16))
def bases():
    """Read all root-region POSITION / _WIND pairs from the 145 drawable tree meshes."""
    for library in ['Trees','Hills']:
        with (G/(library+'.glb')).open('rb') as f:
            head=struct.unpack('<4sIIII',f.read(20))
            doc=json.loads(f.read(head[3]));ofs=f.tell()+8
            def fetch(i):
                a=doc['accessors'][i];v=doc['bufferViews'][a['bufferView']]
                assert 'byteStride' not in v and a['componentType']==5126
                n={'VEC3':3,'VEC4':4}[a['type']]
                f.seek(ofs+v.get('byteOffset',0)+a.get('byteOffset',0))
                return np.frombuffer(f.read(a['count']*n*4),'<f4').reshape(-1,n)
            for model in doc['meshes']:
                label=model['name']
                if label.endswith('_Collision'):continue
                low=[]
                for p in model['primitives']:
                    a=p['attributes'];q=np.column_stack((fetch(a['POSITION']),fetch(a['_WIND'])))
                    low.append(q[q[:,1]<=.02])
                a=np.concatenate(low)
                assert len(a)>0,label
                yield label,a
def inputs():
    data,wt,keys,start,files=pins()
    stream=read(G/'Planting.json')
    assert stream['hash']==sha(G/'Planting.bin')
    trs=np.fromfile(G/'Planting.bin',dtype='<f4').reshape(-1,10)
    rows={}
    for b in stream['batches']:
        if not b.get('collision'):continue
        a=b['offset']//40
        rows.setdefault(b['meshes'][0][:-5],[]).extend(range(a,a+b['count']))
    assert len(rows)==29
    pack=[];weights=[];used=set();models=[]
    for i,k in enumerate(keys):
        lo,hi=start[i:i+2];n=int(hi-lo)
        if not n:continue # Card-only tail set: no free leaf pins.
        idx=rows[k[:-5]];used.update(idx)
        ids=np.arange(max(n,len(idx)));p=lo+(ids%n)
        rec=trs[np.take(idx,ids%len(idx))]
        pack.append(np.column_stack((data[p].reshape(-1,28),transform(rec))))
        weights.append(wt[p]);models.append(k)
    ww=np.array(np.concatenate(weights),dtype='<f8')
    assert len(used)==31929 and len(models)==50
    rootCount=0;rootMeshes=0
    for model,a in bases():
        idx=rows[model.rsplit('_',1)[0]]
        # Exercise each actual root vertex at the tallest placement of its asset.
        rec=trs[idx];row=rec[np.argmax(rec[:,8])]
        m=transform(row[None,:])
        total=len(a);rootCount+=total;rootMeshes+=1
        p=np.arange(4*((total+3)//4))%total
        quad=a[p].reshape(-1,28)
        pack.append(np.column_stack((quad,np.repeat(m,len(quad),axis=0))))
    assert rootMeshes==145
    buf=np.array(np.concatenate(pack),dtype='<f4',order='C')
    assert buf.shape[1]==44 and np.isfinite(buf).all()
    table=trs[sorted(used)]
    meta=dict(glb=files,placements=stream['hash'],pinFile=sha(T/'WindAnchors.npz'),
        uniqueAnchors=len(data),anchorMeshCount=len(models),contactRecords=len(ww),allTreePlacements=sum(map(len,rows.values())),
        nonPalmPlacements=len(used),nonUniformPlacements=int((np.ptp(table[:,7:],axis=1)>1e-4).sum()),
        tiltedPlacements=int((abs(table[:,[3,5]]).max(1)>1e-5).sum()),rootMeshes=rootMeshes,uniqueRootVertexRecords=rootCount,
        minScale=float(table[:,7:].min()),maxScale=float(table[:,7:].max()),
        inputSha256=hashlib.sha256(buf.tobytes()+ww.tobytes()).hexdigest())
    return buf,ww,meta
def extract(s,block):return re.search('const '+block+r'\s*=\s*`([^`]*)`;',s).group(1)
def run():
    data,wt,records=inputs()
    print('CONTACTS',len(wt),records['uniqueAnchors'],records['uniqueRootVertexRecords'],flush=True)
    lake=G/'Lake/lake.js';forest=G/'Viewer/foliage.js';script=T/'gpu_pins.js'
    code=lake.read_text('utf8')
    head,bend=extract(code,'treeMotion'),extract(code,'bend')
    assert extract(forest.read_text('utf8'),'treeMotion')==head
    records.update(source={str(p.relative_to(V).as_posix()):sha(p) for p in [lake,forest,script,Path(__file__).resolve()]},
      method='Hardware WebGL2 transform feedback; shared treeMotion and original LAKE_TREE shader block. Per non-empty LOD0/1 pin set pair data cyclically to real campus TRS until every pin and instance has occurred. Not a Cartesian product. Each point on a support triangle uses the three exact exported vertices, in double-precision barycentric reconstruction after the shader. Root controls: each drawable tree mesh (including palms/impostors), local Y <= .02 m, tallest placement; padded in quads. Units m or mm as marked. No timing estimates.')
    with sync_playwright() as pw:
        br=pw.chromium.launch(headless=True,channel='chromium',args=['--disable-background-networking','--use-angle=d3d11','--enable-gpu'])
        records['chromium']=br.version
        page=br.new_page();page.route('**/*',lambda route:route.abort())
        entries=page.evaluate(script.read_text('utf8'),dict(head=head,bend=bend,total=len(data),anchors=len(wt)))
        print('TF',entries,flush=True);records.update(entries)
        for tag,arr in [('data',data),('wt',wt)]:
            raw=memoryview(arr).cast('B')
            for off in range(0,len(raw),1024**2):
                page.evaluate('arg=>window.appendPins(arg)',[tag,off,base64.b64encode(raw[off:off+1024**2]).decode('ascii')])
        for label,s,n in [('static',0.,1),('normal',1.,37),('gust',1.5,121)]:
            got=page.evaluate('arg=>window.runPins(arg)',[s,n])
            records[label]=got;print(label,got,flush=True)
            assert got['maxRootDisplacementM']==0 and got['worldOverPointFiveMm']==0
            assert got['maxRoundtripMm']<.02 and got['maxRelativeGapMm']<.02 and got['maxWorldGapMm']<.5
            if s:assert got['maxDisplacementM']>.05
            else:assert got['maxDisplacementM']==0
        br.close()
    if '--refresh' in sys.argv:
        out=V/'Reports/WindGPU.json'
        if out.exists():
            hold=V.parent/'work/v20/bak';hold.mkdir(parents=True,exist_ok=True)
            shutil.copy2(out,hold/('WindGPU.'+str(time.time_ns())+'.json'))
        tmp=out.with_suffix('.writing');tmp.write_text(json.dumps(records,indent=1)+'\n','utf8');os.replace(tmp,out)
        assert read(out)==records
    print('WIND_GPU_OK',len(wt),records['gust']['maxWorldGapMm'])
if __name__=='__main__':run()
