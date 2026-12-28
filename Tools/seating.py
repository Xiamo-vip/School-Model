"""Non-destructive placement offsets for V18.1 roots.
Blender Z, metres. Point meshes keep their original positions, including their paintable attributes.
GN translates each point by V20_SeatZ and optional V20_SeatXY before distributing the instances; wells use a local modifier input.
"""
import bpy,collections,hashlib,json,math
from pathlib import Path
from mathutils import Vector, Matrix
import numpy as np
T=Path(__file__).resolve().parent;V=T.parent;D=bpy.data
SEATS=T/'RootSeats.json'
ATTR='V20_SeatZ';PLAN='V20_SeatXY'
def read():return json.loads(SEATS.read_bytes())['records']
class Seats:
    def __init__(self):
        self.groups=collections.defaultdict(dict);self.applied=set()
        for row in read():
            table=self.groups[row['object']];i=row['vertex']
            assert i not in table
            table[i]=row
    def apply(self,rec,pos):
        assert (Vector(rec['xyz'])-Vector(pos)).length<.00012,(rec,pos)
        assert math.isfinite(rec['delta_z']) and abs(rec['delta_z'])<12
        assert rec['row'] not in self.applied
        self.applied.add(rec['row']);return float(rec['delta_z'])
    def cloud(self,ob,planar=False,spreads=False):
        m=ob.data
        assert ob.matrix_world==Matrix.Identity(4) and m.attributes.get(ATTR) is None,ob.name
        values=np.zeros(len(m.vertices),'f')
        xy=np.zeros((len(m.vertices),3),'f')
        ratios=np.ones((len(m.vertices),3),'f') if spreads else None
        rows=self.groups.get(ob.name,{})
        assert not rows or m.users==1,(ob.name,m.users)
        for i,r in rows.items():
            assert i is not None
            values[i]=self.apply(r,m.vertices[i].co)
            if spreads:ratios[i,:2]=r.get('scale_xy',1.)
            xy[i,:2]=(r.get('delta_x',0.),r.get('delta_y',0.))
            assert np.isfinite(xy[i]).all() and np.linalg.norm(xy[i])<16 and (planar or not any(xy[i]))
        if spreads:
            assert np.min(ratios)>.35 and np.max(ratios)<=1.001
            m.attributes.new('V20_Width','FLOAT_VECTOR','POINT').data.foreach_set('vector',ratios.ravel())
        if planar:
            assert PLAN not in m.attributes
            m.attributes.new(PLAN,'FLOAT_VECTOR','POINT').data.foreach_set('vector',xy.ravel())
        if rows:ob['V20_贴地计数']=len(rows)
        m.attributes.new(ATTR,'FLOAT','POINT').data.foreach_set('value',values)
        m.update()
    def single(self,o):
        row=self.groups.get(o.name,{}).get(None)
        dz=self.apply(row,o.matrix_world.translation) if row else 0.
        o[ATTR]=dz
        return tuple(o.matrix_world.to_3x3().inverted()@Vector((0,0,dz)))
    def finish(self):
        assert self.applied=={r['row'] for r in read()}
        return dict(records=len(self.applied),table=SEATS.name,sha256=hashlib.sha256(SEATS.read_bytes()).hexdigest(),
                    field=[ATTR,PLAN,'V20_Width'],note='World Z and optional XY in metres. Authoring vertices unchanged. Applied before instancing. For wells it is a local transform on the emitted geometry.')
def check():
    # Extend draw radius *only on affected old beds* in this read-only verification process.
    # The file is not saved and the original culling radii are restored before scene profiling.
    assert bpy.app.background
    c=bpy.context;c.view_layer.update();dg=c.evaluated_depsgraph_get()
    rows=read()
    byname=collections.defaultdict(list)
    for r in rows:
        if r['vertex'] is not None:byname[r['object']].append(r)
    undo=[];changed=set()
    observed=collections.defaultdict(list);dimensions=collections.defaultdict(list)
    def set_input(md,k,val):
        if hasattr(md,'properties') and hasattr(md.properties,'inputs'):
            slot=getattr(md.properties.inputs,k);old=slot.value;slot.value=val
        else:
            old=md[k];md[k]=val
        return old
    try:
        for name,entries in byname.items():
            if entries[0]['kind'] not in ('legacy','beds'):continue
            ob=D.objects[name]
            md=next(v for v in ob.modifiers if v.type=='NODES' and v.node_group.name.startswith('V20 ·'))
            for item in md.node_group.interface.items_tree:
                if item.name not in ('完整半径','消隐终点'):continue
                rad=20000. if item.name=='完整半径' else 21000.
                undo.append((ob,md,item.identifier,set_input(md,item.identifier,rad)))
            changed.add(name);ob.update_tag()
        assert len(undo)==2*len(changed)
        c.view_layer.update();dg=c.evaluated_depsgraph_get()
        for inst in dg.object_instances:
            if inst.is_instance and inst.parent and inst.parent.name in byname:
                observed[inst.parent.name].append(tuple(inst.matrix_world.translation))
                dimensions[inst.parent.name].append(tuple(inst.matrix_world.to_scale()))
    finally:
        for ob,md,k,val in undo:
            set_input(md,k,val);ob.update_tag()
        c.view_layer.update();dg=c.evaluated_depsgraph_get()
    groups={k:np.asarray(v) for k,v in observed.items()}
    assert set(byname)<=set(groups),(set(byname)-set(groups))
    # A tilted trunk or a flared solid preview has no requirement that the
    # lowest transformed vertex coincides with the stem centre. Measure the
    # actual world displacement of *all* emitted vertices against the same
    # graph with only the well translation set to zero, then test ground contact.
    def well_points(ob):
        verts=ob.evaluated_get(dg).data.vertices
        pts=np.empty((len(verts),3),'f');verts.foreach_get('co',pts.ravel())
        return pts.astype('d')@np.array(ob.matrix_world.to_3x3()).T+np.array(ob.matrix_world.translation)
    undo=[];well_bases={};well_checks=[]
    try:
        for r in rows:
            if r['vertex'] is not None:continue
            ob=D.objects[r['object']]
            md=next(v for v in ob.modifiers if v.type=='NODES' and v.node_group.name.startswith('V20 ·'))
            key=md.node_group.interface.items_tree['根颈偏移'].identifier
            prev=tuple(getattr(md.properties.inputs,key).value) if hasattr(md,'properties')and hasattr(md.properties,'inputs')else tuple(md[key])
            undo.append((ob,md,key,prev))
            set_input(md,key,(0.,0.,0.));ob.update_tag()
        c.view_layer.update();dg=c.evaluated_depsgraph_get()
        for ob,_,_,_ in undo:well_bases[ob.name]=well_points(ob)
    finally:
        for ob,md,k,val in undo:
            set_input(md,k,val);ob.update_tag()
        c.view_layer.update();dg=c.evaluated_depsgraph_get()
    results=[]
    for r in rows:
        name=r['object'];ob=D.objects[name]
        delta=np.array([r.get('delta_x',0.),r.get('delta_y',0.),r['delta_z']],dtype='d')
        goal=np.asarray(r['xyz'],dtype='d')+delta
        extra={}
        if r['vertex'] is None:
            pts=well_points(ob);offsets=pts-well_bases[name]
            assert len(pts)>5
            actual=np.asarray(ob.matrix_world.translation)+np.median(offsets,axis=0)
            gap=float(np.max(np.linalg.norm(offsets-delta,axis=1)))
            low=float(pts[:,2].min());base_depth=1000*(r['ground_z']-low)
            well_checks.append(dict(row=r['row'],n=len(pts),low_vertex_z=low,contact_depth_mm=base_depth,anchor_depth_mm=1000*(r['ground_z']-float(actual[2]))))
            assert base_depth>1. and base_depth<80. and actual[2]<r['ground_z']-.001,(r,low)
            assert abs(ob[ATTR]-r['delta_z'])<.000002
            test='well pivot from all emitted vertex pairs'
        else:
            i=r['vertex']
            assert abs(ob.data.attributes[ATTR].data[i].value-r['delta_z'])<.000002
            xy=ob.data.attributes.get(PLAN)
            if xy is not None:assert np.linalg.norm(np.asarray(xy.data[i].vector)-[*delta[:2],0.])<.000002
            else:assert not any(delta[:2])
            assert np.linalg.norm(np.asarray(ob.data.vertices[i].co)-r['xyz'])<.00004
            pts=groups[name];idx=np.argmin(np.linalg.norm(pts-goal,axis=1))
            actual=pts[idx];gap=float(np.linalg.norm(actual-goal))
            if 'source_scale_gltf' in r:
                width=r['scale_xy']
                before=np.array(r['source_scale_gltf'])[[0,2,1]]
                fit=(width,width,1.)
                assert np.linalg.norm(np.asarray(ob.data.attributes['V20_Width'].data[i].vector)-fit)<.000002
                deployed=np.array(dimensions[name][idx])
                error=float(np.abs(deployed-before*fit).max())
                assert error<.000006,(r['row'],before,fit,deployed)
                extra=dict(scale_gltf=deployed[[0,2,1]].tolist(),scale_max_err=error)
            test='GN anchor, extended draw distance' if name in changed else 'GN anchor'
        results.append(dict(row=r['row'],measured=list(map(float,actual)),error_mm=gap*1000,kind=test,**extra))
    peak=max(o['error_mm']for o in results)
    print('WELL_CHECKS',len(well_checks),sum(z['n']for z in well_checks),min(z['contact_depth_mm']for z in well_checks),max(z['contact_depth_mm']for z in well_checks),flush=True)
    doc={'well_checks':well_checks,'source':hashlib.sha256(SEATS.read_bytes()).hexdigest(),'active':c.scene.camera.name,'max_err_mm':peak,'expanded_bed_groups':len(changed),'verified':len(results),'checks':results}
    print('SEATS_READBACK',len(results),peak,[q for q in results if q['error_mm']>.15][:4],flush=True)
    assert peak<.15,peak
    return doc
