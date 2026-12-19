"""blender -b --factory-startup --python-exit-code 1 -P scripts/bob/build.py -- OUTPUT_DIR"""

import sys, json, csv
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

assert bpy.app.background
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
if (out / "Portrait.blend").exists():
    raise FileExistsError("Choose a new folder")
out.mkdir(exist_ok=True, parents=True)
inp = out / "guides"
from reference import H, Z, K, Y, design, xyz

art = design(inp / "plates")
parts = art["parts"]
from starface import study
from starface.assemble import assemble
from registration import Fit, envelopes, ROWS, bbox, remap, smooth

F, basic = assemble()
study.model = basic
study.out = out
from starface import rig
from starface.core import camera

S, C = rig.S, rig.C
assert rig.F == F
bpy.ops.object.mode_set(mode="OBJECT")
rig.rig.animation_data.action = None
bpy.context.view_layer.update()


def coords(acc):
    a = np.empty((len(acc), 3), "f")
    acc.foreach_get("co", a.ravel())
    return a.astype("d") * [100, 100, -100] + [0, 0, 140]


def write(acc, p):
    if not np.isfinite(p).all():
        raise ValueError("nonfinite coordinates")
    acc.foreach_set("co", rig.data(p))


def deform(o, transform):
    b = coords(o.data.vertices)
    write(o.data.vertices, transform(b))
    if o.data.shape_keys:
        for k in o.data.shape_keys.key_blocks:
            write(k.data, transform(coords(k.data)))
    o.data.update()


def plain(o):
    return coords(o.data.vertices)


def sideof(p):
    return "L" if p[:, 0].mean() > 0 else "R"


def linear(x):
    u = np.asarray(x) / 255
    return np.where(u > 0.04045, ((u + 0.055) / 1.055) ** 2.4, u / 12.92)


def col(o, name):
    a = np.empty((len(o.data.vertices), 4), "f")
    o.data.color_attributes[name].data.foreach_get("color", a.ravel())
    return a


def put(o, name, a):
    o.data.color_attributes[name].data.foreach_set("color", np.ascontiguousarray(a, "f").ravel())


def art_paint():
    p = plain(F)
    x, y, h = p.T
    xx, z = np.abs(x) / K, Z(h)

    def patch(u, v, a, b):
        return np.exp(-(((xx - u) / a) ** 2) - ((z - v) / b) ** 2) * smooth((-y - 22) / 49)

    cheek = patch(31.7, 404.2, 15.7, 8.1)
    blush = patch(0.7, 405.5, 3.6, 4.7)
    eyes = patch(26, 373, 22, 6.5)
    lip = patch(0, 425.5, 13, 3.1)
    paint = np.ones_like(p)
    paint -= cheek[:, None] * [0.016, 0.127, 0.086] + blush[:, None] * [0.04, 0.22, 0.19]
    paint -= eyes[:, None] * [0.068, 0.18, 0.148] + lip[:, None] * [0.015, 0.099, 0.065]
    cap = smooth((320 - z + 0.006 * xx * xx) / 7.4) * 0.13
    paint -= cap[:, None] * [0.90, 1.08, 1.02]
    a = col(F, "Rose bare")
    skin = np.zeros(len(a), bool)
    for poly in F.data.polygons:
        if poly.material_index == 0:
            skin[list(poly.vertices)] = True
    a[skin, :3] = paint[skin]
    put(F, "Rose bare", a)
    # Keep the original procedural skin as a separate, unconnected reference in this build.
    skinmat = F.data.materials[0]
    node = skinmat.node_tree.nodes["Forehead shadow"]
    node.label = "原画色 / 模板色"
    node.name = "Art or template"
    put(F, "Rose", a)


def recolor(o, source):
    if source not in parts:
        return
    c = linear(parts[source]["rgb"])
    m = o.data.materials[0].copy()
    m.name = "采色  |  " + o.name
    o.data.materials[0] = m
    m.diffuse_color = (*c, 1.0)
    ramp = next((n.color_ramp for n in m.node_tree.nodes if n.type == "VALTORGB"), None)
    if ramp:
        for item in ramp.elements:
            item.color = (*np.clip(c * (0.48 + 0.80 * item.position), 0, 1), 1.0)
    else:
        em = next(n for n in m.node_tree.nodes if n.type == "EMISSION")
        em.inputs[0].default_value = (*c, 1.0)


def preview(o):
    if o.data.color_attributes.get("Pose preview"):
        o.data.color_attributes.remove(o.data.color_attributes["Pose preview"])
    if o == F:
        temp = col(F, "Rose")
        put(F, "Rose", col(F, "Rose bare"))
        rig.paint_preview(o)
        put(F, "Rose", temp)
    else:
        rig.paint_preview(o)


def ew(x, h):
    return (
        -107.8
        + 0.00445 * x * x
        + 0.003 * (h - 188) ** 2
        - 3.5 * np.exp(-(((np.abs(x) - 60) / 26) ** 2))
    )


def iris_art(o, dest):
    from shutil import copyfile

    side = sideof(plain(o))
    filename = f"Iris_{side}.png"
    path = out / "textures" / filename
    copyfile(inp / "plates" / filename, path)
    node = o.active_material.node_tree.nodes
    tex = next(n for n in node if n.type == "TEX_IMAGE")
    im = tex.image
    tex.image = bpy.data.images.load(str(path), check_existing=False)
    if not im.users:
        bpy.data.images.remove(im)
    im = tex.image
    im.name = filename
    im.colorspace_settings.name = "sRGB"
    im.pack()
    im.filepath = "//textures/" + filename
    node["Use UV"].inputs[0].default_value = 1.0
    # Use the identical painted iris in solid shading and in the material.
    rgba = np.empty((im.size[1], im.size[0], 4), "f")
    im.pixels.foreach_get(rgba.ravel())
    xy = plain(o)
    ix = np.rint(remap(xy[:, 0], dest[0], dest[2], 0, im.size[0] - 1)).astype(int)
    iy = np.rint(remap(xy[:, 2], dest[3], dest[1], 0, im.size[1] - 1)).astype(int)
    # The packed byte image exposes display-encoded samples. Float attributes are linear.
    colors = rgba[iy, ix].copy()
    colors[:, :3] = linear(colors[:, :3] * 255.0)
    put(o, "Rose", colors)


def project_eyes(o):
    p = plain(o)
    side = sideof(p)
    s = 1 if side == "L" else -1
    src, dst, _, _ = fit.eyes[side]
    nm = o.name
    ir = "iris" in nm
    ik = "iris_" + side
    g = parts.get("glint_" + side, {}).get("glints", [])
    if not ir and ("星" in nm or "反光" in nm) and ik in parts:
        if "星" in nm or (g and int(nm[-1]) >= len(g)):
            bpy.data.objects.remove(o, do_unlink=True)
            return
    x, y, h = p.T
    i0 = np.array([s * 56.7 + 1.6 - 18.6, 165.4, s * 56.7 + 1.6 + 18.6, 208.6])
    if ik in parts:
        i1 = np.array(parts[ik]["box"])
    else:
        i1 = i0 + np.tile(
            ((dst[0] + dst[2] - src[0] - src[2]) / 2, (dst[1] + dst[3] - src[1] - src[3]) / 2), 2
        )
    base, target = i0, i1
    if "反光" in nm and g:
        base = bbox(p)
        target = g[int(nm[-1])]
    xx = remap(x, base[0], base[2], target[0], target[2])
    hh = remap(h, base[1], base[3], target[1], target[3])

    def depth(dx, dh):
        a = remap(xx + dx, dst[0], dst[2], src[0], src[2])
        b = remap(hh + dh, dst[1], dst[3], src[1], src[3])
        return fit.depth(ew(a, b) + (y - ew(x, h)), b)

    yy = depth(0, 0)
    new = np.column_stack([xx, yy, hh])
    write(o.data.vertices, new)
    if o.data.shape_keys:
        for k in o.data.shape_keys.key_blocks:
            v = new.copy()
            dx, dh = {
                "Right": (12.4, 0),
                "Left": (-12.4, 0),
                "Up": (0, -7.8),
                "Down": (0, 7.8),
                "Basis": (0, 0),
            }[k.name]
            v[:, 1] = depth(dx, dh)
            write(k.data, v)
    if ir and ik in parts:
        iris_art(o, i1)
    o.data.update()


def drape(o, tree, offset):
    """Reseat a stroke on the evaluated skin, preserving its cross-section and pose delta."""
    p = plain(o)
    steps = 8 if "眉" in o.name else 10
    assert len(p) % steps == 0
    avg = p.reshape(-1, steps, 3).mean(1)
    updates = []
    for x, y, h in avg:
        pt = tree.ray_cast(Vector((x * 0.01, -4, (140 - h) * 0.01)), Vector((0, 1, 0)))[0]
        updates.append(pt.y * 100 - offset if pt else y)
    target = np.repeat(updates, steps) + (p[:, 1] - np.repeat(avg[:, 1], steps)) * 0.46
    delta = target - p[:, 1]
    if "鼻" in o.name:
        # Store the fitted depth in the existing Surface Fit correction.
        b = o.data.shape_keys.key_blocks["Surface Fit"]
        q = coords(b.data)
        q[:, 1] = target
        write(b.data, q)
    else:
        deform(o, lambda x: x + np.column_stack([np.zeros_like(delta), delta, np.zeros_like(delta)]))


original_rose = col(F, "Rose")
basis = plain(F)
original = envelopes(F)
fit = Fit(art, original, basis)
deform(F, fit.warp)
art_paint()
for ob in C[1].objects:
    if ob == F:
        continue
    p = plain(ob)
    side = sideof(p)
    deform(ob, lambda q: fit.attachment(q, p, "ear_" + side))
    ob.name = side + "  |  耳廓 · 拟合"
bpy.context.view_layer.update()
tree = BVHTree.FromObject(F, bpy.context.evaluated_depsgraph_get())
for ob in list(C[2].objects):
    project_eyes(ob)
for ob in C[3].objects:
    p = plain(ob)
    side = sideof(p)
    if "柳眉" in ob.name:
        deform(ob, lambda v: fit.attachment(v, p, "brow_" + side))
        drape(ob, tree, 1.15)
        recolor(ob, "brow_" + side)
    elif "眉骨" in ob.name:
        deform(ob, fit.warp)
        drape(ob, tree, 0.51)
        ob.hide_render = ob.hide_viewport = True
    elif "鼻" in ob.name:
        deform(ob, fit.warp)
        drape(ob, tree, 0.35)
        if "鼻尖" in ob.name:
            recolor(ob, "nose")
        elif "nose" in parts:
            ob.hide_render = ob.hide_viewport = True
    elif "唇角" in ob.name:
        deform(ob, fit.warp)
        recolor(ob, "mouth")
    else:
        deform(ob, lambda p: fit.warp(p, "lash"))
        if "双眼皮" not in ob.name:
            recolor(ob, "lash_" + side)
for ob in C[4].objects:
    deform(ob, lambda p: fit.warp(p, "oral"))
for j in range(1, 5):
    for ob in C[j].objects:
        if ob.type == "MESH":
            preview(ob)
bpy.context.view_layer.update()
result = envelopes(F)
final = plain(F)
metrics = {
    "input": art["canvas"],
    "warnings": art["warnings"],
    "profile": fit.tested_profile,
    "parts": {},
}


def test(key, a, b, target):
    metrics["parts"][key] = {
        "original": np.round(a, 4).tolist(),
        "fitted": np.round(b, 4).tolist(),
        "art": np.round(target, 4).tolist(),
    }


for k, v in enumerate(["front", "side"]):
    if k == 1 and not fit.tested_profile:
        continue
    sel = (ROWS >= 16) & (ROWS <= 260)
    ix = slice(2 * k, 2 * k + 2)
    err = lambda arr: round(float(np.abs(arr[ix, sel] - fit.goal[ix, sel]).mean()), 4)
    metrics[v] = {"before": err(original), "after": err(result)}
for side, j in [("L", 310), ("R", 691)]:
    idx = slice(j, j + 30)
    test("eye_" + side, bbox(basis[idx]), bbox(final[idx]), parts["eye_" + side]["box"])
    u = next(o for o in C[2].objects if "iris" in o.name and sideof(plain(o)) == side)
    s = 1 if side == "L" else -1
    if "iris_" + side in parts:
        test(
            "iris_" + side,
            [s * 56.7 - 17, 165.4, s * 56.7 + 20.2, 208.6],
            bbox(plain(u)),
            parts["iris_" + side]["box"],
        )
idx = slice(926, 962)
test("mouth", bbox(basis[idx]), bbox(final[idx]), parts["mouth"]["box"])
(out / "fit.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False), encoding="utf-8")
with (out / "contours.csv").open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(
        ["h"]
        + [
            j + "_" + k
            for j in ["target", "baseline", "fitted"]
            for k in ["left", "right", "front", "back"]
        ]
    )
    w.writerows(np.round(np.column_stack([ROWS, fit.goal.T, original.T, result.T]), 5))
print("Contour MAE", metrics["front"], metrics.get("side"), flush=True)
# Same-camera review of the two projections and a freely rotating third camera.
from starface.core import rgb

from finish import complete

complete(rig, F, C, out, plain, deform, preview)
