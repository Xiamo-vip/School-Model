"""Hanjiang V20 | native instance graphs for Blender 5.x.
- Object-space anchors and all specimen origins in metres at the foot.
- No handlers/drivers. Camera Info drives apparent diameter; a movable walker anchor is used
  only in solid viewports. UV offsets affect shared 8-way impostors, never an individual leaf.
- The real-time engine uses the separately supplied mutually exclusive screen-door transitions.
"""
import bpy,math
D=bpy.data
CTRLS='V20 · 00 漫游与输出｜全局'
class Graph:
    def __init__(self,name,ins,outs):
        self.g=g=D.node_groups.new(name,'GeometryNodeTree')
        self.wire=g.links.new;self.keys={}
        kinds={'g':'Geometry','v':'Vector','f':'Float','b':'Bool','o':'Object','i':'Int'}
        for role,items in [('INPUT',ins),('OUTPUT',outs)]:
            for socket in items:
                n,k,*default=socket
                a=g.interface.new_socket(name=n,in_out=role,socket_type='NodeSocket'+kinds[k])
                if default:a.default_value=default[0]
                if k=='v' and role=='INPUT':a.hide_value=False
                if role=='INPUT':self.keys[n]=a.identifier
        if ins:self.inp=self.n('NodeGroupInput',-1720,-380)
        self.out=self.n('NodeGroupOutput',1550,220)
    def n(self,ty,x,y,label=''):
        a=self.g.nodes.new(ty);a.location=(x,y);a.label=label
        if label:a.width=178
        return a
    def put(self,val,sock):
        if hasattr(val,'node'):self.wire(val,sock)
        else:sock.default_value=val
    def op(self,k,x,y,op,a,b=None,txt='',idx=0):
        z=self.n(k,x,y,txt);z.operation=op
        self.put(a,z.inputs[0])
        if b is not None:self.put(b,z.inputs[1])
        return z.outputs[idx]
    def m(self,*args):return self.op('ShaderNodeMath',*args)
    def b(self,*args):return self.op('FunctionNodeBooleanMath',*args)
    def v(self,*args):return self.op('ShaderNodeVectorMath',*args)
    def sep(self,x,y,v):
        n=self.n('ShaderNodeSeparateXYZ',x,y);self.put(v,n.inputs[0]);return n.outputs
    def obj(self,x,y,val,label=''):
        n=self.n('GeometryNodeObjectInfo',x,y,label);n.transform_space='ORIGINAL'
        self.put(val,n.inputs['Object'])
        return n.outputs
    def attr(self,x,y,key,kind='FLOAT_VECTOR'):
        n=self.n('GeometryNodeInputNamedAttribute',x,y,key);n.data_type=kind
        n.inputs['Name'].default_value=key
        return n.outputs[0]
    def sw(self,x,y,ty,cond,off,on,label=''):
        n=self.n('GeometryNodeSwitch',x,y,label);n.input_type=ty
        self.put(cond,n.inputs['Switch']);self.put(off,n.inputs['False']);self.put(on,n.inputs['True'])
        return n.outputs[0]
    def ctrl(self,controls,x=-1760,y=1320):
        n=self.n('GeometryNodeGroup',x,y,'V20 · 漫游与输出');n.node_tree=controls;n.width=220
        return n.outputs
    def sources(self,x,y,src):
        bank=self.n('GeometryNodeGeometryToInstance',x,y,'原型库 • 不合并网格')
        # In Blender, links.new prepends to the Geometry multi-input.
        for q in reversed(src):self.wire(q,bank.inputs[0])
        return bank.outputs[0]
    def emit(self,bank,r,scale,idx,sel=None,seat=False):
        q=self.n('GeometryNodeInstanceOnPoints',1680,123,'仅实例化 • 保持共享')
        cloud=self.inp.outputs[0]
        if seat:
            # Original V18.1 vertex positions remain accessible in edit mode.
            dz=self.attr(-1230,-2560,'V20_SeatZ','FLOAT')
            dv=self.n('ShaderNodeCombineXYZ',-996,-2550,'根颈偏移 • 米')
            self.put(dz,dv.inputs[2])
            offset=dv.outputs[0]
            if seat in ('xyz','slope'):
                xy=self.attr(-995,-2784,'V20_SeatXY','FLOAT_VECTOR')
                offset=self.v(-682,-2570,'ADD',xy,offset,'疏开重穴 • 米')
            if seat=='slope':
                profile=self.attr(418,-616,'V20_Width','FLOAT_VECTOR')
                scale=self.v(1092,-485,'MULTIPLY',scale,profile,'重植带 • 横向冠幅')
            shift=self.n('GeometryNodeSetPosition',1282,-2586,'贴地修正 • 保留底稿')
            self.put(cloud,shift.inputs['Geometry'])
            self.put(offset,shift.inputs['Offset'])
            cloud=shift.outputs[0]
        self.put(cloud,q.inputs['Points'])
        self.put(bank,q.inputs['Instance']);q.inputs['Pick Instance'].default_value=True
        self.put(idx,q.inputs['Instance Index']);self.put(r,q.inputs['Rotation']);self.put(scale,q.inputs['Scale'])
        if sel is not None:self.put(sel,q.inputs['Selection'])
        self.out.location=(1960,122);self.wire(q.outputs[0],self.out.inputs[0])
    def bind(self,o,vals,md=None):
        if not md:md=o.modifiers.new(name=self.g.name,type='NODES')
        md.node_group=self.g;md.name=self.g.name
        for k,v in vals.items():
            key=self.keys[k]
            if hasattr(md,'properties') and hasattr(md.properties,'inputs'):
                getattr(md.properties.inputs,key).value=v
            else:md[key]=v
        o.update_tag()
        return md
def bool_input(g,key,x,y,text,value):
    a=g.n('FunctionNodeInputBool',x,y,text);a.name=key;a.boolean=value;return a.outputs[0]
def controls(locator):
    G=Graph(CTRLS,[],[('实体叶','b'),('焦距像素','f'),('镜头位置','v'),('巡游锚点','v'),('正交','b'),('正交宽度','f'),('地被倍率','f'),('启用替身','b'),('特写半径','f')])
    G.out.location=(764,428)
    flag=G.n('GeometryNodeIsViewport',-1324,653,'3D 视口').outputs[0]
    render=bool_input(G,'MaskPreview',-1342,513,'视口使用贴图叶簇',False)
    solid=bool_input(G,'ForceSolid',-1342,344,'Workbench 出图 • 强制实体',False)
    proxy=bool_input(G,'UseOctants',-1342,186,'远景使用八向替身',True)
    v=G.b(-1036,490,'NOT',render)
    a=G.b(-805,635,'AND',v,flag)
    choose=G.b(-582,621,'OR',solid,a,'实体优先')
    cam=G.n('GeometryNodeInputActiveCamera',-1334,-123,'场景相机').outputs[0]
    co=G.obj(-991,-36,cam,'世界坐标')['Location']
    info=G.n('GeometryNodeCameraInfo',-1016,-427,'取景光学')
    G.wire(cam,info.inputs['Camera'])
    sens=G.sep(-733,-595,info.outputs['Sensor'])[0]
    sens=G.m(-521,-598,'MAXIMUM',sens,.001)
    ratio=G.m(-310,-425,'DIVIDE',info.outputs['Focal Length'],sens,'焦距 / 传感器')
    px=G.m(-94,-434,'MULTIPLY',ratio,1920,'按水平 1920 px 标定')
    px=G.m(131,-428,'MAXIMUM',px,740)
    px=G.m(344,-439,'MINIMUM',px,2460,'限制超长焦开销')
    loc=G.obj(-570,284,locator,'可移动的实体漫游中心')['Location']
    target=G.sw(-236,232,'VECTOR',choose,co,loc,'渲染仅跟随相机')
    cover=G.n('ShaderNodeValue',299,554,'地被显示距离 ×1');cover.name='GroundRadius'
    cover.outputs[0].default_value=1.
    near=G.n('ShaderNodeValue',275,-142,'特写花序 • m');near.name='MicroRadius';near.outputs[0].default_value=10.3
    allow=G.b(134,101,'AND',proxy,G.b(-58,55,'NOT',choose),'仅 PBR')
    for i,x in enumerate([choose,px,co,target,info.outputs['Is Orthographic'],info.outputs['Orthographic Scale'],cover.outputs[0],allow,near.outputs[0]]):
        G.wire(x,G.out.inputs[i])
    return G.g
def distance(G,ctrl):
    p=G.n('GeometryNodeInputPosition',-1760,702,'世界坐标着生点').outputs[0]
    v=G.v(-1450,1149,'SUBTRACT',ctrl['镜头位置'],p,'至镜头方向')
    d=G.v(-1201,1156,'LENGTH',v,None,'距镜头 m','Value')
    focus=G.v(-1447,867,'DISTANCE',ctrl['巡游锚点'],p,'巡游备用近场','Value')
    real=G.m(-960,956,'MINIMUM',d,focus,'最近观察点')
    return p,v,d,real
def arboreal(control,stress=False,ridge=False):
    ins=[('Geometry','g'),('定标','v',(1.,1.,1.)),('株高','f',9.)]+[('LOD'+str(j),'o') for j in range(4)]+[('Solid'+str(j),'o') for j in range(5)]+[('Impostor','o'),('CloseRig','o')]
    if ridge:ins.extend([('山脊微轮廓','o'),('远林校准','v',(1.,1.,1.))])
    G=Graph('V20 · 01c 山脊｜屏占率与远林' if ridge else 'V20 · 01b 实例林｜实时分级' if stress else 'V20 · 01 乔木｜屏占率 × 八方位',ins,[('Geometry','g')]);IN=G.inp.outputs
    C=G.ctrl(control);p,v,d,dist=distance(G,C)
    if stress:dist=d
    ori=G.attr(-1345,186,'azimuth');sc=G.attr(-1340,0,'extent')
    scale=G.v(-1023,-130,'MULTIPLY',sc,IN['定标'],'冠幅与高度')
    sz=G.sep(-1057,306,scale)[2]
    height=G.m(-795,319,'MULTIPLY',sz,IN['株高'],'实际株高')
    safe=G.m(-788,925,'MAXIMUM',dist,1.)
    pp=G.m(-566,1001,'DIVIDE',C['焦距像素'],safe,'透视 px / m')
    po=G.m(-568,782,'DIVIDE',1920,C['正交宽度'],'正交 px / m')
    focal=G.sw(-351,948,'FLOAT',C['正交'],pp,po)
    px=G.m(-143,872,'MULTIPLY',height,focal,'屏幕高度 / px')
    # Workbench uses geometry instead of fragile alpha planes; stage the inspection mesh nearer.
    pp=G.sw(-151,560,'FLOAT',C['实体叶'],1.0,.87,'实体与遮罩密度')
    scaled=G.m(77,810,'MULTIPLY',px,pp)
    scores=[G.m(285,1034-i*212,'LESS_THAN',scaled,t,f'{t} px') for i,t in enumerate((550,230,84,27) if stress else (254,104,46,18))]
    si=G.m(507,935,'ADD',scores[0],scores[1]);si=G.m(713,800,'ADD',si,scores[2],'三维 LOD0—3')
    vx,vy,vz=G.sep(-1212,1731,v)[:3]
    neg=G.m(-993,1605,'MULTIPLY',vy,-1)
    yaw=G.m(-773,1749,'ARCTAN2',vx,neg,'面向相机')
    rotz=G.sep(-969,1979,ori)[2]
    ro=G.m(-554,1897,'SUBTRACT',yaw,rotz)
    f=G.m(-348,1897,'DIVIDE',ro,math.pi*.25,'每 45° 一格')
    f=G.m(-148,1897,'ROUND',f)
    f=G.m(48,1897,'FLOORED_MODULO',f,8)
    octant=G.m(271,1897,'ADD',f,4,'LOD4 | 0—7')
    pitch=G.m(-746,1468,'DIVIDE',vz,d)
    flat=G.m(-535,1469,'ABSOLUTE',pitch)
    ok=G.m(-332,1473,'LESS_THAN',flat,.47,'陡视角不用替身')
    ok=G.b(-110,1513,'AND',ok,C['启用替身'])
    ok=G.b(108,1482,'AND',ok,G.b(-113,1295,'NOT',C['正交']))
    gate=G.b(649,1348,'AND',ok,scores[3],'LOD4')
    idx=G.sw(977,1176,'INT',gate,si,octant,'距离 + 方位')
    comb=G.n('ShaderNodeCombineXYZ',756,1652,'替身仅绕 Z');G.wire(yaw,comb.inputs[2])
    R=G.sw(1257,1218,'VECTOR',gate,ori,comb.outputs[0])
    src=[]
    for j in range(4):
        y=-467-j*340
        u=G.obj(-1290,y,IN['LOD'+str(j)],'PBR '+str(j))['Geometry']
        a=G.obj(-1043,y,IN['Solid'+str(j)],'实体 '+str(j))['Geometry']
        src.append(G.sw(-795,y,'GEOMETRY',C['实体叶'],u,a,'同位替换'))
    model=G.obj(-1139,-1920,IN['Impostor'],'八视图母版')['Geometry']
    uv=G.attr(-838,-1998,'UVMap')
    for j in range(8):
        x=-455+(j%4)*428;y=-540-(j//4)*749
        node=G.n('GeometryNodeStoreNamedAttribute',x,y,f'方位 {j*45}°')
        node.data_type='FLOAT_VECTOR';node.domain='CORNER';node.inputs['Name'].default_value='V20_BillUV'
        G.put(model,node.inputs['Geometry'])
        t=G.v(x,y-311,'ADD',uv,((j%4)*.25,-(j//4)*.5,0.))
        G.put(t,node.inputs['Value']);src.append(node.outputs[0])
    micro=G.obj(-779,-2272,IN['CloseRig'],'立体芽簇 • 镜头特写')['Geometry']
    src.append(micro)
    close=G.m(730,409,'LESS_THAN',dist,0. if stress else C['特写半径'],'枝、叶、花实体')
    close=G.b(952,416,'AND',close,G.b(326,126,'NOT',C['正交']))
    index=G.sw(1242,476,'INT',close,idx,12,'特写独立分支')
    if ridge:
        # The tiny relief only substitutes for the billboard in untextured Workbench.
        abstract=G.b(1348,1589,'AND',C['实体叶'],scores[3],'低于 18 px')
        nxt=G.obj(-763,-2540,IN['山脊微轮廓'],'实体彩色林缘')['Geometry']
        tf=G.n('GeometryNodeTransform',-361,-2433,'山林原尺寸')
        G.put(nxt,tf.inputs['Geometry']);G.put(IN['远林校准'],tf.inputs['Scale'])
        src.append(tf.outputs[0])
        index=G.sw(1453,861,'INT',abstract,index,13)
    else:
        low=G.b(1348,1589,'AND',C['实体叶'],scores[3],'实体 < 18px · 簇轮廓')
        tiny=G.obj(-763,-2540,IN['Solid4'],'仅用于免透明视口')['Geometry']
        src.append(tiny);index=G.sw(1453,861,'INT',low,index,13)
    bank=G.sources(1308,-175,src)
    G.emit(bank,R,scale,index,seat='xyz' if not stress and not ridge else False)
    return G
def direct(control):
    G=Graph('V20 · 02 树池｜保留原位',[('Geometry','g'),('材质版','o'),('特写版','o'),('遮罩中','o'),('遮罩远','o'),('实体中','o'),('实体远','o'),('原型校准','v',(1.,1.,1.)),('根颈偏移','v',(0.,0.,0.))],[('Geometry','g')])
    C=G.ctrl(control,-1352,692)
    hi=G.obj(-1311,-91,G.inp.outputs['材质版'],'着色网格')['Geometry']
    geom=G.sw(-896,182,'GEOMETRY',C['实体叶'],hi,G.inp.outputs[0],'两种视图')
    tf=G.n('GeometryNodeTransform',-497,174,'树池尺度')
    me=G.n('GeometryNodeSelfObject',-1519,1246,'树池位置').outputs[0]
    point=G.obj(-1267,1251,me)['Location']
    r=G.v(-966,1281,'DISTANCE',point,C['镜头位置'],'距树池','Value')
    close=G.m(-729,1238,'LESS_THAN',r,C['特写半径'])
    macro=G.obj(-891,768,G.inp.outputs['特写版'],'极近景枝组')['Geometry']
    geom=G.sw(-540,732,'GEOMETRY',close,geom,macro,'树池特写')
    for j,(lab,cut) in enumerate((('中',48.),('远',170.))):
        y=-694-425*j
        a=G.obj(-1375,y,G.inp.outputs['遮罩'+lab])['Geometry']
        b=G.obj(-1074,y,G.inp.outputs['实体'+lab])['Geometry']
        ff=G.sw(-801,y,'GEOMETRY',C['实体叶'],a,b,'树池 • '+lab)
        gate=G.m(-442+j*414,1024,'GREATER_THAN',r,cut)
        geom=G.sw(-278+j*309,614-j*353,'GEOMETRY',gate,geom,ff,'树池降级')
    tf.location=(398,226)
    G.put(G.inp.outputs['根颈偏移'],tf.inputs['Translation'])
    G.put(geom,tf.inputs['Geometry']);G.put(G.inp.outputs['原型校准'],tf.inputs['Scale'])
    G.out.location=(751,181)
    G.put(tf.outputs[0],G.out.inputs[0]);return G

def border(control,kinds=1,levels=2,legacy=False,velvet=None,seat=False):
    names=[f'V{j+1} · L{k}' for k in range(levels) for j in range(kinds)]
    inputs=[('Geometry','g'),('定标','v',(1.,1.,1.)),('完整半径','f',40.),('消隐终点','f',100.)]
    inputs+=[('切档 '+str(i+1),'f',float(17+34*i))for i in range(levels-1)]
    inputs+=[(n,'o')for n in names]
    desc='原草境' if legacy else '绒草与草甸' if velvet else '林下'
    G=Graph(f'V20 · 03 {desc}｜{kinds} 型 × {levels} 档',inputs,[('Geometry','g')])
    C=G.ctrl(control);p,v,d,dist=distance(G,C);IN=G.inp.outputs
    src=[G.obj(-1170+j%4*290,-665-j//4*372,IN[key],key)['Geometry']for j,key in enumerate(names)]
    va=G.attr(85,-77,'plot_variant','INT') if kinds>1 else None
    angle=G.attr(562,-191,'azimuth')
    scale=G.attr(313,-361,'size','FLOAT')if legacy else G.attr(313,-361,'extent')
    scale=G.v(806,-424,'MULTIPLY',scale,IN['定标'],'原位栽植')
    bank=G.sources(1266,-371,src)
    # Keep the whole plant while fading density stochastically. A stable seed per point prevents swimming.
    radius=G.m(-738,1040,'DIVIDE',dist,C['地被倍率'],'巡游半径')
    random=G.n('ShaderNodeTexWhiteNoise',-1154,421,'固定位置哈希')
    random.noise_dimensions='3D';G.put(p,random.inputs['Vector'])
    width=G.m(-865,76,'SUBTRACT',IN['消隐终点'],IN['完整半径'])
    r=G.m(-568,313,'MULTIPLY',width,random.outputs[0])
    r=G.m(-284,408,'ADD',r,IN['完整半径'],'连续消隐')
    sel=G.m(730,973,'LESS_THAN',radius,r,'区域实例剔除')
    score=None
    for i in range(levels-1):
        tmp=G.m(-328+i*235,813-i*199,'GREATER_THAN',radius,IN['切档 '+str(i+1)],f'切档 {i+1}')
        score=G.m(293+i*154,553,'ADD',score,tmp) if score is not None else tmp
    if kinds>1:
        if score is not None:
            q=G.m(745,501,'MULTIPLY',score,kinds)
            lod=G.m(1025,396,'ADD',q,va,'品系 + 档位')
        else:lod=va
    else:lod=score if score is not None else 0
    G.emit(bank,angle,scale,lod,sel,seat=seat)
    if velvet:
        under=[G.obj(18+214*j,-1223,o,'匍匐短草 '+str(j+1))['Geometry'] for j,o in enumerate(velvet)]
        ids=G.sources(1233,-998,under)
        r=G.m(940,919,'MULTIPLY',random.outputs[0],20)
        r=G.m(1157,918,'ADD',r,17.,'17—37 m')
        test=G.m(1401,851,'LESS_THAN',radius,r,'脚边幼草')
        item=G.n('GeometryNodeInstanceOnPoints',1682,-436,'低位第二层')
        item.inputs['Pick Instance'].default_value=True
        for label,field in [('Rotation',angle),('Scale',scale),('Points',IN[0]),('Selection',test),('Instance',ids),('Instance Index',va)]:G.put(field,item.inputs[label])
        join=G.n('GeometryNodeJoinGeometry',1973,61,'共享同一组根部着生点')
        G.out.location=(2250,61)
        a=G.out.inputs[0].links[0].from_socket;G.g.links.remove(G.out.inputs[0].links[0])
        G.put(a,join.inputs[0]);G.put(item.outputs[0],join.inputs[0]);G.put(join.outputs[0],G.out.inputs[0])
    return G
def bed_settings(rows,dimensions,fade,thresholds):
    assert len(rows)==1+len(thresholds)
    n=len(rows[0]);assert all(len(r)==n for r in rows)
    q={'定标':dimensions,'完整半径':float(fade[0]),'消隐终点':float(fade[1])}
    q.update({'切档 '+str(i+1):float(t)for i,t in enumerate(thresholds)})
    q.update({f'V{j+1} · L{k}':o for k,row in enumerate(rows) for j,o in enumerate(row)})
    return q
def tree_settings(asset,scale):
    q={'定标':scale,'株高':float(asset['L0'].dimensions.z),'Impostor':asset['I'],'CloseRig':asset.get('M',asset['L0'])}
    q.update({'LOD'+str(j):asset['L'+str(j)] for j in range(4)})
    q.update({'Solid'+str(j):asset.get('S'+str(j),asset['L'+str(j)]) for j in range(4)})
    q['Solid4']=asset.get('S4',asset['L3'])
    return q
def localize_impostor(material):
    # A single shared surface reads the octant UV field; the GLB always retains the original unit cell.
    nt=material.node_tree
    if any(getattr(n,'attribute_name','')=='V20_BillUV' for n in nt.nodes):return
    t=next(n for n in nt.nodes if n.type=='TEX_IMAGE')
    att=nt.nodes.new('ShaderNodeAttribute');att.attribute_name='V20_BillUV';att.location=(-1148,153)
    uv=nt.nodes.new('ShaderNodeTexCoord');uv.location=(-1150,572)
    mix=nt.nodes.new('ShaderNodeMixRGB');mix.location=(-841,276)
    use=nt.nodes.new('ShaderNodeMath');use.operation='GREATER_THAN';use.inputs[1].default_value=.00001;use.location=(-879,-138)
    link=nt.links.new;link(att.outputs['Fac'],use.inputs[0]);link(use.outputs[0],mix.inputs[0])
    link(uv.outputs['UV'],mix.inputs[1]);link(att.outputs['Vector'],mix.inputs[2]);link(mix.outputs[0],t.inputs['Vector'])
