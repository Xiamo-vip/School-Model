"""Extract projected triangles without touching scene data or invoking existing scene scripts.
Blender -b --factory-startup --disable-autoexec -t 3 hanjiang_v18_1/Hanjiang_v18_1.blend --python-exit-code 5 -P work/v20/lawns/extract.py
"""
from pathlib import Path
import bpy, numpy as np, json, os, time, re, sys
P=Path(__file__).resolve().parent
S=bpy.context.scene
assert bpy.app.background and Path(bpy.data.filepath).name=='Hanjiang_v18_1.blend'
def grab(field,key,dim=1,dtype='i'):
    out=np.empty(dim*len(field),dtype=dtype)
    field.foreach_get(key,out)
    if dim>1:return out.reshape(-1,dim)
    return out
mats={};names=[]; records=[]; tri=[];tags=[];buffer=0;it=0;mt=0;v=0;direct_trees=[]
def existing_gn_anchors():
    points={}
    for ob in S.objects:
        if ob.type!='MESH' or not len(ob.data.vertices):continue
        for md in ob.modifiers:
            if md.type!='NODES' or not md.node_group:continue
            kind=md.node_group.name
            if '乔木四档' in kind or '混交林' in kind:
                role='trees'
            elif any(w in ob.name for w in ('黄杨','檵木','春鹃','绣球','紫红篱','小叶篱','变叶木')):
                role='shrub'
            else:continue
            T=np.array(ob.matrix_world)
            uv=grab(ob.data.vertices,'co',3,'f')@T[:3,:3].T+T[:3,3]
            points[ob.name]=(role,uv[:,:2].astype('f'))
    np.savez_compressed(P/'anchors.npz',**{k:np.vstack([a for role,a in points.values() if role==k]) for k in ('trees','shrub')})
existing_gn_anchors()
def emit():
    global buffer,it
    if buffer:
        np.savez_compressed(P/('projected_%02d.npz'%it),tri=np.concatenate(tri),tags=np.concatenate(tags))
        print('chunk',it,buffer,flush=True)
        tri.clear();tags.clear();it+=1;buffer=0
for o in S.objects:
    if o.type!='MESH' or o.hide_render or not o.visible_get() or o.display_type in ('BOUNDS','WIRE'):continue
    mesh=o.data; k=mesh.name
    if not len(mesh.polygons):continue
    if k.startswith(('V14 植物绘本','V13 · 林冠','香樟 ·','V12 溪岸 · 河柳','南洋杉 ·','棕榈 ·')):
        direct_trees.append([o.name,*list(o.matrix_world.translation)])
        continue
    # Tiny props, flowers, fern leaves, street furniture are conservative no-grass masks.
    v+=1
    mw=np.asarray(o.matrix_world)
    xyz=(grab(mesh.vertices,'co',3,'f')@mw[:3,:3].T+mw[:3,3])
    # Skip out-of-campus objects.
    if xyz[:,0].max()<-735 or xyz[:,0].min()>500 or xyz[:,1].max()<-300 or xyz[:,1].min()>575:continue
    tris=mesh.loop_triangles
    idx=grab(tris,'vertices',3)
    f=grab(tris,'polygon_index')
    slot=[m.material.name if m.material else '' for m in o.material_slots] or ['']
    mid=np.minimum(grab(mesh.polygons,'material_index')[f],len(slot)-1)
    t=xyz[idx]
    ab=t[:,1,:2]-t[:,0,:2]; ac=t[:,2,:2]-t[:,0,:2]
    a=np.abs(ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0])*.5
    # Skip only vertical/degenerate projections. Include small path kerbs.
    mx=t.max(axis=1);mn=t.min(axis=1)
    ok=(a>0.0005) & (mx[:,0]>-735) & (mn[:,0]<500) & (mx[:,1]>-300) & (mn[:,1]<575)
    if not ok.any():continue
    oid=len(names);names.append(o.name)
    lk=np.array([mats.setdefault(m,len(mats))for m in slot],'i')
    tags.append(np.stack((np.full(ok.sum(),oid,'i'),lk[mid[ok]]),1).astype('u2'))
    tri.append(t[ok].astype('f'))
    buffer+=int(ok.sum()); mt+=int(ok.sum())
    for i in np.unique(mid[ok]):
        sel=ok&(mid==i)
        if a[sel].sum()<3:continue
        records.append((float(a[sel].sum()),o.name,slot[i],mn[sel].min(axis=0).round(3).tolist(),mx[sel].max(axis=0).round(3).tolist()))
    if buffer>=480000:emit()
emit()
(P/'data.json').write_text(json.dumps(dict(mats=list(mats),names=names,chunks=it,records=sorted(records,reverse=True),trees=direct_trees),ensure_ascii=False),'utf8')
print('finished',len(names),len(mats),v,mt,len(direct_trees),it,flush=True)
