"""Hanjiang V20 • dimensional, opaque understory.
build(collection, texture_root) produces three rooted pairs of near / distant shrub meshes.
Independent of active scene, mode, user selection and renderer. Distances in metres.
"""
from math import cos, sin, pi, tau, sqrt
from random import Random
from pathlib import Path
import bpy
from mathutils import Vector as V

Z = V((0,0,1))
PHI = pi*(3.-sqrt(5.))
WHITE = (1.,1.,1.)
SEEDS = {'hydrangea':6391,'loropetalum':7047,'croton':3053}
NAMES = {'hydrangea':'Hydrangea','loropetalum':'Loropetalum','croton':'Croton'}
# Workbench swatches; Blender and glTF PBR both use the shared maps * CrownLight instead.
SWATCHES = {
    'Stem':(.112,.064,.035), 'Broad':(.049,.118,.033),
    'Mist':(.255,.344,.642), 'Lilac':(.561,.277,.536),
    'Plum':(.098,.016,.039), 'Fringe':(.743,.043,.144),
    'Laurel':(.041,.122,.035), 'Ember':(.312,.087,.022)}
def clamp(x):
    return min(1.,max(0.,x))

def ray(a):
    return V((cos(a),sin(a),0))

def frame(d):
    u=d.cross(Z)
    if u.length_squared<.00001:
        u=d.orthogonal()
    u.normalize()
    return u,u.cross(d).normalized()

def gain(c,x):
    return tuple(clamp(t*x) for t in c)

def lerp(c,d,x):
    return tuple(a+(b-a)*x for a,b in zip(c,d))

def sample(path,t):
    x=clamp(t)*(len(path)-1)
    i=min(len(path)-2,int(x))
    return path[i].lerp(path[i+1],x-i)

def arc(a,b,h,n):
    return [a.lerp(b,j/n)+h*(4*(j/n)*(1-j/n)) for j in range(n+1)]

def atlas(tile,x,y):
    # Tile 13's pale outer tissue, never crossing its coloured central anthers.
    if tile==16:
        tile=13
        x=.712+.252*x
        y=.072+.856*y
    return ((256*(tile%4)+12+232*x)/1024,(256*(3-tile//4)+12+232*y)/1024)

def materials(texture_root):
    imgs=[]
    for file in ('Shrub_BC.jpg','Shrub_N.png','Shrub_ORM.png'):
        im=bpy.data.images.load(str((Path(texture_root)/file).resolve()),check_existing=True)
        im.colorspace_settings.name='sRGB' if 'BC' in file else 'Non-Color'
        imgs.append(im)
    gl=bpy.data.node_groups.get('glTF Material Output')
    if gl is None:
        gl=bpy.data.node_groups.new('glTF Material Output','ShaderNodeTree')
        gl.interface.new_socket(name='Occlusion',in_out='INPUT',socket_type='NodeSocketFloat')
    out={}
    for lab,swatch in SWATCHES.items():
        name='V20_Shrub_'+lab
        prev=bpy.data.materials.get(name)
        if prev and prev.get('Hanjiang')=='Blooms20':
            out[lab]=prev
            continue
        m=bpy.data.materials.new(name)
        m['Hanjiang']='Blooms20'
        m['VC_Wind']='R sway / G flex / B flutter / A phase; tint is CrownLight'
        m.use_nodes=True
        m.use_backface_culling=False
        m.diffuse_color=(*swatch,1.)
        nt=m.node_tree
        nt.nodes.clear()
        def new(t,x,y):
            k=nt.nodes.new('ShaderNode'+t)
            k.location=(x,y)
            return k
        link=nt.links.new
        bc,ng,orm=[new('TexImage',-990,y) for y in (370,-385,3)]
        for node,img in zip((bc,ng,orm),imgs):
            node.image=img
            node.label=img.name
        sep=new('SeparateColor',-628,5)
        normal=new('NormalMap',-618,-397)
        normal.inputs['Strength'].default_value=.67
        ao=new('Group',-400,63)
        ao.node_tree=gl
        shader=new('BsdfPrincipled',-110,270)
        result=new('OutputMaterial',580,275)
        link(ng.outputs[0],normal.inputs['Color'])
        link(normal.outputs[0],shader.inputs['Normal'])
        link(orm.outputs[0],sep.inputs[0])
        link(sep.outputs[0],ao.inputs['Occlusion'])
        link(sep.outputs[1],shader.inputs['Roughness'])
        link(sep.outputs[2],shader.inputs['Metallic'])
        if lab=='Stem':
            link(bc.outputs[0],shader.inputs['Base Color'])
            link(shader.outputs[0],result.inputs['Surface'])
        else:
            attr=new('Attribute',-702,590)
            attr.attribute_name='CrownLight'
            tint=new('MixRGB',-420,414)
            tint.blend_type='MULTIPLY'
            tint.inputs[0].default_value=1.
            link(bc.outputs[0],tint.inputs[1])
            link(attr.outputs['Color'],tint.inputs[2])
            link(tint.outputs[0],shader.inputs['Base Color'])
            sheet=new('BsdfTranslucent',49,-402)
            link(tint.outputs[0],sheet.inputs['Color'])
            link(normal.outputs[0],sheet.inputs['Normal'])
            mix=new('MixShader',332,265)
            mix.inputs[0].default_value=.18 if lab in ('Mist','Lilac','Fringe') else .098
            link(shader.outputs[0],mix.inputs[1])
            link(sheet.outputs[0],mix.inputs[2])
            link(mix.outputs[0],result.inputs['Surface'])
        out[lab]=m
    return out

class Garden:
    def __init__(self,key,index,far):
        self.kind=key
        self.index=index
        self.far=far
        self.seed=SEEDS[key]+index*1777
        self.r=Random(self.seed)
        self.h={'hydrangea':(.83,.74),'loropetalum':(.925,.71),'croton':(.98,1.19)}[key][index]
        self.v,self.faces,self.slots,self.uvs,self.wind,self.colors=[],[],[],[],[],[]
        self.sepal_seams=set()
        self.leaves=self.flowers=self.heads=0
        getattr(self,key)()

    def vertex(self,p,tile,u,v,phase,color=WHITE,f=0.,flutter=0.):
        i=len(self.v)
        self.v.append(tuple(p))
        self.uvs.append(atlas(tile,u,v))
        a=clamp((p.z-.05)/self.h)
        self.wind.append((a**1.42*.90,clamp(.48*a+f),clamp(flutter),phase%1.) if a>0 else (0.,0.,0.,phase%1.))
        self.colors.append((*color,1.))
        return i

    def facet(self,slot,*vertices):
        self.faces.append(vertices)
        self.slots.append(slot)

    def patch(self,slot,rows):
        # Rows transverse to growth. Collapsed terminal rows give single, tapered tips.
        for a,b in zip(rows,rows[1:]):
            if (len(a),len(b))==(2,3):
                self.facet(slot,a[0],a[1],b[1])
                self.facet(slot,a[1],b[2],b[1])
                self.facet(slot,a[0],b[1],b[0])
                continue
            if (len(a),len(b))==(3,2):
                self.facet(slot,a[0],a[1],b[0])
                self.facet(slot,a[1],b[1],b[0])
                self.facet(slot,a[1],a[2],b[1])
                continue
            for j in range(max(len(a),len(b))-1):
                if len(a)==1:
                    self.facet(slot,a[0],b[j+1],b[j])
                elif len(b)==1:
                    self.facet(slot,a[j],a[j+1],b[0])
                else:
                    self.facet(slot,a[j],a[j+1],b[j+1],b[j])

    def stem(self,path,r0,r1,phase):
        n=3 if self.far or r0<.0065 else 5
        prev=None
        u=None
        for i,p in enumerate(path):
            t=i/(len(path)-1)
            d=(path[min(i+1,len(path)-1)]-path[max(i-1,0)]).normalized()
            if u is None:
                u=frame(d)[0]
            else:
                u=(u-d*u.dot(d)).normalized()
            w=d.cross(u)
            radius=r0*(1-t)**1.25+r1*(1-(1-t)**1.25)
            ring=[]
            for j in range(n):
                a=tau*j/n
                # One seam is represented as a UV split, not as two coincident vertices.
                pos=p+radius*(u*cos(a)+w*sin(a))
                if i==0 and p.z==0:
                    pos.z=0.
                ring.append(self.vertex(pos,15,j/n,t,phase))
            if prev:
                for j in range(n):
                    k=(j+1)%n
                    self.facet(0,prev[j],prev[k],ring[k],ring[j])
            prev=ring

    def blade(self,p,d,length,fat,phase,seed,mode='broad',young=.5,outer=False):
        """Paired broad leaves, small alternate maroon leaves, or variegated rosettes."""
        self.leaves+=1
        r=Random(seed)
        d=d.normalized()
        cross,n=frame(d)
        roll=r.uniform(-.43,.43)
        cross=cross*cos(roll)+n*sin(roll)
        n=cross.cross(d).normalized()
        twist=r.uniform(-.37,.37)
        skew=r.uniform(-.074,.074)
        bow=r.uniform(.125,.202)
        half=.5*length*fat
        slot=1
        if mode=='broad':
            tile=r.choice((3,3,7)) if young<.78 else r.choice((3,7,5))
            col=gain((.77,1.,.96) if tile!=7 else (.50,.70,.73),r.uniform(.82,1.07))
            profile=(.29,.67) if self.far else (.135,.271,.406,.556,.733,.884)
            cols=(-1,1) if self.far else (-1,0,1)
            bow+=.065
        elif mode=='plum':
            tile=r.choice((7,4,7,6))
            plum=(.286,.023,.242) if not self.index else (.461,.034,.214)
            youngcol=(.91,.084,.394) if self.index else (.734,.051,.427)
            col=lerp(plum,youngcol,clamp((young-.59)*2.31))
            if r.random() < .19:
                col=lerp(col,(.183,.156,.148),.64*(1.-young))
            col=gain(col,r.uniform(.78,1.2))
            profile=(.52,) if self.far else ((.127,.277,.483,.693,.854) if outer else (.207,.483,.735))
            cols=(-1,1) if self.far else (-1,0,1)
            twist*=1.36
        else:
            tile=16
            slot=2 if (young<.52 and r.random()<.79) else 1
            # Mature lower leaves turn copper / red; young tips retain green and lemon.
            banks=(((.028,.131,.026),(.408,.496,.041)),((.027,.087,.028),(.813,.363,.034)),
                   ((.131,.025,.012),(.894,.113,.036)),((.047,.073,.019),(.704,.424,.049)),
                   ((.207,.033,.012),(.979,.275,.038)),((.049,.164,.031),(.604,.670,.041)))
            if slot==2:
                idx=r.choice((1,2,2,4) if self.index else (1,3,2,1))
            else:
                idx=r.choice((0,5,0,3) if young>.6 else (1,3,0))
            col,vein=banks[idx]
            col=gain(col,r.uniform(.61,1.12))
            vein=gain(vein,r.uniform(.65,.94))
            cols=(-1,0,1) if self.far else (-1,-.108,0,.108,1)
            profile=(.32,.702) if self.far else (.077,.204,.339,.497,.657,.799,.914)
            twist*=1.63
            bow+=.053
        rows=[]
        for j,t in enumerate((0.,*profile,1.)):
            cap=j==0 or j==len(profile)+1
            row=[]
            use_cols=(-1,1) if mode=='plum' and t!=.483 else cols
            for x in ((0.,) if cap else use_cols):
                at=t
                if mode=='broad':
                    width=(sin(pi*t)**.66)*(1.16-.36*t)
                    if not self.far and abs(x)>.9:
                        width*=1+.053*sin(2.92*j+3.02*x)
                elif mode=='plum':
                    width=sin(pi*t)**.68*(1.115-.199*t)
                else:
                    width=sin(pi*t)**.78*(.866+.232*t)
                    if not cap and not self.far:
                        at=t+abs(x)*.053
                        width*=1+.039*sin(j*2.784+2.4*x)
                bend=length*(4*bow*at*(1-at))
                offset=x*half*width
                fold=abs(x)*half*width*(.171+sin(3.99*at)*.046)
                blade=p+d*(at*length)+cross*(length*skew*sin(pi*at)+offset*cos(twist*at))
                blade+=n*(bend+offset*sin(twist*at)+fold)
                c=col
                if mode=='flame':
                    if cap:
                        c=lerp(col,vein,.50 if not j else .18)
                    elif x==0:
                        c=lerp(col,vein,.234 if self.far else .89)
                    elif abs(x)>.91:
                        c=lerp(col,vein,.018 if r.random()>.25 else .372)
                    else:
                        c=lerp(col,vein,r.choice((.006,.043,.075,.339)))
                c=gain(c,.68+.32*sqrt(at))
                v=self.vertex(blade,tile,.5+.485*x*width,at,phase,c,.24*at,.78*at**1.41)
                row.append(v)
            rows.append(row)
        self.patch(slot,rows)

    def pedicel(self,p,q,scale,phase,c):
        # The base is sunk into the supporting stem. The broad axis is perpendicular to p-q.
        u,n=frame((q-p).normalized())
        self.facet(1,self.vertex(p+u*scale,7,.45,.08,phase,c),
                     self.vertex(p-u*scale,7,.55,.08,phase,c),
                     self.vertex(q+n*scale*.27,7,.50,.92,phase,c))
    
    def button(self,p,d,u,w,radius,phase,tint,turn):
        # Small raised floral eye, not a flat centre painted on a large polygon.
        top=self.vertex(p+d*radius,16,.50,.50,phase,gain(tint,1.11),.039,.054)
        base=[]
        for j in range(3):
            t=turn+j*tau/3.
            v=p+(u*cos(t)+w*sin(t))*radius
            base.append(self.vertex(v,16,.5+.36*cos(t),.5+.28*sin(t),phase,tint,.024,.035))
        for j in range(3):
            self.facet(2,base[j],base[(j+1)%3],top)
    
    def corymb(self,tip,axis,radius,phase,seed):
        self.heads+=1
        rng=Random(seed)
        u,_=frame(axis)
        w=axis.cross(u)
        count=13 if self.far else 35
        angle=rng.random()*tau
        haze=rng.uniform(.035,.294)
        if self.index:
            hue=lerp((.672,.293,.737),(.937,.343,.496),rng.uniform(0.,1.))
        else:
            hue=lerp((.183,.381,.903),(.415,.263,.89),rng.uniform(0.,.82))
        hue=lerp(hue,(.852,.862,1.),haze)
        core=tip+axis*radius*.13
        for j in range(count):
            # Golden-angle samples on a slightly flattened, individually rippled floral dome.
            a=angle+PHI*j+rng.uniform(-.101,.101)
            h=1.-1.57*(j+.55)/count
            horiz=(u*cos(a)+w*sin(a))*sqrt(1.-h*h)
            normal=(horiz+axis*(1.33*h)).normalized()
            d=(normal+axis*rng.uniform(.028,.21)+u*rng.uniform(-.1,.1)).normalized()
            p=core+(horiz+axis*.738*h)*radius*rng.uniform(.932,1.03)
            s,_=frame(d)
            b=d.cross(s)
            # Four broad, slightly cupped sterile sepals around a raised centre.
            size=radius*(.711 if self.far else .413)*rng.uniform(.908,1.135)
            rot=rng.random()*tau
            tint=lerp(hue,(.785,.884,.95),rng.uniform(.0,.25))
            shade=rng.uniform(.79,1.095)
            center=self.vertex(p,13,.5,.5,phase,gain(tint,.89*shade))
            contour=[]
            span=2 if self.far else 7
            for k in range(4):
                growth=rng.uniform(.878,1.085)
                cupping=rng.uniform(.218,.419)
                for m in range(span):
                    if self.far:
                        x,amount=((0.,.46),(.5,1.))[m]
                    else:
                        x,amount=((0.,.223),(.095,.657),(.242,.891),(.405,.986),
                                  (.602,.973),(.778,.88),(.911,.628))[m]
                    v=rot+(k+x)*(pi/2)
                    lobewidth=amount*growth
                    tilt=amount*(cupping-.196*sin(pi*x)+.156*sin(v+rot))
                    pt=p+size*((s*cos(v)+b*sin(v))*lobewidth+d*tilt)
                    col=gain(tint,shade*(.615+.452*amount))
                    # Map each separate lobe to the unspotted half of the rebaked petal.
                    # This keeps the pale eye without painting azalea freckles on hydrangea.
                    uvangle=(x-.5)*2.31
                    contour.append(self.vertex(pt,13,.5+.468*amount*sin(uvangle),.5-.468*amount*cos(uvangle),
                                               phase,col,.12*lobewidth,.413*lobewidth))
            for k,vert in enumerate(contour):
                if (k+1)%span==0:
                    self.sepal_seams.add(len(self.faces))
                self.facet(2,center,vert,contour[(k+1)%len(contour)])
            self.pedicel(tip.lerp(p,.013),p,.002 if self.far else .00131,phase,(.75,.96,.631))
            self.flowers+=1

    def hydrangea(self):
        self.mats=('Stem','Broad','Lilac' if self.index else 'Mist')
        r=self.r
        heads=9 if self.index==0 else 8
        spread=(.394,.437)[self.index]
        first=r.uniform(0,tau)
        for i in range(heads+2):
            a=i*PHI+first+r.uniform(-.099,.099)
            radial=ray(a)
            side=ray(a+pi/2)
            t=sqrt((i+.43)/heads)
            phase=r.random()
            root=radial*r.uniform(.014,.082)
            z=self.h*(1.-.271*t*t+r.uniform(-.057,.052))
            end=radial*spread*t + Z*z
            end.y*=.866
            line=arc(root,end,radial*r.uniform(-.065,-.025)+side*r.uniform(-.05,.06),3)
            self.stem(line,.009,.0037,phase)
            loc=r.uniform(0,tau)
            for k in range(4):
                step=.275+k*(.169 if i<heads else .241)
                pt=sample(line,step)
                for sign in (1,-1):
                    f=ray(loc+pi/2*k+r.uniform(-.139,.139))*sign
                    direction=f+Z*r.uniform(-.355,.46-.19*(k==3))
                    self.blade(pt+f*.0022,direction,r.uniform(.158,.222),
                               r.uniform(.516,.671),phase,r.randrange(1<<30),'broad',step)
            shoot=sample(line,.347)
            side_tip=sample(line,.684)+ray(a+r.uniform(.649,1.578)*(-1)**i)*r.uniform(.125,.229)
            branch=arc(shoot,side_tip,Z*.018+radial*.018,2)
            self.stem(branch,.0047,.0024,phase)
            for k in range(2):
                pt=sample(branch,.50+.49*k)
                for sign in (1,-1):
                    f=ray(a+.9+k*1.62+r.uniform(-.184,.184))*sign
                    direction=f+Z*r.uniform(-.218,.621)
                    self.blade(pt+f*.0014,direction,r.uniform(.129,.181),
                               r.uniform(.527,.671),phase,r.randrange(1<<30),'broad',.38+.39*k)
            if i<heads:
                axis=(Z+radial*r.uniform(.157,.49)+side*r.uniform(-.19,.19)).normalized()
                self.corymb(end,axis,r.uniform(.081,.109),phase,r.randrange(1<<30))

    def fringe(self,pos,d,phase,seed):
        self.heads+=1
        r=Random(seed)
        t0=r.random()*tau
        s,_=frame(d)
        w=d.cross(s)
        for j in range(1 if self.far else 3):
            a=t0+tau*j/3
            side=s*cos(a)+w*sin(a)
            normal=(d+side*.74).normalized()
            base=pos if self.far else pos+normal*r.uniform(.007,.013)
            u,_=frame(normal)
            z=normal.cross(u)
            if not self.far:
                self.pedicel(pos,base,.0014,phase,(.586,.13,.167))
                self.button(base,normal,u,z,.0032,phase,(.966,.417,.209),a)
            for k in range(4):
                turn=a+pi*.5*k+r.uniform(-.22,.22)
                out=u*cos(turn)+z*sin(turn)
                tangent=normal.cross(out)
                length=r.uniform(.038,.058)*(1.314 if self.far else 1.)
                wide=r.uniform(.0024,.00394)*(2.82 if self.far else 1.)
                start=r.uniform(0,tau)
                spin=r.uniform(-1.185,1.185)
                rows=[]
                for t in ((0.,.599,1.) if self.far else (0.,.221,.528,.821,1.)):
                    mid=base+out*(.00069+.78*t*length)+normal*((.82*t-.351*t*t)*length)
                    mid+=tangent*length*.099*(sin(start+6.94*t)-sin(start))*t
                    mid-=Z*(.319*length*t**3)
                    folded=tangent*cos(spin*t)+normal*sin(spin*t)
                    row=[]
                    for x in ((0,) if t in (0.,1.) else (-1,1)):
                        p=mid+folded*wide*x
                        c=lerp((.539,.012,.076),(.975,.162,.319),t**.7)
                        row.append(self.vertex(p,16,.5+.47*x,t,phase,c,.34*t,.86*t))
                    rows.append(row)
                self.patch(2,rows)
            self.flowers+=1
    
    def loropetalum(self):
        self.mats=('Stem','Plum','Fringe')
        r=self.r
        n=13
        origin=r.uniform(0,tau)
        for i in range(n):
            t=sqrt((i+.42)/n)
            a=i*PHI+origin+r.uniform(-.197,.197)
            v=ray(a)
            u=ray(a+pi/2)
            phase=r.random()
            spread=(.553,.749)[self.index]
            start=v*r.uniform(.008,.097)
            end=v*(spread*t)+Z*(self.h*(1.-.551*t*t)*r.uniform(.913,1.068))
            end.y*=.839
            arch=u*r.uniform(-.083,.083)+v*r.uniform(-.093,.004)+Z*(.147*t)
            line=arc(start,end,arch,3)
            self.stem(line,.0098,.0019,phase)
            shoots=[(line,a,.471)]
            kmax=3+(i+1)%2
            for j in range(kmax):
                location=.259+.58*(j+.4)/kmax
                shoot=sample(line,location)
                b=a+(-1)**(i+j)*r.uniform(.724,1.79)
                f=ray(b)
                tip=sample(line,min(.99,location+.219))+f*r.uniform(.135,.274)+Z*r.uniform(-.031,.089)
                section=arc(shoot,tip,Z*r.uniform(.031,.109)+ray(b+pi/2)*r.uniform(-.036,.036),2)
                self.stem(section,.0043,.0013,phase)
                shoots.append((section,b,.04))
            for branch,angle,offset in shoots:
                amount=15
                stagger=r.random()*tau
                for j in range(amount):
                    age=j/(amount-1)
                    t0=offset+(1.-offset)*age
                    deg=stagger+j*PHI+r.uniform(-.139,.136)
                    point=sample(branch,t0)
                    along=(sample(branch,t0+.051)-sample(branch,t0-.051)).normalized()
                    leafdir=ray(deg)+along*(.44+.45*age)+Z*r.uniform(-.335,.257)
                    length=r.uniform(.071,.104)*(1.397 if self.far else 1.)*(1.07-.207*age)
                    fat=r.uniform(.48,.641)*(1.272 if self.far else 1.)
                    seed=r.randrange(1<<30)
                    if not self.far or j in (0,2,4,7,9,12,14):
                        self.blade(point+ray(deg)*.00071,leafdir,length,fat,phase,seed,'plum',age,age>.68)
                if r.random()<.645:
                    axis=(ray(angle)+Z*r.uniform(.213,1.42)).normalized()
                    self.fringe(branch[-1],axis,phase,r.randrange(1<<30))
    
    def croton_tip(self,p,d,phase,angle):
        # The emerging folded blade covers the stem apex, with a much narrower profile.
        self.leaves+=1
        u,n=frame(d)
        rows=[]
        for t in ((0.,.53,1.) if self.far else (0.,.167,.439,.717,.91,1.)):
            mid=p+d*(.119*t-.005)+n*.013*sin(t*pi)+u*.011*t*t*sin(angle)
            row=[]
            columns=(0.,) if t in (0.,1.) else ((-1,0,1) if t==.439 else (-1,1))
            for x in columns:
                q=mid+u*.012*sin(t*pi)*x+n*.004*sin(t*pi)*abs(x)
                c=lerp((.113,.166,.023),(.266,.419,.059) if x else (.538,.565,.113),t)
                row.append(self.vertex(q,16,.5+.4*x,t,phase,c,.074*t,.392*t))
            rows.append(row)
        self.patch(1,rows)

    def croton(self):
        self.mats=('Stem','Laurel','Ember')
        r=self.r
        n=9
        origin=r.uniform(0,tau)
        for i in range(n):
            t=sqrt((i+.27)/n)
            a=i*PHI+origin+r.uniform(-.148,.148)
            v=ray(a)
            u=ray(a+pi/2)
            phase=r.random()
            start=v*r.uniform(.01,.079)
            end=v*(.389*t)+Z*(self.h*(1.-.439*t*t)*r.uniform(.938,1.066))
            end.y*=.893
            stem=arc(start,end,u*r.uniform(-.055,.055)-v*.036,3)
            self.stem(stem,.014,.0039,phase)
            shoots=[stem]
            for j in range(2):
                origin_t=.267+.23*j
                shoot=sample(stem,origin_t)
                f=ray(a+r.uniform(.73,1.47)*(-1)**(j+i))
                tip=sample(stem,origin_t+.279)+f*r.uniform(.126,.196)+Z*r.uniform(-.009,.084)
                branch=arc(shoot,tip,f*.024+Z*.017,2)
                self.stem(branch,.0054,.0028,phase)
                shoots.append(branch)
            for path in shoots:
                turn=r.random()*tau
                self.croton_tip(path[-1],(Z+ray(turn)*.524).normalized(),phase,turn)
                for j in range(8):
                    age=j/7
                    t0=(.624+.376*age) if path is stem else (.197+.803*age)
                    along=ray(turn+PHI*j+r.uniform(-.121,.121))
                    d=along+Z*(-.613+1.66*age**1.64+r.uniform(-.13,.168))
                    size=r.uniform(.202,.302)*(1.032-.244*age**2)
                    width=r.uniform(.267,.356) if self.index else r.uniform(.189,.274)
                    seed=r.randrange(1<<30)
                    if not self.far or j not in (1,5):
                        self.blade(sample(path,t0)+along*.001,d,size*(1.106 if self.far else 1.),
                                   width*(1.203 if self.far else 1.),phase,seed,'flame',age)

    def bounds(self):
        return [(min(dim),max(dim)) for dim in zip(*self.v)]

    def write(self,collection,mats,target=None):
        if target:
            dims=self.bounds()
            factors=[tuple(b/a if abs(a)>1.e-8 else 1. for a,b in zip(now,goal))
                     for now,goal in zip(dims,target)]
            self.v=[tuple(x*factors[j][int(x>0)] for j,x in enumerate(p)) for p in self.v]
        name='Shrub_%s_%s'%(NAMES[self.kind],chr(65+self.index))
        label=name+'_LOD%d'%int(self.far)
        me=bpy.data.meshes.new(label)
        me.from_pydata(self.v,[],self.faces)
        for key in self.mats:
            me.materials.append(mats[key])
        me.polygons.foreach_set('material_index',self.slots)
        me.polygons.foreach_set('use_smooth',[True]*len(self.faces))
        uv_layer=me.uv_layers.new(name='UVMap')
        uv=[]
        for f_index,(f,slot) in enumerate(zip(self.faces,self.slots)):
            # A single continuous stem mesh, with a proper per-corner UV split.
            wrap=slot==0 and self.uvs[f[1]][0]<self.uvs[f[0]][0]
            for k,i in enumerate(f):
                x,y=self.uvs[i]
                if wrap and k in (1,2):
                    x+=232/1024
                if k==2 and f_index in self.sepal_seams:
                    x=.75-x
                uv.extend((x,y))
        uv_layer.uv.foreach_set('vector',uv)
        for attribute,values in [('CrownLight',self.colors),('VC_Wind',self.wind)]:
            stream=me.color_attributes.new(name=attribute,type='FLOAT_COLOR',domain='POINT')
            stream.data.foreach_set('color',[v for rgba in values for v in rgba])
        me.update()
        ob=bpy.data.objects.new(label,me)
        collection.objects.link(ob)
        ob['V20_asset']=name
        ob['V20_LOD']=int(self.far)
        ob['V20_index']=self.index
        ob['V20_cover']=self.kind+('_far' if self.far else '')
        ob['V20_group']=self.kind
        ob['V20_mode']='Game'
        ob['V20_seed']=self.seed
        ob['V20_leaves']=ob['V20_individual']=self.leaves
        ob['V20_blossoms']=self.flowers
        ob['V20_heads']=self.heads
        ob['V20_foliage']=0
        ob['V20_unit']='m'
        return ob

def build(collection,texture_root):
    """Build 3 species × A/B × LOD0/LOD1. Link the returned meshes for instancing."""
    mats=materials(texture_root)
    bank={}
    for key in NAMES:
        bank[key]=[]
        bank[key+'_far']=[]
        for i in range(2):
            near=Garden(key,i,False)
            far=Garden(key,i,True)
            bank[key].append(near.write(collection,mats))
            bank[key+'_far'].append(far.write(collection,mats,near.bounds()))
    return bank
