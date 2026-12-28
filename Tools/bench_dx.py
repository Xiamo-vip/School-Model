"""Full-campus *vegetation-only* draw audit; never a full-school FPS claim.
Requires Windows Chromium with ANGLE D3D11, WebGL2 BC5/7, Python numpy, Playwright, Pillow.
Run python -B Tools/bench_dx.py . Localhost exact allowlist, no dependencies fetched at runtime.
--probe: introspection and test snapshot only. --refresh: replace the receipt after a full successful run.
"""
import json,time,sys,hashlib,os,shutil,math,re,datetime
from pathlib import Path
from playwright.sync_api import sync_playwright
import numpy as np
from test_dds_gpu import sha,read,local
T=Path(__file__).resolve().parent;V=T.parent;G=V/'Game';E=G/'Engine';D=G/'TexturesDX';R=V/'Reports'
def write(p,raw):
    if p.exists() and p.read_bytes()==raw:return
    if p.exists():
        b=V.parent/'work/v20/bak';b.mkdir(exist_ok=True,parents=True)
        shutil.copy2(p,b/(p.name+'.'+str(time.time_ns())))
    t=p.with_suffix('.writing');t.write_bytes(raw);os.replace(t,p);assert p.read_bytes()==raw
def summarize(series):
    ms=np.array([i['ms']for i in series]);assert np.min(ms)>0
    return dict(frames=len(ms),fps_wall=1000/float(np.mean(ms)),median_ms=float(np.median(ms)),p95_ms=float(np.quantile(ms,.95)),max_ms=float(np.max(ms)),
        gather_median_ms=float(np.median([z['gather']for z in series])),submit_median_ms=float(np.median([z['submit']for z in series])))
def bench():
    probe='--probe'in sys.argv
    allowed=[E/f for f in ('plant_gpu.mjs','context.mjs','sun.mjs','gpu-shaders.mjs','instances.mjs','stream.mjs','LodErrors.json')]+[D/'dds.mjs',D/'LeafLayer.bin',D/'Bindings.json']
    allowed+=[G/(s+ext)for s in ['Trees','Hills','Understory'] for ext in ['.glb','.json']]+[G/'Site.glb',G/'Planting.json',G/'Planting.bin']
    src=T/'bench_dx.js';data=R/'BenchCameras.json';tests=R/'Submission.json'
    for name in ['treeMotion','bend']:
        part=re.search('const '+name+r'\s*=\s*`([^`]*)`;',(G/'Lake/lake.js').read_text('utf8')).group(1)
        assert part in (E/'gpu-shaders.mjs').read_text('utf8'),name
    dds=read(R/'TexturesGPU.json')
    assert len(dds['files'])==25
    for path,rec in dds['files'].items():assert sha(D/path)==rec['sha256']
    server={'/'+p.relative_to(G).as_posix():p for p in allowed+list(D.glob('*.dds'))}
    server.update({'/input.json':data,'/reference.json':tests})
    record={'date':datetime.datetime.now(datetime.timezone.utc).isoformat(),
            'method':'1920x1080 GPU plant-only main pass; fixed time advances per frame; direct WebGL2 D3D11, synchronous 1-pixel readback and JS dispatch wrapper. Includes gathering, instance upload, GL work to readback completion. Per-frame timer ends before CPU verification/physics and excludes gaps between calls, independent of refresh and presentation. No architecture, occlusion buffer, terrain, post, shadows or UI in timed passes. Restricting to actual V20 library, placement stream, real cameras. Extra captures include the optional Site.glb and local 2048 squared foliage shadow. Depth tests use Site.glb. Timed cached runs reuse identical visibility; fresh runs rebuild it each frame. CPU Cycles may run concurrently. No independent GPU timer.',
            'sources':{p.relative_to(V).as_posix():sha(p)for p in allowed+[data,src,tests,Path(__file__).resolve(),R/'TexturesGPU.json']}}
    screen={}
    with local(server)as host,sync_playwright()as pw:
        b=pw.chromium.launch(channel='chromium',headless=True,args=['--disable-background-networking','--use-angle=d3d11','--enable-gpu'])
        pg=b.new_page(viewport={'width':1920,'height':1080},device_scale_factor=1);pg.set_default_timeout(60000)
        pg.route('**/*',lambda r:r.continue_() if r.request.url.startswith(host)else r.abort())
        errors=[];pg.on('pageerror',lambda e:errors.append(str(e)))
        pg.on('console',lambda m:print(m.text[:420],flush=True) if m.type in ('error','warning')else None)
        pg.goto(host)
        record['browser']=b.version;record['setup']=pg.evaluate(src.read_text('utf8'),probe)
        setup=record['setup'];print('SETUP',setup,flush=True)
        assert setup['metrics']['roots']==291574 and setup['metrics']['ddsBytes']==dds['payload']-sum(dds['files'][k]['payload'] for k in ['Sward_ORM.dds','Sward_BC5.dds'])
        assert setup['coverage']['greenDominant']>10000 and setup['coverage']['magenta']<30
        record['captures']={}
        for k in [0,3,1,8]:
            snap=pg.evaluate('x=>dx.shots(x)',k)
            assert snap['draw']['groundTris']>0 and snap['magenta']<50 and snap['greenDominant']>5000
            name=snap['draw']['name'];print('SHOT',name,snap['greenDominant'],snap['mean'],flush=True)
            screen[name]=pg.screenshot(type='jpeg',quality=94)
            snap['sha256']=hashlib.sha256(screen[name]).hexdigest();record['captures'][name]=snap
        record['wind']=pg.evaluate('()=>dx.wind(0)');print('WIND',record['wind'],flush=True)
        assert record['wind']['staticMatches']and record['wind']['changedBy12']>2000
        record['depth']=[pg.evaluate('k=>dx.occlude(k)',k) for k in ([0,3,8,14] if probe else range(78))]
        print('DEPTH',sum(a['occludedRoots']for a in record['depth']),sum(a['trianglesSaved']for a in record['depth']),sum(a['changed']for a in record['depth']),max(a['peak']for a in record['depth']),flush=True)
        if not probe:
            sequence=[]
            for i in range(0,78,13):
                sequence.extend(pg.evaluate('q=>dx.route(q)',list(range(i,i+13))))
            record['route']=sequence
            assert len(sequence)==78
            delta=[a['expectedSections']-a['plantDraws']for a in sequence]
            record['billboard_calls_saved']=dict(total=sum(delta),peak=max(delta),median=float(np.median(delta)))
            units={};hot={}
            # Maximum triangle view, lake lawn, eye-height vignette and first MX shot.
            for j in dict.fromkeys([0,3,max(range(78),key=lambda i:sequence[i]['mainTriangles']),14]):
                pg.evaluate('i=>dx.test(i,12).length',j)
                raw=pg.evaluate('i=>dx.test(i,64)',j)
                stats=summarize(raw);stats['index']=j;stats['timings']=raw
                units[sequence[j]['name']]=stats
                fixed=pg.evaluate('i=>dx.test(i,64,true)',j)
                assert all(x['instanceUpload']==0 and x['cached'] for x in fixed[1:])
                quick=summarize(fixed[1:]);quick['timings']=fixed
                hot[sequence[j]['name']]=quick
                print('HOT',j,quick['fps_wall'],flush=True)
                print('SYNC',j,sequence[j]['name'],stats['fps_wall'],stats['p95_ms'],flush=True)
            record['singleView']=units;record['reuse']=hot
            timed=pg.evaluate('()=>dx.day()');record['day']=dict(**summarize(timed),timings=timed)
            print('DAY',record['day']['fps_wall'],flush=True)
        pg.evaluate('()=>dx.close()')
        assert not errors,errors
        b.close()
    if probe:
        w=V.parent/'work/v20';w.mkdir(exist_ok=True,parents=True)
        for k,jpg in screen.items():write(w/('gpu_'+k+'.jpg'),jpg)
    elif '--refresh'in sys.argv:
        for k,jpg in screen.items():write(R/('GPU_'+k+'.jpg'),jpg)
        write(R/'CampusGPU.json',(json.dumps(record,indent=1,ensure_ascii=False,allow_nan=False)+'\n').encode())
    print('V20_CAMPUS_GPU_OK',len(record.get('route',[])),len(record.get('singleView',{})))
if __name__=='__main__':bench()
