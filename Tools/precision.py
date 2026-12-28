"""Fine leaf placement QA and contact upgrade. Call build(c, start, end) from an isolated MCP collection.
The full arboretum generator already includes this change. Only needed to audit and patch a pre-contact draft.
"""
import bpy,sys,json,hashlib,os
import numpy as np
from pathlib import Path
T=Path(__file__).resolve().parent;V=T.parent;W=V.parent/'work/v20';P=W/'precision';D=bpy.data
if str(T) not in sys.path:sys.path.insert(0,str(T))
import arboretum as A,uplands
def build(c,start,end):
    seq=A.presets()+uplands.specs()
    P.mkdir(parents=True,exist_ok=True)
    out=[]
    for spec in seq[start:end]:
        kind=spec.name
        if 'Pin_'+kind+'_LOD1' in c.objects:continue
        ref=None
        tree=A.Habit(spec);atlasname=A.atlas_name(spec)
        atlas=json.loads((V/'Textures'/(atlasname+'.json')).read_bytes())
        for level in range(2):
            name=spec.name+'_LOD'+str(level)
            assert 'Pin_'+name not in D.objects
            surf=A.Surface(tree,level,atlas)
            ob,ref=surf.commit(c,V/'Textures',ref)
            ob.name='Pin_'+name;me=ob.data;me.name='Pin_'+name
            assert ob.name=='Pin_'+name and me.name==ob.name
            if name in D.objects:
                origin=D.objects[name]
                assert len(origin.data.vertices)==len(me.vertices)
                assert len(origin.data.loops)-len(origin.data.polygons)*2==surf.tris
                assert len(me.materials)==2
            z=np.empty((len(me.vertices),3),'f');me.vertices.foreach_get('co',z.ravel())
            wind=np.empty((len(me.vertices),4),'f');me.color_attributes['VC_Wind'].data.foreach_get('color',wind.ravel())
            n=len(surf.contacts);assert n==surf.singles
            dest=[];ids=[];wt=[];uv=[];stem=[]
            for pt,tri,b,t,x,y,l,uv0 in surf.contacts:
                dest.append(pt);ids.append(tri);wt.append(b)
                uv.append(A.uvtex(l,*uv0));stem.append(A.uvtex(t,x,y))
            bary=np.array(wt,'d').reshape(-1,3)
            ix=np.array(ids,'i').reshape(-1,3)
            def check(val):
                delta=val[dest]-np.einsum('nkj,nk->nj',val[ix],bary)
                return float(np.linalg.norm(delta,axis=1).max(initial=0))
            err=check(z);sway=check(wind)
            assert err<.000003 and sway<.000002,(name,err,sway)
            np.savez_compressed(P/(name+'.npz'),dest=np.array(dest,'i'),indices=ix,weights=bary,
                 uv=np.array(uv,'f').reshape(-1,2),stem=np.array(stem,'f').reshape(-1,2),err=err,sway=sway,atlas=atlasname,
                 pos=z[dest],vertices_sha=hashlib.sha256(z.tobytes()).hexdigest())
            out.append([name,surf.tris,n,round(err*1000,6)])
    return out
def finish(c):
    assert len(c.objects)==54
    dest=W/'MCP_Contact.blend';assert not dest.exists()
    D.libraries.write(str(dest),{c},path_remap='NONE',fake_user=False,compress=True)
    assert dest.is_file()
    print('54 verified crowns, saved',dest,dest.stat().st_size)
def install():
    original_materials=set(D.materials);original_images=set(D.images)
    with D.libraries.load(str(W/'MCP_Contact.blend'),link=False) as (a,b):
        b.meshes=[n for n in a.meshes if n.startswith('Pin_')]
    assert len(b.meshes)==54
    result=[]
    for new in b.meshes:
        name=new.name[4:]
        original=D.objects[name];old=original.data;me_name=old.name
        assert original.name==name and old.name==name
        assert len(old.vertices)==len(new.vertices)
        def tri(x):return len(x.loops)-len(x.polygons)*2
        assert tri(new)==tri(old)
        for j,m in enumerate(old.materials):
            assert new.materials[j].name.split('.')[0]==m.name
            new.materials[j]=m
        z=np.empty((len(new.vertices),3),'f');new.vertices.foreach_get('co',z.ravel())
        with np.load(P/(name+'.npz'),allow_pickle=False) as bank:
            assert str(bank['vertices_sha'])==hashlib.sha256(z.tobytes()).hexdigest()
        users=old.users
        old.user_remap(new)
        assert original.data==new and old.users==0
        D.meshes.remove(old);new.name=me_name
        assert new.name==me_name
        result.append((name,users,tri(new)))
    for m in set(D.materials)-original_materials:
        assert m.users==0
        D.materials.remove(m)
    for i in set(D.images)-original_images:
        assert i.users==0
        D.images.remove(i)
    assert set(D.images)==original_images and set(D.materials)==original_materials
    for txt in D.texts:
        if txt.name=='arboretum.py':
            txt.clear();txt.write((T/'arboretum.py').read_text('utf8'));txt.use_module=False
    bpy.context.view_layer.update()
    print('REMAPPED',len(result),sum(x[1]for x in result),sum(x[2]for x in result),flush=True)
    return result
if __name__=='__main__':
    assert bpy.app.background and Path(D.filepath).parent.resolve()==V.resolve()
    f=Path(D.filepath)
    assert f.name in ('Campus.blend','Vegetation_v20.blend')
    assert not D.libraries
    assert D.objects['Tree_Kanzan_A_LOD0'].data.polygons[0].loop_total==4
    before=(len(D.scenes),len(D.objects),len(D.meshes),len(D.images),len(D.materials))
    result=install()
    assert (len(D.scenes),len(D.objects),len(D.meshes),len(D.images),len(D.materials))==before
    print('INSTALLED',f.name,before,flush=True)
    if 'save' in sys.argv:
        dest=V/(f.stem+'_contact.blend')
        assert not dest.exists()
        bpy.context.preferences.filepaths.save_version=0
        bpy.context.preferences.filepaths.file_preview_type='NONE'
        assert bpy.ops.wm.save_as_mainfile(filepath=str(dest),compress=True,relative_remap=False)=={'FINISHED'}
        print('CANDIDATE',dest.name,dest.stat().st_size,flush=True)
