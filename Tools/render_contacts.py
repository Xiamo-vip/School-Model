"""V18.1/V20 close-ups. Render only. Never save a change to the original document."""
import bpy,sys,os,hashlib,json,math
from mathutils import Vector
from pathlib import Path
V=Path(__file__).resolve().parent.parent
args=sys.argv[sys.argv.index('--')+1:]
label=args[0]
D=bpy.data;s=bpy.context.scene
assert bpy.app.background and label in ('V18_1','V20')
with Path(D.filepath).open('rb')as f:
    H=hashlib.file_digest(f,'sha256').hexdigest()
record=json.loads((V/'Reports/Preservation.json').read_bytes())
assert H==record['sha256'if label=='V20'else 'archive_sha256']
if label=='V20':
    ctr=D.node_groups['V20 · 00 漫游与输出｜全局']
    ctr.nodes['ForceSolid'].boolean=True;ctr.update_tag()
# Release timeline camera binding for this render process only.
for marker in s.timeline_markers:marker.camera=None
s.render.engine='BLENDER_WORKBENCH';s.render.resolution_x=1536;s.render.resolution_y=864
s.render.resolution_percentage=100;s.render.film_transparent=False
s.render.use_sequencer=s.render.use_compositing=s.render.use_border=False
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.image_settings.color_depth='8'
s.view_settings.view_transform='Standard';s.view_settings.look='None';s.view_settings.exposure=0
sh=s.display.shading;sh.light='STUDIO';sh.color_type='MATERIAL';sh.show_object_outline=False;sh.show_specular_highlight=False
sh.studio_light='paint.sl';sh.show_cavity=True;sh.cavity_type='BOTH';sh.show_shadows=False;sh.background_type='WORLD'
sh.curvature_ridge_factor=.5;sh.curvature_valley_factor=1.12
s.display.render_aa='8';s.display.matcap_ssao_samples=12
world=D.worlds.new('QA_Backdrop');world.color=(.69,.782,.821);s.world=world
c=D.objects.new('ContactCamera',D.cameras.new('ContactQA'));s.collection.objects.link(c)
s.camera=c;c.data.dof.use_dof=False;c.data.type='PERSP';c.data.sensor_width=36.;c.data.clip_start=.025
shots={
    'Foot':((-201.39,205.6,4.87),(.74,-3.92,.67),35.,18.),
    'Fern':((-238.16,222.99,3.46),(-.4,-3.49,1.52),42.,12.),
    'Stair':((-204.01,209.7,7.32),(2.66,-15.02,2.79),36.,45.),
    'Terrace':((-189.33,231.33,10.02),(.43,4.84,1.26),39.,17.),
    'Walk':((-128.39,285.69,8.20),(3.48,-2.76,1.46),37.,57.),
    'Well':((80.144,-112.467,1.276),(-.39,-1.24,-.046),52.,2.75),
    'Road':((597.02,517.71,2.28),(-18.,6.4,2.18),32.,80.),
    'Hill':((359.88,537.14,35.23),(-11.,-24.,5.),34.,120.),
}
dest=V/'Views/Contact' if 'release'in args else V/'Variants/Contact'
dest.mkdir(exist_ok=True,parents=True)
result={}
for name,(pt,delta,lens,far)in shots.items():
    if name not in args and 'all' not in args:continue
    c.location=Vector(pt)+Vector(delta)
    c.rotation_euler=(Vector(pt)-c.location).to_track_quat('-Z','Y').to_euler()
    c.data.lens=lens;c.data.clip_end=far
    bpy.context.view_layer.update()
    out=dest/(label+'_'+name+'.png')
    stage=out.with_suffix('.part.png')
    assert not out.exists() and not stage.exists()
    s.render.filepath=str(stage)
    assert 'FINISHED'in bpy.ops.render.render(write_still=True)
    assert stage.stat().st_size>4000
    os.replace(stage,out)
    result[name]=dict(matrix=[list(row)for row in c.matrix_world],lens=lens,far=far,sha256=hashlib.sha256(out.read_bytes()).hexdigest())
    print('CONTACT',out.name,out.stat().st_size,flush=True)
print('CONTACT_RESULT',json.dumps(dict(source=H,label=label,engine=s.render.engine,cameras=result)),flush=True)
