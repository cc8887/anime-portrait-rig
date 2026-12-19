"""Check the actual, subdivided head skin and teeth through the demonstration.
The outline, corneas, and intentional intersections in the mouth cavity are
excluded. This operates on evaluated geometry in the reopened blend.
"""

from pathlib import Path
import bpy, sys, json, hashlib, numpy as np
from mathutils.bvhtree import BVHTree

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from section_fit import read
from reference import hermite, forward, half
from registration import envelopes, ROWS
from reference import Z, K

S = bpy.context.scene
C = {int(c.name[:2]): c for c in S.collection.children}
F = next(x for x in S.objects if x.name.startswith("Face  |"))
for o in S.objects:
    for mod in o.modifiers:
        if mod.type == "SOLIDIFY":
            mod.show_viewport = False
        if mod.type == "SUBSURF" and o == F:
            mod.levels = mod.render_levels
S.frame_set(1)
bpy.context.view_layer.update()
root = Path(sys.argv[sys.argv.index("--") + 1])


def summary():
    values = envelopes(F) / K
    z = Z(ROWS)
    # Side curve from brow to chin. Skip the narrow lip opening where a
    # horizontal ray can see the interior rather than the visible lip rim.
    face = (z >= 360) & (z <= 446.5) & ((z < 424.8) | (z > 425.8))
    side = abs(values[2] + 261 - hermite(z, forward))[face]
    front = abs(values[1] - hermite(z, half))[face]

    def metrics(a):
        return {"mean_abs": round(float(np.mean(a)), 3), "max_abs": round(float(a.max()), 3)}

    return {
        "units": "setting-sheet px, 1344 x 756",
        "basis": "hand-plotted skin contours, z=360..446.5 excluding mouth gap 424.8..425.8",
        "rows": int(sum(face)),
        "profile": metrics(side),
        "front_half": metrics(front),
    }


profile = summary()
p = read(F.data.vertices)
f = np.array(
    [
        tuple(poly.vertices)
        for poly in F.data.polygons
        if poly.material_index == 0 and len(poly.vertices) == 4
    ]
)
a, b, c, d = p[f].transpose(1, 0, 2)
v = np.cross(b - a, c - a)
w = np.cross(c - a, d - a)
folds = int(np.sum(np.sum(v * w, axis=1) < 0))


def soup(o):
    ob = o.evaluated_get(dg)
    m = ob.data
    m.calc_loop_triangles()
    tr = np.empty((len(m.loop_triangles), 3), "i")
    m.loop_triangles.foreach_get("vertices", tr.ravel())
    mat = np.empty(len(tr), "i")
    m.loop_triangles.foreach_get("material_index", mat)
    v = np.empty((len(m.vertices), 3), "f")
    m.vertices.foreach_get("co", v.ravel())
    T = np.array(ob.matrix_world, dtype="d")
    return v @ T[:3, :3].T + T[:3, 3], tr[mat == 0] if o == F else tr


def bvh(v, t):
    return BVHTree.FromPolygons(v.tolist(), t.tolist(), all_triangles=True)


checked = {}
issues = {}
for fr in range(1, 151):
    S.frame_set(fr)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    p, tr = soup(F)
    mouth = {o.name: soup(o) for o in C[4].objects}
    sha = hashlib.sha256(p.tobytes() + tr.tobytes())
    for v, t in mouth.values():
        sha.update(v.tobytes())
        sha.update(t.tobytes())
    key = sha.digest()
    if key not in checked:
        shell = bvh(p, tr)
        self_cross = sum(
            1 for i, j in shell.overlap(shell) if i < j and not np.isin(tr[i], tr[j]).any()
        )
        hits = {o: len(shell.overlap(bvh(v, t))) for o, (v, t) in mouth.items()}
        hits["skin_self"] = self_cross
        checked[key] = hits
    hits = checked[key]
    if any(hits.values()):
        issues[fr] = hits
    if fr % 15 == 0:
        print("Checked", fr, "frames,", len(issues), "with contacts", flush=True)
report = {
    "blender": bpy.app.version_string,
    "frame_count": fr,
    "distinct_evaluated_states": len(checked),
    "head_skin_triangles": len(tr),
    "skin_quads_folded_at_rest": folds,
    "native_profile": profile,
    "checks": [
        "skin_self",
        "upper_teeth_to_exterior_skin",
        "lower_teeth_to_exterior_skin",
        "tongue_to_exterior_skin",
    ],
    "frames_with_intersections": issues,
}
root.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(report)
