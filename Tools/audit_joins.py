"""Rebuild all non-palm parametric crowns without creating any Blender datablocks.
Validate the pruned skeletal axes and contact lines of the curved textured strips.
The leaf base audit is relative to triangulated strips, not a screen-space alpha test.
"""
import bpy,sys,json,math,collections,time
from pathlib import Path
import numpy as np
from mathutils import Vector
from mathutils.geometry import closest_point_on_tri
T=Path(__file__).resolve().parent;V=T.parent;D=V/'Textures'
sys.path.insert(0,str(T))
import arboretum as A, uplands
class Contact(A.Surface):
    def __init__(self,*args):
        self.errors=[];self.strips=[];self.anchors=[];self.origins=[];self.leafbase=[]
        super().__init__(*args)
        for idx,pts in self.paths.items():
            a=self.tree.axes[idx]
            if a.depth<=0:continue
            self.errors.append((pts[0]-A.nearest(pts[0],self.paths[a.parent])).length)
    def card(self,q,seg,boost):
        base,axis=self.pin(q)
        v0=len(self.v);i0=len(self.uv)
        super().card(q,seg,boost)
        left,right=Vector(self.v[v0]),Vector(self.v[v0+1])
        # The stem is deliberately embedded by 0.3% of its length; the first strip extends into the wood.
        self.strips.append((.5*(left+right)-base).length)
        self.anchors.append((base-A.nearest(base,self.paths[axis])).length)
    def on_rib(self,q,f):
        p=super().on_rib(q,f)
        ring=self.spines[q.seed];f=self.contact[-1]
        for (lo,hw,a),(hi,hw2,b) in zip(ring,ring[1:]):
            if lo<=f<=hi:break
        pts=[Vector(self.v[i]) for i in (a[0],a[1],b[1],b[0])]
        def dist(i,j,k):return (closest_point_on_tri(p,pts[i],pts[j],pts[k])-p).length
        self.recent=min(dist(0,1,2),dist(0,2,3))
        self.last=p.copy()
        return p
    def blade(self,p,*args,**kw):
        self.leafbase.append(self.recent)
        self.origins.append((p-self.last).length)
        return super().blade(p,*args,**kw)
def stats(a):
    return {'n':len(a),'max_mm':round(1000*max(a,default=0),6),'p95_mm':round(1000*np.quantile(a,.95),6) if a else 0}
def run():
    assert bpy.app.background
    g=[json.loads((V/'Game'/(key+'.json')).read_bytes()) for key in ('Trees','Hills')]
    GLB={x['name']:x for j in g for x in j['prototypes']}
    qa={'method':'Regenerate the exact non-palm LOD0–LOD3 source. Measure distances to parent polylines before final axis scaling. Compute blade-to-bent-strip separation on explicit 0–2 triangle splits; not distance to a visible texel. Palms use a different topology and are excluded. No occlusion/alpha or runtime wind implied.','variants':[]}
    total=collections.defaultdict(list)
    for spec in A.presets()+uplands.specs():
        tree=A.Habit(spec)
        atlas=json.loads((D/(A.atlas_name(spec)+'.json')).read_bytes())
        for lod in range(4):
            s=Contact(tree,lod,atlas);key=spec.name+'_LOD'+str(lod)
            assert s.tris==GLB[key]['triangles'] and s.cards==GLB[key]['foliage_cards'] and s.singles==GLB[key]['single_blades'],key
            info={'tree':spec.name,'level':lod,'branches':dict(collections.Counter(tree.axes[k].depth for k in s.paths))}
            for title,source in [('join',s.errors),('anchor',s.anchors),('inset',s.strips),('blade_rib',s.origins),('interpolation_estimate',s.leafbase)]:
                total[title]+=source;info[title]=stats(source)
            qa['variants'].append(info)
        print('CONTACT',spec.name,flush=True)
    qa['all']={title:stats(a)for title,a in total.items()}
    for k in ('join','anchor','blade_rib','interpolation_estimate'):assert qa['all'][k]['max_mm']<.01,(k,qa['all'][k])
    print('VERIFIED',len(qa['variants']),qa['all'],flush=True)
    report=V/'Reports/BranchContact.json'
    if not report.exists():report.write_text(json.dumps(qa,indent=1),'utf8')
    elif json.loads(report.read_bytes())['all']!=qa['all']:
        assert report.read_bytes()==(V.parent/'work/v20/precision/Before.json').read_bytes()
        tmp=report.with_suffix('.updating')
        tmp.write_text(json.dumps(qa,indent=1),'utf8');tmp.replace(report)
if __name__=='__main__':run()
