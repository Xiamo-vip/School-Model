"""Read-only checks for the three released placement buffers. Requires NumPy only.
Run: python -B verify.py [--compare PATH_TO_RECREATED_LAWNS]
No Blender, heavy cached terrain, internet connection or writable path is needed.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import numpy as np

ROOT=Path(__file__).resolve().parent
KEYS=('lawn','tussock','flower','fern','shrub','azalea')
BASE='e8a2fe7315ffa788a68eeb5406c89faaedd96c289915b91f2a78ba3cd7a83efd'
EXTRA='66054359a99407c4c0096a98b5d3b6636404796087650a391f23af46033eb3d5'
EAST='f2cc71d7236e1f6831ffb93ffcdd13e874cbd1cbabd2e98bd6c9e201d63fcc92'

def check(ok,why):
    if not ok: raise ValueError(why)

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def read(p):
    with np.load(p,allow_pickle=False)as handle:
        check(set(handle.files)==set(KEYS),f'Unexpected arrays: {p}')
        return {key:handle[key]for key in KEYS}

def layers(root=ROOT):
    """Return base, island and east-bank dictionaries, in stable order."""
    root=Path(root)
    return read(root/'points.npz'),read(root/'supplement'/'points.npz'),read(root/'east'/'points.npz')

def combined(root=ROOT):
    """Stack each type once. Never write any input file."""
    a,b,c=layers(root)
    return {key:np.vstack((a[key],b[key],c[key])) for key in KEYS}

def count_reference(a):
    return int(((a[:,0]>=99)&(a[:,0]<=151)&(a[:,1]>=68)&(a[:,1]<=124)).sum())

def nominal_hits(p,xyz):
    """Number of projected nominal 1.6 m squares over a specific ground location."""
    p=p.astype('d',copy=False)
    dx=xyz[0]-p[:,0];dy=xyz[1]-p[:,1]
    nx,ny,nz=p[:,3:6].T
    dot=(dx*nx+dy*ny)/(nz*(nz+1))
    tx=dx+nx*dot;ty=dy+ny*dot
    c=np.cos(p[:,6]);s=np.sin(p[:,6])
    r=np.maximum(abs(tx*c+ty*s),abs(ty*c-tx*s))
    return int(np.count_nonzero(r<.80*p[:,7]))

def verify(path=None):
    for line in (ROOT/'SHA256SUMS.txt').read_text('utf-8').splitlines():
        fingerprint,rel=line.split('  ',1)
        f=(ROOT/rel).resolve()
        check(f.is_relative_to(ROOT) and f.is_file() and digest(f)==fingerprint,f'Changed: {rel}')
    first=json.loads((ROOT/'summary.json').read_bytes())
    extra=json.loads((ROOT/'supplement'/'review.json').read_bytes())
    check(digest(ROOT/'points.npz')==BASE and digest(ROOT/'supplement'/'points.npz')==EXTRA,'Unexpected release')
    east=json.loads((ROOT/'east'/'review.json').read_bytes())
    check(digest(ROOT/'east'/'points.npz')==east['sha256']==EAST,'Unexpected east layer')
    a,b,c=layers()
    g=read(ROOT/'supplement'/'groups.npz')
    all_count=region_total=0
    print('type          base   supplement    east   combined    reference')
    for key in KEYS:
        p=a[key];q=b[key];t=c[key]
        for x in (p,q,t):
            check(x.shape==(len(x),9) and x.dtype==np.float32 and np.isfinite(x).all(),key+' schema')
            check(np.all(np.abs(np.linalg.norm(x[:,3:6],axis=1)-1)<1e-6),key+' normals')
            check(np.all((x[:,5]>0)&(x[:,7]>0)&(x[:,8]>=0)&(x[:,8]<=1)),key+' attributes')
        check(len(p)==first['types'][key]['kept'],key+' base')
        check(len(q)==len(g[key])==extra['regions']['campus']['count'][key],key+' supplement')
        check(count_reference(p)==first['types'][key]['inside_reference'],key+' reference')
        check(count_reference(q)==extra['regions']['reference']['count'][key],key+' extra reference')
        check(len(t)==(east['added'] if key=='lawn' else 0),key+' east')
        check(count_reference(t)==0,key+' east encroachment')
        n=len(p)+len(q)+len(t);r=count_reference(p)+count_reference(q)+count_reference(t)
        all_count+=n;region_total+=r
        print(f'{key:10} {len(p):7d} {len(q):12d} {len(t):7d} {n:10d} {r:12d}')
    check((all_count,region_total)==(183905,6347),'Combined totals')
    check(len(c['lawn'])==212 and np.all(c['lawn'][:,1]+1.25*c['lawn'][:,7]<68),'East footprint bounds')
    check(len(np.unique(np.vstack([a['lawn'][:,:2],c['lawn'][:,:2]]),axis=0))==144416,'Duplicate lawn centres')
    rays=json.loads((ROOT/'east'/'rays.json').read_bytes())
    for ray in rays:
        check(nominal_hits(a['lawn'],ray['first_hit'])==ray['base_tiles'],'Base ray')
        check(nominal_hits(c['lawn'],ray['first_hit'])==ray['extra_tiles'],'East ray')
    print('East:',len(c['lawn']),'tiles;',len(rays),'ground locations verified')
    with (ROOT/'supplement'/'islands.csv').open('r',encoding='utf-8-sig')as fh:
        rows=list(csv.DictReader(fh))
    ids=[int(row['id'])for row in rows]
    check(len(rows)==len(set(ids))==347,'Island index')
    for key in KEYS[1:]:
        bins=np.bincount(g[key],minlength=max(ids)+1)
        check(int(bins[ids].sum())==len(g[key]),key+' unknown island')
        check(all(bins[i]==int(row[key]) for i,row in zip(ids,rows)),key+' island counts')
    if path is not None:
        for rel in ('points.npz','supplement/points.npz','supplement/groups.npz','east/points.npz'):
            source=path/rel
            if rel=='east/points.npz' and not source.exists(): source=path/'checkstrip'/'points.npz'
            before=read(ROOT/rel);after=read(source)
            for k in KEYS:
                check(after[k].dtype==before[k].dtype and np.array_equal(before[k],after[k]),rel+' '+k)
            print('Matching arrays:',rel,'byte-identical archive:',digest(source)==digest(ROOT/rel))
    print('OK:',all_count,'combined,',region_total,'reference,',len(rows),'planting groups')

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compare',type=Path,help='Optional regenerated lawns directory')
    verify(parser.parse_args().compare)
