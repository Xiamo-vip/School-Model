"""Independent readback: compare all archive objects, retained mesh arrays and original camera program.
Back-end only; no values are written back into a Blender document.
"""
import bpy,sys,numpy as np,time,hashlib,os,json,collections
from pathlib import Path
from mathutils import Matrix
T=Path(__file__).resolve().parent;V=T.parent;D=bpy.data;W=V.parent/'work/v20'
sys.path.insert(0,str(T))
F=Path(D.filepath);A=bpy.context.scene
R=V/'Reports';R.mkdir(exist_ok=True)
def body(x):return json.dumps(x,ensure_ascii=False,separators=(',',':'),sort_keys=True).encode('utf8')
def h(a):return hashlib.sha256(body(a)).hexdigest()
def write(out,obj):
    tmp=out.with_suffix('.staging');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=1),'utf8');os.replace(tmp,out)
def values(seq,name,dim,ty='f'):
    z=np.empty(len(seq)*dim,ty)
    seq.foreach_get(name,z)
    if ty=='f':assert np.isfinite(z).all(),name
    return z
def mesh(m):
    digest=hashlib.sha256()
    for seq,key,size,ty in ((m.vertices,'co',3,'f'),(m.loops,'vertex_index',1,'i'),(m.edges,'vertices',2,'i'),(m.polygons,'loop_total',1,'i'),(m.polygons,'material_index',1,'i')):
        digest.update(values(seq,key,size,ty))
    for uv in m.uv_layers:
        digest.update(uv.name.encode('utf8'))
        digest.update(values(uv.uv,'vector',2))
    for key in ('azimuth','extent','size'):
        a=m.attributes.get(key)
        if a is None:continue
        if a.data_type=='FLOAT_VECTOR':digest.update(values(a.data,'vector',3))
        if a.data_type=='FLOAT':digest.update(values(a.data,'value',1))
    return [len(m.vertices),len(m.polygons),digest.hexdigest(),[x.name if x else None for x in m.materials]]
def pose(o):
    a=[o.type,tuple([round(x,6) for row in o.matrix_basis for x in row]),o.parent.name if o.parent else '',o.hide_viewport,o.hide_render]
    if o.type=='CAMERA':a.extend([o.data.type,o.data.lens,o.data.sensor_width,o.data.sensor_height,o.data.clip_start,o.data.clip_end,o.data.shift_x,o.data.shift_y])
    return a
def markers(q):return sorted((k.frame,k.name,k.camera.name if k.camera else '') for k in q.timeline_markers)
def signature(s):
    pres={};objs={};mesh_by={};cams={};count=0
    for o in sorted(D.objects,key=lambda x:x.name):
        name=o.name
        objs[name]=pose(o)
        if o.type=='CAMERA':cams[name]=objs[name]
        if o.type!='MESH':continue
        if o.data.name not in pres:pres[o.data.name]=mesh(o.data)
        mesh_by[name]=o.data.name
    return dict(objects=objs,cameras=cams,geometry=pres,mesh_by=mesh_by,markers=markers(s),
        timeline=[s.frame_current,s.camera.name,s.frame_start,s.frame_end,s.render.fps,s.render.fps_base],
        materials=sorted(m.name for m in D.materials))
def resources():
    imgs={x.name:hashlib.sha256(x.packed_file.data).hexdigest()for x in D.images if x.packed_file}
    broken=[im.name for im in D.images if im.source=='FILE' and not im.packed_file and im.filepath and not Path(bpy.path.abspath(im.filepath)).is_file()]
    return dict(packed=imgs,missing=broken,libraries=[b.filepath for b in D.libraries],
    unique=len(set(imgs.values())),marked=len([o for o in D.objects if o.asset_data]),previewed=len([o for o in D.objects if o.asset_data and o.preview and tuple(o.preview.image_size)==(128,128)]))
def read(p):return json.loads(p.read_bytes())
def compare(base,prod,record):
    retired=set(record['retired_reeds']);direct={row[0]for row in record['direct']}
    original=base['objects'];new=prod['objects']
    result={'original_objects':len(original),'present_original_objects':len(set(original)&set(new)),'new_objects':len(set(new)-set(original))}
    gone=sorted(set(original)-set(new))
    trans=[key for key,v in original.items()if key in new and h(v[:3])!=h(new[key][:3])]
    vis=[key for key,v in original.items() if key in new and h(v[3:5])!=h(new[key][3:5])]
    changes=[];mat_changes=[];unusual_links=[]
    for key,n in base['mesh_by'].items():
        if key not in prod['mesh_by']:continue
        m=prod['mesh_by'][key]
        a=base['geometry'][n];b=prod['geometry'][m]
        if h(a[:3])!=h(b[:3]):changes.append(key)
        if h(a[3])!=h(b[3]):mat_changes.append(key)
        if m!=n and key not in direct:unusual_links.append(key)
    badchanges=sorted(set(changes)^direct)
    badvis=sorted(set(vis)^retired)
    from campus_plants import TURF_OBJECTS
    assert {q[0]for q in record['replaced_slots']}==set(TURF_OBJECTS)
    for name,index,material in record['replaced_slots']:
        assert D.objects[name].data.materials[index].name==material=='V20 | Sward • 湿润短草'
    badmaterials=sorted((set(mat_changes)-direct)^set(TURF_OBJECTS))
    badcam=[o for o,p in base['cameras'].items()if o not in prod['cameras'] or h(p)!=h(prod['cameras'][o])]
    result.update(unchanged_mesh_objects=len(base['mesh_by'])-len(changes),old_mesh_objects=len(base['mesh_by']),root_pose_changes=len(trans),
       original_camera_count=len(base['cameras']),matched_original_cameras=len(base['cameras'])-len(badcam),
       camera_hash=h(base['cameras']),markers=len(base['markers']),markers_hash=h(base['markers']),timeline=prod['timeline'],
       same_markers=(h(base['markers'])==h(prod['markers'])),same_timeline=h(base['timeline'])==h(prod['timeline']),
       replaced_well_meshes=len(changes),hidden_water_objects=len(vis),terrain_material=record['replaced_slots'],
       mismatches={'missing':gone,'transforms':trans,'visibility':badvis,'mesh_data':badchanges,'material_assignment':badmaterials,'linkage':unusual_links,'cameras':badcam})
    return result

def main(args):
    assert bpy.app.background
    import campus
    print('ACTIVE',A.name,A.camera.name,A.frame_current,len(D.scenes),len(D.objects),flush=True)
    if args[0]=='base':
        with F.open('rb') as stream:assert hashlib.file_digest(stream,'sha256').hexdigest()==campus.sha18
        assert A.frame_current==6175 and len(A.timeline_markers)==718
        data=signature(A)
        data['images']=resources()
        write(W/'archive_signature.json',data)
        print('ARCHIVE',len(data['objects']),len(data['mesh_by']),len(data['markers']),len(data['cameras']),flush=True)
        return
    imgs=resources()
    orig=next(s for s in D.scenes if s.name.startswith('V20 · 涵江校区｜完整游线'))
    assert A.name.startswith('V20 · 01') and A.frame_current==1 and len(A.timeline_markers)==7
    assert orig.frame_current==6175 and orig.camera.name=='V14 · 57｜至善路'
    assert not D.libraries and not imgs['missing'] and imgs['marked']==imgs['previewed']==75
    record=read(W/'build.json')
    data=signature(orig);base=read(W/'archive_signature.json')
    result=compare(base,data,record);result['images']={k:v for k,v in imgs.items()if k!='packed'}
    result['images']['packed']=len(imgs['packed'])
    result['images']['same_archive']=sum(imgs['packed'].get(n)==dig for n,dig in base['images']['packed'].items())
    result['mismatches']['images']=[n for n,dig in base['images']['packed'].items()if imgs['packed'].get(n)!=dig]
    print('DIFF',{k:(len(v),v[:3]) for k,v in result['mismatches'].items()},flush=True)
    print('SAME',result['same_markers'],result['same_timeline'],'IMAGES',result['images'],flush=True)
    result['scenes']=[dict(scene=x.name,start=x.frame_start,end=x.frame_end,current=x.frame_current,markers=len(x.timeline_markers),camera=x.camera.name) for x in D.scenes]
    result['packed_table']=imgs['packed']
    result['V20']=dict(camera=A.camera.name,shading=[x.spaces.active.shading.studio_light for x in bpy.context.screen.areas if x.type=='VIEW_3D'],counts=record['counts'],units=A.unit_settings.scale_length)
    result['archive_sha256']=campus.sha18
    with F.open('rb') as stream:result['sha256']=hashlib.file_digest(stream,'sha256').hexdigest()
    result['new_asset_markers']=[]
    result['visibility_leaks']=[o.name for o in A.objects if o.type=='MESH' and (o.name.startswith(('Tree_','Shrub_','Meadow_','Botany_','MacroSprig_')) or o.data.name.startswith(('V14 植物绘本｜','V13 · 林冠','菖蒲 · 芦草 · LOD'))) and o.visible_get()]
    import seating
    seating_readback=seating.check()
    write(R/'RootReadback.json',seating_readback)
    result['root_seating']={k:v for k,v in seating_readback.items() if k!='checks'}
    import weave
    canopy=weave.readback()
    write(R/'SlopeReadback.json',canopy)
    result['slope_layout']=record['slope_layout']
    check=[];profiles=[]
    for i,k in enumerate(['Ref2','Ref1','Lake','Glade','Bed','Branch','Grove'],1):
        A.frame_set(i);bpy.context.view_layer.update()
        check.append([i,k,A.camera.name])
        assert A.camera.name=='CAM_V20_'+k,(i,A.camera.name)
        if i in [1,2,3,4,5,6,7]:
            prof=campus.profile(A,k,True)
            assert not prof['warnings']
            profiles.append(prof)
    assert len({h(f['prototypes'])for f in profiles})>=5
    result['new_asset_markers']=check
    write(R/'Profiles.json',profiles)
    result['instances_measured']=len(profiles)
    write(R/'Preservation.json',result)
    assert result['same_markers'] and result['same_timeline'] and not any(result['mismatches'].values()),str([(k,len(v))for k,v in result['mismatches'].items()])
    assert not result['visibility_leaks'],result['visibility_leaks'][:5]
    print('READBACK VERIFIED',result['matched_original_cameras'],result['markers'],result['unchanged_mesh_objects'],len(check),len(imgs['packed']))
if __name__=='__main__':main(sys.argv[sys.argv.index('--')+1:])
