"""Build one 4x2 parallax-free octant proxy at the same foot pivot as the real tree."""
from pathlib import Path
import math,json,bpy
def build(col,folder,index='Impostors.json'):
    keys=json.loads((folder/index).read_bytes())
    result={}
    for key,spec in keys.items():
        name=key+'_Impostor';im=bpy.data.images.load(str(folder/spec['texture']),check_existing=False)
        im.colorspace_settings.name='sRGB';im.alpha_mode='STRAIGHT'
        if not im.packed_file:im.pack()
        m=bpy.data.materials.new('V20 | MultiView • '+key[5:])
        m.use_nodes=True;m.use_backface_culling=False;m.surface_render_method='DITHERED';m['role']='Impostor';m['alpha_clip']=.414
        nodes=m.node_tree.nodes;link=m.node_tree.links.new;nodes.clear()
        def node(t,x,y):
            n=nodes.new(t);n.location=(x,y);return n
        tex=node('ShaderNodeTexImage',-609,230);tex.image=im
        p=node('ShaderNodeEmission',-193,167);link(tex.outputs[0],p.inputs[0])
        a=node('ShaderNodeMath',-330,447);a.operation='GREATER_THAN';a.inputs[1].default_value=.414;link(tex.outputs[1],a.inputs[0])
        tr=node('ShaderNodeBsdfTransparent',-180,-38);mix=node('ShaderNodeMixShader',55,145)
        link(a.outputs[0],mix.inputs[0]);link(tr.outputs[0],mix.inputs[1]);link(p.outputs[0],mix.inputs[2])
        out=node('ShaderNodeOutputMaterial',289,127);link(mix.outputs[0],out.inputs[0]);nodes.active=tex
        mesh=bpy.data.meshes.new(name);w=spec['width']*.5;h=spec['height']
        mesh.from_pydata([(-w,0,0),(w,0,0),(w,0,h),(-w,0,h)],[],[(0,1,2,3)])
        mesh.materials.append(m);mesh.update()
        pad=spec['padding']
        u0=pad*.25;u1=.25-u0;v0=.5+pad*.5;v1=1-pad*.5
        uv=mesh.uv_layers.new(name='UVMap');uv.uv.foreach_set('vector',[u0,v0,u1,v0,u1,v1,u0,v1])
        vc=mesh.color_attributes.new(name='VC_Wind',type='FLOAT_COLOR',domain='POINT')
        vc.data.foreach_set('color',[0.,0.,0.,0.]*2+[.86,.12,0.,.38]*2)
        obj=bpy.data.objects.new(name,mesh);col.objects.link(obj)
        obj['V20_asset']=key;obj['V20_mode']='Impostor';obj['V20_LOD']=4
        obj['views']='4x2 top left, column first; view i: Blender (-Y toward +X), 45 degrees per view'
        obj['glTF_view_angles']=[45*i for i in range(8)]
        result[key]=obj
    return result
