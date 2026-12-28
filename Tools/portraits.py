"""Real LOD0 catalogue plates, using only the shipped nursery and its packed sky; read-only."""
import bpy,math,numpy as np,sys,os,time,json,hashlib
from pathlib import Path
from mathutils import Vector
V=Path(__file__).resolve().parent.parent
D=bpy.data
def main(args):
    assert bpy.app.background and not D.filepath
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    kind,px,ss=args[:3]
    names={}
    for package in ('Trees','Hills','Understory'):
        for row in json.loads((V/'Game'/(package+'.json')).read_bytes())['prototypes']:
            name=row['name']
            if ('_LOD' in name and not name.endswith('_LOD0'))or name.endswith(('_Impostor','_Collision')):continue
            names[name]=row
    assert len(names)==75
    if kind=='sample': names={k:names[k] for k in ('Shrub_Hydrangea_A_LOD0','Meadow_Iris_A_LOD0','Meadow_Sward_C','Tree_Kanzan_A_LOD0','Tree_Camphor_B_LOD0','Tree_RoyalPalm_A_LOD0')}
    elif kind=='herbs': names={k:r for k,r in names.items()if not k.startswith('Tree_')}
    elif kind=='trees': names={k:r for k,r in names.items()if k.startswith('Tree_')}
    elif kind!='all':raise ValueError(kind)
    root=V/'Views/Field' if 'release' in args else V.parent/'work/v20/plates'
    root.mkdir(exist_ok=True,parents=True)
    with D.libraries.load(str(V/'Vegetation_v20.blend'),link=False) as (src,dst):
        assert set(names).issubset(src.objects)
        dst.worlds=[k for k in src.worlds if '初霁' in k]
        dst.objects=sorted(names)
    s.world=dst.worlds[0]
    assert len(dst.worlds)==1
    bg=next(q for q in s.world.node_tree.nodes if q.type=='BACKGROUND')
    bg.inputs[1].default_value=.83
    for i,(po,en,col,ang) in enumerate([((-5.4,-3.,7.8),3.08,(1.,.908,.764),.17),((1.3,5,4.8),3.12,(1.,.882,.728),.14),((4.,-6.,3.),1.21,(.8,.91,1.),.44)]):
        q=D.objects.new('Day'+str(i),D.lights.new('Key','SUN'));s.collection.objects.link(q)
        q.location=po;q.rotation_euler=(-q.location).to_track_quat('-Z','Y').to_euler()
        q.data.color=col;q.data.angle=ang;q.data.energy=en
    c=D.objects.new('Plate',D.cameras.new('Plate'));s.collection.objects.link(c);s.camera=c
    c.data.type='ORTHO';c.data.clip_start=.003;c.data.clip_end=140.
    s.render.resolution_percentage=100;s.render.resolution_x=s.render.resolution_y=int(px)
    s.render.film_transparent=True;s.render.image_settings.color_mode='RGBA';s.render.image_settings.file_format='PNG';s.render.image_settings.compression=60
    s.render.engine='CYCLES';s.cycles.samples=int(ss);s.cycles.max_bounces=4
    s.cycles.diffuse_bounces=2;s.cycles.transparent_max_bounces=30;s.cycles.use_denoising=True
    s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.026
    s.render.use_persistent_data=True
    if 'gpu' in args:
        p=bpy.context.preferences.addons['cycles'].preferences;p.compute_device_type='OPTIX';p.get_devices()
        for d in p.devices:d.use=(d.type=='OPTIX')
        assert any(d.use for d in p.devices)
        s.cycles.device='GPU'
    else:s.cycles.device='CPU'
    s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast';s.view_settings.exposure=.33
    for ob in dst.objects:
        s.collection.objects.link(ob);ob.hide_viewport=True;ob.hide_render=True
    for ob in dst.objects:
        assert ob.data and ob.asset_data and ob.location.length<.00001
        tris=len(ob.data.loops)-2*len(ob.data.polygons)
        assert tris==names[ob.name]['triangles'],(ob.name,tris,names[ob.name]['triangles'])
        path=root/(ob.name+'.png')
        if path.is_file():continue
        ob.hide_viewport=False;ob.hide_render=False
        bpy.context.view_layer.update()
        mesh=ob.data
        pts=np.empty((len(mesh.vertices),3),'f');mesh.vertices.foreach_get('co',pts.ravel())
        if ob.name.startswith('Tree_'):z=.082
        elif ob.name.startswith(('Meadow_Cynodon','Meadow_Sward')):z=.70
        elif ob.name.startswith('Shrub'):z=.34
        else:z=.53
        direction=Vector((.421,-1.,z)).normalized()
        rot=(-direction).to_track_quat('-Z','Y');pts=pts@np.array(rot.to_matrix())
        c.data.ortho_scale=max(np.ptp(pts,axis=0)[:2])*1.119
        c.location=rot@Vector((pts.max(0)+pts.min(0))*.5)+direction*max(2.,c.data.ortho_scale*2.)
        c.rotation_euler=rot.to_euler()
        staging=path.with_suffix('.tmp.png')
        s.render.filepath=str(staging)
        start=time.monotonic()
        bpy.ops.render.render(write_still=True)
        assert staging.is_file()
        os.replace(staging,path)
        print('PLATE',ob.name,tris,round(time.monotonic()-start,2),path.stat().st_size,flush=True)
        ob.hide_render=True;ob.hide_viewport=True
    print('PLATES_OK',kind,len(names),px,ss,flush=True)
if __name__=='__main__':main(sys.argv[sys.argv.index('--')+1:])
