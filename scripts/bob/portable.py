"""Export three editable groups and baked expression targets to a portable, unlit glTF 2.0 file.
Run on Portrait.blend via Blender 4.3 in background mode. Never resaves the source.
"""

from pathlib import Path
import sys, struct, json, bpy
import numpy as np

out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
out.parent.mkdir(exist_ok=True, parents=True)
s = bpy.context.scene
s.frame_set(1)
layers = {int(c.name[:2]): c for c in s.collection.children}
data = bytearray()
scene = {
    "asset": {"version": "2.0", "generator": "Bob portrait | sheet poses"},
    "scene": 0,
    "extensionsUsed": ["KHR_materials_unlit"],
    "scenes": [{"nodes": []}],
    "nodes": [],
    "meshes": [],
    "accessors": [],
    "bufferViews": [],
    "materials": [
        {
            "name": "Paint",
            "extensions": {"KHR_materials_unlit": {}},
            "pbrMetallicRoughness": {"metallicFactor": 0.0, "roughnessFactor": 1.0},
        }
    ],
}


def buffer(a, kind, usage=34962, extents=False):
    typ = {"f": 5126, "I": 5125, "H": 5123, "B": 5121}[a.dtype.char]
    a = np.ascontiguousarray(a)
    view = {"buffer": 0, "byteOffset": len(data), "byteLength": a.nbytes}
    if usage:
        view["target"] = usage
    j = {
        "bufferView": len(scene["bufferViews"]),
        "componentType": typ,
        "type": kind,
        "count": len(a),
    }
    if extents:
        j.update(min=a.min(0).reshape(-1).tolist(), max=a.max(0).reshape(-1).tolist())
    if typ in (5121, 5123) and kind == "VEC4":
        j["normalized"] = True
    scene["bufferViews"].append(view)
    scene["accessors"].append(j)
    data.extend(a.tobytes())
    data.extend(b"\0" * ((-len(data)) % 4))
    return len(scene["accessors"]) - 1


def arr(src, key, N, dtype="f"):
    a = np.empty((len(src), N), dtype)
    src.foreach_get(key, a.ravel())
    return a


def extract(objects, neutral):
    verts = []
    triangles = []
    colors = []
    dg = bpy.context.evaluated_depsgraph_get()
    offset = 0

    def convert(x):
        return x[:, [0, 2, 1]] * np.array([0.055, 0.055, -0.055], "f")

    for o in objects:
        ob = o.evaluated_get(dg)
        m = ob.data
        p = arr(m.vertices, "co", 3)
        w = np.array(ob.matrix_world, dtype="f")
        v = p @ w[:3, :3].T + w[:3, 3]
        ring = o.get("ring_size", 0)
        pick = None
        if ring and ring <= 100:
            # Thin the tessellation of long hair strips outside the specular band.
            levels = len(v) // ring
            z = (140 - 100 * v[0::ring, 2] - 1.3962) / (280.85185 / 153.18) + 294.55
            take = np.arange(levels)
            take = take[(take % 2 == 0) | ((z > 310) & (z < 332)) | (take == levels - 1)]
            across = np.arange(ring)
            across = across[(across % 2 == 0) | (across < ring // 2 + 1)]
            pick = (take[:, None] * ring + across[None, :]).ravel()
            v = v[pick]
        verts.append(convert(v))
        if neutral:
            m.calc_loop_triangles()
            tri = arr(m.loop_triangles, "vertices", 3, "i")
            if pick is not None:
                width = len(across)
                total = len(take)
                a = np.arange(width * (total - 1)).reshape(-1, width)
                b = np.roll(a, -1, axis=1)
                tri = np.vstack(
                    [
                        np.stack([a, b, b + width], -1).reshape(-1, 3),
                        np.stack([a, b + width, a + width], -1).reshape(-1, 3),
                    ]
                )
                j = np.arange(1, width - 1)
                q = np.zeros_like(j)
                cap = np.column_stack([q, j + 1, j])
                tri = np.vstack([tri, cap, (cap[:, ::-1] + width * (total - 1))])
                if 0 in m.polygons[0].vertices:
                    order = list(m.polygons[0].vertices)
                    if order[(order.index(0) + 1) % len(order)] != 1:
                        tri = tri[:, ::-1]
            triangles.append(tri + offset)
            att = m.color_attributes.get("Pose preview") or m.color_attributes["Rose"]
            rgba = arr(att.data, "color", 4)
            if att.domain == "CORNER":
                ids = arr(m.loops, "vertex_index", 1, "i").ravel()
                # Preserve the highest priority corner at a material boundary.
                dst = np.ones((len(v), 4), "f")
                dst[ids] = rgba
                rgba = dst
            if pick is not None:
                rgba = rgba[pick]
            rgba[:, 3] = 1
            colors.append(rgba)
        offset += len(v)
        outline = next((a for a in o.modifiers if a.type == "SOLIDIFY" and a.show_render), None)
        if outline:
            # Outward offset with reversed winding makes a silhouette in unlit glTF renderers.
            ns = arr(m.vertices, "normal", 3) @ w[:3, :3].T
            if outline.vertex_group:
                gi = o.vertex_groups[outline.vertex_group].index
                weights = np.array(
                    [next((g.weight for g in u.groups if g.group == gi), 0.0) for u in m.vertices],
                    dtype="f",
                )
                if outline.invert_vertex_group:
                    weights = 1 - weights
                bottom = outline.thickness_vertex_group
                ns *= (bottom + (1 - bottom) * weights)[:, None]
            if pick is not None:
                ns = ns[pick]
            verts.append(convert(v + ns * abs(outline.thickness)))
            if neutral:
                triangles.append(tri[:, ::-1] + offset)
                colors.append(np.tile(o.data.materials[-1].diffuse_color[:], (len(v), 1)))
            offset += len(v)
    verts = np.concatenate(verts)
    assert np.all(np.isfinite(verts))
    if not neutral:
        return verts
    c = np.concatenate(colors)
    return (
        verts,
        np.concatenate(triangles).astype("I"),
        np.rint(np.clip(c, 0, 1) * 65535).astype("H"),
    )


for o in s.objects:
    for m in o.modifiers:
        if m.type == "SOLIDIFY":
            m.show_viewport = False
        if m.type == "SUBSURF":
            m.levels = 2 if o.name.startswith("Face  |") or "耳廓" in o.name else 1
for name, tags in [("Face", [1, 2, 3, 4]), ("Hair", [5]), ("Neck", [6])]:
    obs = [o for k in tags for o in layers[k].all_objects if o.type == "MESH" and not o.hide_render]
    s.frame_set(1)
    bpy.context.view_layer.update()
    verts, tris, rgba = extract(obs, True)
    assert tris.max() < len(verts) and len(rgba) == len(verts)
    prim = {
        "attributes": {
            "POSITION": buffer(verts, "VEC3", extents=True),
            "COLOR_0": buffer(rgba, "VEC4"),
        },
        "material": 0,
        "indices": buffer(tris.ravel(), "SCALAR", 34963),
    }
    mesh = {"name": name, "primitives": [prim]}
    if name == "Face":
        prim["targets"] = []
        for f in [30, 72, 120, 44]:
            s.frame_set(f)
            bpy.context.view_layer.update()
            delta = extract(obs, False) - verts
            assert np.linalg.norm(delta, axis=1).max() > 0.0004
            prim["targets"].append({"POSITION": buffer(delta, "VEC3", extents=True)})
        mesh.update(weights=[0.0] * 4, extras={"targetNames": ["Smile", "Frown", "Laugh", "Blink"]})
    scene["scenes"][0]["nodes"].append(len(scene["nodes"]))
    scene["nodes"].append({"name": name, "mesh": len(scene["meshes"])})
    scene["meshes"].append(mesh)
    print(name, len(verts), len(tris))
keys = [
    (0, 0),
    (0.33, 0),
    (0.8, 1),
    (1.18, 1),
    (1.35, 4),
    (1.5, 1),
    (1.88, 0),
    (2.15, 2),
    (2.78, 2),
    (3.2, 0),
    (3.75, 3),
    (4.45, 3),
    (5, 0),
]
a = buffer(np.array([z[0] for z in keys], "f"), "SCALAR", 0, True)
b = buffer(
    np.array([[float(i == n) for i in (1, 2, 3, 4)] for x, n in keys], "f").ravel(), "SCALAR", 0
)
scene["animations"] = [
    {
        "name": "Sheet expressions",
        "channels": [{"sampler": 0, "target": {"node": 0, "path": "weights"}}],
        "samplers": [{"input": a, "output": b, "interpolation": "LINEAR"}],
    }
]
scene["buffers"] = [{"byteLength": len(data)}]
raw = json.dumps(scene, separators=(",", ":")).encode()
raw += b" " * ((-len(raw)) % 4)
out.write_bytes(
    struct.pack("<4sIIII", b"glTF", 2, 28 + len(raw) + len(data), len(raw), 0x4E4F534A)
    + raw
    + struct.pack("<I4s", len(data), b"BIN\x00")
    + data
)
