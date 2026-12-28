"""Close-range underlay for the existing 1.6 m footprints. Same root mask and slope as the first layer.
The four meshes are independent game-compatible assets; tips all use 1 or 3 triangles per blade.
"""
from math import sin,cos,tau
from mathutils import Vector
import bpy
import numpy as np
import meadow
D=bpy.data
def build(col,grass):
    # Use a single opaque material for the extra layer, with four related blade UV species.
    mat=grass.data.materials[0]
    result=[];Z=meadow.Z
    for i in range(4):
        m=meadow._Patch(83721+481*i);r=m.rng;U=r.uniform
        n=0
        # Low cut blades in jittered cells, clustered in loose stolons with uneven length and lean.
        # Roots stay inside the projection-sampled footprint. Additional underlay never expands the beds.
        for y in range(24):
            for x in range(24):
                ux=(x+U(.025,.975))/24;uy=(y+U(.025,.975))/24
                bx=1.592*(ux-.5);by=1.592*(uy-.5)
                center=Vector((bx,by,-.007))
                phase=r.random();angle=U(.0,tau)
                growth=.68+.22*sin(bx*3+by*5+i)+.15*sin(by*14+i-bx*.71)
                for j in range(2+(r.random()<.41)):
                    t=angle+j*2.39+U(-.48,.48);d=meadow._vec(t)
                    offset=U(.002,.017);root=center+offset*d
                    h=(.052+.039*r.random())*max(.41,min(1.04,growth))
                    spread=h*U(.25,1.24);w=U(.0058,.0094)
                    key=r.choice([(0,0,1,1,2,6,2),(0,1,1,2,2,6,6),(0,0,1,2,5,2,0),(1,1,2,2,6,0,1)][i])
                    if j==0 and r.random()<.30:
                        m.strip([root,root+d*(spread*.27)+Z*h*.63,root+d*spread+Z*h],d.cross(Z),[w,w*.75,0.],key,phase,.45,U(-.84,.84))
                    else:
                        m.strip([root,root+spread*d+Z*h],d.cross(Z),[w,0.],key,phase,.41)
                    n+=1
        ob=m.finish('Meadow_Sward_'+chr(65+i),'lawn',col,{'Turf':mat})
        ob['V20_cover']='short';ob['V20_index']=i;ob['V20_blades']=n;ob['V20_unit']='m'
        ob['V20_radius']='Layer at the same point and rotation; 0–17 m full, stochastic thinning to 37 m'
        result.append(ob)
    return result
