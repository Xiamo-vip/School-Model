"""V20 linked viewing companions. Use a separate factory-startup background process per run.

    blender -b --factory-startup --disable-autoexec -t 3 --python-exit-code 5 \
       -P Tools/players20.py -- build review

Replace 'build review' by 'build mx', 'verify review --probe', or 'verify mx --probe'.
Only the MX build reads the original 0634 pose array (or --route FILE.npy).
The two .blend files open and verify with only //Campus.blend beside them.
No registration, frame handlers, drivers, startup scripts or geometry snapshots.
"""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys
import uuid

import bpy
import numpy as np


ROOT = Path(__file__).resolve().parent.parent
MASTER = ROOT / "Campus.blend"
RELATIVE = "//" + MASTER.name
SOURCE = "V20 · 01 湖东花径｜植被对照"
CONTROLS = "V20 · 00 漫游与输出｜全局"
TARGETS = {"review": "Review20.blend", "mx": "Campus_MX.blend"}
VIEWS = ("Ref2", "Ref1", "Lake", "Glade", "Bed", "Branch", "Grove")
N = 11997
MX_FLOAT32 = "65ed5ebe11fd5b2a7e59e88ded2ef7d9038838a07f4cb63b6ba0b4e1a4027d6c"
MX_MARKS = {
    0: "0634 西院起步", 75: "信息北 · 首图", 100: "02 s · 门厅",
    360: "西口 · 次图", 450: "09 s · 树池", 950: "19 s · 屏后翼墙",
    1100: "22 s · 正面下行", 1130: "六级转角", 1653: "临水三级", 2350: "向钟楼",
    2896: "钟面", 3362: "荷花梯 16+17", 4032: "桥下连池", 4318: "三组花坛",
    4950: "侧梯", 5240: "双柱出口", 5318: "架空廊", 5382: "展架",
    6150: "钟楼后转角", 6596: "钟楼后身", 7468: "如意草纹", 8020: "回望彩梯",
    8300: "屏幕", 8876: "砖墙庭院", 11281: "门洞配准过渡", 11996: "0634 末帧",
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def samples_hash(rows):
    return sha256(np.asarray(rows, dtype="<f4", order="C").tobytes()).hexdigest()


def route(path):
    path = path or ROOT / "Tools" / "MX.npy"
    rows = np.load(path, allow_pickle=False)
    require(rows.shape == (N, 8) and np.isfinite(rows).all(), "MX: expected 11997 x 8 finite samples")
    require(samples_hash(rows) == MX_FLOAT32, "MX: route differs from V18.1 at float32 precision")
    return rows


def objects_digest(scene):
    # Camera objects alone are local. Every campus object, including hidden GN
    # sources, must still be the original V20 datablock on reload.
    rows = sorted((o.name, o.type, o.data.name if o.data else "",
                   o.hide_viewport, o.hide_render) for o in scene.objects if o.type != "CAMERA")
    return len(rows), sha256(repr(rows).encode()).hexdigest()


def layers(root):
    for child in root.children:
        yield child
        yield from layers(child)


def layer_snapshot(layer):
    hidden = {o.name for o in layer.objects if o.type != "CAMERA" and o.hide_get(view_layer=layer)}
    flags = {lc.collection.name: (lc.exclude, lc.hide_viewport, lc.holdout, lc.indirect_only)
             for lc in layers(layer.layer_collection)}
    return hidden, flags


def attach(src, dest):
    """Keep whole camera-free subtrees linked. Mirror mixed parents locally.

    Flattening children of mixed camera collections wrongly makes a hidden
    source collection visible. Edits to the original GN groups stay linked.
    """
    expected = objects_digest(src)
    hidden, flags = layer_snapshot(src.view_layers[0])
    shells = {}

    def add_tree(original, local):
        for o in original.objects:
            if o.type != "CAMERA":
                local.objects.link(o)
        for child in original.children:
            if not any(o.type == "CAMERA" for o in child.all_objects):
                local.children.link(child)
            elif any(o.type != "CAMERA" for o in child.all_objects):
                key = child.name
                if key not in shells:
                    shell = bpy.data.collections.new(key)
                    shell.hide_viewport = child.hide_viewport
                    shell.hide_render = child.hide_render
                    shell.hide_select = child.hide_select
                    shell["V20_source_collection"] = key
                    shells[key] = shell
                    add_tree(child, shell)
                local.children.link(shells[key])

    add_tree(src.collection, dest.collection)
    dest.world = src.world
    require(expected == objects_digest(dest), "Non-camera objects changed during library attachment")
    dest["V20_count"] = expected[0]
    dest["V20_digest"] = expected[1]
    dest["V20_source"] = RELATIVE
    dest["V20_collection_shells"] = len(shells)
    return hidden, flags


def restore_visibility(scene, hidden, flags):
    layer = scene.view_layers[0]
    # Excluding a parent propagates to children. Set the deepest first.
    for lc in reversed(list(layers(layer.layer_collection))):
        key = lc.collection.get("V20_source_collection", lc.collection.name)
        if key not in flags:
            continue
        excluded, hide, holdout, indirect = flags[key]
        if lc.hide_viewport != hide:
            lc.hide_viewport = hide
        if lc.holdout != holdout:
            lc.holdout = holdout
        if lc.indirect_only != indirect:
            lc.indirect_only = indirect
        if lc.exclude != excluded:
            lc.exclude = excluded
    objs = {o.name: o for o in layer.objects}
    for name in hidden:
        if name in objs and not objs[name].hide_get(view_layer=layer):
            objs[name].hide_set(True, view_layer=layer)
    # Legacy source meshes were hidden in the old view layer, not always
    # globally. Do not reveal them if a library was linked without bases.
    for o in objs.values():
        if o.hide_render and (o.get("V14_prototype") or o.name.startswith(("V14 隐藏 · ", "V13 · 原型 "))):
            if not o.hide_get(view_layer=layer):
                o.hide_set(True, view_layer=layer)


def new_camera(scene, name):
    data = bpy.data.cameras.new(name)
    data.sensor_fit = "HORIZONTAL"
    data.sensor_width = 36.
    data.clip_start = .035
    data.clip_end = 2850.
    data.passepartout_alpha = .84
    cam = bpy.data.objects.new(name, data)
    scene.collection.objects.link(cam)
    cam.rotation_mode = "QUATERNION"
    return cam


def review(scene, src):
    scene.name = "V20 · 湖东漫游｜1–7 切换视角"
    scene["漫游"] = ("第 1 帧从草坪鸟瞰开始，第 2 帧为樱花近景。相机已锁定到视图。"
                     "鼠标放入 3D 视图，Shift + 反引号启动漫游，WASD 移动，"
                     "Esc 取消，左键确认。按小键盘 0 返回相机视图。"
                     "相机由本文件独立保存。编辑校园请打开同目录 Campus.blend。")
    scene.frame_start, scene.frame_end = 1, len(VIEWS)
    markers = {m.frame: m for m in src.timeline_markers}
    require(set(markers) == set(range(1, len(VIEWS)+1)), "V20 camera markers changed")
    for frame, label in enumerate(VIEWS, 1):
        marker = markers[frame]
        origin = marker.camera
        require(origin and origin.name == "CAM_V20_"+label, f"Missing V20 camera {label}")
        require(not origin.parent and not origin.constraints, f"Camera {label} is not static")
        cam = new_camera(scene, "Walk20_"+label)
        cam.matrix_world = origin.matrix_basis.copy()
        for field in ("lens", "sensor_fit", "sensor_width", "sensor_height", "clip_start",
                      "clip_end", "shift_x", "shift_y", "passepartout_alpha"):
            setattr(cam.data, field, getattr(origin.data, field))
        scene.timeline_markers.new(marker.name, frame=frame).camera = cam
        if frame == 1:
            scene.camera = cam
    scene["V20_camera_poses"] = json.dumps(view_poses(scene))


def view_poses(scene):
    rows = []
    for m in sorted(scene.timeline_markers, key=lambda marker: marker.frame):
        cam = m.camera
        rows.append([m.frame, *cam.location, *cam.rotation_quaternion, cam.data.lens,
                     cam.data.sensor_width, cam.data.shift_x, cam.data.shift_y])
    return rows


def mx(scene, rows):
    scene.name = "V20 · 墨香回放｜0634 · 50 Hz"
    scene["回放"] = ("0–11996 帧，50 帧/秒。空间键播放；完整逐帧播放不跳帧。"
                     "相机及镜头曲线均在本地，沿用 V18.1 拟合路线，不是实测轨迹。")
    scene.frame_start, scene.frame_end = 0, N-1
    for i, caption in MX_MARKS.items():
        scene.timeline_markers.new(caption, frame=i)
    cam = new_camera(scene, "MX20_0634")
    scene.camera = cam
    times = np.arange(N, dtype="f")
    for owner, channels in ((cam, range(7)), (cam.data, (7,))):
        action = bpy.data.actions.new("MX20 / Pose" if owner == cam else "MX20 / Lens")
        owner.animation_data_create().action = action
        for j in channels:
            path = "location" if j < 3 else "rotation_quaternion" if j < 7 else "lens"
            index = j if j < 3 else j-3 if j < 7 else 0
            fc = action.fcurve_ensure_for_datablock(owner, path, index=index)
            keys = fc.keyframe_points
            keys.add(N)
            keys.foreach_set("co", np.column_stack((times, rows[:,j])).astype("f").ravel())
            for key in keys:
                key.interpolation = "LINEAR"
            fc.update()


def spaces():
    for screen in bpy.data.screens:
        if screen.library:
            continue
        for area in screen.areas:
            if area.type == "VIEW_3D" and area.spaces.active.region_3d:
                yield area.spaces.active


def set_ui(scene, walk):
    for v in spaces():
        v.use_local_camera = False
        v.camera = scene.camera
        v.lock_camera = walk
        v.clip_start, v.clip_end = .05, 2850.
        v.overlay.show_overlays = False
        sh = v.shading
        sh.type, sh.color_type, sh.light = "SOLID", "MATERIAL", "STUDIO"
        sh.show_object_outline = False
        sh.show_shadows = False
        sh.show_specular_highlight=False
        sh.studio_light = 'paint.sl'
        sh.show_cavity = False
        sh.cavity_type = "WORLD"
        sh.cavity_ridge_factor, sh.cavity_valley_factor = .47, 1.04
        sh.background_type, sh.background_color = "VIEWPORT", (.167, .24, .303)
        v.region_3d.view_perspective = "CAMERA"
        v.region_3d.view_camera_offset = (0., 0.)
        v.region_3d.view_camera_zoom = 8.5


def inspect(scene, walk):
    cam = scene.camera
    require(cam and not cam.library and not cam.data.library and not cam.parent and not cam.constraints,
            "A local, unparented camera is required")
    require([q.filepath for q in bpy.data.libraries] == [RELATIVE], "Unexpected linked library")
    expected = scene["V20_count"], scene["V20_digest"]
    require(objects_digest(scene) == expected, "Linked campus fingerprint mismatch")
    require(all(not o.is_missing and ((o.type == "CAMERA") == (o.library is None))
                for o in scene.objects), "Missing object, copied campus geometry, or unwanted linked camera")
    count = sum(o.type == "CAMERA" for o in scene.objects)
    require(count == (len(VIEWS) if walk else 1), "Unexpected camera count")
    layer = scene.view_layers[0]
    library = bpy.data.collections["V20 · 90 原型库｜引用区"]
    require(library.hide_viewport and library.hide_render, "Asset library is not hidden")
    legacy = ("香樟 · 自然树冠", "沿阶灌丛", "V13 · 林冠", "远景林地", "V14 植物绘本｜")
    leaks = [o.name for o in scene.objects if o.type == "MESH" and
             (o.data.name.startswith(legacy) or o.name.startswith(("Tree_", "Shrub_", "Meadow_", "Botany_", "MacroSprig_")))
             and o.visible_get(view_layer=layer)]
    require(not leaks, f"Hidden source geometry became visible: {leaks[:8]}")
    trees = [o for o in scene.objects if o.get("V20_asset") and "V20_原节点" in o]
    plots = [o for o in scene.objects if o.get("V20_plot")]
    slopes = [o for o in scene.objects if o.get("V20_weave")]
    require(len(slopes)==2 and all(o.visible_get(view_layer=layer) for o in slopes), 'Slope plots missing')
    require(len(trees) == 57 and sum(len(o.data.vertices) for o in trees) == 31962, "Tree carriers missing")
    require(len(plots) == 7 and sum(len(o.data.vertices) for o in plots)==185505 and all(o.visible_get(view_layer=layer) for o in plots + trees),
            "New ground cover or tree carriers became hidden")
    g = bpy.data.node_groups[CONTROLS]
    require(g.library and any(n.bl_idname == "GeometryNodeInputActiveCamera" for n in g.nodes),
            "Active-camera LOD controls lost")
    require(not g.nodes["MaskPreview"].boolean, "Solid navigation would expose unmasked cards")
    require((scene.frame_start, scene.frame_end, scene.frame_current, scene.frame_step,
             scene.render.fps, scene.render.fps_base, scene.sync_mode) ==
            ((1, len(VIEWS), 1, 1, 50, 1., "NONE") if walk else (0, N-1, 0, 1, 50, 1., "NONE")),
            "Timeline range or playback speed changed")
    if walk:
        marks = sorted(scene.timeline_markers, key=lambda m: m.frame)
        require([m.camera.name for m in marks] == ["Walk20_"+n for n in VIEWS] and cam == marks[0].camera,
                "Reference 2 must open first")
        require(np.allclose(view_poses(scene), json.loads(scene["V20_camera_poses"]),
                            rtol=0., atol=1.e-5), "Local camera poses changed")
    else:
        require({m.frame:m.name for m in scene.timeline_markers} == MX_MARKS,
                "MX frame markers changed")
    return dict(source=RELATIVE, linked=expected[0], digest=expected[1], cameras=count,
                initial=cam.name, camera_xyz=list(cam.location), markers=len(scene.timeline_markers),
                ground_points=sum(len(o.data.vertices) for o in plots), slope_points=sum(len(o.data.vertices) for o in slopes), visible_old_prototypes=leaks,
                trees=9998, tree_wells=29, forest=21964, range=[scene.frame_start, scene.frame_end], fps=50)


def build(project, walk, route_file):
    require(not project.exists(), "Output already exists: "+str(project))
    rows = None if walk else route(route_file)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    with bpy.data.libraries.load(str(MASTER), link=True) as (a, b):
        require(SOURCE in a.scenes, "V20 observation scene absent")
        b.scenes = [SOURCE]
    src = b.scenes[0]
    lib = src.library
    print("LINKED", src.name, len(src.objects), flush=True)
    visibility = attach(src, scene)
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.
    scene.render.engine = src.render.engine
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 1920, 1080, 100
    scene.render.fps, scene.render.fps_base = 50, 1.
    scene.frame_step, scene.sync_mode = 1, "NONE"
    scene.render.use_persistent_data = False
    scene.render.filepath = "//Views/Walk20_" if walk else "//Views/MX20_"
    if hasattr(scene, "cycles"):
        scene.cycles.transparent_max_bounces = max(24, src.cycles.transparent_max_bounces)
        scene.cycles.samples = src.cycles.samples
        scene.cycles.use_denoising = True
    for attr in ("view_transform", "look", "exposure", "gamma"):
        setattr(scene.view_settings, attr, getattr(src.view_settings, attr))
    if walk:
        review(scene, src)
    else:
        mx(scene, rows)
    bpy.data.scenes.remove(src)
    lib.filepath = RELATIVE
    restore_visibility(scene, *visibility)
    scene.frame_set(scene.frame_start)
    set_ui(scene, walk)
    print("CHECK", inspect(scene, walk), flush=True)
    stage = project.with_name(project.stem+"_"+uuid.uuid4().hex[:8]+".stage.blend")
    bpy.context.preferences.filepaths.file_preview_type = 'NONE'
    status = bpy.ops.wm.save_as_mainfile(filepath=str(stage), compress=True, copy=True, relative_remap=False)
    require(status == {"FINISHED"} and stage.is_file(), "Failed to save companion")
    require(not project.exists(), "Another build has already created the output")
    stage.rename(project)
    print("PLAYER20_SAVED", project.name, project.stat().st_size, flush=True)


def verify_curves(scene, route_file):
    cam = scene.camera
    curves = {}
    for owner in (cam, cam.data):
        action = owner.animation_data.action
        require(action.library is None, "Motion must be local")
        for c in action.layers[0].strips[0].channelbags[0].fcurves:
            curves[(c.data_path, c.array_index)] = c
    order = [(p, i) for p, n in (("location", 3), ("rotation_quaternion", 4), ("lens", 1)) for i in range(n)]
    require(set(curves) == set(order), "Expected eight MX channels")
    rows = np.empty((N, 8), dtype="f")
    times = np.arange(N, dtype="f")
    for j, key in enumerate(order):
        c = curves[key]
        pts = c.keyframe_points
        require(len(pts) == N and all(k.interpolation == "LINEAR" for k in pts), str(key))
        keys = np.empty((N, 2), dtype="f")
        pts.foreach_get("co", keys.ravel())
        require(np.array_equal(keys[:,0], times), f"Frame indices changed on {key}")
        rows[:,j] = [c.evaluate(i) for i in range(N)]
        require(np.allclose(rows[:,j], keys[:,1], rtol=0., atol=1.e-5), f"Curve evaluation differs: {key}")
    require(samples_hash(rows) == MX_FLOAT32, "Stored MX camera differs from 0634")
    result = dict(samples=N, channels=8, seconds=N/50, pose_hash=MX_FLOAT32)
    if route_file:
        result["channel_abs_max"] = np.max(np.abs(rows - route(route_file)), axis=0).tolist()
    return result, rows


def census(scene):
    bpy.context.view_layer.update()
    counts = Counter()
    for it in bpy.context.evaluated_depsgraph_get().object_instances:
        if not it.is_instance or not it.parent or it.object.type != "MESH":
            continue
        if it.parent.get("V20_plot"):
            counts["plot:"+it.parent["V20_plot"]] += 1
        if it.parent.get("V20_asset"):
            counts["canopy:"+it.object.data.name.rsplit("_", 1)[-1]] += 1
    require(any(k.startswith("plot:") for k in counts), "Missing GN ground cover")
    return dict(camera=list(scene.camera.location), counts=dict(counts))


def verify(project, walk, args):
    require(project.is_file(), "Build the companion first")
    bpy.ops.wm.open_mainfile(filepath=str(project), load_ui=True, use_scripts=False)
    scene = bpy.context.scene
    evidence = inspect(scene, walk)
    active = [v for v in spaces() if v.region_3d.view_perspective == "CAMERA" and
              v.lock_camera == walk and v.shading.type == "SOLID" and v.shading.color_type == "MATERIAL"]
    require(active, "Saved camera viewport and lock state not found")
    evidence["camera_viewports"] = len(active)
    if not walk:
        info, poses = verify_curves(scene, args.route)
        evidence.update(info)
    if args.probe:
        cam = scene.camera
        state = census(scene)
        if walk:
            before = cam.location.copy()
            cam.location = (94.31, -54.84, 3.18)
            after = census(scene)
            cam.location = before
        else:
            errors = []
            for frame in (0, 75, 360, 950, 3362, N-1):
                scene.frame_set(frame)
                actual = [*cam.location, *cam.rotation_quaternion, cam.data.lens]
                errors.append(float(np.max(np.abs(poses[frame]-actual))))
            evidence["sampled_pose_error"] = max(errors)
            require(max(errors) < .00012, "MX scene transform differs from animation curves")
            after = census(scene)
            scene.frame_set(0)
        require(state["counts"] != after["counts"], "GN instance distribution did not follow the local camera")
        evidence["probe"] = [state, after]
    print("PLAYER20_OK", project.name, json.dumps(evidence, ensure_ascii=False), flush=True)


def main():
    require(bpy.app.background and not bpy.data.filepath, "Use background Blender with no .blend argument")
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("build", "verify"))
    cli.add_argument("kind", choices=TARGETS)
    cli.add_argument("--candidate",action="store_true",help="Build to a staging name, without replacing an existing player")
    cli.add_argument("--probe", action="store_true", help="Also sample camera and GN changes in memory, no save")
    cli.add_argument("--route", type=Path, help="MX source array; optional when verifying")
    args = cli.parse_args(sys.argv[sys.argv.index("--")+1:])
    require(MASTER.is_file(), "Missing V20 master: "+str(MASTER))
    project = ROOT / TARGETS[args.kind]
    if args.candidate:project=project.with_name(project.stem+'_candidate.blend')
    walk = args.kind == "review"
    if args.action == "build":
        build(project, walk, args.route)
    else:
        verify(project, walk, args)


if __name__ == "__main__":
    main()
