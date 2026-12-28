"""Read all delivered DDS layers on hardware GL and independently decode reference texels.
Needs Pillow >=11.3, NumPy, Playwright + Chromium. No downloads. Serves only the specified files
over a transient loopback endpoint. --only Leaf_BC7 is a probe; --refresh writes a full receipt.
"""
from pathlib import Path
import os,json,hashlib,time,shutil,threading,struct,sys,contextlib
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
T=Path(__file__).resolve().parent; V=T.parent; D=V/'Game/TexturesDX'; R=V/'Reports'
def read(p):return json.loads(p.read_bytes())
def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
@contextlib.contextmanager
def local(paths):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def do_GET(self):
            name=self.path
            if name=='/':
                page=b'<!doctype html><html lang="en"><title>Local texture QA</title></html>'
                self.send_response(200);self.send_header('Content-Type','text/html');self.send_header('Content-Length',str(len(page)));self.end_headers();self.wfile.write(page)
                return
            if name not in paths:self.send_error(404);return
            p=paths[name];self.send_response(200)
            self.send_header('Content-Type','text/javascript'if p.suffix=='.mjs'else 'application/octet-stream')
            self.send_header('Content-Length',str(p.stat().st_size));self.send_header('Cache-Control','no-store')
            self.end_headers()
            with p.open('rb')as f:shutil.copyfileobj(f,self.wfile,512*1024)
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as svr:
        h=threading.Thread(target=svr.serve_forever,daemon=True);h.start()
        try:yield 'http://127.0.0.1:'+str(svr.server_port)+'/'
        finally:svr.shutdown();h.join()
def reference(p,meta):
    assert sha(p)==meta['sha256'] and p.stat().st_size==148+meta['payload']
    data=[];fmt=meta['format']
    with p.open('rb')as f:
        h=struct.unpack('<4s36I',f.read(148));assert h[0]==b'DDS 'and h[32]==fmt and h[35]==meta['layers']
        for row in range(meta['layers']):
            for m in range(meta['mips']):
                n=meta['width']>>m;sz=max(n,4)
                px=Image.frombytes('RGB'if fmt==83 else'RGBA',(sz,sz),f.read(sz*sz),'bcn',5 if fmt==83 else 7)
                for i in range(11):
                    x=(i*53+row*19+3)*n//631%n;y=(i*83+row*97+31)*n//761%n
                    value=px.getpixel((x,y))
                    data.append(value if len(value)==4 else value+(255,))
        assert not f.read(1)
    arr=np.array(data,dtype='f')/255
    if fmt==99:
        v=arr[:,:3];arr[:,:3]=np.where(v<.04045,v/12.92,((v+.055)/1.055)**2.4)
    return arr
def execute():
    probe='--only' in sys.argv
    files=[D/(sys.argv[sys.argv.index('--only')+1]+'.dds')] if probe else sorted(D.glob('*.dds'))
    assert (probe or len(files)==25) and all(x.is_file() and x.resolve().parent==D for x in files)
    js=T/'sample_dds.js';code=js.read_text('utf8')
    lib=D/'dds.mjs';report={'method':'WebGL2 hardware GL texture upload from DX10 DDS blocks. GLSL ES3 texelFetch: 11 distributed coordinates per array layer and mip (small levels repeat coordinates). Reference: independent Pillow CPU decode, sRGB to linear. Explicit trilinear textureLod on 128x128 pixel centres per layer at 0, .5, ..., 6; compare masked area with its GPU base-level sample. No geometry, AF, lighting or timing measured.','sources':{x.name:sha(x)for x in [lib,js,Path(__file__)]},'files':{}}
    allow={'/'+x.name:x for x in files+[lib]}
    with local(allow)as origin,sync_playwright()as pw:
        br=pw.chromium.launch(channel='chromium',headless=True,args=['--disable-background-networking','--use-angle=d3d11','--enable-gpu'])
        report['browser']=br.version
        page=br.new_page();page.route('**/*',lambda r:r.continue_() if r.request.url.startswith(origin)else r.abort())
        page.goto(origin);rx=0;payload=0
        for p in files:
            meta=read(p.with_suffix('.json'));ref=reference(p,meta)
            result=page.evaluate(code,dict(file=p.name,coverage=meta['alpha_cutoff']))
            assert result['bytes']==meta['payload']
            if 'gpu' in report:assert report['gpu']==result['hardware']
            report['gpu']=result['hardware']
            val=np.array(result['samples']).reshape(-1,4)
            diff=np.abs(val-ref);err=diff.max(1)
            assert np.isfinite(diff).all()
            item=dict(sha256=meta['sha256'],layers=meta['layers'],format=meta['format'],payload=result['bytes'],mips=meta['mips'],
                 probes=len(val),mean_abs_error=float(diff.mean()),max_abs_error=float(diff.max()),p99_error=float(np.quantile(err,.99)))
            if result['area']:
                cov=np.array(result['area'])
                assert cov.shape==(13,meta['layers'])and cov.min()>.04
                delta=np.abs(cov-cov[0])*100
                item['area_percent_points']={str(k):[float(np.mean(v)),float(np.percentile(v,95)),float(np.max(v))]for k,v in zip(result['mips'],delta)}
                item['max_mean_area_error_pp']=float(delta.mean(axis=1).max())
            print(p.name,len(ref),'err',round(item['max_abs_error'],6),'mean ppm',round(diff.mean()*1e6,3),'coverage pp',round(item.get('max_mean_area_error_pp',0),4),flush=True)
            if float(err.max())>.012:raise AssertionError((p.name,int(err.argmax()),str(ref[err.argmax()]),str(val[err.argmax()])))
            assert item.get('max_mean_area_error_pp',0)<2.0
            report['files'][p.name]=item;rx+=len(val);payload+=result['bytes']
        br.close()
    report.update(texel_probes=rx,payload=payload)
    if not probe and '--refresh'in sys.argv:
        out=R/'TexturesGPU.json'
        if out.exists():
            folder=V.parent/'work/v20/bak';folder.mkdir(parents=True,exist_ok=True)
            shutil.copy2(out,folder/('TexturesGPU.'+str(time.time_ns())+'.json'))
        t=out.with_suffix('.writing');t.write_text(json.dumps(report,indent=1)+'\n','utf8');os.replace(t,out)
        assert read(out)==report
    print('DDS_GPU_OK',len(files),rx,payload)
if __name__=='__main__':execute()
