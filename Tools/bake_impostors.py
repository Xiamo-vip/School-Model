"""Eight actual EEVEE orthographic captures at each base pivot, not cross-faces."""
import sys,bpy,math,json,numpy as np,time
from pathlib import Path
from mathutils import Vector
V=Path(__file__).resolve().parent.parent;W=V.parent/'work/v20';ridge='ridge' in sys.argv
T=W/('bakeRidge' if ridge else 'bakeFinal')
T.mkdir(exist_ok=True)
assert bpy.app.background
d=bpy.data;bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
with d.libraries.load(str(W/('MCP_Hills.blend' if ridge else 'MCP_Final.blend')),link=False) as (a,b):
    b.objects=[n for n in a.objects if n.endswith('_LOD0') and n.startswith('Tree_')]
assert len(b.objects)==(4 if ridge else 25),len(b.objects)
trees=list(b.objects)
for o in trees:s.collection.objects.link(o);o.hide_render=True
c=d.objects.new('Baking',d.cameras.new('Baking'));s.collection.objects.link(c);s.camera=c;c.data.type='ORTHO'
c.data.clip_start=.01;c.data.clip_end=120
s.world=d.worlds.new('Open sky');s.world.use_nodes=True
n=next(a for a in s.world.node_tree.nodes if a.type=='BACKGROUND')
n.inputs[0].default_value=(.70,.79,1.,1);n.inputs[1].default_value=.63
for i,(pos,pow,col) in enumerate([((5,-3,11),2.91,(1.,.909,.772)),((-3,5,4.4),1.77,(.876,.963,1.))]):
    o=d.objects.new('Sky'+str(i),d.lights.new('Light'+str(i),'SUN'));s.collection.objects.link(o)
    o.data.energy=pow;o.data.color=col;o.data.angle=.24
    o.location=pos;o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler()
s.render.engine='BLENDER_EEVEE';s.eevee.taa_render_samples=12
s.render.film_transparent=True;s.render.resolution_percentage=100
s.render.resolution_x=512;s.render.resolution_y=512
s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGBA'
s.render.image_settings.color_depth='8';s.render.image_settings.compression=12
s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast';s.view_settings.exposure=.10
s.render.use_persistent_data=True
spec={};t0=time.monotonic()
for o in sorted(trees,key=lambda x:x.name):
    k=o.name[:-5];o.hide_render=False
    v=np.empty((len(o.data.vertices),3),dtype='f');o.data.vertices.foreach_get('co',v.ravel())
    h=float(v[:,2].max());w=float(np.maximum(1e-5,np.linalg.norm(v[:,:2],axis=1)).max())*2
    spec[k]={'height':h,'width':w,'azimuth':[i*45 for i in range(8)],'padding':.01923076923,'cols':4,'rows':2}
    s.render.pixel_aspect_x=w/min(w,h);s.render.pixel_aspect_y=h/min(w,h)
    c.data.ortho_scale=max(w,h)*1.04
    for j in range(8):
        a=j*math.pi/4;dir=Vector((math.sin(a),-math.cos(a),0))
        c.location=Vector((0,0,h*.5))+dir*(max(w,h)*2.75)
        c.rotation_euler=(-dir).to_track_quat('-Z','Y').to_euler()
        p=T/(k+'_%d.png'%j);s.render.filepath=str(p)
        if not p.is_file():bpy.ops.render.render(write_still=True)
    o.hide_render=True
    print('BAKED',k,round(h,3),round(w,3),round(time.monotonic()-t0,2),flush=True)
(T/'camera.json').write_text(json.dumps(spec,indent=1))
print('VIEWS',8*len(trees),flush=True)
