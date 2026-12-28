"""Automated, local-only WebGL tour controls/appearance test. Source launch via exact shipped Handler.
Windows Chromium, Playwright, Pillow. No account, persistent browsing context or network dependency.
"""
from pathlib import Path
from http.server import ThreadingHTTPServer
import io,sys,hashlib,json,threading,time,shutil,os,urllib.request
from PIL import Image,ImageStat
from playwright.sync_api import sync_playwright
V=Path(__file__).resolve().parent.parent;E=V/'Game/Engine';R=V/'Reports'
sys.path.insert(0,str(E));from serve import Handler,routes
def sha(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
def write(f,b):
    if f.exists():
        if f.read_bytes()==b:return
        dest=V.parent/'work/v20/bak';dest.mkdir(exist_ok=True,parents=True)
        shutil.copy2(f,dest/(f.name+'.'+str(time.time_ns())))
    k=f.with_suffix('.writing');k.write_bytes(b);os.replace(k,f)
def run():
    out=V.parent/'work/v20/tourQA';out.mkdir(parents=True,exist_ok=True)
    receipt={'sources':{p.name:sha(p)for p in [E/n for n in ['tour.mjs','index.html','walk.css','mark.svg','serve.py','Start.cmd']]+[Path(__file__)]},
       'checks':[],'draws':{},'layout':{},'method':'Exact read-only 127.0.0.1 handler. Chromium with hardware WebGL 2; no external requests. Reduced-motion at load; next/previous, select, freeze, shadows, movement, reset, overlay, resize.'}
    assert all(p.is_file()for p in routes.values())
    with ThreadingHTTPServer(('127.0.0.1',0),Handler)as srv,sync_playwright()as pw:
        thread=threading.Thread(target=srv.serve_forever,daemon=True);thread.start()
        host='http://127.0.0.1:%d/'%srv.server_port
        br=pw.chromium.launch(channel='chromium',headless=True,args=['--disable-background-networking','--use-angle=d3d11','--enable-gpu'])
        receipt['browser']=br.version
        p=br.new_page(viewport={'width':1440,'height':900},device_scale_factor=1,reduced_motion='reduce',locale='zh-CN')
        p.set_default_timeout(18000)
        errors=[];external=[]
        p.on('pageerror',lambda e:errors.append(str(e)))
        p.on('console',lambda m:print('CONSOLE',m.text[:320],flush=True)if m.type=='error' else None)
        p.on('response',lambda r:errors.append([r.status,r.url])if r.status>=400 else None)
        def route(r):
            if r.request.url.startswith(host):r.continue_()
            else:external.append(r.request.url);r.abort()
        p.route('**/*',route)
        p.goto(host+'Engine/',wait_until='domcontentloaded')
        p.locator("#interface[data-ready='yes'], #retry:not([hidden])").first.wait_for(state='attached',timeout=75000)
        assert p.locator('#retry').is_hidden(),(p.locator('#stage').inner_text(),errors)
        receipt['gpu']=p.evaluate("""()=>{let g=document.querySelector('canvas').getContext('webgl2');return g.getParameter(g.getExtension('WEBGL_debug_renderer_info').UNMASKED_RENDERER_WEBGL)}""")
        assert 'SwiftShader' not in receipt['gpu']
        def step():
            p.evaluate('()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r(1))))')
            p.wait_for_timeout(65)
        def size(w,h):
            p.set_viewport_size({'width':w,'height':h});step()
            state=p.evaluate("""()=>[document.documentElement.scrollWidth,innerWidth,...['nav','.controls','.place'].map(k=>{let a=document.querySelector(k).getBoundingClientRect();return [a.left,a.right,a.top,a.bottom]})]""")
            assert state[0]==state[1]==w
            for l,r,a,b in state[2:]:assert l>=0 and r<=w+1 and a>=0 and b<=h+1,state
            receipt['layout'][str(w)+'x'+str(h)]=state[2:]
        def photo(name):
            step()
            b=p.screenshot(type='jpeg',quality=92,animations='disabled');im=Image.open(io.BytesIO(b))
            stats=ImageStat.Stat(im.convert('L'))
            assert stats.stddev[0]>15 and stats.mean[0]>18 and stats.mean[0]<240,(name,stats.mean)
            write(out/(name+'.jpg'),b);return hashlib.sha256(b).hexdigest()
        def button(key):p.locator('#'+key).click();step()
        def key(k):p.keyboard.press(k);step()
        def assertFlag(tag,v):assert p.locator('#'+tag).get_attribute('aria-pressed')==str(v).lower(),tag
        def stage(i):
            p.locator('#camera').select_option(str(i));step()
            assert p.locator('#number').inner_text()==str(i+1).zfill(2)
        size(1440,900);assertFlag('wind',False);assertFlag('sun',True)
        print('TOUR WEBGL READY',receipt['gpu'],flush=True)
        for i in range(14):
            stage(i);name='%02d'%(i+1);receipt['draws'][name]={'title':p.locator('#title').inner_text(),'digest':photo(name)}
        assert len({x['digest']for x in receipt['draws'].values()})==14
        receipt['checks'].append('14 views')
        button('next');assert p.locator('#number').inner_text()=='01'
        button('prev');assert p.locator('#number').inner_text()=='14'
        key('ArrowRight');assert p.locator('#number').inner_text()=='01'
        key('2');assert p.locator('#number').inner_text()=='02'
        receipt['checks'].append('wrap, keyboard and numeric jump')
        p.mouse.move(640,420);p.wait_for_timeout(400);a=photo('start');button('sun');assertFlag('sun',False);b=photo('shadeless');assert a!=b
        button('sun');assertFlag('sun',True)
        p.mouse.move(460,300);p.mouse.down();p.mouse.move(640,420,steps=4);p.mouse.up()
        moved=photo('turn');assert a!=moved
        p.keyboard.down('w');p.wait_for_timeout(360);p.keyboard.up('w');assert moved!=photo('move')
        key('r');p.wait_for_timeout(1840);assert photo('return')==a
        receipt['checks'].append('sun switch, drag, WASD and exact reset')
        key('h');assert p.locator('#interface').is_hidden();key('Escape');assert p.locator('#interface').is_visible()
        button('stats');key('Space');assertFlag('wind',True);p.wait_for_timeout(1550);photo('instrument')
        speed=p.locator('#speed').inner_text();assert 'FPS' in speed,speed
        key('Space');assertFlag('wind',False);key('i');assert p.locator('#panel').is_hidden()
        receipt['checks'].append('hide, escape, stats, wind on/off')
        for w,h in [(1280,720),(1024,800),(768,720),(414,896),(360,780),(740,368)]:
            size(w,h);stage(0);photo('responsive'+str(w))
            if w==414:
                button('stats');photo('compact');button('stats')
        assert not errors and not external,(errors,external)
        receipt.update(external_requests=external,errors=errors,verified=len(routes))
        br.close();srv.shutdown();thread.join()
    if '--refresh'in sys.argv:
        write(R/'Tour.json',(json.dumps(receipt,ensure_ascii=False,indent=1)+'\n').encode())
        for n in ('01','02','instrument'):
            write(R/('Tour_'+n+'.jpg'),(out/(n+'.jpg')).read_bytes())
    print('TOUR_OK',len(receipt['draws']),len(receipt['layout']),receipt['checks'])
if __name__=='__main__':run()
