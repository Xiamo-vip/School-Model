"""Hanjiang V20. Deterministic indexed glTF 2.0, GLB. Run from an empty Blender with -b --factory-startup.
Explicit split vertex streams preserve Mikk tangent frames, botanical tint and the unrelated wind mask.
Default scene is a naturally spaced nursery. AssetLibrary uses real names and identity transforms.
"""
import bpy,sys,os,numpy as np,struct,json,time,collections,csv,hashlib,math
from pathlib import Path
V=Path(__file__).resolve().parent.parent;W=V.parent/'work/v20';G=V/'Game';D=V/'Textures'
B=bpy.data
def qarr(seq,key,dim=1,t='f'):
    z=np.empty((len(seq),dim),t);seq.foreach_get(key,z.reshape(-1));return z if dim>1 else z[:,0]
def xyz(a):return np.stack((a[:,0],a[:,2],-a[:,1]),axis=1).astype('<f4')
def norm(a):
    return a/np.maximum(1.e-9,np.linalg.norm(a,axis=1,keepdims=True))
def load_studio(path,ridge=False,only_under=False):
    """Append only the requested game streams. No dependency on intermediate MCP work files."""
    assert bpy.app.background and not B.filepath
    path=Path(path).resolve();assert path.is_file()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    pillars=set(json.loads((D/'Uplands.json').read_bytes()))
    def take(n):
        if n.startswith('Tree_'):
            key,ext=n.rsplit('_',1)
            return not only_under and ext in ('LOD0','LOD1','LOD2','LOD3','Collision','Impostor') and ((key in pillars)==ridge)
        return not ridge and n.startswith(('Shrub_','Meadow_')) and '.' not in n and ' • ' not in n
    with B.libraries.load(str(path),link=False) as (src,out):
        out.objects=[n for n in src.objects if take(n)]
    for ob in out.objects:
        bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    expected=24 if ridge else 72 if only_under else 222
    assert len(B.objects)==expected,(len(B.objects),expected)
    print('FROM_STUDIO',path.name,len(B.objects),flush=True)
def load():
    assert bpy.app.background
    bpy.ops.wm.read_factory_settings(use_empty=True)
    files=('MCP_Hills','MCP_HillFar') if 'ridge' in sys.argv else ('MCP_Final','MCP_ProxyFinal','MCP_MacroII','MCP_Border')
    for name in files:
        with B.libraries.load(str(W/(name+'.blend')),link=False) as (a,b):
            b.objects=[k for k in a.objects if k.startswith(('Tree_','Meadow_','Shrub_')) and '_Solid' not in k]
        for o in b.objects:
            if name=='MCP_Border':
                for j,m in enumerate(o.data.materials):
                    if m.name.endswith('.001') and m.name[:-4] in B.materials:
                        o.data.materials[j]=B.materials[m.name[:-4]]
            if o.name.startswith('Meadow_Sward_'):
                o.data.materials[0]=B.materials['MAT_Meadow_V20_Turf']
            bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.update()
def gltf(type='Trees'):
    tree=type in ('Trees','Hills');target=G/(type+'.glb')
    blocks=bytearray()
    document=dict(asset={'version':'2.0','generator':'Hanjiang V20 / Blender '+bpy.app.version_string+' / campus botanical pipeline'},scene=1,
        scenes=[{'name':'AssetLibrary','nodes':[]},{'name':'Nursery','nodes':[]}],
        nodes=[],meshes=[],samplers=[dict(magFilter=9729,minFilter=9987,wrapS=10497,wrapT=10497)],
        textures=[],images=[],materials=[],accessors=[],bufferViews=[],buffers=[])
    if tree:document['extensionsUsed']=['KHR_materials_unlit']
    def register(k,e):
        tab=document[k];tab.append(e);return len(tab)-1
    def buf(data,target=None):
        while len(blocks)%4:blocks.append(0)
        v={'buffer':0,'byteOffset':len(blocks),'byteLength':len(data)}
        if target:v['target']=target
        blocks.extend(data);return register('bufferViews',v)
    def attribute(vals,typ='VEC3',pos=False,elements=False):
        vals=np.ascontiguousarray(vals)
        assert np.isfinite(vals).all()
        code={'float32':5126,'uint16':5123,'uint32':5125,'uint8':5121}[vals.dtype.name]
        acc=dict(bufferView=buf(vals.tobytes(),34963 if elements else 34962),count=len(vals),componentType=code,type=typ)
        if code==5121:acc['normalized']=True
        if pos:acc.update(min=vals.min(0).tolist(),max=vals.max(0).tolist())
        return register('accessors',acc)
    textures={};materials={};sizes={}
    def texture(filename):
        if filename not in textures:
            source=(D/filename).read_bytes()
            assert source.startswith(b'\x89PNG') or source.startswith(b'\xff\xd8')
            id=register('images',dict(name=filename,bufferView=buf(source),mimeType='image/png' if filename.endswith('.png') else 'image/jpeg'))
            textures[filename]=register('textures',dict(name=filename,source=id,sampler=0))
            im=next(i for i in B.images if Path(i.filepath).name==filename or i.name==filename)
            sizes[filename]=list(im.size)
        return {'index':textures[filename]}
    def material(m):
        if m.name in materials:return materials[m.name]
        k=m.get('role','');bill=k=='Impostor';leaf=k in ('Canopy','Garden')
        if bill:albedo=next(Path(n.image.filepath).name for n in m.node_tree.nodes if n.type=='TEX_IMAGE')
        elif tree:
            assert k in ('Canopy','Bark','Cherry','Garden','PalmBark','PalmLeaf'),k
            albedo=k+'_Base.'+('png' if leaf else 'jpg')
            normal=k+'_NormalGL.jpg';orm=k+'_ORM.png';intensity=.52 if leaf else .81
        elif m.name.startswith('V20_Shrub_'):
            albedo='Shrub_BC.jpg';normal='Shrub_N.png';orm='Shrub_ORM.png';intensity=.67
        else:
            assert 'Meadow' in m.name
            albedo='Meadow_BaseColor.png';normal='Meadow_NormalGL.png';orm='Meadow_ORM.png';intensity=.58
        pbr={'baseColorTexture':texture(albedo),'metallicFactor':0.,'roughnessFactor':1.}
        obj={'name':m.name,'doubleSided':bool(leaf or bill or not tree or k=='PalmLeaf'),'pbrMetallicRoughness':pbr}
        if leaf or bill:obj.update(alphaMode='MASK',alphaCutoff=float(m.get('alpha_clip',.34)))
        if not bill:
            pbr.update(metallicRoughnessTexture=texture(orm));obj.update(normalTexture=dict(**texture(normal),scale=intensity),occlusionTexture=dict(**texture(orm),strength=.70))
            if leaf:obj['extras']={'thinSheet':True,'thickness':'../Textures/'+k+'_Thickness.png','subsurfaceTint':[.93,1.,.57],'useShadowAlpha':True}
        else:obj['extensions']={'KHR_materials_unlit':{}}
        j=register('materials',obj);materials[m.name]=j;return j
    meshes=[ob for ob in B.objects if ob.name.startswith('Tree_')==tree and ob.type=='MESH']
    meshes.sort(key=lambda ob:ob.name);gallery=[];report=[]
    for o in meshes:
        name=o.name;bill=name.endswith('_Impostor');proxy=name.endswith('_Collision')
        me=o.data;me.calc_loop_triangles()
        tri=qarr(me.loop_triangles,'loops',3,'i');mat=qarr(me.loop_triangles,'material_index',1,'i')
        lo=qarr(me.loops,'vertex_index',1,'i')
        p=xyz(qarr(me.vertices,'co',3));nor=norm(xyz(qarr(me.corner_normals,'vector',3)))
        v=p[lo];arrays=[v,nor]
        x,y,z=v[tri].transpose(1,0,2);area=np.linalg.norm(np.cross(y-x,z-x),axis=1)*.5
        ndeg=int(np.sum(area<1e-11));assert ndeg==0,(name,ndeg)
        uvfail=0;fix=0;nback=0;dupe=0;roots=0
        if not proxy:
            me.calc_tangents(uvmap=me.uv_layers.active.name)
            uv=qarr(me.uv_layers.active.uv,'vector',2);uv[:,1]=1-uv[:,1]
            du,dv,dw=uv[tri].transpose(1,0,2)
            de=dv-du;df=dw-du
            uvfail=int(np.sum(np.abs(de[:,0]*df[:,1]-de[:,1]*df[:,0])<1e-12))
            tan=xyz(qarr(me.loops,'tangent',3));w=-qarr(me.loops,'bitangent_sign')
            # Re-orthogonalize after reading packed Blender normals.
            tan-=nor*np.sum(tan*nor,axis=1,keepdims=True);bad=np.linalg.norm(tan,axis=1)<1e-6;fix=int(bad.sum())
            if fix:tan[bad]=np.cross(nor[bad],np.eye(3)[np.abs(nor[bad]).argmin(1)])
            tangent=np.column_stack((norm(tan),np.where(w<0,-1.,1.))).astype('f')
            wind=qarr(me.color_attributes['VC_Wind'].data,'color',4)[lo].clip(0,1)
            if tree:
                roots=float(wind[v[:,1]<.05,:3].max(initial=0));assert roots==0,(name,roots)
            arrays+=[uv,tangent,wind]
            if me.color_attributes.get('CrownLight'):
                tint=qarr(me.color_attributes['CrownLight'].data,'color',4)[lo]
                # Bark is physically lit, tint limited to canopy.
                tint[tri[mat==0].reshape(-1)]=1.
                arrays.append(tint)
        data=np.column_stack(arrays).astype('<f4');assert np.isfinite(data).all()
        primitives=[];sent=0;stride=0;permat=[]
        for mi in np.unique(mat):
            ids=tri[mat==mi].reshape(-1)
            # Weld only equivalent render vertices: not across UV seams or sign discontinuities.
            local=data[ids];weld=np.round(local,6)
            ordering,first,remap=np.unique(weld.view(np.dtype((np.void,weld.dtype.itemsize*weld.shape[1]))).ravel(),return_index=True,return_inverse=True)
            values=local[first];n=len(values);sent+=n
            remap=remap.astype('<u2' if n<65535 else '<u4').ravel()
            assert np.min(np.linalg.norm(values[:,3:6],axis=1))>.995
            attr={'POSITION':attribute(values[:,:3],pos=True),'NORMAL':attribute(values[:,3:6])}
            stride=24
            if not proxy:
                attr.update(TEXCOORD_0=attribute(values[:,6:8],'VEC2'),TANGENT=attribute(values[:,8:12],'VEC4'),_WIND=attribute(values[:,12:16],'VEC4'))
                stride=64
                if values.shape[1]>16:
                    attr.update(COLOR_0=attribute((values[:,16:20].clip(0,1)*255+.5).astype('u1'),'VEC4'));stride+=4
            primitive={'attributes':attr,'indices':attribute(remap,'SCALAR',elements=True),'mode':4}
            if not proxy:primitive['material']=material(me.materials[mi])
            primitives.append(primitive)
            permat.append([int(mi),n,len(remap)//3,stride*n+remap.nbytes])
        extra={k:str(o[k]) for k in o.keys() if k.startswith('V20_') and k!='V20_param'}
        if 'V20_param' in o:extra['spec']=json.loads(o['V20_param'])
        if bill:extra.update(angles=[45*i for i in range(8)],rows=2,columns=4,first='top-left',orientation='from +Z to +X')
        objID=register('meshes',{'name':name,'primitives':primitives})
        node=register('nodes',dict(mesh=objID,name=name,extras=extra))
        document['scenes'][0]['nodes'].append(node)
        if not proxy and not bill and (name.endswith('_LOD0') or ('Meadow' in name and not name.endswith('_LOD1'))):gallery.append((name,objID))
        stats=dict(name=name,triangles=len(tri),vertices=len(p),render_vertices=sent,draw_sections=len(primitives),slots=len(me.materials),geometry_bytes=sum(r[3]for r in permat),bounds=[p.min(0).tolist(),p.max(0).tolist()],zero_triangles=ndeg,uv_faults=uvfail,repaired_tangents=fix,root_motion=roots,foliage_cards=int(o.get('V20_foliage',0)),single_blades=int(o.get('V20_individual',0)),coverage=float(o.get('V20_estimatedCoverage',0.)))
        print(name,len(tri),sent,len(primitives),ndeg,uvfail,fix,flush=True)
        report.append(stats)
    for j,(n,idx) in enumerate(gallery):
        cols=5 if tree else 6;spacing=14 if tree else 2.4
        t=[(j%cols-(cols-1)*.5)*spacing,0,(j//cols-(math.ceil(len(gallery)/cols)-1)*.5)*spacing]
        document['scenes'][1]['nodes'].append(register('nodes',{'mesh':idx,'name':'Display_'+n,'translation':t}))
    while len(blocks)%4:blocks.append(0)
    document['buffers']=[{'byteLength':len(blocks)}]
    obj=json.dumps(document,ensure_ascii=False,separators=(',',':')).encode('utf8')
    obj+=b' '*(-len(obj)%4)
    total=28+len(obj)+len(blocks)
    temp=target.with_suffix('.tmp')
    with temp.open('wb') as f:
        f.write(struct.pack('<4sIIII',b'glTF',2,total,len(obj),0x4e4f534a));f.write(obj)
        f.write(struct.pack('<II',len(blocks),0x004e4942));f.write(blocks)
    assert temp.stat().st_size==total
    if target.exists():
        import shutil
        backup=W/'bak';backup.mkdir(exist_ok=True);shutil.copy2(target,backup/(target.name+'.'+str(time.time_ns())))
    os.replace(temp,target)
    stats=dict(path=target.name,file_bytes=total,sha256=hashlib.sha256(target.read_bytes()).hexdigest(),materials=len(materials),textures=sizes,prototypes=report)
    (G/(type+'.json')).write_text(json.dumps(stats,ensure_ascii=False,indent=2),'utf-8')
    with (G/(type+'.csv')).open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(report[0]));writer.writeheader();writer.writerows(report)
    print('EXPORTED',type,total,len(meshes),len(textures),len(materials),sum(x['uv_faults'] for x in report),flush=True)
if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []
    if '--out' in args:
        G=Path(args[args.index('--out')+1]).resolve();G.mkdir(parents=True,exist_ok=True)
    if 'workfiles' in args:load()
    else:
        input_studio=Path(args[args.index('--source')+1]) if '--source' in args else V/'Vegetation_v20.blend'
        load_studio(input_studio,'ridge' in args,'understory' in args)
    if 'ridge' in args:gltf('Hills')
    else:
        if 'understory' not in args:gltf()
        if 'trees_only' not in args:gltf('Understory')
