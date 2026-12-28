"""V20 Lake East: read-only static loopback server, Python 3.9+, no packages."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import argparse
import shutil
import webbrowser

BASE = Path(__file__).resolve().parent
JS = 'text/javascript; charset=utf-8'
ROUTES = {
    '/LakeEast.glb': (BASE.parent / 'LakeEast.glb', 'model/gltf-binary'),
    '/Viewer/three-r180.js': (BASE.parent / 'Viewer' / 'three-r180.js', JS),
    '/Viewer/Three.LICENSE.txt': (BASE.parent / 'Viewer' / 'Three.LICENSE.txt', 'text/plain; charset=utf-8'),
    '/Lake/index.html': (BASE / 'index.html', 'text/html; charset=utf-8'),
    '/Lake/lake.css': (BASE / 'lake.css', 'text/css; charset=utf-8'),
    '/Lake/lake.js': (BASE / 'lake.js', JS),
    '/Lake/main.js': (BASE / 'main.js', JS),
    '/Lake/mark.svg': (BASE / 'mark.svg', 'image/svg+xml')
}


class Handler(BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def do_GET(self):
        self.send_file(True)

    def do_HEAD(self):
        self.send_file(False)

    def send_file(self, body):
        port = self.server.server_port
        if self.headers.get('Host', '') not in (f'127.0.0.1:{port}', f'localhost:{port}'):
            return self.send_error(403)
        relative = self.path.partition('?')[0]
        if relative in ('/', '/Lake'):
            self.send_response(302)
            self.send_header('Location', '/Lake/')
            self.send_header('Content-Length', '0')
            self.end_headers()
            return
        if relative == '/Lake/':
            relative = '/Lake/index.html'
        if relative not in ROUTES:
            return self.send_error(404)
        file, mime = ROUTES[relative]
        if file.is_symlink() or not file.is_file():
            return self.send_error(404)
        with file.open('rb') as stream:
            self.send_response(200)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(file.stat().st_size))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.end_headers()
            if body:
                try:
                    shutil.copyfileobj(stream, self.wfile, 256 * 1024)
                except (ConnectionAbortedError, ConnectionResetError, BrokenPipeError):
                    pass


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--no-open', action='store_true')
    parser.add_argument('--port', type=int, default=0)
    args = parser.parse_args()
    with ThreadingHTTPServer(('127.0.0.1', args.port), Handler) as server:
        url = f'http://127.0.0.1:{server.server_port}/Lake/'
        print(f'Lake East | {url} | Ctrl+C to stop.', flush=True)
        if not args.no_open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
