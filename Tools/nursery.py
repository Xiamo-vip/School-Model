"""Hánjiāng V20 · nursery, planted glade and explicit 4096-tree scene.
Native instancing only; no registration, drivers, OS integration or network requests.
"""
import sys,os,random,math,time,json,bpy
from pathlib import Path
from math import sin,cos,pi,tau
import numpy as np
from mathutils import Vector
T=Path(__file__).resolve().parent;sys.path.insert(0,str(T))
from campus_plants import *
import arboretum
import campus
def sensor(c,n,p,q,lens,focus=None,fstop=5.6):
    ob=spawn(n,c,D.cameras.new(n));ob.location=p
    ob.rotation_euler=(Vector(q)-Vector(p)).to_track_quat('-Z','Y').to_euler()
    ca=ob.data;ca.lens=lens;ca.sensor_width=36;ca.clip_start=.025;ca.clip_end=3200.;ca.passepartout_alpha=.89
    if focus is not None:
        ca.dof.use_dof=True;ca.dof.focus_distance=float((Vector(focus)-Vector(p)).length);ca.dof.aperture_fstop=fstop;ca.dof.aperture_blades=8
    return ob
def camera_list(s,rows):
    c=subtree(s.collection,'摄影机 · '+s.name[:16])
    for i,row in enumerate(rows):
        m=s.timeline_markers.new('%02d  '%(i+1)+row[0],frame=i+1)
        m.camera=sensor(c,'Plate'+s.name[6:8]+'_%02d • '%(i+1)+row[0],*row[1:])
    s.frame_start=1;s.frame_end=len(rows)
    s.camera=next(m.camera for m in s.timeline_markers if m.frame==1)
    s.frame_set(1)
def lighting(c):
    world=D.worlds.new('V20 | 初霁 · 春日下午');world.use_nodes=True
    world.color=(.59,.704,.812)
    nt=world.node_tree
    n=next(x for x in nt.nodes if x.type=='BACKGROUND')
    tex=nt.nodes.new('ShaderNodeTexEnvironment');tex.location=(-580,376)
    im=D.images.load(str(V.parent/'work/assets/kloofendal_38d_partly_cloudy_puresky_hdri.hdr'),check_existing=True)
    if not im.packed_file:im.pack()
    tex.image=im;nt.links.new(tex.outputs[0],n.inputs[0]);n.inputs[1].default_value=.988
    co=nt.nodes.new('ShaderNodeTexCoord');co.location=(-1313,289)
    rot=nt.nodes.new('ShaderNodeVectorRotate');rot.rotation_type='Z_AXIS';rot.location=(-929,300);rot.inputs['Angle'].default_value=1.274
    nt.links.new(co.outputs['Generated'],rot.inputs['Vector']);nt.links.new(rot.outputs[0],tex.inputs['Vector'])
    for name,pos,strength,color,angle in [('夕照',(-7.8,1.5,6.9),4.61,(1.,.84,.649),.065),('反射天光',(4.,-6.,6.),1.72,(.80,.91,1.),.34)]:
        o=spawn('V20 · '+name,c,D.lights.new('V20 · '+name,'SUN'));o.data.energy=strength;o.data.color=color;o.data.angle=angle
        o.location=pos;o.rotation_euler=(-o.location).to_track_quat('-Z','Y').to_euler()
    return world
def base(c,name,r=170.,mat=None):
    me=D.meshes.new(name)
    me.from_pydata([(-r,-r,-.003),(r,-r,-.003),(r,r,-.003),(-r,r,-.003)],[],[(0,1,2,3)])
    me.materials.append(mat or get_ground());me.update()
    return spawn(name,c,me)
def inst(c,gg,k,pos,assets):
    count=len(pos)
    me=D.meshes.new(k+' • 根点')
    me.vertices.add(count)
    p=np.array([t[0:3]for t in pos],dtype='f');me.vertices.foreach_set('co',p.ravel())
    r=np.array([(0,0,t[3]) for t in pos],'f')
    scale=np.array([t[4:7]for t in pos],'f')
    for key,val in [('azimuth',r),('extent',scale)]:
        me.attributes.new(key,'FLOAT_VECTOR','POINT').data.foreach_set('vector',val.ravel())
    me.update()
    o=spawn(k+' • '+str(count),c,me)
    o['V20_asset']=k;o['V20_数量']=count
    gg.bind(o,nodes.tree_settings(assets[k],(1.,1.,1.)))
    return o
def arrange(host,trees,gg,spec):
    c=subtree(host,'V20 · 木本实例');by=collections.defaultdict(list)
    for i,(key,x,y,angle,xy,z,*alt) in enumerate(spec):
        name='Tree_'+key if key.endswith(('_B','_A')) else 'Tree_'+key+'_A'
        by[name].append((x,y,(alt[0] if alt else 0.),angle,xy,xy,z))
    for k,q in by.items():inst(c,gg,k,q,trees)

def forest_belt(host,trees,gg):
    """A sloping, densely planted windbreak around the studio only.
    Roots are placed barycentrically on the very same faces, not sampled on a flat disc."""
    g=random.Random(90176);U=g.uniform
    radii=[27.,29.,32.,35.,40.,46.,53.,61.,70.,82.,97.,116.,142.,172.,216.]
    n=160
    pts=[];tri=[]
    for j,radius in enumerate(radii):
        for i in range(n):
            a=i*tau/n
            h=max(0.,min(1.,(radius-28.)/22.))
            z=.36+2.93*(1.+.52*sin(7*a+radius*.14)+.45*cos(5*a+radius*.137)+.15*sin(17*a-.016*radius))
            z+=max(0.,radius-53.)*(.073+.034*sin(5*a-.012*radius)+.025*sin(9*a+.022*radius))
            p=(radius*cos(a),radius*sin(a),-.16*(1.-h)+z*h)
            pts.append(Vector(p))
            if j>0:
                a0=(j-1)*n+i;a1=(j-1)*n+(i+1)%n
                tri.extend([(a0,a0+n,a1+n),(a1+n,a1,a0)])
    me=D.meshes.new('标本园 / 起伏林缘')
    me.from_pydata(pts,[],tri);me.materials.append(get_ground());me.update()
    me.polygons.foreach_set('use_smooth',np.ones(len(tri),'?'))
    spawn(me.name,host,me)
    positions=[]
    species=['Camphor','Banyan','BlackPine','Zelkova','Magnolia','DawnRedwood','Podocarpus','DawnRedwood','Camphor_B','Tallow']
    for j in range(815):
        a,b,c=[pts[k] for k in tri[g.randrange(n*6,n*19)]]
        t1=g.random();t2=g.random()
        if t1+t2>1.:t1=1.-t1;t2=1.-t2
        x,y,alt=a*(1.-t1-t2)+b*t1+c*t2
        sv=U(.63,1.06);sz=sv*U(.87,1.21)
        if j%3==0:sv*=.65;sz*=.57
        positions.append((g.choice(species),x,y, U(0.,tau),sv,sz,alt-.027))
    # Bound the distant studio-only windbreak to L2–3; it is not one of the 25 editable master plots.
    horizon={k:{**v,**{prefix+str(n):v.get(prefix+'2',v['L2']) for n in (0,1) for prefix in ('S','L')}} for k,v in trees.items()}
    arrange(subtree(host,'背景坡地 · 原生林'),horizon,gg,positions)

def glade(host,trees,cover,gg,control):
    forest_belt(host,trees,gg)
    base(host,'Meadow / 漫坡')
    layout=[('Kanzan',.0,.0,1.15,1.,1.),('Camphor',-8.25,3.7,2.72,1.05,.98),('Willow',7.3,7.99,-2.,.89,.91),
        ('DawnRedwood',-14.,7.,.7,.81,1.12),('Bauhinia',12.,-2.5,5.6,1.,1.),('WhiteMagnolia',-7.6,-5.1,5.8,1.,1.),
        ('Zelkova',16.8,3.8,-2.4,1.,1.),('Camphor_B',-5.,16.7,.3,.85,.88),('BlackPine',2.,21.,-1.96,.83,.98),
        ('Ginkgo',5.7,16.1,3.29,.85,1.1),('Jacaranda',14.,17.1,.51,1.2,1.),('Yoshino',-14.4,-1.92,2.9,1.05,1.07)]
    g=random.Random(853);U=g.uniform
    for j in range(136):
        theta=U(-.72,3.75);distance=U(26.,77.)
        layout.append((g.choice(['Tallow','DawnRedwood','Banyan','Zelkova','Camphor_B','Podocarpus','BlackPine','Maple']),distance*cos(theta),distance*sin(theta),U(0,tau),U(.63,1.18),U(.82,1.45)))
    arrange(host,trees,gg,layout)
    ed=subtree(host,'V20 · 林缘交织')
    px=collections.defaultdict(list)
    def place(k,x,y,sz=1.):
        if any((x-q[1])**2+(y-q[2])**2<(.20 if k not in ('shrub','azalea') else .81) for q in layout[:12]):return
        px[k].append((x,y,-.006,0.,0.,1.,U(-pi,pi),sz,g.random()))
    for i in range(-21,22):
        for j in range(-14,25):
            place('lawn',i*1.07+U(-.31,.31),j*1.09+U(-.32,.32),U(.89,1.24))
    centres=[(-4.1,-1.54),(-3.,-4.5),(4.2,1.18),(7.,-5.2),(-2.3,.3),(1.3,-.49),(2.9,-6.04),(6.,4.7),(-3.,7.),(-7.8,1.25),(-7.3,3.8),(7.85,6.57),(-.43,9.8)]
    for j,(x,y) in enumerate(centres):
        for i in range(5):
            k='azalea' if i in (0,1) else 'shrub'
            place(k,x+U(-1.,1.),y+U(-.729,.783),U(.46,1.08))
        for k,n,r,base0 in [('fern',13,1.72,.64),('flower',33,2.44,.82),('tussock',24,2.13,.64)]:
            for i in range(n):
                theta=U(0.,tau);l=r*U(.31,1.)
                place(k,x+l*cos(theta),y+l*sin(theta),U(base0,1.29))
    for j in range(590):
        x=U(-13,13);y=U(-11.,16.)
        place('flower' if g.random()<.65 else 'tussock',x,y,U(.67,1.25))
    for key,items in px.items():
        rows=[cover[key]];steps=[]
        if key+'_far' in cover:rows.append(cover[key+'_far']);steps=[19.]
        point=field(key,np.array(items,'f'),len(rows[0]),ed)
        graph=nodes.border(control,len(rows[0]),len(rows),False,cover['short'] if key=='lawn' else None)
        graph.bind(point,nodes.bed_settings(rows,(1.,1.,1.),DIST[key],steps))
def glade_views():
    return [('春樱 / 全株',(3.71,-8.64,2.34),(.08,-.02,3.02),24.5,(.26,-.45,3.),5.6),
        ('枝梢 / 花心',(3.45,.98,4.78),(1.27,-.16,4.38),62.,(1.78,.21,4.45),6.1),
        ('树下 / 林缘',(-1.66,-5.9,.80),(.9,-.57,.773),41.,(.63,-1.16,.5),3.45),
        ('香樟 / 全株',(-2.33,-5.97,3.5),(-8.25,3.7,4.98),19.3,(-8.25,3.7,5.),5.6),
        ('柳梢 / 绿荫',(4.47,-3.47,2.72),(7.3,8.,4.44),21.2,(6.,6.,4.),5.6),
        ('树皮 / 细枝',(.96,-1.92,1.7),(.11,-.12,1.76),62.,(.10,-.08,1.76),4.)]

def configure(s,world,shared):
    s.world=world
    if shared.name not in s.collection.children:s.collection.children.link(shared)
    s.unit_settings.system='METRIC';s.unit_settings.scale_length=1.
    s.render.engine='CYCLES';s.cycles.samples=40;s.cycles.use_denoising=True
    s.cycles.transparent_max_bounces=30;s.cycles.max_bounces=5
    s.render.resolution_x=1920;s.render.resolution_y=1080;s.render.resolution_percentage=100
    s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB'
    s.view_settings.view_transform='AgX';s.view_settings.look='AgX - Medium High Contrast'
    s.view_settings.exposure=.24;s.render.filepath='//Views/Nursery_'
def orchard(host,trees,gg):
    base(host,'乔木图鉴 / 地被')
    pos=[];rows=[('种植图鉴 / 全部',(51.,-99.,99.),(0,0,2.7),30.)]
    for j,key in enumerate(sorted(trees)):
        stem=key[5:];x=-40+(j%6)*16;y=32-(j//6)*16
        pos.append((stem,x,y,0.,1.,1.))
        a=trees[key]['L0']
        height=a.dimensions.z;w=max(height,a.dimensions.x,a.dimensions.y)
        size=height*.51
        # View next to one row without looking through the trunk of its neighbour.
        rows.append((stem,(x+3.67,y-11.8,size*.779),(x,y,size),max(14.,min(45.,198./height)),(x,y,size),4.))
    arrange(host,trees,gg,pos)
    return rows
def forest(host,trees,gg):
    # 64 × 64 unique roots on a jittered stand: deliberately instance, never realize.
    base(host,'性能 / 平台',600.)
    g=random.Random(391001);key=sorted(trees);U=g.uniform
    places=[]
    for i in range(64):
        for j in range(64):
            t=g.choice(key)
            x=(i-31.5)*8.7+U(-1.36,1.36);y=(j-31.5)*8.7+U(-1.36,1.36)
            scale=U(.695,1.16)
            places.append((t[5:],x,y,g.random()*tau,scale,scale*U(.94,1.07)))
    arrange(host,trees,gg,places)
    return [('实例林 / 林冠',(74.,-306.,48.),(22.,33.,2.),31.),
            ('实例林 / 全局',(185.,-483.,543.),(0.,-4.,7.),21.),
            ('实例林 / 低机位',(-.04,-280.,2.2),(0.,-203.,9.),21.)]
def tiers(host,trees):
    # Exact game meshes, not converted into foreground Workbench masters. Restrict this scene to one visible LOD row at a time where needed.
    base(host,'LOD / 校准地面')
    keys=['Kanzan','Camphor','RoyalPalm','Willow','BlackPine']
    rows=[]
    for i,k in enumerate(keys):
        a=trees['Tree_'+k+'_A']
        depth=i*20.
        for j,tag in enumerate(['L0','L1','L2','L3','I']):
            o=spawn(f'LevelStudy_{k}_{tag}',host,a[tag].data)
            o.location=((j-2)*15.,depth,0.)
            o['tier']=tag
        rows.append((k+' | 0 → 4',(0.,depth-58.,a['L0'].dimensions[2]*.54),(0.,depth,a['L0'].dimensions[2]*.54),31.))
    return rows
def custom_icon(o,path):
    # Assign premultiplied sRGB directly to an ID-specific preview; no external thumbnail cache.
    if not path.is_file():return 0
    im=D.images.load(str(path),check_existing=False)
    try:
        w,h=im.size
        assert w==h and w%128==0
        p=np.empty(w*h*4,'f');im.pixels.foreach_get(p)
        p=p.reshape(h,w,4)
        al=p[:,:,3:4]
        lin=np.clip(p[:,:,:3],0.,1.)
        rgb=np.where(lin<=.0031308,12.92*lin,1.055*np.power(lin,1./2.4)-.055)
        scaled=np.concatenate((rgb*al,al),axis=2)
        icon=o.preview_ensure()
        for dim,key in ((128,'image'),(32,'icon')):
            q=scaled.reshape(dim,h//dim,dim,w//dim,4).mean((1,3))
            rgba=(q*255.+.5).astype('u1').reshape(-1).view('<i4')
            setattr(icon,key+'_size',(dim,dim));setattr(icon,key+'_pixels',rgba.tolist())
        assert tuple(icon.image_size)==(128,128)
        return 1
    finally:
        D.images.remove(im)
def mark_assets(trees,under):
    count=0
    for k,q in trees.items():
        o=q['L0'];o.asset_mark();meta=o.asset_data
        meta.description='庭园乔木 | '+k+' · '+str(round(o.dimensions[2],2))+' m · _WIND / 2 Materials. See library for other LODs.'
        meta.author='涵江校园 | V20'
        for n in ('V20','Trees','LOD0',k.split('_')[1]):meta.tags.new(n)
        im=W/'bakeFinal'/(k+'_0.png')
        if not im.exists():im=W/'bakeRidge'/(k+'_0.png')
        count+=custom_icon(o,im)
    for group,items in under.items():
        if group.endswith('_far'):continue
        for o in items:
            o.asset_mark();meta=o.asset_data;meta.description=group+' · Metric / wind map · V20'
            meta.author='涵江校园 | V20'
            for n in ('V20','Understory',group):meta.tags.new(n)
            count+=custom_icon(o,W/'bakeBorder'/(o.name+'.png'))
    return count
def readme():
    n=D.texts.new('00｜标本园与实例林')
    n.write('''HANJIANG / V20   植物库      1 BU = 1 m
01 季相小景：1–6 帧依次查看主树、枝梢、花境、香樟、垂柳、主干。
02 乔木苗圃：1 帧为概览，2–30 帧按树型排序。
03 实例压测：三台相机、4096 个抖动网格根点；全部为未展开的 Geometry Nodes 实例。
04 分级横测：用于 F12 或材质预览；从左到右是 LOD0 / LOD1 / LOD2 / LOD3 / 八向图集首格。
实体模式不能显示透明遮罩。需要查看具体叶脉或一级遮罩时，在第 04 场景使用材质预览。
原型以 Tree_ 开头。LOD0 树木与地被已标记为资产，可在资产浏览器“当前文件”中检索。
Botany_ / MacroSprig_ / _Solid 属于 Blender 的免透明检查与特写，不应当作为游戏 LOD 导出。
程序化生成器：arboretum.py / palms.py / meadow.py / shrub.py；用法见交付目录。
每株独立凸碰撞，顶点 VC_Wind 对应 GLB 的自定义属性 _WIND；不是可见材质色。
图集与贴图均内嵌；所有控制逻辑是原生节点，无需启用自动运行脚本。
''')
    for file in ['arboretum.py','palms.py','shrub.py','meadow.py','macro_sprays.py','dense_grass.py','V20_View.py']:
        tx=D.texts.new(file);tx.write((T/file).read_text('utf8'));tx.use_module=False
def assemble(args):
    assert bpy.app.background
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene;s.name='V20 · 01 季相小景'
    common=subtree(s.collection,'植物志 • 光照 / 原型 / 控制')
    src,trees,cover,cam=library(common)
    for c in cam:src.objects.link(c)
    world=lighting(common);locator=lens_anchor(common,(0.,0.,3.))
    ctr=nodes.controls(locator)
    group=nodes.arboreal(ctr)
    for k,t in trees.items():nodes.localize_impostor(t['I'].data.materials[0])
    configure(s,world,common)
    glade(subtree(s.collection,'镜前花境'),trees,cover,group,ctr)
    camera_list(s,glade_views())
    orchard0=D.scenes.new('V20 · 02 乔木苗圃')
    configure(orchard0,world,common)
    camera_list(orchard0,orchard(orchard0.collection,trees,group))
    stress=D.scenes.new('V20 · 03 实例压测 4096')
    configure(stress,world,common);camera_list(stress,forest(stress.collection,trees,nodes.arboreal(ctr,stress=True)))
    info=D.scenes.new('V20 · 04 分级横测｜F12')
    configure(info,world,common);camera_list(info,tiers(info.collection,trees))
    for m in info.timeline_markers:m.camera.data.type='ORTHO';m.camera.data.ortho_scale=73.;m.camera.data.clip_end=67.;m.camera.data.clip_start=50.
    # Isolate one row on the probe cameras without hiding it in the editable scene.
    ctr.nodes['MicroRadius'].outputs[0].default_value=10.3
    checkpoint={'asset_previews':mark_assets(trees,cover)}
    readme()
    for scene,label in ((stress,'forest'),(info,'tier'),(orchard0,'collection'),(s,'garden')):
        bpy.context.window.scene=scene
        scene.frame_set(1)
        checkpoint[label]=campus.profile(scene,label,True)
        assert not checkpoint[label]['warnings']
    assert sum(o.get('V20_数量',0) for o in stress.objects)==4096
    print('ASSET TAGS',len([x for x in D.objects if x.asset_data]))
    campus.view_preset(s)
    for a in bpy.context.screen.areas:
        if a.type=='VIEW_3D':
            a.spaces.active.shading.studio_light='paint.sl'
            a.spaces.active.shading.show_cavity=False
    (W/'nursery_profile.json').write_text(json.dumps(checkpoint,ensure_ascii=False,indent=1),'utf8')
    if 'save' in args:
        assert checkpoint['asset_previews']==75 and sum(map(len,cover.values()))==72,checkpoint['asset_previews']
        target=V/'Vegetation_v20.blend';staging=V/'Vegetation_staging.blend'
        assert (not target.exists() or 'revise' in args) and not staging.exists()
        bpy.context.preferences.filepaths.save_version=0
        bpy.context.preferences.filepaths.file_preview_type='NONE'
        bpy.ops.wm.save_as_mainfile(filepath=str(staging),compress=True,relative_remap=False)
        if target.exists():
            import shutil
            shutil.copy2(target,W/'bak'/(target.name+'.'+str(time.time_ns())))
        os.replace(staging,target)
        print('SAVED',target,target.stat().st_size)
    if 'preview' in args:
        sys.path.insert(0,str(W))
        import preview
        preview.run(['EEVEE','1152','24','1,2,3,4,5,6','GardenTwo'])
if __name__=='__main__':assemble(sys.argv[sys.argv.index('--')+1:])

