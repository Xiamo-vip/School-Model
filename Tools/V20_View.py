"""按 Alt+P 运行 / Text > Run Script。默认在 3D 视口的两种叶片表示间切换。
不修改树种、任何植株位置、动画或相机。单文件、无加载时注册、无驱动器。
AUTO       视口用细叶实体，F12 用带叶脉及遮罩的枝叶贴图（出厂设置）。
MATERIAL   视口和 F12 都用纹理分枝。随后请在 3D 视图手动切换材质预览或渲染。
WORKBENCH  视口与 F12 都为实体，适合用 Workbench 渲染截图。
FREEWALK   将实体的备用近场锚点放到 3D 游览视点（不动相机），恢复 AUTO。
"""
import bpy
MODE='TOGGLE'
GROUND_RADIUS=1.0  # 地被可见半径倍数，0.5–1.8；0.70 适合显存吃紧的机器
MACRO_RADIUS=10.3  # 实体特写的距离（米）。设为 0 只保留标准分级，适合低功耗设备
OCTANTS=True       # 远景八向替身，陡峭俯视自动保留立体树
g=bpy.data.node_groups.get('V20 · 00 漫游与输出｜全局')
if g is None:raise ValueError('请在含 V20 植被节点的校园或资产库中运行。')
mode=MODE
if mode=='TOGGLE':mode='AUTO' if g.nodes['MaskPreview'].boolean else 'MATERIAL'
assert mode in ('AUTO','MATERIAL','WORKBENCH','FREEWALK')
g.nodes['MaskPreview'].boolean=mode=='MATERIAL'
g.nodes['ForceSolid'].boolean=mode=='WORKBENCH'
g.nodes['GroundRadius'].outputs[0].default_value=max(.5,min(1.8,float(GROUND_RADIUS)))
g.nodes['UseOctants'].boolean=OCTANTS
g.nodes['MicroRadius'].outputs[0].default_value=max(0.,min(24.,float(MACRO_RADIUS)))
if mode=='FREEWALK':
    areas=[a for win in bpy.context.window_manager.windows for a in win.screen.areas if a.type=='VIEW_3D']
    if not areas:raise ValueError('请同时保留一个 3D 视口。')
    sp=max(areas,key=lambda a:a.width*a.height).spaces.active
    pos=sp.region_3d.view_matrix.inverted().translation.copy()
    bpy.data.objects['V20 · 实体巡游中心｜G 移动'].location=pos
g.update_tag()
for scr in bpy.data.screens:
    for a in scr.areas:
        if a.type=='VIEW_3D':a.tag_redraw()
print('V20 %s / ground %.2f / impostors %s'%(mode,GROUND_RADIUS,OCTANTS))
