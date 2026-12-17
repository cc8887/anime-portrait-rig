import bpy, bmesh
import numpy as np
from collections import Counter

main, top, close = sorted(bpy.data.scenes, key=lambda s: s.name)
o = bpy.data.objects["Face   |   Expression controls"]
p = close.objects["View | " + o.name]
d = o.data
print(
    "Saved file", bpy.context.scene.name, bpy.context.active_object.name, close.camera.name, flush=True
)
print("Selected", sum(v.select for v in d.vertices), sum(e.select for e in d.edges))
assert p.data == d and bpy.context.scene == close and bpy.context.active_object == p
assert close.camera.name == "Cheek L"
close.frame_set(2)
assert close.camera.name == "Cheek R"
close.frame_set(1)
assert close.camera.name == "Cheek L"
assert all(i.packed_file for i in bpy.data.images if i.source == "FILE")
assert all(d.shape_keys.key_blocks[n].value == 0 for n in ["Blink.R", "Blink.L", "Smile.open"])
fl = [f for f in d.polygons if d.attributes["Cheek triangles"].data[f.index].value]
ed = [e for e in d.edges if d.attributes["Cheek flow"].data[e.index].value]
print(
    "Polygons",
    len(d.vertices),
    len(d.polygons),
    Counter(len(f.vertices) for f in d.polygons),
    "patch",
    len(fl),
    "edge flags",
    len(ed),
)
assert len(fl) == 92 and len(ed) == 8 and all(len(f.vertices) == 3 for f in fl)
assert {e.index for e in ed} == {e.index for e in d.edges if e.select}


def members(n):
    i = p.vertex_groups[n].index
    return {v.index for v in d.vertices if any(g.group == i and g.weight > 0.5 for g in v.groups)}


def mirror(x):
    return tuple(round(abs(float(v)), 6) if i == 0 else round(float(v), 6) for i, v in enumerate(x))


shapes = []
for sign, l in ((1, "L"), (-1, "R")):
    region = members("Cheek triangles." + l)
    ids = members("Cheek flow." + l)
    local = [f for f in fl if set(f.vertices).issubset(region)]
    assert len(local) == 46
    assert len(ids) == 5 and all(d.vertices[i].co.x * sign > 0 for i in ids)
    chain = sorted(ids, key=lambda i: d.vertices[i].co.z)
    assert all(sign * (d.vertices[k].co.x - d.vertices[j].co.x) > 0 for j, k in zip(chain, chain[1:]))
    assert {frozenset((a, b)) for a, b in zip(chain, chain[1:])} == {
        frozenset(e.vertices) for e in ed if set(e.vertices).issubset(ids)
    }
    shapes.append({frozenset(mirror(d.vertices[v].co) for v in f.vertices) for f in local})
    print(l, "patch vertices", len(region), "triangles", len(local), "guide", chain)
assert shapes[0] == shapes[1]
bm = bmesh.new()
bm.from_mesh(d)
bm.faces.ensure_lookup_table()
assert not any(e for e in bm.edges if len(e.link_faces) > 2 or e.is_manifold and not e.is_contiguous)
assert not any(f for f in bm.faces if f.calc_area() < 1.0e-11)
assert all(v.link_faces for v in bm.verts)
assert all(e.is_manifold and e.is_contiguous for f in fl for e in bm.faces[f.index].edges)
print("Boundaries", sum(e.is_boundary for e in bm.edges))
bm.free()
morphs = d.shape_keys.key_blocks


def positions(key):
    return np.asarray([v.co[:] for v in morphs[key].data])


base = positions("Basis")
delta = positions("Blink.L") + positions("Blink.R") - 2 * base
nn = np.array([f.normal[:] for f in fl])
tris = np.array([f.vertices[:] for f in fl])
for t in np.arange(0, 1.0001, 0.05):
    xyz = (base + t * delta)[tris]
    u = np.roll(xyz, -1, axis=1) - xyz
    n = np.cross(u[:, 0], u[:, 1])
    area = np.linalg.norm(n, axis=1) / 2
    dot = (nn * n).sum(axis=1) / (2 * area)
    u /= np.linalg.norm(u, axis=2)[:, :, None]
    theta = np.rad2deg(np.arccos(np.sum(-u * np.roll(u, 1, axis=1), axis=2)))
    assert np.min(theta) > 22 and np.min(area) > 5e-4 and np.min(dot) > 0.98
    if round(t * 20) % 5 == 0:
        print("Blinks", t, "min angle,area,normal dot", theta.min(), area.min(), dot.min())
bpy.context.window.scene = main
bpy.context.view_layer.update()
for k in morphs[1:]:
    k.value = 1.0
main.frame_set(1)
bpy.context.view_layer.update()
followers = [
    k
    for q in main.objects
    if q.type == "MESH" and q.data.shape_keys and q != o
    for k in q.data.shape_keys.key_blocks[1:]
]
print("Expression followers", len(followers), min(k.value for k in followers))
assert all(k.value > 0.995 for k in followers)
print("VERIFIED")
bpy.context.window.scene = close
bpy.context.view_layer.update()
bpy.ops.object.mode_set(mode="EDIT")
em = bmesh.from_edit_mesh(d)
print("Initial selection in Edit Mode", sum(x.select for x in em.edges), sum(x.select for x in em.verts))
assert sum(x.select for x in em.edges) == 8
bpy.ops.object.mode_set(mode="OBJECT")
