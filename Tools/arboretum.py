"""Hánjiāng V20 · tree generator. Blender 5.x. Geometry in metres; Z up, base at (0,0,0).
Shared monopodial/sympodial axes; golden-angle lateral buds, apical and light bias, competing
growth cones, tapered branch collars and buttresses. All tiers are emitted from the same tree.
No operators, scene clearing, handler registration or automatic file saving. Entry: build().
"""
from __future__ import annotations
import bpy, math, random, json, os, time
import numpy as np
from pathlib import Path
from dataclasses import dataclass,replace,asdict
from math import pi,tau,sin,cos,sqrt
from mathutils import Vector,Quaternion
Z=Vector((0,0,1));X=Vector((1,0,0));Y=Vector((0,1,0));O=Vector((0,0,0))
PHI=pi*(3-sqrt(5))
def unit(x):return x.normalized() if x.length_squared>1e-12 else Z.copy()
def az(t):return Vector((cos(t),sin(t),0))
def limit(x,a=0,b=1):return max(a,min(b,x))
def lin(rgb):return tuple(((x/255+.055)/1.055)**2.4 for x in rgb)+(1.,)
def at(path,t):
    u=limit(t)*(len(path)-1);j=min(len(path)-2,int(u))
    return path[j].lerp(path[j+1],u-j)
def spin(v,axis,a):return Quaternion(axis,a)@v
def projected(p,a,b):
    v=b-a
    return a+v*limit((p-a).dot(v)/max(1e-10,v.length_squared))
def nearest(p,path):
    pts=[projected(p,a,b) for a,b in zip(path,path[1:])]
    return min(pts,key=lambda q:(q-p).length_squared)
def side(t):return unit((Z if abs(t.z)<.92 else X).cross(t))
@dataclass
class TreeSpec:
    species:str='Camphor'
    variant:str='A'
    seed:int=1743
    height:float=10.6
    trunk_radius:float=.235
    crown_width:float=9.55
    branch_density:float=1.0
    branch_angle:float=57.0    # incline from vertical, degrees
    branch_curvature:float=1.0
    leaf_density:float=1.
    leaf_scale:float=1.
    age:float=29.
    wind_strength:float=.92
    form:str='spreading'
    palette:tuple=(0,0,2,1,0,1)
    crown_base:float=.244
    @property
    def name(self):return 'Tree_'+self.species+'_'+self.variant
def presets():
    C=TreeSpec()
    return [
      C,replace(C,variant='B',seed=102158,height=9.28,trunk_radius=.185,crown_width=7.62,form='vase',crown_base=.262,branch_angle=46,age=18,branch_curvature=1.36,palette=(0,2,2,2,0,1)),
      TreeSpec('Kanzan','A',8217,6.04,.147,6.33,.97,54,1.08,1.,.94,18,.86,'vase',(8,8,8,9,8,8,8,1),.266),
      TreeSpec('Yoshino','A',7019,6.51,.161,7.62,1.,60,1.3,.99,.95,22,.88,'spreading',(9,9,9,8,9,9,9,0),.268),
      TreeSpec('Jacaranda','A',6291,9.72,.207,10.51,1.03,61,1.22,1.12,1.02,27,1.,'vase',(10,10,6,10,10,6,10),.29),
      TreeSpec('Willow','A',654,9.48,.318,10.11,1.,60,1.26,1.11,1.,36,1.,'pendulous',(4,5,4,5,4),.306),
      TreeSpec('BlackPine','A',7779,8.51,.213,7.08,1.05,73,1.03,1.07,1.08,26,.78,'pine',(7,7,12),.214),
      TreeSpec('Zelkova','A',78137,11.48,.243,10.02,1.,44,1.16,1.06,1.,35,.91,'vase',(1,0,0,0,1),.252),
      TreeSpec('Banyan','A',8192,10.01,.39,13.36,1.05,63,1.31,1.10,1.06,54,.79,'spreading',(2,0,0,0,2),.213),
      TreeSpec('DawnRedwood','A',4207,13.74,.23,6.28,1.07,76,.65,1.02,1.,22,.84,'spire',(12,12,12,7),.137),
      TreeSpec('Ginkgo','A',5121,10.45,.195,5.85,.9,39,.79,.95,.95,21,.88,'upright',(3,3,3,3),.237),
      TreeSpec('Magnolia','A',6003,8.9,.20,6.48,1.,46,.85,1.04,1.09,19,.72,'upright',(2,0,2,0,9,2,2),.24),
      TreeSpec('Bauhinia','A',3149,6.92,.158,6.84,.94,55,1.22,1.02,.95,18,.93,'vase',(10,10,10,10,0),.27),
      TreeSpec('Crape','A',6482,5.20,.118,4.95,.94,48,1.45,1.00,.85,15,.82,'vase',(8,8,8,0,8,8),.244),
      TreeSpec('Flame','A',2189,7.82,.296,12.62,1.00,71,1.27,1.06,1.05,28,.88,'spreading',(6,6,6,6,6),.26),
      TreeSpec('WhiteMagnolia','A',49247,6.85,.17,6.03,.94,49,.99,.92,.93,20,.88,'vase',(9,9,9,9,0,9),.29),
      TreeSpec('Maple','A',23632,6.11,.14,8.21,1.01,64,1.41,.98,.89,24,1.,'spreading',(11,11,11,11),.20),
      TreeSpec('Osmanthus','A',35010,5.22,.123,4.13,1.02,42,1.25,1.07,.93,16,.89,'upright',(2,2,2,2),.186),
      TreeSpec('Kawazu','A',44901,5.39,.127,6.30,1.00,61,1.26,1.04,.86,18,.92,'spreading',(8,8,8,8,0,8,8,1),.284),
      TreeSpec('Pendula','A',72908,5.97,.15,6.92,.94,52,1.39,.98,.84,21,.94,'pendulous',(8,9,8,9,8,8,1,9),.315),
      TreeSpec('Tallow','A',60057,8.55,.208,8.73,1.02,52,1.29,1.01,1.,23,.92,'spreading',(0,0,0,1,0,0),.261),
      TreeSpec('Trumpet','A',5272,7.12,.151,6.84,.98,53,1.08,1.08,.94,17,.95,'vase',(13,13,13,13,1),.265),
      TreeSpec('Podocarpus','A',54406,7.91,.161,5.34,1.05,75,1.02,1.09,.90,27,.8,'spire',(7,12,7,7,12),.152)]
def atlas_name(s):
    return 'Garden' if s.species in ('Ginkgo','Bauhinia','Crape','Flame','WhiteMagnolia','Maple','Osmanthus','Tallow','Trumpet','Podocarpus') else 'Canopy'
@dataclass
class Axis:
    points:list
    r0:float
    end:float
    depth:int
    parent:int
    phase:float
    seed:int
@dataclass
class Spray:
    base:Vector
    d:Vector
    width:Vector
    length:float
    ratio:float
    roll:float
    tile:int
    phase:float
    branch:int
    score:float
    seed:int
class Habit:
    def __init__(self,s):
        self.s=s;self.axes=[];self.sprays=[]
        self.R=random.Random(s.seed);u=self.R.uniform
        self.bases={};self.goals=[]
        self.h=s.height;self.w=s.crown_width
        self.leader=s.form in ['spire','upright','pine'];self.hang=s.form=='pendulous';self.needle=s.form in ('spire','pine')
        self.light=az(u(0,tau));self.scale=(s.height*s.crown_width/98.)**.5
        self.grow()
        self.sculpt()
    def sculpt(self):
        # Light access and neighbouring crown pressure work on the entire limb including all children.
        # A gently varying dome avoids a hard maximum-Z plane, while golden-angle gaps are kept open.
        h=self.h;r=self.w*.5;g=self.s.seed*.0177;form=self.s.form
        def warp(p):
            f=p.z/h;x=p.x/r;y=p.y/r;rho=sqrt(x*x+y*y);azimuth=math.atan2(y,x)
            near=limit(rho/.61)
            z=limit((f-.315)/.64)
            a1=sin(azimuth*3+g);a2=cos(azimuth*5-g*.56);a3=sin(azimuth*2+g*.27)
            dr=(.092*a1+.055*a2)*near
            dz=(.043*a2+.067*a3-.019*a1)*near
            if form=='spire':
                dr+=.27*(.44-f)*near;dz*=.44
            elif form=='pendulous':
                dr+=.08*near;dz+=.044*(.45-rho)
            elif form=='pine':
                dr+=.19*near*cos(f*13.1+g);dz*=.57
            elif form=='upright':
                dr+=.10*sin(f*4)*near-.17*near*z;dz-=.088*rho*rho*z
            else:
                dr+=near*((.22 if form=='vase' else .36)*sin(z*pi)-(.1 if form=='vase' else .24)*z**2)
                dz-=((.097 if form=='vase' else .166)*rho**1.55)*z
                dz+=.044*z*(1-near)
            dis=limit((f-.195)/.27)
            sway=self.light*(r*(.075 if not self.leader else .025)*z*z)
            p1=Vector((p.x*(1+dr*dis),p.y*(1+dr*dis),max(0,p.z+dz*h*dis)))+sway
            return p1
        for i,a in enumerate(self.axes):
            a.points=[warp(q) for q in a.points]
            if a.depth>0:a.points[0]=nearest(a.points[0],self.axes[a.parent].points)
        for q in self.sprays:
            q.base=nearest(warp(q.base),self.axes[q.branch].points)
            if self.hang or self.needle:continue
            q.length*=.83 if form not in ('upright',) else .85
            # Avoid filling the shaded central volume with redundant twig cards.
            rho=math.hypot(q.base.x,q.base.y)/r
            if rho<.48 and q.base.z<.69*h:q.length*=.77
            if q.base.z>.77*h and rho>.57:q.d=unit(q.d-Z*.19)
    def axis(self,path,r0,r1,depth,parent,phase=None):
        i=len(self.axes);phase=self.R.random() if phase==None else phase%1.
        self.axes.append(Axis(path,r0,r1,depth,parent,phase,self.R.randrange(1<<30)))
        self.bases[i]=[]
        return i
    def bow(self,start,target,bias,wiggle,steps):
        # Interpolated endpoints, low frequency deflection, fine stochastic curvature.
        U=self.R.uniform;v=target-start
        length=v.length;v=unit(v);perp=side(v);roll=v.cross(perp)
        curve=self.s.branch_curvature;phase=U(-.72,.72)
        vv=perp*U(-wiggle,wiggle)+roll*U(-wiggle,wiggle)+bias
        res=[start]
        for i in range(1,steps):
            t=i/steps
            a=sin(pi*t)*vv+sin(t*tau+phase)*sin(pi*t)*perp*(wiggle*.44)+az(U(0,tau))*U(.0,wiggle*.29)
            res.append(start.lerp(target,t)+a*(length*curve))
        return res+[target]
    def free_target(self,start,guesses):
        # We select the least crowded terminal from competing outer buds. The trunk is not a symmetry axis.
        def merit(v):
            c=min(((v-q).length_squared for q in self.goals),default=10.)
            return min(c/self.scale**2,1.25)+unit(v-start).dot(self.light)*.135+.032*v.z
        best=max(guesses,key=merit);self.goals.append(best)
        return best
    def grow(self):
        U=self.R.uniform;g=self.R;s=self.s;h=self.h;rad=self.w*.5
        base=s.crown_base;age=limit(s.age/35,.4,1.6);lean=self.light*U(.12,.34)*min(rad,3.)*(.36 if self.leader else 1.)
        ca=s.branch_curvature;ang=U(0,tau)
        # Collar is fluted; centre line remains nearly vertical up to the first crotch.
        top=.91 if self.leader else .836
        main=[O.copy()]
        for t in [.015,.044,.082,.14,.19,base]+[base+(top-base)*j/14 for j in range(1,15)]:
            if t*h<=main[-1].z+.008:continue
            w=limit((t-.12)/.68)
            xy=(lean*w**1.6+az(ang+7*t+U(-.22,.22))*rad*.048*w+az(ang+13*t)*rad*.017*t)*ca
            main.append(xy+Z*(t*h))
        self.axis(main,s.trunk_radius,.031*h/10,0,-1,0.)
        # A few low roots run along the soil. No caps embedded at branch joints.
        for k in range(7):
            a=ang+tau*(k+U(-.25,.29))/7;d=az(a);r=s.trunk_radius
            end=d*r*U(2.35,3.75)*(age**.27)
            path=[d*.48*r+Z*(1.50*r),d*1.03*r+Z*(.60*r),d*1.56*r+Z*(.27*r),end.lerp(d*1.6*r,.3)+Z*.12*r,end]
            self.axis(path,r*U(.23,.40),.009,-1,0,0.)
        count=round((20 if s.form=='spire' else 16 if self.needle else 14)*s.branch_density)
        secondary=[]
        for i in range(count):
            f=(i+U(.0,.48))/count
            t=base+f*(top-base)
            p=next((j for j in range(len(main)-1) if main[j+1].z>=h*t),len(main)-2)
            a0=main[p].lerp(main[p+1],limit((t*h-main[p].z)/(main[p+1].z-main[p].z)))
            a=i*PHI+ang+U(-.345,.345)
            if self.needle:a+=.51*sin(i*1.719)
            outward=az(a);profit=1+.084*outward.dot(self.light)
            angle=limit(s.branch_angle+U(-12,10)-11*f,22,86)*pi/180
            # Mature broadleaf side limbs spread out, then turn upwards under light.
            if s.form=='spire':factor=(1-f)**.71*.88+.11
            elif self.leader:factor=1.03-.68*f**1.53
            elif s.form=='vase':factor=.89+.13*sin(f*4.34)-.31*f**2
            else:factor=1.0+.16*sin(f*4.5)-.32*f**2
            goal_r=factor*U(.52,.765)*profit
            length=goal_r*rad
            climb=length*(1/max(.1,math.tan(angle)))*.76
            if self.needle:climb=U(-.06,.115)*length+.018*h
            elif s.form=='vase':climb+=h*U(.045,.135)
            elif self.hang:climb+=h*.125
            else:climb+=h*U(.01,.067)
            if i in (0,3,5) and not self.leader:climb+=h*.082
            end=a0+outward*length+Z*min(h*(.853+.032*sin(a*3.4)-t),climb)
            r0=s.trunk_radius*U(.43,.64)*(1-.78*f)**.61
            if self.needle:r0*=.53
            if i==0 and not self.leader:r0*=1.15
            # A slight upwards initial collar tangent; shallow sag in the distal half.
            bias=(-.12 if not self.hang else .135) if not self.leader else -.076
            curve=self.bow(a0,end,Z*bias,.084,7)
            curve.insert(1,a0+unit(curve[1]-a0+Z*r0*.78)*min((curve[1]-a0).length*.42,r0*1.4))
            parent=self.axis(curve,r0,max(.011*s.height/10,r0*.157),1,0)
            nsec=(4 if self.needle else 5)+(1 if not self.leader and i<7 else 0)
            if s.form=='spire':nsec=4
            for j in range(nsec):
                f2=.32+.68*(j+U(.13,.85))/nsec if j!=nsec-1 else 1.
                p=at(curve,f2)
                sign=(-1 if (j+i)%2 else 1);shift=(U(.58,1.33)*sign if j<nsec-1 else U(-.28,.28))
                dr=az(a+shift);vert=U(.13,.92)
                if self.needle:vert=U(-.14,.26)
                if self.hang:vert=U(-.56,.73)
                if j==0 and not self.needle:vert+=.52
                k=rad*U(.26,.43)*factor**.68
                k*=1.04 if i<6 else .95
                v=unit(dr+Z*vert+self.light*.082)*k
                v.z=min(v.z,(.912+.047*sin(a*5.03)-.041*f2)*h-p.z)
                if s.form=='upright':v.z*=1.27
                b1=self.bow(p,p+v,(-.069 if not self.hang else .12)*Z,.094,4)
                b1.insert(1,p.lerp(b1[1],.295))
                r=r0*U(.29,.48)*(1.18-f2*.62)
                ii=self.axis(b1,max(.0105,r),.006*self.scale,2,parent,self.axes[parent].phase+U(-.07,.07))
                secondary.append((ii,a+shift,k,(i+j)%2))
        # Apical shoots close the tip of the main leader.
        for i in range(3):
            a=ang+i*PHI
            p=at(main,1-i*.024);v=az(a)*rad*U(.064,.217)+Z*h*(.949-p.z/h)
            ii=self.axis(self.bow(p,p+v,Z*(-.04),.08,4),.026*self.scale,.007*self.scale,2,0)
            secondary.append((ii,a,1.0*self.scale,i%2))
        for b,a,k,parity in secondary:
            limb=self.axes[b]
            for j in range(3):
                f=.37+.295*j+U(-.06,.04) if j<2 else 1.
                start=at(limb.points,f)
                sign=(-1 if (j+parity)%2 else 1)
                spread=a+U(.55,1.39)*sign if j<2 else a+U(-.33,.33)
                # Competing growth cones favour openings; leader and phototropic terms are deliberately independent.
                goals=[]
                for trial in range(3):
                    d=az(spread+U(-.53,.53))
                    rise=U(-.16,.92)
                    if self.needle:rise=U(-.22,.40)
                    if self.hang:rise=U(-1.9,-.16)
                    length=U(.49,.94)*self.scale*(.43+.41*min(k/self.scale,1.7))
                    growth=unit(d+Z*rise+self.light*.072)*length;growth.z=min(growth.z,h*(.936+.032*sin(a*2.12+j))-start.z)
                    goals.append(start+growth)
                end=self.free_target(start,goals)
                v=end-start
                path=self.bow(start,end,Z*(.18 if self.hang else -.067),.095,3)
                phase=limb.phase+U(-.073,.073)
                axis=self.axis(path,max(.006,min(limb.r0*.43,.015)),.0034*self.scale,3,b,phase)
                self.terminal(axis,phase,unit(v),spread)
    def terminal(self,axis,phase,tipdir,ang):
        s=self.s;g=self.R;U=g.uniform
        shoots=max(3,round(U(4.35,5.26)*s.leaf_density))
        material=g.choice(s.palette)
        pin=self.axes[axis];direction=unit(pin.points[-1]-pin.points[-2])
        for j in range(shoots):
            a=ang+j*PHI+U(-.54,.54)
            f=(j+.17)/shoots if j<shoots-1 else 1.
            p=at(pin.points,limit(.12+f*.86))
            d=unit(direction*.5+az(a)*U(.64,1.21)+Z*U(-.45,.97))
            if j==shoots-1:d=unit(tipdir+az(a)*.32+Z*(.20 if not self.hang else -.8))
            if self.hang:d=unit(d*U(.23,.68)-Z*1.1)
            elif self.needle:d=unit(az(a)*.7+direction*.67+Z*U(-.08,.37))
            phi=U(-1.16,1.16);t=spin(side(d),d,phi)
            scale=(.75+.25*self.scale)
            size=U(.79,1.27)*self.scale**.64*s.leaf_scale
            ratio=U(.75,1.09)
            if self.hang:size*=1.79 if s.species=='Willow' else 1.45;ratio*=.34 if s.species=='Willow' else .47
            if self.needle:size*=1.22;ratio*=.82
            if s.form=='spire':size*=.785
            if s.species in ('Kanzan','Yoshino'):size*=.925
            if p.z>self.h*.89:size*=.83
            tile=material if g.random()<.53 else g.choice(s.palette)
            priority=U(0,1)*.32+limit(math.hypot(p.x,p.y)/self.w*2)*.5+(.22 if j==shoots-1 else .0)
            spray=Spray(p,d,t,size,ratio,U(-.39,.39),tile,phase%1,axis,priority,g.randrange(1<<30))
            self.sprays.append(spray);self.bases[axis].append(spray)
        # An explicit last woody shoot with an attached apical bud.
        bud=self.bases[axis][-1]
        q=bud.base+bud.d*(.23*bud.length)
        ix=self.axis([bud.base,q],.0044*self.scale,.0019*self.scale,4,axis,phase)
        bud.branch=ix;bud.base=q

# --- Shared PBR and atlas -------------------------------------------------------
def material(role,folder):
    bark=role not in ('Canopy','Garden');name='V20 | '+role
    mats=bpy.data.materials
    if name in mats:return mats[name]
    m=mats.new(name);m.use_nodes=True
    nt=m.node_tree;nt.nodes.clear();join=nt.links.new
    def node(typ,x,y,label=''):
        n=nt.nodes.new(typ);n.location=(x,y);n.label=label;return n
    def tex(key,y,data=False):
        path=folder/key
        assert path.is_file(),path
        v=node('ShaderNodeTexImage',-1260,y,key)
        v.image=bpy.data.images.load(str(path),check_existing=True)
        v.image.colorspace_settings.name='Non-Color' if data else 'sRGB'
        if key.endswith('Base.png'):v.image.alpha_mode='STRAIGHT'
        v.interpolation='Linear'
        return v
    p=node('ShaderNodeBsdfPrincipled',60,200);out=node('ShaderNodeOutputMaterial',692,212)
    c=tex(role+('_Base.jpg' if bark else '_Base.png'),345)
    m.diffuse_color=lin((117,97,75) if bark else (73,120,56))
    n=tex(role+'_NormalGL.jpg',-440,True)
    b=node('ShaderNodeNormalMap',-466,-498,'MikkTSpace · +Y')
    b.inputs['Strength'].default_value=.81 if bark else .52
    join(n.outputs[0],b.inputs['Color']);join(b.outputs[0],p.inputs['Normal'])
    pack=tex(role+'_ORM.png',-40,True);split=node('ShaderNodeSeparateColor',-873,0,'AO | Roughness | Metallic')
    join(pack.outputs[0],split.inputs[0])
    join(split.outputs[1],p.inputs['Roughness']);join(split.outputs[2],p.inputs['Metallic'])
    ao=node('ShaderNodeMixRGB',-570,234,'Baked micro AO');ao.blend_type='MULTIPLY';ao.inputs[0].default_value=.65
    join(c.outputs[0],ao.inputs[1]);join(split.outputs[0],ao.inputs[2])
    tone=node('ShaderNodeObjectInfo',-885,736,'Instance')
    tint=node('ShaderNodeValToRGB',-628,710,'Sun vs shade');join(tone.outputs['Random'],tint.inputs[0])
    tint.color_ramp.elements[0].color=(.76,.84,.79,1)
    tint.color_ramp.elements[1].color=(1.17,1.08,.921,1)
    mul=node('ShaderNodeMixRGB',-297,362);mul.blend_type='MULTIPLY';mul.inputs[0].default_value=.81
    join(ao.outputs[0],mul.inputs[1]);join(tint.outputs[0],mul.inputs[2]);join(mul.outputs[0],p.inputs['Base Color'])
    p.inputs['Specular IOR Level'].default_value=.245 if bark else .165
    m['role']=role;m['workflow']='sRGB / NormalGL / R:occlusion G:roughness B:metallic'
    if bark:join(p.outputs[0],out.inputs[0])
    else:
        m.surface_render_method='DITHERED';m.use_backface_culling=False
        ac=node('ShaderNodeAttribute',-315,752,'Canopy volume · AO')
        ac.attribute_name='CrownLight'
        depth=node('ShaderNodeMixRGB',-81,531,'Per-bud attenuation');depth.blend_type='MULTIPLY';depth.inputs[0].default_value=1.
        join(mul.outputs[0],depth.inputs[1]);join(ac.outputs['Color'],depth.inputs[2]);join(depth.outputs[0],p.inputs['Base Color'])
        m['alpha_clip']=.34;m['thin_sheet']=True
        cmp=node('ShaderNodeMath',-332,30,'Alpha clip | 0.34');cmp.operation='GREATER_THAN';cmp.inputs[1].default_value=.34
        join(c.outputs[1],cmp.inputs[0])
        thick=tex(role+'_Thickness.png',-813,True)
        tv=node('ShaderNodeMath',-455,-886,'Translucent fraction');tv.operation='MULTIPLY_ADD'
        tv.inputs[1].default_value=-.17;tv.inputs[2].default_value=.277;join(thick.outputs[0],tv.inputs[0])
        tr=node('ShaderNodeBsdfTranslucent',47,-550,'Thin botanical tissue')
        join(depth.outputs[0],tr.inputs[0]);join(b.outputs[0],tr.inputs['Normal'])
        mix=node('ShaderNodeMixShader',329,-56);join(tv.outputs[0],mix.inputs[0]);join(p.outputs[0],mix.inputs[1]);join(tr.outputs[0],mix.inputs[2])
        cut=node('ShaderNodeMixShader',521,179);clear=node('ShaderNodeBsdfTransparent',240,442)
        join(cmp.outputs[0],cut.inputs[0]);join(clear.outputs[0],cut.inputs[1]);join(mix.outputs[0],cut.inputs[2]);join(cut.outputs[0],out.inputs[0])
    nt.nodes.active=c
    return m
SWATCHES=[(48,91,48),(81,118,51),(116,146,59),(142,169,82),(32,71,52),(56,105,73),(138,132,62),(184,171,61),(228,195,74),(195,104,122),(236,157,173),(253,201,207),(255,222,212),(242,188,187),(135,114,183),(168,147,221),(212,183,220),(155,71,38),(199,95,51),(90,126,48),(127,157,78),(69,101,39),(45,80,65),(70,102,64)]
def flatmat(i):
    n='V20 | Solid · %02d'%i
    if n in bpy.data.materials:return bpy.data.materials[n]
    m=bpy.data.materials.new(n);m.diffuse_color=lin(tuple(min(250,int(x*1.12+4)) for x in SWATCHES[i]));m.use_nodes=True
    p=next(a for a in m.node_tree.nodes if a.type=='BSDF_PRINCIPLED')
    p.inputs['Base Color'].default_value=m.diffuse_color;p.inputs['Roughness'].default_value=.69
    return m
def colortile(i,rnd):
    a=[(0,1,1,2),(1,2,2,3),(0,4,5,1),(6,7,8,7),(19,20,21,3),(19,20,5),(0,1,3,19),(22,23,4,5),(9,10,10,11,10,13,0),(11,12,13,12,12,1),(14,15,16,1,0),(17,18,18,0),(23,5,19,21),(8,8,7,1)][i]
    return rnd.choice(a)
def uvtex(tile,u,v):
    return ((tile%4+u)*.25,(3-tile//4+v)*.25)
class Surface:
    def __init__(self,tree,lod,atlas,solid=False):
        self.tree=tree;self.s=tree.s;self.level=lod;self.atlas=atlas;self.solid=solid
        self.v=[];self.n=[];self.w=[];self.f=[];self.uv=[];self.mi=[];self.tris=0
        self.paths={};self.rings={};self.seed=tree.s.seed
        self.cards=0;self.singles=0;self.spines={};self.contacts=[];self.buds=0;self.maxblade=0.;self.card_area=0.;self.card_alpha=0.
        self.wood()
        self.bark_tris=self.tris
        if solid:self.physical()
        else:self.leaves()
    def vert(self,p,n,w):
        i=len(self.v);self.v.append(tuple(p));self.n.append(tuple(n));self.w.append(w);return i
    def face(self,v,m,uv):
        self.f.append(v);self.mi.append(m);self.uv.extend(uv);self.tris+=len(v)-2
    def sway(self,p,order,phase,flutter=0.):
        h=limit((p.z/self.s.height-.036)/.964)
        if h<=0 or order<0:return (0.,0.,0.,0.)
        strength=self.s.wind_strength
        return (limit(strength*h**1.74),limit(strength*(.024,.20,.40,.69,.83,1.)[min(5,order)]*h**.70),limit(strength*flutter),phase%1.)
    def wood(self):
        L=self.level
        for i,a in enumerate(self.tree.axes):
            dep=a.depth
            if dep<0 and L>=2:continue
            if dep>4-L:continue
            if L==3 and dep==1 and a.r0<.019:continue
            pts=a.points;last=len(pts)-1
            rad=a.r0
            if dep==0:
                sides=[17,12,8,5][L]
                cap=[20,11,7,4][L]
            elif dep<0:sides=[7,4][L];cap=[4,2][L]
            elif dep==1:
                sides=max([6,5,4,3][L],min([10,7,5,3][L],int(4+rad*35)-L))
                cap=[8,5,3,2][L]
            elif dep==2:
                sides=5 if L==0 and rad>.029 else [4,3,3][L];cap=[5,3,2][L]
            elif dep==3:sides=3;cap=[3,1][L]
            else:sides=3;cap=1
            # Select longitudinal rings by chord error, preserving the collar and the base flare where visible.
            idx=[0,last]
            if L<=1 and dep in [0,1,2]:idx.insert(1,1)
            if dep==0 and L<2:idx.insert(2,2)
            if dep==0 and L>=2:idx.insert(1,3)
            while len(idx)<min(cap,last)+1:
                err=-1;best=None
                for j,k in zip(idx,idx[1:]):
                    for q in range(j+1,k):
                        er=(pts[q]-projected(pts[q],pts[j],pts[k])).length+.002*(k-j)
                        if er>err:err=er;best=q
                if best is None:break
                idx.append(best);idx.sort()
            path=[pts[j].copy() for j in idx]
            if dep>0:
                parent=self.paths[a.parent]
                path[0]=nearest(path[0],parent)
            if dep<0:path[-1].z=a.end
            self.paths[i]=path
            g=random.Random(a.seed);tilt=g.uniform(0,tau)
            lengths=[0.]
            for j in range(1,len(path)):lengths.append(lengths[-1]+(path[j]-path[j-1]).length)
            if lengths[-1]<.0001:continue
            prev=None
            tx=unit(path[1]-path[0]);u=spin(side(tx),tx,tilt);shift=g.random()*2
            # Parallel transport, modest corrugation at the base and variable radius along the branches.
            for j,q in enumerate(path):
                d=unit(path[min(j+1,len(path)-1)]-path[max(0,j-1)])
                u=unit(u-d*u.dot(d));b=unit(d.cross(u));v=lengths[j]/lengths[-1]
                r=a.end+(a.r0-a.end)*(1-v)**(.90 if dep<=0 else 1.13)
                here=[];nwind=self.sway(q,dep,a.phase)
                if dep>0 and j==0:
                    par=self.tree.axes[a.parent]
                    nwind=self.sway(q,par.depth,par.phase)
                if dep==0:r*=1+(.52 if L<=1 else .30)*math.exp(-q.z/max(.16,rad*1.28))
                elif dep>0 and j==0:r*=1.27
                for k in range(sides):
                    phi=k*tau/sides
                    dv=u*cos(phi)+b*sin(phi)
                    amp=.036 if dep!=0 else .036+.119*math.exp(-q.z/.46)
                    offset=r*(1+amp*(sin(phi*5+tilt+v*1.7)+.46*cos(phi*3+v*2.1)))
                    vtx=q+dv*offset
                    if dep<=0 and vtx.z<0:vtx.z=0.
                    n=unit(dv+d*min(.23,rad/lengths[-1]))
                    here.append(self.vert(vtx,n,nwind))
                if j:
                    # One continuous wrap at each circumference. The UV seam is not a normal seam.
                    unitv=max(.225,min(1.54,rad*tau*1.24))
                    lo=shift+lengths[j-1]/unitv;hi=shift+lengths[j]/unitv
                    for k in range(sides):
                        nn=(k+1)%sides;u0=k/sides;u1=(k+1)/sides
                        self.face((prev[k],prev[nn],here[nn],here[k]),0,((u0,lo),(u1,lo),(u1,hi),(u0,hi)))
                prev=here
        self.wood_tri=self.tris
    def pin(self,q):
        axis=q.branch
        while axis not in self.paths:axis=self.tree.axes[axis].parent
        return nearest(q.base,self.paths[axis]),axis
    def leafnormal(self,p,d):
        sn=unit(Vector((p.x,p.y,(p.z-self.s.height*.59)*1.18)))
        return unit(sn*.68+Z*.40+(d if d.z>=0 else -d)*.54)
    def card(self,q,seg,boost):
        g=random.Random(q.seed);L=self.level
        base,axis=self.pin(q)
        # A surviving bough reaches towards exactly the same outer shoots, not a decimated triangle soup.
        reach=boost
        if L>=2:reach=1.+(boost-1)*(.16 if self.tree.hang else .58 if L==3 else .76)
        aim=q.base+q.d*(q.length*reach)
        stem=aim-base
        if stem.length<.12:stem=q.d*.28
        length=stem.length;d=unit(stem);u=unit(q.width-d*q.width.dot(d))
        bend=unit(u.cross(d));wid=q.length*q.ratio*boost
        if L>1:wid*=1+(.045 if self.tree.hang else .081)*L
        tile=q.tile
        ring=self.atlas[str(tile)]['strips'][str(seg)]
        n0=self.leafnormal(base+stem*.5,bend)
        invert=bend.dot(n0)<0
        if invert:bend=-bend
        prev=None;centres=[]
        for j,(t,half) in enumerate(ring):
            if j==0:t=.013;half=min(.17,half) if seg>2 else half
            bow=sin(pi*t)*q.roll*.21*length
            center=base+stem*t+bend*bow+u*(.039*length*sin(pi*t)*cos(q.phase*tau))
            if j==0:center=base-stem*.003
            tangent=spin(u,d,t*q.roll)
            ids=[];uv=[]
            for a in (-1,1):
                p=center+tangent*(a*half*wid)
                normal=unit(n0+tangent*(.21*a)+d*(.23*t-.13))
                phase=q.phase+(.015 if j else .0)
                wind=self.sway(p,5,phase,t**1.25) if j else self.sway(base,self.tree.axes[axis].depth,self.tree.axes[axis].phase)
                ids.append(self.vert(p,normal,wind));uv.append(uvtex(tile,.5+a*half,t))
            if prev is not None:
                fi=(prev[0],prev[1],ids[1],ids[0]);fu=(prevuv[0],prevuv[1],uv[1],uv[0])
                if L<2:
                    # Lock the diagonal used for interpolation, independent of importer triangulation.
                    # This is exactly the same triangle budget as the bent strip of quads.
                    for order in ((0,1,2),(0,2,3)):
                        if invert:order=order[::-1]
                        self.face(tuple(fi[k] for k in order),1,tuple(fu[k] for k in order))
                else:self.face(fi[::-1] if invert else fi,1,fu[::-1] if invert else fu)
                self.card_area+=length*wid*(half+last_half)*(t-last_t)
            centres.append((t,half,ids));prev=ids;prevuv=uv;last_half=half;last_t=t
        if L<2:self.spines[q.seed]=centres
        if L<=1 and self.tris<([25950,9980][L]) and (self.tree.axes[q.branch].depth==4 or (L==0 and q.score>.57)):
            # Thin alpha-tested petioles can vanish below a pixel. Reinforce the exposed terminal spray
            # with a real triangular, tapered tie from the axis right through its first fork.
            tip=self.on_rib(q,.265 if L==0 else .235);v0=unit(tip-base)
            t0=side(v0);t1=unit(t0.cross(v0));aa=[]
            for pt,r0,ph in [(base,.0074 if L==0 else .0108,0.),(tip,.0039 if L==0 else .0056,.265)]:
                for j in range(3):
                    nr=t0*cos(tau*j/3)-t1*sin(tau*j/3)
                    wt=self.sway(pt,5 if ph else self.tree.axes[axis].depth,q.phase if ph else self.tree.axes[axis].phase,ph*.67)
                    aa.append(self.vert(pt+nr*r0,nr,wt))
            for j in range(3):
                k=(j+1)%3
                self.face((aa[j],aa[k],aa[3+k],aa[3+j]),0,((j*.06,.08),((j+1)*.06,.08),((j+1)*.06,.63),(j*.06,.63)))
            self.bark_tris+=6
        self.card_alpha+=length*wid*self.atlas[str(tile)]['area']
        self.cards+=1
    def on_rib(self,q,f):
        # Map the exact ABA fork of the painted twig back onto its bent leaf mesh, triangle by triangle.
        ring=self.spines[q.seed];rib=self.atlas[str(q.tile)]['rib']
        # Avoid the only near-cutoff texel row on the atlas's very thin needle stem.
        if q.tile==7 and .231<f<.247:f=.248
        y=(1-f)*512.
        for (ax,ay),(bx,by) in zip(rib,rib[1:]):
            if by<=y<=ay:break
        x=(ax+(bx-ax)*(ay-y)/max(ay-by,.001))/512.-.5
        for (l,w0,lo),(r,w1,hi) in zip(ring,ring[1:]):
            if l<=f<=r:break
        k=limit((f-l)/(r-l));rx=(1-k)*w0+k*w1
        # UV barycentrics in the *actual* triangles. A bilinear patch would miss a twisted
        # triangle by millimetres at the petiole. Retain the weights for final axis scaling.
        x=limit(x,-rx,rx);diag=-(1-k)*w0+k*w1
        if x>=diag:
            b=(x-diag)/(2*w0)
            ids=(lo[0],lo[1],hi[1]);weights=(1.-k-b,b,k)
        else:
            b=(x+rx)/(2*w1)
            ids=(lo[0],hi[1],hi[0]);weights=(1.-k,b,k-b)
        self.contact=(ids,weights,q.tile,x+.5,f)
        return sum((Vector(self.v[i])*a for i,a in zip(ids,weights)),Vector((0,0,0)))
    def blade(self,p,d,u,l,ratio,phase,flutter,g,tile=14,mat=1,flat=False):
        # Bent four-triangle individual leaf or a tapered pointed blade for the pure mesh viewport.
        normal=unit(u.cross(d));w=ratio*l*.5
        if normal.z<0:u=-u;normal=-normal
        n=self.leafnormal(p,normal)
        tip=p+d*l-normal*l*g.uniform(.05,.20)
        mid=p+d*(l*.49)
        nL=unit(n-u*.46);nR=unit(n+u*.46)
        idx=[]
        # The scanned leaf's petiole is offset to the right of its swatch centre.
        # Map the basal vertex onto solid tissue, not transparent gutter.
        root,apex=((.5,.11),(.5,.93)) if tile==15 else ((.594,.05),(.594,.943))
        row=[(p,n,root),(mid-u*w,nL,(.113,.5)),(tip,n,apex),(mid+u*w,nR,(.893,.50))]
        if not flat:row.append((mid+normal*l*.088,n,(.5,.5)))
        for k,(v,nv,uv) in enumerate(row):
            wind=self.sway(v,5,phase,flutter if k else .13)
            if k==0 and not self.solid:
                ids,wt,tag,cx,cy=self.contact
                self.contacts.append((len(self.v),ids,wt,tag,cx,cy,tile,root))
                wind=tuple(sum(a*self.w[i][ch] for i,a in zip(ids,wt)) for ch in range(4))
            idx.append(self.vert(v,nv,wind))
        for ii in (((0,3,2),(0,2,1)) if flat else ((0,3,4),(3,2,4),(2,1,4),(1,0,4))):
            self.face(tuple(idx[k] for k in ii),mat,[uvtex(tile,*row[k][2]) for k in ii])
        self.singles+=1;self.maxblade=max(l,self.maxblade)
    def leaves(self):
        L=self.level;g=random.Random(self.s.seed+4125)
        targets=[28100,10700,3890,912];hard=[29750,11800,4890,986]
        # Every eligible tip has a guaranteed survivor. Keep other shoots ordered by light and edge contribution.
        buckets=[sorted(grp,key=lambda q:-q.score) for grp in self.tree.bases.values() if grp]
        sweeps=[]
        for r in range(max(map(len,buckets))):
            layer=[x[r] for x in buckets if len(x)>r]
            sweeps.extend(sorted(layer,key=lambda q:-q.score))
        if L==3:
            by={}
            for x in sweeps:
                _,axis=self.pin(x)
                by.setdefault(axis,[]).append(x)
            # Stratify across primary branches rather than leaving empty sectors.
            sweeps=[q for i in range(max(map(len,by.values()))) for b in by.values() for q in b[i:i+1]]
        seg=[4,3,2,1][L]
        target=targets[L];reserve=[5800,1230,0,0][L]
        qty=min(len(sweeps),max(1,(target-reserve-self.tris)//(2*seg)))
        if L==0:qty=min(len(sweeps),(hard[L]-self.tris-2250)//8)
        if L==3:qty=min(258,qty)
        if L==1:qty=min(836,qty)
        boost=(len(sweeps)/max(qty,1))**.35
        for i,q in enumerate(sweeps[:qty]):
            if self.tris+2*seg+6>hard[L] and L<=1:break
            self.card(q,2 if L==3 and self.tris+2*(qty-i)<target-2 and i%3==0 else seg, min([1.13,1.26,1.53,1.93][L],boost))
        if L<=1:
            # The residual budget goes to actual curved perimeter leaves & double flowers.
            choices=list(sweeps[:self.cards]);qty=len(choices);g.shuffle(choices)
            for j in range(min(qty*2, max((target-self.tris)//4,40 if not L else 0))):
                if self.tris+4>hard[L]:break
                q=choices[j%len(choices)];base,idx=self.pin(q)
                f=g.uniform(.055,.30);d=unit(q.d*.42+q.width*g.choice([-1.,1.])+Z*g.uniform(-.35,.44))
                p=self.on_rib(q,f)
                flower=q.tile in (8,9) and g.random()<.78
                l=(g.uniform(.032,.057) if flower else g.uniform(.056,.116))*self.s.leaf_scale
                self.blade(p,d,spin(side(d),d,g.uniform(-.92,.92)),l,.98 if flower else (.19 if self.tree.hang or self.tree.needle else .72 if self.s.species in ('Ginkgo','Tallow','Maple') else .44),q.phase,1.,g,15 if flower else 14)
                self.buds+=int(flower)

    def physical(self):
        """Inspection mesh: deliberately no masked surfaces, even in Workbench / Material Color mode."""
        L=self.level;g=random.Random(self.s.seed+21875);s=self.s
        showy=s.species in ('Kanzan','Yoshino','Kawazu','Pendula','WhiteMagnolia','Crape','Bauhinia','Trumpet','Jacaranda')
        budget=[81200 if showy else 58400,21800 if showy else 19500,5280,1140][L]
        groups=[sorted(grp,key=lambda q:-q.score) for grp in self.tree.bases.values() if grp]
        ordered=[x[i] for i in range(max(map(len,groups))) for x in groups if i<len(x)]
        ns=[19,9,5,3][L]
        qty=min(len(ordered),(budget-self.tris)//(2*ns+2))
        if qty<1:return
        selected=ordered[:qty]
        if L==3:selected=ordered[:len(groups)][::2]+ordered[1:len(groups):2]
        for q in selected[:qty]:
            p,idx=self.pin(q);g=random.Random(q.seed)
            length=q.length*([.72,.68,.624,.46][L]);end=q.base+q.d*length
            e=unit(end-p);up=unit(q.width.cross(e));perp=unit(e.cross(up))
            if up.z<0:up=-up
            if L<4:
                t=[.0033,.005,.007,.012][L]*perp
                vi=[self.vert(v,up,self.sway(v,4,q.phase)) for v in [p-t,p+t,end+t*.36,end-t*.36]]
                self.face(tuple(vi),0,((.0,.0),(.017,.0),(.017,.81),(.0,.81)))
            for j in range(ns):
                f=(j+g.uniform(.42,.94))/ns;start=p.lerp(end,f)
                if j==ns-1:f=1.;start=end
                d=unit(spin(perp,e,PHI*j+q.roll)*g.uniform(.67,1.24)+e*g.uniform(.25,1.17)+Z*g.uniform(-.39,.59))
                if self.tree.hang:d=unit(d-Z*.75)
                u=spin(side(d),d,g.uniform(-1.32,1.32))
                shade=colortile(q.tile,g)
                if s.species=='Flame' and g.random()<.49:shade=g.choice([17,18])
                if s.species=='Crape' and shade in (9,10):shade=g.choice([9,9,15,16])
                fl=shade in (8,9,10,11,12,13,14,15,16,17,18)
                size=[.176,.263,.405,.594][L]*self.s.leaf_scale*g.uniform(.65,1.27)*(self.tree.scale**.46)
                if fl:size*=.84 if showy and L<2 else .76
                ratio=g.uniform(.52,.75) if not fl else g.uniform(.73,1.03)
                if self.tree.hang and not fl:ratio*=.49;size*=1.55
                if self.tree.needle:ratio*=.67;size*=1.21
                if s.species=='Ginkgo':ratio*=1.46
                if fl and L<=1 and (j%2==0 or (showy and not L and j%5==1)):
                    n=unit(d+Z*.33);w=unit(n.cross(u));a=unit(w.cross(n))
                    # Uneven five-sided cup, no regular polygons with visible corners in the render asset.
                    c=self.vert(start,n,self.sway(start,5,q.phase,.55));pet=[]
                    count=10 if (L==0 and showy and j%4==0) else 5
                    for k in range(count):
                        angle=k*tau/count+g.uniform(-.112,.112);out=w*cos(angle)+a*sin(angle)
                        l=(g.uniform(.32,.42) if count==10 and k%2==1 else g.uniform(.50,.62))
                        v=start+out*size*l+n*size*g.uniform(.16,.31)
                        pet.append(self.vert(v,unit(n+out*.33),self.sway(v,5,q.phase,.83)))
                    for k in range(count):
                        self.face((c,pet[(k+1)%count],pet[k]),shade+1,((.5,.5),(.22,.18),(.78,.23)))
                    self.buds+=1
                else:self.blade(start,d,u,size,ratio,q.phase,.88,g,14,shade+1,L>0 or j%4!=0)
                if self.tris>=budget:break
            if self.tris>=budget:break
    def commit(self,col,folder,ref=None):
        h=self.s.height;w=self.s.crown_width
        name=self.s.name+('_Solid' if self.solid else '_LOD')+str(self.level)
        verts=np.array(self.v,'f');bounds=np.stack([verts.min(0),verts.max(0)])
        if ref is None:
            v=(bounds[1]-bounds[0]);width=w/max(v[0],v[1]);s=np.array([width,width,h/v[2]]);ref=bounds*s;ref[0,2]=0.
        # Force identical bounds for all levels, including asymmetric crowns; keep the base and trunk calibre stable.
        scale=np.ones((2,3),'f');scale[:,:2]=ref[:,:2]/bounds[:,:2];scale[:,2]=h/max(.01,bounds[1,2])
        factor=np.where(verts<0,scale[0],scale[1])
        verts*=factor;verts[:,2]=np.maximum(verts[:,2],0.)
        if self.contacts:
            # Piecewise positive/negative bounds correction can shear a side branch.
            # A second evaluation keeps the contact exact after that transformation.
            for dst,ids,wt,*_ in self.contacts:
                verts[dst]=np.dot(wt,verts[list(ids)])
        normals=np.array(self.n,'f')/factor
        normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),.0001)
        me=bpy.data.meshes.new(name)
        mi=np.array(self.mi,'i')
        me.from_pydata(verts.tolist(),[],self.f)
        bark='Cherry' if self.s.species in ('Kanzan','Yoshino','Kawazu','Pendula','Crape') else 'Bark'
        me.materials.append(material(bark,folder))
        if self.solid:
            keys,mi=np.unique(mi,return_inverse=True)
            for j in keys[1:]:me.materials.append(flatmat(j-1))
        else:me.materials.append(material(atlas_name(self.s),folder))
        me.polygons.foreach_set('material_index',np.asarray(mi,'i').ravel())
        me.polygons.foreach_set('use_smooth',np.ones(len(self.f),bool))
        uv=me.uv_layers.new(name='UVMap')
        uv.uv.foreach_set('vector',np.array(self.uv,'f').ravel())
        vc=me.color_attributes.new(name='VC_Wind',type='FLOAT_COLOR',domain='POINT')
        vc.data.foreach_set('color',np.array(self.w,'f').ravel())
        if not self.solid:
            shade=me.color_attributes.new(name='CrownLight',type='BYTE_COLOR',domain='POINT')
            rad=np.linalg.norm(verts[:,:2],axis=1)/w
            zz=verts[:,2]/h
            occ=np.clip(.46+.50*zz**1.65+.29*rad+.065*np.sin(verts[:,0]*3.5+verts[:,2]*4.6)+.047*np.cos(verts[:,1]*4.6-verts[:,2]*1.4),.41,1.)
            rgba=np.column_stack([occ*.99,occ,occ*.97,np.ones(len(occ))])
            shade.data.foreach_set('color',np.array(rgba,'f').ravel())
            me.color_attributes.active_color_index=0
        me.update()
        me.normals_split_custom_set_from_vertices(normals.tolist())
        ob=bpy.data.objects.new(name,me);col.objects.link(ob)
        setattr(ob,'show_name',False)
        ob['V20_asset']=self.s.name;ob['V20_LOD']=self.level
        ob['V20_mode']='Workbench geometry' if self.solid else 'Game'
        ob['V20_param']=json.dumps(asdict(self.s),separators=(',',':'))
        ob['V20_foliage']=self.cards
        ob['V20_individual']=self.singles
        ob['V20_buds']=self.buds
        ob['V20_wood']=self.bark_tris
        ob['V20_proxyBladeMax']=self.maxblade
        ob['V20_estimatedCoverage']=round(float(self.card_alpha/max(.0001,self.card_area)),4)
        ob['V20_unit']='metre'
        ob['V20_screen_px']=[550,230,84,27][self.level]
        ob['V20_wind']='R sway | G bough | B flutter | A phase'
        me['V20_mode']=ob['V20_mode'];me['V20_asset']=self.s.name;me['V20_LOD']=self.level
        return ob,ref
def collision(tree,col):
    name=tree.s.name+'_Collision'
    # Grounded octagonal convex trunk only. Foliage is always non-colliding.
    r=tree.s.trunk_radius
    h=min(tree.h*.56,max(2.15,tree.h*tree.s.crown_base+.27))
    main=tree.axes[0].points
    xy=next(q for q in main if q.z>=h).xy
    top=Vector((xy.x,xy.y,h))
    seg=8;me=bpy.data.meshes.new(name)
    vs=[tuple(p0+az(tau*i/seg)*r*sc)for p0,sc in [(O,1.13),(top,.89)] for i in range(seg)]
    fs=[(i,(i+1)%seg,(i+1)%seg+seg,i+seg)for i in range(seg)]
    fs.extend([tuple(reversed(range(seg))),tuple(range(seg,2*seg))])
    me.from_pydata(vs,[],fs);me.update()
    ob=bpy.data.objects.new(name,me);col.objects.link(ob);ob['V20_asset']=tree.s.name
    ob['V20_mode']='Collision';ob['convex']=True
    ob.display_type='WIRE';ob.hide_render=True
    return ob
def build(collection,texture_folder,spec=TreeSpec(),*,solid=True,game=True,tiers=range(4)):
    """Generate a consistent 4-tier mesh set. Bake the 8-view representation after approval.
    Custom cultivars can be built with replace(presets()[0],seed=...,variant='C',height=..., ...).
    Please keep materials and candidate objects in separate source collections.
    """
    folder=Path(texture_folder)
    t=Habit(spec)
    atlas=json.loads((folder/(atlas_name(spec)+'.json')).read_bytes())
    obj={};ref=None
    for l in tiers:
        if game:
            surf=Surface(t,l,atlas)
            o,ref=surf.commit(collection,folder,ref);obj['L'+str(l)]=o
        if solid:
            surf=Surface(t,l,atlas,True)
            o,ref=surf.commit(collection,folder,ref);obj['S'+str(l)]=o
    if game:obj['Collision']=collision(t,collection)
    return obj
