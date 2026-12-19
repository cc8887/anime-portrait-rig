"""Build independent, editable snapshots. These are construction milestones, not shape keys."""

import bpy, bmesh, csv
import numpy as np
from mathutils import Vector
from starface.head import face
from starface.core import xyz, rgb


def build_stages(out, fit, rig, F):
    steps = []

    def add(title, group, detail):
        steps.append((title, group, detail))

    def cage(q):
        m = face(q)
        p = np.asarray(m.V)
        if q > 8:
            p = fit.warp(p)
        return [(np.array([xyz(x) for x in p]), m.F, m.R, "主脸")]

    for q, caption, info in [
        (0, "立方体", "原始六面体，先确定颅面轴向。"),
        (8, "颅骨体块", "切线后球化。前两帧共用基础体块，第三帧开始读入原画比例。"),
        (9, "前额与后脑", "分别构造面前区与后脑，依照外轮廓放样。"),
        (10, "划分眼窗", "前片预留两处眼窗，建立眶缘。"),
        (14, "切出口窗", "下颌和口部开口。此时的唇缝是临时轮廓。"),
        (17, "内眦与唇线", "按两眼、闭嘴线和鼻底的高度重新定标。"),
        (20, "口腔后挤", "从唇周向口内延伸，保留腔底。"),
        (23, "眼白与颌底", "补眼白和下颌底部。眼白在主脸上连通。"),
        (32, "鼻梁与眼周", "增加眼缘支撑环及中面鼻梁列。"),
        (40, "连续主脸", "眼口、鼻面和口腔共用当前基础笼。"),
    ]:
        add(caption, cage(q), info)
    C = rig.C
    rig.rig.animation_data.action = None
    for j in range(1, 5):
        for o in C[j].objects:
            for m in o.modifiers:
                if m.type in ("SUBSURF", "SOLIDIFY"):
                    m.show_viewport = False

    def snapshot(ids):
        bpy.context.view_layer.update()
        d = bpy.context.evaluated_depsgraph_get()
        result = []
        for i in ids:
            for o in C[i].objects:
                if o.type != "MESH" or o.hide_render:
                    continue
                ob = o.evaluated_get(d)
                me = ob.data
                p = np.array([tuple(ob.matrix_world @ v.co) for v in me.vertices])
                faces = [list(t.vertices) for t in me.polygons]
                if o == F:
                    tags = [
                        [
                            "",
                            "skull",
                            "temple",
                            "brow",
                            "chin",
                            "orbit",
                            "eye",
                            "nose",
                            "tip",
                            "lip",
                            "cavity",
                            "return",
                        ][r.value]
                        for r in me.attributes["Study • zones"].data
                    ]
                else:
                    tag = {
                        1: "ear",
                        2: "iris" if "iris" in o.name else "light",
                        3: "line",
                        4: "tongue" if "舌" in o.name else "tooth",
                    }[i]
                    tags = [tag] * len(faces)
                result.append((p, faces, tags, o.name))
        return result

    base = snapshot([1])
    ink = snapshot([3])
    eyes = snapshot([2])
    oral = snapshot([4])
    add("眼睑内翻与耳廓", base, "补两道内翻环，加入独立耳廓。主脸到此固定为 2526 个顶点。")
    add("眉睫与鼻口线", base + ink, "眉毛与睫毛使用有厚度的截面，沿额面贴合。")
    add("虹膜与高光", base + ink + eyes, "完整虹膜盘藏在眼皮后面，反光单独建模。")
    add("牙弓与舌体", oral, "独立展示口内组件。选中后用小键盘句点聚焦。")
    rig.rig.animation_data_create().action = next(a for a in bpy.data.actions if "Performance" in a.name)
    rig.S.frame_set(27)
    add("张口测试", snapshot([1, 2, 3, 4]), "对第 27 帧的张口造型取样，查看口腔、牙齿和舌头的空间关系。")
    add("完整装配", base + ink + eyes + oral, "中性姿态。材质、可动骨架和灯光渲染见 Portrait.blend。")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    S = bpy.context.scene
    S.name = "02  |  16 个建模阶段"
    S.render.engine = "BLENDER_WORKBENCH"
    S.render.fps = 1
    S.frame_start = 1
    S.frame_end = len(steps)
    S.render.resolution_x = S.render.resolution_y = 1000
    S.render.resolution_percentage = 100
    S.render.filepath = "//renders/stages_"
    S.view_settings.view_transform = "Standard"
    S.world = bpy.data.worlds.new("工坊")
    S.world.color = rgb("f5efe6")[:3]
    palette = {
        "cube": "8ba6bf",
        "skull": "94b5ba",
        "brow": "bed3ca",
        "temple": "abd2c8",
        "chin": "6c969e",
        "orbit": "e8b484",
        "lip": "d18476",
        "eye": "fff9ee",
        "nose": "edcf9f",
        "tip": "ec9d7d",
        "cavity": "844555",
        "return": "b3786c",
        "iris": "bf7236",
        "light": "fffcef",
        "ear": "d8a298",
        "line": "542f40",
        "tooth": "fff2da",
        "tongue": "e4858f",
    }
    mats = {}
    for key, c in palette.items():
        m = bpy.data.materials.new(key)
        m.diffuse_color = rgb(c)
        mats[key] = m
    cam = bpy.data.objects.new("斜侧观察", bpy.data.cameras.new("等距"))
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = 3.48
    cam.location = (4.8, -12, 1.0)
    cam.rotation_euler = (Vector((0, 0, -0.02)) - cam.location).to_track_quat("-Z", "Y").to_euler()
    S.collection.objects.link(cam)
    S.camera = cam
    c = bpy.data.collections.new("01–16   |   部位分步")
    S.collection.children.link(c)
    rows = [["帧", "内容", "顶点", "边", "面", "检查目的"]]
    for frame, (name, groups, info) in enumerate(steps, 1):
        title = f"{frame:02}  |  {name}"
        S.timeline_markers.new(title, frame=frame)
        p, f, t, zones = [], [], [], []
        for positions, faces, tags, group in groups:
            first = len(p)
            p.extend(positions)
            t.extend(tags)
            f.extend([tuple(int(v) + first for v in poly) for poly in faces])
            zones.append((group, list(range(first, len(p)))))
        me = bpy.data.meshes.new(title)
        me.from_pydata(p, [], f)
        me.update()
        keys = list(dict.fromkeys(t))
        for tag in keys:
            me.materials.append(mats[tag])
        me.polygons.foreach_set("material_index", np.array([keys.index(k) for k in t], "i"))
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        obj = bpy.data.objects.new(title, me)
        c.objects.link(obj)
        obj["检查目的"] = info
        obj.show_wire = frame < 13
        obj.show_all_edges = True
        for label, indices in zones:
            obj.vertex_groups.new(name=label).add(indices, 1.0, "REPLACE")
        for prop in ("hide_viewport", "hide_render"):
            for at, value in [(frame - 1, True), (frame, False), (frame + 1, True)]:
                setattr(obj, prop, value)
                obj.keyframe_insert(data_path=prop, frame=at)
        for fc in obj.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"
        rows.append([frame, name, len(me.vertices), len(me.edges), len(me.polygons), info])
    with (out / "stages.csv").open("w", encoding="utf-8-sig", newline="") as stream:
        csv.writer(stream).writerows(rows)
    t = bpy.data.texts.new("使用说明")
    t.write(
        "按照 1–16 帧观察建模。当前可见对象可单独编辑，换帧前请返回物体模式。分区色用于辨识拓扑。\n\n"
        + "\n".join(f"{r[0]:02}  {r[1]}　{r[-1]}" for r in rows[1:])
    )
    t.cursor_set(0)
    for scr in bpy.data.screens:
        for area in scr.areas:
            if area.type == "VIEW_3D":
                a = area.spaces.active
                v = a.region_3d
                v.view_perspective = "ORTHO"
                v.view_location = (0, 0, -0.02)
                v.view_distance = 4.86
                v.view_rotation = cam.rotation_euler.to_quaternion()
                a.overlay.show_floor = False
                a.overlay.show_axis_x = False
                a.overlay.show_axis_y = False
                a.overlay.show_cursor = False
                a.overlay.show_extras = False
                a.shading.color_type = "MATERIAL"
                a.shading.show_cavity = True
                a.shading.show_object_outline = False
            if area.type == "TEXT_EDITOR":
                area.spaces.active.text = t
    S.display.shading.color_type = "MATERIAL"
    S.display.shading.show_cavity = True
    S.frame_set(11)
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Stages.blend"), compress=True)
