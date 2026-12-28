import bpy,sys,os,json,time,numpy as np,contextlib
from pathlib import Path
P=Path(__file__).resolve().parent;V=P.parent;G=V/'Game';R=V/'Reports'
results={}
for stem in ('Trees','Hills','Understory'):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    file=G/(stem+'.glb')
    stats=json.loads(file.with_suffix('.json').read_bytes())
    with open(os.devnull,'w',encoding='utf8') as f,contextlib.redirect_stdout(f):
        bpy.ops.import_scene.gltf(filepath=str(file))
    d=bpy.data
    sc=[s for s in d.scenes if s.name.startswith('AssetLibrary')]
    print('SCENES',[(s.name,len(s.objects)) for s in d.scenes],flush=True)
    obs=[o for o in d.objects if not o.name.startswith('Display_')]
    print('sample',[(o.name,o.type,len(o.children))for o in obs[:4]])
    for ob in obs:
        if ob.type=='MESH' and not ob.name.endswith('Collision'):
            print('attributes',[(q.name,q.domain,q.data_type)for q in ob.data.attributes][:14],len(ob.data.uv_layers),flush=True);break
    found={o.name:o for o in obs if o.type=='MESH'}
    fails=[];total=0;wind=0
    for item in stats['prototypes']:
        n=item['name'];o=found.get(n)
        if not o:fails.append([n,'not found']);continue
        tris=len(o.data.loops)-len(o.data.polygons)*2
        if tris!=item['triangles']:fails.append([n,'tris',tris,item['triangles']])
        if not n.endswith('_Collision'):
            if not o.data.uv_layers or not o.data.materials:fails.append([n,'UV or mat'])
            if not any('WIND' in a.name.upper() for a in o.data.attributes):fails.append([n,'wind missing'])
            else:wind+=1
        if o.location.length>.001 or np.abs(np.array(o.scale)-1).max()>.0001:fails.append([n,'transform'])
        total+=tris
    missing=[im.name for im in d.images if im.source=='FILE' and not im.packed_file and im.filepath and not Path(bpy.path.abspath(im.filepath)).exists()]
    res=dict(objects=len(found),wind=wind,total_tri=total,materials=len(d.materials),images=len(d.images),missing=missing,failures=fails)
    results[stem]=res
    print(stem,len(found),wind,total,len(d.materials),len(d.images),len(missing),len(fails),fails[:4],flush=True)
if (R/'Reimport.json').is_file():assert results==json.loads((R/'Reimport.json').read_bytes())
assert not any(x['failures'] or x['missing'] for x in results.values())
print('GLB_ROUNDTRIP_OK')
