# Run inside Blender with Lyra_Wink_v5.blend or Lyra_Rig_v5.blend. Does not save.
import bpy, numpy as np
from pathlib import Path
from mathutils import Vector as V

sc = bpy.context.scene
rig = sc.objects["LYRA_RIG"]
P = rig.pose.bones
data = rig.data
anim = sc.name.endswith("WINK")
assert bpy.context.mode == "POSE" and bpy.context.active_object == rig
head = sc.objects["Face   |   Expression controls"]
me = head.data
keys = me.shape_keys.key_blocks
assert bpy.data.scenes[2].objects["View | " + head.name].data == me
assert all(i.packed_file for i in bpy.data.images if i.source == "FILE")
assert len(P) == 23 and len([b for b in P if b.bone.use_deform]) == 12
assert all(p.custom_shape and len(p.custom_shape.data.edges) > 0 for p in P)
assert len(me.vertices) == 3928 and len(me.polygons) == 3833
assert sum(a.value for a in me.attributes["Cheek flow"].data) == 8
skin = [
    ob
    for ob in sc.objects
    if ob.type == "MESH" and any(m.type == "ARMATURE" and m.object == rig for m in ob.modifiers)
]
assert len(skin) == 276
total = 0
for ob in skin:
    assert ob.modifiers[0].type == "ARMATURE"
    idx = {
        vg.index for vg in ob.vertex_groups if vg.name in data.bones and data.bones[vg.name].use_deform
    }
    total += len(ob.data.vertices)
    for v in ob.data.vertices:
        assert abs(1 - sum(g.weight for g in v.groups if g.group in idx)) < 1e-5, (ob.name, v.index)
print("Normalized skin", len(skin), total, "vertices", flush=True)
t = [f.vertices[:] for f in me.polygons if me.attributes["Cheek triangles"].data[f.index].value]
assert len(t) == 92
vi = sorted(set(v for p in t for v in p))
coords = np.array([[k.data[v].co[:] for v in vi] for k in keys])
idx = np.searchsorted(vi, t)
ref = np.array(
    [f.normal[:] for f in me.polygons if me.attributes["Cheek triangles"].data[f.index].value]
)


def triangle_report():
    co = coords[0] + np.tensordot([k.value for k in keys[1:]], coords[1:] - coords[0], axes=1)
    A = co[idx]
    edges = np.roll(A, -1, axis=1) - A
    normals = np.cross(edges[:, 0], edges[:, 1])
    size = np.linalg.norm(normals, axis=1)
    assert min(size) > 1e-6
    consistency = ((normals / size[:, None]) * ref).sum(axis=1)
    assert min(consistency) > 0.93
    edges /= np.linalg.norm(edges, axis=2)[:, :, None]
    angles = np.degrees(np.arccos(np.sum(-edges * np.roll(edges, 1, axis=1), axis=2)))
    return [angles.min(), min(consistency), min(size) * 0.5]


from mathutils.bvhtree import BVHTree

# Check actual evaluated vertices, including the pose and the eye shape keys.
# Each surface is a triangle mesh. Require disjoint iris, white and highlights.
eye_box = [1080.0, 1080.0, 0.0, 0.0]


def check_eyes(project=False):
    dg = bpy.context.evaluated_depsgraph_get()
    if project:
        cam = sc.camera.evaluated_get(dg)
        tocam = cam.matrix_world.inverted()
        proj = 1080 / cam.data.ortho_scale

    def shell(n):
        obj = sc.objects[n].evaluated_get(dg)
        pts = [obj.matrix_world @ v.co for v in obj.data.vertices]
        ff = [p.vertices[:] for p in obj.data.polygons]
        if project:
            for v in pts:
                q = tocam @ v
                x, y = 540 + proj * q.x, 540 - proj * q.y
                eye_box[0] = min(x, eye_box[0])
                eye_box[1] = min(y, eye_box[1])
                eye_box[2] = max(x, eye_box[2])
                eye_box[3] = max(y, eye_box[3])
        return BVHTree.FromPolygons(pts, ff, all_triangles=True)

    for side in ["R", "L"]:
        scl = shell("Sclera • triangle shell." + side)
        iris = shell("Iris." + side + " | radial 48")
        assert not scl.overlap(iris), ("sclera/iris", side, sc.frame_current)
        for i in (1, 2):
            spec = shell("Catchlight " + str(i) + "." + side)
            assert not spec.overlap(iris) and not spec.overlap(scl), (
                "catchlight",
                side,
                i,
                sc.frame_current,
            )


def update(f):
    sc.frame_set(f)
    bpy.context.view_layer.update()


def report():
    return [keys[n].value for n in ["Blink.R", "Blink.L", "Smile.open", "Smile.corners"]]


def controller(n, v):
    P[n].location.y = v
    update(1)


def followers():
    for o in skin:
        sh = o.data.shape_keys
        if sh and o != head:
            for key in sh.key_blocks[1:]:
                if key.name in keys:
                    assert abs(key.value - keys[key.name].value) < 0.001, (
                        o.name,
                        key.name,
                        key.value,
                        keys[key.name].value,
                    )
    for db in list(bpy.data.shape_keys) + [m.node_tree for m in bpy.data.materials if m.use_nodes]:
        if db and db.animation_data:
            for fc in db.animation_data.drivers:
                assert fc.is_valid and fc.driver.is_valid, (db.name, fc.data_path)


def transform_array():
    dg = bpy.context.evaluated_depsgraph_get()
    return np.array(
        [p.matrix for p in rig.evaluated_get(dg).pose.bones] + [sc.camera.evaluated_get(dg).matrix_world]
    )


if anim:
    assert (sc.frame_start, sc.frame_end, sc.render.fps) == (1, 120, 30)
    assert sc.camera.name == "Portrait | WINK"
    assert rig.animation_data.action
    print("ACTION", rig.animation_data.action.name, len(rig.animation_data.action.fcurves), "channels")
    all_tris = []
    vals = []
    for f in range(1, 122):
        update(f)
        check_eyes(True)
        all_tris.append(triangle_report())
        vals.append(report())
        if f == 1:
            begin = transform_array()
        if f in (1, 26, 42, 45, 52, 59, 65, 70, 86, 121):
            followers()
            print(
                "frame",
                f,
                "morphs",
                np.round(report(), 4),
                "lens",
                round(sc.camera.data.ortho_scale, 4),
                flush=True,
            )
    assert np.max(abs(begin - transform_array())) < 1e-5
    assert np.max(abs(np.array(vals[0]) - vals[-1])) < 1e-6
    assert np.max(np.array(vals)[:, 1]) < 0.09 and np.min(np.array(vals)[44:59, 0]) > 0.999
    print("Eye geometry range", eye_box, flush=True)
    print("Wink & loop pass, minimum angle / dot / area", np.min(all_tris, axis=0))
else:
    assert not rig.animation_data or not rig.animation_data.action
    update(1)
    assert max(abs(v) for v in report()) < 1e-5
    all_tris = []
    for side in ["L", "R"]:
        for amount in [0, 0.25, 0.5, 0.75, 1.0, 0]:
            controller("Blink." + side, -amount * 0.29)
            assert abs(keys["Blink." + side].value - amount) < 1e-5
            assert keys["Blink." + ("L" if side == "R" else "R")].value < 1e-5
            check_eyes()
            followers()
            all_tris.append(triangle_report())
        controller("Brow." + side, 0.08)
        assert sc.objects["Brow | willow." + side].data.shape_keys.key_blocks["Lift." + side].value > 0.6
        controller("Cheek." + side, 0.17)
        assert keys["Lift.cheek." + side].value > 0.999
    for tx, tz in ((-1, -1), (-1, 1), (1, -1), (1, 1)):
        P["Look"].location.x = tx * 0.255
        P["Look"].location.y = tz * 0.137
        for amount in [0, 0.5, 0.9, 1, 0]:
            for name in ("Blink.L", "Blink.R"):
                P[name].location.y = -amount * 0.29
            update(1)
            check_eyes()
    controller("Smile", 0.214)
    controller("Open", -0.219)
    P["Look"].location.x = 0.225
    controller("Look", 0.105)
    for side in ["L", "R"]:
        assert (
            sc.objects["Iris." + side + " | radial 48"].data.shape_keys.key_blocks["Aim.X"].value > 0.8
        )
    assert keys["Smile.open"].value > 0.999 and keys["Smile.corners"].value > 0.999
    controller("Blink.L", -0.29)
    controller("Blink.R", -0.29)
    all_tris.append(triangle_report())
    followers()
    print("Both eyes and manual sliders pass. Min angle / dot / area", np.min(all_tris, axis=0))

    # Move a single head bone and compare anchors attached to the head and the chest.
    def first(o):
        obj = sc.objects[o].evaluated_get(bpy.context.evaluated_depsgraph_get())
        return obj.matrix_world @ obj.data.vertices[0].co

    a = first("Iris.L | radial 48")
    b = first("Cape | fitted shoulders")
    P["Head"].rotation_euler.z = 0.14
    update(1)
    assert (first("Iris.L | radial 48") - a).length > 0.03
    assert (first("Cape | fitted shoulders") - b).length < 0.0001
print("PASS", sc.name, flush=True)
