"""Offscreen previews made from the real, unscaled border meshes. No icon cache needed."""
import bpy,sys
from pathlib import Path
from mathutils import Vector
import numpy as np
T=Path(__file__).resolve().parent;sys.path.insert(0,str(T))
V=T.parent;W=V.parent/'work/v20'
D=bpy.data
def shoot():
    assert bpy.app.background
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene
    out=W/'bakeBorder';out.mkdir(exist_ok=True)
    s.render.resolution_percentage=100;s.render.resolution_x=s.render.resolution_y=512
    s.render.engine='BLENDER_EEVEE';s.eevee.taa_render_samples=24
    s.render.film_transparent=True;s.render.image_settings.color_mode='RGBA';s.render.image_settings.file_format='PNG'
    s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast';s.view_settings.exposure=.64
    w=D.worlds.new('Study');s.world=w;w.use_nodes=True
    bg=next(n for n in w.node_tree.nodes if n.type=='BACKGROUND')
    bg.inputs[0].default_value=(.79,.88,1.,1.);bg.inputs[1].default_value=.75
    for i,(pos,power,col) in enumerate([((4.8,-4.7,7.9),3.51,(1.,.895,.754)),((-4.2,-.3,6.),2.01,(.93,.98,1.)),((-.42,5.4,2.5),2.71,(1.,.98,.84))]):
        ob=D.objects.new('Light',D.lights.new('Light','SUN'));s.collection.objects.link(ob)
        ob.data.energy=power;ob.data.color=col;ob.data.angle=.24
        ob.location=pos;ob.rotation_euler=(-ob.location).to_track_quat('-Z','Y').to_euler()
    c=D.objects.new('Proof',D.cameras.new('camera'));s.collection.objects.link(c);s.camera=c
    c.data.type='ORTHO';c.data.clip_start=.01;c.data.clip_end=100
    plants=[]
    for f in ['MCP_Final.blend','MCP_MacroII.blend','MCP_Border.blend']:
        if not (W/f).exists():continue
        with D.libraries.load(str(W/f),link=False) as (a,b):
            b.objects=[x for x in a.objects if x.startswith(('Shrub_','Meadow_')) and not x.endswith('_LOD1')]
        for o in b.objects:
            s.collection.objects.link(o);o.hide_viewport=False;o.hide_render=True;plants.append(o)
    bpy.context.view_layer.update()
    for o in plants:
        path=out/(o.name+'.png')
        if path.is_file() and 'force' not in sys.argv:continue
        o.hide_render=False
        angle=.415 if o.dimensions.z>o.dimensions.x*.42 else .742
        pts=np.empty((len(o.data.vertices),3),'f');o.data.vertices.foreach_get('co',pts.ravel())
        direction=Vector((.343,-1.,angle)).normalized()
        rot=(-direction).to_track_quat('-Z','Y')
        pts=pts@np.array(rot.to_matrix())
        c.data.ortho_scale=max(np.ptp(pts,axis=0)[:2])*1.15
        c.location=rot @ Vector((pts.max(0)+pts.min(0))*.5)+direction*5.
        c.rotation_euler=rot.to_euler()
        s.render.filepath=str(path)
        bpy.ops.render.render(write_still=True)
        o.hide_render=True
    print('BORDER PREVIEWS',len(plants),len(list(out.glob('*.png'))))
if __name__=='__main__':shoot()
