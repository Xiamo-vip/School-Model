"""Audit final GLB pin triangles and L0/L1 tree wind. Python + NumPy, no Blender required.
The comparison is in pivot-relative space prior to projection; it is not a GPU timing or a pixel test.
"""
from pathlib import Path
import json,struct,os,sys,hashlib,shutil,time
import numpy as np
V=Path(__file__).resolve().parent.parent;T=V/'Tools';G=V/'Game'
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def pins():
    q=np.load(T/'WindAnchors.npz',allow_pickle=False)
    keys=q['names'].tolist();indices=q['indices'];weights=q['wt'];tot=q['counts'];starts=np.r_[0,np.cumsum(tot)]
    assert len(keys)==54 and len(indices)==sum(tot)==36404
    assert np.abs(weights.sum(1)-1).max()<2e-7 and weights.min()>=-1e-6
    data=np.empty((len(indices),4,7),np.float32)
    info={};done=set()
    for family in ['Trees','Hills']:
        file=G/(family+'.glb');info[family]=sha(file)
        assert info[family]==read(file.with_suffix('.json'))['sha256']
        with file.open('rb') as f:
            head=struct.unpack('<4sIIII',f.read(20));assert head[0]==b'glTF' and head[1]==2 and head[4]==0x4e4f534a
            j=json.loads(f.read(head[3]));offset=f.tell()+8
            def get(idx):
                a=j['accessors'][idx];v=j['bufferViews'][a['bufferView']];assert 'byteStride' not in v
                f.seek(offset+v.get('byteOffset',0)+a.get('byteOffset',0))
                return np.frombuffer(f.read(v['byteLength']),{5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]).reshape(a['count'],-1)
            def trip(x):
                a,b,c=np.sort(x.astype('u8'),axis=1).T;return a+b*65536+c*4294967296
            for mesh in j['meshes']:
                k=mesh['name']
                if k not in keys:continue
                i=keys.index(k);sl=slice(int(starts[i]),int(starts[i+1]))
                prim=mesh['primitives'][-1];att=prim['attributes']
                db=np.column_stack((get(att['POSITION']),get(att['_WIND'])))
                ix=indices[sl];tri=get(prim['indices']).reshape(-1,3)
                assert len(db)<65536 and np.isin(trip(ix[:,:3]),trip(tri)).all()
                data[sl]=db[ix];done.add(k)
    assert len(done)==len(keys) and np.isfinite(data).all()
    delta=data[:,3]-np.einsum('nji,nj->ni',data[:,:3],weights)
    assert np.abs(delta).max()<1e-6
    return data,weights,keys,starts,info
def min_support_height(data,keys,starts):
    info=read(G/'Planting.json')
    assert sha(G/'Planting.bin')==info['hash']
    trs=np.fromfile(G/'Planting.bin',dtype='<f4').reshape(-1,10)
    checked=0;lo=np.inf;tested=0
    for b in info['batches']:
        if b['meshes'][0] not in keys:continue
        i=b['offset']//40;t=trs[i:i+b['count']].astype('d')
        checked+=len(t)
        x,y,z,w=t[:,3:7].T
        r=np.column_stack([2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)])*t[:,7:]
        for name in b['meshes'][:2]:
            m=keys.index(name)
            p=data[starts[m]:starts[m+1],:,:3].reshape(-1,3).astype('d')
            if not len(p):continue
            tested+=len(r)*len(p)
            for s in range(0,len(r),150):
                h=np.einsum('ki,ji->kj',r[s:s+150],p)
                lo=min(lo,float(h.min()))
    return dict(instances=checked,vertex_tests=tested,min_Y_m=lo)
def mix(z):return np.einsum('nji,nj->ni',z[:,:3],wt)
def sat(a):return np.clip(a,0,1)
def smooth(a):
    u=sat(a);return u*u*(3-2*u)
def disp(data,t,phase,gust,past,force):
    x,y,z,r,g,b,a=data.transpose(2,0,1)
    sin=np.sin;S=phase;t=np.float32(t)
    surge=.66+.34*sin(.73*t-gust)
    if past:
        lock=smooth((y-.08)/.84)
        A=.011*y*r*(.55+sin(1.42*t-gust+S))
        B=g*(.043*sin(3.34*t+6.283185307*a+S+x*.42)+.018*sin(5.95*t+y*.76+S))
        F=b*.017*sin(14.81*t+3*6.283185307*a+2.1*x+2.7*y+2.4*z)
    else:
        lock=smooth((y-.02)/.10)*sat(9*(g+r))
        A=(.055*r+.0035*y)*(.55+sin(1.42*t-gust+S))
        q=(2*a-1)*sat(9*g)
        B=g*(.037*sin(3.34*t+S)+.015*sin(5.95*t+S))+.009*q*np.cos(3.34*t+S)
        F=b*.016*sin(14.81*t+S+smooth((b-.48)/.38)*(6.283185307*a+2.1*x+2.7*y+2.4*z))
    d=np.stack((A+B+F,.35*B-F,.31*A+.51*B+.65*F),axis=-1)*(lock*surge*force)[:,:,None]
    return d
def run(data,prior=False,force=1.,rate=37):
    # Test the nonlinear draft and the new function at exactly the same samples.
    peaks=np.zeros(len(data));dist=np.zeros(len(data));mag=0.
    for n in range(rate):
        d=disp(data,n*.137,1.33,.67,prior,force).astype('f')
        mag=max(mag,float(np.max(np.abs(d))))
        pos=(data[:,:,:3]+d).astype('f')
        dist=np.maximum(dist,1000*np.linalg.norm(d[:,3]-mix(d),axis=1))
        peaks=np.maximum(peaks,1000*np.linalg.norm(pos[:,3]-mix(pos),axis=1))
    return dict(samples=rate,force=force,max_displacement_component_m=mag,max_drift_mm=float(dist.max()),
        p99_peak_mm=float(np.percentile(peaks,99)),max_separation_mm=float(peaks.max()),contacts_peak_over_5mm=int((peaks>5).sum()))
if __name__=='__main__':
    d,wt,keys,starts,files=pins()
    measures=min_support_height(d,keys,starts)
    measures.update(max_flutter=float(d[:,:,5].max()),min_flex=float(d[:,:,4].min()))
    print('SUPPORT',measures,flush=True)
    assert measures['min_Y_m']>.12 and measures['min_flex']>1/9 and measures['max_flutter']<.48
    stats=dict(method='Float32 vertex positions. Re-read exact leaf vertex and 3 parent vertices from the exported triangle index buffers. Test displacement in pivot-relative space. Force=1 tests use t=0:0.137:4.932, instance phase 1.33 and gust angle 0.67. Last pass: 121 samples at force=1.5. This is a CPU equation check, not a GPU timing or a claim about all mesh contacts.',
        glb=files,shader=sha(G/'Engine/V20Foliage.hlsl'),meshes=len(keys),contacts=len(d),saturation=measures,
        static_mm=float(1000*np.linalg.norm(d[:,3,:3]-mix(d[:,:,:3]),axis=1).max()),
        draft=run(d,True),current=run(d),high=run(d,False,1.5,121))
    print('WIND',stats['draft'],stats['current'],stats['high'])
    assert max(stats[s]['max_separation_mm']for s in ('current','high'))<.005
    assert stats['current']['max_displacement_component_m']>.04
    p=V/'Reports/WindMotion.json'
    if not p.exists() or '--refresh' in sys.argv:
        if p.exists():
            bak=V.parent/'work/v20/bak';bak.mkdir(exist_ok=True,parents=True);shutil.copy2(p,bak/('wind.'+str(time.time_ns())+'.json'))
        tmp=p.with_suffix('.staging');tmp.write_text(json.dumps(stats,indent=1),'utf8');os.replace(tmp,p)
    print('WIND_MOTION_OK')
