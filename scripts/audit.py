"""Inspect a separate, neutral head in world coordinates. Never resave the input blend."""

import argparse, sys, json, csv, math, hashlib
from pathlib import Path
import bpy, bmesh, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

if not bpy.app.background:
    raise RuntimeError("Use Blender in background mode on a copy.")
p = argparse.ArgumentParser()
p.add_argument("out", type=Path)
p.add_argument("--head")
p.add_argument("--skin", type=int, default=0, help="-1 uses all head materials")
p.add_argument("--action")
p.add_argument("--rig")
p.add_argument("--oral", action="append", default=[])
p.add_argument("--hide", action="append", default=[])
p.add_argument("--frame", type=int, default=1)
p.add_argument("--frames", default="", help="additional contact checks: e.g. 30,72,120 or all")
p.add_argument("--levels", type=float, nargs=2, default=None, metavar=("BRIDGE", "TIP"))
p.add_argument("--lateral", type=float, default=0.27)
p.add_argument("--angles", default="0,15,30,45,60,75,90")
p.add_argument("--size", type=int, default=400)
p.add_argument("--samples", type=int, default=4)
p.add_argument("--render", choices=("none", "clay", "color", "both"), default="none")
p.add_argument("--keep-hair", action="store_true")
p.add_argument("--open-surface", action="store_true")
a = p.parse_args(sys.argv[sys.argv.index("--") + 1 :])
if (a.levels and not 0 < a.levels[0] < a.levels[1] < 1) or not 0 < a.lateral < 0.48:
    p.error("levels and lateral must be fractions of head height and width")
if not (128 <= a.size <= 4096 and 1 <= a.samples <= 1024):
    p.error("size or samples out of range")
out = a.out.resolve()
if out.exists() and any(out.iterdir()):
    raise FileExistsError(out)
out.mkdir(exist_ok=True, parents=True)
S = bpy.context.scene


def unique(name, kind, default):
    if name:
        obj = S.objects[name]
        if obj.type != kind:
            raise TypeError(name)
        return obj
    obs = [o for o in S.objects if o.type == kind and default(o)]
    if len(obs) != 1:
        raise ValueError("请显式指定对象 " + kind + " " + str([o.name for o in obs]))
    return obs[0]


F = unique(a.head, "MESH", lambda o: o.name.startswith("Face  |"))
native = F.name.startswith("Face  |") and F.vertex_groups.get("Mouth rim") is not None
if a.action:
    rig = unique(a.rig, "ARMATURE", lambda o: True)
    rig.animation_data_create().action = bpy.data.actions[a.action]
oral = [unique(x, "MESH", lambda o: False) for x in a.oral]
if native and not oral:
    oral = [
        o
        for c in S.collection.children
        if c.name.startswith("04")
        for o in c.all_objects
        if o.type == "MESH"
    ]
frames = [a.frame]
if a.frames == "all":
    frames.extend(range(S.frame_start, S.frame_end + 1))
elif a.frames:
    frames.extend(map(int, a.frames.split(",")))
frames = list(dict.fromkeys(frames))
angles = list(dict.fromkeys(int(x) for x in a.angles.split(",")))


def pose(f):
    S.frame_set(f)
    bpy.context.view_layer.update()
    return bpy.context.evaluated_depsgraph_get()


pose(a.frame)


def verts(m):
    r = np.empty((len(m.vertices), 3), "f")
    m.vertices.foreach_get("co", r.ravel())
    if not np.isfinite(r).all():
        raise ValueError("Non-finite geometry")
    return r.astype(float)


# Base cage, not the Subsurf result. The sign test uses the polygon's first diagonal.
m = F.data
P = verts(m)
bm = bmesh.new()
bm.from_mesh(m)
boundary = sum(e.is_boundary for e in bm.edges)
broken = sum(not e.is_manifold and not e.is_boundary for e in bm.edges)
tiny = sum(
    t.calc_area() <= max(float(np.ptp(P, axis=0).max()) ** 2 * 1e-12, 1e-18) for t in bm.faces
)
bm.free()
polys = [
    t for t in m.polygons if len(t.vertices) == 4 and (a.skin < 0 or t.material_index == a.skin)
]
fold = []
if polys:
    faces = np.array([t.vertices[:] for t in polys])
    u, v, w, x = P[faces].transpose(1, 0, 2)
    n = np.cross(v - u, w - u)
    q = np.cross(w - u, x - u)
    dots = np.sum(n * q, axis=1)
    for i in np.where(dots < 0)[0]:
        fold.append(
            dict(
                face=polys[i].index,
                vertices=faces[i].tolist(),
                center_local=P[faces[i]].mean(0).round(6).tolist(),
            )
        )
saved = []
for ob in [F, *oral]:
    for mod in ob.modifiers:
        if mod.type in ("SOLIDIFY", "SUBSURF"):
            prop = "levels" if mod.type == "SUBSURF" else "show_viewport"
            saved.append((mod, prop, getattr(mod, prop)))
            setattr(mod, prop, mod.render_levels if mod.type == "SUBSURF" else False)


def mesh(obj, dg):
    ob = obj.evaluated_get(dg)
    m = ob.data
    m.calc_loop_triangles()
    tri = np.empty((len(m.loop_triangles), 3), "i")
    m.loop_triangles.foreach_get("vertices", tri.ravel())
    if obj == F and a.skin >= 0:
        ids = np.empty(len(tri), "i")
        m.loop_triangles.foreach_get("material_index", ids)
        tri = tri[ids == a.skin]
    if not len(tri):
        raise ValueError("无可测三角面，核对对象及材质槽 " + obj.name)
    T = np.array(ob.matrix_world)
    return verts(m) @ T[:3, :3].T + T[:3, 3], tri


def make_tree(v, t):
    return BVHTree.FromPolygons(v.tolist(), t.tolist(), all_triangles=True)


def sample(v, t, tree):
    shell = v[np.unique(t)]
    lo, hi = shell.min(0), shell.max(0)
    W, D, H = hi - lo
    if min(W, H, D) <= 0:
        raise ValueError("扁平或空网格")
    cx = (hi[0] + lo[0]) / 2

    def at(frac, z):
        hit = tree.ray_cast((cx + frac * W, lo[1] - 2 * D, hi[2] - H * z), (0, 1, 0))[0]
        # An open eye aperture can expose the far back wall. Such a ray
        # is missing evidence for the cheek and must not count as skin.
        return float(hit.y) if hit is not None and hit.y < (hi[1] + lo[1]) / 2 else None

    levels = a.levels
    if levels is None:
        sampled = [(at(0, z), float(z)) for z in np.linspace(0.615, 0.826, 212)]
        valid = [(y, z) for y, z in sampled if y is not None]
        if not valid:
            raise ValueError("中轴没有采到皮肤，请检查网格、世界方向和材质槽")
        tip = min(valid)[1]
        upper = tip - 0.052
        while upper < tip - 0.015 and any(at(x, upper) is None for x in (-a.lateral, a.lateral, 0)):
            upper += 0.002
        levels = [round(upper, 5), round(tip, 5)]
    xs = sorted(
        set([round(float(i), 4) for i in np.linspace(-0.45, 0.45, 181)] + [-a.lateral, a.lateral])
    )
    rows = []
    for f in xs:
        up, dn = [at(f, z) for z in levels]
        delta = None if up is None or dn is None else 100 * (up - dn) / H
        rows.append((f, up, dn, delta))
    with (out / "depth.csv").open("w", newline="", encoding="utf-8") as fp:
        cw = csv.writer(fp)
        cw.writerow(["x_over_width", "upper_y", "lower_y", "forward_change_percent_H"])
        cw.writerows(rows)
    center = rows[xs.index(0.0)][-1]
    sides = [rows[xs.index(f)][-1] for f in (-a.lateral, a.lateral)]
    return dict(
        levels=list(levels),
        automatic=a.levels is None,
        lateral=a.lateral,
        span_xyz=[W, D, H],
        bounds=[lo.tolist(), hi.tolist()],
        delta_percent_H=[center, *sides],
        ratio=[
            None if y is None or center is None or center <= 0.05 else y / center for y in sides
        ],
    )


memo = {}
issues = {}
invalid = {}
drivers = [
    f.driver
    for block in [*S.objects, *bpy.data.shape_keys]
    if block.animation_data
    for f in block.animation_data.drivers
]
for fr in frames:
    dg = pose(fr)
    bad = sum(not dr.is_valid for dr in drivers)
    if bad:
        invalid[fr] = bad
    v, t = mesh(F, dg)
    others = {o.name: mesh(o, dg) for o in oral}
    h = hashlib.sha256(v.tobytes() + t.tobytes())
    for verts_, tri in others.values():
        h.update(verts_.tobytes() + tri.tobytes())
    key = h.digest()
    if key not in memo:
        tree = make_tree(v, t)
        if fr == a.frame:
            profile = sample(v, t, tree)
        contacts = {name: len(tree.overlap(make_tree(*pair))) for name, pair in others.items()}
        contacts["skin_self"] = sum(
            1 for i, j in tree.overlap(tree) if i < j and not set(t[i]).intersection(t[j])
        )
        memo[key] = contacts
    if any(memo[key].values()):
        issues[fr] = memo[key]
for mod, prop, val in saved:
    setattr(mod, prop, val)
pose(a.frame)
warnings = []
if fold:
    warnings.append("静态基础网格有扭折四边面。按 face 和 vertices 定位并复核两个对角方向。")
if (boundary and not a.open_surface) or broken or tiny:
    warnings.append("发现开放边、非流形连接或极小面，核实是否符合设计。")
if issues:
    warnings.append("发现相交候选，隔离相应帧与对象检查。")
if invalid:
    warnings.append("检测到未正常求值的驱动。")
if any(x is None for x in profile["ratio"]):
    warnings.append("取样缺失或中轴前凸太小，请检查正面方向及鼻部高度。")
if any(x is not None and x > 0.55 for x in profile["ratio"]):
    warnings.append("颊部与鼻部的前凸变化接近。先校准取样高度，再排查局部修正是否外溢。")
report = dict(
    blender=bpy.app.version_string,
    file=Path(bpy.data.filepath).name,
    head=F.name,
    frame=a.frame,
    skin=a.skin,
    base=dict(
        vertices=len(P),
        faces=len(m.polygons),
        quads_checked=len(polys),
        boundary=boundary,
        other_nonmanifold=broken,
        tiny=tiny,
        folds=fold,
    ),
    profile=profile,
    active_actions=[
        o.animation_data.action.name
        for o in S.objects
        if o.type == "ARMATURE" and o.animation_data and o.animation_data.action
    ],
    checked_frames=frames,
    unique_shapes=len(memo),
    oral=[o.name for o in oral],
    contacts=issues,
    driver_count=len(drivers),
    invalid_drivers=invalid,
    warnings=warnings,
    views=[],
)


def save():
    (out / "audit.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf-8"
    )


save()
print("Audit", len(fold), "folds,", len(issues), "frames flagged", profile["ratio"], flush=True)
if a.render != "none":
    for name in a.hide:
        bpy.data.collections[name].hide_render = True
    if native and not a.keep_hair:
        for c in S.collection.children:
            if c.name.startswith("05"):
                c.hide_render = True
    cam = bpy.data.objects.new("QA camera", bpy.data.cameras.new("QA ortho"))
    S.collection.objects.link(cam)
    S.camera = cam
    cam.data.type = "ORTHO"
    lo, hi = np.array(profile["bounds"])
    W, D, H = hi - lo
    center = Vector((lo + hi) / 2)
    span = max(W, D, H) * 1.22
    cam.data.ortho_scale = span
    cam.data.clip_start = span * 0.01
    cam.data.clip_end = span * 20
    S.render.engine = "CYCLES"
    S.cycles.device = "CPU"
    S.cycles.samples = a.samples
    S.cycles.use_denoising = False
    S.render.use_persistent_data = True
    S.render.use_compositing = False
    S.render.use_sequencer = False
    S.render.resolution_x = S.render.resolution_y = a.size
    S.render.resolution_percentage = 100
    S.render.use_border = False
    S.render.film_transparent = True
    S.render.image_settings.file_format = "PNG"
    S.render.image_settings.color_mode = "RGBA"
    S.render.use_file_extension = True
    for style in ["color", "clay"] if a.render == "both" else [a.render]:
        if style == "clay":
            for obj in S.objects:
                if obj != F and obj.type in {
                    "MESH",
                    "LIGHT",
                    "CURVE",
                    "FONT",
                    "SURFACE",
                    "VOLUME",
                    "META",
                    "EMPTY",
                }:
                    obj.hide_render = True
            F.hide_render = False
            for mod in F.modifiers:
                if mod.type == "SOLIDIFY":
                    mod.show_render = False
            mat = bpy.data.materials.new("QA clay")
            mat.use_nodes = True
            bs = mat.node_tree.nodes.get("Principled BSDF")
            bs.inputs["Base Color"].default_value = (0.69, 0.62, 0.56, 1)
            bs.inputs["Roughness"].default_value = 0.85
            bpy.context.view_layer.material_override = mat
            S.world = bpy.data.worlds.new("QA world")
            S.world.use_nodes = True
            S.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.5
            S.world.node_tree.nodes["Background"].inputs["Color"].default_value = (
                0.72,
                0.79,
                0.89,
                1,
            )
            light = bpy.data.lights.new("QA softbox", "AREA")
            light.energy = 18 * span * span
            light.shape = "DISK"
            light.size = span * 1.6
            key = bpy.data.objects.new("QA key", light)
            S.collection.objects.link(key)
            key.location = center + Vector((0.83, -1.15, 1.22)) * span
            key.rotation_euler = (center - key.location).to_track_quat("-Z", "Y").to_euler()
            S.cycles.use_denoising = False
        for angle in angles:
            b = math.radians(angle)
            cam.location = center + Vector((math.sin(b), -math.cos(b), 0)) * span * 4
            cam.rotation_euler = (center - cam.location).to_track_quat("-Z", "Y").to_euler()
            name = f"{style}_{angle:03d}.png"
            S.render.filepath = str(out / name)
            bpy.ops.render.render(write_still=True)
            report["views"].append(dict(style=style, angle=angle, file=name))
    save()
