"""V20 | Hanjiang campus. Real-geometry, dual-distance evergreen and flowering shrubs.
build(collection, texture_folder) -> {'shrub': [A,B,C], 'shrub_far': [...], 'azalea': [...], ...}
No operator, scene, mode, selection or active-object dependencies. Sizes in metres.
"""
import math
from math import sin, cos, pi, tau, sqrt
from pathlib import Path
from random import Random
import bpy
from mathutils import Vector as Vec

UP = Vec((0,0,1))
TURN = pi*(3.-sqrt(5.))
# height, lateral size, depth ratio, primary stems, shoot length, mean leaf, blade ratio, habit, warm growth bias
FORMS = {
    'shrub': [
        (.91,1.11,.91,15,.170,.093,.49,'fountain',.025),
        (1.26,.94,.865,16,.155,.112,.36,'upright',.105),
        (.75,1.22,.77,15,.167,.096,.56,'arching',.000)],
    'azalea': [
        (.73,.93,.89,14,.134,.070,.51,'flower',.024),
        (.88,1.03,.82,14,.135,.077,.475,'flower',.036),
        (.67,.86,.90,15,.120,.063,.47,'flower',.010)],
    'hedge': [
        (.72,1.06,.637,17,.119,.077,.605,'hedge',.092),
        (.82,1.15,.683,17,.120,.082,.545,'hedge',.055)]}
SEEDS = {'shrub':12081,'azalea':21351,'hedge':1933}
LABELS = {'shrub':'Evergreen','azalea':'Azalea','hedge':'Hedge'}

def axis(a):
    return Vec((cos(a),sin(a),0))

def basis(d):
    side = d.cross(UP)
    if side.length_squared < .001:
        side = d.orthogonal()
    side.normalize()
    return side, side.cross(d).normalized()

def clamp(x):
    return max(0., min(1., x))

def uv(i,x,y):
    # 4x4 cells with a 12 texel guard band on each side
    return ((256*(i%4)+12+232*x)/1024, (256*(3-i//4)+12+232*y)/1024)

def _gl_settings():
    key='glTF Material Output'
    ng=bpy.data.node_groups.get(key)
    if ng is None:
        try:
            from io_scene_gltf2.blender.com.material_helpers import create_settings_group
            ng=create_settings_group(key)
        except ImportError:
            ng=bpy.data.node_groups.new(key,'ShaderNodeTree')
            ng.interface.new_socket(name='Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
    return ng

def _materials(directory):
    colors=[(.044,.098,.032),(.137,.233,.048),(.85,.123,.179),(.94,.692,.619),(.88,.094,.065)]
    names=['Deep','Growth','Rose','Blush','Coral']
    tex=[]
    for filename in ('Shrub_BC.jpg','Shrub_N.png','Shrub_ORM.png'):
        path=Path(directory).resolve()/filename
        im=bpy.data.images.load(str(path),check_existing=True)
        im.colorspace_settings.name='sRGB' if 'BC' in filename else 'Non-Color'
        tex.append(im)
    result=[]
    for i, label in enumerate(names):
        key='V20_Shrub_'+label
        mat=bpy.data.materials.get(key)
        if mat is not None and mat.get('Hanjiang')=='Garden20':
            result.append(mat)
            continue
        mat=bpy.data.materials.new(key)
        mat['Hanjiang']='Garden20'
        mat['VC_Wind']='R global bend | G flex | B flutter | A phase; not an albedo tint'
        mat.use_nodes=True
        mat.use_backface_culling=False
        mat.diffuse_color=(*colors[i],1.)
        nt=mat.node_tree
        n,e=nt.nodes,nt.links.new
        n.clear()
        def add(t,x,y):
            node=n.new(t)
            node.location=(x,y)
            return node
        bc,normal,orm=[add('ShaderNodeTexImage',-830,y) for y in (405,-257,76)]
        for nd,im in zip((bc,normal,orm),tex):
            nd.image=im
            nd.label=im.name
        sep=add('ShaderNodeSeparateColor',-497,55)
        nm=add('ShaderNodeNormalMap',-507,-278)
        nm.inputs['Strength'].default_value=.67
        occ=add('ShaderNodeGroup',-238,380)
        occ.node_tree=_gl_settings()
        e(orm.outputs[0],sep.inputs[0])
        if occ.inputs.get('Occlusion'):
            e(sep.outputs[0],occ.inputs['Occlusion'])
        e(normal.outputs[0],nm.inputs['Color'])
        bs=add('ShaderNodeBsdfPrincipled',-222,117)
        if bs.inputs.get('Specular IOR Level'):
            bs.inputs['Specular IOR Level'].default_value=.31
        e(bc.outputs[0],bs.inputs['Base Color'])
        e(nm.outputs[0],bs.inputs['Normal'])
        e(sep.outputs[1],bs.inputs['Roughness'])
        e(sep.outputs[2],bs.inputs['Metallic'])
        # Small, diffuse two-sided transmission for thin leaves. Opaque coverage, no glass or alpha passes.
        trans=add('ShaderNodeBsdfTranslucent',-175,625)
        e(bc.outputs[0],trans.inputs['Color'])
        e(nm.outputs[0],trans.inputs['Normal'])
        mix=add('ShaderNodeMixShader',185,270)
        mix.inputs[0].default_value=(.093,.16,.22,.23,.22)[i]
        e(bs.outputs[0],mix.inputs[1])
        e(trans.outputs[0],mix.inputs[2])
        out=add('ShaderNodeOutputMaterial',420,270)
        e(mix.outputs[0],out.inputs['Surface'])
        result.append(mat)
    return result

class Plant:
    """A single stochastic scaffold generates both visual distances before any geometry is emitted."""
    def __init__(self,key,index):
        self.key,self.index=key,index
        self.form=FORMS[key][index]
        self.seed=SEEDS[key]+index*331
        self.wood,self.foliage,self.bloom=[],[],[]
        self.grow()

    def grow(self):
        h,w,d,num,shoot,L,Q,habit,warm=self.form
        rng=Random(self.seed)
        rnd=rng.uniform
        is_flower=habit=='flower'
        clipped=habit=='hedge'
        upright=habit=='upright'
        phase=rnd(.0,tau)
        # Positions are an irregular, low-discrepancy disk, not a sphere packed with foliage.
        for j in range(num):
            a=phase+j*TURN+rnd(-.24,.24)
            rho=sqrt((j+rnd(.12,.72))/num)
            ray=axis(a)
            fl=axis(a+pi/2)
            if clipped:
                px=(((j*7)%num)+rnd(.18,.82))/num-.5
                py=(j+rnd(.0,.97))/num-.5
                ext=Vec((px*(w-.18),py*(w*d-.14),0.))
                ht=h*rnd(.87,.98)
            else:
                ext=Vec((ray.x,ray.y*d,0))*rho*(w*.5-.92*shoot)*rnd(.90,1.19)
                factor={'flower':.34,'fountain':.38,'upright':.24,'arching':.47}[habit]
                ht=h*(.99-factor*rho**2)*rnd(.92,1.06)
                ht*=1+.046*sin(3*a+phase)+.022*sin(5*a-phase*.46)
            ht=max(ht-.62*L,.22)
            foot=ext*(rnd(.68,.82) if clipped else rnd(.059,.13))
            foot.z=0.
            wave=rnd(.01,.035)*(-1 if j%2 else 1)
            bend=rnd(.12,.42)
            tvals=[0,.235,.46,.663,.847,1.]
            spine=[foot]
            for t in tvals[1:]:
                x=foot.lerp(ext,t+bend*t*(1-t)) + fl*(wave*sin(t*pi*1.53)+rnd(-.008,.008))
                x.z=ht*(t+.115*t*(1-t))
                spine.append(x)
            wind=rnd(0,1)
            radius=rnd(.006,.010)*(1.19 if upright else .92)
            self.wood.append((spine,[radius*s for s in (1.,.852,.671,.46,.283,.112)],wind))
            az=rnd(.0,tau)
            # Pairs of alternate, light-seeking laterals along each stem.
            for m in range(6):
                tip=(m==5)
                t=(m+.4)/6
                if tip:
                    p,q=spine[-2:]
                    offset=spine[-1]-spine[-2]
                else:
                    t0=rnd(.68,.99) if m==0 else rnd(.16,.96)
                    p=spine[m].lerp(spine[m+1],t0)
                    ang=az+TURN*m+rnd(-.36,.36)
                    preferred=axis(ang)
                    to_light=ray*(rho*(.54 if m<4 else .38))
                    side=(preferred+to_light).normalized()
                    z=rnd(.14,.90)+.28*t
                    if habit=='arching':
                        z-=.31
                    if upright:
                        z+=.43
                    if clipped:
                        z=min(z,.38)
                    direction=(side+UP*z).normalized()
                    length=shoot*rnd(.78,1.30)*(1.23-.32*t)
                    q=p+direction*length
                    if q.z<.060:
                        q.z=.060
                    if clipped:
                        q.x=max(-w*.452,min(w*.452,q.x))
                        q.y=max(-w*d*.433,min(w*d*.433,q.y))
                        q.z=min(h-.052,q.z)
                    if (q-p).length<.025:
                        q=p+side*.033+UP*.015
                    self.wood.append(([p,q],[radius*(.43-.19*t),.0008],wind))
                    offset=q-p
                # Cluster position is tied to the stem, not sampled independently in a volume.
                heading=offset.normalized()
                left,norm=basis(heading)
                start_angle=rnd(0,tau)
                count=rng.randint(8,10) if is_flower else rng.randint(9,11)
                if is_flower:
                    far_ids={1,count//2,count-1}
                else:
                    far_ids={1,count//3,2*count//3,count-1}
                    if not clipped and (j+m)%2==0:
                        far_ids.add(count-3)
                for k in range(count):
                    u=(k+rnd(.4,.94))/count
                    z=.09+.89*(u**(.74 if is_flower else .88))
                    base=p+offset*z
                    phi=start_angle+TURN*k+rnd(-.29,.29)
                    lateral=left*cos(phi)+norm*sin(phi)
                    out=(heading*(.24+.60*u)+lateral*rnd(.76,1.14)+UP*rnd(-.11,.32))
                    out.z=out.z*.67+.07
                    out.normalize()
                    length=L*rnd(.77,1.17)*(1.12-.19*u)*(1.112 if is_flower else 1)
                    if base.z+length*1.55*out.z<.023:
                        out.z=max(-.12,(.023-base.z)/(1.55*length))
                        out.normalize()
                    width=Q*rnd(.82,1.19)*length*(1.060 if is_flower else 1)
                    if clipped:
                        length*=.943
                    harvest=rng.random()+warm+.195*(base.z/h-.48)+.09*(u-.52)
                    if harvest>.785:
                        slot=1
                        tile=rng.choice((4,4,5,5,6,7))
                    elif harvest<.265:
                        slot=0
                        tile=rng.choice((8,9,10,11))
                    else:
                        slot=0
                        tile=rng.choice((0,1,1,2,3))
                    roll=rnd(-.68,.68)
                    arch=rnd(.048,.149)
                    twist=rnd(-.142,.142)
                    rim=k>=count-(1 if is_flower else 2)
                    self.foliage.append((base,out,length,width,roll,arch,twist,wind,tile,slot,rim,k in far_ids))
                if is_flower and (tip or (m>0 and rng.random()<.335)):
                    line=(heading*.67+ray*.32+UP*rnd(.14,.67)).normalized()
                    self.bloom.append((q,line,rnd(.027,.041),rnd(-.57,.57),wind))
        self.bloom=self.bloom[:39]

class Mesh:
    def __init__(self,plant,far=False):
        self.plant,self.far,self.h=plant,far,plant.form[0]
        self.v,self.w,self.f,self.uv,self.mi=[],[],[],[],[]
        for args in plant.wood:
            self.branch(*args)
        for args in plant.foliage:
            if not far or args[-1]:
                self.leaf(*args[:-1])
        for args in plant.bloom:
            self.flower(*args)

    def vert(self,p,phase,flutter=0):
        idx=len(self.v)
        self.v.append(tuple(p))
        z=clamp((p.z-.027)/self.h)
        self.w.append((.72*z**1.55,clamp(.83*z),clamp(flutter),phase))
        return idx

    def face(self,slot,ids,tile,uvs):
        self.mi.append(slot)
        self.f.append(tuple(ids))
        self.uv.extend(uv(tile,*xy) for xy in uvs)

    def branch(self,spine,radii,phase):
        # LOD0: shared rings with transported frame. LOD1: tapered stem strips at the same nodes.
        strips=self.far
        num=2 if strips else (4 if len(spine)>2 else 3)
        up=(spine[1]-spine[0]).normalized()
        side=up.orthogonal().normalized()
        old=[]
        for j,(p,rad) in enumerate(zip(spine,radii)):
            d=(spine[min(j+1,len(spine)-1)]-spine[max(0,j-1)]).normalized()
            side=(side-d*side.dot(d)).normalized()
            cross=d.cross(side)
            ring=[]
            for k in range(num):
                t=tau*k/num
                rim=(side*cos(t)+cross*sin(t))*(rad*(1.33 if strips else 1.0))
                if p.z==0:
                    rim.z=0
                ring.append(self.vert(p+rim,phase))
            if old:
                for k in range(1 if strips else num):
                    l=(k+1)%num
                    a,b=k/num,(k+1)/num
                    q,r=(j-1)/(len(spine)-1),j/(len(spine)-1)
                    self.face(0,(old[k],old[l],ring[l],ring[k]),15,((a,q),(b,q),(b,r),(a,r)))
            old=ring

    def leaf(self,base,d,length,width,roll,arch,twist,phase,tile,slot,rim):
        side,n=basis(d)
        side=side*cos(roll)+n*sin(roll)
        n=side.cross(d)
        if self.far:
            length*=1.50
            width*=1.95 if self.plant.key=='azalea' else 1.71
        def point(t,x):
            p=base+d*(length*t)+side*(width*.5*x)
            p+=n*(length*arch*4*t*(1.-t)+width*(.112*abs(x)+twist*x*(t-.45)))
            return self.vert(p,phase,.96*t)
        b=point(0.,0)
        tip=point(1.,0)
        if self.far:
            for sign in (1,-1):
                mid=point(.52,sign)
                ids=[b,mid,tip]
                xy=[(.5,0),(.5+.5*sign,.52),(.5,1)]
                if sign<0:
                    ids.reverse()
                    xy.reverse()
                self.face(slot,ids,tile,xy)
            return
        # 4 triangles in the volume, 6 for softer leaf tips on the outside of each shoot.
        for sign in (1,-1):
            shape=((.246,.731),(.51,.998),(.793,.733)) if rim else ((.30,.92),(.68,.92))
            vi=[b]+[point(t,w*sign) for t,w in shape]+[tip]
            uvp=[(.5,0)]+[(.5+.5*w*sign,t) for t,w in shape]+[(.5,1)]
            for index in range(1,len(vi)-1):
                order=(0,index,index+1)
                inds=order if sign==1 else order[::-1]
                self.face(slot,[vi[j] for j in inds],tile,[uvp[j] for j in inds])

    def flower(self,p,d,r,turn,phase):
        # Five lobes with a joined throat, a shallow waved lip, and a small group of stamens.
        side,n=basis(d)
        side=-side
        s=side*cos(turn)+n*sin(turn)
        up=d.cross(s)
        tile=12+self.plant.index
        if self.far:
            r*=1.18
        center=self.vert(p,phase)
        k=10 if self.far else 25
        outer,inner=[],[]
        for j in range(k):
            a=pi/2+tau*j/k+(.0 if self.far else pi/5)
            ray=s*cos(a)+up*sin(a)
            bump=cos(5*(a-pi/2))
            rad=(.877+.115*bump-.049*cos(10*(a-pi/2)))*(1-.058*sin(a*3+turn))
            outer.append((self.vert(p+(ray*rad+d*(.91+.064*bump-.108*sin(3*a+turn)))*r,phase,.66),
                (.5+.5*rad*cos(a),.5+.5*rad*sin(a))))
            if not self.far and j%5==0:
                inner.append((self.vert(p+(ray*.384+d*.646)*r,phase,.29),
                    (.5+.192*cos(a),.5+.192*sin(a))))
        core=(center,(.5,.5))
        def tri(a,b,c):
            self.face(2,(a[0],b[0],c[0]),tile,(a[1],b[1],c[1]))
        if self.far:
            for j in range(k):
                tri(core,outer[j],outer[(j+1)%k])
            return
        for j in range(5):
            a,b=inner[j],inner[(j+1)%5]
            u,v,w,x,y,z=(outer[(5*j+l)%25] for l in range(6))
            tri(core,a,b)
            tri(a,u,v)
            tri(a,v,w)
            tri(a,w,b)
            tri(b,w,x)
            tri(b,x,y)
            tri(b,y,z)
            t=j*tau/5
            ray=s*cos(t)+up*sin(t)
            tip=p+(ray*.26+d*(1.04+.072*sin(t))+up*.064)*r
            # Tiny non-crossed stamens share the atlas' golden centre.
            off=(s*sin(t)-up*cos(t))*r*.027
            lo=self.vert(tip+off,phase,.35)
            hi=self.vert(tip-off,phase,.35)
            self.face(2,(center,lo,hi),tile,((.5,.48),(.522,.518),(.478,.518)))

    def commit(self,col,mats,bounds=None):
        plant=self.plant
        label='Shrub_%s_%s_LOD%d'%(LABELS[plant.key],chr(65+plant.index),int(self.far))
        if bounds is not None:
            # Correct silhouette drift without shifting the root. Scale each signed half about zero.
            dim=self.bounds()
            factors=[tuple(b/a if abs(a)>1e-7 else 1 for a,b in zip(av,bv)) for av,bv in zip(dim,bounds)]
            self.v=[tuple(x*factors[i][int(x>0)] for i,x in enumerate(p)) for p in self.v]
        me=bpy.data.meshes.new(label)
        me.from_pydata(self.v,[],self.f)
        me.update()
        for mat in mats[:2]:
            me.materials.append(mat)
        if plant.bloom:
            me.materials.append(mats[plant.index+2])
        me.polygons.foreach_set('material_index',self.mi)
        me.polygons.foreach_set('use_smooth',[True]*len(self.mi))
        uvmap=me.uv_layers.new(name='UVMap')
        uvmap.uv.foreach_set('vector',[v for xy in self.uv for v in xy])
        wind=me.color_attributes.new(name='VC_Wind',type='FLOAT_COLOR',domain='POINT')
        wind.data.foreach_set('color',[v for c in self.w for v in c])
        me.update()
        ob=bpy.data.objects.new(label,me)
        col.objects.link(ob)
        ob['V20_seed']=plant.seed
        ob['V20_group']=plant.key
        ob['V20_LOD']=int(self.far)
        ob['V20_blossoms']=len(plant.bloom)
        ob['V20_leaves']=sum(1 for row in plant.foliage if not self.far or row[-1])
        ob['V20_unit']='m'
        return ob

    def bounds(self):
        return [(min(g),max(g)) for g in zip(*self.v)]

def build(collection,texture_folder):
    """Create eight pairs with root pivots at local (0,0,0); instance via object.data or GN."""
    mats=_materials(texture_folder)
    result={}
    for key,forms in FORMS.items():
        near,far=[],[]
        for i in range(len(forms)):
            p=Plant(key,i)
            m=Mesh(p)
            near.append(m.commit(collection,mats))
            far.append(Mesh(p,True).commit(collection,mats,m.bounds()))
        result[key]=near
        result[key+'_far']=far
    return result
