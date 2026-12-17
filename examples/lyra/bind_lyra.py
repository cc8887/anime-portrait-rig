# -*- coding: utf-8 -*-
"""Lyra v5 | Build on top of the original Lyra_v3.blend, Blender 4.3.
blender -b Lyra_v3.blend --python-exit-code 1 -P bind_lyra.py
Original file stays untouched. Run this in a new Blender process.
"""

import bpy, math, re
from pathlib import Path
from mathutils import Vector as V, Matrix, Euler
from math import sin, cos, pi, radians, exp
from collections import defaultdict

if not bpy.app.background:
    raise RuntimeError("Run from the Blender CLI with -b")
dst = Path(__file__).resolve().parent
sc, top, study = sorted(bpy.data.scenes, key=lambda s: s.name)
assert "v3" in sc.name and not any(o.type == "ARMATURE" for o in sc.objects)
sc.name = "01   |   LYRA • 星涟   /   WINK"
bpy.context.window.scene = sc
bpy.context.view_layer.update()
sc.frame_set(1)
dg = bpy.context.evaluated_depsgraph_get()
head = sc.objects["Face   |   Expression controls"]
anchor = sc.objects["Lyra  |  Model"]
meshes = [o for o in sc.objects if o.type == "MESH"]
world = {o: o.evaluated_get(dg).matrix_world.copy() for o in meshes}
assert world[sc.objects["Keeper"]].translation.x > 0.7


def clamp(v):
    return min(1, max(0, v))


def smooth(v):
    return clamp(v) ** 2 * (3 - 2 * clamp(v))


def clock(t, a, b):
    return smooth((t - a) / (b - a))


def gauss(x, z):
    return exp(-x * x - z * z)


def coll(n):
    c = bpy.data.collections.new(n)
    sc.collection.children.link(c)
    return c


control = coll("00   |   CONTROL • 绑定")
fx = coll("09   |   Starlight • 星芒")
# -------------------- Skeleton and pose controls ------------------------------
data = bpy.data.armatures.new("LYRA  |  Head and face")
rig = bpy.data.objects.new("LYRA_RIG", data)
control.objects.link(rig)
rig.parent = anchor
rig.show_in_front = True
data.display_type = "STICK"
data.show_names = False
data.show_axes = False
data.pose_position = "POSE"
for q in bpy.context.selected_objects:
    q.select_set(False)


def active():
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)


active()
bpy.ops.object.mode_set(mode="EDIT")
groups = [
    data.collections.new(n)
    for n in [
        "01   Pose • 头颈",
        "02   Face • 表情",
        "03   Hair • 发梢",
        "04   Pendants • 垂饰",
        "05   Guides • 面板",
    ]
]
spec = {}


def add(n, p, par, gi, L=0.2, deform=True):
    b = data.edit_bones.new(n)
    b.head = V(p)
    b.tail = b.head + V((0, 0, L))
    if par:
        b.parent = data.edit_bones[par]
    b.roll = 0
    b.use_deform = deform
    groups[gi].assign(b)
    spec[n] = gi
    return b


add("Root", (0, 0, -1.41), None, 0, 0.22, False)
add("Body", (0, 0.045, -1.20), "Root", 0, 0.97)
add("Neck", (0, 0.032, -0.205), "Body", 0, 0.505)
add("Head", (0, 0.08, 0.30), "Neck", 0, 1.62)
for side, sg in [("R", -1), ("L", 1)]:
    add("Hair." + side, (1.09 * sg, -0.11, 1.51), "Head", 2, 0.51)
    add("Curl." + side, (0.976 * sg, -0.637, 0.84), "Head", 2, 0.42)
add("Flyaway", (-0.44, -0.655, 2.546), "Head", 2, 0.19)
keeper = world[sc.objects["Keeper"]].translation
for j in range(3):
    add(
        "Chain.%02d" % (j + 1),
        keeper + V((-0.009 * min(j, 1), 0.010 * j, -0.1176 * j)),
        "Head" if j == 0 else "Chain.%02d" % j,
        3,
        0.084,
    )
add("Brooch", (0, -0.638, -0.913), "Body", 3, 0.2)
bx = 3.29
add("Panel", (bx, 0, 0), "Root", 4, 0.15, False)
facectrl = {}


def ctl(n, x, z, ylo, yhi, xlim=0):
    add(n, (bx + x, -0.08, z), "Panel", 1, 0.13, False)
    facectrl[n] = (x, z, ylo, yhi, xlim)


for side, sg in [("R", -1), ("L", 1)]:
    ctl("Blink." + side, 0.445 * sg, 1.565, -0.29, 0)
    ctl("Brow." + side, 0.445 * sg, 2.045, -0.122, 0.122)
    ctl("Cheek." + side, 0.445 * sg, 0.165, 0, 0.17)
ctl("Look", 0, 0.81, -0.137, 0.137, 0.255)
ctl("Smile", -0.445, -0.445, 0, 0.214)
ctl("Open", 0.445, -0.226, -0.219, 0)
bpy.ops.object.mode_set(mode="OBJECT")
P = rig.pose.bones
for b in P:
    b.rotation_mode = "XYZ"
    b.lock_scale = (True, True, True)
    b.lock_location = (True, True, True)
    if b.name == "Root":
        b.lock_location = (False, False, False)
        b.lock_scale = (False, False, False)
    if b.name == "Panel":
        b.lock_rotation = (True, True, True)
        b.lock_location = (False, False, False)
    if b.name in facectrl:
        _, _, lo, hi, xlim = facectrl[b.name]
        b.lock_rotation = (True, True, True)
        b.lock_location = (not xlim, False, True)
        c = b.constraints.new("LIMIT_LOCATION")
        c.name = "Slider travel"
        c.owner_space = "LOCAL"
        c.use_transform_limit = True
        for ax, l, h in (("x", -xlim, xlim), ("y", lo, hi), ("z", 0, 0)):
            setattr(c, "use_min_" + ax, True)
            setattr(c, "use_max_" + ax, True)
            setattr(c, "min_" + ax, l)
            setattr(c, "max_" + ax, h)
data.bones["Panel"].hide_select = True


def colorbone(n, c):
    b = data.bones[n]
    b.color.palette = "CUSTOM"
    b.color.custom.normal = c
    b.color.custom.select = (1.0, 0.78, 0.36)
    b.color.custom.active = (1.0, 1.0, 0.94)


for name, gi in spec.items():
    c = [(0.39, 0.87, 1.0), (0.6, 0.96, 1.0), (0.93, 0.57, 1.0), (1.0, 0.83, 0.27), (0.52, 0.65, 0.85)][
        gi
    ]
    if name.endswith(".R") and gi == 1:
        c = (1.0, 0.53, 0.72)
    if name in ["Look", "Smile", "Open"]:
        c = (1.0, 0.85, 0.40)
    colorbone(name, c)


# -------------------- Bind the entire model in rest space ---------------------
# Mesh parenting from v3 stays intact. Deformation transforms only geometry.
def weights(o):
    n = o.name
    if n == "Neck | nape":

        def neck(x, y, z):
            base = 1 - clock(z, -0.265, 0.066)
            high = clock(z, 0.016, 0.373)
            return {"Body": base, "Neck": 1 - base - high, "Head": high}

        return neck
    if n.startswith("Chain |"):
        u = re.search(r"link (\d+)", n)
        i = int(u.group(1)) if u else 11
        return "Chain.%02d" % (1 + (i > 4) + (i > 8))
    if n in ["Brooch | drop", "Brooch | dangle"]:
        return "Brooch"
    if any(c.name.startswith("07   Costume") for c in o.users_collection):
        return "Body"
    code = n[:2]
    if code == "11" and n.startswith("11 |"):
        return lambda x, y, z: {"Flyaway": clock(-x + 0.25 * (z - 2.55), 0.46, 0.885)}
    if code in ("06", "07"):
        return lambda x, y, z: {"Curl." + ("L" if code == "06" else "R"): 1 - clock(z, 0.56, 1.29)}
    if code in ("12", "13", "14", "15", "16", "17", "18", "19", "20"):
        bone = "Hair." + ("L" if int(code) <= 16 else "R")
        return lambda x, y, z: {bone: 1 - clock(z, 0.28, 1.955)}
    return "Head"


bindcount = defaultdict(int)
for o in meshes:
    mode = weights(o)
    if isinstance(mode, str):
        o.vertex_groups.new(name=mode).add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
        bindcount[mode] += 1
    else:
        buckets = defaultdict(list)
        for v in o.data.vertices:
            w = mode(*(world[o] @ v.co))
            if "Head" not in w:
                w["Head"] = 1.0 - sum(w.values())
            assert abs(sum(w.values()) - 1.0) < 0.00001 and min(w.values()) > -0.00001
            for g, val in w.items():
                if val > 1e-7:
                    buckets[g, round(val, 6)].append(v.index)
        for (name, w), idx in buckets.items():
            g = o.vertex_groups.get(name) or o.vertex_groups.new(name=name)
            g.add(idx, w, "REPLACE")
        bindcount["blended"] += 1
    md = o.modifiers.new("LYRA | Skin", "ARMATURE")
    md.object = rig
    md.use_deform_preserve_volume = True
    md.use_vertex_groups = True
    md.use_bone_envelopes = False
    o.modifiers.move(len(o.modifiers) - 1, 0)
print("SKIN", len(meshes), dict(bindcount), flush=True)


# -------------------- Facial controls ----------------------------------------
# Only built-in driver functions and transform variables. No startup scripts.
def driven(prop, field, expr, links, index=-1):
    fc = prop.driver_add(field, index) if index >= 0 else prop.driver_add(field)
    d = fc.driver
    d.type = "SCRIPTED"
    while d.variables:
        d.variables.remove(d.variables[0])
    for name, source in links.items():
        bone, kind = source if type(source) == tuple else (source, "LOC_Y")
        v = d.variables.new()
        v.name = name
        v.type = "TRANSFORMS"
        t = v.targets[0]
        t.id = rig
        t.bone_target = bone
        t.transform_type = kind
        t.transform_space = "LOCAL_SPACE"
    d.expression = expr
    return fc


def drive_key(k, expr, links):
    return driven(k, "value", expr, links)


def morph(o, n, fn, expr, links, signed=False):
    if not o.data.shape_keys:
        o.shape_key_add(name="Basis", from_mix=False)
    sh = o.shape_key_add(name=n, from_mix=False)
    if signed:
        sh.slider_min = -1.0
    base = o.data.shape_keys.key_blocks[0]
    mat = world[o]
    inv = mat.inverted()
    for i, v in enumerate(base.data):
        co = mat @ v.co
        sh.data[i].co = inv @ V(fn(*co))
    drive_key(sh, expr, links)
    return sh


fb = head.data.shape_keys.key_blocks
drive_key(fb["Smile.open"], "min(1,max(0,-jaw/0.219))", {"jaw": "Open"})


def grin(x, y, z):
    if y > -0.48:
        return x, y, z
    u = abs(x)
    p = gauss((u - 0.175) / 0.136, (z - 0.282) / 0.139) * clock(u, 0.025, 0.158)
    return x + math.copysign(0.030 * p, x), y + 0.003 * p, z + 0.042 * p


for o in (head, next(o for o in meshes if o.name.startswith("Lip •"))):
    morph(o, "Smile.corners", grin, "min(1,max(0,joy/0.214))", {"joy": "Smile"})
for side, sgn in (("L", 1), ("R", -1)):
    bn = "Blink." + side
    drive_key(fb[bn], "min(1,max(0,-lid/0.29))", {"lid": bn})
    brow = sc.objects["Brow | willow." + side]

    def raise_brow(x, y, z):
        h = 0.068 + 0.032 * gauss((abs(x) - 0.365) / 0.235, 0)
        return x, y - 0.004, z + h

    morph(brow, "Lift." + side, raise_brow, "min(1,max(-1,brow/0.122))", {"brow": "Brow." + side}, True)

    def cheek(x, y, z):
        if x * sgn <= 0 or y > -0.22:
            return x, y, z
        a = gauss((x * sgn - 0.53) / 0.255, (z - 0.549) / 0.151) * (1 - clock(z, 0.61, 0.693))
        return x + sgn * 0.004 * a, y - 0.018 * a, z + 0.034 * a

    for o in [head] + [
        o
        for o in meshes
        if o.name.startswith(("Blush |", "Cheek |")) and world[o].translation.x * sgn > 0
    ]:
        morph(o, "Lift.cheek." + side, cheek, "min(1,max(0,cheek/0.17))", {"cheek": "Cheek." + side})
    # In the last phase of closure the eye narrows to a sliver. Keep
    # the shells apart as they retreat under the eyelid. Leave the
    # unposed base mesh, the eyelid rim and the cheek topology intact.
    white = sc.objects["Sclera • triangle shell." + side]
    for vertex in white.data.shape_keys.key_blocks[bn].data:
        vertex.co.y += 0.0105
    for glint in (sc.objects["Catchlight " + str(i) + "." + side] for i in (1, 2)):
        for vertex in glint.data.shape_keys.key_blocks[bn].data:
            vertex.co.y -= 0.004

    # Shift the iris fan and both catchlights together along the virtual cornea.
    def direction(dx, dz):
        def offset(x, y, z):
            k = abs(x)
            # The lateral derivative of depth is odd across X=0.
            # Keep the sign of X when multiplying a world-space gaze shift.
            slope = math.copysign(1.0, x) * (0.79 * k / max(0.4, 1 - k * k) ** 0.5 + 1.52 * (k - 0.487))
            return x + dx, y + dx * slope + dz * (4.4 * (z - 0.842)), z + dz

        return offset

    for o in [
        o
        for o in meshes
        if (
            o.name.startswith("Iris." + side)
            or (o.name.startswith("Catchlight") and o.name.endswith("." + side))
        )
    ]:
        for name, axis, rx, rz, dist in [
            ("Aim.X", "LOC_X", 0.047, 0, 0.255),
            ("Aim.Z", "LOC_Y", 0, 0.021, 0.137),
        ]:
            morph(
                o,
                name,
                direction(rx, rz),
                f"min(1,max(-1,aim/{dist})) * min(1,max(0,1+lid/0.29))",
                {"aim": ("Look", axis), "lid": bn},
                True,
            )
        if not o.name.startswith("Iris."):
            continue
        # In mid-blink sample a progressively shorter vertical part of the iris
        # texture. This keeps the pupil round while the lid hides it.
        nt = o.data.materials[0].node_tree
        uv = next(n for n in nt.nodes if n.type == "UVMAP")
        tex = next(n for n in nt.nodes if n.type == "TEX_IMAGE")
        uv.location.x = -690
        mv = nt.nodes.new("ShaderNodeVectorMath")
        mv.operation = "MULTIPLY_ADD"
        mv.location = (-422, 68)
        mv.label = "Lid occlusion | pupil"
        nt.links.new(uv.outputs[0], mv.inputs[0])
        mv.inputs[1].default_value = (1, 1, 1)
        mv.inputs[2].default_value = (0, 0, 0)
        driven(mv.inputs[1], "default_value", "max(0.04,min(1,1+0.96*lid/0.29))", {"lid": bn}, 1)
        driven(mv.inputs[2], "default_value", "max(0,min(0.424,-0.424*lid/0.29))", {"lid": bn}, 1)
        nt.links.new(mv.outputs[0], tex.inputs[0])
head["Info"] = "Facial morphs follow LYRA_RIG. Use its Face collection in Pose Mode."
rig["Guide"] = "Face controls • G to slide, Alt G to reset. Use R on head, neck, ribbons and pendants."
rig["Wink"] = "Blink.R • character right, screen left. Blink.L • eye with the monocle."


# -------------------- One loop of character acting, 30 fps ---------------------
# World front is -Y. All the pose bones use a +Z rest direction.
def keypose(name, poses):
    b = P[name]
    for fr, pitch, yaw, lean in poses:
        b.rotation_euler = Euler((radians(pitch), radians(yaw), -radians(lean)), "XYZ")
        b.keyframe_insert("rotation_euler", frame=fr, group=name)


def animator(name, knots):
    b = P[name]
    for f, amount in knots:
        b.location.y = amount * facectrl[name][2 if name.startswith("Blink") or name == "Open" else 3]
        b.keyframe_insert("location", index=1, frame=f, group=name)


def aim(f, x, z):
    b = P["Look"]
    b.location.x = x * 0.255
    b.location.y = z * 0.137
    for i in (0, 1):
        b.keyframe_insert("location", index=i, frame=f, group=b.name)


def curves(owner, label, cyclic=True):
    act = owner.animation_data.action
    act.name = label
    for fc in act.fcurves:
        pts = fc.keyframe_points
        for k in pts:
            k.interpolation = "BEZIER"
            k.handle_left_type = k.handle_right_type = "AUTO_CLAMPED"
        if cyclic:
            fc.modifiers.new("CYCLES")
    return act


def renderopts():
    sc.frame_start = 1
    sc.frame_end = 120
    sc.render.fps = 30
    sc.render.fps_base = 1.0
    sc.render.resolution_x = sc.render.resolution_y = 1080
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGB"
    sc.render.image_settings.compression = 20
    sc.render.filepath = "//frames/Lyra_####"
    sc.render.use_persistent_data = True
    sc.render.dither_intensity = 0.15
    sc.cycles.use_denoising = False
    sc.cycles.use_adaptive_sampling = False
    sc.cycles.samples = 8
    sc.cycles.use_animated_seed = False
    sc.cycles.max_bounces = 1
    sc.cycles.transparent_max_bounces = 24
    sc.timeline_markers.clear()


renderopts()
orbit = next(ob for ob in sc.objects if ob.name.startswith("Orbit  |"))
oldcam = sc.camera
oldcam.hide_set(True)
orbit.hide_set(True)
camdata = bpy.data.cameras.new("LYRA | Portrait")
camdata.type = "ORTHO"
camdata.ortho_scale = 4.96
camdata.passepartout_alpha = 1.0
cam = bpy.data.objects.new("Portrait | WINK", camdata)
oldcam.users_collection[0].objects.link(cam)
cam.location = (0, -10, 0.88)
cam.rotation_euler = (pi / 2, 0, 0)
sc.camera = cam


def animate():
    # Ease in from three-quarters, anticipate, tip into the wink, overshoot and settle.
    keypose(
        "Body",
        [
            (1, 0, -3, 0),
            (21, -0.4, -2, 0.44),
            (35, 0.3, 1, 0.89),
            (51, 1.5, 2, -1.34),
            (65, 1.05, 1.8, -1.15),
            (82, -0.4, -0.4, 0.68),
            (103, 0.25, -2.7, -0.2),
            (121, 0, -3, 0),
        ],
    )
    keypose(
        "Neck",
        [
            (1, -1, -2, 1.28),
            (17, -0.3, -1.65, 1.01),
            (30, 1, 1, 1.52),
            (36, 1.2, 1.56, 1.42),
            (50, 2.8, 0.35, -3.24),
            (62, 1.8, -0.53, -2.77),
            (79, -1.33, -0.32, 1.4),
            (96, -0.2, -1, 0.44),
            (121, -1, -2, 1.28),
        ],
    )
    keypose(
        "Head",
        [
            (1, -1.1, -7.2, 0.56),
            (11, -1.2, -7, 0.43),
            (25, 0.53, 0.5, 1.43),
            (34, 1, 2.1, 2.21),
            (38, 0.5, 1.2, 1.2),
            (49, -1.58, -4.7, -7.2),
            (55, -2.2, -4.25, -6.64),
            (63, -1.67, -3.28, -5.93),
            (76, -3, 1.04, 1.25),
            (87, -0.24, -1.71, -0.21),
            (99, -1.32, -5.8, -0.69),
            (111, -1.07, -7.01, 0.53),
            (121, -1.1, -7.2, 0.56),
        ],
    )
    # A quick look to camera, with independent blink sliders.
    for values in [
        (1, -0.12, -0.25),
        (10, -0.12, -0.22),
        (16, 0.58, 0.19),
        (22, 0.37, 0.02),
        (31, -0.18, -0.17),
        (38, -0.16, 0.05),
        (45, 0.075, 0.07),
        (54, 0.23, 0.12),
        (62, 0.19, 0.11),
        (72, -0.16, 0.07),
        (89, 0.14, 0),
        (101, 0.36, 0.12),
        (113, -0.09, -0.23),
        (121, -0.12, -0.25),
    ]:
        aim(*values)
    animator(
        "Blink.R",
        [
            (1, 0),
            (13, 0),
            (26, 0.016),
            (36, 0),
            (39, 0.04),
            (42, 0.52),
            (45, 1),
            (59, 1),
            (61, 0.92),
            (65, 0.36),
            (69, 0.02),
            (73, 0),
            (95, 0.016),
            (114, 0),
            (121, 0),
        ],
    )
    animator(
        "Blink.L",
        [
            (1, 0),
            (20, 0),
            (26, 0.02),
            (36, 0),
            (44, 0.035),
            (48, 0.079),
            (55, 0.029),
            (66, 0.018),
            (74, 0),
            (98, 0.012),
            (115, 0),
            (121, 0),
        ],
    )
    animator(
        "Brow.R",
        [
            (1, 0),
            (13, 0.03),
            (22, 0.47),
            (35, 0.16),
            (46, -0.54),
            (55, -0.32),
            (61, -0.26),
            (72, 0.44),
            (85, 0.04),
            (97, 0.11),
            (121, 0),
        ],
    )
    animator(
        "Brow.L",
        [
            (1, 0.16),
            (14, 0.18),
            (23, 0.27),
            (35, 0.1),
            (48, 0.57),
            (56, 0.52),
            (64, 0.45),
            (75, 0.15),
            (94, 0.25),
            (121, 0.16),
        ],
    )
    animator(
        "Cheek.R",
        [
            (1, 0),
            (26, 0.07),
            (38, 0.13),
            (47, 0.97),
            (57, 0.87),
            (65, 0.68),
            (81, 0.23),
            (100, 0.04),
            (121, 0),
        ],
    )
    animator(
        "Cheek.L",
        [(1, 0), (31, 0.05), (41, 0.22), (53, 0.60), (63, 0.54), (81, 0.19), (109, 0), (121, 0)],
    )
    animator(
        "Smile",
        [
            (1, 0.03),
            (13, 0.06),
            (27, 0.26),
            (36, 0.22),
            (47, 0.87),
            (54, 0.98),
            (65, 0.82),
            (79, 0.56),
            (97, 0.23),
            (115, 0.04),
            (121, 0.03),
        ],
    )
    animator(
        "Open",
        [
            (1, 0),
            (16, 0),
            (27, 0.12),
            (35, 0.03),
            (41, 0.17),
            (49, 0.77),
            (56, 0.65),
            (65, 0.44),
            (76, 0.12),
            (84, 0),
            (121, 0),
        ],
    )
    # Follow-through. The curl tips lag the skull, then swing back past equilibrium.
    for part, mult, lag in [
        ("Hair.L", 0.67, 2),
        ("Hair.R", 0.71, 1),
        ("Curl.L", 1, 0),
        ("Curl.R", 0.78, 3),
        ("Flyaway", -1.44, 3),
    ]:
        values = [
            (1, 0.23, 0.1, -1.2),
            (15, 0, 0.12, -1.1),
            (24, 0.7, -1.4, -1.45),
            (35, -0.52, 0.37, -1.88),
            (44, -0.18, 0.4, 2.63),
            (51, 0.31, 1.0, 5.3),
            (59, -0.53, -0.3, 3.46),
            (64, 0.16, 0.25, 3.85),
            (75, -0.67, -1.25, -2.24),
            (83, 0.38, 0.89, -0.4),
            (91, -0.18, -0.16, 0.19),
            (104, 0.15, 0.08, -0.5),
            (113, 0.2, 0.18, -1.13),
            (121, 0.23, 0.1, -1.2),
        ]
        keypose(
            part,
            [
                (t + (lag if t not in (1, 121) else 0), a * mult, b * mult, c * mult)
                for t, a, b, c in values
            ],
        )
    for j in range(3):
        m = [0.70, 0.224, 0.096][j]
        keypose(
            "Chain.%02d" % (j + 1),
            [
                (t + (j if 1 < t < 121 else 0), a * m, 0, c * m)
                for t, a, c in [
                    (1, 1.9, -1.84),
                    (12, 1.73, -2.0),
                    (23, 0.47, -2.15),
                    (32, -2.2, -4.67),
                    (38, -1.55, -2.25),
                    (44, -1.46, 7.48),
                    (50, -1.91, 14.94),
                    (56, -0.85, 9.86),
                    (61, -0.94, 11.04),
                    (68, 1.6, 3.6),
                    (75, 4, -5.51),
                    (81, 3, -1.9),
                    (89, 1.14, 0.34),
                    (101, 1.86, 0.39),
                    (114, 1.66, -2.13),
                    (121, 1.9, -1.84),
                ]
            ],
        )
    keypose(
        "Brooch",
        [
            (1, 0, 0, 0),
            (31, 0, 0, -0.83),
            (53, -1, 0, 2.23),
            (61, -0.57, 0, 1.31),
            (79, 0, 0, -1),
            (92, 0, 0, 0.23),
            (121, 0, 0, 0),
        ],
    )
    curves(rig, "LYRA • Wink | 120f • 30 fps")
    for f, x, z, size in [
        (1, -0.052, 0.87, 4.95),
        (12, -0.056, 0.875, 4.916),
        (28, 0.016, 0.874, 4.28),
        (37, 0.054, 0.867, 3.996),
        (50, -0.158, 0.849, 3.164),
        (57, -0.134, 0.87, 3.222),
        (65, -0.093, 0.878, 3.42),
        (79, 0.029, 0.899, 4.064),
        (98, -0.036, 0.88, 4.71),
        (114, -0.052, 0.87, 4.941),
        (121, -0.052, 0.87, 4.95),
    ]:
        cam.location.x = x
        cam.location.z = z
        camdata.ortho_scale = size
        cam.keyframe_insert("location", index=0, frame=f)
        cam.keyframe_insert("location", index=2, frame=f)
        camdata.keyframe_insert("ortho_scale", frame=f)
    curves(cam, "Dolly • Look at Lyra")
    curves(camdata, "Dolly • Frame size")
    for f, n in [
        (1, "Start  |  起始"),
        (16, "Look  |  对视"),
        (36, "Lift  |  预备"),
        (45, "Wink  |  闭眼"),
        (52, "Spark  |  星芒"),
        (60, "Release  |  睁眼"),
        (76, "Settle  |  回弹"),
        (115, "Loop  |  循环"),
    ]:
        sc.timeline_markers.new(n, frame=f)
    sc.frame_set(1)


# -------------------- Pose shapes for the rig -------------------------------
# Wire glyphs keep the panel self-contained and readable at any zoom level.
font = {
    " ": "",
    ".": "1020",
    "/": "0056",
    "A": "00031426345350 0252",
    "B": "00064655544303 034352514000",
    "C": "5546160501104051",
    "D": "00063655513000",
    "E": "56060050 0343",
    "F": "560600 0343",
    "G": "55461605110040515333",
    "H": "0006 5056 0353",
    "I": "0646 2620 0040",
    "J": "165651400011",
    "K": "0006 0156 2350",
    "L": "060050",
    "M": "0006235650",
    "N": "00065056",
    "O": "104051554616050110",
    "P": "00064655524303",
    "Q": "104051554616050110 3250",
    "R": "00064655544303 2350",
    "S": "554616050413435251401001",
    "T": "0656 2620",
    "U": "060110405156",
    "V": "062056",
    "W": "06011023405156",
    "X": "0650 0056",
    "Y": "062356 2320",
    "Z": "06560050",
}


def oval(x, y, w, h=None, n=48):
    if h is None:
        h = w
    return [(x + w * cos(i * 2 * pi / n), y + h * sin(i * 2 * pi / n)) for i in range(n + 1)]


def box(x, y, w, h, r=0.027):
    points = []
    for j, (u, v) in enumerate([(1, 1), (-1, 1), (-1, -1), (1, -1)]):
        for i in range(6):
            a = (j + i / 5) * pi / 2
            points.append((x + u * (w * 0.5 - r) + r * cos(a), y + v * (h * 0.5 - r) + r * sin(a)))
    return points + [points[0]]


def diamond(x, y, w, h):
    return [(x + w, y), (x, y + h), (x - w, y), (x, y - h), (x + w, y)]


def label(t, x, y, h):
    a = h / 6
    paths = []
    for j, letter in enumerate(t):
        x0 = x + (j * 8 - len(t) * 4 + 1.5) * a
        for segment in font[letter].split():
            paths.append(
                [
                    (x0 + int(segment[k]) * a, y + (int(segment[k + 1]) - 3) * a)
                    for k in range(0, len(segment), 2)
                ]
            )
    return paths


def widget(name, paths, width=2):
    vs = []
    ed = []
    for path in paths:
        pos = len(vs)
        vs.extend((x, y, 0) for x, y in path)
        ed.extend((i, i + 1) for i in range(pos, len(vs) - 1) if (V(vs[i]) - V(vs[i + 1])).length > 1e-6)
    m = bpy.data.meshes.new("CTRL • " + name)
    m.from_pydata(vs, ed, [])
    m.update()
    ob = bpy.data.objects.new("WGT • " + name, m)
    ob.use_fake_user = True
    ob.hide_render = True
    b = P[name]
    b.custom_shape = ob
    b.use_custom_shape_bone_size = False
    if hasattr(b, "custom_shape_wire_width"):
        b.custom_shape_wire_width = width
    return ob


board = [
    box(0, 0.993, 1.85, 3.53, 0.138),
    [(-0.855, 2.472), (0.855, 2.472)],
    [(-0.855, 1.174), (0.855, 1.174)],
    [(-0.855, 0.568), (0.855, 0.568)],
    [(-0.855, 0.014), (0.855, 0.014)],
    [(-0.855, -0.586), (0.855, -0.586)],
    diamond(-0.724, 2.618, 0.05, 0.066),
    diamond(0.724, 2.618, 0.05, 0.066),
]
board += label("LYRA / FACE", 0, 2.614, 0.082)
board += label("R  /  L", 0, -0.682, 0.055)
for side, sg in [("R", -1), ("L", 1)]:
    for text, h in [("BROW", 2.325), ("BLINK", 1.748), ("CHEEK", 0.477)]:
        board += label(text + " " + side, 0.445 * sg, h, 0.059)
board += (
    label("GAZE", 0, 1.084, 0.054)
    + label("SMILE", -0.445, -0.10, 0.061)
    + label("OPEN", 0.445, -0.10, 0.061)
)
for name, (x, z, a, b, w) in facectrl.items():
    if name == "Look":
        board += [
            box(x, z, 0.743, 0.392, 0.064),
            [(-0.366, z), (-0.278, z)],
            [(0.366, z), (0.278, z)],
            [(0, z + 0.189), (0, z + 0.132)],
            [(0, z - 0.189), (0, z - 0.132)],
        ]
        widget(name, [oval(0, 0, 0.09, 0.057), oval(0, 0, 0.032), diamond(0, 0, 0.012, 0.014)], 3)
        continue
    board += [[(x, z + a), (x, z + b)]]
    for h in [z + a, z + b]:
        board += [[(x - 0.077, h), (x + 0.077, h)]]
    board += [[(x - 0.18, z + a), (x - 0.18, z + b)]]
    for k in range(5):
        h = z + a + (b - a) * k / 4
        board += [[(x - 0.18, h), (x - 0.18 + (0.038 if k % 2 == 0 else 0.022), h)]]
    shape = (
        [box(0, 0, 0.244, 0.087, 0.037), [(0.076, 0), (-0.076, 0)]]
        if not name.startswith("Blink")
        else [oval(0, 0, 0.128, 0.053), oval(0, 0, 0.033, n=20)]
    )
    widget(name, shape, 3)
widget("Panel", board, 1.25)
widget(
    "Root",
    [box(0, 0, 2.97, 0.168, 0.059), diamond(-1.307, 0, 0.076, 0.055), diamond(1.307, 0, 0.076, 0.055)]
    + label("ROOT", 0, 0, 0.075),
)
widget(
    "Body",
    [box(0, 0.42, 2.65, 0.256, 0.115), [(-1.19, 0.416), (-1.01, 0.416)], [(1.19, 0.416), (1.01, 0.416)]],
)
widget("Neck", [oval(0, 0.085, 0.427, 0.096), [(0, 0.183), (0, 0.23)]])
widget(
    "Head",
    [
        oval(0, 1.008, 1.192, 1.331, 100),
        [(-0.095, 2.331), (0, 2.43), (0.095, 2.331)],
        [(1.188, 1.008), (1.281, 1.008)],
        [(-1.188, 1.008), (-1.281, 1.008)],
    ],
    2.4,
)
for n in ["Curl.L", "Curl.R", "Hair.L", "Hair.R"]:
    sgn = 1 if n.endswith("L") else -1
    x = sgn * (0.333 if n.startswith("Curl") else 0.715)
    y = -0.66 if n.startswith("Curl") else -0.71
    widget(
        n,
        [[(0, 0), (x * 0.58, y * 0.34), (x, y + 0.144)], oval(x, y, 0.145), diamond(x, y, 0.063, 0.076)],
    )
widget(
    "Flyaway",
    [
        [(-0.05, 0.04), (-0.36, 0.385), (-0.58, 0.385)],
        oval(-0.7, 0.385, 0.12),
        diamond(-0.7, 0.385, 0.044, 0.052),
    ],
)
for n in ("Chain.01", "Chain.02", "Chain.03", "Brooch"):
    k = 0.038 if n.startswith("Chain") else 0.07
    widget(n, [diamond(0, 0, k, 1.22 * k), [(0, -1.22 * k), (0, -1.91 * k)]])


# -------------------- Optional wink accents, built out of keyed 3D meshes -----
def sparkle_accent():
    def glow(n, c):
        m = bpy.data.materials.new(n)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        e = nt.nodes.new("ShaderNodeEmission")
        e.inputs[0].default_value = (*c, 1)
        m.diffuse_color = (*c, 1)
        m.cycles.emission_sampling = "NONE"
        o = nt.nodes.new("ShaderNodeOutputMaterial")
        o.location = (290, 0)
        nt.links.new(e.outputs[0], o.inputs[0])
        return m

    light = glow("Pearl | centre", (1.55, 1.33, 1.1))
    honey = glow("Honey | edging", (1.22, 0.664, 0.094))
    aqua = glow("Pool | edging", (0.26, 1.04, 1.16))
    bone = data.bones["Head"]
    parent_inv = (bone.matrix_local @ Matrix.Translation(V((0, bone.length, 0)))).inverted()

    def star(n, clr, x, z, drift, peak, size, life, angle, spin, aspect=0.715):
        verts = [(0, -0.018, 0)]
        polys = []
        # Two nested, four-point, curved glints with a bright core.
        pts = []
        for i in range(32):
            theta = 2 * pi * i / 32
            c = cos(theta)
            s = sin(theta)
            pts.append((aspect * c**5, s**5))
        for r in [0.70, 1]:
            verts.extend([(r * u, 0.014 * (r - 0.7), r * v) for u, v in pts])
        for i in range(32):
            j = (i + 1) % 32
            polys.extend([(0, i + 1, j + 1), (i + 1, i + 33, j + 33, j + 1)])
        me = bpy.data.meshes.new(n)
        me.from_pydata(verts, [], polys)
        me.update()
        me.materials.append(light)
        me.materials.append(clr)
        for p in me.polygons:
            p.material_index = p.index % 2
        ob = bpy.data.objects.new(n, me)
        fx.objects.link(ob)
        ob.parent = rig
        ob.parent_type = "BONE"
        ob.parent_bone = "Head"
        ob.matrix_parent_inverse = parent_inv
        ob.visible_shadow = False
        for t, r in [(-0.38, 0.00001), (-0.19, 0.56), (0, 1), (0.26, 0.71), (0.62, 0.00001)]:
            fr = round(peak + life * t)
            ob.location = (
                x + (0.076 if n[:2] != "07" else 0.0) + t * drift[0],
                -1.595,
                z + t * drift[1],
            )
            ob.rotation_euler[1] = radians(angle + spin * t)
            ob.scale = (size * r,) * 3
            for channel in ["location", "scale", "rotation_euler"]:
                ob.keyframe_insert(data_path=channel, frame=fr)
        curves(ob, "Spark • " + n, False)

    star("01 • Comet", honey, -1.063, 1.09, (-0.324, 0.361), 51, 0.165, 23, 23, 57)
    star("02 • Satellite", aqua, -1.238, 0.848, (-0.41, 0.108), 54, 0.083, 21, -17, -55)
    star("03 • Ray", light, -0.889, 1.248, (-0.08, 0.36), 55, 0.071, 16, 18, 34)
    star("04 • Dust", honey, -1.363, 1.091, (-0.56, 0.244), 57, 0.040, 16, -12, -21)
    star("05 • Dust", light, -1.053, 0.71, (-0.30, -0.18), 51, 0.043, 17, 8, 60)
    star("06 • Echo", light, -1.155, 1.40, (-0.31, 0.61), 58, 0.047, 15, 12, 53)
    star("07 • Lens", honey, 0.733, 0.973, (0, 0.03), 61, 0.081, 15, 15, -35)


for bone in data.bones:
    for group in list(bone.collections):
        if group != groups[spec[bone.name]]:
            group.unassign(bone)
    assert groups[spec[bone.name]] in list(bone.collections)
for txt in bpy.data.texts:
    if txt.name.startswith("START_HERE"):
        txt.clear()
        txt.write("""星涟 / Lyra v5                         Blender 4.3.2
─────────────────────────────────────────────
01    动画和操控
Lyra_Wink_v5.blend   空格播放，帧 1–120，30 fps。第 52 帧查看眨眼。
Lyra_Rig_v5.blend    无动作的绑定版，适合直接摆姿和制作新动画。
角色右眼是画面左侧的眼睛，角色左眼戴着单片镜。
第 16 帧和第 100 帧可检查横向视线，眨眼特写在第 52 帧。

选择 LYRA_RIG，进入姿态模式。正面视图下使用角色右方的表情面板。
点击彩色滑块，按 G 移动，左键确认。按 Alt + G 恢复选中滑块。
Blink.R / Blink.L   向下闭眼，独立控制。
Brow.R / Brow.L    上下调整眉毛。Cheek.R / Cheek.L 向上提颊。
Look               在 GAZE 方框中移动双眼的视线。
Smile              向上拉起嘴角。Open 向下张嘴。
Head / Neck / Body    用 R 旋转。Alt + R 恢复。
Hair / Curl / Flyaway 调整侧发、发梢、呆毛。
Chain.01–03 / Brooch  调整单片镜链和胸针坠饰。
Root    全局位置、旋转和缩放。

动画版默认采用干净的相机视图。打开叠加层和正面视图即可编辑骨骼。
单独隐藏星芒时，在大纲视图中关闭 09 | Starlight 集合的渲染。
复制或更换动作时请留意推镜和星芒分别存放在相机、相机数据和星芒对象上。
全身未建模。本工程仅绑定已有头像及肩颈。次级动作使用手工关键帧。

02    彩色布线，独立展示副本。
03    眼下三角布线，与成品共用面网格。
      动画版第 1 至 120 帧可直接播放右眼布线，跳到第 0 帧看左眼。
      无动作绑定版第 1 帧为左眼，第 2 帧为右眼。
      Wire | Cheek 修改器的 Highlight 开关控制四条边的高亮。
""")


# Keep the rig active in Pose Mode. The neutral file has no animation on the
# subject. The two files are separate so resetting a pose never overwrites a take.
def configure_view(demo):
    active()
    if rig.mode != "POSE":
        bpy.ops.object.mode_set(mode="POSE")
    for b in data.bones:
        b.select = False
    data.bones.active = data.bones["Blink.R"]
    data.bones.active.select = True
    for area in bpy.context.screen.areas:
        if area.type == "VIEW_3D":
            space = area.spaces.active
            reg = space.region_3d
            space.camera = cam
            space.shading.type = "MATERIAL"
            space.shading.use_scene_lights = True
            space.shading.use_scene_world = True
            space.shading.show_backface_culling = False
            space.overlay.show_overlays = not demo
            for prop, v in {
                "show_floor": False,
                "show_axis_x": False,
                "show_axis_y": False,
                "show_cursor": False,
                "show_extras": False,
                "show_bones": True,
                "show_relationship_lines": False,
                "show_ortho_grid": False,
                "show_text": True,
                "show_object_origins": False,
                "show_outline_selected": False,
            }.items():
                if hasattr(space.overlay, prop):
                    setattr(space.overlay, prop, v)
            space.show_gizmo = not demo
            space.show_region_ui = False
            reg.view_distance = 6.38
            reg.view_location = V((1.045, 0, 0.754))
            reg.view_rotation = Euler((pi / 2, 0, 0)).to_quaternion()
            reg.view_perspective = "CAMERA" if demo else "ORTHO"
            reg.view_camera_zoom = 0 if demo else 6
        elif area.type == "PROPERTIES":
            area.spaces.active.context = "DATA"
    bpy.context.view_layer.update()


def save_file(n):
    path = dst / (n + ".blend")
    index = 0
    while path.exists():
        index += 1
        path = dst / (n + "_%02d.blend" % index)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(path), compress=True, relative_remap=False, copy=True)
    print("File assembled", n, flush=True)


sc.name = "01   |   LYRA • 星涟   /   RIG"
sc.frame_set(1)
configure_view(False)
save_file("Lyra_Rig_v5")
sc.name = "01   |   LYRA • 星涟   /   WINK"
animate()
sparkle_accent()
# Scrub the same take in a head-stabilised close-up of the deforming cage.
study.name = "03   |   Wink • 眼下三角布线"
study.timeline_markers.clear()
study.timeline_markers.new("Left | 角色左眼", frame=0).camera = study.objects["Cheek L"]
study.timeline_markers.new("Right | 角色右眼", frame=1).camera = study.objects["Cheek R"]
study.frame_start = 1
study.frame_end = 120
study.render.fps = 30
study.render.filepath = "//topology/Cheek_####"
for f, tag in [(36, "Open"), (42, "Half"), (52, "Wink"), (69, "Reopen")]:
    study.timeline_markers.new(tag, frame=f)
study.frame_set(1)
study.camera = study.objects["Cheek R"]
sc.frame_set(1)
configure_view(True)
save_file("Lyra_Wink_v5")
