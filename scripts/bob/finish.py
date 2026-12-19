import bpy, math
from mathutils import Vector, Matrix
from reference import xyz, H, K, Y
from starface.core import rgb

POSES = [
    ("01  |  自然   Rest", {}),
    ("02  |  微笑   Smile", dict(sml=0.32, smk=0.32, c=0.06, pulll=0.22, pullk=-0.22)),
    (
        "03  |  委屈   Frown",
        dict(
            sml=-0.97,
            smk=-0.97,
            b=0.405,
            c=0.12,
            archl=-0.62,
            archk=-0.62,
            tiltl=0.85,
            tiltk=-0.85,
            v=-0.12,
        ),
    ),
    (
        "04  |  开怀   Laugh",
        dict(a=0.79, w=1.0, sml=0.98, smk=0.98, e=0.24, t=0.45, archl=0.09, archk=0.09, c=0.06),
    ),
    ("05  |  眨眼   Blink", dict(b=1)),
    ("06  |  单眼   Wink", dict(blinkl=1, sml=0.60, smk=0.29)),
    ("07  |  视线   Look", dict(g=0.7, v=0.35)),
    ("08  |  圆口   Round", dict(r=0.68, a=0.61)),
]


def animate(R):
    r = R.rig
    s = R.S
    timeline = [
        (1, 0),
        (12, 0),
        (29, 1),
        (38, 1),
        (44, 4),
        (49, 1),
        (68, 2),
        (85, 2),
        (98, 0),
        (117, 3),
        (135, 3),
        (150, 0),
    ]

    def action(name, seq, asset=False):
        a = bpy.data.actions.new(name)
        a.use_fake_user = True
        for k, (n, ax, scale) in R.spec.items():
            channel = a.fcurves.new(
                R.pbs[n].path_from_id("location"), index=0 if ax == "X" else 2, action_group=n
            )
            for frame, idx in seq:
                point = channel.keyframe_points.insert(
                    frame, POSES[idx][1].get(k, 0) * scale, options={"FAST"}
                )
                point.interpolation = "CONSTANT" if asset else "BEZIER"
                point.handle_left_type = point.handle_right_type = "AUTO_CLAMPED"
            channel.update()
        if asset:
            a.asset_mark()
            a.asset_data.description = name
        return a

    poses = [action(n, [(1, j)], True) for j, (n, p) in enumerate(POSES)]
    a = action("00  |  设定图表情  ·  Expressions", timeline)
    r.animation_data_create().action = a
    for f, idx in [(1, 0), (30, 1), (44, 4), (72, 2), (120, 3), (150, 0)]:
        tag = POSES[idx][0][6:]
        a.pose_markers.new(tag).frame = f
        s.timeline_markers.new(tag, frame=f)
    s.frame_set(1)
    return poses, a


def aim(cam, angle=0, el=0, z=394.7, scale=244, y=261):
    a = math.radians(angle)
    b = math.radians(el)
    d = Vector((math.sin(a) * math.cos(b), -math.cos(a) * math.cos(b), math.sin(b)))
    cam.location = Vector(xyz(0, y, z)) + d * 10
    cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = scale * K * 0.01


def complete(R, F, C, out, plain, deform, preview):
    S = R.S
    S.name = "栗棕短发  |  鼻唇修订版 v3"
    S.render.filepath = "//renders/bob_"
    S.world.node_tree.nodes.get("Background").inputs[0].default_value = rgb("dadcde")
    R.rig.name = "FACE  |  表情绑定"
    for o in list(C[9].objects):
        if o.name.startswith("E "):
            bpy.data.objects.remove(o, do_unlink=True)
            continue
        i = ord(o.name[0]) - 65
        o.name = "ABCD"[i] + "  |  " + ["正面", "斜侧", "右视", "背面"][i]
        aim(o, [0, 36, 90, 180][i])
        if i == 0:
            S.camera = o
    S.frame_end = 150
    S.render.resolution_x = S.render.resolution_y = 1280
    S.cycles.samples = 12
    S.render.film_transparent = False
    S.render.image_settings.color_mode = "RGBA"
    import styling

    styling.add(R, F, C, out, plain, deform, preview)
    poses, action = animate(R)
    publish(R, F, C, out, poses, action)
    bpy.context.view_layer.objects.active = R.rig
    R.rig.select_set(True)
    bpy.ops.object.mode_set(mode="POSE")
    S.frame_set(1)
    bpy.context.view_layer.update()
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "Portrait.blend"), compress=True)


def publish(R, F, C, out, poses, action):
    S = R.S
    head = R.rig
    del F["保留原始数据"]
    F["颜色与贴图"] = "肤色、腮红与眼周使用点域着色。两眼的 IrisUV 已内嵌。"
    head["面板"] = "点选彩色线条，G 移动，Alt G 复位。Head 用 R 或 R R，Alt R 复位。"
    R.arm.name = "栗棕短发  |  Face controls"
    S["造型依据"] = "用户提供的多视角角色设定图。部位遮挡与深度为三维补形。"
    S["时间线"] = "1 自然，30 微笑，44 眨眼，72 委屈，120 开怀，150 复位"
    R.readme.clear()
    R.readme.write("""栗棕短发  |  CHARACTER PORTRAIT v3
本次重塑鼻梁、鼻尖和上下唇，调整张口笑时的牙齿、舌面与两侧嘴角。
C 相机看全侧面。G 相机看鼻唇正面，H 相机看鼻唇侧面。
第 1 帧自然，30 微笑，44 眨眼，72 委屈，120 张口笑，150 回到中性。播放长度 5 秒。
F12 渲染当前相机。A 正面 / B 斜侧 / C 侧面 / D 背面 / E 顶视 / F 近景。
在大纲视图取消勾选 05 集合可同时隐藏刘海、发底、鬓发和三股辫。06 为颈肩。
默认姿态模式。姿态控制器用 G 移动。Mouth 控制开口和宽度，Corner 可分别拉动嘴角。
Blink 双眼，Lid 单眼，Look 视线，Brow 眉高和斜度，Teeth 牙齿，Tongue 舌位。Head 用 R 转头。
播放动作会重新读取关键帧。自定义时可在动作编辑器中断开当前动作，再 Alt G、Alt R 复位。
本地姿态资产共有 8 个，保存在当前工程。两张紫色虹膜贴图已打包进文件。
材质在 Cycles 中渲染。实体模式使用预览色。模型与表情均按单张设定图重建。""")
    R.readme.cursor_set(0)
    for angle, el, z, scale, y, label in [
        (0, 90, 366, 200, 261, "E  |  顶视"),
        (0, 0, 377, 199, 261, "F  |  面部特写"),
        (0, 0, 415, 74, 261, "G  |  鼻唇正面"),
        (90, 0, 415, 74, 210, "H  |  鼻唇侧面"),
    ]:
        cam = bpy.data.objects.new(label, S.camera.data.copy())
        C[9].objects.link(cam)
        aim(cam, angle, el, z, scale, y)
    for screen in bpy.data.screens:
        for a in screen.areas:
            if a.type == "VIEW_3D":
                v = a.spaces.active.region_3d
                v.view_location = (1.66, 0, -0.36)
                v.view_distance = 6.98
                v.view_rotation = S.camera.rotation_euler.to_quaternion()
    dest = out / "poses"
    dest.mkdir(exist_ok=True)
    S.render.resolution_x = S.render.resolution_y = 212
    S.render.use_simplify = True
    S.render.simplify_subdivision_render = 1
    S.cycles.samples = 3
    S.render.use_persistent_data = True
    aim(S.camera, 0, 0, 389, 220)
    for j, a in enumerate(poses):
        head.animation_data.action = a
        S.frame_set(1)
        S.render.filepath = str(dest / f"{j + 1:02}.png")
        bpy.ops.render.render(write_still=True)
        with bpy.context.temp_override(id=a):
            bpy.ops.ed.lib_id_load_custom_preview(filepath=S.render.filepath)
    head.animation_data.action = action
    S.frame_set(1)
    S.render.filepath = "//renders/portrait_"
    S.render.use_simplify = False
    S.cycles.samples = 16
    S.render.resolution_x = S.render.resolution_y = 1440
    aim(S.camera)
    S.render.use_persistent_data = False
    bpy.context.view_layer.update()
