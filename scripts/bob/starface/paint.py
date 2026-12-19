"""线性空间的皮肤、眼白、眉睫、口腔用色。shadow=False 时去除四个与原发型有关的额头色斑。"""

from math import exp, hypot
import bpy
from .core import clip, ease, mats, project, rgb


def mat(name, color, kind="solid", ramp=None, lamp=(-0.15, -0.64, 0.75), fac=0.5):
    if name in mats:
        return mats[name]
    m = bpy.data.materials.new(name)
    mats[name] = m
    m.diffuse_color = rgb(color)
    m.use_nodes = True
    tree = m.node_tree
    tree.nodes.clear()

    def n(key, x, y):
        o = tree.nodes.new(key)
        o.location = x, y
        return o

    def l(a, b):
        tree.links.new(a, b)

    out = n("ShaderNodeOutputMaterial", 550, 20)
    em = n("ShaderNodeEmission", 60, 20)
    em.inputs[0].default_value = rgb(color)
    if kind in ("ramp", "skin"):
        g = n("ShaderNodeNewGeometry", -860, 0)
        v = n("ShaderNodeVectorMath", -660, 20)
        v.operation = "DOT_PRODUCT"
        v.inputs[1].default_value = lamp
        l(g.outputs["Normal"], v.inputs[0])
        x = n("ShaderNodeMath", -485, 20)
        x.operation = "MULTIPLY_ADD"
        x.inputs[1].default_value = 0.5
        x.inputs[2].default_value = 0.5
        l(v.outputs[1], x.inputs[0])
        q = n("ShaderNodeValToRGB", -300, 20)
        r = q.color_ramp
        r.interpolation = "LINEAR"
        r.elements.remove(r.elements[1])
        for i, (p, c) in enumerate(ramp):
            e = r.elements.new(p) if i else r.elements[0]
            e.position = p
            e.color = rgb(c)
        l(x.outputs[0], q.inputs[0])
        l(q.outputs[0], em.inputs[0])
        if kind == "skin":
            attr = n("ShaderNodeVertexColor", -260, -300)
            attr.layer_name = "Rose"
            mul = n("ShaderNodeMixRGB", -40, -180)
            mul.blend_type = "MULTIPLY"
            mul.inputs[0].default_value = 1
            l(q.outputs[0], mul.inputs[1])
            l(attr.outputs[0], mul.inputs[2])
            l(mul.outputs[0], em.inputs[0])
    if kind == "paint":
        v = n("ShaderNodeVertexColor", -260, 0)
        v.layer_name = "Rose"
        l(v.outputs[0], em.inputs[0])
    if kind in ("shell", "glass"):
        tr = n("ShaderNodeBsdfTransparent", 50, -160)
        f = n("ShaderNodeMixShader", 330, 0)
        l(em.outputs[0], f.inputs[1])
        l(tr.outputs[0], f.inputs[2])
        if kind == "shell":
            g = n("ShaderNodeNewGeometry", 60, 270)
            l(g.outputs["Backfacing"], f.inputs[0])
            m.use_backface_culling = True
        else:
            tr.inputs[0].default_value = (1, 0.976, 0.946, 1.0)
            f.inputs[0].default_value = 1
        l(f.outputs[0], out.inputs[0])
    else:
        l(em.outputs[0], out.inputs[0])
    return m


skin = mat(
    "杏仁  |  porcelain",
    "ffdaca",
    "skin",
    [
        (0, "d9aba0"),
        (0.135, "e7c1b8"),
        (0.26, "f5ddcf"),
        (0.32, "f9e6d9"),
        (0.60, "f9e6d9"),
        (1, "ffebdf"),
    ],
    (-0.20, -0.94, 0.28),
)
earskin = mat("耳垂  |  peach", "f5dacb")
pink = mat("胭脂  |  warm shadow", "d8aaa0")
lashmat = mat(
    "桑果  |  lashes",
    "8b438e",
    "ramp",
    [(0, "4c235c"), (0.40, "692873"), (0.66, "9c4a9e"), (0.89, "ae5da9"), (1, "d282bc")],
)
ink = mat("眼线  |  plum", "774f54")
sclera = mat("象牙  |  sclera", "fff4eb", "paint")
iris = mat("虹膜  |  stardust", "558ab7", "paint")
glint = mat("高光  |  glint", "fffaff")
deep = mat("口腔  |  maroon", "944e51")
lips = mat("唇线  |  rosewood", "af786b")
blush = mat("唇色  |  petal", "e38e88")
tooth = mat("瓷白  |  enamel", "fff4e5")
skinInk = mat("轮廓  |  russet", "81554d", "shell")
fineInk = mat("轮廓  |  mulberry", "2d1e2b", "shell")


def skincolor(p, shadow=True):
    x, y, h = p
    x = abs(x)
    cheek = exp(-(((x - 70) / 26) ** 2) - ((h - 228) / 16) ** 2) * clip((-y - 35) / 22)
    eye = exp(-(((x - 57) / 41) ** 4) - ((h - 171) / 17) ** 2) * clip((-y - 37) / 20)
    mouth = exp(-((x / 23) ** 2) - ((h - 255) / 6.0) ** 2) * clip((-y - 85) / 17)
    u, v, d = project(p)
    sh = max(
        ease((r + 5 - hypot(a - u, b - v)) / 5)
        for a, b, r in [(92, 133, 20), (128, 113, 34), (176, 133, 26), (199, 164, 17)]
    )
    sh *= clip(-y / 60) * 0.28 if shadow else 0.0
    return (
        1 - 0.127 * sh,
        1 - sh - 0.21 * cheek - 0.13 * eye - 0.12 * mouth,
        1 - sh * 0.44 - 0.105 * cheek - 0.04 * mouth + 0.045 * eye,
        1,
    )
