"""Hanjiang / V20. Plant the MCP-produced asset library into real archive planting records.
Import only: functions below do not save, close, clear or modify a scene on import."""
import bpy,sys,json,os,math,time,collections
import numpy as np
from pathlib import Path
from mathutils import Vector,Quaternion
import campus_nodes as nodes
from uplands import RIDGE
D=bpy.data
T=Path(__file__).resolve().parent;V=T.parent;W=V.parent/'work/v20'
TREES=dict(banyan='Banyan',bauhinia='Bauhinia',camphor='Camphor',crape='Crape',dawn='DawnRedwood',fan='FanPalm',flame='Flame',ginkgo='Ginkgo',grand='Magnolia',jacaranda='Jacaranda',magnolia='WhiteMagnolia',maple='Maple',osmanthus='Osmanthus',pine='BlackPine',royal='RoyalPalm',sakura0='Yoshino',sakura1='Kanzan',sakura2='Kawazu',sakura3='Pendula',tallow='Tallow',trumpet='Trumpet',willow='Willow',yew='Podocarpus',zelkova='Zelkova')
LABELS=dict(lawn='狗牙根草毯',tussock='麦冬与苔草',flower='雏菊、勋章菊与车轴草',fern='林下肾蕨',shrub='常绿灌木群',azalea='春鹃花灌')
DIST=dict(lawn=(40.,79.),tussock=(56.,105.),flower=(51.,92.),fern=(54.,105.),shrub=(100.,189.),azalea=(104.,190.))
def subtree(base,name,hide=False):
    c=D.collections.new(name);base.children.link(c);c.hide_render=hide;c.hide_viewport=hide
    return c
def source(d):
    if d.endswith('a') or d.endswith('b'):return ('Tree_'+TREES[d[:-1]]+('_B' if d=='camphorb' else '_A'))
    raise KeyError(d)
def spawn(name,c,me=None):
    o=D.objects.new(name,me);c.objects.link(o);return o
def library(parent,include_cameras=True,with_collision=True,from_studio=False):
    """Append a library, then hide source geometry at the collection level only."""
    original_materials=set(D.materials);original_images=set(D.images)
    src=subtree(parent,'V20 · 90 原型库｜引用区',True)
    trees={};cover=collections.defaultdict(list);cameras=[]
    game=subtree(src,'V20 · Mesh / L0—L3')
    solid=subtree(src,'V20 · Solid / 检视叶簇')
    far=subtree(src,'V20 · Octant / 八向')
    proxy=subtree(src,'V20 · Collision / 凸包')
    bed=subtree(src,'V20 · 地被原型')
    micro=subtree(src,'V20 · 镜前特写 / 枝梢与花序')
    def eligible(n):
        if ' • ' in n:return False
        if n.startswith(('Tree_','Shrub_','Meadow_','Botany_','MacroSprig_')) and not n.startswith('Study_'):
            return (with_collision or not n.endswith('_Collision')) and (n.count('.')==0)
        return n.startswith('CAM_V20_Ref') and include_cameras
    files=[V/'Vegetation_v20.blend'] if from_studio else [W/'MCP_Final.blend',W/'MCP_ProxyFinal.blend',W/'MCP_MacroII.blend']
    if not from_studio:files.extend([W/'MCP_Border.blend',W/'MCP_Hills.blend',W/'MCP_HillFar.blend',W/'MCP_FarSolid.blend'])
    for p in files:
        with D.libraries.load(str(p),link=False) as (a,b):
            targets=[name for name in a.objects if eligible(name)]
            b.objects=targets
        for o in b.objects:
            key=o.name
            if o.type=='CAMERA':
                cameras.append(o);continue
            if key.startswith(('MacroSprig_','Botany_')):
                host=micro
                if key.startswith('Botany_'):trees.setdefault(o['V20_asset'],{})['M']=o
            elif key.startswith('Tree_'):
                stem,suffix=key.rsplit('_',1)
                items=trees.setdefault(stem,{})
                if suffix.startswith('LOD'):k='L'+suffix[-1];host=game
                elif suffix.startswith('Solid'):k='S'+suffix[-1];host=solid
                elif suffix=='Impostor':k='I';host=far
                elif suffix=='Collision':k='C';host=proxy
                else:raise ValueError(key)
                items[k]=o
            else:
                host=bed;cover[o['V20_cover']].append(o)
            if p.name in ('MCP_MacroII.blend','MCP_Border.blend','MCP_Hills.blend','MCP_FarSolid.blend'):
                for j,mat in enumerate(o.data.materials):
                    if mat and mat.name[-4:][0]=='.' and mat.name[-3:].isdigit() and mat.name.startswith(('V20 | Bark','V20 | Canopy','V20 | Solid','V20 | Cherry','MAT_Meadow_V20','V20_Shrub_')):
                        twin=D.materials.get(mat.name[:-4])
                        if twin:o.data.materials[j]=twin
            host.objects.link(o)
    # Discard only newly imported duplicate materials/images that are no longer referenced.
    for m in set(D.materials)-original_materials:
        if m.users==0 and not m.use_fake_user:D.materials.remove(m)
    # Some new swatches in the border library also contain the existing atlas; consolidate identical packed bytes.
    import hashlib
    unique={}
    for im in sorted(set(D.images)-original_images,key=lambda x:x.name):
        if im.users and im.packed_file:
            identity=(im.colorspace_settings.name,im.alpha_mode,hashlib.sha256(im.packed_file.data).digest())
            if identity in unique:im.user_remap(unique[identity])
            else:unique[identity]=im
        if im.users==0 and not im.use_fake_user:D.images.remove(im)
    for k,t in cover.items():t.sort(key=lambda o:o['V20_index'])
    bpy.context.view_layer.update()
    assert len(trees)==29 and sum(map(len,cover.values()))==72,(len(trees),len(cover))
    assert sum('S4' in q for q in trees.values())==27
    return src,trees,cover,cameras
def field(key,raw,n,col):
    """Scatter already ray-filtered positions. Keep slope, rotation, scale and patch identity editable."""
    count=len(raw)
    me=D.meshes.new('V20 / XYZN · '+key);me.vertices.add(count)
    xyz=np.ascontiguousarray(raw[:,:3],'f');me.vertices.foreach_set('co',xyz.ravel())
    # Rz(random yaw), then the shortest arc from +Z to the surface normal.
    # Store the actual Euler solutions to avoid runtime per-instance trigonometric noise.
    z=Vector((0.,0.,1.))
    rot=np.array([(z.rotation_difference(Vector(x[3:6])) @ Quaternion(z,float(x[6]))).to_euler() for x in raw],dtype='f')
    extent=np.repeat(raw[:,7:8],3,axis=1)
    if key in ('lawn','tussock'):
        extent[:,2]*=(.89+.27*raw[:,8])
    if key=='flower':
        # Naturalistic islands. Pollinator species reappear between patches instead of six-colour confetti.
        m=xyz[:,0];w=xyz[:,1]
        q=np.sin(.92*m+.22*w+1.75*np.cos(.44*w))+np.sin(.36*w-.27*m)*.46+1.52
        variants=np.floor(q*1.97).astype('i')%n
        variants=np.where(raw[:,8]<.23,(raw[:,8]*26.08).astype('i')%n,variants).astype('i')
    else:variants=np.minimum((raw[:,8]*n).astype('i'),n-1)
    for name,dtype,attr,values in [('azimuth','FLOAT_VECTOR','vector',rot),('extent','FLOAT_VECTOR','vector',extent),('plot_variant','INT','value',variants),('ground_normal','FLOAT_VECTOR','vector',raw[:,3:6]),('random_01','FLOAT','value',raw[:,8])]:
        item=me.attributes.new(name,dtype,'POINT')
        item.data.foreach_set(attr,np.ascontiguousarray(values,'i' if dtype=='INT' else 'f').ravel())
    me.update()
    o=spawn(f'V20 · {LABELS[key]} × {count:,}',col,me)
    o['V20_plot']=key;o['V20_count']=count;o['V20_variants']=n
    o['V20_data']='XYZN / surface fit + local yaw / distance thinning'
    return o
def lens_anchor(c,xyz=(125.,82.5,4.5)):
    o=spawn('V20 · 实体巡游中心｜G 移动',c)
    o.empty_display_type='CIRCLE';o.empty_display_size=1.
    o.location=xyz;o.hide_render=True;o.show_name=False
    o['说明']='在自由视角下将我移到需要的细节区；自动跟随相机的近场仍生效。材质出图忽略此锚点。'
    return o
def get_ground(matname='V20 | Sward • 湿润短草',slot='Sward'):
    if matname in D.materials:return D.materials[matname]
    m=D.materials.new(matname);m.use_nodes=True
    m.diffuse_color=(.235,.386,.124,1.)
    t=m.node_tree;t.nodes.clear();link=t.links.new
    def node(typ,x,y,label=''):
        a=t.nodes.new('ShaderNode'+typ);a.location=(x,y);a.label=label;return a
    def tex(fname,coord,y,raw=True):
        b=node('TexImage',-990,y,fname)
        im=D.images.load(str(V/'Textures'/fname),check_existing=True)
        if raw:im.colorspace_settings.name='Non-Color'
        if not im.packed_file:im.pack()
        b.image=im;link(coord,b.inputs[0]);return b.outputs[0]
    def vm(k,x,y,a,b=None):
        c=node('VectorMath',x,y);c.operation=k
        for i,arg in enumerate([a,b]):
            if arg is not None:
                if hasattr(arg,'node'):link(arg,c.inputs[i])
                else:c.inputs[i].default_value=arg
        return c.outputs[0]
    info=node('NewGeometry',-1843,437,'真实米制坐标')
    p=info.outputs['Position'];normal=info.outputs['Normal']
    coord=vm('MULTIPLY',-1449,174,p,(.313,.313,.313))
    base=tex(slot+'_Base.jpg',coord,298,False)
    nt=tex(slot+'_NormalGL.jpg',coord,-392)
    orm=tex(slot+'_ORM.png',coord,-47)
    split=node('SeparateColor',-630,-33,'AO / R / M');link(orm,split.inputs[0])
    out=node('OutputMaterial',1048,119)
    bs=node('BsdfPrincipled',651,159);bs.inputs['Specular IOR Level'].default_value=.18
    noise=node('TexNoise',-1335,801,'缓变斑块 · 约 12 m');link(p,noise.inputs['Vector'])
    noise.inputs['Scale'].default_value=.083;noise.inputs['Detail'].default_value=5.7;noise.inputs['Roughness'].default_value=.71
    ramp=node('ValToRGB',-872,825,'干湿 / 新老叶')
    link(noise.outputs[0],ramp.inputs[0]);cr=ramp.color_ramp
    cr.elements[0].position=.278;cr.elements[0].color=(.50,.752,.681,1.)
    cr.elements[1].position=.726;cr.elements[1].color=(1.46,1.30,1.07,1.)
    cr.elements.new(.48).color=(.89,1.,.882,1.)
    cr.interpolation='EASE'
    # Cross-product local frame works on sloped archive triangles with or without a UV layer.
    tangent=vm('NORMALIZE',-795,-833,vm('CROSS_PRODUCT',-1028,-847,(0.,1.,0.),normal))
    bitan=vm('CROSS_PRODUCT',-530,-945,normal,tangent)
    norm=vm('SUBTRACT',-450,-424,nt,(.5,.5,.5))
    xyz=node('SeparateXYZ',-245,-478);link(norm,xyz.inputs[0])
    tx=vm('MULTIPLY',-51,-587,tangent,xyz.outputs[0]);ty=vm('MULTIPLY',-51,-776,bitan,xyz.outputs[1])
    mixed=vm('ADD',160,-536,tx,ty)
    final=vm('NORMALIZE',471,-423,vm('ADD',281,-316,normal,mixed))
    link(final,bs.inputs['Normal'])
    mul=node('MixRGB',-350,440);mul.blend_type='MULTIPLY';mul.inputs[0].default_value=.86
    link(base,mul.inputs[1]);link(ramp.outputs[0],mul.inputs[2])
    ao=node('MixRGB',42,302,'微观遮蔽');ao.blend_type='MULTIPLY';ao.inputs[0].default_value=.38
    link(mul.outputs[0],ao.inputs[1]);link(split.outputs[0],ao.inputs[2]);hue=node('HueSaturation',338,363,'低饱和春草');hue.inputs['Hue'].default_value=.526;hue.inputs['Saturation'].default_value=.765;hue.inputs['Value'].default_value=.80
    link(ao.outputs[0],hue.inputs['Color']);link(hue.outputs[0],bs.inputs['Base Color'])
    link(split.outputs[1],bs.inputs['Roughness']);link(split.outputs[2],bs.inputs['Metallic']);link(bs.outputs[0],out.inputs[0])
    m['role']='Sward';m['V20_scale']='3.195 m / repeat';return m
TURF_OBJECTS=tuple(json.loads((T/'Weave/turf.json').read_bytes()))
def set_ground(name):
    o=D.objects[name];mt=o.data.materials;idx=mt.find('MW · grass')
    assert o.data.users==1
    assert idx>=0
    mt[idx]=get_ground()
    return [o.name,idx,mt[idx].name]
def calibration(old,new,uniform=True):
    a=old.dimensions;b=new.dimensions
    if min(a)<=0 or min(b)<=0:raise ValueError((old.name,new.name,list(a),list(b)))
    x=a[0]/b[0];y=a[1]/b[1]
    if uniform:x=y=math.sqrt(x*y)
    return (x,y,a[2]/b[2])


def shoreline(s,parent,under):
    """Convert independent, formerly static LOD0/1/2 copies into one bank selecting per point.
    The archive meshes remain individually editable, disabled for both the viewport and F12.
    The old root was submerged 12 cm in local space; keep the exact same toe and top elevations.
    """
    originals=sorted((o for o in s.objects if o.type=='MESH' and o.data.name.startswith('菖蒲 · 芦草 · LOD') and o.visible_get() and not o.hide_render),key=lambda o:o.name)
    assert len(originals)==1600,len(originals)
    n=len(originals)
    pos=np.zeros((n,3),'f');sc=np.zeros((n,3),'f');ori=np.zeros((n,3),'f')
    ix=np.zeros(n,'i');offset=np.zeros(n,'f')
    for i,o in enumerate(originals):
        ix[i]=(i+i//7)%2
        plant=under['acorus'][ix[i]]
        lo=Vector(o.bound_box[0]);hi=Vector(o.bound_box[6]);width=hi-lo;adapt=plant.dimensions
        xy=(width.x*width.y/(adapt.x*adapt.y))**.5
        p,q,r=o.matrix_world.decompose()
        assert min(r)>0. and not o.parent
        offset[i]=lo.z*r.z-plant.bound_box[0][2]*(width.z*r.z/adapt.z)
        pos[i]=(p+q@Vector((0.,0.,offset[i])))[:]
        sc[i]=(xy*r.x,xy*r.y,width.z*r.z/adapt.z);ori[i]=q.to_euler()[:]
        o.hide_viewport=True;o.hide_render=True
    mesh=D.meshes.new('V20 / 水际 · 菖蒲');mesh.vertices.add(n);mesh.vertices.foreach_set('co',pos.ravel())
    for key,ty,prop,val in [('azimuth','FLOAT_VECTOR','vector',ori),('extent','FLOAT_VECTOR','vector',sc),('plot_variant','INT','value',ix),('toe_offset','FLOAT','value',offset)]:
        mesh.attributes.new(key,ty,'POINT').data.foreach_set(prop,val.ravel())
    mesh.update()
    host=spawn('V20 · 菖蒲水岸 × 1,600',parent,mesh);host['V20_plot']='acorus';host['V20_count']=n
    host['说明']='原 1600 个临水菖蒲的位置和姿态，沿本地 Z 下探原根深 0.12 米。原物件保留、双隐藏。'
    return host,[q.name for q in originals]

def implant(s,trees,under,parent,points_file=None):
    """Retain original point records and existing coordinate frames. Only the geometry sources are changed."""
    t0=time.monotonic()
    result=dict(canopy=[],direct=[],legacy=[],beds=[],new=[],ridge=[],waterside=[],replaced_slots=[],version=20)
    from seating import Seats
    seating=Seats()
    for k,v in trees.items():nodes.localize_impostor(v['I'].data.materials[0])
    view=subtree(parent,'V20 · 01 自由巡游')
    soil=subtree(parent,'V20 · 02 湖岸与校园新增草花')
    control=nodes.controls(lens_anchor(view))
    arb=nodes.arboreal(control);one=nodes.direct(control);cache={}
    def bind(o,md,rows,fade,thresholds,adapt=(1.,1.,1.),legacy=False,velvet=None):
        seat=o.name in seating.groups
        if seat:
            extended=any('source_scale_gltf' in rec for rec in seating.groups[o.name].values())
            if extended:seat='slope'
            seating.cloud(o,planar=extended,spreads=extended)
        k=(len(rows[0]),len(rows),legacy,bool(velvet),seat)
        if k not in cache:cache[k]=nodes.border(control,*k[:3],velvet=velvet,seat=seat)
        cache[k].bind(o,nodes.bed_settings(rows,adapt,fade,thresholds),md)
        return [o.name,len(o.data.vertices),[[q.name for q in row]for row in rows],adapt]
    def oldbeds(o,md,code,old):
        sp=code[:-1];b=int(code.endswith('b'))
        scan=int('~' in o['V14_species'])
        def pick(which,j):return under[which][j%len(under[which])]
        if sp in ('azalea','box'):
            which='azalea' if sp=='azalea' else 'hedge'
            near=pick(which,b+2*scan);far=pick(which+'_far',b+2*scan)
            return bind(o,md,[[near],[far]],(86.,163.),[24.],calibration(old,near,False))
        elif sp in ('fern','liriope','turf','daisy'):
            kind={'fern':'fern','liriope':'tussock','turf':'lawn','daisy':'flower'}[sp]
            near=pick(kind,0 if sp=='daisy' else (b+2*scan if sp=='turf' else b))
            f=calibration(old,near)
            if sp=='turf':f=(f[0],f[1],min(f[2],1.10))
            if sp=='daisy':f=(f[0],f[1],min(1.56,f[2]))
            return bind(o,md,[[near]],(53.,108.),[],f)
        elif sp in under and sp+'_far' in under:
            near=pick(sp,b);far=pick(sp+'_far',b)
            woody=sp in ('hydrangea','croton','loropetalum')
            return bind(o,md,[[near],[far]],(76.,147.) if woody else (56.,112.),[22. if woody else 20.],calibration(old,near))
        else:
            # Preserve local varieties whose species are unique to the V18.1 perennial beds.
            own=[D.objects['V14 隐藏 · '+code+' L'+str(i)] for i in range(3)]
            return bind(o,md,[[j]for j in own],(84.,172.),[16.,44.])
    # Respect actual visibility rather than the old scene's unlinked / hidden studies.
    direct=[o for o in s.objects if o.type=='MESH' and o.data.name.startswith('V14 植物绘本｜') and o.visible_get() and not o.hide_render]
    for x in direct:
        prev=x.data.name;code=prev.split('｜')[-1].split(' ')[0]
        original=D.objects['V14 隐藏 · '+code+' L0']
        k=source(code)
        group=trees[k];lod=group['L0']
        f=calibration(original,lod);x.data=group.get('S0',lod).data
        one.bind(x,{'材质版':lod,'特写版':group.get('M',lod),'遮罩中':group['L2'],'遮罩远':group['L3'],'实体中':group.get('S2',group['L2']),'实体远':group.get('S4',group['L3']),'原型校准':f,'根颈偏移':seating.single(x)})
        x['V20_原网格']=prev;x['V20_asset']=k
        result['direct'].append([x.name,prev,k,list(x.location),f])
    for line in ('03.1','03.2','03.3'):
        c=next(c for c in D.collections if c.name.startswith('V14 · '+line+' '))
        for o in c.objects:
            q=o.get('V14_species')
            if not q:continue
            code=q.split('~')[0]
            old=D.objects[o['V14_src']]
            md=next(t for t in o.modifiers if t.type=='NODES')
            o['V20_原节点']=md.node_group.name
            if line=='03.1':
                k=source(code);asset=trees[k];f=calibration(old,asset['L0'])
                seating.cloud(o,planar=True)
                arb.bind(o,nodes.tree_settings(asset,f),md)
                o['V20_asset']=k
                result['canopy'].append([o.name,len(o.data.vertices),q,k,f])
            else:
                result['beds'].append(oldbeds(o,md,code,old))
    for c in [c for c in D.collections if c.name.startswith(('V13 · 02 ','V13 · 03 '))]:
        for o in c.objects:
            if '着生点' not in o.name:continue
            j=int(o.name.split(' · ')[1][-1])-1
            md=next(t for t in o.modifiers if t.type=='NODES')
            o['V20_原节点']=md.node_group.name
            if '野禾' in o.name:
                rows=[[under['tussock'][j%4]]];adj=(1.38,1.38,1.08);fade=(51.,101.);threshold=[]
            elif '麦冬蕨' in o.name:
                rows=[[under['fern'][j%2] if j%2 else under['tussock'][j%2]]]
                adj=(1.04,1.04,.92);fade=(54.,104.);threshold=[]
            else:
                tag='shrub' if '小叶' in o.name else 'azalea'
                rows=[[under[tag][j%3]],[under[tag+'_far'][j%3]]]
                adj=(1.16,1.16,1.08);fade=(96.,171.);threshold=[22.]
            result['legacy'].append(bind(o,md,rows,fade,threshold,adj,True))
    # Background ridges: keep the original 32-36 triangle relief when it subtends less than 18 px in Solid.
    # All larger views and every rendered frame get the species-specific crown and the 8-view masked impostor.
    slope=nodes.arboreal(control,ridge=True)
    rc=next(c for c in D.collections if c.name.startswith('V14 · 06 远山'))
    for o in rc.objects:
        if not o.get('V14_ridge'):continue
        label=o.name.rsplit('｜',1)[-1];base='V14 · 山林样本｜'+label
        k=RIDGE[label];group=trees[k]
        wt=calibration(D.objects[base+' L0'],group['L0'])
        md=next(m for m in o.modifiers if m.type=='NODES')
        o['V20_原节点']=md.node_group.name;o['V20_asset']=k
        info=nodes.tree_settings(group,wt)
        info['山脊微轮廓']=D.objects[base+' L1']
        info['远林校准']=tuple(float(x/y) for x,y in zip(calibration(D.objects[base+' L0'],D.objects[base+' L1']),wt))
        slope.bind(o,info,md)
        result['ridge'].append([o.name,len(o.data.vertices),label,k,wt])
    waters=subtree(parent,'V20 · 03 水际菖蒲')
    site,oldname=shoreline(s,waters,under)
    result['waterside']=[bind(site,None,[under['acorus'],under['acorus_far']],(110.,240.),[37.])]
    result['retired_reeds']=oldname
    print('REWIRED',[(k,len(val)) for k,val in result.items() if isinstance(val,list)],'in',round(time.monotonic()-t0,2),flush=True)
    source_pts=points_file or T/'Planting/points.npz'
    east_path=Path(source_pts).parent/'east/points.npz'
    import hashlib
    assert hashlib.sha256(east_path.read_bytes()).hexdigest()=='f2cc71d7236e1f6831ffb93ffcdd13e874cbd1cbabd2e98bd6c9e201d63fcc92'
    with np.load(source_pts,allow_pickle=False) as raw,np.load(Path(source_pts).parent/'supplement/points.npz',allow_pickle=False) as supplement,np.load(east_path,allow_pickle=False) as eastern:
        assert len(eastern['lawn'])==212 and eastern['lawn'][:,1].max()<68
        for key in LABELS:
            rows=[under[key]];threshold=[]
            if key+'_far' in under:rows.append(under[key+'_far']);threshold=[27.]
            obj=field(key,np.vstack((raw[key],supplement[key],eastern[key])),len(rows[0]),soil)
            row=bind(obj,None,rows,DIST[key],threshold,velvet=under['short'] if key=='lawn' else None)
            result['new'].append([key]+row)
    def tally(name,col=1):return sum(it[col] for it in result[name])
    numbers={k:tally(k,2 if k=='new' else 1) for k in ('canopy','legacy','beds','new','ridge','waterside')}
    numbers['direct']=len(result['direct']);result['counts']=numbers
    print('PLANTED',numbers,'in',round(time.monotonic()-t0,2),flush=True)
    assert numbers==dict(canopy=9998,legacy=23518,beds=46636,new=183905,direct=29,ridge=21964,waterside=1600),numbers
    result['seats']=seating.finish()
    result['replaced_slots']=[set_ground(k) for k in TURF_OBJECTS]
    import weave
    result['weave'],result['slope_layout']=weave.plant(parent,control)
    numbers['weave']=result['slope_layout']['records']
    assert numbers['weave']==tally('weave')
    # Workbench does not sample texture atlases. Maintain a separate brighter ground-level preview swatch.
    for mat in D.materials:
        if mat.name.startswith('MAT_Meadow_V20_Turf'):mat.diffuse_color=(.247,.429,.094,1.)
        if mat.name.startswith('MAT_Meadow_V20_Leaf'):mat.diffuse_color=(.129,.291,.081,1.)
        if mat.name.startswith('V20_Shrub_Leaf'):mat.diffuse_color=(.113,.253,.065,1.)
    bpy.context.view_layer.update()
    return result,control
