"""Read-only parity check of revised root transforms, original evidence and evaluated Blender graph.
Pure Python 3.11: no working copy of V18.1 required. --refresh replaces the test report only.
"""
from pathlib import Path
import json, hashlib, struct, collections, math, time, shutil, os, sys
T=Path(__file__).resolve().parent;V=T.parent;R=V/'Reports';G=V/'Game'
def read(p):return json.loads(p.read_bytes())
def sha(blob):return hashlib.sha256(blob).hexdigest()
def slope(index,raw):
    """Compare the two supplementary Blender point banks to their exported world-space transforms.
    Only read the fixed little-endian float32 table from each NumPy archive, never unpickle objects.
    """
    import zipfile,ast
    B=T/'Weave';manifest=read(B/'layout.json');graph=read(R/'SlopeReadback.json')
    assert graph['manifest']==sha((B/'layout.json').read_bytes())
    table={};pairs=0
    for key,doc,n in [('plants',manifest,9),('bank',manifest['bank'],10)]:
        file=B/(key+'.npz')
        assert sha(file.read_bytes())==doc['sha256']==graph['points' if key=='plants'else 'bank_table']
        with zipfile.ZipFile(file)as f:blob=f.read('tab.npy')
        assert blob[:8]==b'\x93NUMPY\x01\x00'
        start=10+struct.unpack_from('<H',blob,8)[0]
        hd=ast.literal_eval(blob[10:start].decode('latin1'))
        assert hd['descr']=='<f4'and not hd['fortran_order'] and hd['shape']==(doc['stats']['final'],n)
        assert len(blob)-start==4*math.prod(hd['shape'])
        for rec in struct.iter_unpack('<'+str(n)+'f',blob[start:]):
            if key=='plants':x,y,z,ez,sx,sy,sz,k,_=rec;ex=ey=0.
            else:x,y,z,ex,ey,ez,sx,sy,sz,k=rec
            ax,ay,az=(math.cos(q/2) for q in (ex,ey,ez))
            bx,by,bz=(math.sin(q/2) for q in (ex,ey,ez))
            qx=bx*ay*az-ax*by*bz;qy=ax*by*az+bx*ay*bz
            qz=ax*ay*bz-bx*by*az;qw=ax*ay*az+bx*by*bz
            point=(x,z,-y);assert point not in table
            table[point]=(doc['forms'][int(k)],(qx,qz,-qy,qw),(sx,sz,sy))
        pairs+=doc['stats']['supporting_samples']
    count=len(table);first=287650;peak=0.
    for b in index['batches']:
        if b['kind']!='weave':continue
        assert b['offset']==first*40
        for i in range(first,first+b['count']):
            row=struct.unpack_from('<10f',raw,i*40)
            label,q,scale=table.pop(row[:3])
            assert label==b['meshes'][0] and scale==row[7:]
            if label.startswith('Shrub_'):assert b['meshes']==[label,label[:-1]+'1']
            else:assert len(b['meshes'])==1
            peak=max(peak,min(math.dist(row[3:7],tuple(sign*z for z in q)) for sign in (-1.,1.)))
        first+=b['count']
    assert not table and first==index['total'] and peak<.000003
    assert graph['near']['samples']==graph['far']['samples']==manifest['stats']['final']
    assert graph['bank']['samples']==manifest['bank']['stats']['final']
    return dict(verified=count,quaternion_error=peak,supporting_samples=pairs,archive=graph['manifest'])
def check():
    index=read(G/'Planting.json');raw=bytearray((G/'Planting.bin').read_bytes())
    seats=read(T/'RootSeats.json')
    assert index['hash']==sha(raw) and len(raw)==40*index['total']
    slope_check=slope(index,raw);assert index['total']==287650+slope_check['verified']
    assert seats['source']=='2441c1bb54fe022341c45710f7236509e038c0bb70cea6fc76059505a26b417c'
    groups={b['id']:b for b in index['batches']}
    rollup=collections.Counter();ver=read(R/'RootReadback.json')
    assert sha((T/'RootSeats.json').read_bytes())==ver['source']
    records=seats['records'];measured={row['row']:row for row in ver['checks']}
    assert len(measured)==len(records)==ver['verified']==len(set(d['row']for d in records))
    assert set(measured)==set(row['row']for row in records)
    drift=[];readback=[];embed=[];pair=[];transplants=[];widths=[];extents=[]
    for d in records:
        b=groups[d['batch']];q=d['row'];off=q*40
        assert d['kind']==b['kind'] and d['asset']==b['meshes'][0]
        assert off==b['offset']+d['batch_index']*40
        x,y,z=d['xyz'];dx=d.get('delta_x',0.);dy=d.get('delta_y',0.)
        X,Z,Y=struct.unpack_from('<3f',raw,off);Y=-Y
        assert all(not(99<=a<=151 and 68<=b<=124)for a,b in [(x,y),(X,Y)])
        assert (math.floor(x/64),math.floor(-y/64))==(math.floor(X/64),math.floor(-Y/64))
        target=(x+dx,y+dy,z+d['delta_z'])
        drift.append(1000*math.dist(target,(X,Y,Z)))
        readback.append(1000*math.dist(measured[q]['measured'],(X,Y,Z)))
        embed.append(1000*(d['ground_z']-Z))
        assert embed[-1]>.98,(d,embed[-1])
        if dx or dy:
            assert d['kind'] in ('canopy','beds')
            (pair if d['kind']=='canopy'else transplants).append(math.hypot(dx,dy))
        else:
            assert x==X and y==Y
        if 'source_scale_gltf' in d:
            ext=struct.unpack_from('<3f',raw,off+28)
            a,b,c=d['source_scale_gltf'];t=d['scale_xy']
            assert math.dist(ext,(a*t,b,c*t))<.000001
            extents.append(math.dist(ext,measured[q]['scale_gltf']))
            if t!=1.:widths.append(t)
            struct.pack_into('<3f',raw,off+28,a,b,c)
        rollup[d['kind']]+=1
        struct.pack_into('<3f',raw,off,x,z,-y)
    restored=sha(raw[:40*287650]);assert restored==seats['source'],(restored,seats['source'])
    assert max(drift)<.15 and max(readback)<.15 and max(extents)<.00001
    return dict(method='Read-only. Reverse only listed translations in memory; undo listed crown widths too. The first 287650 x 40 B must then match the previous release candidate. Appended slope rows are checked individually. Shifts are measured in world metres. Ground depth is at the centre of each corrected support, not a continuous Boolean.',
        rows=len(raw)//40,slope=slope_check,verified=len(records),translated_shrubs=len(transplants),transplant_range_m=[min(transplants),max(transplants)],adjusted_widths=len(widths),max_scale_error=max(extents),groups=dict(rollup),planar_moves=len(pair),planar_range_m=[min(pair),max(pair)]if pair else None,
        depth_at_centre_mm=[min(embed),max(embed)],max_target_to_stream_mm=max(drift),max_graph_to_stream_mm=max(readback),
        source_restored_sha256=restored,stream=index['hash'],table=ver['source'],unaffected_lake_roots=sum(index['reference'].values()))
if __name__=='__main__':
    doc=check();out=R/'RootParity.json'
    if '--refresh' in sys.argv:
        if out.exists():
            b=V.parent/'work/v20/bak';b.mkdir(exist_ok=True,parents=True)
            shutil.copy2(out,b/('RootParity.'+str(time.time_ns())+'.json'))
        tmp=out.with_suffix('.tmp');tmp.write_text(json.dumps(doc,indent=1),'utf8');os.replace(tmp,out)
    assert read(out)==doc
    print('ROOT_PARITY_OK',doc['rows'],doc['verified'],doc['planar_moves'],doc['max_graph_to_stream_mm'])
