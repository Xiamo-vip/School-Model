"""V20 | Hanjiang botanical borders. Five small families of true geometry.
Entry: build(collection, texture_root). Returns 10 ordered lists of two objects.
Near and far share the exact botanical seed and stem path. No images, shader
variants, drivers, simulation caches or operators outside the existing garden.
"""
from math import sin,cos,pi,tau,sqrt
from pathlib import Path
from mathutils import Vector
from meadow import _Patch,_vec,_materials,Z,GA
import bpy

SEEDS={'begonia':51071,'coreopsis':82472,'iris':62109,'miscanthus':72707,'salvia':10009}
LATIN={'begonia':'Begonia Semperflorens-Cultorum Group','coreopsis':'Coreopsis lanceolata',
       'iris':'Iris tectorum','miscanthus':'Miscanthus sinensis','salvia':'Salvia splendens'}


def _basis(up):
    u=up.orthogonal().normalized()
    return u,up.cross(u).normalized()


def _at(path,t):
    """Attach to the actual segments, never to an independently sampled curve."""
    t=min(1.,max(0.,t))*(len(path)-1)
    i=min(len(path)-2,int(t))
    return path[i].lerp(path[i+1],t-i)


class Border(_Patch):
    def __init__(self,seed,far):
        super().__init__(seed)
        self.far=far

    def vert(self,p,c,u,t,phase,flutter=0.):
        i=super().vert(p,c,u,t,phase,flutter)
        # The upper third of the coral swatch avoids the azalea stamen centre.
        if c==32:
            self.tex[i]=((512.+12.+232.*(.065+.87*u))/1024.,(12.+232.*(.682+.31*t))/1024.)
        elif c==21:
            self.tex[i]=(self.tex[i][0],1.-(759.-238.*(.320+.68*t))/1024.)
        return i

    def film(self,s,pts,width,c,ph,flower=False,camber=.07,twist=0.,asym=0.,flutter=.65):
        """Curved midrib and turned edges. Far substitutes a close cut curved strip."""
        if self.far:
            self.strip(pts,s,width,c,ph,flutter,twist,flower)
            return
        last=None
        n=len(pts)
        for i,(p,w) in enumerate(zip(pts,width)):
            t=i/(n-1)
            if not w:
                row=[self.vert(p,c,.5,t,ph,t*flutter)]
            else:
                along=(pts[min(i+1,n-1)]-pts[max(0,i-1)]).normalized()
                side=along.cross(s.cross(along)).normalized()
                side=side*cos(twist*t)+along.cross(side)*sin(twist*t)
                normal=side.cross(along)
                row=[]
                for j in (-1,0,1):
                    y=.5*j*w*(1.+j*asym*(1.-.48*t))
                    corner=p+side*y+normal*(abs(j)*w*camber)
                    row.append(self.vert(corner,c,.5+j*.5,t,ph,t*flutter))
            if last:
                for j in (0,1):
                    if len(last)==1:self.tri(last[0],row[j+1],row[j],flower)
                    elif len(row)==1:self.tri(last[j],last[j+1],row[0],flower)
                    else:
                        self.tri(last[j],last[j+1],row[j],flower)
                        self.tri(last[j+1],row[j+1],row[j],flower)
            last=row

    def heart(self,p,normal,rad,phase,c=23):
        """Pollen dome; use discs for florets, not dark dots on a plane."""
        u,v=_basis(normal)
        n=5 if self.far else 12
        center=self.vert(p+normal*rad*.66,c,.5,.5,phase,.38)
        rim=[]
        for j in range(n):
            a=tau*j/n
            face=u*cos(a)+v*sin(a)
            rim.append(self.vert(p+face*rad,c,.5+.44*cos(a),.5+.44*sin(a),phase,.34))
        for j in range(n):
            self.tri(center,rim[j],rim[(j+1)%n],True)
        if not self.far:
            for j in range(10):
                a=GA*j
                d=u*cos(a)+v*sin(a)
                t=.12+.68*sqrt(j/10.)
                start=p+rad*(d*t+normal*(.54*(1.-t)))
                self.strip([start,start+rad*(normal*.27+d*.23)],d.cross(normal),
                           [.26*rad,0.],24,phase,.5,0.,True)

    def slim(self,path,radius,ph,chart=3):
        if self.far:
            side=(path[-1]-path[0]).orthogonal().normalized()
            self.strip(path,side,[radius*3.15]*(len(path)-1)+[1.97*radius],chart,ph,.12,.72)
        else:
            self.stem(path,radius,ph,chart,.46)

    def broad(self,p,d,ll,w,phase,chart,tilt,drop,wave,oblique=0.):
        v=d.cross(Z)
        if oblique:
            wf=(.27,1.,.75,0.) if self.far else (.26,.845,.985,1.,.938,.759,.49,0.)
        else:
            wf=(.17,1.,.68,0.) if self.far else (.10,.82,1.,.68,0.)
        pts=[]
        for i,q in enumerate(wf):
            t=i/(len(wf)-1)
            pts.append(p+ll*(d*t+Z*(tilt*t-drop*t**2.19)+v*(wave*t*t+.117*oblique*sin(pi*t))))
        self.film(v,pts,[w*q for q in wf],chart,phase,False,.091,wave*1.83,oblique)


def begonia(m,k):
    """Compact fleshy axes. Oblique leaf blades, axillary cymes and unequal tepals."""
    r=m.rng;u=r.uniform;a0=u(0,tau)
    count=5+k
    for j in range(count):
        angle=a0+GA*j+u(-.13,.13)
        d=_vec(angle);side=d.cross(Z)
        phi=r.random()
        rho=sqrt((j+.18)/count)
        base=d*.029*rho-Z*.004
        ht=(.284-.020*k)*u(.92,1.08)*(1.-.26*rho*rho)
        reach=(.153+.015*k)*rho
        axis=[base+d*reach*t**1.39+Z*ht*t+side*.016*sin(pi*t) for t in (0.,.24,.44,.64,.81,.92,1.)]
        if m.far:
            for b in (1,3,5):axis[b]=axis[b-1].lerp(axis[b+1],.5)
        m.stem(axis[::2] if m.far else axis,.0047,phi)
        for i in range(5):
            ray=_vec(angle+pi*i+i*.53+u(-.21,.24))
            p=axis[1+i];scale=u(.86,1.13)*(1.-.075*i)
            q=p+scale*(ray*.035+Z*u(.009,.027))
            chart=r.choice((8,9,12))
            oblique=u(.17,.30)*(-1 if i%2 else 1)
            w=u(.077,.103)*scale
            code=(q,ray,u(.080,.113)*scale,w,phi,chart,u(.29,.60),u(.39,.62),u(-.18,.19),oblique)
            if not m.far:m.stem([p,q],.0016,phi,3,.31)
            if not m.far or i!=3:
                if m.far:
                    code=(p,ray,code[2]+.033,w*1.14,*code[4:])
                m.broad(*code)
        for b in range(2+int(j%3==0)):
            p=axis[-1-b]
            ray=_vec(angle+b*2.21)
            top=p+ray*u(.028,.050)+Z*u(.029,.050)
            m.slim([p,top],.00123,phi)
            up=(Z+ray*u(.41,1.18)+side*u(-.4,.4)).normalized()
            s,h=_basis(up)
            f=u(-pi,pi)
            radius=u(.018,.023)
            # Staminate flowers have one broad opposite pair and one narrow pair.
            n=5 if (j+b)%4==1 else 4
            for i in range(n):
                angle1=f+tau*i/n+u(-.04,.04)
                e=s*cos(angle1)+h*sin(angle1)
                rr=radius*u(.91,1.07)*(.84 if n==4 and i%2 else 1.)
                w=rr*(1.12 if n==5 else (.78 if i%2 else 1.47))
                curl=u(-.31,.26)
                wf=(.13,1.04,.61) if m.far else (.12,.69,.97,1.,.77,.36,0.)
                ts=(0.,.6,.98) if m.far else (0.,.31,.54,.73,.881,.973,1.)
                pts=[top+rr*(e*t+up*(.19*sin(pi*t)+(.13+curl)*t)) for t in ts]
                m.film(e.cross(up),pts,[w*z for z in wf],19 if k==0 else 27,phi,True,.095,curl)
            m.heart(top+up*radius*.09,up,radius*.277,phi)


def _ray(m,p,d,z,sz,width,bend,ph):
    side=d.cross(z)
    def tip(x,t):
        return p+sz*(d*t+z*(.142*sin(pi*t)+bend*t+.037*x*x))+side*x*.5*width
    if m.far:
        m.strip([tip(0,0.),tip(0,.59),tip(0,.98)],side,[.13*width,.95*width,.81*width],
                21,ph,.79,bend*.83,True)
        return
    a=m.vert(tip(0,0.),21,.5,0.,ph,.07)
    lo=m.vert(tip(-.69,.4),21,.12,.42,ph,.29)
    hi=m.vert(tip(.69,.4),21,.88,.42,ph,.29)
    m.tri(a,hi,lo,True)
    ring=[m.vert(tip(x,.764),21,.5+.48*x,.764,ph,.62) for x in (-1.,0.,1.)]
    m.tri(lo,hi,ring[1],True)
    m.tri(lo,ring[1],ring[0],True)
    m.tri(hi,ring[2],ring[1],True)
    # Four fine teeth on the expanded limb of each ray floret.
    lip=[]
    for i in range(9):
        x=-1.+i*.25
        y=.915+.084*(i%2)-.06*x*x
        lip.append(m.vert(tip(x*.979,y),21,.5+.479*x,y,ph,.79))
    for j in (0,1):
        a,b=ring[j:j+2]
        m.tri(a,b,lip[j*4+2],True)
        for i in range(4):
            t=i+j*4
            m.tri(a if i<2 else b,lip[t+1],lip[t],True)


def coreopsis(m,k):
    r=m.rng;u=r.uniform;a0=u(0,tau)
    count=7+k
    for j in range(count):
        a=a0+j*GA+u(-.24,.24)
        d=_vec(a);side=d.cross(Z);ph=r.random()
        rho=sqrt((j+.34)/count)
        base=d*.086*rho-Z*.003
        ht=(.51-.017*k)*u(.79,1.045)*(1.-.174*rho*rho)
        reach=u(.085,.169)*rho
        spine=[base+Z*ht*t+d*reach*t**1.22+side*.025*sin(t*pi) for t in (0.,.18,.36,.72,1.)]
        m.stem(spine,.00238,ph)
        for b in range(3):
            for v in (-1,1):
                ray=_vec(a+b*1.57+u(-.27,.28))*v
                p=spine[b]
                l=u(.070,.123)
                tilt=u(.64,1.06);w=u(.011,.021);drop=u(.34,.75)
                twist=u(-.33,.33)
                if m.far and b==2:continue
                if b==2:l*=.68
                ts=(0.,.53,1.) if m.far else (0.,.21,.49,.72,.89,1.)
                widths=(.003,w*1.27,0.) if m.far else (.002,w*.45,w,w*.96,w*.57,0.)
                m.strip([p+l*(ray*t+Z*(tilt*t-drop*t*t)) for t in ts],
                        ray.cross(Z),widths,12,ph,.81,twist)
                if not m.far and (b+j)%3==0:
                    for t in (-1.,1.):
                        d1=ray*.67+ray.cross(Z)*t*.52
                        p1=p+l*(ray*.21+Z*(tilt*.21-drop*.21**2))
                        m.strip([p1,p1+l*(d1*.26+Z*.21),p1+l*(d1*.57+Z*.27)],
                                d1.cross(Z),(.002,w*.68,0.),9,ph,.8)
        p=spine[-1]
        up=(Z+d*u(-.21,.52)+side*u(-.32,.26)).normalized()
        s,h=_basis(up)
        rr=u(.0238,.0298)
        for i in range(8):
            a1=a+i*tau/8+u(-.055,.055)
            e=s*cos(a1)+h*sin(a1)
            if not m.far:
                m.strip([p-up*.005,p+e*.004-up*.002,p+e*.007],e.cross(up),
                        [.002,.005,0],6,ph,.25)
            _ray(m,p,e,up,rr*u(.94,1.08),rr*u(.645,.779),u(-.165,.143),ph)
        m.heart(p+up*.0025,up,rr*.34,ph,22)


def iris(m,k):
    """Two-ranked, overlapping leaf fans and paired upper and lower floral trios."""
    r=m.rng;u=r.uniform;a0=u(0,tau)
    count=3+k
    for j in range(count):
        a=a0+j*GA
        d=_vec(a);side=d.cross(Z);ph=r.random()
        rho=sqrt((j+.33)/count)
        base=d*.091*rho-Z*.006
        angle=a+u(-1.,1.)
        edge=_vec(angle)
        for i in range(8):
            f=(i-3.5)/3.5;sf=abs(f)
            origin=base+edge*(f*.017)
            reach=f*u(.183,.256)
            blade=u(.439,.582)*(1.-.41*sf)
            curl=u(-.13,.13)
            w=u(.023,.041)
            tw=u(-.48,.48)
            if m.far and i in (2,6):continue
            ts=(0.,.65,.88,1.) if m.far else (0.,.22,.47,.65,.8,.93,1.)
            wf=(.9,1.08,.93,0.) if m.far else (.49,.85,.98,1.,.93,.61,0.)
            pts=[origin+edge*(reach*t**1.31)+side*(curl*blade*t*t)+Z*blade*(1.27*t-.27*t**2.14-.27*sf*t**2.8) for t in ts]
            # Partly in the plane of the fan. Midrib creases catch the sky.
            face=edge*.68+edge.cross(Z)*.73
            m.film(face,pts,[w*z for z in wf],6 if i%2 else 5,ph,False,.102,tw)
        height=u(.514,.599)*(1.-.101*rho)
        spine=[base+Z*height*t+d*.067*rho*t**1.7+side*.013*sin(pi*t) for t in (0.,.42,.73,.88,1.)]
        m.stem(spine,.0046,ph)
        for v in (-1.,1.):
            bridge=side*.62+d.cross(side)*.18
            low=spine[-2];top=spine[-1]
            m.strip([low,low.lerp(top,.61)+bridge*v*.024,top+bridge*v*.039+Z*.008],
                    d*v,(.006,.021,0.),9,ph,.48)
        p=spine[-1]
        up=(Z+d*u(-.14,.27)+side*u(-.14,.23)).normalized()
        s,h=_basis(up);rr=u(.061,.077)
        for i in range(3):
            a1=a+i*tau/3
            for upright in (False,True):
                theta=a1+(pi/3 if upright else 0.)+u(-.080,.082)
                e=s*cos(theta)+h*sin(theta)
                lateral=e.cross(up)
                if upright:
                    ts=(0.,.48,.88,1.) if m.far else (0.,.17,.35,.52,.73,.87,.965,1.)
                    wf=(.156,.47,.42,.11) if m.far else (.065,.14,.245,.39,.44,.385,.198,0.)
                    pts=[p+rr*(e*(.27*sin(pi*.92*t)+.08*t)+up*(.87*t-.081*t**2)) for t in ts]
                else:
                    ts=(0.,.41,.76,.96,1.) if m.far else (0.,.2,.36,.52,.69,.79,.875,.956,1.)
                    wf=(.13,.37,.73,.58,.11) if m.far else (.097,.141,.269,.487,.663,.698,.618,.397,0.)
                    pts=[p+rr*(e*(1.371*t-.455*t**3)+up*(.30*sin(pi*t)-.322*t*t)) for t in ts]
                col=26 if (upright and k==1) else 18
                m.film(lateral,pts,[rr*q for q in wf],col,ph,True,.095,u(-.26,.23),.031,.77)
                # A narrow white crested guide on each fall with a golden throat.
                if not upright:
                    stalk=[pts[i]+up*(.0013+.0009*sin(pi*t)) for i,t in enumerate(ts) if t<.8]
                    m.strip(stalk,lateral,[.005,.011,0.] if m.far else [.005,.008,.010,.009,0],20,ph,.6,.026,True)
                    if not m.far:
                        q=[x+up*.001 for x in stalk[:3]]
                        m.strip(q,lateral,[.003,.0038,0],24,ph,.58,.042,True)
                        for t in (.14,.29,.45,.54):
                            z=_at(stalk,t)
                            m.strip([z,z+up*.005+e*.003],lateral,[.006,0.],16,ph,.61,.02,True)
                    else:continue
                    a2=[p+rr*(e*t*.52+up*(.31*sin(pi*t*.72)+.113*t)) for t in (0.,.31,.59,.84,1.)]
                    m.strip(a2,lateral,(.004,.009,.013,.011,.005),26,ph,.58,.02,True)


def miscanthus(m,k):
    """Arcuate leaf fountains; branchlets carry physical pairs of fluffy spikelets."""
    r=m.rng;u=r.uniform;a0=u(0,tau)
    leaves=74+7*k
    for i in range(leaves):
        a=a0+GA*i+u(-.24,.24)
        d=_vec(a);s=d.cross(Z)
        rho=sqrt((i+.42)/leaves)
        base=d*.136*rho-Z*.009
        fl=u(-.32,.27)
        draw=u(.502,.656)*rho
        power=u(1.03,1.37)*(1.-.29*rho*rho)
        downward=u(.52,.94)*rho
        w=u(.015,.031)
        twist=u(-1.17,.96)
        ph=r.random()
        chart=r.choice((0,1,2,4,6,6,31,31))
        if m.far and i%3==1 and i<leaves-10:continue
        ts=(0.,.49,.74,1.) if m.far else (0.,.17,.37,.58,.78,.91,1.)
        widths=(.81,1.23,1.,0.) if m.far else (.42,.87,1.,.89,.77,.53,0.)
        pts=[base+d*draw*(.161*t+.84*t**2.14)+s*(fl*draw*t**1.97)
             +Z*power*(1.38*t-(.38+downward)*t**2.686) for t in ts]
        m.strip(pts,s,[w*z for z in widths],chart,ph,.89,twist)
    count=5+k
    for i in range(count):
        a=a0+i*GA+u(-.37,.37)
        d=_vec(a);s=d.cross(Z)
        rho=sqrt((i+.37)/count)
        p=d*.078*rho-Z*.006
        extent=u(.972,1.19)*(1.-.08*rho)
        ph=r.random()
        start=[p+d*.236*rho*t**1.57+Z*extent*t for t in (0.,.26,.64,.81,1.)]
        drift=u(.048,.112)+.071*rho
        rise=u(.239,.356)
        # Open inflorescence is a family of rising sub-curves, not intersecting cards.
        plume=[start[-1]+d*drift*(.67*t+.58*t*t)+Z*rise*(1.27*t-.27*t*t) for t in (0.,.285,.64,1.)]
        m.stem(start[::2] if m.far else start,.004,ph,7)
        m.slim(plume,.0021,ph,7)
        for b in range(12):
            t=(b+.34)/12
            sp=_at(plume,t)
            ray=_vec(a+GA*b)
            curl=u(-.33,.43)
            reach=u(.062,.094)*(1.-.67*t)
            length=u(.102,.154)*(1.-.55*t)
            stem=ray*reach+d*.032
            lean=ray.cross(Z)
            arc=[sp+stem*f**1.36+lean*curl*reach*f+Z*length*(1.55*f-.55*f*f)
                 for f in (0.,.31,.54,.81,1.)]
            if m.far:
                if b in (1,3,5,7):continue
                m.strip([arc[0],arc[2],arc[-1]],lean,[.005,.025,.003],16 if k==0 else 27,ph,.91,.46,True)
                continue
            m.strip(arc,lean,[.002,.011,.015,.009,0],7 if b%3==0 else (16 if k==0 else 27),ph,.87,.57,True)
            # Hairline glints are grouped in small sprays, not individual awn cylinders.
            for k2 in range(6):
                ray2=_vec(a+b*GA+k2*GA)
                q=(k2+.54)/6
                v=_at(arc,q)
                tip=v+stem*.243+ray2*(.024*(1.-q*.58))+Z*(.050-.017*q)
                dl=.0118 if k2%3 else .0076
                shade=16 if k2%2 else 27 if k else 16
                m.strip([v,v.lerp(tip,.4)+Z*.004,tip],ray2.cross(Z),[.0024,dl,0],shade,ph,.92,.51,True)


def _horn(m,p,d,length,ph,lift):
    """Scarlet tube with a hooded upper lip and smaller lower lip."""
    up=(Z*lift+d).normalized()
    side=d.cross(Z);rad=length*.156
    cap=side.cross(up).normalized()
    if m.far:
        m.strip([p,p+up*length*.59,p+up*length+Z*.004],side,[rad*.94,rad*2.5,rad*.68],
                32,ph,.72,.49,True)
        return
    root=m.vert(p,32,.5,.045,ph,.01)
    ring=None
    for f,r in ((.391,1.19),(.776,.795)):
        center=p+length*up*f+Z*.003*f*f
        row=[]
        for j in range(6):
            a=tau*((j%5)-1)/5.
            offset=cap*cos(a)+side*sin(a)
            row.append(m.vert(center+rad*r*offset,32,j/5.,f,ph,.58*f))
        for j in range(5):
            if ring is None:m.tri(root,row[j+1],row[j],True)
            else:
                m.tri(ring[j],ring[j+1],row[j],True)
                m.tri(ring[j+1],row[j+1],row[j],True)
        ring=row
    # Two curved lips grow directly out of the exposed rim of the tube.
    hood=[]
    for j in range(3):
        point=(p+up*length*(1.062+.088*(j==1))
               +rad*(cap*(1.07-.145*(j==1))+side*.515*(j-1)))
        hood.append(m.vert(point,32,.041+.145*j,.941+.051*(j==1),ph,.82))
    for j in range(2):
        m.tri(ring[j],ring[j+1],hood[j],True)
        m.tri(ring[j+1],hood[j+1],hood[j],True)
    lip=p+up*length*.963-cap*rad*.567
    lo=m.vert(lip+side*rad*.329,32,.632,.96,ph,.81)
    hi=m.vert(lip-side*rad*.374,32,.761,.958,ph,.81)
    m.tri(ring[3],ring[4],lo,True)
    m.tri(ring[4],hi,lo,True)


def salvia(m,k):
    """Decussate foliage and terminal whorls of short, two-lipped red flowers."""
    r=m.rng;u=r.uniform;a0=u(0,tau)
    count=5+k
    for j in range(count):
        a=a0+GA*j+u(-.32,.34)
        d=_vec(a);side=d.cross(Z);ph=r.random()
        rho=sqrt((j+.22)/count)
        p=d*.034*rho-Z*.005
        ht=(.361+.024*k)*u(.89,1.06)*(1.-.19*rho*rho)
        reach=.121*rho*(1.-.08*k)
        path=[p+d*reach*(1.62*t-.62*t*t)+Z*ht*t+side*.012*sin(pi*t)
              for t in (0.,.19,.44,.62,.82,1.)]
        if m.far:
            simplified=[path[0],path[2],path[5]]
            path=[_at(simplified,t) for t in (0.,.21,.50,.67,.84,1.)]
            m.stem(simplified,.00362,ph)
        else:m.stem(path,.0035,ph)
        for j2 in range(1,5):
            for s in (-1.,1.):
                e=_vec(a+pi*.5*j2+u(-.16,.13))*s
                at=path[j2]
                off=at+e*.018+Z*.011
                if not m.far:m.strip([at,off],e.cross(Z),(.0034,.0029),3,ph,.10,.11)
                size=u(.088,.118)*(1.-.101*j2)
                code=(8 if (j+j2)%2 else 9)
                tilt=u(.13,.51);drop=u(.29,.46);wave=u(-.16,.16)
                if m.far:
                    m.strip([at,at+e*size*.64+Z*size*.124,at+e*(size+.018)+Z*size*(tilt-drop)],
                            e.cross(Z),[.005,.80*size,0.],code,ph,.68,.18)
                else:
                    m.broad(off,e,size,size*.676,ph,code,tilt,drop,wave)
        rise=u(.129,.178)
        inflo=[path[-1],path[-1]+d*.027+Z*rise]
        m.stem(inflo,.0021,ph,7)
        for b in range(7):
            t=.04+.154*b
            s=_at(inflo,t)
            n=3 if b in (1,3) else 2
            for h in range(n):
                ray=_vec(a+b*pi*.5+tau*h/n+u(-.12,.12))
                l=u(.029,.036)*(1.-.50*t*t)
                lift=u(.42,.97)+.69*t
                if m.far and b in (1,3) and h==2:continue
                _horn(m,s,ray,l,ph,lift)


def _register(near,far):
    """Match all six extrema while preserving the ground origin at (0,0,0)."""
    ratios=[]
    for a,b in zip(zip(*near.pos),zip(*far.pos)):
        ratios.append((min(a)/min(b),max(a)/max(b)))
    far.pos=[tuple(c*ratios[i][int(c>=0.)] for i,c in enumerate(p)) for p in far.pos]


def build(collection,texture_root):
    """Use one shared Meadow atlas and the existing coral tile. Link, never select."""
    folder=Path(texture_root)
    mats={s:bpy.data.materials.get('MAT_Meadow_V20_'+s) for s in ('Ivory','Gold','Violet','Rose','Leaf')}
    if any(m is None or m.get('Meadow_Atlas')!=20 for m in mats.values()):mats=_materials(folder)
    coral=bpy.data.materials.get('V20_Shrub_Coral')
    if coral is None or coral.get('Hanjiang')!='Garden20':
        from shrub import _materials as shrub_material
        coral=shrub_material(folder)[4]
        for n in coral.node_tree.nodes:
            if n.type=='TEX_IMAGE' and n.image and not n.image.packed_file:n.image.pack()
    mats['Coral']=coral
    layout=[(begonia,'Rose'),(coreopsis,'Gold'),(iris,'Violet'),(miscanthus,'Ivory'),(salvia,'Coral')]
    result={}
    for fn,swatch in layout:
        name=fn.__name__
        for k in range(2):
            seed=SEEDS[name]+k*113
            group=[Border(seed,far) for far in (False,True)]
            for m in group:fn(m,k)
            _register(*group)
            stem='Meadow_'+name.capitalize()+'_'+'AB'[k]
            for j,m in enumerate(group):
                category=name+('_far' if j else '')
                obj=m.finish(stem+'_LOD'+str(j),category,collection,mats,swatch)
                obj['V20_cover']=category
                obj['V20_index']=k
                obj['V20_latin']=LATIN[name]
                obj['V20_stage']=j
                obj['V20_asset']=stem
                result.setdefault(category,[]).append(obj)
    return result
