"""Build a new file from the verified V18.1 archive. Runs only in background, never saves the input."""
import bpy,sys,os,json,hashlib,time,shutil,collections
from pathlib import Path
from mathutils import Vector
T=Path(__file__).resolve().parent;sys.path.insert(0,str(T))
from campus_plants import *
from campus_nodes import CTRLS
from math import radians
from collections import Counter
sha18='5585cf3e10f36305738daea8f5c049706d70135def00079565fc74da144e126c'
def profile(s,name,do_detail=False):
    t0=time.monotonic();ctx=bpy.context
    ctx.view_layer.update();dg=ctx.evaluated_depsgraph_get()
    ids=Counter();load=Counter();protos=Counter();mats=set();triangles={};sources=set()
    for x in dg.object_instances:
        o=x.object
        if o.type!='MESH':continue
        mesh=o.data;key=mesh.name
        if x.is_instance:
            if key.startswith(('Botany_','MacroSprig_')):family='Camera detail'
            elif key.startswith('Tree_'):family='Trees / '+key.split('_')[-1]
            elif key.startswith(('Meadow_','Shrub_')):family='Herbs / '+key.split('_')[0]
            elif x.parent and '山缘林冠' in x.parent.name:family='Ridges'
            else:family='Archive beds'
            protos[key]+=1
        else:
            family='Tree wells' if o.get('V20_asset') and 'V20_原网格' in o else 'Point roots' if o.get('V20_asset') else 'Base'
        me=mesh.as_pointer()
        if me not in triangles:triangles[me]=len(mesh.loops)-len(mesh.polygons)*2
        if key.startswith(('Tree_','Meadow_','Shrub_','Botany_','MacroSprig_')) and key not in sources:
            sources.add(key);mats.update(m.name for m in mesh.materials if m)
        load[family]+=triangles[me];ids[family]+=1
    warnings={o.name:[(k.type,k.message) for m in o.modifiers if m.type=='NODES' for k in getattr(m,'node_warnings',[])] for o in s.objects if o.type=='MESH' and len(o.modifiers)}
    warnings={k:v for k,v in warnings.items() if v}
    r=dict(scene=s.name,camera=s.camera.name,instances=dict(ids),triangles=dict(load),sum_tri=sum(load.values()),distinct_plant_meshes=len(sources),distinct_plant_materials=len(mats),warnings=warnings,time=round(time.monotonic()-t0,3))
    print('PROFILE',name,r,flush=True)
    if do_detail:r.update(prototypes=protos,materials=sorted(mats))
    return r
def view_preset(s):
    # Use the actual aspect of this camera, without a cached or decimated navigation render.
    for screen in D.screens:
        for a in screen.areas:
            if a.type!='VIEW_3D':continue
            view=a.spaces.active
            view.clip_start=.065;view.clip_end=2850
            view.overlay.show_overlays=False
            view.shading.type='SOLID';view.shading.color_type='MATERIAL'
            view.shading.light='STUDIO';view.shading.studio_light='paint.sl';view.shading.show_object_outline=False
            view.shading.show_cavity=False;view.shading.cavity_type='WORLD'
            view.shading.cavity_ridge_factor=.47;view.shading.cavity_valley_factor=1.04
            view.shading.show_shadows=False
            view.shading.background_type='VIEWPORT';view.shading.background_color=(.167,.24,.303)
            view.shading.show_specular_highlight=False
            view.use_local_camera=False;view.camera=s.camera
            view.region_3d.view_perspective='CAMERA'
            view.region_3d.view_camera_offset=(0.,0.)
            view.region_3d.view_camera_zoom=8.5
            view.lock_camera=False
def observation(s,cameras):
    # Copy scene-level settings; link all campus objects. Timeline, markers, cameras and animation in s are unchanged.
    original=s.name;s.name='V20 · 涵江校区｜完整游线 718 标记'
    s['V20_原场景']=original
    s['V20_说明']='沿用 V18.1 全部原始镜位、标记、建筑、道路与地表。另见“V20 · 01 湖东花径”。'
    # ID.copy() has zero real users in a background window and can be discarded on save.
    assert bpy.context.scene==s
    assert bpy.ops.scene.new(type='LINK_COPY')=={'FINISHED'}
    inspect=bpy.context.scene
    assert inspect is not s and inspect.users>=1
    inspect.name='V20 · 01 湖东花径｜植被对照'
    assert s.objects['基座 · 霞楼山麓']==inspect.objects['基座 · 霞楼山麓']
    refs=subtree(inspect.collection,'V20 · 摄影机｜参考与近景')
    for m in list(inspect.timeline_markers):inspect.timeline_markers.remove(m)
    for o in cameras:refs.objects.link(o)
    byname={o.name:o for o in cameras}
    def frame(key,name,pos,target,mm):
        ca=D.cameras.new('V20 | '+name)
        q=spawn('CAM_V20_'+key,refs,ca)
        q.location=pos;q.rotation_euler=(Vector(target)-Vector(pos)).to_track_quat('-Z','Y').to_euler()
        ca.lens=mm;ca.sensor_width=36;ca.clip_start=.035;ca.clip_end=2750
        q['V20_机位']=name
        if key in ('Bed','Branch'):
            ca.dof.use_dof=True;ca.dof.focus_distance=1.97 if key=='Bed' else 2.58
            ca.dof.aperture_fstop=5.2 if key=='Bed' else 5.6;ca.dof.aperture_blades=8
        byname[q.name]=q
    frame('Lake','樱下的草径',(130.6,83.15,3.32),(113.4,77.65,5.36),27.)
    frame('Glade','林窗与临水树群',(128.4,98.74,3.13),(116.,104.55,5.36),29.)
    frame('Bed','林下春鹃与草花',(127.18,82.15,2.49),(123.6,79.44,2.6),39.)
    frame('Branch','关山樱｜枝头',(127.49,81.68,6.92),(123.22,78.58,6.14),46.)
    frame('Grove','湖畔全景',(139.9,89.82,9.47),(116.,92.,3.5),25.)
    playlist=[('Ref2','原图 ② 湖东草坪'),('Ref1','原图 ① 近景樱花'),('Lake','樱下草径'),('Glade','林窗'),('Bed','花境'),('Branch','枝梢'),('Grove','湖岸')]
    for i,(key,n) in enumerate(playlist):
        m=inspect.timeline_markers.new(str(i+1)+' · '+n,frame=i+1)
        m.camera=byname['CAM_V20_'+key]
        m.camera.data.passepartout_alpha=.84;m.camera.data.clip_end=2850
    inspect.frame_start=1;inspect.frame_end=len(playlist);inspect.use_preview_range=False
    inspect.frame_set(1);inspect.camera=byname['CAM_V20_Ref2']
    inspect['V20_说明']='1 草地鸟瞰 · 2 樱花近景 · 3 草径 · 4 林窗 · 5 花境 · 6 枝梢 · 7 湖岸；完整时间线见第二场景。'
    for sc in [inspect,s]:
        sc.unit_settings.system='METRIC';sc.unit_settings.scale_length=1.
        sc.cycles.transparent_max_bounces=max(24,sc.cycles.transparent_max_bounces)
        sc.render.filepath='//Views/Render_'
        sc.render.use_persistent_data=False
    inspect.cycles.use_denoising=True
    # Full resolution, denoised stills. No engine-specific script is needed to reopen the project.
    inspect.render.engine='CYCLES';inspect.cycles.device='CPU'
    inspect.cycles.samples=32;inspect.cycles.use_adaptive_sampling=True
    inspect.cycles.adaptive_threshold=.045;inspect.cycles.max_bounces=5
    inspect.cycles.transparent_max_bounces=30;inspect.cycles.diffuse_bounces=2
    inspect.render.resolution_percentage=100;inspect.render.resolution_x=1920;inspect.render.resolution_y=1080
    inspect.render.image_settings.file_format='PNG';inspect.render.image_settings.color_mode='RGB'
    if hasattr(inspect.eevee,'shadow_pool_size'):inspect.eevee.shadow_pool_size='1024'
    inspect.render.use_compositing=False;inspect.render.use_sequencer=False
    bpy.context.window.scene=inspect
    inspect.frame_set(1)
    bpy.context.view_layer.update()
    print('OBSERVE',inspect.camera.name,len(inspect.timeline_markers),len(s.timeline_markers),len(D.objects),flush=True)
    assert s.frame_current==6175 and len(s.timeline_markers)==718 and s.camera.name=='V14 · 57｜至善路'
    view_preset(inspect)
    return inspect
def embed():
    notes=D.texts.new('00｜V20 漫游与资产说明')
    notes.write('''涵江校园    /    春日植被  V20
──────────────────────────────────
湖东花径：在时间线上用 ← → 逐帧查看七个镜头，1、2 对应两张参考图。
完整游线：从右上角切换到「V20 · 涵江校区｜完整游线 718 标记」。
实体模式直接用弯曲叶片、枝条及花簇几何；无需载入纹理便可走查。
切换材质预览不会自动切换叶片模式。F12 的 Cycles / EEVEE 使用遮罩枝簇与远景八方向替身。
要在材质预览中使用游戏资产，请见文本「V20_View.py」；默认 AUTO。
植物跟随场景相机；自由视口与相机分开时，可移「V20 · 实体巡游中心」到观察区域。
点阵物体保留每株位置、旋转、冠幅；新地被 6 组、复层绿篱 2 组及水岸原位菖蒲 1 组，统一节点「V20 · 00 漫游与输出｜全局」。
地被倍率是显示半径，与种植密度分开。渲染不会把局部叶簇扩成巨大的实体卡片。
根部校准按米存放在 V20_SeatZ（树穴为物体属性）与 V20_SeatXY；V20_Width 是坡地重栽冠幅，原始点位可在编辑模式复核。
V20_Trim 是附在 4 个场地网格上的旧绿篱面选集。关掉「06 混合网格」修改器可看原版，V20_Bank 只替换承托面材质。\n游戏资产在 Game 路径。独立资产级别、碰撞及测试场见 Vegetation_v20.blend。
如需重做，Tools 目录保留程序化生成器。无启动脚本，不依赖运行时插件。
''')
    for n in ['V20_View.py','arboretum.py','campus_nodes.py']:
        if (T/n).is_file():
            a=D.texts.new(n);a.write((T/n).read_text('utf8'));a.use_module=False
def main(args):
    assert bpy.app.background and D.filepath
    with open(D.filepath,'rb') as f:
        assert hashlib.file_digest(f,'sha256').hexdigest()==sha18
    t=time.monotonic();s=bpy.context.scene
    assert s.frame_current==6175 and len(s.timeline_markers)==718
    W.mkdir(parents=True,exist_ok=True)
    host=subtree(s.collection,'V20 · 植被与实例')
    src,trees,under,cameras=library(host,from_studio='workfiles' not in args)
    print('LOADED',len(trees),len(under),len(cameras),round(time.monotonic()-t,2),flush=True)
    res,ctrl=implant(s,trees,under,host)
    obs=observation(s,cameras)
    embed()
    print('CAMERA',obs.camera.name,list(obs.camera.location),obs.camera.data.lens,flush=True)
    res['camera']=obs.camera.name
    res['counts_all']={'scenes':len(D.scenes),'objects':len(D.objects),'meshes':len(D.meshes),'images':len(D.images)}
    res['profiles']={'ref2':profile(obs,'ref2',True)}
    rec=W/'build.json'
    if rec.exists():
        (W/'bak').mkdir(exist_ok=True)
        shutil.copy2(rec,W/'bak'/('build.json.'+str(time.time_ns())))
    temp=W/'build.writing';temp.write_text(json.dumps(res,ensure_ascii=False,indent=1),'utf8');os.replace(temp,rec)
    if 'save' in args:
        assert sum(map(len,under.values()))==72,'missing final perennial study'
        assert not any(k.startswith('V14') for arr in res['beds'] for tier in arr[2] for k in tier)
        target=V/'Campus.blend'
        if 'trial' in args:target=W/'Preview_v20.blend'
        if 'candidate' in args:target=V/'Hanjiang_v20_contact.blend'
        assert not target.exists(), 'Choose an empty output directory; refusing to overwrite '+str(target)
        path=target.with_name(target.stem+'_staging.blend');assert not path.exists()
        bpy.context.preferences.filepaths.save_version=0
        bpy.context.preferences.filepaths.file_preview_type='NONE'
        print('SAVE',path,flush=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True,relative_remap=False)
        os.replace(path,target)
        print('WRITTEN',target.stat().st_size,round(time.monotonic()-t,2),flush=True)
    if 'preview' in args:
        sys.path.insert(0,str(W));import preview
        preview.run(['SOLID','1280','8','1,2,3,4,5,6,7','Pilot'])
if __name__=='__main__':main(sys.argv[sys.argv.index('--')+1:])
