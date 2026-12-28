"""Read-only release integrity check: master, film, 4K PNGs and web frames.
Python 3.11+. No modules outside the standard library or network access needed.
"""
from pathlib import Path
import hashlib
import json
import struct
import sys
import zlib

ROOT = Path(__file__).resolve().parent.parent
CAM = ROOT / 'Cinematography'


def require(ok, message):
    if not ok:
        raise SystemExit('CHECK FAILED: ' + str(message))


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def png(path, expected):
    require(path.is_file(), path)
    with path.open('rb') as f:
        require(f.read(8) == b'\x89PNG\r\n\x1a\n', f'{path.name}: use git lfs pull')
        first = True
        found_image = False
        while True:
            n, kind = struct.unpack('>I4s', f.read(8))
            require(n <= path.stat().st_size, path.name)
            payload = f.read(n)
            crc, = struct.unpack('>I', f.read(4))
            require(crc == zlib.crc32(payload, zlib.crc32(kind)), f'{path.name}: CRC')
            if first:
                require(kind == b'IHDR' and n == 13, path.name)
                require(struct.unpack('>IIBB', payload[:10]) == expected, path.name)
                first = False
            if kind == b'IDAT':
                found_image = True
            if kind == b'IEND':
                require(found_image and n == 0 and not f.read(1), path.name)
                break


def main():
    manifest = json.loads((CAM / 'manifest.json').read_bytes())
    shots = json.loads((CAM / 'shots.json').read_bytes())
    require(len(shots) == 8 and list(shots) == list(manifest['stills']), 'shot list')
    for rel, digest in manifest['files'].items():
        p = (ROOT / rel).resolve()
        require(p.is_relative_to(ROOT) and p.is_file() and sha(p) == digest,
                f'{rel}: check file or run git lfs pull')
    for key, row in manifest['stills'].items():
        require(24 <= shots[key][2] <= 35 and shots[key][2] == row['lens_mm'], key)
        for folder, label, spec in [('renders', 'full', (3840, 2160, 16, 2)),
                                    ('renders/web', 'web', (1280, 720, 8, 2))]:
            p = ROOT / folder / (key + '.png')
            png(p, spec)
            require(sha(p) == row[label]['sha256'] and p.stat().st_size == row[label]['bytes'], key)
    print('V20_OK', len(shots), 'UHD_RGB16', len(shots), 'WEB_RGB8', len(manifest['files']), 'FILES')


if __name__ == '__main__':
    main()
