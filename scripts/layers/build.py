"""blender -b --factory-startup --python-exit-code 1 -P scripts/layers/build.py -- INPUT_MEASUREMENT_DIR OUTPUT"""

import sys, json, csv
from pathlib import Path
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

assert bpy.app.background
sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
inp, out = map(lambda s: Path(s).resolve(), sys.argv[sys.argv.index("--") + 1 :])
if (out / "Portrait.blend").exists() or (out / "Stages.blend").exists():
    raise FileExistsError("请使用新输出目录，以保留先前的工程")
out.mkdir(exist_ok=True, parents=True)
art = json.loads((inp / "art.json").read_text(encoding="utf-8"))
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
    pix = np.load(inp / "plates/skin.npy", allow_pickle=False)
    ix = np.clip(np.rint((x + 160) / 320 * 479).astype(int), 0, 479)
    iy = np.clip(np.rint((h + 18) / 320 * 479).astype(int), 0, 479)
    samples = pix[iy, ix]
    base = linear(pix[110, 240, :3])
    if pix[110, 240, 3] < 128:
        base = linear([255, 222, 202])
    # Reuse the toon lighting ramp. Divide out its lightest tint so the painting is only applied once.
    use = smooth((-y - 8) / 35)[:, None] * (samples[:, 3:4] > 224)
    paint = (base + (linear(samples[:, :3]) - base) * use) / linear([255, 219, 202])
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
    put(F, "Rose", original_rose)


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
    put(o, "Rose", rgba[iy, ix])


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
        if "星" in nm or int(nm[-1]) >= len(g):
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
    if "反光" in nm and g and ik in parts:
        base = bbox(p)
        target = g[int(nm[-1])]
    xx = remap(x, base[0], base[2], target[0], target[2])
    hh = remap(h, base[1], base[3], target[1], target[3])

    def depth(dx, dh):
        a = remap(xx + dx, dst[0], dst[2], src[0], src[2])
        b = remap(hh + dh, dst[1], dst[3], src[1], src[3])
        return fit.depth(a, ew(a, b) + (y - ew(x, h)), b)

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
        deform(
            o, lambda x: x + np.column_stack([np.zeros_like(delta), delta, np.zeros_like(delta)])
        )


original_rose = col(F, "Rose")
basis = plain(F)
original = envelopes(F)
fit = Fit(art, original, basis)
deform(F, fit.warp)
from roll import correct

quads = np.array(
    [
        poly.vertices[:]
        for poly in F.data.polygons
        if poly.material_index == 0 and len(poly.vertices) == 4
    ]
)
roll_delta = correct(plain(F), quads)
deform(F, lambda pts: pts + roll_delta)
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

    def inside(p):
        v = fit.warp(p, "oral")
        if "下齿" in ob.name:
            # Narrow the lateral return beyond the front incisors. Leave
            # the depth/height of the front edge available for speech.
            relative = np.abs(p[:, 0]) / 33
            v[:, 0] *= 0.79
            v[:, 2] -= 1.1 + 5.4 * relative**2
        return v

    deform(ob, inside)
from orbits import refit

refit(fit, F, C, plain, coords, write)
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
    "corner_adjusted": int(np.sum(np.linalg.norm(roll_delta, axis=1) > 1e-5)),
    "local_radii": {"nose": fit.radius_nose, "lip": fit.radius_lip},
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

S.name = "01  |  按图拟合 · 表情"
S.world.node_tree.nodes.get("Background").inputs[0].default_value = rgb("f6f1e9")
S.render.filepath = "//renders/portrait_"
S.camera = camera("F  |  原画正面", (0, 0, 1, 160, 18))
three = camera("G  |  斜侧复核", (34, 0, 1, 160, 18))
sidecam = camera("H  |  原画正侧", (90, 0, 1, 160, 18))
for cam, ref in [(S.camera, "head"), (sidecam, "side_head")]:
    if ref not in parts:
        continue
    im = bpy.data.images.load(str(inp / "plates" / (ref + ".png")))
    im.pack()
    im.filepath = "//references/" + ref + ".png"
    bg = cam.data.background_images.new()
    bg.image = im
    bg.alpha = 0.33
    bg.display_depth = "FRONT"
    bg.frame_method = "FIT"
    cam.data.show_background_images = False
rig.rig.name = "FACE RIG   |   分层原画"
F["保留原始数据"] = "皮肤 Art or template 系数 0 为当前原画，1 为星涡模板点色。虹膜 Use UV 为 1。"
S["读图提示"] = (
    " / ".join(art["warnings"])
    if art["warnings"]
    else "已读正侧轮廓。眼窝、口腔深度及不可见曲面仍需检查。"
)
S["参考画面"] = "Performance 沿用原工程表演，仅用于试形。F 正面，G 斜侧，H 正侧。"
rig.readme.clear()
rig.readme.write(
    """从分层原画到裸头
F 正面，G 斜侧，H 侧面。选择相机后用 Ctrl 小键盘 0 设置为活动相机。F12 渲染。
默认中性姿态。选控制器 G 移动，Alt G 复位。Head 用 R，Alt R 复位。
动作编辑器中加载 Performance 为 282 帧测试。张嘴 27，闭眼 215，半睁 216，睁眼 217。
这是星涡固定拓扑的参数化试建。头形、眼窗、眉弧、口线、耳与虹膜尺寸读取自可用图层。
牙、舌及口腔沿用模板结构，睫毛保留原扫掠结构。请核对侧面、极端姿势以及牙舌穿插。
"""
    + S["读图提示"]
)
rig.readme.cursor_set(0)
from portraits import pose_previews

pose_previews(rig, out)
bpy.context.view_layer.objects.active = rig.rig
rig.rig.select_set(True)
bpy.ops.object.mode_set(mode="POSE")
bpy.ops.wm.save_as_mainfile(filepath=str(out / "Portrait.blend"), compress=True)
bpy.ops.object.mode_set(mode="OBJECT")
from stages import build_stages

build_stages(out, fit, rig, F)
