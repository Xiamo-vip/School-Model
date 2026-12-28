"""Workbench macro rig. This is not a game LOD.
A few shared twig-and-corolla meshes are recursively instanced on LOD0 shoot anchors.
For optional extreme close natural shots this is also available in Blender's offline render.
No alpha in Workbench; no high-density mesh per tree; no camera-aligned leaf plates.
Keep this preview stream out of engines: use the Masked two-material meshes for gameplay.
"""
import math,random,json,bpy
from pathlib import Path
import numpy as np
from mathutils import Vector,Matrix
from math import pi,tau,sin,cos
import arboretum as a
from arboretum import Z,X,Y,O,unit,side,spin,az,PHI
from campus_nodes import Graph
D=bpy.data
def stylings(s):
    d={k:k for k in s.palette}
    if s.species=='Maple':d[11]=23
    if s.species=='Ginkgo':d[3]=24
    if s.species=='Bauhinia':d[10]=25
    if s.species=='Osmanthus':d[2]=26
    if s.species=='Crape':d[8]=27
    if s.species=='Flame':d[6]=28
    if s.species=='WhiteMagnolia':d[9]=29
    if s.species=='Podocarpus':d[7]=d[12]=30
    if s.species=='DawnRedwood':d[7]=d[12]=31
    return d
# A small global swatch set, never duplicated per species. Colours below are sRGB.
colors=[(98,79,50),(70,114,50),(100,146,56),(139,173,79),(49,91,63),(68,127,82),
        (166,170,59),(232,196,74),(208,113,131),(242,158,172),(255,195,206),(255,214,213),
        (251,231,220),(255,248,221),(249,169,66),(156,99,197),(176,150,224),(210,185,234),
        (165,72,44),(202,96,60),(218,74,128),(223,96,52),(58,100,74),(95,132,72)]
def swatch(i):
    n=f'V20 | Bud II • {i:02d}'
    m=D.materials.get(n)
    if m:return m
    m=D.materials.new(n);m.diffuse_color=a.lin(tuple(min(255,round(c*1.10+7))for c in colors[i]))
    m.use_nodes=True;p=next(n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value=m.diffuse_color;p.inputs['Roughness'].default_value=.67
    m.use_backface_culling=False
    # Botanical tissue is two-sided; shade the base of each blade and the throat of each flower independently.
    nt=m.node_tree;ln=nt.links.new
    def new(ty,x,y):
        n=nt.nodes.new('ShaderNode'+ty);n.location=(x,y);return n
    color=m.diffuse_color[:]
    # Lower the value of greens; petal reflectance remains high, with red pigment toward the centre.
    flower=i in (7,8,9,10,11,12,13,14,15,16,17,19,20,21)
    c=tuple(q*(.91 if flower else .70) for q in color[:3])+(1.,)
    shadow=tuple(c[j]*((.795,.46,.50) if flower else (.53,.64,.47))[j] for j in range(3))+(1.,)
    attr=new('Attribute',-1168,531);attr.attribute_name='BudLight'
    tint=new('MixRGB',-876,435);tint.inputs[1].default_value=shadow;tint.inputs[2].default_value=c
    ln(attr.outputs['Fac'],tint.inputs[0])
    ob=new('ObjectInfo',-861,79)
    contrast=new('Math',-621,37);contrast.operation='MULTIPLY_ADD'
    contrast.inputs[1].default_value=.30;contrast.inputs[2].default_value=.79
    ln(ob.outputs['Random'],contrast.inputs[0])
    mul=new('MixRGB',-385,430);mul.blend_type='MULTIPLY';mul.inputs[0].default_value=1.
    ln(tint.outputs[0],mul.inputs[1]);ln(contrast.outputs[0],mul.inputs[2])
    p.location=(147,453);p.inputs['Specular IOR Level'].default_value=.21
    import tissue
    detail=tissue.feed(nt,mul.outputs[0],flower,p) if i else mul.outputs[0]
    ln(detail,p.inputs['Base Color'])
    tr=new('BsdfTranslucent',158,-381);ln(detail,tr.inputs[0])
    mix=new('MixShader',552,345);mix.inputs[0].default_value=(.345 if flower else .25) if i else .033
    ln(p.outputs[0],mix.inputs[1]);ln(tr.outputs[0],mix.inputs[2])
    out=next(x for x in nt.nodes if x.type=='OUTPUT_MATERIAL');out.location=(780,335);ln(mix.outputs[0],out.inputs[0])
    return m
class Bouquet:
    def __init__(self,idx,style):
        self.q=idx;self.style=style;self.rng=random.Random(32312+idx*8307+style*641)
        self.v=[];self.n=[];self.f=[];self.mi=[];self.bl=[];self.hab=[];self.map=None
        self.needles=idx in (7,12,30,31)
        self.fern=idx in (6,10,28)
        self.willow=idx in (4,5)
        self.floral=idx in (8,9,10,11,13,25,26,27,28,29)
        self.geom()
    def vert(self,p,n,lit=.65):
        self.bl.append(lit)
        if self.map is None:uv=(.268,.43)
        else:
            foot,across,along=self.map;v=p-foot
            uv=(max(.009,min(.991,.5+v.dot(across))),max(.008,min(.992,v.dot(along))))
        self.hab.append(uv)
        i=len(self.v);self.v.append(tuple(p));self.n.append(tuple(unit(n)));return i
    def face(self,pts,m):self.f.append(pts);self.mi.append(m)
    def stem(self,pts,r0,r1=.0018):
        self.map=None
        n=unit(pts[1]-pts[0]);u=side(n)
        prev=None
        for j,p in enumerate(pts):
            t=unit(pts[min(len(pts)-1,j+1)]-pts[max(0,j-1)])
            u=unit(u-t*u.dot(t));v=t.cross(u)
            r=r0+(r1-r0)*j/(len(pts)-1)
            ids=[]
            for i in range(3):
                d=u*cos(i*tau/3)+v*sin(i*tau/3)
                ids.append(self.vert(p+r*d,d))
            if prev:
                for k in range(3):
                    o=(k+1)%3;self.face((prev[k],prev[o],ids[o],ids[k]),0)
            prev=ids
    def leaf(self,p,d,w,l,m):
        g=self.rng;idx=self.q
        e=spin(side(d),d,g.uniform(-1.15,1.15));n=unit(e.cross(d))
        if n.y<-.14:n=-n;e=-e
        self.map=(p,e*(.95/w),d*(.98/l))
        angle=g.uniform(-.07,.08)*l
        u=d*l
        c=p+u*.44+n*l*.048
        if idx==23:
            base=self.vert(p,n);fan=[base]
            for i in range(-5,6):
                r=.41 if i%2 else .69
                v=spin(d,n,i*.405)
                fan.append(self.vert(p+u*.284+v*l*r+n*(angle+.023*l*abs(i)),n+v*.13))
            mid=self.vert(p+u*.284,n)
            for b,c0 in zip(fan,fan[1:]+[base]):self.face((mid,b,c0),m)
            return
        if idx==24:
            b=self.vert(p,n);prev=None
            for t in range(-3,4):
                j=t*.292
                v=p+u*.245+(d*cos(j)+e*sin(j))*l*(.645 if t==0 else .76)+n*(angle+.011*l*t*t)
                q=self.vert(v,n-e*.16*t)
                if prev is not None:self.face((b,prev,q),m)
                prev=q
            return
        if self.needles or self.fern or self.willow:
            v0=self.vert(p,n);v1=self.vert(c-e*w*.46,n-e*.37)
            v2=self.vert(p+u+n*angle,n+d*.25);v3=self.vert(c+e*w*.53,n+e*.33)
            self.face((v0,v3,v2,v1),m);return
        tip=p+u+n*(angle-.056*l)+e*g.uniform(-.071,.071)*l
        br=self.vert(p,n-d*.19,.05)
        l0=self.vert(p+u*.32-e*w*.43,n-e*.43);l1=self.vert(p+u*.67-e*w*.43,n-e*.38+d*.24)
        r0=self.vert(p+u*.34+e*w*.49,n+e*.39);r1=self.vert(p+u*.69+e*w*.37,n+e*.32+d*.16)
        ap=self.vert(tip,n+d*.32,1.)
        c0=self.vert(c,n,.95)
        for f in ((br,r0,c0),(r0,r1,c0),(r1,ap,c0),(ap,l1,c0),(l1,l0,c0),(l0,br,c0)):
            self.face(f,m)
    def blossom(self,p,n,r):
        g=self.rng;idx=self.q;u=spin(side(n),n,g.random()*tau);q=n.cross(u)
        ids={8:(9,9,10,10,11),9:(11,12,13,12),10:(15,16,17),11:(19,21),13:(7,14,7),25:(20,8,9),26:(13,14),27:(20,8,15),28:(19,21,21),29:(12,13,13)}[idx]
        self.map=None;z=g.choice(ids);centre=self.vert(p,n,.04);lips=[]
        # Staggered, cupped corollas. Double pink cherry spurs share a second, more erect whorl.
        count=6 if idx==29 else 5
        double=idx==8 and (self.style==1 or (self.style==2 and g.random()<.79))
        for j in range(count+(4 if double else 0)):
            inside=j>=count
            k=j*tau/(4 if inside else count)+(.57 if inside else 0.)+g.uniform(-.119,.119)
            base=cos(k)*u+sin(k)*q;w=n.cross(base)
            d=r*g.uniform(.865,1.15)*(.624 if inside else 1.)
            self.map=(p,w*(.921/d),base*(.992/d))
            curl=g.uniform(.33,.66) if idx!=29 else g.uniform(.7,1.18)
            if inside:curl+=.56
            side0=base*d*.603+n*(curl*.42*d);half=w*d*g.uniform(.393,.536)
            a0=self.vert(p+side0-half,n-w*.26-base*.19,.52)
            a1=self.vert(p+side0+half,n+w*.24-base*.22,.57)
            cap=p+base*d*.952+n*(curl*d)
            b=self.vert(cap-half*.643,n-w*.29-base*.44,.91)
            x=self.vert(cap+half*.671,n+w*.25-base*.44,.95)
            c=self.vert(cap-base*(.095 if idx in (8,9) else .039)*d,n-base*.388,1.)
            a=z if g.random()<.72 else g.choice(ids)
            if idx in (8,9,25,29) and not inside:
                m=self.vert(p+base*(.46*d)+n*(.213*curl*d),n-base*.21,.47)
                self.face((centre,a0,m),a);self.face((centre,m,a1),a)
                self.face((m,a0,b,c),a);self.face((m,c,x,a1),a)
            else:
                self.face((centre,a0,a1),a)
                self.face((a0,b,c,a1),a);self.face((a1,c,x),a)
            if not inside:
                self.map=None
                lips.append(self.vert(p+base*(r*.162)+n*r*(.355 if double else .256),n+base*.34,.92))
        heart=14 if idx not in (13,26) else 18
        for b,c in zip(lips,lips[1:]+lips[:1]):self.face((centre,c,b),heart)
        self.face(tuple(lips),heart)
        self.map=None
    def geom(self):
        g=self.rng;U=g.uniform;idx=self.q
        seed=U(0,tau)
        tone=[1,2,2,3] if idx in (0,1,4,5,6,9) else [4,5,1,2]
        if idx in (3,24):tone=[3,6,7,6]
        if idx in (11,23):tone=[18,19,18,19]
        if self.needles:tone=[22,4,23,5]
        length=U(.84,.96)
        k=7 if self.needles or self.fern else 6
        def arc(f):return Vector((.043*sin(pi*f)*cos(seed),.078*sin(pi*f)*sin(seed),f*length))
        main=[arc(i/k)for i in range(k+1)]
        self.stem(main,.0082,.0026)
        for i in range(k):
            start=main[i].lerp(main[i+1],U(.69,.964))
            t=i/(k-1)
            az0=seed+i*PHI+U(-.48,.48)
            u=az(az0);d=unit(u*U(.64,1.08)+Z*U(.34,.92))
            L=U(.23,.39)*(1.08-.57*t)
            elbow=start+d*L*.46-Z*.038
            end=start+d*L
            self.stem([start,elbow,end],.0042,.0018)
            n=unit(d.cross(u));ac=unit(d.cross(n))
            # Phyllotaxy along alternate lateral shoots.
            nb=9 if self.fern or self.needles else (6 if self.floral else 9)
            for j in range(nb):
                f=(j+U(.49,.98))/nb
                p=start.lerp(elbow,f*2) if f<.5 else elbow.lerp(end,2*f-1)
                sgn=1 if j%2==0 else -1
                dv=unit(n*sgn+ac*U(-.51,.52)+d*U(.07,1.)) if j<nb-1 else d
                leaf=U(.091,.152)
                if self.fern:leaf*=.666
                if self.willow:leaf*=1.17
                ratio=.18 if self.needles else .204 if self.willow else .267 if self.fern else U(.40,.62)
                if idx in (23,24,25):ratio=.833
                if not self.floral or g.random()<(.46 if idx in (8,9) else .83):
                    self.leaf(p,dv,leaf*ratio,leaf,g.choice(tone))
                if self.needles or self.fern:
                    self.leaf(p,unit(-sgn*n+ac*U(-.49,.48)+d*U(.19,1.)),leaf*ratio*.84,leaf*.94,g.choice(tone))
                if self.floral and (j>=nb-3 or (idx in (8,9) and g.random()<.52)):
                    normal=unit(dv+az(az0+U(-1.22,1.22))*.61+Z*U(-.72,.52))
                    base=p+normal*U(.022,.044)
                    self.stem([p,base],.0019,.0014)
                    r=U(.029,.046)
                    if idx==26:r*=.43
                    if idx==29:r*=1.35
                    self.blossom(base,normal,r)
                    if idx in (8,9) and j%3==1:
                        self.blossom(p,unit(ac*.84-dv+Z*.41),r*.93)
    def make(self,col):
        key=f'MacroSprig_{self.q:02d}_{self.style}'
        me=D.meshes.new(key);me.from_pydata(self.v,[],self.f)
        ix,mi=np.unique(np.asarray(self.mi,'i'),return_inverse=True)
        for m in ix:me.materials.append(swatch(m))
        me.polygons.foreach_set('material_index',mi.astype('i').ravel())
        me.attributes.new('BudLight','FLOAT','POINT').data.foreach_set('value',np.array(self.bl,'f'))
        me.polygons.foreach_set('use_smooth',np.ones(len(self.f),bool))
        uv=me.uv_layers.new(name='UVMap')
        ix=np.empty(len(me.loops),'i');me.loops.foreach_get('vertex_index',ix)
        uv.uv.foreach_set('vector',np.asarray(self.hab,'f')[ix].ravel())
        me.update();me.normals_split_custom_set_from_vertices(self.n)
        obj=D.objects.new(key,me);col.objects.link(obj)
        obj['V20_mode']='Detail sprite-free · viewport / native close'
        return obj

def setup(keyset,col):
    """One compact instance bank per combination of shoot types."""
    src=[]
    for k in keyset:
        for j in range(3):
            key=f'MacroSprig_{k:02d}_{j}'
            o=col.objects.get(key) or Bouquet(k,j).make(col)
            src.append(o)
    G=Graph('V20 · 04 实体花序｜'+'.'.join(map(str,keyset)),[('Geometry','g')],[('Geometry','g')])
    vals=[G.obj(-1068+(j%3)*249,292-(j//3)*356,o,'局部枝组')['Geometry'] for j,o in enumerate(src)]
    bank=G.sources(139,-521,vals)
    tips=G.attr(-1151,731,'buds','BOOLEAN')
    separate=G.n('GeometryNodeSeparateGeometry',-723,733,'分开木质枝与芽点');separate.domain='POINT'
    G.put(G.inp.outputs[0],separate.inputs[0]);G.put(tips,separate.inputs['Selection'])
    rot=G.attr(-306,514,'orientation');scale=G.attr(-305,297,'caliber');idx=G.attr(-304,774,'sprig','INT')
    branch=G.n('GeometryNodeInstanceOnPoints',481,546,'叶序和品种')
    branch.inputs['Pick Instance'].default_value=True
    for k,p in [('Points',separate.outputs['Selection']),('Rotation',rot),('Scale',scale),('Instance',bank),('Instance Index',idx)]:G.put(p,branch.inputs[k])
    join=G.n('GeometryNodeJoinGeometry',917,690,'保留嵌套实例')
    G.put(separate.outputs['Inverted'],join.inputs[0]);G.put(branch.outputs[0],join.inputs[0])
    G.out.location=(1237,682);G.put(join.outputs[0],G.out.inputs[0])
    return G
def sprig_index(spec,q,keys,mapping):
    style=mapping[q.tile];variant=q.seed%3
    if style==8:
        if spec.species=='Kanzan' and variant==0 and q.seed%5:variant=1+q.seed%2
        elif spec.species!='Kanzan' and q.seed%6:variant=0
    return keys.index(style)*3+variant
class Bare(a.Surface):
    def physical(self):
        self.bare=True
def tree_rig(spec,base,col,twigs,tex,groups):
    # Recover exact local coordinates, preserving alignment of the trunk with the two-section game mesh.
    tree=a.Habit(spec)
    atlas=json.loads((tex/(a.atlas_name(spec)+'.json')).read_bytes())
    ref=a.Surface(tree,0,atlas)
    v=np.asarray(ref.v)
    sub=Bare(tree,0,atlas,True)
    max_width=max(np.ptp(v,axis=0)[:2])
    xy=spec.crown_width/max_width;z=spec.height/v[:,2].max()
    factor=np.array([xy,xy,z],dtype='f')
    mapping=stylings(spec);keys=tuple(sorted(set(mapping.values())))
    if keys not in groups:groups[keys]=setup(keys,twigs)
    wood=np.asarray(sub.v,dtype='f')*factor;wood[:,2]=np.maximum(wood[:,2],0.)
    n=len(wood);count=n+len(tree.sprays)
    normals=np.asarray(sub.n,dtype='f')/factor;normals/=np.maximum(.001,np.linalg.norm(normals,axis=1,keepdims=True))
    vec=np.zeros((count,3),dtype='f');vec[:n]=wood
    rot=np.zeros((count,3),dtype='f');sc=np.ones((count,3),dtype='f')
    ids=np.zeros(count,dtype='i');buds=np.zeros(count,dtype=bool);buds[n:]=True
    for j,q in enumerate(tree.sprays,n):
        p,axis=sub.pin(q)
        vec[j]=p[:];vec[j]*=factor
        delta=Vector((q.base+q.d*q.length-p))*Vector(factor)
        norm=unit(delta);side0=unit(q.width-norm*q.width.dot(norm))
        side1=unit(norm.cross(side0))
        rot[j]=Matrix([side0,side1,norm]).transposed().to_euler()[:]
        w=q.length*xy
        width=w*max(.45,q.ratio)
        if spec.form=='pendulous':width=w*(.40 if spec.species=='Willow' else .63)
        sc[j]=[width,width,delta.length]
        ids[j]=sprig_index(spec,q,keys,mapping)
    key=spec.name.replace('Tree_','Botany_')+'_Close'
    me=D.meshes.new(key);me.from_pydata(vec.tolist(),[],sub.f)
    me.materials.append(base.data.materials[0])
    me.polygons.foreach_set('use_smooth',np.ones(len(sub.f),bool))
    uv=me.uv_layers.new(name='UVMap');uv.uv.foreach_set('vector',np.array(sub.uv,'f').reshape(-1))
    for name,ty,prop,val in [('orientation','FLOAT_VECTOR','vector',rot),('caliber','FLOAT_VECTOR','vector',sc),('sprig','INT','value',ids),('buds','BOOLEAN','value',buds)]:
        me.attributes.new(name,ty,'POINT').data.foreach_set(prop,val.reshape(-1))
    me.update()
    me.normals_split_custom_set_from_vertices(normals.tolist()+[(0.,0.,1.)]*(count-n))
    # The wood shares the exact same vertex prefix as the glTF master before loop splits.
    q0=np.empty((len(base.data.vertices),3),'f')
    base.data.vertices.foreach_get('co',q0.ravel())
    err=float(np.max(np.abs(q0[:n]-wood)));assert err<.0001,(spec.name,err)
    ob=D.objects.new(key,me);col.objects.link(ob)
    groups[keys].bind(ob,{})
    ob['V20_asset']=spec.name;ob['V20_mode']='Micro';ob['shoot_points']=count-n;ob['stem_error_m']=err
    return ob
def build(specs,bases,col,twigs,tex):
    groups={};obs=[]
    for spec in specs:
        ob=tree_rig(spec,bases[spec.name+'_LOD0'],col,twigs,tex,groups);obs.append(ob)
    return obs
