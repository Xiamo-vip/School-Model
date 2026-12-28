"""Render a selection of V20 editorial stills. No save operation on the .blend.
blender -b --factory-startup --disable-autoexec Campus.blend --python-exit-code 7 -P Cinematography/film.py -- previews 960 24 all
blender -b --factory-startup --disable-autoexec Campus.blend --python-exit-code 7 -P Cinematography/film.py -- output 3840 768 all
"""
import bpy, json, sys, time, math
from pathlib import Path
from mathutils import Vector
D=bpy.data
s=bpy.context.scene
argv=sys.argv[sys.argv.index('--')+1:]
dest=Path(argv[0]).resolve()
dest.mkdir(exist_ok=True,parents=True)
width,samples=map(int,argv[1:3])
final=width>=3840
shots=json.loads(Path(__file__).with_name('shots.json').read_text(encoding='utf8'))
# Each value: camera XYZ, aim XYZ, lens mm, vertical shift, focus m, f-stop,
# [sun azimuth, elevation, strength (zero for sky), world strength,
# exposure EV, light RGB, HDRI rotation rad], optional [look, W, bounce XYZ,
# reflector aim XYZ, diameter m].
keys=list(shots) if argv[3]=='all' else argv[3].split(',')
assert bpy.app.background
assert width%16==0 and (not final or samples>=512)
assert all(k in shots for k in keys)
def rnd(x):return [round(z,6)for z in x]
def say(*a):print(*a,flush=True)
def inp(n,name,value):
    i=n.inputs.get(name)
    if i and not i.is_linked:i.default_value=value
def tune():
    count=0
    for m in D.materials:
        if m.node_tree is None: continue
        tag=m.name.split(' · ')[-1]
        bs=next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
        if not bs: continue
        if tag in {'glass','sea','slateGlass','mirror','nightGlass'}:
            for k,v in [('IOR',1.51),('Metallic',0.14),('Roughness',0.097),('Coat Weight',.36),('Coat Roughness',.07)]:inp(bs,k,v)
        elif tag in {'water','mxWater'}:
            for k,v in [('IOR',1.333),('Metallic',0.),('Roughness',.062),('Base Color',(.012,.046,.036,1))]:inp(bs,k,v)
            for n in m.node_tree.nodes:
                if n.type=='BUMP':inp(n,'Strength',.36)
        elif tag in {'ivory','pearl','bone','chalk','cladding'}:
            inp(bs,'Roughness',.54)
            inp(bs,'Metallic',.01)
            inp(bs,'IOR',1.46)
        else:continue
        count+=1
    say('PBR',count)
tune()
p=bpy.context.preferences.addons['cycles'].preferences
s.render.engine='CYCLES'
c=s.cycles
if 'cpu' not in argv:
    p.compute_device_type='OPTIX';p.get_devices()
    for dev in p.devices:dev.use=(dev.type=='OPTIX')
    devs=[dev.name for dev in p.devices if dev.use]
    assert devs,'For a CPU render add cpu to the end of the command.'
    c.device='GPU';say("OPTIX",devs)
else:c.device='CPU'
c.samples=samples;c.use_denoising=True;c.denoiser='OPENIMAGEDENOISE'
if hasattr(c,'denoising_use_gpu'):c.denoising_use_gpu=False
if hasattr(c,'denoising_quality'):c.denoising_quality='HIGH'
c.denoising_input_passes='RGB_ALBEDO_NORMAL'
c.denoising_prefilter='ACCURATE'
c.use_adaptive_sampling=True
c.adaptive_threshold=.011 if final else .048
c.adaptive_min_samples=32 if final else 4
c.max_bounces=8 if final else 4;c.diffuse_bounces=4 if final else 2;c.glossy_bounces=4 if final else 2
c.transmission_bounces=6;c.transparent_max_bounces=40;c.sample_clamp_indirect=10
c.blur_glossy=.6
c.use_animated_seed=False;c.seed=120
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
r=s.render;r.use_persistent_data=False;r.use_border=False;r.use_compositing=False;r.use_sequencer=False
r.resolution_x=width;r.resolution_y=width*9//16;r.resolution_percentage=100
r.pixel_aspect_x=r.pixel_aspect_y=1;r.use_stamp=False;r.film_transparent=False
r.image_settings.file_format='PNG';r.image_settings.color_mode='RGB';r.image_settings.color_depth='16' if final else '8'
r.image_settings.compression=35 if final else 10
r.use_simplify=False
D.node_groups['V20 · 00 漫游与输出｜全局'].nodes['ForceSolid'].boolean=False
suns=sorted([o for o in s.objects if o.type=='LIGHT' and o.data.type=='SUN'],key=lambda o:o.data.angle)
assert len(suns)==2
sun,fill=suns
fill.hide_render=True
world=s.world.node_tree
bg=next(n for n in world.nodes if n.type=='BACKGROUND')
rot=next(n for n in world.nodes if n.type=='VECTOR_ROTATE')
sat=next(n for n in world.nodes if n.type=='HUE_SAT')
env=next(n for n in world.nodes if n.type=='TEX_ENVIRONMENT')
say('SKY',env.image.name,env.image.size[:])
sat.inputs['Saturation'].default_value=1.04
cam=s.camera
cam.data.type='PERSP'
cam.data.sensor_width=36
cam.data.sensor_fit='HORIZONTAL'
cam.data.clip_start=.08;cam.data.clip_end=3500
cam.rotation_mode='QUATERNION'
def atmosphere():
    # Composite a small amount of skylight into distant geometry (scene-linear).
    vl=bpy.context.view_layer
    vl.use_pass_mist=True
    air=s.world.mist_settings;air.start=32;air.depth=410;air.falloff='LINEAR'
    g=D.node_groups.new('V20 | Aerial perspective','CompositorNodeTree')
    s.compositing_node_group=g
    g.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
    inp=g.nodes.new('CompositorNodeRLayers');inp.scene=s;inp.layer=vl.name
    out=g.nodes.new('NodeGroupOutput')
    f=g.nodes.new('ShaderNodeMath');f.operation='MULTIPLY';f.inputs[1].default_value=.205
    m=g.nodes.new('ShaderNodeMix');m.data_type='RGBA'
    cs=[a for a in m.inputs if a.type=='RGBA']
    cs[1].default_value=(.40,.53,.70,1)
    g.links.new(inp.outputs['Mist'],f.inputs[0]);g.links.new(f.outputs[0],m.inputs[0])
    g.links.new(inp.outputs['Image'],cs[0])
    g.links.new(next(a for a in m.outputs if a.type=='RGBA'),out.inputs[0])
    r.use_compositing=True
    say('AIR',inp.layer,f.inputs[1].default_value)
    return f,cs[1]
air,haze=atmosphere()
sky=world.nodes.new('ShaderNodeTexSky')
sky.sky_type='MULTIPLE_SCATTERING'
sky.sun_disc=True;sky.sun_size=math.radians(.65);sky.sun_intensity=1.0
sky.air_density=1;sky.aerosol_density=2.1;sky.ozone_density=1
original_sky=bg.inputs[0].links[0].from_socket
for key in keys:
    path=dest/(key+'.png')
    if path.exists():say('SKIP',key);continue
    location,target,mm,shift,focus,stop,light=shots[key][:7]
    az,el,power,ambient,exposure,temp,angle=light
    air.inputs[1].default_value=.142 if location[2]<100 else .066
    haze.default_value=(.53,.49,.45,1) if el<=16 else (.38,.50,.65,1)
    sun.rotation_mode='QUATERNION'
    a,h=map(math.radians,[az,el])
    direction=Vector((math.cos(h)*math.cos(a),math.cos(h)*math.sin(a),math.sin(h)))
    sun.rotation_quaternion=(-direction).to_track_quat('-Z','Y')
    sun.data.color=temp;sun.data.energy=power;sun.data.angle=math.radians(1.45)
    bg.inputs['Strength'].default_value=ambient
    rot.inputs['Angle'].default_value=angle
    if power==0:
        sky.sun_elevation=h;sky.sun_rotation=a
        # A weak cloud field fills the unlit side of foliage and softens the horizon.
        if angle>0:
            envmix=world.nodes.new('ShaderNodeMix');envmix.data_type='RGBA';envmix.blend_type='ADD'
            envmix.inputs[0].default_value=.97;envmix.clamp_result=False
            rgb=[v for v in envmix.inputs if v.type=='RGBA']
            world.links.new(sky.outputs[0],rgb[0])
            world.links.new(original_sky,rgb[1])
            world.links.new(next(v for v in envmix.outputs if v.type=='RGBA'),bg.inputs[0])
        else:world.links.new(sky.outputs[0],bg.inputs[0])
        air.inputs[1].default_value=.148
        haze.default_value=(.35,.249,.192,1.)
    else:world.links.new(original_sky,bg.inputs[0])
    s.view_settings.exposure=exposure
    # Local photographic bounce for the close-up. No mesh or source changes.
    if len(shots[key])>7:
        look,watts,centre,aim,diameter=shots[key][7]
        s.view_settings.look=look
        lamp=D.lights.new('Bounce light',type='AREA')
        lamp.shape='DISK';lamp.size=diameter;lamp.energy=watts
        lamp.color=(1.,.98,.932)
        bounce=D.objects.new('Soft garden reflector',lamp)
        s.collection.objects.link(bounce)
        bounce.location=centre
        bounce.rotation_euler=(Vector(aim)-Vector(centre)).to_track_quat('-Z','Y').to_euler()
        say('BOUNCE',look,watts,centre,aim)
    else:s.view_settings.look='AgX - Medium High Contrast'
    cam.location=location
    delta=Vector(target)-Vector(location)
    cam.rotation_quaternion=delta.to_track_quat('-Z','Y')
    cam.data.shift_y=shift;cam.data.shift_x=0
    cam.data.lens=mm
    cam.data.dof.use_dof=True;cam.data.dof.focus_object=None
    cam.data.dof.focus_distance=focus
    cam.data.dof.aperture_fstop=stop;cam.data.dof.aperture_blades=9
    bpy.context.view_layer.update()
    r.filepath=str(path)
    start=time.monotonic()
    say('SHOT',key,cam.name,rnd(cam.matrix_world.translation),rnd(cam.matrix_world.to_quaternion()@Vector((0,0,-1))),mm,'FOCUS',focus,'STOP',stop,'SUN',rnd(direction),width,c.samples,c.adaptive_threshold)
    assert 24 <= mm <= 35 and cam==s.camera
    result=bpy.ops.render.render(write_still=True)
    if 'FINISHED' not in result:raise RuntimeError('Render failed: '+key)
    if len(shots[key])>7:
        D.objects.remove(bounce,do_unlink=True)
        D.lights.remove(lamp)
    say('DONE',key,round(time.monotonic()-start,2),path.stat().st_size)
say('FINISHED',keys)
