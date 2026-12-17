# -*- coding: utf-8 -*-
"""Build Lyra from geometry and procedural art. Tested with Blender 4.3.2.
  blender -b --factory-startup --python-exit-code 1 -P build_lyra.py
Writes Lyra_v3.blend beside this file. Existing output is kept with a new version suffix for the rebuild.
"""

import bpy, bmesh, random
from math import sin, cos, pi, sqrt, atan2, exp, hypot, acos, radians
from mathutils import Vector as V, Matrix, Euler
import numpy as np
from pathlib import Path

D = Path(__file__).resolve().parent
if not bpy.app.background:
    raise RuntimeError("请在新的 Blender 后台进程运行本脚本，命令见文件开头。")
TAU = 2 * pi
clamp = lambda x, a=0.0, b=1.0: max(a, min(x, b))
mix = lambda a, b, t: a * (1 - t) + b * t
smooth = lambda t: clamp(t) ** 2 * (3 - 2 * clamp(t))


def color(h):
    if not isinstance(h, str):
        return h
    rgb = tuple(int(h[i : i + 2], 16) / 255 for i in (0, 2, 4))
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb) + (1,)


def lerpc(a, b, t):
    return tuple(mix(x, y, clamp(t)) for x, y in zip(color(a), color(b)))


def gauss(u, v=0):
    return exp(-u * u - v * v)


def interp(tab, t):
    if t <= tab[0][0]:
        return tab[0][1:]
    for i in range(len(tab) - 1):
        a, b = tab[i], tab[i + 1]
        if t <= b[0]:
            l, r = tab[max(i - 1, 0)], tab[min(i + 2, len(tab) - 1)]
            k = (t - a[0]) / (b[0] - a[0])
            d = b[0] - a[0]
            return [
                mix(a[j], b[j], k * k * (3 - 2 * k))
                + k
                * (1 - k)
                * d
                * ((1 - k) * (b[j] - l[j]) / (b[0] - l[0]) - k * (r[j] - a[j]) / (r[0] - a[0]))
                for j in range(1, len(a))
            ]
    return tab[-1][1:]


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.name = "LYRA  •  星涟"
sc.render.engine = "CYCLES"
sc.cycles.samples = 12
sc.cycles.use_denoising = False
sc.cycles.max_bounces = 2
sc.cycles.transparent_max_bounces = 24
sc.cycles.use_adaptive_sampling = False
sc.cycles.pixel_filter_type = "BLACKMAN_HARRIS"
sc.cycles.filter_width = 1.4
sc.render.resolution_x = sc.render.resolution_y = 1800
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGBA"
sc.render.filepath = "//Lyra_render.png"
sc.view_settings.view_transform = "Standard"
sc.view_settings.look = "None"
sc.render.fps = 24
sc.world = bpy.data.worlds.new("Night | dusk")
sc.world.color = color("24203e")[:3]


def collection(n, p=None):
    a = bpy.data.collections.new(n)
    (p or sc.collection).children.link(a)
    return a


actor = collection("LYRA   |   星涟")
headcol = collection("01   Head   •   头部与口腔", actor)
eyescol = collection("02   Eyes   •   星瞳", actor)
linecol = collection("03   Lines   •   眉睫", actor)
haircol = collection("04   Hair   •   卷发", actor)
bangs = collection("A   Fringe   •   刘海", haircol)
side = collection("B   Ringlets   •   侧卷", haircol)
back = collection("C   Mantle   •   后发", haircol)
goldcol = collection("05   Monocle   •   单片镜", actor)
jewelcol = collection("06   Jewellery   •   星饰", actor)
bodycol = collection("07   Costume   •   肩颈与衣饰", actor)
stage = collection("08   Studio   •   镜头与布景")


def empty(n, C):
    o = bpy.data.objects.new(n, None)
    C.objects.link(o)
    o.empty_display_size = 0.2
    o.empty_display_type = "PLAIN_AXES"
    return o


root = empty("Lyra  |  Model", actor)
pivot = empty("Head  |  Pivot", headcol)
pivot.parent = root
pivot.location = (0, 0.08, 0.3)
pivot.hide_render = True


def material(n, h):
    m = bpy.data.materials.new(n)
    m.use_nodes = True
    m.diffuse_color = color(h)
    m.cycles.emission_sampling = "NONE"
    nd = m.node_tree.nodes
    nd.clear()
    return m


# Camera-independent cel illumination. Material Preview and Cycles show the same palette.
class Nodes:
    def __init__(self, m):
        self.t = m.node_tree
        self.nodes = self.t.nodes

    def node(self, t, x, y=0, name=None):
        n = self.nodes.new("ShaderNode" + t)
        n.location = (x, y)
        if name:
            n.label = name
        return n

    def put(self, n, i, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.t.links.new(v, n.inputs[i])
        else:
            n.inputs[i].default_value = v

    def ramp(self, o, rs, x, y, name="Tones", mode="LINEAR"):
        n = self.node("ValToRGB", x, y, name)
        r = n.color_ramp
        r.interpolation = mode
        r.elements.remove(r.elements[1])
        for j, (p, h) in enumerate(rs):
            e = r.elements.new(p) if j else r.elements[0]
            e.position = p
            e.color = color(h)
        self.put(n, 0, o)
        return n.outputs[0]

    def math(self, k, a, b, x, y):
        n = self.node("Math", x, y)
        n.operation = k
        self.put(n, 0, a)
        self.put(n, 1, b)
        return n.outputs[0]

    def blend(self, k, a, b, t, x, y, name=""):
        n = self.node("MixRGB", x, y, name)
        n.blend_type = k
        self.put(n, 0, t)
        self.put(n, 1, a)
        self.put(n, 2, b)
        return n.outputs[0]

    def dot(self, v, d, x, y):
        n = self.node("VectorMath", x, y, "Key • 漫反射方向")
        n.operation = "DOT_PRODUCT"
        self.put(n, 0, v)
        self.put(n, 1, V(d).normalized())
        return n.outputs["Value"]

    def emit(self, c, x=650, y=0, alpha=None):
        n = self.node("Emission", x, y)
        self.put(n, 0, c)
        out = n.outputs[0]
        if alpha is not None:
            mixn = self.node("MixShader", x + 200, y)
            self.put(mixn, 1, self.node("BsdfTransparent", x, y - 180).outputs[0])
            self.put(mixn, 2, out)
            self.put(mixn, 0, alpha)
            out = mixn.outputs[0]
        self.put(self.node("OutputMaterial", x + 440, y), 0, out)


def flat(n, h, alpha=None):
    m = material(n, h)
    nd = Nodes(m)
    nd.emit(color(h), alpha=alpha)
    return m


def outline(n, h):
    m = material(n, h)
    nd = Nodes(m)
    g = nd.node("NewGeometry", 100)
    nd.emit(color(h), alpha=nd.math("SUBTRACT", 1, g.outputs["Backfacing"], 350, 0))
    m.use_backface_culling = True
    return m


def toon(n, stops, tint="ffffff", attr=False, rim=None, d=(-0.45, -0.55, 0.75), metal=False):
    h = stops[-2][1] if len(stops) > 2 else stops[-1][1]
    m = material(n, lerpc(h, tint, 0.07) if not attr else tint)
    nd = Nodes(m)
    g = nd.node("NewGeometry", -1100, 120)
    raw = nd.dot(g.outputs["Normal"], d, -895, 220)
    bright = nd.math("MULTIPLY", raw, 0.5, -690, 220)
    f = nd.math("ADD", bright, 0.5, -495, 220)
    c = nd.ramp(f, stops, -300, 220, "Light bands  |  分层明暗")
    if attr:
        k = nd.node("VertexColor", -290, -115, "Paint  |  顶点色")
        k.layer_name = "Pigment"
        c = nd.blend("MULTIPLY", c, k.outputs[0], 1, 0, 180, "Base colour")
    if rim or metal:
        eye = nd.node("LayerWeight", -660, -375)
        eye.inputs[0].default_value = 0.5
        q = eye.outputs["Facing"]
        if rim:
            rr = nd.ramp(
                q,
                [(0, "000000"), (0.66, "000000"), (0.82, rim[0]), (0.98, rim[1])],
                -240,
                -360,
                "Edge glint",
            )
            c = nd.blend("SCREEN", c, rr, 1, 250, 0, "Edge light")
        if metal:
            rr = nd.ramp(
                q,
                [
                    (0, "fff4c1"),
                    (0.025, "f8dda0"),
                    (0.07, "75395c"),
                    (0.29, "381930"),
                    (0.6, "cd6939"),
                    (0.76, "ffda75"),
                    (0.86, "fff0b7"),
                    (1, "a25322"),
                ],
                -270,
                -335,
                "Reflections",
            )
            c = nd.blend("SCREEN", c, rr, 0.53, 230, 0, "Reflected light")
    nd.emit(c)
    return m


ink = outline("00 • Violet outline", "311333")
sink = outline("00 • Umber contour", "79334d")
gink = outline("00 • Bronze edge", "562739")
dark = flat("Ink | Mulberry", "381839")
liner = flat("Ink | Lash", "391438")
liner2 = flat("Ink | Plum", "893b82")
lidmat = flat("Lid | Rose", "be6b81")
brown = flat("Line | Lip", "8c3c4f")
white = flat("Pearl | Catchlight", "fffdfd")
cream = flat("Pearl | Gold", "fff5b9")
gold = toon(
    "Orichalcum | Gold",
    [
        (0, "823736"),
        (0.25, "572334"),
        (0.39, "e48140"),
        (0.52, "ffcf78"),
        (0.57, "fff8cc"),
        (0.60, "9a4624"),
        (0.73, "903823"),
        (0.78, "ffb553"),
        (0.91, "fff9b0"),
        (0.97, "ffffec"),
    ],
    metal=True,
)


def pigment(n, c):
    m = material(n, c)
    nd = Nodes(m)
    k = nd.node("VertexColor", 400)
    k.layer_name = "Pigment"
    nd.emit(k.outputs[0])
    return m


scleraMat = pigment("Sclera | Porcelain", "fff5fa")
skin = toon(
    "Face | Apricot",
    [
        (0, "c67c8b"),
        (0.31, "e299a3"),
        (0.385, "eaabb2"),
        (0.416, "facec8"),
        (0.48, "fff5f2"),
        (0.80, "ffffff"),
        (1, "ffffff"),
    ],
    "ffdac7",
    True,
    ("2f1524", "ff9878"),
    d=(-0.38, -0.94, 0.50),
)
hairmain = toon(
    "Hair | Orchid silk",
    [
        (0, "491a70"),
        (0.26, "9221b1"),
        (0.4, "9e1ec5"),
        (0.469, "b635c2"),
        (0.485, "ea73e4"),
        (0.633, "ef83f3"),
        (0.649, "fdb5ff"),
        (0.79, "ffc5ff"),
        (0.806, "ffe1fe"),
        (0.904, "fff2ff"),
        (1, "fffaff"),
    ],
    "d65ee9",
    True,
    ("8e347d", "ffbbcb"),
)
satin = toon(
    "Hair | Satin sheen",
    [
        (0, "a445b0"),
        (0.44, "ec7bdb"),
        (0.46, "ffb2f3"),
        (0.78, "ffd9fe"),
        (0.8, "ffedff"),
        (1, "ffffff"),
    ],
    "ee9aea",
    True,
)
facets = toon(
    "Gem | Lagoon",
    [
        (0, "150f51"),
        (0.2, "251c85"),
        (0.37, "1553a2"),
        (0.48, "1698bf"),
        (0.58, "4dfce3"),
        (0.64, "ddffff"),
        (0.66, "21a2d5"),
        (0.86, "3ddeb9"),
        (0.95, "fffbbb"),
    ],
    rim=("4835ab", "7bb8ca"),
)
opal = toon(
    "Gem | Dawn",
    [
        (0, "4d145d"),
        (0.3, "b73491"),
        (0.4, "ed578a"),
        (0.55, "ffb4ab"),
        (0.7, "ffd9ab"),
        (0.82, "fffde7"),
        (1, "ffeece"),
    ],
    rim=("862572", "ffa29d"),
)
mouthmat = flat("Mouth | Cavity", "5c1c3a")
tonguemat = flat("Mouth | Tongue", "f58090")
teethmat = flat("Mouth | Enamel", "fff1e9")


def sub(o, l=1, r=None):
    md = o.modifiers.new("01   Smooth  |  细分", "SUBSURF")
    md.levels = l
    md.render_levels = l if r is None else r
    md.show_only_control_edges = True
    return md


def hull(o, w, im=ink):
    if not w:
        return
    o.data.materials.append(im)
    md = o.modifiers.new("02   Ink  |  描边", "SOLIDIFY")
    md.thickness = -w
    md.offset = -1
    md.use_flip_normals = True
    md.material_offset = len(o.data.materials) - 1
    md.use_rim = False
    md.show_in_editmode = False
    # Reversed outline normals only shade away-facing sides in rendered mode.
    return md


def mesh(n, vs, fs, ma, C, sm=True, s=0, out=0, om=ink, cols=None, norm=False, par=None):
    me = bpy.data.meshes.new(n)
    me.from_pydata(vs, [], fs)
    me.update()
    if norm:
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
        bm.to_mesh(me)
        bm.free()
    o = bpy.data.objects.new(n, me)
    C.objects.link(o)
    o.parent = par or (root if C in [bodycol, stage] else pivot)
    if o.parent == pivot:
        o.matrix_parent_inverse = Matrix.Translation(-pivot.location)
    if ma:
        me.materials.append(ma)
    if sm:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if cols:
        ca = me.color_attributes.new(name="Pigment", type="FLOAT_COLOR", domain="POINT")
        ca.data.foreach_set("color", np.asarray(cols, dtype=np.float32).ravel())
    if s:
        sub(o, s)
    if out:
        hull(o, out, om)
    return o


def strip(a, b, loop=True):
    return [
        (a[j], a[(j + 1) % len(a)], b[(j + 1) % len(a)], b[j])
        for j in range(len(a) if loop else len(a) - 1)
    ]


def grid(nr, nc, closed=True):
    return [
        f
        for i in range(nr - 1)
        for f in strip(
            list(range(i * nc, (i + 1) * nc)), list(range((i + 1) * nc, (i + 2) * nc)), closed
        )
    ]


def ball(n, c, r, m, C, seg=24, nr=14, out=0, om=ink, rot=None, smooth=True):
    if isinstance(r, (float, int)):
        r = (r,) * 3
    M = Euler(rot).to_matrix() if rot else Matrix.Identity(3)
    vs = [
        V(c)
        + M
        @ V(
            (
                r[0] * sin(pi * i / nr) * cos(TAU * j / seg),
                r[1] * sin(pi * i / nr) * sin(TAU * j / seg),
                -r[2] * cos(pi * i / nr),
            )
        )
        for i in range(1, nr)
        for j in range(seg)
    ]
    fs = grid(nr - 1, seg)
    p = len(vs)
    vs.extend([V(c) + M @ V((0, 0, k * r[2])) for k in (-1, 1)])
    for j in range(seg):
        nxt = (j + 1) % seg
        fs.extend([(p, nxt, j), (p + 1, p - seg + j, p - seg + nxt)])
    return mesh(n, vs, fs, m, C, sm=smooth, out=out, om=om)


def spline(nodes, count=5):
    # Centripetal Hermite spline with smoothly varying section radii
    P = [np.asarray(p, dtype=float) for p in nodes]
    T = [0.0]
    for a, b in zip(P, P[1:]):
        T.append(T[-1] + max(np.linalg.norm((a - b)[:3]), 0.0001) ** 0.5)
    table = [(t, *p) for t, p in zip(T, P)]
    return [
        tuple(map(float, interp(table, mix(T[i], T[i + 1], j / count))))
        for i in range(len(P) - 1)
        for j in range(count)
    ] + [tuple(map(float, P[-1]))]


def tube(
    n,
    path,
    r,
    m,
    C,
    k=8,
    steps=3,
    out=0,
    om=ink,
    closed=False,
    normal=None,
    return_points=False,
    sm=True,
    subd=0,
):
    ps = spline(path, steps) if steps > 1 else path
    vs = []
    fs = []
    pre = None
    for i, p in enumerate(ps):
        prev = ps[(i - 1) % len(ps) if closed else max(i - 1, 0)]
        nxt = ps[(i + 1) % len(ps) if closed else min(i + 1, len(ps) - 1)]
        t = (V(nxt[:3]) - V(prev[:3])).normalized()
        vec = V(normal) if normal is not None else pre
        if vec is None or abs(vec.dot(t)) > 0.999:
            vec = V((0, -1, 0)) if abs(t.y) < 0.95 else V((1, 0, 0))
        u = (vec - t * vec.dot(t)).normalized()
        v = t.cross(u)
        pre = u
        a = max(0.00005, r * (p[3] if len(p) > 3 else 1))
        b = max(0.00005, r * (p[4] if len(p) > 4 else (p[3] if len(p) > 3 else 1)))
        for j in range(k):
            vs.append(V(p[:3]) + a * cos(j * TAU / k) * u + b * sin(j * TAU / k) * v)
    if return_points:
        return vs
    fs = grid(len(ps), k)
    if closed:
        fs += strip(list(range(len(vs) - k, len(vs))), list(range(k)))
    else:
        fs.extend([tuple(reversed(range(k))), tuple(range(len(vs) - k, len(vs)))])
    return mesh(n, vs, fs, m, C, sm=sm, s=subd, out=out, om=om)


def ring(n, c, u, v, r, m, C, out=0, om=ink, k=10, N=64):
    return tube(
        n,
        [V(c) + V(u) * cos(TAU * j / N) + V(v) * sin(TAU * j / N) for j in range(N)],
        r,
        m,
        C,
        k,
        1,
        out,
        om,
        True,
    )


def key(o, n, pts):
    if not o.data.shape_keys:
        o.shape_key_add(name="Basis")
    sk = o.shape_key_add(name=n, from_mix=False)
    sk.data.foreach_set("co", np.asarray(pts, dtype=np.float32).ravel())
    sk.value = 0
    return sk


def drive(k, source, name):
    dr = k.driver_add("value").driver
    dr.type = "AVERAGE"
    v = dr.variables.new()
    v.name = "amount"
    v.type = "SINGLE_PROP"
    t = v.targets[0]
    t.id_type = "KEY"
    t.id = source.data.shape_keys
    t.data_path = 'key_blocks["' + name + '"].value'


# --- 01 | cranium cage with continuous orbital and labial loops ----------------
# cross sections: height / halfwidth / forward depth / side plane / back depth
profile = [
    (-0.013, 0.028, 0.675, -0.643, -0.60),
    (0.026, 0.136, 0.725, -0.599, -0.47),
    (0.075, 0.268, 0.767, -0.491, -0.21),
    (0.14, 0.42, 0.798, -0.358, 0.05),
    (0.225, 0.58, 0.826, -0.24, 0.37),
    (0.327, 0.718, 0.849, -0.136, 0.632),
    (0.46, 0.833, 0.864, -0.05, 0.843),
    (0.60, 0.915, 0.876, 0.012, 0.987),
    (0.716, 0.959, 0.872, 0.045, 1.071),
    (0.87, 1.003, 0.863, 0.065, 1.147),
    (1.06, 1.038, 0.88, 0.081, 1.207),
    (1.32, 1.064, 0.921, 0.108, 1.242),
    (1.59, 1.058, 0.925, 0.117, 1.237),
    (1.80, 1.024, 0.882, 0.12, 1.194),
    (2.01, 0.949, 0.797, 0.127, 1.092),
    (2.2, 0.827, 0.664, 0.129, 0.956),
    (2.382, 0.603, 0.447, 0.128, 0.739),
    (2.486, 0.365, 0.22, 0.125, 0.486),
    (2.532, 0.166, 0.034, 0.125, 0.295),
    (2.545, 0.025, -0.10, 0.125, 0.15),
]


def prof(z):
    return interp(profile, z)


def snout(x, z):
    x = abs(x)
    return (
        -0.141 * gauss(x / 0.081, (z - 0.555) / 0.099)
        - 0.050 * gauss(x / 0.088, (z - 0.707) / 0.223)
        - 0.032 * gauss((x - 0.076) / 0.07, (z - 0.53) / 0.058)
        - 0.021 * gauss(x / 0.21, (z - 0.268) / 0.10)
        + 0.030 * gauss((x - 0.446) / 0.265, (z - 0.885) / 0.225)
        - 0.039 * gauss((x - 0.56) / 0.253, (z - 0.589) / 0.173)
    )


def face(x, z, details=True):
    w, f, sidey, b = prof(z)
    u = min(0.999999, abs(x) / w)
    return (
        sidey - (f + sidey) * (sqrt(1 - u * u) * (1 + 0.184 * u * u)) + (snout(x, z) if details else 0)
    )


def skinpaint(x, y, z):
    x = abs(x)
    c = lerpc("ffe1ce", "ffd0c2", clamp((1.25 - z) / 1.65))
    if y < -0.16:
        c = lerpc(c, "fc888f", 0.53 * gauss((x - 0.583) / 0.254, (z - 0.567) / 0.14))
        c = lerpc(c, "ffada1", 0.40 * gauss(x / 0.104, (z - 0.547) / 0.109))
        c = lerpc(c, "cc6790", 0.47 * gauss((x - 0.48) / 0.35, (z - 1.044) / 0.093))
        c = lerpc(c, "ec9f95", 0.31 * gauss((x - 0.47) / 0.37, (z - 0.687) / 0.048))
        c = lerpc(c, "fc8e92", 0.29 * gauss(x / 0.22, (z - 0.254) / 0.058))
        c = lerpc(c, "db849b", 0.31 * smooth((z - 1.25 + 0.065 * cos(x * 13)) / 0.32))
    return c


def eyeXZ(a):
    # Higher inner corner, nearly horizontal base and a tapered outer third.
    t = -cos(a)
    x = 0.491 + 0.327 * t
    z = 0.848 - 0.046 * t
    if sin(a) > 0:
        z += 0.181 * (sin(a) ** 0.85) * (1 - 0.085 * t)
    else:
        z -= (0.144 - 0.037 * t) * ((-sin(a)) ** 0.535)
    return x, z


def eyeline(x):
    return 0.778 + 0.061 * (1 - ((abs(x) - 0.491) / 0.327) ** 2)


def eyey(x, z):
    # a curved corneal shell with a shallow eye socket
    u = (abs(x) - 0.487) / 0.318
    v = (z - 0.842 + 0.019 * u) / (0.197 if z > 0.842 - 0.019 * u else 0.154)
    return face(x, z, False) + 0.009 - 0.076 * (1 - u * u - 0.89 * v * v)


def mouthxz(a, op=0):
    t = -cos(a)
    s = sin(a)
    x = (0.178 + 0.020 * op) * t
    z = (
        0.266
        + 0.027 * t * t
        + (0.008 + 0.030 * op) * max(s, 0) ** 0.90
        - (0.009 + 0.117 * op) * max(-s, 0) ** 1.15
    )
    return x, z


BL = ["Blink.R", "Blink.L"]
AH = "Smile.open"
vs = []
fs = []
vc = []
blinks = [{}, {}]
openmouth = {}
zones = []
groups = {}


def vert(x, y, z, co=None):
    i = len(vs)
    vs.append((x, y, z))
    vc.append(co or skinpaint(x, y, z))
    return i


def faces(f, region):
    fs.extend(f)
    zones.extend([region] * len(f))


def group(n, ids):
    groups.setdefault(n, []).extend(ids)


U = [
    0,
    0.036,
    0.073,
    0.112,
    0.162,
    0.218,
    0.274,
    0.333,
    0.392,
    0.451,
    0.51,
    0.568,
    0.626,
    0.683,
    0.738,
    0.79,
    0.838,
    0.878,
    0.914,
    0.946,
    0.970,
    0.987,
    0.997,
    1.0,
]
Z = [
    -0.013,
    0.027,
    0.071,
    0.106,
    0.157,
    0.203,
    0.249,
    0.297,
    0.344,
    0.396,
    0.447,
    0.494,
    0.535,
    0.572,
    0.63,
    0.69,
    0.758,
    0.835,
    0.913,
    0.992,
    1.068,
    1.14,
    1.214,
    1.30,
    1.405,
    1.515,
    1.63,
    1.75,
    1.87,
    1.98,
    2.08,
    2.18,
    2.27,
    2.35,
    2.418,
    2.477,
    2.515,
    2.535,
    2.545,
]
M = len(U) - 1
G = {}
rows = []
nb = 32
rects = [(-7, 7, 3, 10), (3, 18, 13, 22), (-18, -3, 13, 22)]
for j, z in enumerate(Z):
    w, f, sy, by = prof(z)
    row = []
    for i in range(-M, M + 1):
        if any(l < i < r and b < j < t for l, r, b, t in rects):
            row.append(None)
            continue
        x = (1 if i > 0 else -1) * U[abs(i)] * w
        y = face(x, z) if abs(i) < M else sy
        idx = vert(x, y, z)
        G[i, j] = idx
        row.append(idx)
    for k in range(1, nb):
        a = pi * k / nb
        idx = vert(w * cos(a), sy + (by - sy) * sin(a), z)
        row.append(idx)
    rows.append(row)
    if j:
        for i, p in enumerate(strip(rows[-2], row)):
            if None in p:
                continue
            zone = 1
            if i >= 2 * M:
                zone = 2
            elif z < 0.11:
                zone = 3
            elif z >= 1.30 and abs(i + 0.5 - M) < 16:
                zone = 4
            elif abs(i + 0.5 - M) < 3 and 0.45 < z < 1.31:
                zone = 5
            faces([p], zone)
faces([tuple(rows[0][::-1]), tuple(rows[-1])], 2)


def rectangle(bounds):
    l, r, b, t = bounds
    ij = (
        [(i, b) for i in range(l, r)]
        + [(r, j) for j in range(b, t)]
        + [(i, t) for i in range(r, l, -1)]
        + [(l, j) for j in range(t, b, -1)]
    )
    return [(G[i, j], atan2(2 * (j - b) / (t - b) - 1, 1 - 2 * (i - l) / (r - l))) for i, j in ij]


eye_rings = {}
for e, sgn in enumerate([-1, 1]):
    bd = rectangle(rects[1])
    if sgn < 0:
        mirror = {G[i, j]: G[-i, j] for i, j in list(G) if (-i, j) in G}
        bd = [(mirror[b], a) for b, a in bd]
    old = [b for b, a in bd]
    eye_rings[sgn] = [old]
    for t, dy in [
        (0.28, 0),
        (0.53, -0.001),
        (0.74, -0.003),
        (0.87, -0.006),
        (0.946, -0.01),
        (1.0, -0.010),
        (1.025, 0.013),
        (1.05, 0.052),
    ]:
        ringids = []
        for b, a in bd:
            x0, y0, z0 = vs[b]
            x, z = eyeXZ(a)
            x *= sgn
            w = mix(x0, x, t)
            h = mix(z0, z, t)
            y = mix(face(w, h), eyey(x, z), smooth((t - 0.79) / 0.21)) + dy
            co = skinpaint(w, y, h)
            if t >= 0.946:
                co = lerpc(co, "c7717a", 0.19 if t <= 1 else 0.52)
            idx = vert(w, y, h, co)
            ringids.append(idx)
            cz = mix(z0, eyeline(w) + 0.004 * sin(a), min(1, t))
            if t > 1:
                cz = eyeline(w) - 0.014 * sin(a)
            cy = face(w, cz) + dy
            blinks[e][idx] = (w, cy, cz)
        faces(strip(old, ringids), 6)
        old = ringids
        eye_rings[sgn].append(ringids)
        group("Orbit." + ("L" if e else "R"), ringids)
    # back edges inside the skull are left open for the cornea
bd = rectangle(rects[0])
old = [b for b, a in bd]
for t, dy in [
    (0.25, 0),
    (0.5, -0.005),
    (0.69, -0.009),
    (0.85, -0.012),
    (0.94, -0.01),
    (1, -0.004),
    (1.022, 0.012),
    (1.03, 0.039),
    (1.05, 0.102),
    (1.13, 0.205),
]:
    ids = []
    for b, a in bd:
        x0, y0, z0 = vs[b]

        def lip(op):
            x, z = mouthxz(a, op)
            w = mix(x0, x, min(1, t))
            h = mix(z0, z, min(1, t))
            if t > 1.02:
                h += sin(a) * (t - 1) * (0.45 + min(dy, 0.04))
                w *= 1 + 0.65 * (t - 1)
            return w, face(w, h) + dy, h

        w, y, h = lip(0)
        c = lerpc(skinpaint(w, y, h), "ee7d81", clamp((t - 0.55) * 1.9) * (0.82 if sin(a) > 0 else 0.61))
        if t >= 1.02:
            c = color("6f253e")
        idx = vert(w, y, h, c)
        ids.append(idx)
        openmouth[idx] = lip(1)
    faces(strip(old, ids), 7 if t <= 1 else 8)
    group("Lips", ids)
    old = ids
faces([tuple(old)], 8)


# --- 01b | Lower lid to cheek. Both sides share the same edge pattern.
def cheek_transition():
    # Use existing vertices so all shape keys retain their indexing.
    # Positions are in the sagittally symmetric half of the base mesh, X and Z.
    grid_rows = {
        10: (
            12,
            [
                (0.514, 0.451),
                (0.557, 0.455),
                (0.60, 0.460),
                (0.644, 0.464),
                (0.686, 0.465),
                (0.721, 0.462),
                (0.753, 0.458),
                (0.780, 0.454),
                (0.80, 0.450),
            ],
        ),
        11: (
            11,
            [
                (0.488, 0.498),
                (0.53, 0.504),
                (0.573, 0.512),
                (0.619, 0.517),
                (0.664, 0.519),
                (0.708, 0.518),
                (0.749, 0.515),
                (0.783, 0.512),
                (0.812, 0.508),
                (0.831, 0.504),
                (0.845, 0.499),
            ],
        ),
        12: (
            11,
            [
                (0.503, 0.54),
                (0.547, 0.544),
                (0.59, 0.550),
                (0.635, 0.553),
                (0.681, 0.553),
                (0.726, 0.552),
                (0.767, 0.553),
                (0.807, 0.554),
                (0.837, 0.552),
                (0.858, 0.547),
                (0.871, 0.542),
            ],
        ),
        13: (
            11,
            [
                (0.514, 0.575),
                (0.558, 0.581),
                (0.603, 0.585),
                (0.648, 0.587),
                (0.692, 0.588),
                (0.738, 0.589),
                (0.781, 0.591),
                (0.823, 0.596),
                (0.855, 0.599),
                (0.88, 0.597),
                (0.896, 0.587),
                (0.901, 0.58),
            ],
        ),
        14: (18, [(0.842, 0.645), (0.876, 0.657), (0.903, 0.656), (0.921, 0.646), (0.929, 0.636)]),
        15: (18, [(0.866, 0.712), (0.899, 0.722), (0.925, 0.72), (0.943, 0.708), (0.950, 0.697)]),
        16: (18, [(0.889, 0.776), (0.922, 0.786), (0.946, 0.780), (0.964, 0.774), (0.972, 0.766)]),
        17: (18, [(0.907, 0.843), (0.935, 0.852), (0.96, 0.848), (0.977, 0.842), (0.987, 0.838)]),
    }
    # Ease the lower concentric rows into the outward sweep. The inner eyelid
    # and socket edge are held fixed. Retain lid weights on each ring.
    near_lid = {
        1: (
            0.28,
            9,
            [
                (0.558, 0.615),
                (0.604, 0.617),
                (0.649, 0.62),
                (0.695, 0.621),
                (0.74, 0.622),
                (0.779, 0.63),
                (0.810, 0.65),
                (0.839, 0.68),
                (0.855, 0.719),
                (0.873, 0.768),
                (0.887, 0.826),
            ],
        ),
        2: (
            0.53,
            10,
            [
                (0.604, 0.644),
                (0.648, 0.646),
                (0.688, 0.648),
                (0.731, 0.65),
                (0.764, 0.659),
                (0.791, 0.677),
                (0.813, 0.703),
                (0.831, 0.731),
                (0.848, 0.762),
                (0.863, 0.805),
            ],
        ),
        3: (
            0.74,
            11,
            [
                (0.64, 0.67),
                (0.678, 0.671),
                (0.714, 0.674),
                (0.746, 0.68),
                (0.77, 0.692),
                (0.791, 0.707),
                (0.809, 0.728),
                (0.828, 0.753),
                (0.842, 0.787),
            ],
        ),
    }
    paths = {}
    triangles = {}
    new_edges = set()
    index = {frozenset(f): i for i, f in enumerate(fs)}
    replacements = {}
    for e, sgn in enumerate((-1, 1)):
        side = "L" if sgn > 0 else "R"

        def g(i, j):
            return G[sgn * i, j]

        def rim(row, col):
            return eye_rings[sgn][row][col]

        def update(idx, x, z, factor=0):
            x *= sgn
            ox, oy, oz = vs[idx]
            # Retain signed normal offset of the original supporting surface.
            y = face(x, z) + (oy - face(ox, oz))
            vs[idx] = (x, y, z)
            vc[idx] = skinpaint(x, y, z)
            if factor:
                _, by, bz = blinks[e][idx]
                nz = z + (bz - oz) + factor * (eyeline(x) - eyeline(ox))
                blinks[e][idx] = (x, face(x, nz) + by - face(ox, bz), nz)

        for j, (start, pts) in grid_rows.items():
            for i, (x, z) in enumerate(pts, start):
                update(g(i, j), x, z)
        for r, (factor, start, pts) in near_lid.items():
            for i, (x, z) in enumerate(pts, start):
                update(rim(r, i), x, z, factor)

        # Blend the lower part of the triangular strip inwards under the iris.
        # Keep the last five orbital rings completely intact.
        def ease(idx, weight=0):
            x, _, z = vs[idx]
            u = abs(x)
            amount = smooth((u - 0.265) / 0.40) * smooth((0.98 - u) / 0.34)
            amount *= smooth((z - 0.295) / 0.215) * smooth((0.75 - z) / 0.22)
            if amount > 0:
                update(idx, u - 0.058 * amount, z, weight)

        for (ii, jj), idx in G.items():
            if sgn * ii > 0 and abs(ii) < M:
                ease(idx)
        for rr, w in enumerate([0.28, 0.53, 0.74], 1):
            for idx in eye_rings[sgn][rr]:
                ease(idx, w)
        # Local adjustments for triangle quality through the blink.
        update(g(15, 11), 0.61000, 0.51662)
        update(g(16, 11), 0.65575, 0.51320)
        update(g(14, 12), 0.58042, 0.55149)
        update(g(15, 12), 0.63036, 0.55138)
        update(g(16, 12), 0.68029, 0.54805)
        update(g(17, 12), 0.72863, 0.54963)
        update(g(14, 13), 0.60105, 0.58714)
        update(g(15, 13), 0.64925, 0.58964)
        update(g(16, 13), 0.70028, 0.59028)
        update(g(17, 13), 0.75044, 0.59222)
        update(g(18, 13), 0.80266, 0.58957)
        update(g(18, 14), 0.83181, 0.64736)
        update(g(19, 14), 0.87110, 0.65669)
        update(g(18, 15), 0.86558, 0.71260)
        update(g(19, 15), 0.89885, 0.72122)
        update(g(18, 16), 0.88888, 0.77528)
        update(rim(1, 11), 0.61381, 0.62117, 0.28)
        update(rim(1, 12), 0.66244, 0.62391, 0.28)
        update(rim(1, 13), 0.70810, 0.62486, 0.28)
        update(rim(1, 14), 0.75428, 0.62877, 0.28)
        update(rim(1, 15), 0.79421, 0.65216, 0.28)
        update(rim(1, 16), 0.83359, 0.68023, 0.28)
        update(rim(1, 17), 0.85279, 0.71992, 0.28)
        update(rim(1, 18), 0.87103, 0.76873, 0.28)
        update(rim(2, 11), 0.62142, 0.64858, 0.53)
        update(rim(2, 12), 0.66196, 0.65083, 0.53)
        update(rim(2, 13), 0.70768, 0.65167, 0.53)
        update(rim(2, 14), 0.74874, 0.65895, 0.53)
        update(rim(2, 16), 0.80973, 0.70255, 0.53)
        update(rim(2, 17), 0.83095, 0.73156, 0.53)
        tri = []

        def replace(old, new):
            k = index[frozenset(old)]
            assert k not in replacements
            replacements[k] = new
            tri.extend(new)

        def cut(a, b, c, d):
            # Diagonal a -> c, from the medial lower corner to the outer upper.
            replace((a, b, c, d), [(a, b, c), (a, c, d)])

        for j, cols in [(11, [14, 15]), (12, [14, 15, 16]), (14, [18]), (15, [18])]:
            for i in cols:
                cut(g(i, j), g(i + 1, j), g(i + 1, j + 1), g(i, j + 1))
        for row, cols in [(0, [11, 12, 13]), (1, [11, 12, 13, 14, 15]), (2, [14, 15, 16])]:
            for i in cols:
                cut(rim(row, i), rim(row, i + 1), rim(row + 1, i + 1), rim(row + 1, i))
        # Turn a pair of quads at the lower lateral corner. Removing the old
        # spoke here lets the crease travel through to the temple in one line.
        A, B, C = g(17, 13), g(18, 13), g(18, 14)
        D, E, F = rim(1, 16), rim(1, 15), rim(1, 14)
        replace((A, B, E, F), [(A, B, C), (A, C, E)])
        replace((B, C, D, E), [(E, C, D), (A, E, F)])
        for row, cols in [(0, [16, 17]), (1, [16])]:
            for i in cols:
                cut(rim(row + 1, i), rim(row, i), rim(row, i + 1), rim(row + 1, i + 1))
        path = [g(15, 11), g(16, 12), A, C, g(19, 15)]
        group("Cheek flow." + side, path)
        group("Cheek triangles." + side, sorted({v for p in tri for v in p}))
        paths[side] = path
        triangles[side] = tri
        new_edges.update(tuple(sorted((a, b))) for a, b in zip(path, path[1:]))
    output = []
    regions = []
    patch_ids = []
    for i, (poly, zone) in enumerate(zip(fs, zones)):
        for f in replacements.get(i, [poly]):
            if i in replacements:
                patch_ids.append(len(output))
            output.append(f)
            regions.append(zone)
    fs[:] = output
    zones[:] = regions
    return paths, patch_ids, new_edges


edgepath, cheek_faces, flow_edges = cheek_transition()

head = mesh(
    "Face   |   Expression controls", vs, fs, skin, headcol, s=1, out=0.008, om=sink, cols=vc, norm=True
)
head.data.materials.append(sink)
head.data.materials[1] = mouthmat
for i, p in enumerate(head.data.polygons):
    p.material_index = 1 if zones[i] == 8 else 0
head.modifiers[-1].material_offset = 2
fc = head.data.attributes.new("Topology zones", "INT", "FACE")
fc.data.foreach_set("value", np.asarray(zones, dtype=np.int32))
for n, ids in groups.items():
    head.vertex_groups.new(name=n).add(ids, 1, "REPLACE")
for n, vals in zip(BL + [AH], blinks + [openmouth]):
    key(head, n, [vals.get(i, v) for i, v in enumerate(vs)])
area_flag = head.data.attributes.new("Cheek triangles", "BOOLEAN", "FACE")
for i in cheek_faces:
    area_flag.data[i].value = True
edge_flag = head.data.attributes.new("Cheek flow", "BOOLEAN", "EDGE")
for edge in head.data.edges:
    if tuple(sorted(edge.vertices)) in flow_edges:
        edge_flag.data[edge.index].value = True
head["Info"] = (
    "Use Object Data Properties → Shape Keys to blink or open the mouth. Eye parts follow the face."
)
for n, c, r, m, z in [
    ("Tongue", (0, -0.776, 0.18), (0.143, 0.042, 0.056), tonguemat, 0.18),
    ("Teeth", (0, -0.784, 0.337), (0.163, 0.045, 0.059), teethmat, 0.337),
]:
    o = ball(n, c, r, m, headcol)
    # Cavity elements appear as the mouth opens
    pts = [v.co.copy() for v in o.data.vertices]
    for v in o.data.vertices:
        v.co.y += 0.062
    drive(key(o, AH, pts), head, AH)


# fine corner-weighted line for closed lips
def mouthline(op):
    ps = []
    for i in range(45):
        a = pi * i / 44
        x, z = mouthxz(a, op)
        ps.append(
            (x, face(x, z) - 0.011, z, 0.73 * (0.4 + abs(cos(a)) ** 2) * (0.16 + 0.84 * sin(a) ** 0.28))
        )
    return ps


o = tube("Lip • cupid bow", mouthline(0), 0.0095, brown, linecol, 8, 1)
drive(key(o, AH, tube("", mouthline(1), 0.0095, None, None, 8, 1, return_points=True)), head, AH)
for sg in [-1, 1]:
    # modeled ears with a recessed concha and a raised helix
    ext = V((0.70 * sg, 0.714, 0))
    norm = V((0.714 * sg, -0.70, 0))
    up = V((0, 0, 1))
    base = V((1.023 * sg, -0.011, 0.733))
    earpoints = [
        (0.073, -0.081),
        (0.6, -0.093),
        (0.96, -0.045),
        (1, 0.018),
        (0.96, 0.063),
        (0.81, 0.093),
        (0.69, 0.060),
        (0.58, 0.026),
        (0.26, 0.017),
        (0.055, 0.018),
    ]
    vs = []
    cols = []
    for j, (r, ht) in enumerate(earpoints):
        for l in range(28):
            a = l * TAU / 28
            pt = (
                base
                + ext * ((0.176 * (1 + 0.29 * sin(a)) * cos(a) + 0.045 * sin(a)) * r)
                + up * (0.256 * sin(a) * r)
                + norm * ht
            )
            vs.append(pt)
            cols.append(lerpc("ffd0b8", "cb6b81", smooth((j - 5) / 3)))
    fs = grid(len(earpoints), 28) + [tuple(range(28)), tuple(range(len(vs) - 28, len(vs)))]
    mesh("Ear | helix " + str(sg), vs, fs, skin, headcol, s=1, out=0.006, om=sink, cols=cols, norm=True)
    tube(
        "Ear | inner rim " + str(sg),
        [
            (*tuple(base + ext * x + norm * 0.054 + up * z), r)
            for x, z, r in [
                (-0.065, 0.072, 0.05),
                (-0.018, 0.112, 0.72),
                (0.053, 0.108, 1),
                (0.069, 0.041, 0.83),
                (0.04, -0.033, 0.55),
                (-0.006, -0.09, 0.11),
            ]
        ],
        0.021,
        flat("Concha " + str(sg), "ffb3a5"),
        headcol,
    )
# Small strokes in warm ink over the sculpted tip
nosemat = flat("Nose | Coral", "b95c61")
for sg in [-1, 1]:
    tube(
        "Nostril",
        [
            (sg * x, face(x, z) - 0.006, z, r)
            for x, z, r in [(0.024, 0.496, 0.04), (0.039, 0.505, 0.86), (0.051, 0.515, 0.01)]
        ],
        0.006,
        nosemat,
        linecol,
    )
ball(
    "Nose | dew",
    (-0.013, face(-0.013, 0.581) - 0.005, 0.581),
    (0.018, 0.005, 0.010),
    flat("Light | Soft peach", "fff7e3"),
    linecol,
    16,
    8,
)


# --- 02 | Sparse triangle fans. The pupil, gradient and small glints live in UVs.
def follow(o, e, kind="eye"):
    pts = []
    for vertex in o.data.vertices:
        x, y, z = vertex.co
        h = eyeline(x)
        if kind == "eye":
            pts.append((x, face(x, h) + 0.025 + 0.002 * (y + 0.85), h + 0.003 * (z - 0.84)))
        else:
            pts.append((x, face(x, h + 0.1) - 0.012, h + 0.093 + (z - 1.08) * 0.56))
    drive(key(o, BL[e], pts), head, BL[e])
    return o


def eye_image(e, N=768):
    # UV coordinates measure radius from the one central vertex, irrespective of topology.
    a = ((np.arange(N, dtype=np.float32) + 0.5) / N - 0.5) * 2.04
    x, y = a[None, :], a[:, None]
    r = np.sqrt(x * x + y * y)
    angle = np.arctan2(y, x)

    def fade(u):
        k = np.clip(u, 0.0, 1.0)
        return k * k * (3.0 - 2.0 * k)

    def band(z, w):
        return np.exp(-((z / w) ** 2))

    def disk(x0, y0, w, h):
        return np.exp(-(((x - x0) / w) ** 2) - ((y - y0) / h) ** 2)

    def rgb(h):
        return np.array([int(h[j : j + 2], 16) / 255 for j in (0, 2, 4)], dtype=np.float32)

    canvas = np.empty((N, N, 4), dtype=np.float32)
    canvas[:, :, 3] = 1.0
    canvas[:, :, :3] = rgb("101631" if e else "191332")

    def dab(h, k):
        target = rgb(h) if isinstance(h, str) else h
        canvas[:, :, :3] += (target - canvas[:, :, :3]) * np.clip(k, 0.0, 1.0)[:, :, None]

    # Top shadow and lower crescent of reflected sky
    dab("26305a" if e else "423276", fade((0.66 - y) / 0.83))
    dab("328fa8" if e else "6266db", fade((0.26 - y - 0.24 * x * x) / 0.76))
    dab("a7f0e7" if e else "6feafa", fade((-0.17 - y) / 0.53))
    if e:
        horizon = 0.06 - 0.37 * x * x + 0.037 * np.sin(6 * x)
        dab("f5ffb8", 0.73 * band(y - horizon + 0.20, 0.226))
        dab("b9dfff", fade((horizon - y - 0.22) / 0.086))
        dab("76a6ff", 0.68 * fade((-y - 0.4) / 0.38))
        dab("f5fbff", 0.93 * band(y - horizon + 0.185, 0.081) * (0.75 + 0.22 * np.cos(25 * x + 3 * y)))
        dab("baff77", 0.57 * disk(-0.64, -0.254, 0.23, 0.15))
        dab("f3b9ff", 0.75 * disk(0.57, -0.59, 0.27, 0.16))
    else:
        dab("592975", 0.78 * disk(0.04, 0.162, 0.42, 0.51))
        dab("ba6dd3", 0.43 * disk(0.02, -0.28, 0.49, 0.20))
        dab("a9fff8", 0.95 * band(r - 0.676, 0.183) * fade((0.026 - y) / 0.56))
        dab("f782b2", 0.33 * band(r - 0.812, 0.084) * fade((y - 0.56) / 0.34))
        for sign in [-1, 1]:
            dab(
                "d9faff",
                0.97
                * band(x - sign * (0.535 - 0.315 * (y + 0.06) ** 2), 0.035)
                * band(y + 0.038, 0.296),
            )
    dab(
        "ffecbf",
        0.205
        * band(r - 0.736, 0.171)
        * (0.5 + 0.5 * np.cos(53 * angle + 5 * np.sin(7 * angle))) ** 5
        * fade(0.39 - y),
    )
    # Pupil and limbal ring
    p = np.sqrt((x / (0.308 if e else 0.263)) ** 2 + ((y - 0.038) / 0.332) ** 2)
    dab("fffbcd" if e else "d594fd", (0.47 if e else 0.35) * band(p - 1.04, 0.22))
    dab("1b152d" if not e else "20202f", fade((1.043 - p) / 0.108))
    dab("752567" if not e else "424147", fade((0.946 - p) / 0.13) * fade((0.31 - y) / 0.75))
    dab("30204e" if not e else "143961", 0.59 * fade((r - 0.79) / 0.17))
    dab("21132f" if not e else "17122e", fade((r - 0.914) / 0.049))
    # Small, deliberately irregular points of light.
    rng = random.Random(975 + e)
    for i in range(45 if e else 22):
        b = rng.uniform(0.52, 2.57) if i % 3 else rng.uniform(3.59, 5.79)
        d = rng.uniform(0.46, 0.86)
        sx, sy = d * cos(b), d * sin(b)
        w = rng.uniform(0.005, 0.020)
        dab("fffce6", rng.uniform(0.27, 0.96) * disk(sx, sy, w, w))
    for sx, sy, scal in [(0.438, -0.266, 0.135), (-0.39, -0.56, 0.061), (0.352, 0.488, 0.039)]:
        q = np.abs((x - sx) / scal) ** 0.56 + np.abs((y - sy) / (1.31 * scal)) ** 0.56
        dab("fff5cb", 0.38 * disk(sx, sy, scal * 0.87, scal * 0.87))
        dab("fffbe6", fade((1.07 - q) / 0.166))
    name = "Iris L • Lagoon" if e else "Iris R • Aurora"
    pic = bpy.data.images.new(name + " | 768", width=N, height=N, alpha=False, float_buffer=False)
    pic.colorspace_settings.name = "sRGB"
    pic.pixels.foreach_set(canvas.ravel())
    pic.update()
    pic.pack()
    m = material(name, "6bd6d6" if e else "6265e9")
    nd = Nodes(m)
    uv = nd.node("UVMap", -370)
    uv.uv_map = "Fan UV"
    tex = nd.node("TexImage", -135, 0, "Iris colour • 内嵌虹膜")
    tex.image = pic
    tex.extension = "EXTEND"
    nd.put(tex, 0, uv.outputs["UV"])
    nd.emit(tex.outputs[0], 220)
    return m


def fan(n, m, count, rings, e, sample, uv=False):
    # One pole. Increasing polar angle runs CCW in the frontal XZ plane.
    points = []
    colors = []
    polys = []
    coords = []
    for r in [0.0] + rings:
        for j in range(count if r else 1):
            a = TAU * j / count
            pos, co = sample(a, r)
            points.append(pos)
            colors.append(co)
            coords.append((0.5 + r * cos(a) / 2.04, 0.5 + r * sin(a) / 2.04))
    for j in range(count):
        k = (j + 1) % count
        polys.append((0, 1 + j, 1 + k))
        for level in range(len(rings) - 1):
            lo = 1 + level * count
            hi = lo + count
            i0, i1, j0, j1 = lo + j, lo + k, hi + j, hi + k
            # Mirror the diagonal direction across the vertical axis.
            if (j < count // 2) ^ (e == 0):
                polys.extend([(i0, j0, j1), (i0, j1, i1)])
            else:
                polys.extend([(i0, j0, i1), (i1, j0, j1)])
    ob = mesh(n, points, polys, m, eyescol, cols=None if uv else colors)
    if uv:
        layer = ob.data.uv_layers.new(name="Fan UV")
        for loop in ob.data.loops:
            layer.data[loop.index].uv = coords[loop.vertex_index]
    ob.vertex_groups.new(name="Pole | 中心").add([0], 1, "REPLACE")
    ob.vertex_groups.new(name="Rim | 外缘").add(
        list(range(len(points) - count, len(points))), 1, "REPLACE"
    )
    return follow(ob, e)


for e, sg in enumerate((-1, 1)):
    tag = ".L" if e else ".R"
    cx = 0.451 * sg
    cz = 0.870
    rx = 0.169 if not e else 0.178
    rz = 0.172

    def white_of_eye(a, r):
        x, z = eyeXZ(pi - a if sg > 0 else a)
        x = mix(cx, sg * x, r)
        z = mix(cz, z, r)
        y = eyey(x, z) + 0.004 + 0.026 * smooth((r - 0.986) / 0.166)
        c = lerpc("fffaf4", "ffdfed", 0.50 * smooth((z - 0.77) / 0.21))
        c = lerpc(c, "de92c3", 0.72 * smooth((z - 0.872 + 0.11 * (x * sg - 0.45)) / 0.151))
        c = lerpc(c, "ffb4bf", 0.40 * smooth((r - 0.78) / 0.34))
        return (x, y, z), c

    # Two support rings plus the tucked edge keep the white behind the lash line.
    sclera = fan("Sclera • triangle shell" + tag, scleraMat, 32, [0.365, 0.705, 1.093], e, white_of_eye)

    def iris_disk(a, r):
        x = cx + rx * r * cos(a)
        z = cz + rz * r * sin(a)
        depth = eyey(x, z) - 0.011 - 0.043 * (1.0 - r)
        return (x, depth, z), None

    iris = fan("Iris" + tag + " | radial 48", eye_image(e), 48, [1.0], e, iris_disk, uv=True)
    iris["Topology"] = "One shared central vertex / 48 triangles / no interior rings"
    iris["UV"] = "Fan UV • 768 px • packed"

    # Two separate oval polished highlights in the same positions as the reference.
    # Sample the plane of the underlying iris fan to avoid any z-fighting.
    def catch_depth(x, z):
        u = (x - cx) / rx
        v = (z - cz) / rz
        t = atan2(v, u) % TAU * 48 / TAU
        j = int(t)
        a = j * TAU / 48
        b = (j + 1) * TAU / 48
        p = (u * sin(b) - v * cos(b)) / sin(b - a)
        q = (v * cos(a) - u * sin(a)) / sin(b - a)
        yc = iris.data.vertices[0].co.y
        ya = iris.data.vertices[j % 48 + 1].co.y
        yb = iris.data.vertices[(j + 1) % 48 + 1].co.y
        shell = eyey(x, z) - 0.010
        return min((1 - p - q) * yc + p * ya + q * yb, shell) - 0.006

    for ix, (du, dv, dx, dz) in enumerate(
        [(-0.815, 0.222, 0.052, 0.019), (0.817, -0.395, 0.028, 0.0105)]
    ):

        def shine_pt(a, r):
            x = cx + du * rx + dx * r * cos(a)
            z = cz + dv * rz + dz * r * sin(a) - 0.115 * (x - cx - du * rx)
            return (x, catch_depth(x, z) - 0.003 * (1 - r), z), color("fffefe")

        fan("Catchlight " + str(ix + 1) + tag, white, 20, [1.0], e, shine_pt)

    def stroke(n, path, m, kind="top", depth=0.008, width=1, steps=1, outline_width=0):
        # Ribbon cross-section tracks the face with a narrow edge in depth
        pts = []
        for x, y, z, w in path:
            pts.append((x * sg, y, z, depth * clamp(w / 0.01, 0.06, 1), w * width))
        o = tube(n + tag, pts, 1, m, linecol, 10, steps, normal=(0, -1, 0), out=outline_width)
        if kind == "crease":
            follow(o, e, kind)
        elif kind:
            new = []
            for i, (x, y, z, d, w) in enumerate(pts):
                ax = abs(x)
                a = acos(-clamp((ax - 0.491) / 0.327, -1, 1))
                _, z0 = eyeXZ(a if kind == "top" else -a)
                dz = (z - z0) * smooth((ax - 0.184) / 0.079)
                if "wing" in n:
                    if len(pts) == 7:
                        dz = [0.002, 0.004, 0.028, 0.033, 0.052, 0.091, 0.11][i]
                    else:
                        dz = [0.002, 0.002, 0.004, -0.029, -0.043][i]
                if "inner" in n:
                    dz = 0
                h = eyeline(min(ax, 0.818)) + 0.76 * dz + 0.24 * max(0, ax - 0.818)
                yy = face(min(ax, 0.818), h) - 0.018 + 0.58 * max(0, ax - 0.818)
                if "reflected" in n or "silk" in n:
                    yy -= 0.009
                if "lower" in n:
                    yy += 0.04
                new.append((x, yy, h, d, w * 0.80))
            drive(
                key(
                    o,
                    BL[e],
                    tube("", new, 1, None, None, 10, steps, normal=(0, -1, 0), return_points=True),
                ),
                head,
                BL[e],
            )
        return o

    # Thin upper lash, extended at the inner corner and forked at the temple.
    p = []
    for j in range(49):
        a = 0.392 + (pi - 0.392) * j / 48
        x, z = eyeXZ(a)
        t = j / 48
        thick = 0.0006 + 0.0137 * sin(pi * t) ** 0.52 + 0.013 * t
        p.append((x, eyey(x, z) - 0.028, z + 0.002, thick))
    p.extend(
        [
            (0.837, -0.604, 0.789, 0.014),
            (0.859, -0.596, 0.783, 0.011),
            (0.882, -0.582, 0.782, 0.009),
            (0.903, -0.566, 0.785, 0.006),
            (0.917, -0.556, 0.797, 0.003),
            (0.923, -0.551, 0.809, 0.0005),
        ]
    )
    stroke("Lash | fan", p, liner, outline_width=0.001)
    stroke(
        "Lash | reflected violet",
        [(x, y - 0.008, z + 0.002, t * 0.56) for x, y, z, t in p[1:-2]],
        liner2,
        depth=0.003,
    )
    # The fine teardrop hook sits just under the main line.
    hook = [
        (0.333, 1.018, 0.003),
        (0.283, 1.017, 0.008),
        (0.231, 1.003, 0.008),
        (0.199, 0.974, 0.006),
        (0.192, 0.953, 0.004),
        (0.202, 0.943, 0.0025),
        (0.212, 0.945, 0.0003),
    ]
    stroke(
        "Lash | inner curl",
        [(x, eyey(x, z) - 0.028, z, w) for x, z, w in hook],
        liner,
        "top",
        0.004,
        steps=4,
    )
    stroke(
        "Lash | inner point",
        [
            (x, min(eyey(x, z) - 0.026, face(x, z) - 0.012), z, w)
            for x, z, w in [
                (0.131, 0.965, 0.0002),
                (0.182, 0.975, 0.005),
                (0.235, 0.997, 0.008),
                (0.309, 1.019, 0.006),
                (0.363, 1.027, 0.0002),
            ]
        ],
        liner,
        "top",
        0.005,
        steps=4,
    )
    for num, nodes in enumerate(
        [
            [
                (0.708, 0.933, 0.001),
                (0.756, 0.897, 0.014),
                (0.822, 0.849, 0.021),
                (0.894, 0.818, 0.017),
                (0.949, 0.823, 0.009),
                (0.971, 0.85, 0.005),
                (0.963, 0.868, 0.0003),
            ],
            [
                (0.765, 0.887, 0.003),
                (0.801, 0.853, 0.014),
                (0.823, 0.805, 0.013),
                (0.811, 0.773, 0.008),
                (0.782, 0.751, 0.0003),
            ],
        ]
    ):
        lash = [
            (
                x,
                min(eyey(x, z) - 0.028, face(x, z) - 0.024)
                if x < 0.786
                else -0.634 + 0.638 * (x - 0.79),
                z,
                r,
            )
            for x, z, r in nodes
        ]
        stroke("Lash | wing", lash, liner, steps=5)
        if not num:
            stroke(
                "Lash | wing silk",
                [(x, y - 0.008, z + 0.002, w * 0.51) for x, y, z, w in lash],
                liner2,
                steps=5,
                depth=0.003,
            )
    ps = []
    for j in range(35):
        a = -0.65 - (pi - 0.88) * j / 34
        x, z = eyeXZ(a)
        ps.append((x, eyey(x, z) - 0.022, z + 0.002, 0.0003 + 0.006 * sin(pi * j / 34) ** 0.81))
    stroke("Lash | lower", ps, dark, "bottom", depth=0.005)
    # Deliberate triangular strokes. No bevelled cylinders at the lower lash tips.
    for a, w, dh in [(2.024, 0.012, 0.023), (2.277, 0.011, 0.026), (2.536, 0.009, 0.016)]:
        pts = []
        for t in [-0.5, 0.5]:
            x, z = eyeXZ(-(a + t * 2 * w / (0.326 * sin(a))))
            pts.append((x * sg, eyey(x, z) - 0.025, z + 0.003))
        x, z = eyeXZ(-a)
        pts.append(((x + w * 0.66) * sg, eyey(x, z) - 0.018, z - dh))
        flick = mesh("Lash | triangle" + tag, pts, [(0, 2, 1) if sg > 0 else (0, 1, 2)], dark, linecol)
        drive(
            key(flick, BL[e], [(x, face(x, eyeline(x)) + 0.019, eyeline(x)) for x, y, z in pts]),
            head,
            BL[e],
        )
    stroke(
        "Eyelid | fold",
        [
            (x, face(x, z) - 0.013, z, r)
            for x, z, r in [
                (0.236, 1.099, 0.0004),
                (0.367, 1.09, 0.004),
                (0.508, 1.073, 0.006),
                (0.707, 1.009, 0.0045),
                (0.788, 0.953, 0.0004),
            ]
        ],
        liner2,
        "crease",
        0.004,
        steps=5,
    )
    # A tapered pink wedge above the inside corner, following the eyebrow.
    crease = [
        (0.192, 1.13),
        (0.201, 1.209),
        (0.257, 1.211),
        (0.328, 1.198),
        (0.41, 1.17),
        (0.30, 1.18),
        (0.228, 1.171),
    ]
    pts = [(sg * x, face(x, z) - 0.018, z) for x, z in crease]
    ff = [(0, 6, 1), (6, 2, 1), (2, 6, 5), (2, 5, 3), (3, 5, 4)]
    if sg < 0:
        ff = [p[::-1] for p in ff]
    patch = mesh(
        "Eyelid | triangle crease" + tag,
        pts,
        ff,
        scleraMat,
        linecol,
        cols=[color(c) for c in ("b85b89", "ac586f", "d6819d", "e39bae", "f6baa7", "efabb4", "fbb9c6")],
    )
    follow(patch, e, "crease")
    stroke(
        "Eyelid | canthus",
        [
            (x, face(x, z) - 0.021, z, r)
            for x, z, r in [
                (0.192, 1.13, 0.0003),
                (0.195, 1.18, 0.003),
                (0.201, 1.206, 0.004),
                (0.255, 1.21, 0.0035),
                (0.345, 1.19, 0.0003),
            ]
        ],
        lidmat,
        "crease",
        0.003,
        steps=4,
    )
    brow = [
        (0.189, 1.336, 0.001),
        (0.281, 1.337, 0.017),
        (0.425, 1.328, 0.026),
        (0.588, 1.301, 0.016),
        (0.728, 1.245, 0.0004),
    ]
    stroke(
        "Brow | willow",
        [(x, face(x, z) - 0.023, z, r) for x, z, r in brow],
        liner2,
        None,
        0.010,
        steps=6,
        outline_width=0.003,
    )
# thin sunlit cheek accents
blushline = flat("Blush | Warm peach", "f69491")
for sg in (-1, 1):
    for x in [0.518, 0.564, 0.610]:
        z = 0.55 + 0.06 * (x - 0.515)
        tube(
            "Blush | hatch",
            [
                (sg * (x + u), face(x + u, z + u * 1.45) - 0.004, z + u * 1.45, w)
                for u, w in [(-0.011, 0.05), (0, 1), (0.011, 0.05)]
            ],
            0.004,
            blushline,
            linecol,
            6,
        )
    ball(
        "Cheek | glint",
        (sg * 0.683, face(0.683, 0.579) - 0.006, 0.579),
        (0.014, 0.004, 0.006),
        white,
        linecol,
        16,
        8,
        rot=(0, 0, 0.49 * sg),
    )


# --- 04 | hair. Freeform tapered meshes, each with its own editable cage -------
# Position, half breadth and half depth, with a shallow fluted profile
def hairpaint(p, t, j=0, accent=0):
    x, y, z = p
    a = clamp((z + 0.7) / 3.48)
    c = lerpc("8f47f1", "f440ce", smooth(a / 0.42))
    c = lerpc(c, "ba42ec", 0.60 * gauss((a - 0.55) / 0.16))
    c = lerpc(c, "e672fc", smooth((a - 0.55) / 0.46))
    c = lerpc(c, "f7b2ff", 0.23 * gauss((a - 0.83) / 0.12))
    c = lerpc(c, "7d60ef", clamp((-z + 0.33) / 1.26))
    c = lerpc(c, "ffd5fb", 0.40 * smooth((t - 0.68) / 0.32))
    if accent == 1:
        c = lerpc(c, "ffc3fa", 0.35)
    if accent == 2:
        c = lerpc(c, "8044de", 0.50)
    if accent == 3:
        c = lerpc(c, "ff57be", 0.48)
    if accent == 4:
        c = lerpc(c, "beaaff", 0.47)
    if accent == -1:
        c = lerpc(c, "8042bd", 0.5)
    return c


def lock(n, path, C, front=(0, -1, 0), accent=0, k=20, outline=0.011, shine=True):
    vs = []
    cc = []
    fs = []
    lengths = [0]
    for a, b in zip(path, path[1:]):
        lengths.append(lengths[-1] + (V(b[:3]) - V(a[:3])).length)

    def frame(i):
        p = path[i]
        c = V(p[:3])
        T = (V(path[min(i + 1, len(path) - 1)][:3]) - V(path[max(i - 1, 0)][:3])).normalized()
        B = V(front)
        width = T.cross(B).normalized()
        return c, width, width.cross(T).normalized()

    for i, p in enumerate(path):
        c, u, v = frame(i)
        t = lengths[i] / lengths[-1]
        w = max(0.0005, p[3])
        d = max(0.0005, p[4])
        base = hairpaint(c, t, accent=accent)
        for j in range(k):
            a = (j / k) * TAU
            cr = cos(a)
            sn = sin(a)
            b = 0.10 * sin(t * 5 - 0.2) + 0.06
            ridge = (0.066 * gauss((cr - b) / 0.33) - 0.057 * gauss((cr + 0.53) / 0.17)) if sn > 0 else 0
            pp = c + w * cr * u + d * (sn + ridge) * v
            vs.append(pp)
            col = lerpc(base, "47108e", 0.76 * clamp((abs(cr) - 0.53) / 0.42))
            if sn > 0:
                f = gauss((cr - 0.35 - 0.20 * sin(6 * t)) / 0.38)
                col = lerpc(col, "ffe5fb", 0.29 * f)
                col = lerpc(col, "480583", 0.65 * gauss((cr + 0.61) / 0.21))
            cc.append(col)
    # Frame width x depth points opposite to the path tangent
    fs = grid(len(path), k)
    fs.extend([tuple(range(k - 1, -1, -1)), tuple(range(len(vs) - k, len(vs)))])
    fs = [f[::-1] for f in fs]
    o = mesh(n, vs, fs, hairmain, C, s=1, out=outline, cols=cc)
    if outline > 0:
        vg = o.vertex_groups.new(name="Edge falloff")
        for i, p in enumerate(path):
            vg.add(list(range(i * k, (i + 1) * k)), 0.085 + 0.915 * smooth(p[3] / 0.056), "REPLACE")
        o.modifiers[-1].vertex_group = vg.name
    start = len(C.objects)
    if shine and len(path) > 19:
        # A curving specular ribbon interrupted by slim flecks of light
        nsteps = len(path)
        length = lengths[-1]
        for stripe in (0, 1):
            surf = []
            cf = []
            for i, p in enumerate(path):
                t = lengths[i] / length
                c, u, v = frame(i)
                w = max(p[3], 0.001)
                d = max(p[4], 0.001)
                mid = 0.23 + 0.20 * sin(t * 5 + 1.7)
                breadth = (0.135 + 0.113 * sin(10 * t + 0.2)) * smooth(t / 0.2) * smooth((1 - t) / 0.23)
                if stripe == 1:
                    if t <= 0.08 or t >= 0.88:
                        continue
                    mid = mid - 0.38
                    breadth = 0.028 * smooth((t - 0.08) / 0.2) * smooth((0.88 - t) / 0.3)
                breadth = max(breadth, 0.00004 / w)
                for j in range(4):
                    cr = mid + breadth * (j / 1.5 - 1)
                    sn = sqrt(1 - cr * cr)
                    a = 0.10 * sin(t * 5 - 0.2) + 0.06
                    ridge = 0.066 * gauss((cr - a) / 0.33) - 0.057 * gauss((cr + 0.53) / 0.17)
                    pt = c + w * cr * u + d * (sn + ridge + 0.004) * v
                    surf.append(pt)
                    col = lerpc(
                        hairpaint(c, t, accent=accent),
                        "fff0fa",
                        0.30 + 0.34 * gauss((t - 0.47) / 0.105) + 0.15 * stripe,
                    )
                    cf.append(col)
            mesh(
                n + " | sheen " + str(stripe + 1),
                surf,
                grid(len(surf) // 4, 4, False),
                satin,
                C,
                s=1,
                cols=cf,
            )
    # Keep the painted streaks and the insert with their parent strand
    for piece in list(C.objects)[start:] + [C.objects.get(n + " | undercurl")]:
        if piece:
            piece.parent = o
            piece.matrix_parent_inverse = Matrix.Identity(4)
    return o


def curl(
    n,
    leads,
    ctr,
    R,
    start,
    direction,
    C,
    turns=1.31,
    H=1.0,
    U=(1, 0, 0),
    Vt=(0, 0, 1),
    accent=0,
    thick=1.0,
    push=1.0,
    steps=4,
    outline=0.010,
):
    # A volute whose width shrinks with its pitch. All turns have real depth.
    u = V(U).normalized()
    v = V(Vt).normalized()
    normal = u.cross(v).normalized()
    ctr = V(ctr)
    N = int(turns * 28)
    tail = []
    for j in range(N + 1):
        t = j / N
        a = radians(start) + direction * t * TAU * turns
        r = R * (1 - 0.984 * t) ** 1.1
        w = R * 0.53 / turns * (1.23 - 0.31 * t) * smooth((1 - t) / 0.416) + 0.0006
        d = R * (0.61 - 0.36 * t) * smooth((1 - t) / 0.373) + 0.0006
        c = (
            ctr
            + r * (u * cos(a) + v * (H * sin(a)))
            + normal * (R * push * (0.65 * t + 0.034 * sin(4 * t) + 0.05 * smooth((t - 0.75) / 0.22)))
        )
        tail.append((*c, w * thick, d * thick))
    if leads:
        startpts = spline(leads + tail[:2], steps)[: -steps - 1]
    else:
        startpts = []
    path = startpts + tail
    for pass_i in range(4):
        old = path[:]
        for i in range(1, min(len(path) - 1, len(startpts) + 5)):
            path[i] = tuple(
                a * 0.239 + b * 0.522 + c * 0.239 for a, b, c in zip(old[i - 1], old[i], old[i + 1])
            )
    if turns > 1.0 and thick > 0.89:
        # Darker strand at the core prevents a see-through pinhole in a tight roll
        K = 24
        cr = ctr + normal * R * 0.115
        vs = []
        cc = []
        for i in range(1, 14):
            lat = (i / 14 - 0.5) * pi
            for j in range(K):
                a = j * TAU / K
                p = cr + R * (
                    cos(lat) * (0.79 * cos(a) * u + 0.80 * sin(a) * v * H) + 0.22 * sin(lat) * normal
                )
                vs.append(p)
                cc.append(lerpc(hairpaint(p, 0.3, accent=accent), "571a9e", 0.56))
        fs = grid(13, K) + [tuple(range(K - 1, -1, -1)), tuple(range(12 * K, 13 * K))]
        mesh(n + " | undercurl", vs, fs, hairmain, C, cols=cc)
    return lock(n, path, C, normal, accent, outline=outline)


def wave(n, nodes, C, accent=0, front=(0, -1, 0), outline=0.011, steps=4):
    return lock(n, spline(nodes, steps), C, front, accent, outline=outline)


# Underlying cap, seam above the brows and down behind both ears
def cap():
    vs = []
    cc = []
    K = 64
    N = 24
    for i in range(N + 1):
        for j in range(K):
            a = j * TAU / K
            ca = cos(a)
            sa = sin(a)
            end = mix(2.67, 1.385, smooth((ca - 0.125) / 0.64))
            t = i / N
            b = mix(0.016, end, t)
            r = sin(b) * (1 + 0.011 * cos(14 * a + 0.3 * sin(b)) + 0.02 * t)
            p = (1.186 * sa * r, 0.16 - 1.182 * ca * r, 1.39 + 1.32 * cos(b))
            vs.append(p)
            cc.append(hairpaint(p, t, accent=-1))
    fs = [f[::-1] for f in grid(N + 1, K)]
    fs.append(tuple(range(K)))
    fs.append(tuple(reversed(range(N * K, (N + 1) * K))))
    return mesh("Crown | base", vs, fs, hairmain, back, s=1, cols=cc, out=0.009)


cap()


def mantle():
    tab = [
        (-0.74, 0.26, 0.67, 0.17),
        (-0.68, 0.93, 0.665, 0.46),
        (-0.39, 1.52, 0.57, 0.68),
        (0.03, 1.685, 0.56, 0.78),
        (0.55, 1.48, 0.534, 0.823),
        (0.95, 1.276, 0.573, 0.837),
        (1.43, 1.21, 0.54, 0.844),
        (1.96, 1.096, 0.435, 0.791),
        (2.35, 0.77, 0.354, 0.684),
        (2.61, 0.43, 0.33, 0.44),
        (2.687, 0.111, 0.245, 0.134),
    ]
    vs = []
    cc = []
    N = 28
    K = 72
    for i in range(N + 1):
        z = mix(tab[0][0], tab[-1][0], i / N)
        w, y, d = interp(tab, z)
        for j in range(K):
            a = TAU * j / K
            rr = 1 + 0.051 * cos(a * 12 - 1.8 * z) * clamp((2.6 - z) / 2.1)
            p = (
                w * rr * sin(a),
                y - d * rr * cos(a) + 0.585 * max(cos(a), 0) ** 5,
                z + 0.049 * sin(a * 9 + 0.6 * z) * clamp(1 - z / 2) * smooth((z + 0.80) / 0.32),
            )
            vs.append(p)
            cc.append(hairpaint(p, 0, accent=-1))
    fs = grid(N + 1, K) + [tuple(range(K - 1, -1, -1)), tuple(range(N * K, (N + 1) * K))]
    mesh("Mantle | inner waves", vs, fs, hairmain, back, s=1, out=0.009, cols=cc)


mantle()
# Bangs flow from an off-centre whorl
part = (-0.40, -0.56, 2.503)
curl(
    "01 | North star",
    [(*part, 0.118, 0.078), (-0.27, -0.80, 2.478, 0.187, 0.148), (0.158, -0.932, 2.39, 0.248, 0.198)],
    (0.032, -1.003, 1.956),
    0.338,
    10,
    -1,
    bangs,
    turns=1.255,
    H=1.048,
    accent=1,
    thick=1.12,
    push=1.26,
)
curl(
    "02 | Honeydrop",
    [
        (-0.434, -0.59, 2.533, 0.086, 0.083),
        (-0.57, -0.788, 2.382, 0.196, 0.18),
        (-0.435, -0.923, 2.236, 0.243, 0.196),
        (-0.29, -0.985, 2.015, 0.16, 0.142),
    ],
    (-0.448, -0.994, 1.779),
    0.215,
    29,
    -1,
    bangs,
    turns=1.11,
    H=1.19,
    accent=3,
    thick=1.05,
)
curl(
    "03 | Comet",
    [
        (-0.38, -0.504, 2.533, 0.072, 0.065),
        (-0.125, -0.659, 2.549, 0.179, 0.164),
        (0.241, -0.802, 2.406, 0.234, 0.210),
        (0.704, -0.828, 2.148, 0.221, 0.174),
    ],
    (0.616, -0.855, 1.818),
    0.282,
    8,
    -1,
    bangs,
    turns=1.20,
    H=1.08,
    accent=0,
    thick=1.18,
)
curl(
    "04 | Primrose",
    [
        (-0.525, -0.41, 2.504, 0.102, 0.09),
        (-0.828, -0.54, 2.287, 0.225, 0.184),
        (-0.843, -0.638, 2.09, 0.216, 0.188),
    ],
    (-0.966, -0.668, 1.819),
    0.306,
    14,
    -1,
    bangs,
    turns=1.23,
    H=1.04,
    accent=4,
    thick=1.16,
    U=(0.876, -0.48, 0),
)
curl(
    "05 | Forelock",
    [
        (-0.435, -0.681, 2.531, 0.033, 0.04),
        (-0.644, -0.81, 2.434, 0.129, 0.091),
        (-0.789, -0.924, 2.266, 0.119, 0.115),
    ],
    (-0.756, -0.969, 2.094),
    0.138,
    182,
    1,
    bangs,
    turns=1,
    H=1.18,
    accent=1,
    thick=0.97,
)
# Brow to collar: the long free S-shaped curl
wave(
    "06 | Silken question",
    [
        (-0.386, -0.601, 2.554, 0.055, 0.044),
        (0.002, -0.686, 2.575, 0.167, 0.139),
        (0.426, -0.654, 2.444, 0.202, 0.161),
        (0.842, -0.633, 2.132, 0.162, 0.168),
        (1.061, -0.602, 1.623, 0.161, 0.137),
        (1.06, -0.623, 1.099, 0.123, 0.126),
        (1.01, -0.665, 0.709, 0.106, 0.105),
        (0.831, -0.75, 0.226, 0.129, 0.124),
        (0.642, -0.865, -0.167, 0.147, 0.146),
        (0.68, -0.968, -0.522, 0.17, 0.145),
        (0.952, -0.992, -0.71, 0.174, 0.137),
        (1.212, -0.95, -0.617, 0.138, 0.118),
        (1.263, -0.931, -0.396, 0.088, 0.084),
        (1.158, -0.924, -0.266, 0.049, 0.047),
        (1.057, -0.937, -0.28, 0.025, 0.022),
        (1.042, -0.962, -0.359, 0.001, 0.001),
    ],
    side,
    1,
    outline=0.011,
)
curl(
    "07 | Cadenza",
    [
        (-0.596, -0.39, 2.351, 0.096, 0.11),
        (-0.989, -0.467, 2.08, 0.235, 0.198),
        (-1.15, -0.471, 1.58, 0.202, 0.168),
        (-1.018, -0.552, 1.075, 0.122, 0.125),
        (-0.985, -0.626, 0.716, 0.096, 0.096),
        (-0.90, -0.707, 0.427, 0.087, 0.085),
    ],
    (-0.994, -0.686, 0.197),
    0.20,
    20,
    -1,
    side,
    turns=0.86,
    H=1.19,
    accent=0,
    thick=0.86,
)
curl(
    "08 | Temple",
    [
        (0.344, -0.756, 2.468, 0.044, 0.036),
        (0.713, -0.85, 2.175, 0.088, 0.087),
        (0.932, -0.81, 1.864, 0.099, 0.086),
    ],
    (0.949, -0.81, 1.563),
    0.123,
    16,
    -1,
    side,
    turns=0.96,
    H=1.46,
    accent=1,
    thick=0.83,
    outline=0.006,
)
curl(
    "09 | Western cheek",
    [(-0.909, -0.291, 2.015, 0.123, 0.132), (-1.184, -0.294, 1.727, 0.171, 0.174)],
    (-1.153, -0.441, 1.176),
    0.193,
    138,
    1,
    side,
    turns=1.08,
    H=1.39,
    accent=2,
    U=(0.761, -0.649, 0),
)
# Swept top bun (visible from three quarters)
curl(
    "10 | Astral knot",
    [
        (-0.45, -0.54, 2.561, 0.030, 0.036),
        (-0.13, -0.537, 2.672, 0.158, 0.133),
        (0.267, -0.516, 2.631, 0.247, 0.195),
        (0.623, -0.46, 2.442, 0.272, 0.23),
    ],
    (1.05, -0.40, 2.456),
    0.404,
    262,
    1,
    side,
    turns=1.42,
    H=1.04,
    accent=1,
    thick=1.19,
    U=(0.974, 0.226, 0),
    push=1.2,
)
# Ahoge
curl(
    "11 | Antenna",
    [
        (-0.44, -0.655, 2.546, 0.003, 0.005),
        (-0.623, -0.802, 2.843, 0.032, 0.026),
        (-0.815, -0.795, 2.927, 0.072, 0.052),
        (-0.977, -0.757, 2.803, 0.062, 0.051),
        (-1.026, -0.702, 2.546, 0.026, 0.025),
        (-1.095, -0.613, 2.403, 0.021, 0.019),
    ],
    (-1.466, -0.535, 2.568),
    0.386,
    308,
    -1,
    side,
    turns=1.125,
    H=0.832,
    accent=1,
    thick=0.45,
    outline=0.006,
)
# Outer curtain coils and flying pieces. Deliberately asymmetric silhouettes.
curl(
    "12 | East tide",
    [
        (0.185, 0.002, 2.612, 0.142, 0.120),
        (0.741, -0.05, 2.391, 0.281, 0.233),
        (1.135, -0.077, 1.923, 0.291, 0.269),
        (1.346, -0.101, 1.45, 0.247, 0.225),
    ],
    (1.699, -0.084, 1.406),
    0.363,
    230,
    1,
    side,
    turns=1.015,
    H=1.05,
    accent=3,
    thick=1.09,
    U=(0.93, 0.37, 0),
)
curl(
    "13 | East shell",
    [
        (0.394, -0.119, 2.409, 0.19, 0.137),
        (0.831, -0.251, 2.099, 0.323, 0.266),
        (1.111, -0.298, 1.624, 0.291, 0.233),
    ],
    (1.222, -0.349, 1.012),
    0.312,
    27,
    -1,
    side,
    turns=1.22,
    H=1.17,
    accent=1,
    thick=1.24,
    U=(0.73, 0.683, 0),
)
curl(
    "14 | East ocean",
    [
        (0.827, 0.156, 1.778, 0.23, 0.227),
        (1.229, 0.007, 1.141, 0.38, 0.31),
        (1.226, -0.113, 0.416, 0.402, 0.371),
    ],
    (1.632, -0.095, 0.176),
    0.557,
    205,
    1,
    side,
    turns=1.21,
    H=0.992,
    accent=0,
    thick=1.17,
    U=(0.901, 0.434, 0),
)
curl(
    "15 | East undertow",
    [
        (0.991, 0.112, 1.032, 0.104, 0.141),
        (0.957, -0.197, 0.564, 0.238, 0.235),
        (0.859, -0.288, 0.123, 0.233, 0.199),
    ],
    (1.055, -0.294, -0.178),
    0.326,
    166,
    1,
    side,
    turns=1.12,
    H=1.163,
    accent=2,
    thick=1.03,
)
curl(
    "16 | Airy lock",
    [(1.047, 0.558, 1.831, 0.132, 0.118), (1.276, 0.371, 1.18, 0.246, 0.192)],
    (1.662, 0.232, 0.723),
    0.305,
    163,
    1,
    side,
    turns=0.98,
    H=0.86,
    accent=4,
    thick=1.02,
    U=(0.89, 0.452, 0),
)
curl(
    "17 | Westerly",
    [
        (-0.412, 0.293, 2.46, 0.142, 0.161),
        (-0.892, 0.012, 2.144, 0.306, 0.244),
        (-1.147, -0.077, 1.618, 0.367, 0.311),
        (-1.276, -0.061, 1.193, 0.279, 0.215),
    ],
    (-1.591, 0.022, 1.168),
    0.367,
    317,
    -1,
    side,
    turns=0.957,
    H=1.13,
    accent=3,
    thick=1.03,
    U=(0.808, -0.589, 0),
)
curl(
    "18 | Dusk envelope",
    [
        (-0.856, 0.313, 1.794, 0.22, 0.199),
        (-1.193, -0.032, 1.282, 0.351, 0.31),
        (-1.222, -0.125, 0.641, 0.387, 0.374),
    ],
    (-1.581, -0.137, 0.255),
    0.561,
    345,
    -1,
    side,
    turns=1.303,
    H=1.051,
    accent=1,
    thick=1.19,
    U=(0.934, -0.357, 0),
)
curl(
    "19 | West shell",
    [(-0.943, 0.135, 1.621, 0.092, 0.091), (-1.171, -0.223, 1.214, 0.256, 0.196)],
    (-1.17, -0.386, 0.81),
    0.251,
    142,
    1,
    side,
    turns=1.15,
    H=1.33,
    accent=4,
    thick=1.22,
    U=(0.866, -0.5, 0),
)
curl(
    "20 | Drizzle",
    [
        (-0.893, -0.119, 0.625, 0.225, 0.215),
        (-1.054, -0.229, 0.284, 0.296, 0.214),
        (-1.206, -0.322, -0.083, 0.274, 0.261),
    ],
    (-1.445, -0.269, -0.25),
    0.304,
    354,
    -1,
    side,
    turns=0.91,
    H=0.95,
    accent=3,
    thick=0.935,
)
# Rear cascades built across and around the silhouette
for j in range(9):
    a = (j - 4) * 0.339
    U = (cos(a), -sin(a), 0)
    sg = 1

    def arc(a, r, z, w, d):
        return (r * sin(a), 0.16 + r * cos(a), z, w, d)

    z = (0.29 if j % 2 else -0.068) + 0.089 * cos(j * 1.43)
    R = (0.384 if j % 2 else 0.431) + 0.022 * sin(j * 5)
    curl(
        "Arc " + str(j + 1).zfill(2) + " | mantle",
        [
            (-0.35, -0.079, 2.486, 0.119, 0.145),
            arc(a - 0.27, 0.565, 2.56, 0.193, 0.177),
            arc(a - 0.13, 1, 2.118, 0.272, 0.226),
            arc(a + 0.026, 1.235, 1.524, 0.288, 0.233),
            arc(a + 0.14 * sg, 1.341, 1.01, 0.313, 0.235),
            arc(a + 0.227 * sg, 1.414, 0.57 + z, 0.282, 0.216),
        ],
        arc(a, 1.423, z, 0, 0)[:3],
        R,
        157 if sg > 0 else 23,
        sg,
        back,
        turns=1.28,
        H=1.16,
        accent=[0, 3, 2, 1][j % 4],
        U=tuple(-r for r in U),
        thick=1.11,
    )
# --- 05 | a single astrolabe lens ------------------------------------------------
X = V((1, 0, 0))
Y = V((0, 1, 0))
Zup = V((0, 0, 1))


def star(n, c, w, h, m, C, om=gink, outline=0.003, u=X, v=Zup, pts=4, r=0.36, rot=0):
    N = pts * 2
    u, v = V(u).normalized(), V(v).normalized()
    front = u.cross(v).normalized()
    vs = [V(c) + front * 0.28 * w, V(c) - front * 0.18 * w]
    for j in range(N):
        a = j * TAU / N + rot
        vs.append(V(c) + (u * (w * cos(a)) + v * (h * sin(a))) * (1 if j % 2 == 0 else r))
    fs = []
    for j in range(N):
        k = (j + 1) % N
        fs.extend([(0, 2 + j, 2 + k), (1, 2 + k, 2 + j)])
    return mesh(n, vs, fs, m, C, sm=False, out=outline, om=om)


def crystal(n, c, w, h, m, C, ydepth=0.73, om=ink, outline=0.003):
    ps = []
    K = 9
    for z, a in [(-0.97, 0.06), (-0.42, 0.83), (-0.03, 1), (0.46, 0.68), (0.99, 0.02)]:
        for j in range(K):
            ps.append(
                tuple(V(c) + V((a * w * sin(TAU * j / K), -ydepth * w * a * cos(TAU * j / K), z * h)))
            )
    fs = grid(5, K) + [tuple(range(K - 1, -1, -1)), tuple(range(4 * K, 5 * K))]
    return mesh(n, ps, fs, m, C, sm=False, out=outline, om=om)


def bead(n, pt, r, C=goldcol, mat=gold, stroke=0.002):
    return ball(n, pt, r, mat, C, 16, 10, stroke, om=gink)


lp = V((0.505, -0.998, 0.810))
lu = V((1, 0.274, 0.028)).normalized()
lv = V((-0.014, 0.024, 1)).normalized()
ln = lu.cross(lv).normalized()
R = 0.314


def lens(u, v, d=0):
    return lp + lu * u + lv * v + ln * d


def polar(a, d=0, rad=R):
    return lens(rad * cos(radians(a)), rad * sin(radians(a)), d)


ring("Bezel | main", lp, lu * R, lv * R, 0.018, gold, goldcol, 0.0038, gink, k=12, N=100)
ring(
    "Bezel | sun thread",
    lp + ln * 0.009,
    lu * (R - 0.018),
    lv * (R - 0.018),
    0.0038,
    gold,
    goldcol,
    k=6,
    N=96,
)
glass = flat("Optics | Blue crystal", "91e8ff", 0.064)
vv = [lp] + [polar(a, 0, R - 0.01) for a in range(0, 360, 4)]
mesh("Optics • Lens", vv, [(0, i + 1, (i + 1) % 90 + 1) for i in range(90)], glass, goldcol)
for lo, hi in [(58, 110), (154, 186), (241, 278), (319, 356)]:
    path = []
    for i in range(10):
        path.append((*polar(mix(lo, hi, i / 9), 0.0185, R), 0.05 + sin(i * pi / 9) ** 0.5))
    tube("Bezel | highlight", path, 0.0036, cream, goldcol, 6, 1)
for lo, hi in [(107, 151), (285, 308)]:
    tube(
        "Glass | glint",
        [(*polar(mix(lo, hi, i / 19), 0.006, R - 0.041), 0.012 + sin(i * pi / 19)) for i in range(20)],
        0.0048,
        white,
        goldcol,
        6,
        1,
    )
# little graduated ticks in the outer quadrant of the frame
for a in range(195, 261, 9):
    tube(
        "Index",
        [polar(a, 0.001, R + 0.009), polar(a, 0.001, R + (0.038 if a % 2 else 0.028))],
        0.0043,
        gold,
        goldcol,
        6,
        1,
    )
tube(
    "Bridge | arch",
    [
        (0.004, -1.038, 0.718, 0.34),
        (0.074, -1.069, 0.731, 0.83),
        (0.142, -1.064, 0.756, 1.05),
        (*polar(190, 0), 1.47),
        (*polar(157, 0), 0.34),
    ],
    0.025,
    gold,
    goldcol,
    12,
    5,
    0.003,
    gink,
)
tube(
    "Bridge | return",
    [(0.029, -1.022, 0.721, 0.55), (0.041, -0.984, 0.681, 1), (0.067, -0.941, 0.627, 0.86)],
    0.014,
    gold,
    goldcol,
    10,
    4,
    0.002,
    gink,
)
bead("Bridge | button", (0.036, -1.049, 0.724), 0.036)
bead("Bridge | jade", (0.034, -1.08, 0.724), 0.019, mat=facets)
for i in range(2):
    blade = (
        [
            (0.262, 0.117, 0.24),
            (0.33, 0.148, 1),
            (0.402, 0.177, 1.15),
            (0.461, 0.218, 0.72),
            (0.493, 0.272, 0.02),
        ]
        if not i
        else [(0.291, 0.081, 0.23), (0.37, 0.099, 0.88), (0.407, 0.106, 0.92), (0.461, 0.13, 0.024)]
    )
    scale = 1 if not i else 0.74
    tube(
        "Temple | plume",
        [(*lens(x, z, 0.0), w * 0.014 * scale, w * 0.034 * scale) for x, z, w in blade],
        1,
        gold,
        goldcol,
        10,
        5,
        0.003,
        gink,
        normal=ln,
    )
    tube(
        "Temple | enamel",
        [(*lens(x, z, 0.015 * scale), w * scale) for x, z, w in blade[1:]],
        0.0053,
        dark,
        goldcol,
        6,
        4,
    )
star("Bezel | star", lens(0.301, 0.109, 0.025), 0.067, 0.088, gold, goldcol, u=lu, v=lv)
bead("Temple | seed", lens(0.301, 0.109, 0.046), 0.022, mat=facets)
tube(
    "Temple | support",
    [
        lens(0.307, 0.112, -0.014),
        (0.879, -0.741, 0.903),
        (0.994, -0.54, 0.894),
        (1.047, -0.279, 0.872),
        (1.058, -0.05, 0.837),
    ],
    0.010,
    gold,
    goldcol,
    8,
    4,
    0.002,
    gink,
)
anchor = polar(-46, 0, R + 0.014)
bead("Keeper", anchor, 0.023)
for j in range(10):
    q = anchor + V((-0.012 * sin(j * 0.3), 0.003 * j, -0.015 - 0.0294 * j))
    ring(
        "Chain | link " + str(j + 1),
        q,
        (0.012, 0, 0) if j % 2 == 0 else (0.006, 0.010, 0),
        (0, 0, 0.020),
        0.0046,
        gold,
        goldcol,
        k=6,
        N=12,
    )
bead("Chain | seed", q - Zup * 0.026, 0.016)
star("Chain | pole star", q - Zup * 0.086, 0.039, 0.062, gold, goldcol)
bead("Chain | turquoise", q - Zup * 0.087 - Y * 0.009, 0.014, mat=facets)
# Forehead cascade: graduated beads and a little compass star
amethyst = toon(
    "Gem | Amethyst",
    [
        (0, "40155a"),
        (0.37, "601286"),
        (0.48, "b122bb"),
        (0.62, "dc4cdf"),
        (0.72, "ee98f6"),
        (0.84, "ffcefb"),
        (0.9, "fff4ef"),
        (1, "ffeeee"),
    ],
    rim=("ce5aed", "ffbbc4"),
)
for j, (x, y, z, r) in enumerate(
    [
        (0.026, -1.074, 1.552, 0.083),
        (0.019, -1.077, 1.406, 0.059),
        (-0.006, -1.06, 1.288, 0.048),
        (-0.049, -1.045, 1.193, 0.035),
        (-0.111, -1.019, 1.133, 0.025),
    ]
):
    bead("Forelock | pearl " + str(j + 1), (x, y, z), r, jewelcol, amethyst, 0.004)
    ball(
        "Pearl | catchlight",
        (x - r * 0.33, y - r * 0.916, z + r * 0.34),
        (r * 0.174, r * 0.069, r * 0.109),
        white,
        jewelcol,
        12,
        8,
    )
    if j < 3:
        bead("Forelock | spacer", (x - 0.005, y, z - r - 0.008), 0.013, jewelcol, gold)
star("Forelock | north", (-0.184, -1.01, 1.092), 0.045, 0.06, gold, jewelcol, outline=0.0025)


# A crescent comb set in the hair
def moon(n, c, r, angle, u=X, v=Zup):
    u = V(u).normalized()
    v = V(v).normalized()
    a = cos(angle) * u + sin(angle) * v
    b = -sin(angle) * u + cos(angle) * v
    f = a.cross(b).normalized()
    vs = []
    for i in range(40):
        t = i / 39
        th = mix(1.094, TAU - 1.094, t)
        # inner circle passing through the horns
        dr = 0.466
        ri = sqrt(1 + dr * dr - 2 * dr * cos(1.094))
        q = acos((cos(1.094) - dr) / ri)
        ah = mix(q, TAU - q, t)
        p = V(c) + r * (a * cos(th) + b * sin(th))
        p2 = V(c) + r * (a * (dr + ri * cos(ah)) + b * (ri * sin(ah)))
        for s, h in [(0, 0), (0.4, 0.15), (1, 0), (0.45, -0.106)]:
            vs.append(p.lerp(p2, s) + f * r * h * sin(pi * t) ** 0.6)
    return mesh(n, vs, grid(40, 4), gold, jewelcol, sm=False, norm=True, out=0.003, om=gink)


comb = V((0.82, -1.083, 2.235))
moon("Hairpin | crescent", comb, 0.167, 0.862)
star("Hairpin | first light", comb + V((0.054, -0.02, 0.058)), 0.078, 0.115, gold, jewelcol, rot=0.14)
bead("Hairpin | drop", comb + V((0.052, -0.046, 0.059)), 0.033, jewelcol, facets)
star("Hairpin | satellite", comb + V((0.174, 0.023, 0.169)), 0.031, 0.046, gold, jewelcol, outline=0.002)
# --- 07 | neck, midnight observatory mantle, and enamel brooch ------------------
velvet = toon(
    "Cape | Twilight",
    [
        (0, "171227"),
        (0.32, "201637"),
        (0.478, "30214d"),
        (0.49, "423163"),
        (0.67, "494281"),
        (0.695, "625f99"),
        (0.91, "857fc1"),
        (1, "b2afe9"),
    ],
    rim=("443c72", "df9fe1"),
)
inner = toon(
    "Cape | Midnight",
    [(0, "17122d"), (0.46, "20163a"), (0.51, "27234a"), (0.8, "383763"), (1, "584477")],
    rim=("502275", "c45bf5"),
)
lapel = toon(
    "Cape | Wisteria",
    [
        (0, "503679"),
        (0.444, "6d538b"),
        (0.455, "a37ec0"),
        (0.72, "d8b5dd"),
        (0.75, "fff1ea"),
        (1, "fff8e9"),
    ],
    rim=("9946aa", "ffb6dc"),
)
topaz = toon(
    "Silk | Turquoise",
    [
        (0, "23144b"),
        (0.4, "293575"),
        (0.45, "354cab"),
        (0.61, "467ff3"),
        (0.74, "54ccde"),
        (0.95, "d1fff1"),
    ],
    rim=("6724cc", "ffd4ff"),
)


def lathe(n, rows, m, C, outline=0.009, sk=False, wave=0, om=ink):
    vs = []
    K = 64
    cc = []
    for z, w, d, y in rows:
        for j in range(K):
            a = TAU * j / K
            p = V((sin(a) * w, y - cos(a) * d, z + wave * (0.34 - abs(cos(a)) ** 5)))
            vs.append(p)
            if sk:
                c = lerpc("ffd7c4", "d5818d", smooth((p.z + 0.29) / 0.46))
                cc.append(c)
    fs = grid(len(rows), K) + [tuple(range(K - 1, -1, -1)), tuple(range(len(vs) - K, len(vs)))]
    return mesh(n, vs, fs, m, C, s=1, out=outline, om=om, cols=cc, norm=True)


lathe(
    "Neck | nape",
    [
        (-0.64, 0.735, 0.486, 0.01),
        (-0.45, 0.492, 0.371, 0.024),
        (-0.309, 0.329, 0.296, 0.014),
        (-0.126, 0.294, 0.289, 0.007),
        (0.15, 0.290, 0.295, 0.032),
        (0.412, 0.353, 0.368, 0.016),
        (0.503, 0.422, 0.389, -0.014),
    ],
    skin,
    bodycol,
    0.007,
    True,
    om=sink,
)
# shaped bust ending in a thin gold band
lathe(
    "Cape | fitted shoulders",
    [
        (-1.256, 1.30, 0.628, 0.039),
        (-1.227, 1.308, 0.633, 0.039),
        (-1.17, 1.3, 0.63, 0.039),
        (-0.94, 1.227, 0.59, 0.04),
        (-0.729, 1.084, 0.544, 0.039),
        (-0.578, 0.84, 0.478, 0.029),
        (-0.456, 0.473, 0.361, 0.031),
        (-0.412, 0.36, 0.32, 0.027),
    ],
    inner,
    bodycol,
)
lathe(
    "Cape | wrap",
    [
        (-1.011, 1.235, 0.61, 0.04),
        (-1.0, 1.266, 0.638, 0.04),
        (-0.959, 1.257, 0.63, 0.04),
        (-0.763, 1.156, 0.592, 0.043),
        (-0.62, 0.971, 0.531, 0.035),
        (-0.509, 0.669, 0.45, 0.028),
        (-0.426, 0.412, 0.366, 0.026),
        (-0.362, 0.348, 0.323, 0.013),
    ],
    velvet,
    bodycol,
    0.010,
    wave=0.116,
)
lathe(
    "Cape | high collar",
    [
        (-0.493, 0.526, 0.39, 0.016),
        (-0.422, 0.408, 0.364, 0.02),
        (-0.374, 0.362, 0.34, 0.012),
        (-0.189, 0.345, 0.324, 0.008),
        (-0.166, 0.351, 0.330, 0.009),
        (-0.156, 0.346, 0.322, 0.009),
        (-0.158, 0.304, 0.292, 0.009),
        (-0.324, 0.307, 0.29, 0.014),
    ],
    inner,
    bodycol,
    0.008,
    wave=0.045,
)


def braid(n, w, d, z, y, r, delta=0, m=gold):
    tube(
        n,
        [
            (w * sin(a), y - d * cos(a), z + delta * (0.34 - abs(cos(a)) ** 5))
            for a in (i * TAU / 96 for i in range(96))
        ],
        r,
        m,
        bodycol,
        8,
        1,
        out=0.002,
        om=gink,
        closed=True,
    )


braid("Collar | piping", 0.35, 0.329, -0.17, 0.009, 0.012, 0.045)
braid("Collar | seam", 0.352, 0.329, -0.219, 0.009, 0.004, 0.045)
braid("Collar | lower rim", 0.368, 0.341, -0.367, 0.012, 0.009, 0.051)
braid("Cape | border", 1.26, 0.634, -0.986, 0.04, 0.012, 0.116)
braid("Cape | fillet", 1.248, 0.63, -0.952, 0.04, 0.005, 0.116)
braid("Base | lower band", 1.303, 0.634, -1.22, 0.039, 0.014)
lathe(
    "Base | bevel",
    [
        (-1.284, 1.254, 0.603, 0.039),
        (-1.275, 1.298, 0.634, 0.039),
        (-1.246, 1.302, 0.638, 0.039),
        (-1.238, 1.271, 0.61, 0.039),
    ],
    velvet,
    bodycol,
    0.006,
)
for sg in [-1, 1]:
    # scarf lapels sweep out from the brooch and wrap around the shoulders
    vs = []
    routes = [[], [], []]
    a = [
        (0.016, -0.541, -0.795),
        (0.217, -0.509, -0.691),
        (0.492, -0.418, -0.540),
        (0.568, -0.206, -0.441),
        (0.401, 0.075, -0.318),
        (0.103, 0.32, -0.348),
    ]
    b = [
        (0.007, -0.432, -0.498),
        (0.130, -0.37, -0.412),
        (0.272, -0.284, -0.333),
        (0.365, -0.17, -0.263),
        (0.363, 0.07, -0.23),
        (0.08, 0.311, -0.23),
    ]
    L = spline(a, 5)
    R = spline(b, 5)
    for left, right in zip(L, R):
        for j in range(7):
            t = j / 6
            pt = V(left).lerp(V(right), t)
            pt.y -= 0.044 * sin(t * pi)
            pt.x *= sg
            vs.append(pt)
            if j in (0, 1, 6):
                routes[{0: 0, 1: 1, 6: 2}[j]].append(pt)
    fs = grid(len(L), 7, False)
    if sg < 0:
        fs = [f[::-1] for f in fs]
    o = mesh("Cape | ivory folded lapel", vs, fs, lapel, bodycol, s=1)
    sh = o.modifiers.new("Fold depth", "SOLIDIFY")
    sh.thickness = 0.013
    for j, route in enumerate(routes):
        tube("Lapel | embroidery", route, 0.004 if j == 1 else 0.009, gold, bodycol, 8, 1, 0.0018, gink)
    for j in range(2):
        path = [
            (sg * x, y, z - 0.084 * j)
            for x, y, z in [
                (0.077, -0.541, -0.618),
                (0.269, -0.56, -0.731),
                (0.449, -0.54, -0.749),
                (0.624, -0.474, -0.702),
                (0.812, -0.358, -0.583),
            ]
        ]
        tube("Cape | aiguillette", path, 0.006 if j else 0.011, gold, bodycol, 8, 5, 0.0017, gink)
    star("Cape | shoulder clasp", (0.822 * sg, -0.377, -0.622), 0.064, 0.084, gold, bodycol)
    for x, y, z, r in [
        (0.363, -0.61, -0.928, 0.018),
        (0.436, -0.58, -0.885, 0.032),
        (0.510, -0.58, -0.919, 0.014),
    ]:
        star("Cape | embroidery", (sg * x, y, z), r, r * 1.4, gold, bodycol, outline=0.0018)
brooch = V((0, -0.554, -0.615))
star("Brooch | rays", brooch, 0.178, 0.23, gold, bodycol, r=0.41)
star("Brooch | compass", brooch - Y * 0.022, 0.142, 0.161, gold, bodycol, rot=pi / 4, r=0.38)
star("Brooch | inlay", brooch - Y * 0.037, 0.097, 0.144, inner, bodycol, r=0.54)
crystal("Brooch | star sapphire", brooch - Y * 0.049, 0.067, 0.112, facets, bodycol)
star(
    "Brooch | fire", brooch - Y * 0.097 + V((-0.022, 0, 0.028)), 0.017, 0.028, white, bodycol, outline=0
)
bead("Brooch | dangle", brooch - Zup * 0.239 - Y * 0.033, 0.024, bodycol)
crystal("Brooch | drop", brooch - Zup * 0.321 - Y * 0.055, 0.039, 0.063, facets, bodycol)
# A few free wisps. A finer line weight breaks up the outside contour.
wave(
    "Wisp | Mercury",
    [
        (-0.41, -0.696, 2.54, 0.01, 0.01),
        (-0.192, -0.896, 2.605, 0.025, 0.021),
        (0.23, -0.948, 2.552, 0.031, 0.023),
        (0.663, -0.943, 2.267, 0.024, 0.02),
        (0.812, -0.958, 1.978, 0.012, 0.01),
        (0.818, -0.94, 1.866, 0.0006, 0.0006),
    ],
    bangs,
    1,
    outline=0.004,
)
wave(
    "Wisp | return",
    [
        (-1.081, -0.55, 1.433, 0.012, 0.01),
        (-1.016, -0.675, 0.993, 0.045, 0.039),
        (-1.047, -0.795, 0.62, 0.043, 0.042),
        (-1.172, -0.751, 0.336, 0.025, 0.021),
        (-1.161, -0.728, 0.152, 0.011, 0.011),
        (-1.071, -0.703, 0.066, 0.001, 0.001),
    ],
    side,
    4,
    outline=0.005,
)
wave(
    "Wisp | Solstice",
    [
        (0.992, -0.659, 1.179, 0.009, 0.009),
        (1.053, -0.737, 0.758, 0.043, 0.034),
        (1.015, -0.789, 0.352, 0.031, 0.028),
        (0.831, -0.917, -0.021, 0.017, 0.016),
        (0.817, -0.937, -0.23, 0.001, 0.001),
    ],
    side,
    1,
    outline=0.005,
)
wave(
    "Wisp | Echo",
    [
        (1.23, -0.168, 1.621, 0.007, 0.007),
        (1.52, -0.246, 1.058, 0.064, 0.045),
        (1.921, -0.181, 0.977, 0.038, 0.037),
        (2.106, -0.081, 1.109, 0.021, 0.016),
        (2.14, -0.014, 1.286, 0.003, 0.003),
    ],
    side,
    1,
    outline=0.005,
)
wave(
    "Wisp | Dusk",
    [
        (-1.29, -0.157, 1.238, 0.005, 0.005),
        (-1.526, -0.342, 0.887, 0.039, 0.034),
        (-1.917, -0.331, 0.647, 0.031, 0.025),
        (-2.123, -0.284, 0.438, 0.027, 0.023),
        (-2.143, -0.208, 0.224, 0.016, 0.014),
        (-2.077, -0.274, 0.111, 0.002, 0.001),
    ],
    side,
    3,
    outline=0.005,
)


# --- 08 | camera and night sky ---------------------------------------------------
def camera(n, scene, angle=20.0, size=5.04, z=0.87, h=0.054):
    d = bpy.data.cameras.new(n)
    o = bpy.data.objects.new(n, d)
    (stage if scene == sc else scene.collection).objects.link(o)
    d.type = "ORTHO"
    d.ortho_scale = size
    d.passepartout_alpha = 1.0
    scene.camera = o
    focus = V((0, 0, z))
    o.location = focus + 9.5 * V((sin(radians(angle)), -cos(radians(angle)), h))
    o.rotation_euler = (focus - o.location).to_track_quat("-Z", "Y").to_euler()
    return o


cam = camera("Portrait | 20°", sc)


def night_sky(world):
    # Analytic star field in linear RGB, stored inside the blend.
    K = 2048
    x = np.linspace(-0.5, 0.5, K, dtype=np.float32).reshape(1, K)
    y = x.T
    bg = np.empty((K, K, 4), dtype=np.float32)
    bg[:, :, :] = color("1a173a")

    def layer(c, k):
        a = np.array(color(c), np.float32)
        k = np.minimum(1, k)
        for j in range(3):
            bg[:, :, j] += (a[j] - bg[:, :, j]) * k

    layer("635996", 0.86 * np.exp(-(((x - 0.04) / 0.51) ** 2) - ((y - 0.16) / 0.37) ** 2))
    layer("34477c", 0.8 * np.exp(-(((x + 0.398) / 0.42) ** 2) - ((y - 0.29) / 0.31) ** 2))
    layer("9c629b", 0.59 * np.exp(-(((x + 0.4) / 0.245) ** 2) - ((y + 0.248) / 0.31) ** 2))
    layer("603f83", 0.67 * np.exp(-(((x - 0.44) / 0.26) ** 2) - ((y + 0.16) / 0.267) ** 2))
    radius = np.sqrt(x**2 + (y - 0.052) ** 2)
    for r, w, amount in [(0.438, 0.00042, 0.38), (0.431, 0.00031, 0.18), (0.45, 0.00048, 0.31)]:
        a = np.exp(-(((radius - r) / w) ** 2)) * amount
        if r == 0.45:
            a *= np.clip((np.cos(120 * np.arctan2(y - 0.052, x)) - 0.89) * 16, 0, 1)
        layer("ffd9ad", a)
    rand = random.Random(208)

    # Draw smooth points of light, sparse larger four-ray stars
    def light(x, y, r, v, large=False):
        n = int(4 * r + 3)
        cx = int((x + 0.5) * K)
        cy = int((y + 0.5) * K)
        u = max(cx - n, 0)
        l = max(cy - n, 0)
        a = min(cx + n + 1, K)
        b = min(cy + n + 1, K)
        Y, X = np.ogrid[l:b, u:a]
        X = np.abs((X - cx) / r)
        Y = np.abs((Y - cy) / r)
        R = X * X + Y * Y
        intens = np.exp(-R * 1.8) + np.exp(-R * 0.3) * 0.071
        if large:
            intens = np.maximum(
                np.minimum(1, (1.12 - X**0.56 - (Y * 0.76) ** 0.56) * 8), 0.089 * np.exp(-R * 0.6)
            )
        bg[l:b, u:a, :3] += np.expand_dims(np.maximum(intens, 0) * v, -1) * np.array(
            (1, 0.79, 0.54) if large else (0.76, 0.83, 1), np.float32
        )

    for i in range(510):
        light(
            rand.uniform(-0.50, 0.50),
            rand.uniform(-0.50, 0.5),
            rand.uniform(0.61, 2.59),
            rand.uniform(0.09, 0.67),
        )
    for x1, y1, r1 in [
        (-0.42, 0.248, 13),
        (-0.393, 0.228, 5),
        (0.396, 0.328, 10),
        (0.371, 0.355, 4),
        (0.445, 0.275, 5),
        (-0.372, -0.326, 8),
        (0.385, -0.368, 14),
        (0.413, -0.339, 4),
        (-0.07, 0.446, 6),
        (-0.452, -0.242, 4.5),
        (0.299, 0.41, 4),
    ]:
        light(x1, y1, r1, 0.96, True)
    # Encode as sRGB for the in-memory packed PNG.
    pic = bpy.data.images.new(
        "Lyra • planetarium | packed", width=K, height=K, alpha=False, float_buffer=False
    )
    pic.colorspace_settings.name = "sRGB"
    bg = np.clip(bg, 0, 1)
    bg = np.where(bg <= 0.0031308, bg * 12.92, 1.055 * bg ** (1 / 2.4) - 0.055)
    pic.pixels.foreach_set(bg.astype(np.float32).ravel())
    pic.update()
    pic.pack()
    world.use_nodes = True
    nd = Nodes(world)
    nd.nodes.clear()
    c = nd.node("TexCoord", -720, 0)
    im = nd.node("TexImage", -445, 0, "Star atlas  |  星空")
    im.image = pic
    nd.put(im, 0, c.outputs["Window"])
    b = nd.node("Background", -59, 0)
    nd.put(b, 0, im.outputs[0])
    nd.put(nd.node("OutputWorld", 200), 0, b.outputs[0])
    world.cycles.sampling_method = "NONE"


night_sky(sc.world)
# Camera-only orbit. Subject stays editable, with no keys on the portrait rig.
orbit = empty("Orbit  |  相机环绕", stage)
cam.parent = orbit
sc.frame_start = 1
sc.frame_end = 180
for f, a in [(1, 0), (181, -360)]:
    orbit.rotation_euler.z = radians(a)
    orbit.keyframe_insert(data_path="rotation_euler", index=2, frame=f)
for curve in orbit.animation_data.action.fcurves:
    for k in curve.keyframe_points:
        k.interpolation = "LINEAR"
for f, n in [(1, "Portrait"), (11, "Front"), (56, "Right"), (101, "Back"), (146, "Left")]:
    sc.timeline_markers.new(n, frame=f)
sc.frame_set(1)
sc.render.use_persistent_data = True
sc.cycles.preview_samples = 8
sc.cycles.use_preview_denoising = False
sc.render.dither_intensity = 0.55
sc.render.resolution_x = sc.render.resolution_y = 2048
sc.cycles.samples = 16


# --- 09 | detached, colour-coded polygon study -------------------------------
def study_scene():
    st = bpy.data.scenes.new("02   |   Topology • 彩色布线")
    st.render.engine = "CYCLES"
    st.cycles.samples = 10
    st.cycles.use_denoising = False
    st.cycles.use_adaptive_sampling = False
    st.view_settings.view_transform = "Standard"
    st.view_settings.look = "None"
    st.render.resolution_x = st.render.resolution_y = 1600
    st.render.resolution_percentage = 100
    st.render.filepath = "//Lyra_loops.png"
    st.world = bpy.data.worlds.new("Topology | slate")
    st.world.color = color("292d43")[:3]
    camera("Topology | 28°", st, 28, 2.944, 1.253, 0.062)

    def shade(label, h):
        return toon(
            "Study | " + label,
            [
                (0, lerpc(h, "100920", 0.8)),
                (0.31, lerpc(h, "1f104d", 0.61)),
                (0.65, lerpc(h, "131026", 0.25)),
                (0.95, h),
                (1, lerpc(h, "ffffff", 0.075)),
            ],
        )

    palettes = [
        ("Cheeks", "5ddbd2"),
        ("Skull", "ee9249"),
        ("Jaw", "ec59bc"),
        ("Forehead", "ee5963"),
        ("Nose", "c156db"),
        ("Orbital", "99e763"),
        ("Lips", "ffa358"),
        ("Mouth", "7a3487"),
        ("Ear", "9d77f2"),
        ("Cornea", "53adf2"),
        ("Lashes", "ffe676"),
        ("Iris", "9db0bd"),
        ("Tongue", "e7acff"),
        ("Highlights", "f04770"),
    ]
    palette = [shade(t, c) for t, c in palettes]
    wire = flat("Study | ink", "292043")
    parts = [collection for collection in (headcol, eyescol, linecol)]

    def addwire(o, w):
        o.show_wire = True
        o.show_all_edges = True
        m = o.modifiers.new("Construction cage | Render", "WIREFRAME")
        m.thickness = w
        m.use_even_offset = False
        m.offset = 1
        m.use_replace = False
        m.use_boundary = True
        m.show_viewport = False
        m.material_offset = len(o.data.materials) - 1

    for num, C in enumerate(parts):
        c = bpy.data.collections.new("Study • " + ["01 Surface", "02 Cornea", "03 Lines"][num])
        st.collection.children.link(c)
        for src in C.objects:
            if src.type != "MESH":
                continue
            name = src.name
            if num == 1 and not name.startswith(("Sclera", "Iris", "Catchlight")):
                continue
            if num == 2 and not name.startswith(
                (
                    "Brow |",
                    "Lash | fan",
                    "Lash | wing",
                    "Lash | lower",
                    "Lash | inner",
                    "Lash | triangle",
                    "Eyelid | triangle",
                    "Eyelid | fold",
                )
            ):
                continue
            me = src.data.copy()
            o = bpy.data.objects.new("Cage | " + name, me)
            c.objects.link(o)
            if me.shape_keys:
                o.shape_key_clear()
            for poly in me.polygons:
                poly.use_smooth = False
            me.materials.clear()
            if src == head:
                for m in palette[:8]:
                    me.materials.append(m)
                for face_id, poly in enumerate(me.polygons):
                    poly.material_index = zones[face_id] - 1
                for g in src.vertex_groups:
                    ng = o.vertex_groups.new(name=g.name)
                    ids = [
                        v.index for v in src.data.vertices if any(m.group == g.index for m in v.groups)
                    ]
                    if ids:
                        ng.add(ids, 1, "REPLACE")
            else:
                index = 8 if num == 0 else 9 if num == 1 else 10
                if name.startswith(("Tongue", "Teeth")):
                    index = 12
                if name.startswith("Iris"):
                    index = 11
                if name.startswith("Catchlight"):
                    index = 13
                me.materials.append(palette[index])
            me.materials.append(wire)
            if num == 0:
                addwire(o, 0.0026 if src == head else 0.0018)
            if num == 1 and not name.startswith("Catchlight"):
                addwire(o, 0.00134)
    # Frame 2 shows the actual triangle fan at full scale, without the monocle.
    st.frame_start = 1
    st.frame_end = 2
    full = st.camera
    detail = camera("Eye | radial fan", st, 0, 1.012, 0.931, 0.0)
    detail.location.x = 0.518
    st.timeline_markers.new("Head | 彩色分区", frame=1).camera = full
    st.timeline_markers.new("Iris | 三角扇特写", frame=2).camera = detail
    st.camera = full
    st.frame_set(1)
    st["Notes"] = (
        "Separate reference copy of the unsubdivided head cage. Switch to the LYRA scene to edit the portrait."
    )
    return st


st = study_scene()


# --- 09b | Read the actual skin edges, including the four marked edges, in
# a separate close-up. The face mesh and all its shape keys are shared with 01.
def cheek_scene():
    s = bpy.data.scenes.new("03   |   Cheek • 眼下三角布线")
    s.render.engine = "CYCLES"
    s.render.resolution_x = 1536
    s.render.resolution_y = 1200
    s.render.resolution_percentage = 100
    s.cycles.samples = 12
    s.cycles.use_denoising = False
    s.cycles.use_adaptive_sampling = False
    s.render.filepath = "//Cheek.png"
    s.world = st.world
    s.view_settings.view_transform = "Standard"
    s.view_settings.look = "None"
    s.frame_start = 1
    s.frame_end = 2

    def clay(name, lo, mid, hi):
        return toon("Cheek | " + name, [(0, lo), (0.54, mid), (0.98, hi)], d=(-0.33, -0.76, 0.56))

    claymat = clay("Clay", "86777e", "bfb2a9", "e0d7ca")
    eyeclay = clay("White", "8c6665", "d9c5b7", "fff3db")
    copper = clay("Lash", "6d301f", "bc6641", "efa85c")
    pencil = flat("Cheek | Ink", "3e2d31")
    lime = flat("Cheek | Actual edge path", "b2ff5d")
    amber = material("Cheek | Amber", "e28051")
    nd = Nodes(amber)
    uv = nd.node("UVMap", -620)
    uv.uv_map = "Fan UV"
    dist = nd.node("VectorMath", -350)
    dist.operation = "DISTANCE"
    nd.put(dist, 0, uv.outputs[0])
    nd.put(dist, 1, (0.5, 0.5, 0))
    nd.emit(
        nd.ramp(
            dist.outputs["Value"],
            [
                (0, "581b18"),
                (0.071, "642218"),
                (0.078, "ffbd6f"),
                (0.195, "f4ac5c"),
                (0.211, "df7945"),
                (0.429, "f09257"),
                (0.446, "aa5432"),
                (0.48, "693634"),
            ],
            -60,
            0,
        ),
        260,
    )

    def inspection_modifier(obj, label, mat, radius, mark=False):
        tree = bpy.data.node_groups.new(label, "GeometryNodeTree")
        tree.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
        tree.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
        if mark:
            sock = tree.interface.new_socket(
                name="Highlight • 绿线", in_out="INPUT", socket_type="NodeSocketBool"
            )
            sock.default_value = True

        def nd(typ, x, y):
            a = tree.nodes.new(typ)
            a.location = (x, y)
            return a

        link = tree.links.new
        inp = nd("NodeGroupInput", -1050, 220)
        out = nd("NodeGroupOutput", 625, 210)
        join = nd("GeometryNodeJoinGeometry", 390, 210)
        link(join.outputs[0], out.inputs[0])
        surface = nd("GeometryNodeSetMaterial", -8, 480)
        surface.inputs["Material"].default_value = mat
        link(inp.outputs["Geometry"], surface.inputs["Geometry"])
        link(surface.outputs[0], join.inputs["Geometry"])

        def strokes(level, thickness, inkmat, sel=None):
            edges = nd("GeometryNodeMeshToCurve", -500, level)
            link(inp.outputs["Geometry"], edges.inputs["Mesh"])
            if sel is not None:
                link(sel, edges.inputs["Selection"])
            profile = nd("GeometryNodeCurvePrimitiveCircle", -500, level - 152)
            profile.mode = "RADIUS"
            profile.inputs["Resolution"].default_value = 8
            profile.inputs["Radius"].default_value = thickness
            wire = nd("GeometryNodeCurveToMesh", -267, level)
            link(edges.outputs[0], wire.inputs["Curve"])
            link(profile.outputs[0], wire.inputs["Profile Curve"])
            wire.inputs["Fill Caps"].default_value = True
            colorize = nd("GeometryNodeSetMaterial", -8, level)
            colorize.inputs["Material"].default_value = inkmat
            link(wire.outputs[0], colorize.inputs["Geometry"])
            link(colorize.outputs[0], join.inputs[0])

        if radius:
            strokes(180, radius, pencil)
        if mark:
            path = nd("GeometryNodeInputNamedAttribute", -1050, -195)
            path.data_type = "BOOLEAN"
            path.inputs["Name"].default_value = "Cheek flow"
            gate = nd("FunctionNodeBooleanMath", -778, -194)
            gate.operation = "AND"
            link(inp.outputs["Highlight • 绿线"], gate.inputs[0])
            link(path.outputs["Attribute"], gate.inputs[1])
            strokes(-231, 0.00352, lime, gate.outputs[0])
        md = obj.modifiers.new(label, "NODES")
        md.node_group = tree
        md.show_in_editmode = False
        return md

    def exhibit(src, mat, radius, tag):
        ob = src.copy()
        ob.name = "View | " + src.name
        ob.modifiers.clear()
        ob.parent = None
        ob.matrix_parent_inverse = Matrix.Identity(4)
        s.collection.objects.link(ob)
        inspection_modifier(ob, "Wire | " + tag, mat, radius, src == head)
        return ob

    proxy = exhibit(head, claymat, 0.00086, "Cheek")
    for o in eyescol.objects:
        if o.name.startswith("Iris."):
            exhibit(o, amber, 0.00058, "Iris")
        if o.name.startswith("Sclera"):
            exhibit(o, eyeclay, 0.00052, "Sclera")
        if o.name.startswith("Catchlight"):
            exhibit(o, copper, 0.00046, "Glint")
    for o in linecol.objects:
        if o.name.startswith(("Lash | fan", "Lash | wing.", "Lash | inner")):
            exhibit(o, copper, 0.00024, "Lash")
    for side, sgn, idx in [("L", 1, 1), ("R", -1, 2)]:
        ang = sgn * 22
        cam2 = camera("Cheek " + side, s, ang, 1.045, 0.725, 0)
        cam2.location += V((sgn * 0.735, -0.674, 0))
        s.timeline_markers.new("Lower lid | " + side, frame=idx).camera = cam2
    s.frame_set(1)
    s.view_layers[0].objects.active = proxy
    s["Usage"] = (
        "The face here shares its mesh with scene 01. Toggle Highlight in the Wire | Cheek modifier to hide or show the guide."
    )
    return s


closeup = cheek_scene()
# Initial edit-mode selection is limited to the eight guide edges.
for p in head.data.polygons:
    p.select = False
for vertex in head.data.vertices:
    vertex.select = False
for edge in head.data.edges:
    edge.select = tuple(sorted(edge.vertices)) in flow_edges
    if edge.select:
        for k in edge.vertices:
            head.data.vertices[k].select = True
head.data.update()

sc.name = "01   |   LYRA • 星涟 v3"


# --- 10 | local pivots, artist controls and a clean starting view ---------------
def mount(n, c, origin, children):
    group = empty(n, c)
    group.parent = pivot
    group.location = V(origin) - pivot.location
    group.empty_display_size = 0.066
    for child in children:
        child.parent = group
        child.matrix_parent_inverse = Matrix.Translation(-V(origin))
    return group


mount("Monocle | move assembly", goldcol, lp, list(goldcol.objects))
mount(
    "Hairpin | move assembly",
    jewelcol,
    comb,
    [o for o in jewelcol.objects if o.name.startswith("Hairpin")],
)
mount(
    "Forelock | move beads",
    jewelcol,
    (0.021, -1.06, 1.5),
    [o for o in jewelcol.objects if o.parent == pivot],
)
# Center the origins of accessory meshes. Keep primitive coordinates stable for shape keys.
for o in list(sc.objects):
    if o.type != "MESH" or o.data.shape_keys:
        continue
    center = sum((v.co for v in o.data.vertices), V()) / len(o.data.vertices)
    o.data.transform(Matrix.Translation(-center))
    o.location += center
    for ch in o.children:
        ch.location -= center
# The default material preview uses the object's true colours. F12 uses Cycles.
sc.frame_set(1)
head.active_shape_key_index = 1
bpy.context.window.scene = sc
bpy.context.view_layer.update()
bpy.context.view_layer.objects.active = head
head.select_set(True)
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        space = area.spaces.active
        space.overlay.show_overlays = False
        space.shading.light = "STUDIO"
        space.shading.color_type = "MATERIAL"
        space.shading.show_backface_culling = True
        space.shading.show_cavity = True
        space.shading.cavity_type = "WORLD"
        space.shading.type = "MATERIAL"
        space.shading.use_scene_world = True
        space.shading.use_scene_lights = True
        space.region_3d.view_distance = 5.05
        space.region_3d.view_location = V((0, 0, 0.87))
        space.region_3d.view_rotation = cam.rotation_euler.to_quaternion()
        space.region_3d.view_perspective = "CAMERA"
        space.region_3d.view_camera_zoom = 9
        space.camera = cam
        space.show_region_ui = False
        space.show_gizmo = False
    if area.type == "PROPERTIES":
        area.spaces.active.context = "DATA"

bpy.context.window.scene = closeup
closeup.frame_set(1)
closeup.tool_settings.mesh_select_mode = (False, True, False)
sc.tool_settings.mesh_select_mode = (False, True, False)
proxy = closeup.objects["View | " + head.name]
proxy.select_set(True)
bpy.context.view_layer.objects.active = proxy
bpy.context.view_layer.update()
for area in bpy.context.screen.areas:
    if area.type == "VIEW_3D":
        space = area.spaces.active
        space.camera = closeup.camera
        space.region_3d.view_distance = 1.17
        space.region_3d.view_location = V((0.735, -0.674, 0.725))
        space.region_3d.view_rotation = closeup.camera.rotation_euler.to_quaternion()
        space.region_3d.view_perspective = "CAMERA"
        space.region_3d.view_camera_zoom = 8
        space.shading.show_backface_culling = False
    elif area.type == "PROPERTIES":
        area.spaces.active.context = "MODIFIER"
notes = """星涟   /   LYRA   v3          BLENDER    4.3.2
───────────────────────────────────────────────
03   |   Cheek  眼下三角布线
当前场景打开时直接展示角色左眼。时间轴第 2 帧切到右眼。
首次打开等材质编译完成，也可以按 F12 查看渲染。
从下眼睑外半段到颧部，每侧 46 个三角面。绿色的四条边共用五个顶点。
选中 View | Face，在修改器 Wire | Cheek 中可切换 Highlight • 绿线。
开启叠加层（右上角双圆按钮）。
按 Tab 进入编辑模式，按 2 切至边选择。首次进入应选中两侧绿线对应的边。
重新定位时可用顶点组 Cheek flow.L / .R 或 Cheek triangles.L / .R。
Cheek flow 是边属性，Cheek triangles 是面属性。
此处与场景 01 共用面部网格和形态键。修改数据会影响成品。
线框来自几何节点，仅供查看。保留此修改器，勿应用到原网格。

01   |   LYRA  上色成品
切换场景至 01。第 1 帧为封面，第 11 帧正面，第 101 帧背面。
选 Face | Expression controls，打开数据属性的形态键。
Blink.R 控制右眼，Blink.L 控制左眼，Smile.open 控制张嘴。范围 0 至 1。
04 集合为头发。05 单片镜和 06 发饰可分别隐藏。
在渲染属性的胶片设置中勾选透明可渲染无背景头像。

02   |   Topology  彩色布线
第 1 帧看全脸，第 2 帧看眼部。此场景使用独立网格，仅作展示。
此工程为头像胸像，含表情形态键，没有全身与骨骼绑定。
"""
bpy.data.texts.new("START_HERE   |   使用说明").write(notes)
if __name__ == "__main__":
    dst = D / "Lyra_v3.blend"
    if dst.exists():
        i = 1
        while (D / ("Lyra_v3_rebuild%02d.blend" % i)).exists():
            i += 1
        dst = D / ("Lyra_v3_rebuild%02d.blend" % i)
    bpy.ops.wm.save_as_mainfile(filepath=str(dst), compress=True)
