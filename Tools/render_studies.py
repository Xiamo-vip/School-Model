"""Reopen the standalone nursery, inspect real GN evaluations and render the studio plates.
No edits saved to the blend. Example in Blender background:
blender -b Vegetation_v20.blend --python-exit-code 5 -P Tools/render_studies.py -- inspect
blender -b Vegetation_v20.blend --python-exit-code 5 -P Tools/render_studies.py -- garden 1920 40 1,2,3,4,5,6 gpu
blender -b Vegetation_v20.blend --python-exit-code 5 -P Tools/render_studies.py -- tiers 2304 32 1,2,3,4,5
"""
import bpy,sys,math,hashlib,json,time,collections,os
from pathlib import Path
import numpy as np
V=Path(__file__).resolve().parent.parent
D=bpy.data;C=bpy.context
def check():
    assert bpy.app.background and not D.libraries
    scenes=sorted(D.scenes,key=lambda o:o.name)
    assert [len(s.timeline_markers) for s in scenes]==[6,30,3,5]
    assert all(s.unit_settings.scale_length==1. for s in scenes)
    assert len([o for o in D.objects if o.name.startswith('Tree_') and o.name.endswith('_Collision')])==29
    assets=[o for o in D.objects if o.asset_data]
    assert len(assets)==75 and sum(o.name.startswith('Tree_') for o in assets)==29
    for o in assets:
        assert o.preview and tuple(o.preview.image_size)==(128,128)
        assert np.std(np.array(o.preview.image_pixels).astype('i4').view('u1').reshape(-1,4)[:,3])>5
    images=[im for im in D.images if im.source=='FILE']
    assert all(im.packed_file for im in images)
    hashes={hashlib.sha256(i.packed_file.data).hexdigest()for i in images}
    assert len(images)==len(hashes)
    report={'blender':bpy.app.version_string,'file':Path(D.filepath).name,'assets':len(assets),'icons':len(assets),
            'unique_packed':len(hashes),'external_libraries':len(D.libraries),'scenes':[]}
    for j,s in enumerate(scenes):
        C.window.scene=s;s.frame_set(1)
        C.view_layer.update()
        counts=collections.Counter();faces=0
        for part in C.evaluated_depsgraph_get().object_instances:
            if not part.is_instance or part.object.type!='MESH':continue
            key=part.object.data.name
            counts[key.rsplit('_',1)[-1] if key.startswith('Tree_') else 'ground or twig']+=1
            mesh=part.object.data
            faces+=len(mesh.loops)-len(mesh.polygons)*2
        warnings=[w.message for o in s.objects for m in o.modifiers if m.type=='NODES' for w in getattr(m,'node_warnings',[])]
        assert not warnings
        if j==2:assert sum(counts.values())==4096,counts
        report['scenes'].append(dict(name=s.name,markers=len(s.timeline_markers),first_camera=s.camera.name,mesh_instances=counts,
                                   instance_triangles=faces,node_warnings=warnings))
    C.window.scene=scenes[0]
    path=V/'Reports'/'NurseryReadback.json'
    print('NURSERY_READBACK',json.dumps(report,ensure_ascii=False),flush=True)
    if not path.exists():path.write_text(json.dumps(report,ensure_ascii=False,indent=1),'utf8')
    else:assert json.loads(path.read_bytes())==report
    return scenes
def run(args):
    stages=check()
    mode=args[0]
    if mode=='inspect':return
    plan={'garden':(0,'Cycles',['Kanzan','Pistil','Border','Camphor','Willow','Bark']),
           'catalog':(1,'EEVEE',['TreeIndex']+[m.camera.name.split(' • ')[-1] for m in sorted(stages[1].timeline_markers,key=lambda m:m.frame)[1:]]),
           'stress':(2,'EEVEE',['Forest','ForestTop','ForestLow']),
           'tiers':(3,'EEVEE',['Kanzan','Camphor','RoyalPalm','Willow','BlackPine'])}
    idx,mode_default,names=plan[mode]
    s=stages[idx];C.window.scene=s
    width,samples=int(args[1]),int(args[2])
    frames=list(map(int,args[3].split(',')))
    engine='Cycles' if 'cycles' in args else 'EEVEE' if 'eevee' in args else mode_default
    s.render.engine='CYCLES' if engine=='Cycles' else 'BLENDER_EEVEE'
    s.render.resolution_x=width;s.render.resolution_y=round(width*(.238 if mode=='tiers' else 9/16))
    s.render.resolution_percentage=100;s.render.use_persistent_data='keep' in args
    s.render.use_compositing=False;s.render.use_sequencer=False;s.render.use_border=False
    s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.image_settings.color_depth='8'
    s.render.image_settings.compression=30;s.render.film_transparent=False
    if engine=='EEVEE':
        s.eevee.taa_render_samples=samples
        if hasattr(s.eevee,'use_raytracing'):s.eevee.use_raytracing=False
        if hasattr(s.eevee,'shadow_pool_size'):s.eevee.shadow_pool_size='1024' if mode=='stress' else '512' if mode=='catalog' else '256'
    else:
        s.cycles.max_bounces=6;s.cycles.diffuse_bounces=3;s.cycles.transparent_max_bounces=36
        s.cycles.use_denoising=True;s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.031;s.cycles.samples=samples
        s.cycles.device='CPU'
        if 'gpu' in args:
            p=C.preferences.addons['cycles'].preferences;p.compute_device_type='OPTIX';p.get_devices()
            for d in p.devices:d.use=d.type=='OPTIX'
            chosen=[d.name for d in p.devices if d.use]
            print('DEVICE',chosen,flush=True);assert chosen
            s.cycles.device='GPU'
    for i in frames:
        name=mode.title()+'_'+names[i-1]
        if engine!=mode_default:name+='_'+engine
        p=V/'Views'/(name+'.png')
        if p.is_file():
            if 'replace' not in args:print('EXISTS',p.name,flush=True);continue
            import shutil
            old=V.parent/'work/v20/bak'
            old.mkdir(parents=True,exist_ok=True);shutil.copy2(p,old/(p.name+'.'+str(time.time_ns())))
            s.render.filepath=str(p.with_suffix('.working.png'))
        s.frame_set(i);s.camera=next(m.camera for m in s.timeline_markers if m.frame==i)
        if mode=='tiers':
            s.camera.data.ortho_scale=73.
            assert s.camera.data.type=='ORTHO' and s.camera.data.clip_end==67.
        tmp=p.with_suffix('.working.png')
        s.render.filepath=str(tmp)
        C.view_layer.update();t0=time.monotonic()
        print('RENDER',mode,i,s.camera.name,engine,width,samples,flush=True)
        bpy.ops.render.render(write_still=True)
        assert tmp.is_file() and tmp.stat().st_size>3000
        os.replace(tmp,p)
        print('SAVED',p.name,p.stat().st_size,'seconds',round(time.monotonic()-t0,2),flush=True)
    print('FINISHED',mode,frames,flush=True)
if __name__=='__main__':run(sys.argv[sys.argv.index('--')+1:])
