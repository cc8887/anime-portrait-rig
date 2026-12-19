"""研究层。按原始面的语义建立选区，保留原始点色，同时提供独立的贴图和可关闭的鼻部贴合。"""

import bpy, numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from .paint import skincolor
from .texture import prepare_iris

model = out = None


def zones(face):
    m = face.data
    assert len(model.R) + 60 == len(m.polygons)
    labels = [
        "skull",
        "temple",
        "brow",
        "chin",
        "orbit",
        "eye",
        "nose",
        "tip",
        "lip",
        "cavity",
        "return",
    ]
    names = [
        "颅顶与后脑",
        "颞侧与颊部",
        "额面",
        "颌底",
        "眼眶支撑",
        "眼白",
        "鼻梁",
        "鼻尖与鼻底",
        "唇周",
        "口腔内壁",
        "眼睑内翻",
    ]
    tags = model.R + ["return"] * 60
    attr = m.attributes.new("Study • zones", "INT", "FACE")
    attr.data.foreach_set("value", np.array([labels.index(k) + 1 for k in tags], dtype="i"))
    for j, (t, n) in enumerate(zip(labels, names)):
        vs = sorted({v for p in m.polygons if tags[p.index] == t for v in p.vertices})
        assert vs, t
        face.vertex_groups.new(name=f"Study {j + 1:02}  {n}").add(vs, 1, "REPLACE")
    face["区域编号"] = "   ".join(f"{i + 1} {n}" for i, n in enumerate(names))


def clean_skin(face):
    # Only re-evaluate painted skin, leaving eye colours and oral cavity unchanged.
    m = face.data
    vals = np.empty((len(m.vertices), 4), "f")
    m.color_attributes["Rose"].data.foreach_get("color", vals.ravel())
    for i, p in enumerate(model.V):
        if p[2] < 195 and np.max(abs(vals[i] - np.asarray(skincolor(p)))) < 0.00001:
            vals[i] = skincolor(p, shadow=False)
    m.color_attributes.new(name="Rose bare", type="FLOAT_COLOR", domain="POINT").data.foreach_set(
        "color", vals.ravel()
    )
    for mat in m.materials:
        if not mat.name.startswith("杏仁"):
            continue
        tr = mat.node_tree
        n = tr.nodes
        rose = next(x for x in n if x.type == "VERTEX_COLOR")
        socket = rose.outputs[0].links[0].to_socket
        bare = n.new("ShaderNodeVertexColor")
        bare.layer_name = "Rose bare"
        bare.location = (-820, -270)
        rose.location = (-820, -490)
        blend = n.new("ShaderNodeMixRGB")
        blend.location = (-505, -245)
        blend.name = blend.label = "Forehead shadow"
        blend.inputs[0].default_value = 0
        tr.links.new(bare.outputs[0], blend.inputs[1])
        tr.links.new(rose.outputs[0], blend.inputs[2])
        tr.links.new(blend.outputs[0], socket)
    # Viewport retains a separate display attribute.
    if m.color_attributes.get("Pose preview"):
        corners = m.color_attributes["Pose preview"]
        cols = np.empty((len(m.loops), 4), "f")
        corners.data.foreach_get("color", cols.ravel())
        idx = np.empty(len(m.loops), "i")
        m.loops.foreach_get("vertex_index", idx)
        orig = np.empty_like(vals)
        m.color_attributes["Rose"].data.foreach_get("color", orig.ravel())
        cols[:, :3] *= vals[idx, :3] / np.maximum(orig[idx, :3], 0.05)
        corners.data.foreach_set("color", cols.ravel())
        m.color_attributes.active_color_index = m.color_attributes.find("Pose preview")
        m.color_attributes.render_color_index = m.color_attributes.find("Pose preview")


def nose_fit(F, children):
    # Ray-cast the unposed, subdivided skin along +Y. Keep this entirely reversible.
    bpy.context.view_layer.update()
    bvh = BVHTree.FromObject(F, bpy.context.evaluated_depsgraph_get())
    for o in children:
        if "鼻" not in o.name:
            continue
        if o.data.shape_keys is None:
            o.shape_key_add(name="Basis", from_mix=False)
        key = o.shape_key_add(name="Surface Fit", from_mix=False)
        world = F.matrix_world.inverted() @ o.matrix_world
        for v, d in zip(o.data.vertices, key.data):
            pt = world @ v.co
            hit, normal, index, dist = bvh.ray_cast(Vector((pt.x, -4, pt.z)), Vector((0, 1, 0)))
            assert hit is not None
            # Preserve a thin, closed cross-section on the surface.
            k = v.index // 10 * 10
            md = sum((world @ e.co).y for e in o.data.vertices[k : k + 10]) / 10
            hit.y -= 0.0035 - (pt.y - md) * 0.065
            d.co = world.inverted() @ hit
        key.value = 1.0


def finish(S, F, rig, cam, C):
    zones(F)
    clean_skin(F)
    nose_fit(F, C[3].objects)
    for ob in C[2].objects:
        if "iris" in ob.name:
            prepare_iris(ob, out)
    S.camera = next(o for o in C[9].objects if o.name.startswith("D "))
    S.name = "栗棕短发   |   裸头分区"
    S.render.filepath = "//renders/face_"
    F["保留原始数据"] = (
        "Rose 为原作顶点色。Rose bare 仅去额头投影。Use UV 默认 0。两件鼻线上的 Surface Fit 可设 0。"
    )
