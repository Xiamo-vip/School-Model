"""Local-only GPU campus preview. Read-only allowlist, no external packages."""
from pathlib import Path
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
import sys,shutil,webbrowser
D=Path(__file__).resolve().parent;G=D.parent
paths={k:D/k for k in ('index.html','walk.css','tour.mjs','sun.mjs','plant_gpu.mjs','context.mjs','gpu-shaders.mjs','stream.mjs','instances.mjs','LodErrors.json','mark.svg')}
routes={'/Engine/'+k:v for k,v in paths.items()}
routes['/']=routes['/Engine/']=D/'index.html'
routes.update({'/Reports/BenchCameras.json':G.parent/'Reports/BenchCameras.json','/cover':G.parent/'renders/web/01-waterfront.png'})
for k in ['Trees','Hills','Understory','Planting']:
    for ext in (['.json','.bin']if k=='Planting'else ['.glb','.json']):routes['/'+k+ext]=G/(k+ext)
routes['/Site.glb']=G/'Site.glb'
for k in ['Bindings.json','LeafLayer.bin','dds.mjs','Leaf_BC5.dds','Leaf_BC7.dds','Leaf_ORMT.dds','View_BC7.dds','Sward_BC7.dds']:
    routes['/TexturesDX/'+k]=G/'TexturesDX'/k
for material in ('Bark','Cherry','PalmBark','PalmLeaf','Shrub','Meadow'):
    for channel in ('_BC7','_BC5','_ORM'):
        n=material+channel+'.dds';routes['/TexturesDX/'+n]=G/'TexturesDX'/n
class Handler(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*args):pass
    def do_GET(self):self.send_file(True)
    def do_HEAD(self):self.send_file(False)
    def send_file(self,body):
        port=self.server.server_port
        if self.headers.get('Host')not in ('127.0.0.1:'+str(port),'localhost:'+str(port)):return self.send_error(403)
        p=routes.get(self.path.split('?')[0])
        if p is None or not p.is_file()or p.is_symlink():return self.send_error(404)
        self.send_response(200)
        types={'.html':'text/html; charset=utf-8','.mjs':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8',
           '.json':'application/json','.glb':'model/gltf-binary','.png':'image/png','.svg':'image/svg+xml'}
        self.send_header('Content-Type',types.get(p.suffix,'application/octet-stream'))
        self.send_header('Content-Length',str(p.stat().st_size));self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff');self.send_header('Cross-Origin-Resource-Policy','same-origin')
        self.send_header('Content-Security-Policy',"default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; style-src 'self' 'unsafe-inline'")
        self.end_headers()
        if body:
            with p.open('rb')as f:
                try:shutil.copyfileobj(f,self.wfile,256*1024)
                except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
if __name__=='__main__':
    missing=[k for k,p in routes.items()if not p.is_file()]
    if missing:raise SystemExit('Missing '+str(missing))
    with ThreadingHTTPServer(('127.0.0.1',0),Handler)as http:
        url='http://127.0.0.1:%d/Engine/'%http.server_port
        print('Campus V20  |  '+url+'  |  Ctrl+C to close',flush=True)
        if '--no-open'not in sys.argv:webbrowser.open(url)
        try:http.serve_forever()
        except KeyboardInterrupt:pass
