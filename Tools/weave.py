"""Slope planting extension. Keep civic geometry editable as-is; hide only identified plant faces.
Blender 5.x | attributes on original meshes are a non-destructive, individually editable FACE selection.
"""
from pathlib import Path
import bpy,math,json,hashlib,collections
import numpy as np
import campus_nodes as nodes
D=bpy.data;B=Path(__file__).resolve().parent/'Weave'
SLOT='V20 | Sward • 湿润短草'
def read(p):return json.loads(p.read_bytes())
def sha(raw):return hashlib.sha256(raw).hexdigest()
def arrays(me):
    def attr(data,field,vector=False):
        y=np.empty((len(data),3)if vector else len(data),'<f4'if vector else '<i4')
        data.foreach_get(field,y.ravel())
        return y
    return attr(me.vertices,'co',True),attr(me.loops,'vertex_index'),attr(me.polygons,'loop_total'),attr(me.polygons,'material_index')
def mask(plan,key):
    value=np.zeros(plan['total'],bool)
    for i,j in plan[key]:
        assert i<j<=len(value)and not value[i:j].any()
        value[i:j]=True
    return value
def input_masks(plan,m):
    a=arrays(m)
    assert len(m.polygons)==plan['total']
    assert sha(b''.join(v.tobytes()for v in a))==plan['pre_sha256'],(plan['name'],sha(b''.join(v.tobytes()for v in a)))
    trim=mask(plan,'trim_ranges');shelf=mask(plan,'turf_face_ranges')
    assert not (trim&shelf).any() and trim.sum()==plan['hidden_faces']
    return trim,shelf,a
def mesh_filter(layout):
    g=nodes.Graph('V20 · 06 混合网格｜仅替换旧绿篱',[('Geometry','g')],[('Geometry','g')])
    g.inp.location=(-860,320);g.out.location=(320,320)
    cut=g.n('GeometryNodeDeleteGeometry',-470,320,'仅移除旧篱壳和折片')
    cut.domain='FACE';cut.mode='ALL'
    g.put(g.inp.outputs[0],cut.inputs['Geometry'])
    g.put(g.attr(-852,65,'V20_Trim','BOOLEAN'),cut.inputs['Selection'])
    m=g.n('GeometryNodeSetMaterial',-58,320,'保留种植床承托 • 短草')
    g.put(cut.outputs[0],m.inputs['Geometry'])
    g.put(g.attr(-461,65,'V20_Bank','BOOLEAN'),m.inputs['Selection'])
    m.inputs['Material'].default_value=D.materials[SLOT]
    g.put(m.outputs['Geometry'],g.out.inputs[0])
    for plan in layout['archives']:
        o=D.objects[plan['name']];me=o.data
        assert me.users==1 and not o.modifiers
        trim,shelf,_=input_masks(plan,me)
        for key,a in [('V20_Trim',trim),('V20_Bank',shelf)]:
            assert key not in me.attributes
            me.attributes.new(key,'BOOLEAN','FACE').data.foreach_set('value',a)
        me.update();g.bind(o,{})
        o['V20_绿篱']='按原面号筛选。关闭本修改器可检查旧篱带。V20_Bank 为承托，不移除。'
def plant(parent,control):
    import campus_plants as cp
    layout=read(B/'layout.json')
    mesh_filter(layout)
    assert sha((B/'plants.npz').read_bytes())==layout['sha256']
    with np.load(B/'plants.npz',allow_pickle=False)as s:
        tab=s['tab'];normal=s['normal']
    forms=layout['forms'];n=len(forms)
    rows=[[D.objects[name[:-1]+str(k)]for name in forms]for k in range(2)]
    assert n==6 and len(tab)==layout['stats']['final'] and np.isfinite(tab).all()
    a=np.zeros((len(tab),9),'f');a[:,:3]=tab[:,:3];a[:,5]=1.
    a[:,6]=tab[:,3];a[:,7]=1.;a[:,8]=(tab[:,7]+.25)/n
    c=cp.subtree(parent,'V20 · 04 复层绿篱')
    o=cp.field('shrub',a,n,c);del o['V20_plot']
    o.name=f'V20 · 补植斜坡｜常绿与春鹃 × {len(tab):,}'
    o['V20_weave']='cluster';o['V20_data']='保留主干竖直向上；沿种植带的方向与冠幅，根盘逐点采样实测坡面。'
    me=o.data;me.name='V20 · 复层绿篱 / 地被根点'
    me.attributes['extent'].data.foreach_set('vector',tab[:,4:7].copy().ravel())
    me.attributes['ground_normal'].data.foreach_set('vector',normal.ravel())
    me.attributes.new('V20_Band','INT','POINT').data.foreach_set('value',tab[:,8].astype('i'))
    me.update()
    scale=(1.,1.,1.)
    graph=nodes.border(control,kinds=n,levels=2);graph.g.name='V20 · 06 斜坡灌木｜6 型 × 2 档'
    graph.bind(o,nodes.bed_settings(rows,scale,(98.,200.),[21.]))
    bpy.context.view_layer.update()
    rec=[o.name,len(tab),[[ob.name for ob in r]for r in rows],scale]
    desc={'records':len(tab),'table':layout['sha256'],'masks':sha((B/'layout.json').read_bytes()),
          'hidden_faces':sum(p['hidden_faces']for p in layout['archives']),
          'hidden_triangles':sum(p['hidden_triangles']for p in layout['archives']),
          'shelves':sum(p['supporting_faces']for p in layout['archives'])}
    bank=layout['bank']
    assert sha((B/'bank.npz').read_bytes())==bank['sha256']
    with np.load(B/'bank.npz',allow_pickle=False)as s:
        tab=s['tab'];normal=s['normal']
    names=bank['forms'];n=len(names)
    assert len(tab)==bank['stats']['final'] and n==6 and np.isfinite(tab).all()
    rows=[[D.objects[nm]for nm in names]]
    a=np.zeros((len(tab),9),'f');a[:,:3]=tab[:,:3];a[:,5]=1.
    a[:,7]=1.;a[:,8]=(tab[:,9]+.25)/n
    o=cp.field('fern',a,n,c);del o['V20_plot']
    o.name=f'V20 · 坡脚｜肾蕨、麦冬与苔草 × {len(tab):,}'
    o['V20_weave']='bank';o['V20_data']='三维坡面间距；朝坡外和日照方向生长。'
    me=o.data;me.name='V20 · 林缘坡地 / 蕨草根点'
    me.attributes['azimuth'].data.foreach_set('vector',tab[:,3:6].copy().ravel())
    me.attributes['extent'].data.foreach_set('vector',tab[:,6:9].copy().ravel())
    me.attributes['ground_normal'].data.foreach_set('vector',normal.ravel())
    me.update()
    graph=nodes.border(control,kinds=n,levels=1);graph.g.name='V20 · 07 护坡蕨草｜6 型'
    graph.bind(o,nodes.bed_settings(rows,scale,(32.,74.),[]))
    bpy.context.view_layer.update()
    desc['shrubs']=desc['records'];desc['bank']=len(tab);desc['bank_table']=bank['sha256']
    desc['records']+=len(tab)
    print('WEAVE',desc,flush=True)
    return [rec,[o.name,len(tab),[names],scale]],desc
def readback():
    # Compare original-to-evaluated polygon windings, positions & material assignments over every retained face.
    layout=read(B/'layout.json')
    c=bpy.context;c.view_layer.update();dg=c.evaluated_depsgraph_get()
    checks=[]
    for plan in layout['archives']:
        ob=D.objects[plan['name']];me=ob.data
        trim,shelf,(verts,loops,n,mat)=input_masks(plan,me)
        for label,a in [('V20_Trim',trim),('V20_Bank',shelf)]:
            saved=np.zeros(len(a),bool);me.attributes[label].data.foreach_get('value',saved)
            assert np.array_equal(a,saved)
        m=ob.evaluated_get(dg).data;v,l,q,r=arrays(m)
        assert len(q)==len(n)-trim.sum(),(ob.name,len(q),len(n),int(trim.sum()))
        keep=~trim
        assert np.array_equal(q,n[keep]),ob.name
        original=verts[loops[np.repeat(keep,n)]]
        final=v[l]
        assert np.array_equal(original,final),(ob.name,len(original),len(final))
        active=~shelf[keep]
        assert np.array_equal(r[active],mat[keep][active])
        assert all(m.materials[i].name==me.materials[i].name for i in np.unique(r[active]))
        assert all(m.materials[i].name==SLOT for i in np.unique(r[~active]))
        assert (np.bincount(l,minlength=len(v))>0).all()
        checks.append(dict(object=ob.name,original_polygons=len(n),rendered_polygons=len(q),preserved_materials=int(active.sum()),turfed=int((~active).sum()),removed=int(trim.sum()),removed_triangles=int((n[trim]-2).sum()),
             retained_corners=len(final),combined=sha(final.tobytes()+q.tobytes()+r[active].tobytes())))
    print('RETAINED FACES OK',sum(o['rendered_polygons']for o in checks),flush=True)
    with np.load(B/'plants.npz',allow_pickle=False)as f:tab=f['tab']
    with np.load(B/'bank.npz',allow_pickle=False)as f:ground=f['tab']
    shrub,=[ob for ob in c.scene.objects if ob.get('V20_weave')=='cluster']
    bank,=[ob for ob in c.scene.objects if ob.get('V20_weave')=='bank']
    is_bank=False
    host=shrub
    md=host.modifiers[0];undo=[]
    def put(k,val):
        if hasattr(md,'properties')and hasattr(md.properties,'inputs'):
            s=getattr(md.properties.inputs,k);v=s.value;s.value=val
        else:v=md[k];md[k]=val
        return v
    def fetch(near):
        seen={}
        for i in dg.object_instances:
            if not i.is_instance or not i.parent or i.parent.name!=host.name:continue
            mat=np.array(i.matrix_world)
            name=i.object.data.name
            key=tuple(mat[:3,3].astype('<f4'))
            assert key not in seen
            seen[key]=(name,mat)
        assert len(seen)==len(tab),(len(seen),len(tab))
        peak=0.
        for row in tab:
            if is_bank:
                from mathutils import Euler
                x,y,z,ex,ey,ez,sx,sy,sz,k=row
                expect=layout['bank']['forms'][int(k)]
                rot=np.array(Euler((ex,ey,ez)).to_matrix())*np.array([sx,sy,sz])
            else:
                x,y,z,angle,sx,sy,sz,k,j=row
                expect=layout['forms'][int(k)][:-1]+('0' if near else '1')
                cs,sn=math.cos(angle),math.sin(angle)
                rot=np.array([[cs,-sn,0],[sn,cs,0],[0,0,1]])*np.array([sx,sy,sz])
            nm,mat=seen[(x,y,z)]
            assert nm==D.objects[expect].data.name,(nm,expect,D.objects[expect].data.name)
            peak=max(peak,float(np.max(np.abs(rot-mat[:3,:3]))))
        assert peak<.000002
        return dict(samples=len(tab),max_basis_diff=peak)
    try:
        d={}
        for name,val in [('完整半径',20000.),('消隐终点',21000.),('切档 1',19000.)]:
            k=md.node_group.interface.items_tree[name].identifier
            undo.append((k,put(k,val)));d[name]=k
        host.update_tag();c.view_layer.update();dg=c.evaluated_depsgraph_get();near=fetch(True)
        put(d['切档 1'],.5);host.update_tag();c.view_layer.update();dg=c.evaluated_depsgraph_get();far=fetch(False)
    finally:
        for k,val in undo:put(k,val)
        host.update_tag();c.view_layer.update()
    host=bank;md=host.modifiers[0];tab=ground;is_bank=True;undo=[]
    try:
        for name,val in [('完整半径',20000.),('消隐终点',21000.)]:
            k=md.node_group.interface.items_tree[name].identifier
            undo.append((k,put(k,val)))
        host.update_tag();c.view_layer.update();dg=c.evaluated_depsgraph_get();herb=fetch(True)
    finally:
        for k,val in undo:put(k,val)
        host.update_tag();c.view_layer.update()
    print('RETAINED TRS AND BOTH LODS OK',near,far,herb,flush=True)
    return dict(archive=checks,near=near,far=far,bank=herb,manifest=sha((B/'layout.json').read_bytes()),points=layout['sha256'],bank_table=layout['bank']['sha256'])
