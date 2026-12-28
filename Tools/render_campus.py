"""Render the actual V20 camera views. Modifications in memory only."""
import bpy,sys,json,time,math,os
from pathlib import Path
V=Path(__file__).resolve().parent.parent; W=V/'Variants'
def run(args):
    assert bpy.app.background
    s=bpy.context.scene;d=bpy.data
    print('ACTIVE',s.name,s.camera.name,s.frame_current,flush=True)
    mode,width,samples,playlist,prefix=args[:5]
    final='final' in args
    dest=W/'RenderCheck'
    dest.mkdir(exist_ok=True,parents=True)
    ctr=d.node_groups['V20 · 00 漫游与输出｜全局']
    ctr.nodes['ForceSolid'].boolean=(mode=='SOLID');ctr.update_tag()
    s.render.engine=dict(SOLID='BLENDER_WORKBENCH',EEVEE='BLENDER_EEVEE',CYCLES='CYCLES')[mode]
    s.render.use_sequencer=False;s.render.use_compositing=False;s.render.use_border=False
    if mode=='SOLID':
        sh=s.display.shading;sh.light='STUDIO';sh.color_type='MATERIAL';sh.show_object_outline=False;sh.show_specular_highlight=True
        sh.show_cavity=True;sh.cavity_type='BOTH'
        sh.cavity_ridge_factor=.52;sh.cavity_valley_factor=1.25;sh.curvature_ridge_factor=.44;sh.curvature_valley_factor=1.04
        sh.show_shadows='noshadow' not in args;s.display.light_direction=(.43,-.6,.67);sh.shadow_intensity=.34
        s.display.render_aa=str(int(samples));s.display.matcap_ssao_samples=10
        if 'walk' in args:
            sh.studio_light='paint.sl';sh.show_specular_highlight=False;sh.show_cavity=False;sh.show_shadows=False
        sh.background_type='WORLD'
        world=d.worlds.new('QA_Backdrop');world.color=(.49,.68,.91);s.world=world
        s.view_settings.view_transform='Standard';s.view_settings.look='None';s.view_settings.exposure=0
    elif mode=='EEVEE':
        s.eevee.taa_render_samples=int(samples)
        if hasattr(s.eevee,'use_raytracing'):s.eevee.use_raytracing=False
        if hasattr(s.eevee,'shadow_pool_size'):s.eevee.shadow_pool_size='1024' if 'pool1g' in args else '512'
        if 'day' in args:
            for o in s.objects:
                if o.type=='LIGHT' and o.data.type!='SUN':o.hide_render=True
    else:
        s.cycles.samples=int(samples);s.cycles.max_bounces=4;s.cycles.diffuse_bounces=2
        s.cycles.transmission_bounces=3;s.cycles.transparent_max_bounces=30;s.cycles.use_denoising=True
        s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=.045
        if 'fine' in args:s.cycles.adaptive_threshold=.028;s.cycles.max_bounces=5
        s.cycles.device='CPU'
        if 'GPU' in args:
            p=bpy.context.preferences.addons['cycles'].preferences;p.compute_device_type='OPTIX'
            p.get_devices();active=[]
            for dev in p.devices:
                dev.use=(dev.type=='OPTIX')
                if dev.use:active.append(dev.name)
            assert active
            print('OPTIX',active,flush=True);s.cycles.device='GPU'
    s.render.resolution_percentage=100;s.render.resolution_x=int(width);s.render.resolution_y=int(width)*9//16;s.render.film_transparent=False
    s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.image_settings.color_depth='8'
    s.render.image_settings.compression=20
    s.render.use_persistent_data='persistent' in args
    if '1k' in args or '2k' in args:
        s.render.use_simplify=True
        try:s.cycles.texture_limit_render='1024' if '1k' in args else '2048'
        except Exception as e:print(e,flush=True)
    for i in playlist.split(','):
        s.frame_set(int(i))
        o=next(x.camera for x in s.timeline_markers if x.frame==int(i))
        s.camera=o
        bpy.context.view_layer.update()
        print('SHOT',mode,i,s.camera.name,s.camera.data.lens,flush=True)
        target=dest/(prefix+'_'+o.name.replace('CAM_V20_','').replace(' / ','_').replace(' | ','_').replace('/','_')+'.png')
        if target.exists() and 'force' not in args:print('ALREADY',target);continue
        s.render.filepath=str(target)
        t=time.perf_counter()
        bpy.ops.render.render(write_still=True)
        print('RESULT',s.camera.name,Path(s.render.filepath).stat().st_size,round(time.perf_counter()-t,3),flush=True)
    print('DONE',mode,prefix,flush=True)
if __name__=='__main__':run(sys.argv[sys.argv.index('--')+1:])
