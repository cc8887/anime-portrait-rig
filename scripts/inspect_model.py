"""Inspect selected properties of a .blend in a disposable background process.
blender -b shot.blend --python-exit-code 1 -P inspect_model.py -- config.json [--all] [--out new.json]
"""

import argparse, json, sys, math
from pathlib import Path
import bpy, bmesh
from mathutils.bvhtree import BVHTree
from mathutils import Vector
from collections import defaultdict

if not bpy.app.background:
    raise RuntimeError("Run Blender in background mode")
p = argparse.ArgumentParser()
p.add_argument("config", type=Path)
p.add_argument("--all", action="store_true", help="Check all integer frames in the active range")
p.add_argument("--out", type=Path)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
cfg = json.loads(a.config.read_text(encoding="utf8"))
if type(cfg.get("camera_order", False)) is not bool:
    raise ValueError("camera_order must be a bool")
if cfg.get("camera_order") and not cfg.get("layers"):
    raise ValueError("camera_order needs layers")
if a.out and a.out.exists():
    raise FileExistsError(a.out)
allowed = {"face", "scene_prefix", "rig", "skin_collection", "cheek", "layers", "frames", "camera_order"}
if not cfg.get("face") or set(cfg) - allowed:
    raise ValueError("Check the face key and config fields")
s = bpy.context.scene
if "scene_prefix" in cfg:
    found = [q for q in bpy.data.scenes if q.name.startswith(cfg["scene_prefix"])]
    if len(found) != 1:
        raise ValueError("Scene prefix must select exactly one scene")
    s = found[0]
    bpy.context.window.scene = s
bpy.context.view_layer.update()
F = s.objects[cfg["face"]]
d = F.data
frames = list(range(s.frame_start, s.frame_end + 1)) if a.all else cfg.get("frames", [s.frame_current])
if not frames or any(type(x) != int for x in frames):
    raise ValueError("Expected integer frame numbers")
R = {
    "project": Path(bpy.data.filepath).name,
    "scene": s.name,
    "frames": frames,
    "issues": [],
    "manual": [
        "Check intended openings and silhouettes",
        "Check camera occlusion order and iris shape",
        "Check motion range, return and delivered media",
    ],
}


def fail(key, detail):
    R["issues"].append({"test": key, "detail": detail})


bm = bmesh.new()
bm.from_mesh(d)
bm.faces.ensure_lookup_table()
bm.edges.ensure_lookup_table()
R["base"] = {
    "verts": len(bm.verts),
    "faces": len(bm.faces),
    "boundary": sum(e.is_boundary for e in bm.edges),
}
for name, count in [
    ("loose", sum(not v.link_faces for v in bm.verts)),
    ("zero_area", sum(f.calc_area() <= 0 for f in bm.faces)),
    ("edge_fans", sum(len(e.link_faces) > 2 for e in bm.edges)),
    ("winding", sum(e.is_manifold and not e.is_contiguous for e in bm.edges)),
]:
    if count:
        fail(name, count)
if "cheek" in cfg:
    c = cfg["cheek"]
    fa = d.attributes[c["face_attribute"]]
    ea = d.attributes[c["edge_attribute"]]
    if (fa.domain, ea.domain, fa.data_type, ea.data_type) != ("FACE", "EDGE", "BOOLEAN", "BOOLEAN"):
        raise ValueError("Need Boolean FACE / EDGE attributes")
    patch = {i for i, v in enumerate(fa.data) if v.value}
    marks = [e for e in d.edges if ea.data[e.index].value]
    if not patch or not marks:
        fail("cheek", "Empty cheek markers")
    patch_edges = set()
    for i in patch:
        f = bm.faces[i]
        if len(f.verts) != 3 or not all(e.is_manifold and e.is_contiguous for e in f.edges):
            fail("cheek_face", i)
        patch_edges.update(tuple(sorted((e.verts[0].index, e.verts[1].index))) for e in f.edges)
    adj = defaultdict(set)
    for e in marks:
        i, j = e.vertices
        if tuple(sorted((i, j))) not in patch_edges:
            fail("cheek_path", e.index)
        adj[i].add(j)
        adj[j].add(i)
    sizes = []
    todo = set(adj)
    while todo:
        first = todo.pop()
        seen = {first}
        stack = [first]
        while stack:
            for k in adj[stack.pop()]:
                if k in todo:
                    seen.add(k)
                    stack.append(k)
                    todo.remove(k)
        degrees = [len(adj[v]) for v in seen]
        if degrees.count(1) != 2 or max(degrees) > 2:
            fail("chain_degree", degrees)
        sizes.append(len(seen) - 1)
    if len(sizes) != c["sides"]:
        fail("chain_count", len(sizes))
    R["cheek"] = {"patch_triangles": len(patch), "chain_lengths": sizes}
bm.free()
if "rig" in cfg:
    rig = s.objects[cfg["rig"]]
    deform = {b.name for b in rig.data.bones if b.use_deform}
    meshes = [
        o
        for o in s.objects
        if o.type == "MESH" and any(m.type == "ARMATURE" and m.object == rig for m in o.modifiers)
    ]
    if not meshes:
        fail("skin", "No mesh has this armature modifier")
    if "skin_collection" in cfg:
        missing = [
            o.name
            for o in bpy.data.collections[cfg["skin_collection"]].all_objects
            if o.type == "MESH" and o not in meshes
        ]
        if missing:
            fail("unbound_in_expected_skin_set", missing)
    total = 0
    worst = 0.0
    for o in meshes:
        ids = {g.index for g in o.vertex_groups if g.name in deform}
        err = [
            abs(math.fsum(g.weight for g in v.groups if g.group in ids) - 1.0) for v in o.data.vertices
        ]
        mx = max(err, default=0.0)
        worst = max(worst, mx)
        total += len(err)
        if mx > 1.0e-5:
            fail("weights", [o.name, mx])
    R["skin"] = {"objects": len(meshes), "vertices": total, "max_weight_error": worst}
elif "skin_collection" in cfg:
    raise ValueError("skin_collection needs rig")


def tree(obj, dg):
    ev = obj.evaluated_get(dg)
    mesh = ev.to_mesh()
    try:
        mesh.calc_loop_triangles()
        if not mesh.loop_triangles:
            raise ValueError("Empty evaluated surface " + obj.name)
        verts = [ev.matrix_world @ v.co for v in mesh.vertices]
        faces = [tuple(t.vertices) for t in mesh.loop_triangles]
        samples = []
        if cfg.get("camera_order"):
            samples = verts + [(verts[i] + verts[j] + verts[k]) / 3 for i, j, k in faces]
        return BVHTree.FromPolygons(verts, faces, all_triangles=True), samples
    finally:
        ev.to_mesh_clear()


def signed_depth(back, front, camera):
    # Isolate just these two surfaces. Sample vertices and triangle centers in
    # both projections. A pair with no common sampled ray cannot be certified.
    if not camera or camera.data.type not in ("ORTHO", "PERSP"):
        raise ValueError("Order sampling needs a perspective or orthographic camera")
    ori = camera.matrix_world.translation
    axis = camera.matrix_world.to_quaternion() @ Vector((0, 0, -1))
    gaps = []
    for point in back[1] + front[1]:
        distance = (point - ori).dot(axis)
        if distance <= 0:
            continue
        if camera.data.type == "ORTHO":
            start = point - distance * axis
            direction = axis
        else:
            start = ori
            direction = (point - ori).normalized()
        bp = back[0].ray_cast(start, direction)[0]
        fp = front[0].ray_cast(start, direction)[0]
        if bp is not None and fp is not None:
            gaps.append((bp - fp).dot(direction))
    return gaps


if "layers" in cfg:
    if not cfg["layers"]:
        raise ValueError("layers is empty")
    for frame in frames:
        s.frame_set(frame)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        for side, parts in cfg["layers"].items():
            names = [parts["white"], parts["iris"]] + parts.get("glints", [])
            if len(set(names)) != len(names):
                raise ValueError("Need separate surfaces")
            trees = [tree(s.objects[n], dg) for n in names]
            for i in range(1, len(trees)):
                for j in range(min(i, 2)):
                    hit = trees[i][0].overlap(trees[j][0])
                    if hit:
                        fail(
                            "layer_contact",
                            {
                                "frame": frame,
                                "side": side,
                                "pair": [names[j], names[i]],
                                "overlaps": len(hit),
                            },
                        )
                    if cfg.get("camera_order"):
                        cam = s.camera.evaluated_get(dg) if s.camera else None
                        gaps = signed_depth(trees[j], trees[i], cam)
                        order = R.setdefault("camera_order", {})
                        key = f"{side} / {names[i]} over {names[j]}"
                        row = order.setdefault(key, dict(samples=0, minimum=None, worst_frame=None))
                        row["samples"] += len(gaps)
                        if gaps and (row["minimum"] is None or min(gaps) < row["minimum"]):
                            row.update(minimum=min(gaps), worst_frame=frame)
                        if not gaps or min(gaps) <= 0:
                            fail(
                                "camera_order",
                                dict(
                                    frame=frame,
                                    front_over_back=key,
                                    minimum=min(gaps, default=None),
                                    samples=len(gaps),
                                ),
                            )
    R["layer_frames_tested"] = len(frames)
R["state"] = "FAIL" if R["issues"] else "PASS_CHECKED_FIELDS_ONLY"
text = json.dumps(R, ensure_ascii=False, indent=2)
if a.out:
    a.out.write_text(text, encoding="utf8")
print(text, flush=True)
if R["issues"]:
    raise RuntimeError("Inspection found %d issue(s)" % len(R["issues"]))
