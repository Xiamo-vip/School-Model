"""Serve only the V20 Tree Viewer and the neighbouring embedded Trees.glb on localhost."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
import webbrowser

HERE = Path(__file__).resolve().parent
TYPES = {
    'index.html': 'text/html; charset=utf-8',
    'leaf.svg': 'image/svg+xml',
    'viewer.css': 'text/css; charset=utf-8',
    'main.js': 'text/javascript; charset=utf-8',
    'foliage.js': 'text/javascript; charset=utf-8',
    'three-r180.js': 'text/javascript; charset=utf-8',
    'Three.LICENSE.txt': 'text/plain; charset=utf-8',
}


class ViewerHandler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def do_GET(self):
        self.send_asset(True)

    def do_HEAD(self):
        self.send_asset(False)

    def send_asset(self, payload):
        path = self.path.partition('?')[0]
        port = self.server.server_port
        if self.headers.get('Host', '') not in (f'127.0.0.1:{port}', f'localhost:{port}'):
            return self.send_error(403)
        if path in ('/', '/Viewer'):
            self.send_response(302)
            self.send_header('Location','/Viewer/')
            self.send_header('Content-Length','0')
            self.end_headers()
            return
        if path == '/Viewer/':
            path = '/Viewer/index.html'
        if path == '/Trees.glb':
            file, mime = HERE.parent / 'Trees.glb', 'model/gltf-binary'
        elif path.removeprefix('/Viewer/') in TYPES and path.startswith('/Viewer/'):
            key = path.removeprefix('/Viewer/')
            file, mime = HERE / key, TYPES[key]
        else:
            return self.send_error(404)
        if file.is_symlink() or not file.is_file():
            return self.send_error(404)
        with file.open('rb') as stream:
            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(file.stat().st_size))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            if payload:
                try:
                    shutil.copyfileobj(stream, self.wfile, 256*1024)
                except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
                    pass


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--no-open', action='store_true')
    ap.add_argument('--port', type=int, default=0)
    args = ap.parse_args()
    with ThreadingHTTPServer(('127.0.0.1', args.port), ViewerHandler) as server:
        url = f'http://127.0.0.1:{server.server_port}/Viewer/'
        print('V20 | ' + url + ' | Ctrl+C to exit.', flush=True)
        if not args.no_open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
