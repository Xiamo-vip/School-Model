"""Reproducible V20 game-tree maker. Only Blender 5.3, the Tools code and V20/Textures are needed.
Does not open or edit an existing file or depend on the school model. No network or registration.
blender -b --factory-startup --disable-autoexec --python-exit-code 5 -P Tools/cultivar.py -- --spec Tools/Cultivar.json
"""
from pathlib import Path
import os,sys,bpy,json,re,math,hashlib,shutil,time,argparse
from dataclasses import replace,asdict
from mathutils import Vector
import numpy as np
T=Path(__file__).resolve().parent;V=T.parent;X=V/'Textures';B=bpy.data
sys.path.insert(0,str(T))
import arboretum as A, uplands, impostors, export_glb
LIMIT={'seed':(0,2**31-1),'height':(4.,16.),'trunk_radius':(.08,.46),'crown_width':(2.9,16.),
       'branch_density':(.78,1.2),'branch_angle':(33.,80.),'branch_curvature':(.55,1.5),
       'leaf_density':(.80,1.22),'leaf_scale':(.75,1.21),'age':(10.,78.),'wind_strength':(0.,1.22)}
def read(path):
    data=json.loads(path.read_text(encoding='utf-8-sig'))
    preset=data.pop('preset')
    specs={a.name:a for a in A.presets()+uplands.specs()}
    if preset not in specs:raise ValueError('Preset not found. Available: '+', '.join(specs))
    ref=specs[preset]
    if not re.fullmatch(r'[A-Za-z][A-Za-z0-9]{0,9}',data['variant']):raise ValueError('variant: use a letter or short ID, e.g. C')
    for k,v in data.items():
        if k=='variant':continue
        lo,hi=LIMIT[k]
        if type(v) not in [int,float] or not lo<=v<=hi:raise ValueError('%s needs %s..%s'%(k,lo,hi))
    s=replace(ref,**data)
    if type(s.seed)!=int:raise ValueError('seed must be integer')
    if not .24<s.crown_width/s.height<1.86:raise ValueError('Check width / height ratio')
    return s
def mkdir(location,key):
    if location:
        dest=Path(location).expanduser().resolve()
        dest.mkdir(parents=True,exist_ok=False)
    else:
        dest=V/'Variants'/key
        for i in range(1,10000):
            path=dest if i==1 else dest.with_name(key+'_'+str(i))
            try:path.mkdir(parents=True,exist_ok=False)
            except FileExistsError:continue
            dest=path;break
        else:raise FileExistsError(key)
    for item in ['Textures','Game','Frames']:(dest/item).mkdir()
    return dest
def photos(s,root,c,objects,spec,samples):
    # EEVEE ortho in real proportion. Blender's image pixel rows are bottom-first.
    key=spec.name;ob=objects['L0'];tex=root/'Textures'
    sc=B.worlds.new('V20 Sky');s.world=sc;sc.use_nodes=True
    sky=next(n for n in sc.node_tree.nodes if n.type=='BACKGROUND')
    sky.inputs[0].default_value=(.70,.79,1.,1.);sky.inputs[1].default_value=.63
    def add(n,data):
        o=B.objects.new(n,data);c.objects.link(o);return o
    cam=add('View',B.cameras.new('View'));s.camera=cam
    cam.data.type='ORTHO';cam.data.clip_start=.01;cam.data.clip_end=200.
    for i,(po,en,color) in enumerate([((5,-3,11),2.91,(1.,.909,.772)),((-3,5,4.4),1.77,(.876,.963,1.))]):
        light=add('V20 Sun '+str(i+1),B.lights.new('Nursery','SUN'))
        light.location=po;light.rotation_euler=(-light.location).to_track_quat('-Z','Y').to_euler()
        light.data.color=color;light.data.energy=en;light.data.angle=.24
    s.render.engine='BLENDER_EEVEE';s.eevee.taa_render_samples=samples
    s.render.film_transparent=True;s.render.resolution_x=s.render.resolution_y=512;s.render.resolution_percentage=100
    s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA';s.render.image_settings.color_depth='8'
    s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast';s.view_settings.exposure=.1
    v=np.empty((len(ob.data.vertices),3),'f');ob.data.vertices.foreach_get('co',v.ravel())
    w=float(np.linalg.norm(v[:,:2],axis=1).max())*2;h=float(v[:,2].max())
    s.render.pixel_aspect_x=w/min(w,h);s.render.pixel_aspect_y=h/min(w,h)
    cam.data.ortho_scale=max(w,h)*1.04
    slab=np.zeros((1024,2048,4),'f');areas=[];bounds=[]
    for i in range(8):
        a=math.pi*i/4
        axis=Vector((math.sin(a),-math.cos(a),0))
        cam.location=axis*max(w,h)*2.75+Vector((0,0,h*.5))
        cam.rotation_euler=(-axis).to_track_quat('-Z','Y').to_euler()
        path=root/'Frames'/('view_%03d.png'%(i*45))
        s.render.filepath=str(path);bpy.ops.render.render(write_still=True)
        image=B.images.load(str(path),check_existing=False)
        try:
            image.alpha_mode='STRAIGHT'
            pixels=np.empty((512,512,4),'f');image.pixels.foreach_get(pixels.ravel())
        finally:B.images.remove(image)
        mask=pixels[:,:,3]>.30
        yy,xx=np.nonzero(mask)
        assert len(xx)>4800 and min(yy)>0 and max(yy)<511 and min(xx)>0 and max(xx)<511
        areas.append(round(float(mask.mean()),5))
        bounds.append([int(min(xx)),511-int(max(yy)),int(max(xx)),511-int(min(yy))])
        rgb=pixels[:,:,:3]
        # Pull colour into 12 transparent texels around leaf edges. Leave the true alpha unchanged.
        for k in range(12):
            partial=mask.copy()
            for axis,offset in ((0,1),(0,-1),(1,1),(1,-1)):
                edge=~partial & np.roll(mask,offset,axis=axis)
                if axis==0:edge[0 if offset>0 else -1,:]=False
                else:edge[:,0 if offset>0 else -1]=False
                rgb[edge]=np.roll(rgb,offset,axis=axis)[edge];partial|=edge
            mask=partial
        x=(i%4)*512;y=(1-i//4)*512
        slab[y:y+512,x:x+512]=pixels
    fn=key+'_Views.png';proxy=B.images.new(fn,2048,1024,alpha=True,float_buffer=False)
    proxy.alpha_mode='STRAIGHT';proxy.colorspace_settings.name='sRGB'
    proxy.pixels.foreach_set(slab.ravel());proxy.update();proxy.file_format='PNG'
    proxy.filepath_raw=str(tex/fn);proxy.save();B.images.remove(proxy)
    # Full mip alpha quantiles, native area-average reduction; separate from engine mip generation.
    plane=slab[:,:,3];mips=[]
    for k in range(7):
        mips.append(round(float(np.quantile(plane,1-np.mean(areas))),5))
        h0,w0=plane.shape;plane=plane.reshape(h0//2,2,w0//2,2).mean((1,3))
    sheet={key:dict(height=h,width=w,azimuth=[45*i for i in range(8)],padding=.01923076923,cols=4,rows=2,texture=fn,
                    coverage=areas,crop_check=bounds,coverage_mips=mips)}
    (tex/'Impostors.json').write_text(json.dumps(sheet,indent=1),'utf8')
    ob4=impostors.build(c,tex)[key]
    ob4.hide_render=True;ob4.hide_viewport=True
    cam.location=Vector((.48,-1.,.069))*max(w,h)*2.15+Vector((0,0,h*.5))
    cam.rotation_euler=(Vector((0,0,h*.5))-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale=max(w,h)*1.10
    s.render.resolution_y=s.render.resolution_x=1440
    s.render.pixel_aspect_x=s.render.pixel_aspect_y=1.
    s.render.filepath='//Preview.png'
    return ob4,areas
def build(args):
    assert bpy.app.background and not B.filepath, 'Start in a separate factory-startup Blender, no input file'
    spec=read(Path(args.spec));root=mkdir(args.out,spec.name)
    log='VARIANT '+str(root)
    print(log,flush=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene;c=s.collection
    s.name='V20 | '+spec.name;s.unit_settings.system='METRIC';s.unit_settings.scale_length=1.
    g=A.Habit(spec);a=json.loads((X/(A.atlas_name(spec)+'.json')).read_bytes())
    objects={};ref=None
    for i in range(4):
        surface=A.Surface(g,i,a)
        obj,ref=surface.commit(c,X,ref);objects['L'+str(i)]=obj
        obj.hide_render=obj.hide_viewport=bool(i)
        print(obj.name,surface.tris,surface.cards,surface.singles,flush=True)
    col=A.collision(g,c);col.hide_viewport=True
    for image in list(B.images):
        if image.source!='FILE':continue
        f=Path(bpy.path.abspath(image.filepath))
        shutil.copy2(f,root/'Textures'/f.name)
        if not image.packed_file:image.pack()
    proxy,areas=photos(s,root,c,objects,spec,args.samples)
    export_glb.G=root/'Game';export_glb.D=root/'Textures'
    export_glb.gltf('Trees')
    stats=json.loads((root/'Game/Trees.json').read_bytes());parts=stats['prototypes']
    assert len(parts)==6 and all(not q['zero_triangles'] and not q['uv_faults'] for q in parts)
    solid=A.Surface(g,0,a,True)
    display,ref=solid.commit(c,X,ref);display.hide_render=True
    objects['L0'].hide_viewport=True;objects['L0'].asset_mark()
    objects['L0'].asset_data.description='V20 game-ready LOD0. Solid preview is not exported; F12 shows the PBR version.'
    note=B.texts.new('V20 · Read me')
    note.write('实体模式下为几何叶簇预览。F12 使用 LOD0 遮罩枝簇。其他各级、八向替身和碰撞均在同一原点，默认隐藏。导出文件：Game/Trees.glb。\n')
    note.write(json.dumps(asdict(spec),ensure_ascii=False,indent=2))
    for screen in B.screens:
        for area in screen.areas:
            if area.type!='VIEW_3D':continue
            sp=area.spaces.active;sp.camera=s.camera;sp.region_3d.view_perspective='CAMERA'
            sp.shading.type='SOLID';sp.shading.light='STUDIO';sp.shading.color_type='MATERIAL';sp.shading.studio_light='paint.sl'
            sp.shading.show_object_outline=False;sp.overlay.show_overlays=False
    bpy.context.preferences.filepaths.save_version=0
    bpy.context.preferences.filepaths.file_preview_type='NONE'
    bpy.context.view_layer.update()
    target=root/(spec.name+'.blend')
    assert not target.exists() and bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True)=={'FINISHED'}
    record=dict(spec=asdict(spec),blend=target.name,blend_bytes=target.stat().st_size,angles=8,coverage=areas,
                glb=stats['sha256'],triangles={q['name']:q['triangles'] for q in parts})
    (root/'Result.json').write_text(json.dumps(record,ensure_ascii=False,indent=1),'utf8')
    print('CULTIVAR_OK',json.dumps(record),flush=True)
if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--spec',default=str(T/'Cultivar.json'));ap.add_argument('--out',default='')
    ap.add_argument('--samples',type=int,choices=range(4,65),default=12)
    build(ap.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []))
