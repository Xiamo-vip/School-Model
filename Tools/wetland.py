
"""Hánjiāng V20 / Acorus calamus. Riparian fans in metric units.
Shared Meadow PBR; opaque, two-sided blades. build(collection, texture_root)
adds four untransformed prototypes, with no scene-wide edits or operators.
"""
from math import sin,cos,tau,pi
from pathlib import Path
import bpy
from meadow import _Patch,_vec,Z,GA

SEEDS=(66717,21803)
FANS=((10,9,10,8,9,9),(9,8,9,8,9,8,7))


def _blade(m,fan,pos,n,far):
    r=m.rng;R=r.uniform
    origin,axis,side,ht,phase,wind=fan
    f=2.*(pos+.5)/n-1.
    age=abs(f)
    sense=-1 if f<0 else 1
    layer=1 if pos%2 else -1
    start=origin+axis*(f*.032)+side*(layer*.0058)
    # A two-ranked fan has older arching leaves outside and stiff new ones inside.
    height=ht*R(.875,1.026)*(1.-.223*age**1.6)
    reach=(.062+.322*age**1.37)*R(.65,1.20)
    horizontal=(axis*sense+side*R(-.24,.24)).normalized()
    bend=R(-.091,.088)
    sag=(.035+.53*age**2.63)*R(.73,1.23)
    roll=R(-1.07,1.02)
    orient=R(.34,.95)*layer
    width=R(.0125,.0211)*(1.10-.174*age)
    chart=r.choice((0,1,2,6,31,31)) if age>.72 else r.choice((5,5,6,6,1,0,0,6))
    edgephase=R(0.,tau)
    if age>.832 and r.random()<.143:chart=4
    def arc(t):
        q=height*t*(1.-sag*t**2.644)
        drift=wind*t**2.1+side*(bend*sin(pi*t*.817)*t)
        return start+drift+horizontal*(reach*(.146*t+.854*t**1.96))+Z*q
    if far:
        ts=(0.,.395,.699,.871,1.)
        widths=(.74,1.10,1.012,.708,0.)
    elif age>.68:
        # For heavy outer leaves spend the silhouette budget along the bent tip,
        # rather than across the rib where a 1.5 cm blade has little visual width.
        ts=(0.,.159,.309,.462,.573,.674,.752,.808,.861,.912,.962,1.)
        widths=(.523,.897,.996,1.,.961,.915,.841,.77,.647,.495,.244,0.)
    else:
        ts=(0.,.159,.336,.551,.731,.896,1.)
        widths=(.523,.897,1.,.968,.882,.604,0.)
    path=[arc(t) for t in ts]
    last=None
    for i,(p,t,fac) in enumerate(zip(path,ts,widths)):
        if i==len(path)-1:
            tip=m.vert(p,chart,.5,1.,phase,.887)
            for j in range(len(last)-1):
                m.tri(last[j],last[j+1],tip)
            break
        along=(path[i+1]-path[max(0,i-1)]).normalized()
        theta=orient+roll*(.12*t+.88*t*t)
        vector=axis*cos(theta)+side*sin(theta)
        edge=along.cross(vector.cross(along)).normalized()
        norm=edge.cross(along)
        row=[]
        for x in ((-1.,1.) if far or age>.68 else (-1.,0.,1.)):
            # Shallow V cross-section with a raised central vein and undulating margins.
            wave=.036*sin(8.8*t+edgephase+x)*abs(x)
            v=width*fac*((x*.5+wave)*edge+((1.-abs(x))*.128+wave*.47)*norm)
            pos3=p+v
            row.append(m.vert(pos3,chart,.5+.492*x,t,phase,.887*t**1.46))
        if last:
            for j in range(len(row)-1):
                m.tri(last[j],last[j+1],row[j])
                m.tri(last[j+1],row[j+1],row[j])
        last=row


def _flag(m,fan,far):
    """The spadix branches off obliquely. It isn't a reed's terminal plume."""
    p,axis,side,ht,ph,wind=fan
    r=m.rng;R=r.uniform
    d=axis*(-1. if r.random()<.5 else 1.)
    a=p+side*.012
    b=a+Z*(ht*R(.48,.563))+d*R(.025,.073)+wind*.24
    stalk=[a,b] if far else [a,a.lerp(b,.387)-d*.009,a.lerp(b,.715)-d*.008,b]
    m.stem(stalk,.0054,ph,31,.173)
    h=R(.301,.389)
    ts=(0.,.696,1.) if far else (0.,.227,.417,.622,.791,.901,1.)
    widths=(.013,.012,0.) if far else (.012,.014,.0139,.0126,.010,.0069,0.)
    # A leaf-like spathe continues the visual line of the peduncle.
    m.strip([b+Z*h*t+wind*.52*t-d*(.058*t*t) for t in ts],
            (d*.41+side*.91).normalized(),widths,1,ph,.67,.62)
    direction=(d*R(.62,1.12)+side*R(-.15,.15)+Z).normalized()
    length=R(.057,.080);rad=R(.0057,.0072)
    if far:
        m.strip([b,b+direction*(.49*length),b+direction*length],
                side,(rad*1.83,rad*2.30,0.),4,ph,.12,.44)
        return
    u=direction.cross(side).normalized()
    v=direction.cross(u).normalized()
    last=None
    for i,(t,scale) in enumerate(((0.,.55),(.21,1.),(.766,.84),(.947,.53))):
        center=b+direction*(t*length)+Z*(.0019*sin(pi*t))
        row=[]
        for j in range(6):
            q=tau*(j%5)/5.
            p1=center+rad*scale*(cos(q)*u+sin(q)*v)
            row.append(m.vert(p1,4,j*.2,t,ph,.13*t))
        if last:
            for j in range(5):
                m.tri(last[j],last[j+1],row[j])
                m.tri(last[j+1],row[j+1],row[j])
        last=row
    tip=m.vert(b+length*direction,4,.5,1.,ph,.13)
    for j in range(5):m.tri(last[j],last[j+1],tip)


def _grow(k,far):
    m=_Patch(SEEDS[k])
    R=m.rng.uniform
    az=R(0,tau);fans=FANS[k]
    # One consolidated root zone, offset from the origin by at most 0.291 m.
    # Distinct leaning axes stop separate fans from reading as a radial pinwheel.
    drift=_vec(az+.84)*(.048 if k==0 else .077)
    for j,count in enumerate(fans):
        angle=az+GA*j+R(-.26,.26)
        extent=R(.208,.291) if j>0 else .01
        p=_vec(angle)*extent-Z*.008
        d=_vec(angle+R(-.65,.65))
        side=Z.cross(d)
        ht=R(.732,.903) if j>0 else (.938 if k==0 else .904)
        fan=(p,d,side,ht,m.rng.random(),drift)
        for i in range(count):_blade(m,fan,i,count,far)
        if j in ((1,3) if k==0 else (1,3,5)):_flag(m,fan,far)
    return m


def build(collection,texture_root):
    """Four origin-matched prototypes. One shared material, zero alpha planes."""
    mat=bpy.data.materials.get('MAT_Meadow_V20_Leaf')
    if mat is None or mat.get('Meadow_Atlas')!=20:
        from meadow import _materials
        mat=_materials(Path(texture_root))['Leaf']
    out={'acorus':[],'acorus_far':[]}
    for k in range(2):
        near=_grow(k,False);far=_grow(k,True)
        ratios=[(min(a)/min(b),max(a)/max(b)) for a,b in zip(zip(*near.pos),zip(*far.pos))]
        far.pos=[tuple(x*ratios[i][int(x>=0)] for i,x in enumerate(p)) for p in far.pos]
        stem='Meadow_Acorus_'+'AB'[k]
        for j,mesh in enumerate((near,far)):
            key='acorus_far' if j else 'acorus'
            ob=mesh.finish(stem+'_LOD'+str(j),key,collection,{'Leaf':mat})
            for label,value in {'V20_cover':key,'V20_index':k,'V20_latin':'Acorus calamus',
                                'V20_asset':stem,'V20_stage':j,'V20_fans':len(FANS[k]),
                                'V20_blades':sum(FANS[k]),'V20_spadices':2+k}.items():
                ob[label]=value
            out[key].append(ob)
    return out
