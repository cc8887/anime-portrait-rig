"""Run offline with blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P scripts/layers/verify.py -- OUT"""

import sys, bpy, bmesh, json, csv
import numpy as np
from pathlib import Path

assert bpy.app.background
root = Path(sys.argv[sys.argv.index("--") + 1]).resolve()


def reopen(name):
    bpy.ops.wm.open_mainfile(filepath=str(root / name), load_ui=False, use_scripts=False)
    return bpy.context.scene


s = reopen("Stages.blend")
snapshots = root / "geometry"
snapshots.mkdir(exist_ok=True)
rows = list(csv.reader((root / "stages.csv").open(encoding="utf-8-sig")))[1:]
assert len(rows) == len(s.timeline_markers) == s.frame_end == 16
for j, row in enumerate(rows, 1):
    s.frame_set(j)
    obj = [o for o in s.objects if o.type == "MESH" and not o.hide_render and not o.hide_viewport]
    assert len(obj) == 1 and int(obj[0].name[:2]) == j
    m = obj[0].data
    assert [len(m.vertices), len(m.edges), len(m.polygons)] == list(map(int, row[2:5]))
    points = np.asarray([tuple(obj[0].matrix_world @ v.co) for v in m.vertices], dtype="f")
    indices = np.asarray([loop.vertex_index for loop in m.loops], dtype="i")
    offsets = np.asarray([f.loop_start for f in m.polygons] + [len(indices)], dtype="i")
    np.savez_compressed(
        snapshots / f"stage_{j:02d}.npz",
        xyz=points,
        edges=np.asarray([tuple(e.vertices) for e in m.edges], dtype="i"),
        indices=indices,
        offsets=offsets,
    )
info = {"Blender": bpy.app.version_string, "stages": len(rows)}
s = reopen("Portrait.blend")
o = next(o for o in s.objects if o.name.startswith("Face  |"))
r = next(o for o in s.objects if o.type == "ARMATURE")
b = bmesh.new()
b.from_mesh(o.data)
info["head"] = {
    "points": len(b.verts),
    "faces": len(b.faces),
    "edges_with_other_than_two_faces": sum(len(e.link_faces) != 2 for e in b.edges),
    "tiny_faces": sum(f.calc_area() < 1e-10 for f in b.faces),
}
b.free()
assert info["head"]["edges_with_other_than_two_faces"] == 0 and info["head"]["tiny_faces"] == 0
keys = o.data.shape_keys.key_blocks
info["pose_assets"] = sum(
    a.asset_data is not None and len(a.preview.image_pixels) > 0 for a in bpy.data.actions
)
assert info["pose_assets"] == 13
info["bones"] = len(r.pose.bones)
assert info["bones"] == 26
info["keys"] = len(keys)
assert len(keys) == 14
irises = [x for x in s.objects if "iris" in x.name]
assert len(irises) == 2
for x in irises:
    node = next(n for n in x.active_material.node_tree.nodes if n.type == "TEX_IMAGE")
    assert node.image.packed_file and tuple(node.image.size) == (768, 768)
    assert len(x.data.vertices) == 4801 and x.data.uv_layers["IrisUV"]
info["packed"] = [i.name for i in bpy.data.images if i.packed_file]
drivers = [
    u.driver
    for x in [r] + list(bpy.data.shape_keys)
    if x.animation_data
    for u in x.animation_data.drivers
]
r.animation_data_create().action = next(a for a in bpy.data.actions if "Performance" in a.name)
info["drivers"] = len(drivers)
info["sample"] = {}
assert s.frame_end == 282
# Test control evaluation on all frames. This does not measure pairwise collisions.
for t in range(1, 283):
    s.frame_set(t)
    assert all(d.is_simple_expression and d.is_valid for d in drivers)
    values = [f.value for f in keys]
    assert np.all(np.isfinite(values))
    if t in (1, 27, 40, 91, 105, 215, 216, 217, 245, 282):
        a, j = [keys[k].value for k in ("Lid seal.L", "Jaw open")]
        info["sample"][t] = [round(a, 4), round(j, 4)]
        if t == 27:
            assert j > 0.99
        if t in (91, 215):
            assert a > 0.99
        if t == 216:
            assert abs(a - 0.5) < 0.02
        if t in (105, 217):
            assert a < 0.01
info["checked_driver_frames"] = 282
(root / "checks.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
print("Verified", info)
