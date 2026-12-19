"""面部绑定。仅适用于此例的固定拓扑。先加眼睑内翻环，再建修正形态、动作与面板。"""

import bpy, math
import numpy as np
from math import sin, cos, pi, exp, sqrt
from mathutils import Vector, Matrix

S = bpy.context.scene
C = {int(c.name[:2]): c for c in S.collection.children}
F = next(o for o in C[1].objects if o.name.startswith("Face"))
assert len(F.data.vertices) == 2466 and len(F.vertex_groups["Mouth rim"].name) > 0
S.frame_set(1)
cam = S.camera
basis = cam.rotation_euler.to_matrix() @ Matrix.Rotation(-pi / 2, 3, "X")
bp = lambda x, y, z: basis @ Vector((x, y, z))


def clamp(t):
    return min(max(t, 0.0), 1.0)


def smooth(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def mix(u, v, t):
    return (1 - t) * u + t * v


def xyz(p):
    return float(p[0]) * 0.01, float(p[1]) * 0.01, (140.0 - float(p[2])) * 0.01


def work(p):
    return np.array([p[0] * 100, p[1] * 100, 140 - p[2] * 100])


def ws(ob):
    return np.array([work(v.co) for v in ob.data.vertices])


def ew(x, h=188):
    return -107.8 + 0.00445 * x * x + 0.003 * (h - 188) ** 2 - 3.5 * exp(-(((abs(x) - 60) / 26) ** 2))


def data(p):
    return np.ascontiguousarray((p - [0.0, 0.0, 140.0]) * [0.01, 0.01, -0.01], dtype="f").reshape(-1)


def reset(ob):
    if ob.data.shape_keys:
        ob.data.shape_keys.animation_data_clear()
        ob.shape_key_clear()


def base(ob, p):
    ob.data.vertices.foreach_set("co", data(p))
    ob.data.update()


def mat_rgb(code):
    q = [int(code[i : i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in q)


def coll(n):
    c = bpy.data.collections.new(n)
    S.collection.children.link(c)
    return c


def makeob(n, mesh, c):
    o = bpy.data.objects.new(n, mesh)
    c.objects.link(o)
    return o


def labelmat(n, c):
    m = bpy.data.materials.new(n)
    m.diffuse_color = (*mat_rgb(c), 1)
    return m


for o in list(S.objects):
    o.select_set(False)
    if o.type == "MESH":
        reset(o)
for a in list(bpy.data.actions):
    if a.users == 0:
        bpy.data.actions.remove(a)
S.timeline_markers.clear()
for t in list(bpy.data.texts):
    if t.name.startswith("读我"):
        bpy.data.texts.remove(t)
S.name = "星涡   |   Face performance"
rigcol = coll("00  /  表情控制  •  Controls")
guides = coll("10  /  面板标记  •  Board")
widgets = coll("11  /  控制器形状  •  Widgets")
widgets.hide_render = True
widgets.hide_viewport = True
guides.hide_render = True
guides.hide_select = True
arm = bpy.data.armatures.new("星涡  |  Facial armature")
rig = makeob("FACE RIG   |   选中后进入姿态模式", arm, rigcol)
rig.show_in_front = True
arm.display_type = "STICK"
arm.show_names = False
for x in ["01  •  Face controls", "02  •  Head & root", "03  •  Deform"]:
    arm.collections.new(x)
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")


def bone(n, head, parent=None, tail=None, length=0.25, group=2, board=False):
    e = arm.edit_bones.new(n)
    e.head = head
    e.tail = (
        Vector(head) + (bp(0, length, 0) if board else Vector((0, length, 0)))
        if tail is None
        else Vector(tail)
    )
    e.align_roll(bp(0, 0, 1) if board else Vector((0, 0, 1)))
    if parent:
        e.parent = arm.edit_bones[parent]
    e.use_deform = group == 2
    arm.collections[group].assign(e)
    return e


bone("ROOT", (0, 0, -2.19), length=0.62, group=1)
bone("Head", bp(2.43, -1.7, -1.96), "ROOT", length=0.14, group=1)
bone("DEF.Head", (0, -0.01, -0.82), "ROOT", length=0.6)
bone("DEF.Jaw", (0, -0.17, -0.70), "DEF.Head", length=0.3)
bone("DEF.UpperTeeth", (0, -1.01, -1.02), "DEF.Head", length=0.16)
bone("DEF.LowerTeeth", (0, -1.01, -1.26), "DEF.Jaw", length=0.16)
bone("DEF.Tongue", (0, -0.99, -1.20), "DEF.Jaw", length=0.22)
for s, sf in [(-1, "R"), (1, "L")]:
    bone("DEF.Iris." + sf, (s * 0.57, -0.95, -0.47), "DEF.Head", length=0.28)
    bone("DEF.Brow." + sf, (s * 0.56, -1.12, 0.13), "DEF.Head", length=0.20)
    bone("DEF.Corner." + sf, (s * 0.18, -1.085, -1.13), "DEF.Head", length=0.14)
# Sideboard. Local X and Z axes in the camera plane. L/R are the character's sides.
# name, abscissa, ordinate, left, right, down, up, icon, colour, caption
P = 3.45
board = [
    ("Brow.R", -1.02, 1.41, 0.22, 0.22, 0.15, 0.15, "brow", "6eecdb", "BROW R"),
    ("Brow.L", 1.02, 1.41, 0.22, 0.22, 0.15, 0.15, "brow", "6eecdb", "BROW L"),
    ("Blink", 0, 1.57, 0, 0, 0.31, 0, "both", "ffe497", "BLINK"),
    ("Lid.R", -1.02, 0.71, 0, 0, 0.34, 0, "eye", "75d6ff", "LID R"),
    ("Lid.L", 1.02, 0.71, 0, 0, 0.34, 0, "eye", "75d6ff", "LID L"),
    ("Look", 0, 0.562, 0.38, 0.38, 0.21, 0.21, "target", "ffe497", "LOOK"),
    ("Cheeks", 0, -0.285, 0, 0, 0, 0.255, "up", "7fe8df", "CHEEKS"),
    ("Corner.R", -1.02, -0.36, 0.18, 0.18, 0.175, 0.175, "corner", "ffa1c7", "SMILE R"),
    ("Corner.L", 1.02, -0.36, 0.18, 0.18, 0.175, 0.175, "corner", "ffa1c7", "SMILE L"),
    ("Mouth", 0, -0.75, 0.37, 0.37, 0.49, 0, "mouth", "ff93b6", "JAW + WIDTH"),
    ("Round", -1.02, -1.36, 0, 0, 0, 0.36, "o", "ffafc8", "ROUND"),
    ("Teeth", 1.02, -1.36, 0, 0, 0, 0.36, "teeth", "ffafc8", "TEETH"),
    ("Tongue", 0, -1.96, 0.24, 0.24, 0.14, 0.14, "tongue", "dac0ff", "TONGUE"),
]
D = {r[0]: r for r in board}
for n, x, z, *_ in board:
    bone(n, bp(P + x, -1.7, z), "ROOT", length=0.12, group=0, board=True)
bpy.ops.object.mode_set(mode="POSE")
pbs = rig.pose.bones
for b in pbs:
    b.rotation_mode = "XYZ"
    if b.name.startswith("DEF."):
        b.bone.hide_select = True
for n, x, z, l, r, d, u, icon, c, caption in board:
    b = pbs[n]
    b.lock_rotation = (True, True, True)
    b.lock_scale = (True, True, True)
    b.lock_location = (not (l or r), True, not (u or d))
    con = b.constraints.new("LIMIT_LOCATION")
    con.name = "Range  |  行程"
    con.owner_space = "LOCAL"
    con.use_transform_limit = True
    for k, lo, hi in [("x", -l, r), ("y", 0, 0), ("z", -d, u)]:
        setattr(con, "use_min_" + k, True)
        setattr(con, "use_max_" + k, True)
        setattr(con, "min_" + k, lo)
        setattr(con, "max_" + k, hi)
pbs["Head"].lock_location = (True,) * 3
pbs["Head"].lock_scale = (True,) * 3
pbs["ROOT"].lock_rotation = (True,) * 3
pbs["ROOT"].lock_scale = (True,) * 3
copy = pbs["DEF.Head"].constraints.new("COPY_ROTATION")
copy.name = "Turn • 转头"
copy.target = rig
copy.subtarget = "Head"
copy.target_space = "LOCAL"
copy.owner_space = "LOCAL"
arm.collections[2].is_visible = False
bpy.ops.object.mode_set(mode="OBJECT")
# Driver sources are evaluated control bone transforms; no Python expressions outside Blender's simple subset.
spec = {
    "a": ("Mouth", "Z", -0.49),
    "w": ("Mouth", "X", 0.37),
    "r": ("Round", "Z", 0.36),
    "e": ("Teeth", "Z", 0.36),
    "b": ("Blink", "Z", -0.31),
    "c": ("Cheeks", "Z", 0.255),
    "g": ("Look", "X", 0.38),
    "v": ("Look", "Z", 0.21),
    "t": ("Tongue", "Z", 0.14),
    "q": ("Tongue", "X", 0.24),
}
for side, i in [("L", "l"), ("R", "k")]:
    for name, p, axis, rng in [
        ("Lid", "blink", "Z", -0.34),
        ("Brow", "arch", "Z", 0.15),
        ("Brow", "tilt", "X", 0.22),
        ("Corner", "sm", "Z", 0.175),
        ("Corner", "pull", "X", 0.18),
    ]:
        spec[p + i] = (name + "." + side, axis, rng)


def drive(target, prop, expression, variables, index=None):
    f = target.driver_add(prop, index) if index is not None else target.driver_add(prop)
    drv = f.driver
    drv.type = "SCRIPTED"
    for var in variables.split():
        n, axis, rng = spec[var]
        a = drv.variables.new()
        a.type = "TRANSFORMS"
        a.name = var
        ta = a.targets[0]
        ta.id = rig
        ta.bone_target = n
        ta.transform_type = "LOC_" + axis
        ta.transform_space = "LOCAL_SPACE"
    import re

    expr = expression
    for var in variables.split():
        expr = re.sub(r"\b" + var + r"\b", "(" + var + "/" + str(spec[var][2]) + ")", expr)
    assert len(expr) < 250, (prop, expr)
    drv.expression = expr
    return f


def bone_drive(n, i, expr, vars, prop="location"):
    return drive(pbs[n], prop, expr, vars, i)


def morph(ob, name, p, expr, vars, neg=False):
    if not ob.data.shape_keys:
        ob.shape_key_add(name="Basis", from_mix=False)
    key = ob.shape_key_add(name=name, from_mix=False)
    key.data.foreach_set("co", data(p))
    if neg:
        key.slider_min = -1.0
    key.slider_max = 1.0
    drive(key, "value", expr, vars)
    return key


def skin(ob, weights):
    for name, wt in weights.items():
        gr = ob.vertex_groups.get(name) or ob.vertex_groups.new(name=name)
        if np.isscalar(wt):
            gr.add(list(range(len(ob.data.vertices))), wt, "REPLACE")
        else:
            for i, w in enumerate(wt):
                if w > 1e-7:
                    gr.add([i], float(w), "REPLACE")
    m = ob.modifiers.new("绑定  |  Face rig", "ARMATURE")
    m.object = rig
    m.use_deform_preserve_volume = False
    ob.modifiers.move(len(ob.modifiers) - 1, 0)


def rider(ob, name="DEF.Head"):
    mat = ob.matrix_world.copy()
    ob.parent = rig
    ob.parent_type = "BONE"
    ob.parent_bone = name
    ob.matrix_world = mat


# Jaw hinge, dental arches, tongue and eye/brow slides.
bone_drive("DEF.Jaw", 0, "0.058*a", "a", "rotation_euler")
bone_drive("DEF.UpperTeeth", 2, "-0.096*e-0.018*a", "a e")
bone_drive("DEF.LowerTeeth", 2, "0.096*e+0.015*a-0.036*a*(1-e)", "a e")
bone_drive("DEF.LowerTeeth", 1, "0.108*(1-e)", "e")
bone_drive("DEF.LowerTeeth", 2, "0.56+0.44*e", "e", "scale")
bone_drive("DEF.Tongue", 2, "0.035*a+0.033*r-0.019*e+0.038*t", "a r e t")
bone_drive("DEF.Tongue", 0, "0.047*q", "q")
bone_drive("DEF.Tongue", 1, "0.019*e-0.009*r", "e r")
for side, i, s in [("L", "l", 1), ("R", "k", -1)]:
    # Tangent-plane slide, with per-vertex depth compensation below.
    bone_drive("DEF.Iris." + side, 0, ".124*g", "g")
    bone_drive("DEF.Iris." + side, 2, ".078*v", "v")
    bone_drive("DEF.Brow." + side, 2, ".099*arch" + i, "arch" + i)
    bone_drive("DEF.Brow." + side, 0, ".026*tilt" + i, "tilt" + i)
    bone_drive("DEF.Corner." + side, 2, ".045*sm" + i, "sm" + i)
    bone_drive("DEF.Corner." + side, 0, ".038*pull" + i, "pull" + i)
bpy.context.view_layer.update()
for o in list(C[1].objects):
    if o != F:
        rider(o)
# Recess the white of the eye by adding a thin contiguous return loop at each lid.
# The moving lids actually occlude each iris. No vertically flattened irises are used.
orig = F.data
V = list(ws(F))
polys = []
idx = []
rim = {}
for j in [310, 691]:
    for q in range(30):
        ii = j + q
        rim[ii] = len(V)
        x, y, h = V[ii]
        V.append((x, y + 5.05, h))
for p in orig.polygons:
    ids = list(p.vertices)
    if p.material_index == 1:
        ids = [rim.get(v, v) for v in ids]
    polys.append(ids)
    idx.append(p.material_index)
for j in [310, 691]:
    for u in range(30):
        i = j + u
        k = j + (u + 1) % 30
        polys.append([i, k, rim[k], rim[i]])
        idx.append(1)
for j in [310, 691]:
    for q in range(j + 30, j + 91):
        x, y, h = V[q]
        V[q] = [x, ew(x, h) + 5.2, h]
mesh = bpy.data.meshes.new("Face • Orbital rims and visemes")
mesh.from_pydata([xyz(p) for p in V], [], polys)
mesh.update()
for m in orig.materials:
    mesh.materials.append(m)
mesh.polygons.foreach_set("material_index", np.array(idx, dtype="i"))
oldcols = np.empty((len(orig.vertices), 4), "f")
orig.color_attributes["Rose"].data.foreach_get("color", oldcols.ravel())
newcols = np.vstack([oldcols, np.tile([1.0, 0.93, 0.94, 1.0], (60, 1))]).astype("f")
import bmesh

bm = bmesh.new()
bm.from_mesh(mesh)
bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
bm.to_mesh(mesh)
bm.free()
mesh.color_attributes.new(name="Rose", type="FLOAT_COLOR", domain="POINT").data.foreach_set(
    "color", newcols.ravel()
)
for p in mesh.polygons:
    p.use_smooth = True
F.data = mesh
F.vertex_groups.clear()
for n, v in [
    ("Orbit.L", list(range(310, 340))),
    ("Orbit.R", list(range(691, 721))),
    ("Mouth rim", list(range(926, 962))),
]:
    F.vertex_groups.new(name=n).add(v, 1, "REPLACE")
V = np.array(V)
Y = V.copy()


def lid(x):
    t = (abs(x) - 60.0) / 33.0
    return 197 + 1.1 * t - 2.8 * t * t


def close_expr(i):
    return "min(1,b+blink" + i + ")", "b blink" + i


def cheek_expr(i):
    return "c*(1-min(1,b+blink" + i + "))", "c b blink" + i


for j, i, s, side in [(310, "l", 1, "L"), (691, "k", -1, "R")]:
    B = V.copy()
    K = V.copy()
    for q in range(j - 120, j + 91):
        x, y, h = V[q]
        w = min(1.0, ((q - (j - 120)) // 30 + 1) / 5.0)
        g = clamp((h - 182) / 20)
        dz = (lid(x) - h) * w * (0.998 if q >= j else 1)
        if q < j:
            xx, yy, hh = V[j + (q - j) % 30]
            dz = (lid(xx) - hh) * w**1.46
            g = clamp((hh - 182) / 20)
        B[q, 2] += dz
        B[q, 1] += min(0, (ew(x, h + dz) - ew(x, h))) * w
        K[q, 2] -= 5.95 * g * w**1.23
        K[q, 1] -= w * 0.64 * g
        if q in rim:
            B[rim[q]] = B[q] + [0, 5.05, 0]
            K[rim[q]] = K[q] + [0, 5.05, 0]
    morph(F, "Lid seal." + side, B, *close_expr(i))
    morph(F, "Lower lid." + side, K, *cheek_expr(i))
    brow = V.copy()
    for k, (x, y, h) in enumerate(V):
        if s * x > 5 and y < -54 and 60 < h < 164:
            brow[k, 2] -= 3.6 * exp(-(((abs(x) - 51) / 37) ** 2) - ((h - 123) / 22) ** 2)
    morph(F, "Forehead." + side, brow, "arch" + i, "arch" + i, True)
# The same cage carries all mouth targets. Rings fade out to the cheek and into the oral cavity.
# Index 926 is the lip boundary, made of 36 points.
deform = {
    tag: V.copy()
    for tag in ["Jaw open", "Width", "Funnel", "Teeth spread", "Vowel O", "Lip roll", "Mouth purse"]
}
wl = np.zeros(len(V))
wr = wl.copy()
jaw = wl.copy()
for k, (x, y, h) in enumerate(V):
    jaw[k] = smooth((h - 250) / 27) * smooth((-y + 50) / 120) * smooth((110 - abs(x)) / 48)
    if 782 <= k < 1142:
        r = (k - 782) // 36
        ii = (k - 782) % 36
        a = V[926 + ii, 0] / 18.0
        b = (V[926 + ii, 2] - 255 + 2.35 * a * a) / 0.28
        b = math.copysign(sqrt(max(0.0, 1.0 - a * a)), b) if abs(b) > 0.01 else 0
        w = [0.13, 0.34, 0.57, 0.8, 1, 1, 0.83, 0.49, 0.18, 0.03][r]
        jaw[k] = (0.16 + 0.56 * (b + 1) * 0.5) * (0.83 if r >= 7 else 1.0)
        smoothX = math.copysign(abs(a) ** 0.62, a) - a
        smoothZ = math.copysign(abs(b) ** 0.67, b) - b
        deform["Jaw open"][k] += [0, -0.85 * w, (12.2 * b + 1.6 * a * a - 0.15) * w]
        deform["Width"][k] += [10.6 * a * w, 1.5 * a * a * w, 0]
        deform["Funnel"][k] += [-12 * a * w, -3.2 * w, 1.35 * a * a * w]
        deform["Teeth spread"][k] += [15 * smoothX * w, 0, (2.55 * smoothZ + 0.7 * a * a) * w]
        deform["Vowel O"][k] += [0, -1.24 * w, (0.2 - 1.25 * a * a) * w]
        deform["Lip roll"][k] += [0, -1.4 * abs(b) * w, 0]
        deform["Mouth purse"][k] += [0, 0, 1.55 * w * a * a]
        corner = (abs(a) ** 2.9) * w
        if x > 0:
            wl[k] = corner
        else:
            wr[k] = corner
    elif 220 < h < 283 and y < -58:
        w = exp(-(((abs(x) - 29) / 19) ** 2) - ((h - 254) / 12) ** 2) * 0.16
        if x > 0:
            wl[k] = w
        else:
            wr[k] = w
jaw = np.minimum(jaw, 1 - np.maximum(wl, wr))
skin(F, {"DEF.Head": 1 - wl - wr - jaw, "DEF.Jaw": jaw, "DEF.Corner.L": wl, "DEF.Corner.R": wr})
for tag, expr, vars, neg in [
    ("Jaw open", "a", "a", 0),
    ("Width", "max(w,(-12+12*r)/10.6)", "w r", 1),
    ("Funnel", "r", "r", 0),
    ("Teeth spread", "e", "e", 0),
    ("Vowel O", "r*a", "r a", 0),
    ("Lip roll", "r*(1-a)", "r a", 0),
    ("Mouth purse", "r*(1-a)", "r a", 0),
]:
    morph(F, tag, deform[tag], expr, vars, neg)
# Tilt and parallax correctives on the eye discs and catchlights.
for ob in list(C[2].objects):
    P0 = ws(ob)
    side = "L" if P0[:, 0].mean() > 0 else "R"
    p = P0.copy()
    isiris = "iris" in ob.name
    for k, (x, y, h) in enumerate(P0):
        p[k, 1] = ew(x, h) + (
            2.35 + 0.28 * (y - ew(x, h)) if isiris else 1.19 + 0.24 * (y - ew(x, h) + 2.25)
        )
    base(ob, p)
    skin(ob, {"DEF.Iris." + side: 1.0})
    for nm, expr, var, dx, dh in [
        ("Right", "max(0,g)", "g", 12.4, 0),
        ("Left", "max(0,-g)", "g", -12.4, 0),
        ("Up", "max(0,v)", "v", 0, -7.8),
        ("Down", "max(0,-v)", "v", 0, 7.8),
    ]:
        tar = p.copy()
        for k, (x, y, h) in enumerate(p):
            tar[k, 1] += ew(x + dx, h + dh) - ew(x, h)
        morph(ob, nm, tar, expr, var)
# Lip-corner ink tucks behind the face as an opening takes over.
for ob in list(C[3].objects):
    p = ws(ob)
    side, i, sign = ("L", "l", 1) if p[:, 0].mean() > 0 else ("R", "k", -1)
    nm = ob.name
    if "唇角" in nm:
        dest = p.copy()
        dest[:, 1] += 10
        dest[:, 0] *= 0.66
        morph(ob, "Tuck", dest, "min(1,a*7+r*2+abs(w)*1.7)", "a r w")
        ww = np.minimum(1, (np.abs(p[:, 0]) / 18) ** 2.7)
        skin(ob, {"DEF.Corner." + side: ww, "DEF.Head": 1 - ww})
    elif "眉" in nm:
        tar = p.copy()
        tar[:, 2] += (np.abs(p[:, 0]) - 56) * 0.23 * sign
        morph(ob, "Arch", tar, "tilt" + i, "tilt" + i, True)
        w = 1.0 if "柳眉" in nm else 0.48
        skin(ob, {"DEF.Brow." + side: w, "DEF.Head": 1 - w})
    elif "鼻" in nm:
        rider(ob)
    else:
        B = p.copy()
        K = p.copy()
        for k, (x, y, h) in enumerate(p):
            u = abs(x)
            t = clamp((u - 87) / 23)
            down = "下" in nm
            if down:
                mid = 206 if "眼线" in nm else 206.2 - 0.014 * (u - 72) ** 2
                B[k, 2] = lid(x) + (h - mid) * 0.70 + 1.0
                K[k, 2] = h - 5.96
                K[k, 1] -= 0.56
            elif "双眼皮" in nm:
                B[k, 2] = lid(x) - 5 + 0.065 * (h - 161)
                B[k, 1] = ew(x, 195) - 4.5
            else:
                # Keep the cross-section of each sweep when the upper lid rolls over.
                block = p[(k // 8) * 8 : (k // 8 + 1) * 8]
                mid = block[:, 2].mean()
                rel = h - mid
                offset = 0.0
                if "飞翘" in nm:
                    offset = rel * 1.17
                elif "上缘" in nm:
                    offset = -2 + 0.48 * rel
                elif "内钩" in nm:
                    offset = 0.1 * (h - 170)
                elif "外眼角" in nm:
                    offset = 0.18 * (h - 184)
                elif "燕尾" in nm:
                    offset = 2 + 0.34 * (h - 188)
                B[k, 2] = lid(x) + offset - 0.75 + 4.3 * t
                B[k, 1] = ew(min(94, u), 193) - 3.9 + (0.18 if "上缘" in nm else 0)
            if down:
                B[k, 1] = ew(x, 197) - 3.24
        morph(ob, "Close", B, *close_expr(i))
        if "下" in nm:
            morph(ob, "Cheek", K, *cheek_expr(i))
        rider(ob)
for ob in list(C[4].objects):
    p = ws(ob)
    if "舌" in ob.name:
        p[:, 0] *= 1.62
        p[:, 1] = -95.3 + (p[:, 1] + 96) * 0.88
        p[:, 2] = 261.0 + (p[:, 2] - 260) * 1.41
        base(ob, p)
        skin(ob, {"DEF.Tongue": 1.0})
    else:
        up = "上" in ob.name
        x = p[:, 0].copy()
        p[:, 0] *= 1.91
        p[:, 1] = -102.2 + (p[:, 1] + 105 - 0.048 * x * x) + 0.0115 * p[:, 0] ** 2
        s = -1 if up else 1
        p[:, 2] = (
            255
            + s * 13.3
            + (p[:, 2] - (255 + s * 8.1 + 0.65 * (x / 15) ** 2)) * 1.94
            + 0.87 * (x / 17) ** 2
        )
        base(ob, p)
        skin(ob, {"DEF.UpperTeeth" if up else "DEF.LowerTeeth": 1.0})
# Remove the unbound original datablock from the new file.
if orig.users == 0:
    bpy.data.meshes.remove(orig)
# Animation is read from two sections, mapped without scaling at 30 fps.
# Each channel below is dimensionless. Positive gaze travels towards the screen right/up.
clipA = (3380, 3529)
clipB = (3867, 3998)
curves = {
    "a": [
        (3380, 0),
        (3399, 0),
        (3400, 0.232),
        (3401, 0.44),
        (3402, 0.59),
        (3403, 0.73),
        (3404, 0.88),
        (3405, 0.986),
        (3406, 1),
        (3412, 1),
        (3413, 0.93),
        (3414, 0.77),
        (3415, 0.63),
        (3416, 0.54),
        (3417, 0.50),
        (3419, 0.425),
        (3426, 0.425),
        (3427, 0.39),
        (3428, 0.35),
        (3430, 0.332),
        (3439, 0.332),
        (3440, 0.39),
        (3441, 0.50),
        (3443, 0.60),
        (3445, 0.64),
        (3452, 0.64),
        (3453, 0.70),
        (3455, 0.83),
        (3457, 0.908),
        (3458, 0.929),
        (3466, 0.929),
        (3467, 0.86),
        (3468, 0.65),
        (3469, 0.343),
        (3470, 0),
        (3529, 0),
        (3867, 0),
        (3958, 0),
        (3959, 0.13),
        (3960, 0.357),
        (3961, 0.385),
        (3976, 0.385),
        (3977, 0.06),
        (3978, 0),
        (3998, 0),
    ],
    "w": [
        (3380, 0),
        (3399, 0),
        (3400, 0.24),
        (3402, 0.57),
        (3405, 0.76),
        (3412, 0.76),
        (3418, 0.89),
        (3426, 0.89),
        (3428, 0.65),
        (3430, 0.04),
        (3431, 0),
        (3439, 0),
        (3442, 0.63),
        (3445, 0.68),
        (3452, 0.68),
        (3455, 0.28),
        (3457, 0),
        (3470, 0),
        (3529, 0),
        (3867, 0),
        (3913, 0),
        (3915, -0.20),
        (3958, -0.20),
        (3960, 0),
        (3976, 0),
        (3977, -0.18),
        (3980, 0.11),
        (3998, 0.11),
    ],
    "r": [
        (3380, 0),
        (3426, 0),
        (3427, 0.26),
        (3428, 0.43),
        (3429, 0.61),
        (3430, 0.90),
        (3431, 1),
        (3439, 1),
        (3440, 0.8),
        (3441, 0.41),
        (3442, 0.12),
        (3443, 0),
        (3452, 0),
        (3455, 0.07),
        (3457, 0.26),
        (3459, 0.382),
        (3467, 0.382),
        (3469, 0.27),
        (3470, 0),
        (3529, 0),
        (3867, 0),
        (3958, 0),
        (3959, 0.4),
        (3960, 0.86),
        (3976, 0.86),
        (3977, 0.19),
        (3978, 0),
        (3998, 0),
    ],
    "e": [
        (3380, 0),
        (3399, 0),
        (3405, 0.14),
        (3412, 0.14),
        (3414, 0.46),
        (3416, 0.82),
        (3419, 1),
        (3426, 1),
        (3427, 0.55),
        (3428, 0.11),
        (3429, 0),
        (3442, 0),
        (3445, 0.06),
        (3451, 0.06),
        (3456, 0),
        (3529, 0),
        (3867, 0),
        (3998, 0),
    ],
    "t": [
        (3380, 0),
        (3399, 0),
        (3403, 0.52),
        (3408, 0.11),
        (3414, 0.11),
        (3417, -0.65),
        (3426, -0.65),
        (3429, 0.57),
        (3439, 0.57),
        (3444, 0.16),
        (3452, 0.16),
        (3458, 0.15),
        (3467, 0.15),
        (3470, 0),
        (3529, 0),
        (3867, 0),
        (3958, 0),
        (3960, 0.52),
        (3976, 0.52),
        (3978, 0),
        (3998, 0),
    ],
    "b": [
        (3380, 0),
        (3466, 0),
        (3467, 0.07),
        (3468, 0.37),
        (3469, 0.70),
        (3470, 1),
        (3479, 1),
        (3480, 0.74),
        (3481, 0.38),
        (3482, 0.16),
        (3483, 0.025),
        (3484, 0),
        (3529, 0),
        (3867, 0),
        (3930, 0),
        (3931, 1),
        (3932, 0.495),
        (3933, 0),
        (3954, 0),
        (3955, 0.40),
        (3956, 0),
        (3975, 0),
        (3976, 0.16),
        (3977, 0),
        (3998, 0),
    ],
    "c": [
        (3380, 0),
        (3517, 0),
        (3523, 0.205),
        (3529, 0.205),
        (3867, 0),
        (3913, 0),
        (3914, 0.31),
        (3915, 0.94),
        (3930, 0.94),
        (3933, 0.86),
        (3951, 0.86),
        (3952, 0.25),
        (3959, 0.25),
        (3960, 0.04),
        (3975, 0.04),
        (3977, 0.86),
        (3998, 0.86),
    ],
    "g": [
        (3380, 0),
        (3498, 0),
        (3509, 0.1),
        (3529, 0.18),
        (3867, 0.03),
        (3913, 0.03),
        (3915, -0.035),
        (3951, -0.035),
        (3952, 0.65),
        (3959, 0.65),
        (3961, 0.61),
        (3975, 0.61),
        (3976, 0.29),
        (3977, 0.20),
        (3998, 0.20),
    ],
    "v": [
        (3380, 0),
        (3529, 0),
        (3867, 0.02),
        (3913, 0.02),
        (3915, -0.04),
        (3951, -0.04),
        (3952, 0.53),
        (3959, 0.53),
        (3961, 0.44),
        (3975, 0.44),
        (3976, 0.63),
        (3977, 0.80),
        (3998, 0.80),
    ],
}
for i in ("k", "l"):
    curves["arch" + i] = [
        (3380, 0),
        (3529, 0),
        (3867, 0.18),
        (3913, 0.18),
        (3914, 0.06),
        (3915, -0.33),
        (3930, -0.33),
        (3931, -0.51),
        (3933, -0.37),
        (3959, -0.37),
        (3960, -0.24),
        (3975, -0.24),
        (3976, 0.23),
        (3977, 0.62),
        (3979, 0.72),
        (3998, 0.72),
    ]
    s = 1 if i == "l" else -1
    curves["tilt" + i] = [
        (3380, 0),
        (3529, 0),
        (3867, -0.29 * s),
        (3913, -0.29 * s),
        (3915, 0.10 * s),
        (3958, 0.10 * s),
        (3960, 0.12 * s),
        (3975, 0.12 * s),
        (3979, 0.30 * s),
        (3998, 0.30 * s),
    ]
    curves["sm" + i] = [
        (3380, 0),
        (3399, 0),
        (3406, 0.23),
        (3413, 0.23),
        (3419, 0.13),
        (3426, 0.13),
        (3431, 0),
        (3470, 0),
        (3529, 0),
        (3867, -0.15),
        (3913, -0.15),
        (3915, 0.08),
        (3958, 0.08),
        (3960, 0),
        (3976, 0),
        (3977, 0.10),
        (3979, 0.52),
        (3998, 0.52),
    ]


# Rest values on every handle make stored poses deterministic when actions are changed.
def add_action(name, mapping, source=False, constant=False):
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    for var, (n, ax, dist) in spec.items():
        if var in mapping:
            seq = mapping[var]
        else:
            seq = [(3380, 0), (3529, 0), (3867, 0), (3998, 0)]
        idx = 0 if ax == "X" else 2
        fc = act.fcurves.new(data_path=pbs[n].path_from_id("location"), index=idx, action_group=n)

        def cv(t):
            return t + 1 if source else t - 3379 if t < 3800 else t - 3716

        if source and len(seq) > 1:
            seq = sorted(seq + [(3866, next(v for t, v in seq if t == 3529))])
        for t, val in seq:
            k = fc.keyframe_points.insert(cv(t), val * dist, options={"FAST"})
            k.interpolation = "CONSTANT" if constant else "LINEAR"
        fc.update()
    return act


poses = [
    ("00 Reset", {}),
    ("01 A", dict(a=1, w=0.76, e=0.14, t=0.16, sml=0.23, smk=0.23)),
    ("02 Teeth", dict(a=0.425, w=0.89, e=1, t=-0.65, sml=0.13, smk=0.13)),
    ("03 U", dict(a=0.332, r=1, t=0.57)),
    ("04 Soft A", dict(a=0.64, w=0.68, t=0.16)),
    ("05 O", dict(a=0.929, r=0.382, t=0.15)),
    ("06 Blink", dict(b=1)),
    ("07 Smile eyes", dict(c=0.92, archl=-0.33, archk=-0.33, w=-0.20)),
    ("08 Glance", dict(g=0.65, v=0.53, c=0.25)),
    ("09 Small O", dict(a=0.385, r=0.86, t=0.52, g=0.61, v=0.44, archk=-0.24, archl=-0.24)),
    (
        "10 Smile",
        dict(
            sml=0.52,
            smk=0.52,
            c=0.86,
            w=0.11,
            archl=0.72,
            archk=0.72,
            tiltl=0.30,
            tiltk=-0.30,
            g=0.2,
            v=0.8,
        ),
    ),
    ("11 Wink L", dict(blinkl=1, sml=0.45, archk=0.45)),
    ("12 Wink R", dict(blinkk=1, smk=0.45, archl=0.45)),
]
for name, pose in poses:
    m = {var: [(3380, pose.get(var, 0.0))] for var in spec}
    ac = add_action("Pose  " + name, m, constant=True)
    ac.asset_mark()
    ac.asset_data.description = "Face Rig • " + name
main = add_action("01  |  Performance • 282f", curves)
long = add_action("02  |  Source • 3381–3999", curves, True)
marks = {
    1: "微笑",
    21: "开口",
    27: "A",
    40: "露齿",
    52: "小圆口 U",
    66: "轻张",
    80: "大圆口 O",
    91: "闭眼",
    105: "睁眼",
    151: "片尾",
    199: "下睑抬起",
    215: "瞬眨",
    236: "移视",
    239: "半眨",
    244: "小口",
    261: "收唇",
    263: "微笑",
}
for f, tag in marks.items():
    S.timeline_markers.new(tag, frame=f)
    main.pose_markers.new(tag).frame = f
    long.pose_markers.new(tag).frame = f + (3380 if f <= 150 else 3717)
rig.animation_data_create()
rig.animation_data.action = main
S.render.fps = 30
S.frame_start = 1
S.frame_end = 282
S.frame_set(1)
bpy.context.view_layer.update()
print("Rig built", len(pbs), "bones", len(F.data.vertices), "head verts", flush=True)


# Bake the visible material colours into a separate corner attribute for real-time posing.
# Cycles still reads the original Rose attribute in the node graphs.
def paint_preview(o):
    me = o.data
    if not me.polygons:
        return
    vi = np.empty(len(me.loops), "i")
    me.loops.foreach_get("vertex_index", vi)
    mi = np.empty(len(me.polygons), "i")
    me.polygons.foreach_get("material_index", mi)
    cnt = np.empty(len(mi), "i")
    me.polygons.foreach_get("loop_total", cnt)
    mi = np.repeat(mi, cnt)
    ns = np.empty((len(me.vertices), 3), "f")
    me.vertices.foreach_get("normal", ns.ravel())
    rose = me.color_attributes.get("Rose")
    rgb = np.ones((len(ns), 4), "f")
    color = np.ones((len(vi), 4), "f")
    if rose:
        rose.data.foreach_get("color", rgb.ravel())
    for idx, m in enumerate(me.materials):
        sel = mi == idx
        if not np.any(sel):
            continue
        nodes = list(m.node_tree.nodes) if m.use_nodes else []
        ramp = next((n.color_ramp for n in nodes if n.type == "VALTORGB"), None)
        paint = any(n.type == "VERTEX_COLOR" for n in nodes)
        if ramp:
            light = next(n.inputs[1].default_value for n in nodes if n.type == "VECT_MATH")
            u = (ns[vi[sel]] @ np.array(light) + 1.0) * 0.5
            pos = [e.position for e in ramp.elements]
            for k in range(3):
                color[sel, k] = np.interp(u, pos, [e.color[k] for e in ramp.elements])
            if paint:
                color[sel] *= rgb[vi[sel]]
        elif paint:
            color[sel] = rgb[vi[sel]]
        else:
            color[sel] = m.diffuse_color[:]
    att = me.color_attributes.new(name="Pose preview", type="BYTE_COLOR", domain="CORNER")
    att.data.foreach_set("color", color.ravel())
    me.color_attributes.active_color_index = me.color_attributes.find("Pose preview")
    me.color_attributes.render_color_index = me.color_attributes.find("Pose preview")
    me.update()
    for m in o.modifiers:
        if m.type == "SOLIDIFY":
            m.show_viewport = False


for j in range(1, 5):
    for o in C[j].objects:
        if o.type == "MESH":
            paint_preview(o)


# Widget artwork is wire-only, in each pose bone's local XZ plane.
def ellipse(x, z, a, b, N=32, start=0, end=2 * pi):
    return [
        (x + a * cos(start + (end - start) * i / N), z + b * sin(start + (end - start) * i / N))
        for i in range(N + 1)
    ]


def glyph(name):
    oval = ellipse(0, 0, 0.112, 0.072)
    if name == "brow":
        return [
            [
                (-0.141, -0.03),
                (-0.063, 0.033),
                (0.06, 0.043),
                (0.141, 0.004),
                (0.01, 0.011),
                (-0.063, 0.004),
                (-0.141, -0.03),
            ]
        ]
    if name == "mouth":
        return [
            ellipse(0, 0, 0.14, 0.068),
            [(-0.128, 0), (-0.06, 0.006), (0, -0.008), (0.06, 0.006), (0.128, 0)],
        ]
    if name == "teeth":
        return [
            [
                (-0.12, 0.063),
                (0.12, 0.063),
                (0.12, -0.031),
                (0.085, -0.063),
                (-0.085, -0.063),
                (-0.12, -0.031),
                (-0.12, 0.063),
            ],
            [(-0.117, 0), (0.117, 0)],
            [(0, 0.061), (0, -0.06)],
        ]
    if name == "corner":
        return [
            ellipse(0, 0.039, 0.117, 0.099, 24, pi + 0.10, 2 * pi - 0.10),
            [(-0.114, 0.067), (-0.114, 0.008)],
            [(0.114, 0.067), (0.114, 0.008)],
        ]
    if name == "up":
        return [
            [(-0.12, -0.036), (0, 0.043), (0.12, -0.036)],
            [(-0.065, -0.057), (0, -0.016), (0.065, -0.057)],
        ]
    if name == "o":
        return [ellipse(0, 0, 0.087, 0.092), ellipse(0, 0, 0.04, 0.05)]
    if name == "tongue":
        return [
            ellipse(0, 0.024, 0.10, 0.086, 18, pi, 2 * pi),
            [(-0.10, 0.024), (-0.10, 0.05), (0.10, 0.05), (0.10, 0.024)],
            [(0, 0.05), (0, 0)],
        ]
    if name == "target":
        return [ellipse(0, 0, 0.104, 0.104), ellipse(0, 0, 0.041, 0.041)] + [
            [(0.083 * cos(t), 0.083 * sin(t)), (0.136 * cos(t), 0.136 * sin(t))]
            for t in [0, pi / 2, pi, 1.5 * pi]
        ]
    if name == "both":
        return [ellipse(i, 0.032, 0.077, 0.068, 14, pi, 2 * pi) for i in [-0.092, 0.092]]
    if name == "head":
        return [
            ellipse(0, 0, 0.104, 0.097, 32, -0.3, 5.26),
            [(0.009, -0.058), (0.06, -0.083), (0.034, -0.13)],
        ]
    if name == "move":
        return (
            [[(-0.137, 0), (0.137, 0)], [(0, -0.124), (0, 0.124)]]
            + [[(-0.045 * s, 0.076 * s), (0, 0.124 * s), (0.045 * s, 0.076 * s)] for s in [-1, 1]]
            + [[(0.087 * s, -0.045 * s), (0.137 * s, 0), (0.087 * s, 0.045 * s)] for s in [-1, 1]]
        )
    return [
        [
            (-0.138, 0),
            (-0.066, 0.054),
            (0, 0.069),
            (0.066, 0.054),
            (0.138, 0),
            (0.066, -0.054),
            (0, -0.069),
            (-0.066, -0.054),
            (-0.138, 0),
        ],
        ellipse(0, 0, 0.04, 0.04),
    ]


def widget(n, x, z, icon, c):
    pb = pbs[n]
    v = []
    ed = []
    rot = pb.bone.matrix_local.to_3x3().inverted()
    off = rot @ (bp(P + x, -1.70, z) - pb.bone.head_local)
    for path in glyph(icon):
        for i, (u, h) in enumerate(path):
            if i:
                ed.append((len(v) - 1, len(v)))
            v.append(rot @ bp(-u if n == "Brow.L" else u, 0, h) + off)
    me = bpy.data.meshes.new("WGT • " + n)
    me.from_pydata(v, ed, [])
    me.update()
    ob = makeob(me.name, me, widgets)
    ob.hide_render = True
    pb.custom_shape = ob
    pb.use_custom_shape_bone_size = False
    pb.custom_shape_wire_width = 2.8
    for bc in [pb.bone.color, pb.color]:
        bc.palette = "CUSTOM"
        bc.custom.normal = tuple(int(c[k : k + 2], 16) / 255 for k in (0, 2, 4))
        bc.custom.select = (1.0, 1.0, 1.0)
        bc.custom.active = (1.0, 0.79, 0.21)


extra = [
    ("Head", -1.02, -1.96, 0, 0, 0, 0, "head", "b6adff", "HEAD   R"),
    ("ROOT", 1.02, -1.96, 0, 0, 0, 0, "move", "b6adff", "ROOT   G"),
]
for n, x, z, l, r, d, u, icon, c, caption in board + extra:
    widget(n, x, z, icon, c)
# A single non-rendering guide object, unselectable in the viewport.
panel = []
faces = []
cols = []


def flat(points, y, c):
    i = len(panel)
    panel.extend(bp(P + x, y, z) for x, z in points)
    faces.append(list(range(i, len(panel))))
    cols.append(c)


def pill(x, z, w, h, y, c, r=0.03):
    r = min(w / 2, h / 2, r)
    points = []
    for i, (s, t) in enumerate([(1, 1), (-1, 1), (-1, -1), (1, -1)]):
        points += ellipse(x + s * (w / 2 - r), z + t * (h / 2 - r), r, r, 6, i * pi / 2, (i + 1) * pi / 2)
    flat(points, y, c)


def line(x, z, w, h, y, c):
    flat(
        [(x - w / 2, z - h / 2), (x + w / 2, z - h / 2), (x + w / 2, z + h / 2), (x - w / 2, z + h / 2)],
        y,
        c,
    )


words = []


def caption_at(txt, x, z, size, c):
    a = bpy.data.curves.new("Lettering", "FONT")
    a.body = txt
    a.align_x = "CENTER"
    a.align_y = "CENTER"
    a.size = size
    a.resolution_u = 5
    tmp = makeob("Font", a, guides)
    words.append((tmp, x, z, c))


pill(0, 0, 3.17, 4.96, -1.56, "756888", 0.16)
pill(0, 0, 3.14, 4.93, -1.57, "201d30", 0.15)
pill(0, 2.196, 2.84, 0.32, -1.58, "383350", 0.09)
caption_at("F A C E    /    P O S E", 0, 2.20, 0.19, "fcf3ff")
for x, c in [(-1.23, "f89aba"), (1.23, "84f4e8")]:
    flat(ellipse(x, 2.2, 0.033, 0.033, 16)[:-1], -1.62, c)
labels = {
    "brow": 1.82,
    "both": 1.82,
    "eye": 0.974,
    "target": 1.036,
    "corner": 0.012,
    "up": 0.157,
    "mouth": -0.514,
    "o": -0.797,
    "teeth": -0.797,
    "tongue": -1.61,
    "head": -1.61,
    "move": -1.61,
}
for n, x, z, l, r, d, u, icon, c, caption in board + extra:
    w = l + r
    h = u + d
    X = x + 0.5 * (r - l)
    Z = z + 0.5 * (u - d)
    caption_at(caption, x, labels[icon], 0.145 if icon != "mouth" else 0.137, c)
    if w and h:
        pill(X, Z, w + 0.097, h + 0.093, -1.595, "514863", 0.074)
        pill(X, Z, w + 0.068, h + 0.064, -1.60, "2b273e", 0.058)
        line(x, Z, 0.011, h + 0.03, -1.613, "695d7b")
        line(X, z, w + 0.03, 0.011, -1.614, "695d7b")
    elif h:
        pill(x, Z, 0.047, h + 0.033, -1.61, "5e536f", 0.02)
        for hs in [z - d, z + u]:
            line(x, hs, 0.144, 0.017, -1.62, "9784a3")
    else:
        flat(ellipse(x, z, 0.184, 0.181)[:-1], -1.61, "39324d")
    if h:
        flat(ellipse(x, z, 0.019, 0.019, 14)[:-1], -1.638, "f2deeb")
line(0, -2.225, 2.70, 0.012, -1.61, "554963")
caption_at("G   MOVE      /      ALT G   RESET", 0, -2.333, 0.112, "d5cadf")
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
for tmp, x, z, c in words:
    eo = tmp.evaluated_get(dg)
    tme = eo.to_mesh()
    start = len(panel)
    panel.extend(bp(P + x + v.co.x, -1.648, z + v.co.y) for v in tme.vertices)
    for p in tme.polygons:
        faces.append([start + j for j in p.vertices])
        cols.append(c)
    eo.to_mesh_clear()
for tmp, x, z, c in words:
    txt = tmp.data
    bpy.data.objects.remove(tmp, do_unlink=True)
    bpy.data.curves.remove(txt)
me = bpy.data.meshes.new("Panel • face pose")
me.from_pydata(panel, [], faces)
me.update()
oo = makeob("面部操控台   |   Face pose", me, guides)
for c in dict.fromkeys(cols):
    idx = len(me.materials)
    me.materials.append(labelmat("Panel • " + c, c))
    for i, hue in enumerate(cols):
        if hue == c:
            me.polygons[i].material_index = idx
paint_preview(oo)
oo.hide_select = True
oo.hide_render = True
rider(oo, "ROOT")
bpy.context.view_layer.update()
print("Panel ready", len(panel), len(faces), flush=True)
# All numbered source-frame labels in the studio are one-based.
# Keep the original full portrait camera as A and fit an additional performance closeup.
closeup = makeob("E  |  表情特写  •  Close-up", cam.data.copy(), C[9])
closeup.data.name = closeup.name
closeup.matrix_world = cam.matrix_world.copy()
closeup.data.ortho_scale = 3.0
closeup.location += cam.matrix_world.to_3x3() @ Vector((-0.55, -0.62, 0))
S.camera = closeup
S.sync_mode = "NONE"
S.render.fps_base = 1.0
S.render.filepath = "//renders/expression_"
S.render.use_file_extension = True
S.render.image_settings.file_format = "PNG"
S.render.resolution_x = S.render.resolution_y = 1440
S.render.resolution_percentage = 100
S.render.use_persistent_data = True
S.frame_set(1)
S["参考画面"] = "表情对应原片解码帧 3381–3530、3868–3999（从 1 编号），30 fps。重建模型与绑定，非原始工程。"
rig["面板"] = "点选彩色线条，按 G 移动，左键确定。Head 用 R 或 R R，Alt G / Alt R 复位。"
rig["左右"] = "按人物自己的左右命名，L 在画面右侧。"
rig["口型"] = "Mouth 下拉张嘴，左右改变宽度。Round、Teeth 上推。Corner.L/R 分控嘴角，Tongue 移舌。"
rig["眼部"] = "Blink 下拉双眼，Lid.L/R 下拉单眼，Look 拖动视线，Cheeks 上提下眼睑，Brow 控制眉高与倾斜。"
from .study import finish

finish(S, F, rig, cam, C)
intro = """星涡  ·  裸头部位研究
默认姿态模式。选彩色控制骨按 G，Alt G 复位。Head 按 R，Alt R 复位。
Tab 切换前先回物体模式。选 Face 主网格进入编辑模式，使用 Study 顶点组定位部位。
F12 为 D 表情全脸，E 为局部。渲染时使用材质，视口使用顶点色。
皮肤节点中的 Forehead shadow 设为 1 可恢复原额头色斑。两件鼻线的 Surface Fit 形态键设为 0 可查看原形。
虹膜材质中的 Use UV 设为 1 可切换至内嵌图，0 为原有点域着色。
动作编辑器内含 Performance 282 帧和 Source 两条动作，示例处于未播放的中性姿态。"""


def note(n, msg):
    t = bpy.data.texts.new(n)
    t.write(msg)
    t.cursor_set(0)
    return t


readme = note("使用说明   |   Face controls", intro)
for o in list(bpy.context.selected_objects):
    o.select_set(False)
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode="POSE")
for bo in arm.bones:
    bo.select = False
arm.bones.active = arm.bones["Mouth"]
arm.bones.active.select = True
for scr in bpy.data.screens:
    for area in scr.areas:
        a = area.spaces.active
        if area.type == "VIEW_3D":
            a.overlay.show_overlays = True
            a.overlay.show_floor = False
            a.overlay.show_axis_x = False
            a.overlay.show_axis_y = False
            a.overlay.show_axis_z = False
            a.overlay.show_cursor = False
            a.overlay.show_relationship_lines = False
            a.overlay.show_extras = False
            a.overlay.show_text = True
            a.overlay.show_bones = True
            a.overlay.show_outline_selected = False
            a.overlay.show_object_origins = False
            a.shading.type = "SOLID"
            a.shading.light = "FLAT"
            a.shading.color_type = "VERTEX"
            a.shading.show_object_outline = False
            a.shading.show_cavity = False
            a.shading.show_shadows = False
            a.shading.show_backface_culling = True
            a.shading.background_type = "VIEWPORT"
            a.shading.background_color = (0.031, 0.026, 0.044)
            a.show_region_ui = False
            a.show_region_toolbar = False
            if hasattr(a, "show_region_asset_shelf"):
                a.show_region_asset_shelf = False
            a.lens = 50
            v = a.region_3d
            v.view_perspective = "ORTHO"
            v.view_rotation = cam.rotation_euler.to_quaternion()
            v.view_location = bp(1.67, 0, 0)
            v.view_distance = 6.87
        elif area.type == "TEXT_EDITOR":
            a.text = readme
        elif area.type == "DOPESHEET_EDITOR":
            a.show_markers = True
            if a.mode == "TIMELINE":
                a.dopesheet.show_only_selected = False
        elif area.type == "PROPERTIES":
            try:
                a.context = "DATA"
            except:
                pass
bpy.context.preferences.filepaths.save_version = 0
S.frame_set(1)
bpy.context.view_layer.update()
rig.animation_data.action = None
for n in [r[0] for r in board + extra]:
    pbs[n].matrix_basis = Matrix.Identity(4)
S.timeline_markers.clear()
S.frame_start = 1
S.frame_end = 282
S.frame_set(1)
bpy.context.view_layer.update()
