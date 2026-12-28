"""Derive an optional GPU LOD policy from the exported opaque silhouettes.
One-sided surface miss: if a contour pixel still hits material in the adjacent LOD, distance=0.
Sample both directions; aggregate the worst 97th percentile over eight horizontal views.
This is a screen-space material coverage estimator, not a continuous triangle Hausdorff bound.
Usage: python -B Tools/fit_sse.py [--refresh] (NumPy, Pillow, Numba and SciPy).
"""
from pathlib import Path
import sys,math,csv,hashlib,json,io
import numpy as np
from scipy.ndimage import distance_transform_edt,binary_erosion
import measure as m
V=m.V;G=m.G;R=V/'Reports'
stages=['LOD0','LOD1','LOD2','LOD3','Impostor']
def edge(img):
    return img&~binary_erosion(img)
def misses(mask,dist,pph):
    x=dist[mask]
    assert len(x)>0
    return float(np.quantile(x,.97,method='higher')/pph),float(np.max(x)/pph)
def run():
    units='Projected tree heights, using the full local ground-to-tip dimension as denominator.'
    maps=m.load(V/'Textures/Impostors.json')|m.load(V/'Textures/Uplands.json')
    prev_rows={(r['tree'],int(r['view']),r['level']):int(r['px'])for r in csv.DictReader((R/'Silhouettes.csv').open(encoding='utf-8-sig'))}
    rows=[];items={};inputs={}
    for lib in ('Trees','Hills'):
        r=m.Reader(lib);inputs[lib]=r.stats['sha256']
        for n in sorted(x[:-5]for x in r.geo if x.endswith('_LOD0')):
            spec=maps[n];h=spec['height'];w=spec['width']
            pph=m.SIZE*.935*h/max(w,h)
            basis=np.zeros((8,4))
            for i in range(8):
                old=None
                for j,s in enumerate(stages):
                    a,_,stats=m.coverage(r.geo[n+'_'+s],i,h,w,j==4)
                    assert prev_rows[n,i*45,s]==stats['px']
                    border=edge(a);dist=distance_transform_edt(~a)
                    if old is not None:
                        f,peak_f=misses(old[0],dist,pph)
                        rvs,peak_r=misses(border,old[1],pph)
                        basis[i,j-1]=max(f,rvs)
                        rows.append(dict(name=n,azimuth=i*45,from_level=j-1,to_level=j,pph=round(pph,4),
                               miss_fwd_p97=round(f,8),miss_back_p97=round(rvs,8),
                               max_miss_fraction=round(max(peak_f,peak_r),8)))
                    old=(border,dist)
            # A half-pixel quantisation reserve at the raster resolution.
            error=np.ceil((basis.max(0)+.5/pph)*1e7)/1e7
            items[n]=[float(x)for x in error]
        del r
    assert len(items)==29 and len(rows)==928
    doc=dict(format='HJ20-SSE/1',units=units,reference_size=m.SIZE,azimuths=8,metric='Max of forward/backward p97 contour-to-occupied-pixel error over 8 angles, plus 0.5 reference pixel. Indexed by adjacent transition L0->1 .. 3->4. Vertical view angles, target-device mips, wind and depth are not measured.',
             input_sha256=inputs,errors=items)
    vals=np.array(list(items.values()))
    print('SSE FRACTIONS',np.round(np.percentile(vals,[0,25,50,75,100],axis=0),4))
    print('PX AT NOMINAL CUT',np.round(np.percentile(vals*[550,230,84,27],[0,50,100],axis=0),3))
    out=G/'Engine/LodErrors.json';data=R/'SSE.csv'
    buf=io.StringIO();writer=csv.DictWriter(buf,fieldnames=list(rows[0]))
    writer.writeheader();writer.writerows(rows)
    enc=buf.getvalue().encode('utf-8-sig')
    if '--refresh'in sys.argv:
        m.atomic(out,json.dumps(doc,ensure_ascii=False,indent=1).encode('utf8'));m.atomic(data,enc)
    assert m.load(out)==doc and data.read_bytes()==enc
    print('SSE_FIT_OK',len(rows),len(items),flush=True)
if __name__=='__main__':run()
