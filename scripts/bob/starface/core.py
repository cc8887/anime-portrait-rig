"""坐标换算、控制笼、同索引桥接、椭圆截面扫掠与工作相机。单位为本例局部坐标。"""

import bpy, bmesh, math
from math import sin, cos, pi, radians, hypot
from mathutils import Matrix
import numpy as np

if not bpy.app.background:
    raise RuntimeError("在新的 Blender 后台进程里运行 build.py")
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
S.name = "01   |   栗棕短发   •   Portrait"
bpy.context.preferences.filepaths.save_version = 0
U = 0.01


def xyz(p):
    return p[0] * U, p[1] * U, (140 - p[2]) * U


def mix(a, b, f):
    return a * (1 - f) + b * f


def clip(x):
    return max(0, min(x, 1))


def ease(x):
    x = clip(x)
    return x * x * (3 - 2 * x)


def interp(pts, t):
    if t <= pts[0][0]:
        return np.array(pts[0][1:], float)
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        if t <= b[0]:
            return mix(np.array(a[1:]), np.array(b[1:]), (t - a[0]) / (b[0] - a[0]))
    return np.array(pts[-1][1:], float)


def spline(pts, N=4):
    pts = np.array(pts, float)
    out = []
    for i in range(len(pts) - 1):
        a, b, c, d = pts[max(0, i - 1)], pts[i], pts[i + 1], pts[min(i + 2, len(pts) - 1)]
        for t in np.arange(N) / N:
            out.append(
                b
                + 0.5 * t * ((c - a) + t * ((2 * a - 5 * b + 4 * c - d) + t * (-a + 3 * b - 3 * c + d)))
            )
    return np.array(out + [pts[-1]])


# Orthographic calibration. Projected depth is measured from the crown plane.
CAM = (19, 4, 0.610, 140, 73.5)


def axes(cam=CAM):
    a, b = map(radians, cam[:2])
    return np.array(
        [
            (cos(a), sin(a), 0),
            (sin(a) * sin(b), -cos(a) * sin(b), cos(b)),
            (-sin(a) * cos(b), cos(a) * cos(b), sin(b)),
        ]
    )


def project(p, cam=CAM):
    return axes(cam) @ np.array(p) * cam[2] + [cam[3], cam[4], 0]


def inv(u, v, d, cam=CAM):
    return axes(cam).T @ np.array((u - cam[3], v - cam[4], d)) / cam[2]


def rgb(st):
    r = [int(st[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple((v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4) for v in r) + (1.0,)


def group(name, scene=S):
    c = bpy.data.collections.new(name)
    scene.collection.children.link(c)
    return c


head = group("01  /  头部  ·  Head & ears")
eyes = group("02  /  眼球  ·  Eyes")
line = group("03  /  睫毛、眉与五官  ·  Ink")
inside = group("04  /  口腔  ·  Palate")
camgroup = group("09  /  机位  ·  Cameras")
mats = {}


def circmesh(n):
    return [(cos(i * 2 * pi / n), sin(i * 2 * pi / n)) for i in range(n)]


class Mesh:
    def __init__(self, name, region="temple"):
        self.name = name
        self.V = []
        self.F = []
        self.R = []
        self.default = region
        self.colors = []
        self.lookup = {}
        self.keys = {}
        self.weights = []

    def pt(self, p, col=None, w=None, weld=False):
        if weld:
            k = tuple(round(float(v), 5) for v in p)
            if k in self.lookup:
                return self.lookup[k]
            self.lookup[k] = len(self.V)
        self.V.append(tuple(float(v) for v in p))
        self.colors.append(col)
        self.weights.append(w)
        return len(self.V) - 1

    def face(self, p, r=None):
        ids = tuple(dict.fromkeys(p))
        if len(ids) > 2:
            self.F.append(ids)
            self.R.append(r or self.default)

    def bridge(self, a, b, r=None, cyclic=True):
        assert len(a) == len(b)
        for j in range(len(a) if cyclic else len(a) - 1):
            k = (j + 1) % len(a)
            self.face([a[j], a[k], b[k], b[j]], r)

    def obj(self, collection, material=None, outline=None, thick=0.6, sub=0, smooth=True, fix=True):
        me = bpy.data.meshes.new(self.name)
        me.from_pydata([xyz(p) for p in self.V], [], self.F)
        me.update()
        ob = bpy.data.objects.new(self.name, me)
        collection.objects.link(ob)
        painted = any(c is not None for c in self.colors)
        if not material:
            raise ValueError("需要明确指定材质")
        if isinstance(material, dict):
            slots = {}
            for i, r in enumerate(self.R):
                ma = material.get(r, material.get("*"))
                if ma.name not in slots:
                    slots[ma.name] = len(me.materials)
                    me.materials.append(ma)
                me.polygons[i].material_index = slots[ma.name]
        else:
            me.materials.append(material)
        if fix:
            bm = bmesh.new()
            bm.from_mesh(me)
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
            bm.to_mesh(me)
            bm.free()
        for p in me.polygons:
            p.use_smooth = smooth
        if painted:
            att = me.color_attributes.new(name="Rose", type="FLOAT_COLOR", domain="POINT")
            vals = np.array([v if v is not None else (1, 1, 1, 1) for v in self.colors], np.float32)
            att.data.foreach_set("color", vals.ravel())
        if self.keys:
            ob.shape_key_add(name="Basis")
            for tag, vs in self.keys.items():
                k = ob.shape_key_add(name=tag)
                k.data.foreach_set("co", np.array([xyz(p) for p in vs], np.float32).ravel())
        if sub:
            m = ob.modifiers.new("柔化  •  Catmull-Clark", "SUBSURF")
            m.levels = sub
            m.render_levels = sub
            m.show_only_control_edges = True
        if outline:
            me.materials.append(outline)
            m = ob.modifiers.new("描边  •  Inverted hull", "SOLIDIFY")
            m.thickness = -thick * U
            m.offset = -1
            m.use_flip_normals = True
            m.use_rim = False
            m.material_offset = 100
        return ob


def rect(x0, x1, y0, y1):
    return (
        [(i, y0) for i in range(x0, x1)]
        + [(x1, j) for j in range(y0, y1)]
        + [(i, y1) for i in range(x1, x0, -1)]
        + [(x0, j) for j in range(y1, y0, -1)]
    )


# Swept ellipse. Points are u, v, depth, half width, [half thickness, tilt].
def stroke(name, pts, region="lash", mapper=None, N=4, sides=10, col=None, twist=0):
    M = Mesh(name, region)
    curve = spline(pts, N)
    prev = None
    if not mapper:
        mapper = lambda u, v, d: (u, d, v)
    for i, p in enumerate(curve):
        u, v, d = p[:3]
        r = max(0.013, p[3])
        ry = max(0.014, p[4]) if len(p) >= 5 else r
        dx, dy = curve[min(len(curve) - 1, i + 1), :2] - curve[max(0, i - 1), :2]
        L = max(1.0e-6, hypot(dx, dy))
        a = np.array([-dy / L, dx / L])
        ang = twist if len(p) < 6 else p[5]
        row = []
        for c, s in circmesh(sides):
            f = c * r * cos(ang) - s * ry * sin(ang)
            dep = s * ry * cos(ang) + c * r * sin(ang)
            row.append(
                M.pt(
                    mapper(u + f * a[0], v + f * a[1], d + dep),
                    None if col is None else col(i / (len(curve) - 1), c, s),
                )
            )
        if prev:
            M.bridge(prev, row)
        else:
            M.face(row[::-1])
        prev = row
    M.face(row)
    return M


def oval(name, x, y, h, a, b, c, r="light", sides=24, rings=12, mapper=None):
    M = Mesh(name, r)
    prev = None
    for j in range(rings + 1):
        p = (j / rings - 0.5) * pi
        row = []
        for co, si in circmesh(sides):
            v = (x + a * cos(p) * co, y + b * cos(p) * si, h + c * sin(p))
            row.append(M.pt(mapper(*v) if mapper else v, weld=True))
        if prev:
            M.bridge(prev, row)
        prev = row
    return M


def prism(name, x, y, h, a, b, c, r, roundness=0.03, n=4):
    M = Mesh(name, r)
    prev = None
    for step in [-1, 1]:
        row = []
        for C, D in circmesh(n):
            row.append(
                M.pt(
                    (
                        x + a * math.copysign(abs(C) ** roundness, C),
                        y + b * step,
                        h + c * math.copysign(abs(D) ** roundness, D),
                    )
                )
            )
        if prev:
            M.bridge(prev, row)
            M.face(row)
        else:
            M.face(row[::-1])
        prev = row
    return M


def camera(name, cam=CAM, size=320):
    D = bpy.data.cameras.new(name)
    D.type = "ORTHO"
    D.ortho_scale = size * U / cam[2]
    D.clip_start = 0.02
    D.clip_end = 100
    o = bpy.data.objects.new(name, D)
    camgroup.objects.link(o)
    a = axes(cam) * np.array([1, 1, -1])
    o.rotation_euler = Matrix(np.array([a[0], -a[1], -a[2]]).T.tolist()).to_euler()
    o.location = xyz(inv(160, 160, -1000, cam))
    return o


def render_config(s):
    s.render.engine = "CYCLES"
    s.cycles.samples = 8
    s.cycles.use_denoising = False
    s.cycles.max_bounces = 2
    s.cycles.transparent_max_bounces = 12
    s.render.resolution_x = 1280
    s.render.resolution_y = 1280
    s.render.resolution_percentage = 100
    s.render.image_settings.file_format = "PNG"
    s.render.image_settings.color_mode = "RGB"
    s.render.film_transparent = False
    s.render.image_settings.color_depth = "8"
    s.view_settings.view_transform = "Standard"
    s.view_settings.look = "None"
    s.world = bpy.data.worlds.new("Studio | charcoal")
    s.world.use_nodes = True
    s.world.node_tree.nodes.get("Background").inputs[0].default_value = rgb("3e3e3e")
    s.display.shading.light = "FLAT"
    s.display.shading.color_type = "MATERIAL"
    s.render.fps = 30


render_config(S)
maincam = camera("A  |  正面", (0, 0, 1, 160, 18))
modcam = camera("B  |  布线   01′57″", (11.07, 1.83, 1.010, 166.6, 17.4))
sidecam = camera("C  |  侧转   00′52″", (46.70, -1.76, 0.9344, 161.8, 37.3))
facecam = camera("D  |  彩妆   02′07″", (16.81, 3.21, 0.7735, 154.64, 39.3))
S.camera = maincam
