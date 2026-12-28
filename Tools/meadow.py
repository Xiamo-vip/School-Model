"""V20 | Meadow • physical blades, divided pinnae and curved corollas.

Blender 5.3.1, no operator or mode change required. Supply an empty collection
and the folder holding the three Meadow_*.png atlases. All pivots at Z=0;
place prototypes by instance, not by duplicating their mesh datablocks.
Textures: see Meadow_Sources.json (Poly Haven CC0, 28 source channels).
"""
from pathlib import Path
from math import sin, cos, pi, sqrt, tau
from random import Random
import bpy
from mathutils import Vector

Z=Vector((0.,0.,1.))
GA=pi*(3-sqrt(5))


def _vec(a):
    return Vector((cos(a),sin(a),0.))


def _uv(chart,u,t):
    # 8x4 chart layout; isolate all samples from the neighbouring mip gutters.
    return ((chart%8*128 + 9. + 110.*u)/1024.,
            1. - (chart//8*256 + 247. - 238.*t)/1024.)


def _linear(rgb):
    return tuple(((x/255.+.055)/1.055)**2.4 for x in rgb)+(1.,)


def _materials(folder):
    maps={}
    for kind in ('BaseColor','NormalGL','ORM'):
        path=Path(folder)/('Meadow_'+kind+'.png')
        image=bpy.data.images.load(str(path.resolve()),check_existing=True)
        image.colorspace_settings.name='sRGB' if kind=='BaseColor' else 'Non-Color'
        if not image.packed_file:
            image.pack()
        maps[kind]=image
    oc=bpy.data.node_groups.get('glTF Material Output')
    if oc is None:
        oc=bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree')
        oc.interface.new_socket(name='Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
        oc.nodes.new('NodeGroupInput')
    def make(alias,rgb):
        name='MAT_Meadow_V20_'+alias
        known=bpy.data.materials.get(name)
        if known is not None and known.get('Meadow_Atlas')==20:
            return known
        m=bpy.data.materials.new(name)
        if m.node_tree is None:
            m.use_nodes=True
        m['Meadow_Atlas']=20
        m.diffuse_color=_linear(rgb)
        m.use_backface_culling=False
        links=m.node_tree.links
        nodes=m.node_tree.nodes
        p=next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
        p.location=(0,370)
        p.inputs['IOR'].default_value=1.39
        p.inputs['Specular IOR Level'].default_value=.31
        if 'Thin Wall' in p.inputs:
            p.inputs['Thin Wall'].default_value=True
        next(n for n in nodes if n.type=='OUTPUT_MATERIAL').location=(340,360)
        tx={}
        for k,y in zip(('BaseColor','ORM','NormalGL'),(460,100,-260)):
            n=nodes.new('ShaderNodeTexImage')
            n.image=maps[k]
            n.label='Meadow • '+k
            n.location=(-750,y)
            tx[k]=n
        links.new(tx['BaseColor'].outputs[0],p.inputs['Base Color'])
        split=nodes.new('ShaderNodeSeparateColor')
        split.location=(-410,90)
        links.new(tx['ORM'].outputs[0],split.inputs[0])
        links.new(split.outputs[1],p.inputs['Roughness'])
        links.new(split.outputs[2],p.inputs['Metallic'])
        if oc.bl_idname=='ShaderNodeTree':
            o=nodes.new('ShaderNodeGroup')
            o.node_tree=oc
            o.location=(-380,-95)
            if 'Occlusion' in o.inputs:
                links.new(split.outputs[0],o.inputs['Occlusion'])
        normal=nodes.new('ShaderNodeNormalMap')
        normal.location=(-355,-270)
        normal.inputs['Strength'].default_value=.58
        links.new(tx['NormalGL'].outputs[0],normal.inputs['Color'])
        links.new(normal.outputs[0],p.inputs['Normal'])
        # Opaque geometry, thin diffuse back-light in Blender; the glTF core
        # fallback is double-sided PBR, deliberately not glass transmission.
        shade=nodes.new('ShaderNodeBsdfTranslucent')
        shade.location=(5,-540)
        links.new(tx['BaseColor'].outputs[0],shade.inputs['Color'])
        links.new(normal.outputs[0],shade.inputs['Normal'])
        mix=nodes.new('ShaderNodeMixShader')
        mix.inputs[0].default_value={'Turf':.38,'Leaf':.265}.get(alias,.15)
        mix.location=(320,360)
        links.new(p.outputs[0],mix.inputs[1])
        links.new(shade.outputs[0],mix.inputs[2])
        dst=next(n for n in nodes if n.type=='OUTPUT_MATERIAL')
        dst.location=(560,360)
        links.new(mix.outputs[0],dst.inputs['Surface'])
        return m
    return {k:make(k,c) for k,c in {
        'Turf':(105,139,59), 'Leaf':(70,114,53),
        'Ivory':(245,238,215), 'Gold':(241,167,43),
        'Violet':(157,132,205), 'Rose':(221,124,160)}.items()}


class _Patch:
    def __init__(self,seed):
        self.rng=Random(seed)
        self.seed=seed
        self.pos=[]
        self.tex=[]
        self.flex=[]
        self.face=[]
        self.slot=[]

    def vert(self,p,c,u,t,phase,flutter=0.):
        i=len(self.pos)
        self.pos.append(tuple(p))
        self.tex.append(_uv(c,u,t))
        self.flex.append((phase%1.,flutter))
        return i

    def tri(self,a,b,c,petal=False):
        self.face.append((a,b,c))
        self.slot.append(int(petal))

    def strip(self,points,side,widths,chart,phase,flutter=.75,twist=0.,petal=False):
        """A gently twisting blade. Actual edge shape, no transparent rectangle."""
        last=None
        for i,(pt,w) in enumerate(zip(points,widths)):
            t=i/(len(points)-1)
            if w==0:
                row=[self.vert(pt,chart,.5,t,phase,t*flutter)]
            else:
                tang=(points[min(i+1,len(points)-1)]-points[max(i-1,0)]).normalized()
                edge=tang.cross(side.cross(tang)).normalized()
                theta=twist*t
                edge=(cos(theta)*edge+sin(theta)*tang.cross(edge))*w*.5
                row=[self.vert(pt+edge*k,chart,.5+.5*k,t,phase,t*flutter) for k in (-1,1)]
            if last:
                if len(last)==1:
                    self.tri(last[0],row[1],row[0],petal)
                elif len(row)==1:
                    self.tri(last[0],last[1],row[0],petal)
                else:
                    self.tri(last[0],last[1],row[0],petal)
                    self.tri(last[1],row[1],row[0],petal)
            last=row

    def stem(self,points,radius,phase,chart=3,taper=.52):
        """Open three-sided stem. Adjacent joints share rings; only the UV seam splits."""
        edge=None
        ring=None
        for i,pt in enumerate(points):
            t=i/(len(points)-1)
            tang=(points[min(i+1,len(points)-1)]-points[max(i-1,0)]).normalized()
            if edge is None:
                edge=tang.orthogonal().normalized()
            else:
                edge=tang.cross(edge.cross(tang)).normalized()
            other=tang.cross(edge)
            r=radius*(1.-t*taper)
            next_ring=[]
            for j in range(4):
                v=tau*(j%3)/3
                q=pt+r*(edge*cos(v)+other*sin(v))
                next_ring.append(self.vert(q,chart,j/3,t,phase))
            if ring:
                for j in range(3):
                    self.tri(ring[j],ring[j+1],next_ring[j])
                    self.tri(ring[j+1],next_ring[j+1],next_ring[j])
            ring=next_ring

    def finish(self,name,category,collection,mats,petal=None):
        mesh=bpy.data.meshes.new(name+'_Geometry')
        mesh.from_pydata(self.pos,[],self.face)
        mesh.materials.append(mats['Turf' if category=='lawn' else 'Leaf'])
        if petal:
            mesh.materials.append(mats[petal])
        mesh.polygons.foreach_set('material_index',self.slot)
        mesh.polygons.foreach_set('use_smooth',[True]*len(self.face))
        uv=mesh.uv_layers.new(name='UVMap')
        uv.data.foreach_set('uv',[x for f in self.face for i in f for x in self.tex[i]])
        color=mesh.color_attributes.new(name='VC_Wind',type='FLOAT_COLOR',domain='POINT')
        values=[]
        top=max(p[2] for p in self.pos)
        for p,(phase,flutter) in zip(self.pos,self.flex):
            h=max(0.,p[2]/top)
            values.extend((h**1.35,.9*h**.8,flutter*h**.45,phase))
        color.data.foreach_set('color',values)
        mesh.update()
        if mesh.validate(verbose=False,clean_customdata=False):
            raise ValueError('Geometry error: '+name)
        if category=='lawn':
            smooth=[]
            for v in mesh.vertices:
                n=v.normal
                if n.z<0:n=-n
                smooth.append((n*.58+Z*.66).normalized())
            mesh.normals_split_custom_set_from_vertices(smooth)
        obj=bpy.data.objects.new(name,mesh)
        obj['meadow_type']=category
        obj['meadow_seed']=self.seed
        obj['triangles']=len(self.face)
        obj['wind']='VC_Wind RGBA: sway, flexibility, local flutter, phase'
        obj['ground_offset_m']=min(p[2] for p in self.pos)
        collection.objects.link(obj)
        return obj


def _grass(m,k):
    r=m.rng
    total=(150,156,158,153)[k]
    # Jittered tussocks in a cellular distribution; no perimeter seam.
    groups=[2]*64
    for j in range(total-128):
        groups[r.randrange(64)]+=1
    for j,n in enumerate(groups):
        x=(j%8+r.uniform(.04,.96))*.2-.8
        y=(j//8+r.uniform(.04,.96))*.2-.8
        base=Vector((x,y,-.006))
        phase=r.random()
        a=tau*r.random()
        h0=r.uniform(.064,(.110,.123,.135,.117)[k])
        for i in range(n):
            d=_vec(a+i*GA+r.uniform(-.42,.42))
            h=min(.134,h0*r.uniform(.78,1.09))
            w=r.uniform(.006,.010)
            s=base+d*r.uniform(.003,.026)
            lean=h*r.uniform(.25,1.05)
            p=s+d*lean*.28+Z*h*.60
            tip=s+d*lean+Z*h
            chart=r.choice(((0,0,1,1,2,5,6),(0,1,1,2,2,4,6),(0,0,0,1,5,6,6),(0,1,2,2,2,6,6))[k])
            m.strip([s,p,tip],d.cross(Z),[w,w*.77,0],chart,phase,.58,r.uniform(-.67,.67))


    # Lower interspersed shoots, each tapering to one tip (one triangle).
    for _ in range(200-total):
        x,y=r.uniform(-.699,.699),r.uniform(-.699,.699)
        origin=Vector((x,y,-.006))
        d=_vec(tau*r.random())
        m.strip([origin,origin+d*r.uniform(.023,.061)+Z*r.uniform(.047,.081)],
                d.cross(Z),[r.uniform(.006,.010),0],r.choice((0,1,2,6)),r.random(),.38)


def _tussock(m,k):
    r=m.rng
    startangle=tau*r.random()
    n=(45,60,52,46)[k]
    span=(.175,.24,.215,.17)[k]
    height=(.237,.315,.29,.245)[k]
    for j in range(n):
        f=sqrt((j+.25)/n)
        v=_vec(startangle+GA*j+r.uniform(-.3,.3))
        side=v.cross(Z)
        origin=v*span*.20*f-Z*.009
        h=height*(1.-f*.33)*r.uniform(.76,1.17)
        reach=span*f*r.uniform(.75,1.09)
        droop=(.24+.74*f)*r.uniform(.4,.96)
        curl=r.uniform(-.28,.28)
        def arc(t):
            return (origin+v*reach*(.18*t+.82*t*t)+side*curl*reach*t**2
                    +Z*h*(1.38*t-(droop+.30)*t**2.62))
        leaf=[arc(j/5) for j in range(6)]
        width=r.uniform(.0055,.0125)*(1. if k!=3 else .62)
        chart=r.choice((5,5,6,6,0) if k<2 else (0,1,2,6,6,5,4))
        m.strip(leaf,side,[width*f for f in (.54,1.,.97,.88,.63,0)],chart,
                r.random(),.87,r.uniform(-.8,.8))
    if k>=2:
        for j in range((2,4)[k-2]):
            d=_vec(startangle+GA*j)
            h=r.uniform(.29,.44)
            v=d*r.uniform(.048,.14)
            spine=[v*t**2+Z*(h*t-.004) for t in (0,.32,.62,.80,.90,1.)]
            ph=r.random()
            m.stem(spine,.0012,ph,31,.67)
            for b in range(13):
                t=b/13
                a=spine[3].lerp(spine[4],t*2) if t<.5 else spine[4].lerp(spine[5],t*2-1)
                spread=_vec(b*GA+j)
                p=a+Z*r.uniform(.011,.02)+spread*(.013-.008*t)
                m.strip([a,a.lerp(p,.48),p],spread.cross(Z),[.001,.004,0],7,ph,.92)


def _fern(m,k):
    r=m.rng
    count=7+2*k
    for j in range(count):
        phase=r.random()
        d=_vec(GA*j+.25*k+r.uniform(-.32,.32))
        side=d.cross(Z)
        q=(j+.6)/count
        height=(.30+.073*k)*r.uniform(.84,1.16)*(1.-.48*q)
        reach=(.30+.072*k)*q**.63*r.uniform(.77,1.04)
        curl=r.uniform(-.31,.31)
        droop=r.uniform(.18,.77)*q
        steps=13+2*k
        spine=[]
        for b in range(steps+1):
            t=b/steps
            pt=(d*reach*(.2*t+.8*t**1.62)+side*reach*curl*t*t
                +Z*(height*(1.55*t-(.55+droop)*t**2.5)-.009)+d*.018*q)
            spine.append(pt)
        m.stem(spine,.0026+.0003*k,phase,31,.81)
        for b in range(2,steps):
            axis=(spine[b+1]-spine[b]).normalized()
            x=(b-1)/(steps-1)
            for s in (-1,1):
                a=spine[b].lerp(spine[b+1],.20 if s>0 else .53)
                reach2=(.045+.008*k)*sin(pi*x**.79)**.63*r.uniform(.84,1.07)
                aim=(s*side+axis*(.18+.55*x)+Z*r.uniform(-.05,.23)).normalized()
                p=a+aim*reach2
                mid=a.lerp(p,.36)+Z*reach2*.071
                bend=a.lerp(p,.76)+Z*reach2*.055+axis*reach2*.012
                width=reach2*(.247+.118*x)
                color=r.choice((13,14,14,15))
                color=15 if q<.25 else 13 if q>.78 else max(13,min(15,14+int(.7*(color-14)+x*.48)))
                m.strip([a,mid,bend,p],-s*axis,[.0032,width,width*.74,0],color,
                        phase,.58,r.uniform(-.37,.41))
        tip=spine[-1]+(spine[-1]-spine[-2]).normalized()*.019
        m.strip([spine[-2],spine[-1],tip],side,[.003,.009,0],15,phase,.65)


def _leaf(m,a,d,phase,chart,length,width,rise,drop,kind='oval'):
    r=m.rng
    side=d.cross(Z)
    sweep=r.uniform(-.14,.14)
    profiles={
        'oval':(0,.68,1,.77,0),'lobed':(.14,.45,.30,.78,.53,.95,.74,.91,0),
        'spoon':(.06,.28,.80,1,.81,0),'round':(.12,.69,.93,1,.88,.36)}
    profile=profiles[kind]
    pts=[]
    for j in range(len(profile)):
        t=j/(len(profile)-1)
        pts.append(a+length*(d*t+side*sweep*t*t+Z*(rise*t-drop*t**2.2)))
    m.strip(pts,side,[x*width for x in profile],chart,phase,.68,r.uniform(-.50,.47))


def _head(m,p,axis,phase,chart,radius,petals,disk,heart,whorl=0.):
    r=m.rng
    u=axis.orthogonal().normalized()
    v=axis.cross(u)
    phase0=r.random()*tau
    ispin=chart in (18,19,27)
    for j in range(petals):
        theta=phase0+j*tau/petals+r.uniform(-.094,.094)*min(1,10/petals)
        d=u*cos(theta)+v*sin(theta)
        side=d.cross(axis)
        length=radius*r.uniform(.90,1.06)
        width=length*(1.09 if ispin else .24 if petals>=18 else .37)
        rise=r.uniform(-.18,.16)
        pts=[]
        profile=(.11,.63,1.,.92,.53,0) if ispin else (.11,.78,1.,.64,0)
        stations=(0.,.29,.61,.82,.965,1.) if ispin else (0.,.35,.72,.945,1.)
        for t in stations:
            # Deeply cupped at centre; irregular curl follows the petal margin.
            pts.append(p+length*(d*t+side*whorl*t*t+axis*(.15*sin(t*pi)+rise*t)))
        m.strip(pts,side,[w*width for w in profile],chart,phase,.84,r.uniform(-.32,.31),True)
    n=10
    c=m.vert(p+axis*radius*disk*.81,heart,.5,.5,phase,.41)
    ring=[]
    for j in range(n):
        a=tau*j/n
        ring.append(m.vert(p+radius*disk*(cos(a)*u+sin(a)*v)+axis*radius*.056,
                          heart,.5+.47*cos(a),.5+.47*sin(a),phase,.31))
    for j in range(n):
        m.tri(c,ring[j],ring[(j+1)%n],True)


def _flowers(m,k):
    r=m.rng
    # Six planting accents, different growth habits, not tints of one billboard.
    groups,span,height,ray_size,petal,n,disk,heart=(
        (5,.104,.172,.021,16,14,.33,23), # Bellis
        (3,.110,.208,.045,17,17,.34,22), # Gazania
        (5,.110,.245,.029,18,5,.17,25),  # Vinca
        (4,.092,.276,.032,19,5,.16,25),  # Catharanthus
        (3,.104,.204,.026,24,22,.35,23), # Taraxacum
        (5,.124,.157,.013,20,10,.40,25), # Trifolium
    )[k]
    angle=r.random()*tau
    for j in range(groups):
        d=_vec(angle+GA*j)
        side=d.cross(Z)
        base=d*span*sqrt(j/groups)-Z*.006
        h=height*r.uniform(.69,1.12)
        ph=r.random()
        pts=[base+d*.047*t**1.45+side*.016*sin(t*pi)+Z*h*t for t in (0.,.22,.47,.68,.84,1.)]
        m.stem(pts,.0016 if k!=5 else .001,ph)
        if k in (2,3):
            for b in range(1,5):
                for s in range(2):
                    _leaf(m,pts[b],_vec(GA*j+pi*s+pi*.5*b),ph,r.choice((8,9,12)),
                          r.uniform(.035,.069),r.uniform(.020,.035),r.uniform(.21,.67),.42)
        elif k==5:
            for b in range(4):
                e=_vec(j*GA+b*1.57+r.uniform(-.3,.3))
                q=base+e*.057+Z*r.uniform(.047,.108)
                m.stem([base,q],.00071,ph,3,.17)
                for leaflet in range(3):
                    _leaf(m,q,_vec(angle+b+tau*leaflet/3),ph,28+leaflet%2,
                          .024,.018,.52,.33,'round')
        else:
            lobed=k in (1,4)
            for b in range(9 if lobed else 7):
                f=_vec(GA*b+.53*j)
                _leaf(m,base,f,ph,11 if k==4 else 10 if k==1 else 12,
                      r.uniform(.076,.128) if lobed else r.uniform(.047,.083),
                      r.uniform(.020,.041) if lobed else r.uniform(.014,.022),
                      r.uniform(.59,1.05),.53,'lobed' if lobed else 'spoon')
        up=(Z+d*r.uniform(.11,.48)+side*r.uniform(-.34,.34)).normalized()
        radius=ray_size*r.uniform(.8,1.12)
        _head(m,pts[-1],up,ph,petal,radius,n,disk,heart,.24 if k in (2,3) else .02)
        if k==4:
            _head(m,pts[-1]+up*.003,up,ph,21,radius*.71,13,.31,23,.05)
        if k==5:
            _head(m,pts[-1]+up*.006,up,ph,16,radius*.7,7,.36,25,.06)


def build(collection,texture_folder):
    """Return Object lists in stable order. All source meshes use world metres."""
    mats=_materials(texture_folder)
    out={key:[] for key in ('lawn','tussock','flower','fern')}
    plan=(
        ('lawn',_grass,('Cynodon_A','Cynodon_B','Cynodon_C','Cynodon_D')),
        ('tussock',_tussock,('Ophiopogon_A','Ophiopogon_B','Carex_A','Carex_B')),
        ('flower',_flowers,('Bellis','Gazania','Vinca','Catharanthus','Taraxacum','Trifolium')),
        ('fern',_fern,('Nephrolepis_A','Nephrolepis_B')))
    for group_index,(group,fn,names) in enumerate(plan):
        for k,species in enumerate(names):
            mesh=_Patch(203421+group_index*100+k*7)
            fn(mesh,k)
            slot=('Ivory','Gold','Violet','Rose','Gold','Ivory')[k] if group=='flower' else None
            obj=mesh.finish('Meadow_'+species,group,collection,mats,slot)
            out[group].append(obj)
    return out
