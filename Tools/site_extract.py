"""Blender background only, factory defaults. Read-only extraction of static V20 context.
Run blender -b --factory-startup --disable-autoexec -t 4 -P Tools/site_extract.py -- <empty-folder>
The editable campus is never opened for writing. Uses original world transforms verified in Preservation.json.
"""
import os,sys
for k in ['OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','OMP_NUM_THREADS']:os.environ[k]='1'
import bpy,time,hashlib,json,re,numpy as np
from pathlib import Path
V=Path(__file__).resolve().parent.parent;T=V/'Tools';A=V/'Campus.blend'
def grab(a,k,w=1,ty='i'):
    b=np.empty(len(a)*w,ty);a.foreach_get(k,b)
    return b.reshape(-1,w) if w>1 else b
def main():
    assert bpy.app.background and not bpy.data.filepath
    dst=Path(sys.argv[sys.argv.index('--')+1]).resolve()
    assert not dst.exists() or not any(dst.iterdir()),dst
    dst.mkdir(exist_ok=True,parents=True)
    manifest=json.loads((T/'SiteObjects.json').read_bytes())
    with A.open('rb')as f:assert hashlib.file_digest(f,'sha256').hexdigest()==manifest['source']
    turf={(a,b)for a,b,c in manifest['terrain']}
    ref=manifest['surfaces'];names=sorted(set(z[0] for z in ref.values()))
    print('SITE',len(ref),len(names),flush=True)
    with bpy.data.libraries.load(str(A),link=False)as (source,tgt):
        missing=set(names)-set(source.meshes)
        assert not missing,str(sorted(missing)[:12])
        tgt.meshes=names.copy()
    meshes=dict(zip(names,tgt.meshes))
    print('SITE MESHES READY',flush=True)
    palette=[];lookup={};tri=[];tags=[];tested=0;kept=0;trimmed=0;shelf=0;count=0;chunk=0;extent=[]
    def cell(mat,forced=False):
        title=mat.name if mat else 'Default'
        key=(title,forced)
        if key in lookup:return lookup[key]
        c=list(mat.diffuse_color)[:3]if mat else [.38]*3
        name=title.lower()
        if forced or 'sward' in name or name=='mw · grass':role='turf';c=[.63,.82,.82]
        elif 'mw · water' in name or '池水' in name or '湖水' in name:
            role='water';c=[.068,.202,.173]
        elif name.startswith('v14 · wet') or any(x in name for x in ('grass','paver','plaza','tarmac','ground','verge','路面','cliff','山村草木','次生林','林缘','慢行','沥青','植草','asphalt','铺地','护坡','面砖','花岗岩','mw · track','mw · herb','mw · edge','terrain')):
            role='land'
        elif any(x in name for x in ('mw · leaf','mw · olive','树叶','叶片','芦苇','花瓣','叶面','mw · pine','v14 · palm')):
            role='sprig'
        else:role='building'
        lookup[key]=len(palette);palette.append(dict(name=title,role=role,rgb=c));return lookup[key]
    green=cell(None,True)
    details={'edge':0,'track':0,'bank':0}
    def flush():
        nonlocal count,chunk
        if not count:return
        np.savez_compressed(dst/('piece_%03d.npz'%chunk),xyz=np.concatenate(tri),material=np.concatenate(tags))
        print('CHUNK',chunk,count,flush=True)
        tri.clear();tags.clear();chunk+=1;count=0
    for ob,(name,m)in ref.items():
        me=meshes[name]
        if not len(me.polygons):continue
        mat=np.array(m,'f').reshape(4,4)
        pos=grab(me.vertices,'co',3,'f')@mat[:3,:3].T+mat[:3,3]
        faces=grab(me.loop_triangles,'vertices',3);fn=grab(me.loop_triangles,'polygon_index')
        slots=grab(me.polygons,'material_index')
        ids=[cell(m,(ob,i)in turf)for i,m in enumerate(me.materials)] or [cell(None)]
        ids=np.asarray(ids,'i');slots=ids[np.minimum(len(ids)-1,slots)]
        if 'V20_Trim' in me.attributes:
            cut=grab(me.attributes['V20_Trim'].data,'value',1,'?')
            bank=grab(me.attributes['V20_Bank'].data,'value',1,'?')
            trimmed+=int(cut.sum());shelf+=int(bank.sum())
            slots[bank]=green;slots[cut]=-1
        limits={'turf':.00008,'land':.013,'water':.001,'sprig':.55,'building':.25}
        thr=np.asarray([limits[r['role']]for r in palette],'f')
        # Narrow planter walls disappear if a generic building threshold is applied.
        # Keep the exact structural triangles by source, including the thin curb at SW07.
        edg=ob.startswith(('V14 · SW07｜','V14 · SW08｜','V17 · H11｜','V14 · STD2｜','V14 · STD8｜','V14 · SW06｜'))
        ledge=ob.startswith(('V14 · ST01｜','V14 · ST02｜','V14 · SW05｜','V14 · ST03｜'))
        idx=np.array([r['name'].lower().startswith('mw · jog') for r in palette])
        if edg or ledge:
            architectural=np.array([r['role'] in ('land','building') and not r['name'].lower().endswith(('grassdark','herb')) for r in palette])
            limit=.00009 if edg else .006
            thr[architectural]=np.minimum(thr[architectural],limit)
        thr[idx]=.00006
        for p in range(0,len(faces),72000):
            t=pos[faces[p:p+72000]];tested+=len(t)
            tag=slots[fn[p:p+72000]]
            a=t[:,0,:];e=t[:,1,:]-a;f=t[:,2,:]-a
            area=np.linalg.norm(np.cross(e,f),axis=1)*.5
            # Keep smaller bars at the lake and original campus. Exclude giant outlying scenery
            # beyond campus; preserve exact accepted triangle positions, no vertex decimation.
            mid=t.mean(axis=1)
            factor=np.where((abs(mid[:,0]-105.)<155.)&(abs(mid[:,1]-108.)<135.),.25,1.)
            threshold=thr[tag]*factor
            full=(tag>=0)&(area>=threshold)&(t[:,:,0].max(1)>-850)&(t[:,:,0].min(1)<680)&(t[:,:,1].max(1)>-435)&(t[:,:,1].min(1)<650)
            details['track']+=int((full&idx[tag]).sum())
            if edg:details['edge']+=int(full.sum())
            if ledge:details['bank']+=int(full.sum())
            take=int(full.sum())
            if not take:continue
            tri.append(t[full]);tags.append(tag[full].astype('u2'));count+=take;kept+=take
            if count>=240000:flush()
    flush()
    assert trimmed==78970 and shelf==266 and kept>200000
    meta=dict(source=manifest['source'],objects=len(ref),meshes=len(names),examined=tested,selected=kept,
              cut=trimmed,bank=shelf,palette=palette,chunks=chunk,detail_groups=details)
    (dst/'input.json').write_text(json.dumps(meta,indent=1,ensure_ascii=False),'utf8')
    print('V20_SITE_GEOMETRY_OK',tested,kept,len(palette),chunk,flush=True)
if __name__=='__main__':main()
