"""Tiny crown reliefs for Blender Solid only. Used below 18 screen pixels instead of alpha cards.
Recover individual crown lobes from *the same tree* by farthest-point seeding and Lloyd iterations.
Complexity is bounded by silhouette samples, never by the number of leaves. Not a game LOD.
"""
from pathlib import Path
import bpy, math
from mathutils import Vector
import numpy as np
from math import cos,sin,pi,tau
def relief(o,col):
    m=o.data
    y=np.empty((len(m.vertices),3),'f');m.vertices.foreach_get('co',y.ravel())
    mat=np.empty(len(m.polygons),'i');m.polygons.foreach_get('material_index',mat)
    lengths=np.empty(len(m.polygons),'i');m.polygons.foreach_get('loop_total',lengths)
    indices=np.empty(len(m.loops),'i');m.loops.foreach_get('vertex_index',indices)
    slots=np.repeat(mat,lengths)
    leaves=slots>0
    xy=y[indices[leaves]]
    mm=slots[leaves]
    h=float(np.max(y[:,2]))
    tag=o.name.split('_')[1];g=np.random.default_rng(10432+int(h*7239))
    count=min(len(xy),2400)
    sel=g.choice(len(xy),count,replace=False)
    sampled=xy[sel];colors=mm[sel]
    coef=np.array([1.,1.,.57 if tag in ('Willow','Pendula') else .91],'f')
    p=sampled*coef
    k=14
    seeds=[p[np.argmax(p[:,2])]]
    ds=np.full(len(p),1.e11,'f')
    for j in range(k-1):
        ds=np.minimum(ds,((seeds[-1]-p)**2).sum(1))
        seeds.append(p[ds.argmax()])
    seats=np.asarray(seeds)
    for j in range(5):
        which=(((p[:,None,:]-seats)**2).sum(2)).argmin(1)
        seats=np.array([p[which==i].mean(0)for i in range(k)])
    v=[];faces=[];ids=[]
    def add(q):v.append(tuple(q));return len(v)-1
    def tri(q,c):faces.append(q);ids.append(int(c))
    def tube(path,rad,n):
        previous=None
        for j,x in enumerate(path):
            d=(Vector(path[min(j+1,len(path)-1)])-Vector(path[max(j-1,0)])).normalized()
            u=d.orthogonal().normalized();z=d.cross(u)
            ring=[add(Vector(x)+rad[j]*(cos(i*tau/n)*u+sin(i*tau/n)*z))for i in range(n)]
            if previous:
                for i in range(n):tri((previous[i-1],previous[i],ring[i],ring[i-1]),0)
            previous=ring
    root=y[y[:,2]<.021*h]
    if len(root)==0:raise ValueError(o.name)
    r=max(.053,float(np.quantile(np.linalg.norm(root[:,:2],axis=1),.61))*.52)
    floor=float(np.percentile(xy[:,2],2))
    top=max(.56*h,min(.76*h,floor+.17*h));join=max(.16*h,min(floor-.02*h,.35*h))
    stem=y[indices[slots==0]]
    def centre(alt):
        pts=stem[np.abs(stem[:,2]-alt)<.081*h]
        if not len(pts):return (0.,0.,alt)
        a=pts[np.linalg.norm(pts[:,:2],axis=1).argsort()[:8]]
        return (np.mean(a[:,0]),np.mean(a[:,1]),alt)
    tube([(0,0,0),centre(.11*h),centre(join),centre(top)],[r*1.43,r,r*.83,r*.33],5)
    for i in range(k):
        pp=sampled[which==i];q=pp.mean(0)
        clr=colors[which==i]
        fav=np.bincount(clr).argmax()
        sd=np.maximum(.004,np.std(pp,0));u=g.uniform(0.,tau)
        # Seven support directions fit the occupied cloud; keep the concavities between distinct shoots.
        ds=[(0,0,1),(0,0,-1)]+[(cos(u+j*tau/6),sin(u+j*tau/6),g.uniform(-.26,.26)) for j in range(6)]
        vs=[]
        for j,di in enumerate(ds):
            a=((pp-q)/sd)@np.array(di)
            pt=pp[np.argsort(a)[-min(4,len(pp)):]].mean(0)
            pt=q+.58*(pt-q)+.757*sd*np.asarray(di)
            vs.append(add(pt))
        hi,lo=vs[:2];side=vs[2:]
        for j in range(6):
            tri((hi,side[j-1],side[j]),fav if g.random()>.135 else g.choice(clr))
            tri((lo,side[j],side[j-1]),fav if g.random()>.19 else g.choice(clr))
        if q[2]<min(top+.135*h,.75*h) and np.linalg.norm(q[:2])>.11*h:
            tube([centre(min(join+.13*h,q[2]-.081*h)),q],[r*.30,r*.086],3)
    name=o.name.rsplit('_',1)[0]+'_Solid4'
    me=bpy.data.meshes.new(name);me.from_pydata(v,[],faces)
    for mat in m.materials:me.materials.append(mat)
    me.polygons.foreach_set('material_index',np.array(ids,'i'));me.polygons.foreach_set('use_smooth',np.ones(len(ids),'?'))
    me.update()
    assert all(x.area>1.e-11 for x in me.loop_triangles),name
    ob=bpy.data.objects.new(name,me);col.objects.link(ob)
    ob['V20_mode']='Workbench only, below 18 px';ob['V20_asset']=name.rsplit('_',1)[0];return ob
def build(source,col):
    return [relief(o,col)for o in source if o.name.endswith('_Solid2')]
