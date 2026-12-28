"""V20 | Livistona chinensis and Roystonea regia. Real geometry, no alpha sheets.
Use build(collection, texture_folder) from Blender. No context-specific operator needed.
For new cultivars, dataclasses.replace a preset then call make(collection, folder, spec).
"""
from math import sin, cos, pi, tau, sqrt, exp
from random import Random
from dataclasses import dataclass, asdict
from pathlib import Path
import json
import numpy as np
import bpy
from mathutils import Vector as V

Z=V((0,0,1))
TURN=pi*(3-sqrt(5.))

@dataclass(frozen=True)
class PalmSpec:
    name:str
    species:str
    seed:int
    height:float
    crown_width:float
    trunk_radius:float
    crown_base:float
    branches:int
    bend:float=1.
    blade_length:float=1.
    blade_width:float=1.
    wind_strength:float=1.

def presets():
    return (PalmSpec('Tree_FanPalm_A','Livistona chinensis',622174,9.20,5.60,.172,.727,42),
            PalmSpec('Tree_RoyalPalm_A','Roystonea regia',331914,13.55,7.70,.243,.733,20))

def xy(a):
    return V((cos(a),sin(a),0.))

def clamp(x):
    return min(1.,max(0.,x))

def smooth(x):
    x=clamp(x)
    return x*x*(3.-2.*x)

def vrot(x,y,a):
    return x*cos(a)+y*sin(a)

def curve(origin,radial,side,start,bend,length,sweep,t):
    # Constant arc length: the projected distance decreases naturally under load.
    b=start-bend*t
    return (origin+radial*((sin(start)-sin(b))*length/bend)+
            Z*((cos(b)-cos(start))*length/bend)+side*(sweep*t*t))

def along(path,t):
    x=clamp(t)*(len(path)-1)
    i=min(int(x),len(path)-2)
    return path[i].lerp(path[i+1],x-i),(path[i+1]-path[i]).normalized()

def uv(tile,u,v):
    if tile<0:
        # Bark: one scan per half, padded seam. V wraps round old leaf scars.
        return ((1024*(tile==-2)+14+996*u)/2048,v)
    return ((tile*100+10+(304 if tile==7 else 80)*u)/1024,(12+1000*v)/1024)

def material(folder,role):
    bark=role=='PalmBark'
    name='V20 | '+role
    mat=bpy.data.materials.get(name)
    if mat is not None and mat.get('role')==role:
        return mat
    mat=bpy.data.materials.new(name)
    mat['role']=role
    mat['workflow']='sRGB / NormalGL / R:occlusion G:roughness B:metallic'
    mat.use_backface_culling=bark
    mat.use_nodes=True
    mat.diffuse_color=(.244,.190,.139,1.) if bark else (.085,.213,.054,1.)
    nodes=mat.node_tree.nodes
    join=mat.node_tree.links.new
    nodes.clear()
    def node(kind,x,y):
        n=nodes.new(kind)
        n.location=(x,y)
        return n
    def tex(suffix,y):
        path=Path(folder)/(role+suffix)
        n=node('ShaderNodeTexImage',-1180,y)
        n.image=bpy.data.images.load(str(path.resolve()),check_existing=True)
        n.image.colorspace_settings.name=('sRGB' if '_Base' in suffix else 'Non-Color')
        n.label=path.name
        return n
    c=tex('_Base.jpg',380)
    orm=tex('_ORM.png',65)
    n=tex('_NormalGL.jpg',-256)
    split=node('ShaderNodeSeparateColor',-849,40)
    join(orm.outputs[0],split.inputs[0])
    mul=node('ShaderNodeMixRGB',-610,305)
    mul.blend_type='MULTIPLY'
    mul.inputs[0].default_value=.67
    join(c.outputs[0],mul.inputs[1])
    join(split.outputs[0],mul.inputs[2])
    nm=node('ShaderNodeNormalMap',-665,-273)
    nm.inputs['Strength'].default_value=.81 if bark else .52
    join(n.outputs[0],nm.inputs['Color'])
    bs=node('ShaderNodeBsdfPrincipled',-9,140)
    bs.inputs['Specular IOR Level'].default_value=.235 if bark else .218
    join(nm.outputs[0],bs.inputs['Normal'])
    join(split.outputs[1],bs.inputs['Roughness'])
    join(split.outputs[2],bs.inputs['Metallic'])
    out=node('ShaderNodeOutputMaterial',553,112)
    if bark:
        join(mul.outputs[0],bs.inputs['Base Color'])
        join(bs.outputs[0],out.inputs[0])
    else:
        mat['thin_sheet']=True
        shade=node('ShaderNodeAttribute',-640,622)
        shade.attribute_name='CrownLight'
        tone=node('ShaderNodeMixRGB',-357,409)
        tone.blend_type='MULTIPLY'
        tone.inputs[0].default_value=1.
        join(mul.outputs[0],tone.inputs[1])
        join(shade.outputs['Color'],tone.inputs[2])
        join(tone.outputs[0],bs.inputs['Base Color'])
        tr=node('ShaderNodeBsdfTranslucent',-33,-555)
        join(tone.outputs[0],tr.inputs['Color'])
        join(nm.outputs[0],tr.inputs['Normal'])
        mix=node('ShaderNodeMixShader',310,16)
        mix.inputs[0].default_value=.153
        join(bs.outputs[0],mix.inputs[1])
        join(tr.outputs[0],mix.inputs[2])
        join(mix.outputs[0],out.inputs[0])
    nodes.active=c
    return mat

class Mesh:
    def __init__(self,spec,level):
        self.s,self.level=spec,level
        self.fan='Livistona' in spec.species
        self.top=spec.height*spec.crown_base
        self.woody=self.top if self.fan else self.top-1.67
        self.v,self.f,self.mi,self.wind,self.uv=[],[],[],[],[]
        self.singles=0
        self.bark_triangles=0
        self.trunk()
        self.grow()

    def vert(self,p,phase=.33,flex=0.,flutter=0.):
        i=len(self.v)
        self.v.append(tuple(p))
        z=clamp((p.z-.106)/(self.top-.106))
        self.wind.append((clamp(self.s.wind_strength*(.31*z*z+.16*flex)),
                          clamp(.093*z+flex*.79),clamp(flutter),phase))
        return i

    def face(self,ids,tile,pairs):
        self.f.append(tuple(ids))
        self.mi.append(int(tile>=0))
        self.uv.extend(uv(tile,*co) for co in pairs)
        if tile<0:
            self.bark_triangles+=len(ids)-2

    def axis(self,z):
        t=z/self.top
        return V((.055*sin(3.99*t)+.034*t,.036*sin(t*3.51)+.074*t,z))

    def trunk(self):
        k=self.level
        s=self.s
        seg=[20,14,10,6][k]
        r=s.trunk_radius
        limit=self.woody
        rings=[]
        # Flat feet, gradual flare and maximum diameter near mid-shaft on the Cuban royal.
        def radius(z):
            t=z/limit
            body=1.+(.265*exp(-((t-.452)/.231)**2)-.122*t if not self.fan else
                     -.087*sin(pi*t)+.149*smooth((t-.8)*5))
            return r*(body+.413*exp(-z/.192)+.021*sin(11*t))
        if k<2:
            heights=[(0.,1.),(.063,.994),(.167,1.)]
            n=29 if self.fan else 39
            for j in range(1,n):
                z=.18+(limit-.27)*(j+.12*sin(2.22*j))/n
                if k==0:
                    heights.append((z-.019,1.028 if self.fan else 1.012))
                    heights.append((z, .974 if self.fan else .987))
                else:
                    heights.append((z,1.+.012*sin(j)))
            heights.append((limit,1.))
        else:
            times=([0.,.017,.057,.141,.265,.44,.653,.846,.949,1.] if k==2 else
                   [0.,.058,.447,1.])
            heights=[(limit*t,1.) for t in times]
        for j,(z,m) in enumerate(heights):
            row=[]
            for a in range(seg):
                theta=tau*a/seg+.347
                wave=.010*sin(3*theta+z*.372)+.006*sin(5*theta-z*.65)
                wrist=.008*sin(theta*2+z*.67)+.004*cos(theta*3-z*1.1)
                if j in (0,len(heights)-1):
                    wrist=0.
                p=self.axis(z)+xy(theta)*radius(z)*m*(1.+wave)+Z*wrist
                row.append(self.vert(p))
            rings.append(row)
        tile=-1 if self.fan else -2
        for j in range(1,len(rings)):
            self.band(rings[j-1],rings[j],tile,heights[j-1][0]/2.16,heights[j][0]/2.16)
        if not self.fan:
            # The green crownshaft is continuous with the shaft rather than a separate floating frustum.
            zlevels=([.038,.106,.268,.616,.851,.941,1.] if k<=1 else [.098,.641,1.] if k==2 else [.123,1.])
            last=rings[-1]
            old=0.
            for t in zlevels:
                z=limit+(self.top-limit)*t
                ra=r*(.848-.26*t+.089*exp(-((t-.173)/.244)**2))
                nextrow=[self.vert(self.axis(z)+xy(tau*a/seg+.347)*ra*(1+.008*sin(a*2.7))) for a in range(seg)]
                self.band(last,nextrow,7,old,t)
                old,last=t,nextrow
        else:
            last=rings[-1]
            self.boots()
        # Terminal cap is lit correctly even from above. No closed base hidden under the ground.
        pos=self.vert(self.axis(self.top)+Z*.039)
        for i in range(seg):
            j=(i+1)%seg
            self.face((last[i],last[j],pos),7 if not self.fan else -1,
              [(.5+.396*cos(tau*a/seg),.5+.396*sin(tau*a/seg)) for a in (i,j)]+[(.5,.5)])

    def band(self,a,b,tile,v0,v1):
        n=len(a)
        for j in range(n):
            q=(j+1)%n
            u0,u1=j/n,(j+1)/n
            self.face((a[j],a[q],b[q],b[j]),tile,((u0,v0),(u1,v0),(u1,v1),(u0,v1)))

    def tube(self,path,rs,widths,side,seg,tile,phase,flex_end=.54,closed=False):
        last=None
        for j,p in enumerate(path):
            d=(path[min(j+1,len(path)-1)]-path[max(j-1,0)]).normalized()
            side=(side-d*side.dot(d)).normalized()
            across=d.cross(side)
            t=j/(len(path)-1)
            row=[]
            for i in range(seg):
                arc=tau*i/seg
                off=side*(cos(arc)*widths[j])+across*(sin(arc)*rs[j])
                row.append(self.vert(p+off,phase,flex_end*t))
            if j:
                if seg==2:
                    self.face((last[0],last[1],row[1],row[0]),tile,
                        ((.05,old),(.95,old),(.95,t),(.05,t)))
                else:
                    self.band(last,row,tile,old,t)
            last=row
            old=t
        if closed and seg>=3:
            for j in range(1,seg-1):
                idx=(0,j,j+1)
                self.face(tuple(last[i] for i in idx),tile,
                          [(.5+.41*cos(tau*i/seg),.5+.41*sin(tau*i/seg)) for i in idx])

    def boots(self):
        # Remnants of old cut leaf bases around the rough upper neck, not a green royal crownshaft.
        rng=Random(self.s.seed+99)
        k=self.level
        for j in range([29,19,10,0][k]):
            a=.44+j*TURN
            ray=xy(a)
            side=Z.cross(ray)
            z=self.top-.034-(j+.21*sin(j))*[.028,.039,.062,0][k]
            base=self.axis(z)
            a0=base+ray*.157
            a1=base+ray*rng.uniform(.219,.245)+Z*.075
            a2=base+ray*rng.uniform(.252,.319)+Z*rng.uniform(.116,.173)
            if k==0:
                self.tube([a0,a1,a2],[.046,.038,.017],[.118,.09,.061],side,6,-1,.33,0,True)
            else:
                self.tube([a0,a2],[.052,.027],[.116,.06],side,[6,4,3][k],-1,.33,0,k==1)

    def grow(self):
        s=self.s
        rng=Random(s.seed)
        k=self.level
        for j in range(s.branches):
            age=(j+.29)/s.branches   # 0 oldest outer tier, 1 young near-vertical centre
            a=.624+TURN*j+rng.uniform(-.172,.172)
            ray=xy(a)
            side=Z.cross(ray)
            phase=rng.random()
            axial=rng.uniform(-.102,.102)
            bend=rng.uniform(.927,1.075)*s.bend
            size=rng.uniform(.928,1.054)
            twist=rng.uniform(-.205,.205)
            sweep=rng.uniform(-.161,.161)
            lift=self.top-.225*(1-age)
            base=self.axis(lift)+ray*(.128 if self.fan else .083)
            detail=Random(s.seed+2303*j+216)
            if self.fan:
                start=-.365+1.952*age+axial*1.19
                length=(1.321-.151*smooth((age-.76)/.22))*size
                stiffness=(.112+.231*(1-age))*bend
                steps=[5,4,3,2][k]
                seg=[6,4,3,2][k]
                path=[curve(base,ray,side,start,stiffness,length,sweep,i/steps) for i in range(steps+1)]
                self.tube(path,[.018+.033*(1-i/steps)**3 for i in range(steps+1)],
                          [.034+.078*(1-i/steps)**4 for i in range(steps+1)],side,seg,6,phase,.45)
                pitch=start-stiffness+detail.uniform(-.282,.277)-.072
                d=ray*cos(pitch)+Z*sin(pitch)
                offset=vrot(side,d.cross(side),twist*1.93)
                self.fanblade(path[-1],d,offset,phase,age,size,detail,j)
            else:
                start=.038+1.534*age+axial*1.386
                length=(4.04-.344*smooth((age-.65)/.30)-.215*(1.-age)**6)*size
                stiffness=(1.633-.973*age**1.91)*bend
                steps=[12,9,6,4][k]
                seg=[6,4,3,2][k]
                path=[curve(base,ray,side,start,stiffness,length,sweep,i/steps) for i in range(steps+1)]
                radii=[.006+.046*(1-i/steps)+.05*(1-i/steps)**9 for i in range(steps+1)]
                self.tube(path,radii,[v*1.31 for v in radii],side,seg,6,phase,.78)
                self.royal_frond(path,side,phase,age,size,detail,twist)

    def fanblade(self,p,d,side,phase,age,size,rng,index):
        """Shared folded fan to its clefts; curved free fingers continue each pleat independently."""
        s=self.s
        k=self.level
        n=[43,26,16,9][k]
        narrow=smooth((age-.80)/.207)
        spread=(1.443-.812*narrow)*rng.uniform(.953,1.114)
        length=s.blade_length*size*rng.uniform(1.39,1.64)
        width=s.blade_width*(.931-.11*narrow)
        rot=d.cross(side)
        tile=(3 if age>.915 else 2 if age>.731 else 1 if age>.368 else
              0 if age>.119 else 4 if index%2 else 5)
        center=self.vert(p,phase,.45)
        folded=k<=1
        step=2 if folded else 1
        limit=n*step
        core=[]
        # The costa curves along the centre of the blade; shared alternating edges form the pleats.
        def ray(t):
            a=spread*t
            return d*(.169+.831*cos(a))+side*(width*sin(a))+rot*(.072*(1.-t*t))
        def split(t):
            return [.495,.514,.507,.583][k]+.055*sin(t*6.+phase*3.)+.028*sin(t*14.+phase)
        for l in range(limit+1):
            t=2*l/limit-1.
            wave=(.010 if l%2==1 else -.009)*(1.0 if folded else .24)*(1.-.67*narrow)
            co=p+ray(t)*length*split(t)+rot*(wave-.123*t*t)
            idx=self.vert(co,phase,.66,.207)
            core.append((idx,co))
        for i in range(n):
            t=2*(i+.50)/n-1
            blade=core[i*step:(i+1)*step+1]
            ids=[v[0] for v in blade]
            for r in range(step):
                self.face((center,ids[r],ids[r+1]),tile,
                      ((.5,.015),(1.-r/step,.487),(1.-(r+1)/step,.487)))
            D=ray(t)
            a,b=blade[0][1],blade[-1][1]
            mid=(a+b)*.5
            ab=(b-a)*.50
            # Each tip has its own bend. Older fingers droop; young spears are still opening.
            split_at=split(t)
            rest=length*(1-split_at)*D.length*rng.uniform(.772,1.172)
            D.normalize()
            horizontal=V((D.x,D.y,0))
            if horizontal.length<1.e-5:
                horizontal=side.copy()
            horizontal.normalize()
            pitch=np.arcsin(max(-.99999,min(.99999,D.z)))
            bend=(1.54+.39*(1.-age)-.928*narrow+.283*t*sin(4*phase))*rng.uniform(.64,1.26)
            bend=min(bend,1.821+pitch)
            drift=side*rng.uniform(-.044,.044)
            # Parallel-transport the folded width along the tip arc, not along the world vertical.
            hinge=Z.cross(horizontal)
            ab-=D*ab.dot(D)*.86
            def carry(v,q):
                return v*cos(q)+hinge.cross(v)*sin(q)+hinge*hinge.dot(v)*(1.-cos(q))
            lane=tile
            if i%6==0 and tile in (0,1,2):
                lane=1
            def tip(tau_):
                return curve(mid,horizontal,drift,pitch,bend,rest,1.,tau_)
            v0=.487
            for u in ([.375,.763] if k==0 else [.588] if k<3 else []):
                v=.487+.513*u
                x=tip(u)
                new=[]
                for r in range(step+1):
                    dx=(2*r/step)-1.
                    crease=.011*(1.-.59*u)*(1-dx*dx)*(1.-.67*narrow) if folded else 0.
                    pos=x+carry(ab*(dx*(1.054-.241*u))+rot*crease,bend*u)
                    new.append(self.vert(pos,phase,.704+.264*u,.207+.71*u))
                for r in range(step):
                    x0,x1=1.-r/step,1.-(r+1)/step
                    self.face((ids[r],new[r],new[r+1],ids[r+1]),lane,
                           ((x0,v0),(x0,v),(x1,v),(x1,v0)))
                ids=new
                v0=v
            end=self.vert(tip(1.),phase,1.,.993)
            for r in range(step):
                self.face((ids[r],end,ids[r+1]),lane,
                    ((1.-r/step,v0),(.5,.994),(1.-(r+1)/step,v0)))
            self.singles+=1

    def royal_frond(self,path,side,phase,age,size,rng,twist):
        """Plumose pinnae emerge in alternating groups and gradually twist towards gravity."""
        k=self.level
        n=[78,43,21,9][k]
        s=self.s
        uv_choice=[0,1,1,2] if age>.45 else [0,0,1,5]
        if age>.91:
            uv_choice=[2,2,2,3]
        if age<.12:
            uv_choice=[4,5,0,5]
        for sign in (1,-1):
            for i in range(n):
                f=(i+.48+sign*.126+rng.uniform(-.223,.223))/n
                t=.13+.864*f
                start,d=along(path,t)
                local=side-d*side.dot(d)
                local.normalize()
                across=vrot(local,d.cross(local),twist*sin(t*2.52+phase))
                normal=d.cross(across)
                # Three directions of pinnae around a single curved rachis, not a flat comb.
                angle=.515*sin(2.20*i+phase*3)+.283*sin(i*1.31+1.77*sign)+rng.uniform(-.275,.298)
                sweep=.189+.812*f*f+.396*(1.-f)**6+rng.uniform(-.14,.217)+.485*smooth((age-.804)/.19)
                out=(vrot(across*sign,normal,angle)+d*sweep).normalized()
                edge=out.cross(normal).normalized()
                up=edge.cross(out)
                roll=rng.uniform(-.39,.411)
                edge=vrot(edge,up,roll)
                l=s.blade_length*size*(.212+.789*sin(pi*f)**.655)*rng.uniform(.833,1.163)*(1.-.262*smooth((age-.849)/.15))
                w=s.blade_width*(.038+.014*sin(pi*f))*rng.uniform(.804,1.21)*[1.,1.813,3.964,8.85][k]
                droop=rng.uniform(.255,.489)*(.934+.235*(1-age))
                flutter=rng.uniform(.036,.124)
                tile=rng.choice(uv_choice)
                def at(u,sideways):
                    q=start+(out*u-Z*(droop*u*u)+d*(flutter*u*u))*l
                    wing=edge*sideways*w*.5
                    return self.vert(q+wing,phase,.78*t+(.964-.78*t)*u,u*.964)
                if k==3:
                    b=at(.0,0.)
                    r=at(.424,1.)
                    lft=at(.424,-1.)
                    a=at(1.,0.)
                    self.face((b,r,a),tile,((.5,0),(1.,.424),(.5,1.)))
                    self.face((b,a,lft),tile,((.5,0),(.5,1.),(0.,.424)))
                else:
                    levels=([(.0,.25),(.265,1.),(.588,.911),(.817,.658)] if k==0 else
                            [(.0,.30),(.372,1.),(.722,.824)] if k==1 else [(.0,.363),(.531,1.)])
                    last=None
                    for t0,g in levels:
                        a,b=at(t0,-g),at(t0,g)
                        lanes=((.5-g*.5,t0),(.5+g*.5,t0))
                        if last:
                            self.face((last[0],last[1],b,a),tile,(*old,lanes[1],lanes[0]))
                        old,last=lanes,(a,b)
                    self.face((*last,at(1.,0.)),tile,(*old,(.5,1.)))
                self.singles+=1

    def commit(self,col,mats,ref=None):
        spec=self.s
        level=self.level
        name=spec.name+'_LOD'+str(level)
        v=np.asarray(self.v,'f')
        bounds=np.array([v.min(0),v.max(0)])
        if ref is None:
            ratio=spec.crown_width/np.max((bounds[1]-bounds[0])[:2])
            ref=bounds*np.array([ratio,ratio,spec.height/bounds[1,2]],'f')
        # Match all four asymmetric silhouettes and the root exactly. Never offset a pivot.
        scale=ref/np.where(np.abs(bounds)<1e-8,1.,bounds)
        scale[:,2]=spec.height/bounds[1,2]
        v*=np.where(v<0,scale[0],scale[1])
        for axis in range(3):
            v[np.argmin(v[:,axis]),axis]=ref[0,axis]
            v[np.argmax(v[:,axis]),axis]=ref[1,axis]
        me=bpy.data.meshes.new(name)
        me.from_pydata(v.tolist(),[],self.f)
        for m in mats:
            me.materials.append(m)
        me.polygons.foreach_set('material_index',np.array(self.mi,'i'))
        me.polygons.foreach_set('use_smooth',np.ones(len(self.mi),bool))
        u=me.uv_layers.new(name='UVMap')
        u.uv.foreach_set('vector',np.asarray(self.uv,'f').ravel())
        wind=me.color_attributes.new(name='VC_Wind',type='FLOAT_COLOR',domain='POINT')
        wind.data.foreach_set('color',np.asarray(self.wind,'f').ravel())
        tint=me.color_attributes.new(name='CrownLight',type='BYTE_COLOR',domain='POINT')
        z=v[:,2]/spec.height
        rho=np.linalg.norm(v[:,:2],axis=1)/spec.crown_width
        ao=np.clip(.51+.33*z**1.2+.31*rho+.035*np.sin(v[:,0]*5.+v[:,2]*3.),.45,1.)
        color=np.column_stack([ao*.97,ao,ao*.94,np.ones(len(ao))])
        tint.data.foreach_set('color',np.asarray(color,'f').ravel())
        me.color_attributes.active_color_index=0
        me.update()
        obj=bpy.data.objects.new(name,me)
        col.objects.link(obj)
        for o in (obj,me):
            o['V20_asset']=spec.name
            o['V20_LOD']=level
            o['V20_mode']='Game'
        obj['V20_param']=json.dumps(asdict(spec),separators=(',',':'))
        obj['V20_foliage']=0
        obj['V20_individual']=self.singles
        obj['V20_buds']=spec.branches
        obj['V20_wood']=self.bark_triangles
        obj['V20_estimatedCoverage']=1.
        obj['V20_wind']='R sway | G rachis | B flutter | A phase'
        obj['V20_screen_px']=[550,230,84,27][level]
        obj['V20_unit']='metre'
        return obj,ref

def collision(col,palm,bounds):
    s=palm.s
    name=s.name+'_Collision'
    raw=np.asarray(palm.v)
    scale=bounds[1]/raw.max(0)
    seg=8
    pts=[]
    for z,r in [(0,1.197),(palm.top-.37,.938 if palm.fan else 1.046)]:
        for i in range(seg):
            p=palm.axis(z)+xy(tau*i/seg)*s.trunk_radius*r
            pts.append(tuple(np.asarray(p)*scale))
    f=[(i,(i+1)%seg,seg+(i+1)%seg,seg+i) for i in range(seg)]
    f.extend((tuple(reversed(range(seg))),tuple(range(seg,2*seg))))
    me=bpy.data.meshes.new(name)
    me.from_pydata(pts,[],f)
    me.update()
    ob=bpy.data.objects.new(name,me)
    col.objects.link(ob)
    for o in (ob,me):
        o['V20_asset']=s.name
        o['V20_LOD']=5
        o['V20_mode']='Collision'
    ob['convex']=True
    ob.display_type='WIRE'
    ob.hide_render=True
    return ob

def make(collection,texture_folder,spec):
    mats=[material(texture_folder,k) for k in ('PalmBark','PalmLeaf')]
    ref=None
    bank={}
    for level in range(4):
        m=Mesh(spec,level)
        bank['L'+str(level)],ref=m.commit(collection,mats,ref)
        if level==0:
            bank['Collision']=collision(collection,m,ref)
    return bank

def build(collection,texture_folder):
    return {spec.name:make(collection,texture_folder,spec) for spec in presets()}
