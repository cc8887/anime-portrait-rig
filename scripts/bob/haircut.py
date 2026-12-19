"""Closed, individually modelled locks, three-strand plait, radial crown and undercut.
All points are 3D. The lit bands and colour falloff are baked per vertex.
"""

from math import sin, cos, pi, radians
import bpy, bmesh, numpy as np
from starface.core import rgb, group, spline
from starface.paint import mat
from registration import smooth
from reference import H, K, Y, hermite

# Front widths, profile fore/aft boundaries of the bob.
RADS = [
    (284.4, 0.9),
    (285.1, 9),
    (287, 19),
    (291, 29),
    (299, 40),
    (311, 51.0),
    (325, 59.4),
    (344, 66.8),
    (364, 71.2),
    (384, 74.3),
    (402, 75.65),
    (411, 75.53),
    (427, 72.8),
    (438, 68.4),
    (446, 62),
    (455, 53.5),
]
YF = [
    (284.4, 263),
    (285.1, 251),
    (287, 243),
    (291, 230),
    (299, 218),
    (311, 204),
    (325, 195.6),
    (340, 191.9),
    (352, 190.8),
    (366, 191.6),
    (379, 195.1),
    (398, 201.0),
    (417, 210),
    (456, 234),
]
YB = [
    (284.4, 264),
    (285.1, 273),
    (287, 282),
    (292, 296),
    (302, 312),
    (319, 326),
    (340, 334),
    (356, 337.1),
    (379, 338.7),
    (398, 339.5),
    (416, 337.6),
    (428, 333.3),
    (437, 327.2),
    (446, 318),
    (455, 304),
]


def shell(a, z, lift=0):
    rx = hermite(z, RADS)
    cy = 264.0 + 1.1 * np.sin((z - 285) * 0.012)
    ry = np.where(np.cos(a) > 0, cy - hermite(z, YF), hermite(z, YB) - cy)
    return (rx + lift) * np.sin(a), cy - (ry + lift) * np.cos(a)


def xarc(x, z, ext=0):
    rx = hermite(z, RADS)
    cy = 264.0 + 1.1 * np.sin((z - 285) * 0.012)
    return (
        cy
        - (cy - hermite(z, YF)) * np.sqrt(np.maximum(0.012, 1 - (x / np.maximum(rx, 0.001)) ** 2))
        - ext
    )


def setup(R):
    global Hair, groups, hairmat, edgemat, rig
    rig = R
    Hair = group("05  /  栗棕短发  ·  Hair")
    groups = []
    for label in [
        "A  |  发底与分缝",
        "B  |  后发与发尾",
        "C  |  刘海与鬓发",
        "D  |  左侧编发",
        "E  |  碎发与细丝",
    ]:
        c = bpy.data.collections.new(label)
        Hair.children.link(c)
        groups.append(c)
    hairmat = mat("栗红  |  silk", "9a6062", "paint")
    edgemat = mat("发线  |  walnut", "512e36", "shell")


def color(x, y, z, q, f, key, tone, shine=1.0, stroke=0.68):
    # A narrow, split specular band follows the crown rather than the camera.
    xx = np.abs(x)
    t = np.clip((z - 307) / 152, 0.0, 1.0)
    edge = np.abs(q)
    back = smooth((y - 268) / 57)
    light = 0.5 + 0.5 * np.cos(1.7 + q * 2.3 + key * 2.33)
    dark = (
        np.zeros_like(z) + (6.4 * edge**2 + 22.0 * edge**7 + 32.0 * edge**27 + 16 * edge**60) * stroke
    )
    dark += 15.0 * smooth((-f + 0.2) / 0.6) + 22.0 * t**1.7
    dark += 8.0 * smooth((xx - 37) / 43) - light * 5
    dark += 4.5 * np.sin(q * 8 + key * 6.4 + 0.009 * z) ** 18
    dark += 4.0 * np.cos(q * 11 - 0.023 * z + key) ** 22
    dark += (
        12
        * np.maximum(0, np.cos(q * 15 + 0.7 * np.sin(0.06 * z) + key * 1.64)) ** 48
        * smooth((z - 330) / 58)
    )
    dark += 1.6 * np.cos(q * 29.0 + key) * np.sin(z * 0.055)
    dark += 7.0 * smooth((z - 402) / 45)
    dark += tone
    axis = 321.5 + 3.2 * np.sin(0.075 * x + key * 0.6) + 0.025 * xx + 1.4 * q + 1.5 * back
    u = 2.2 * q + key * 4.6
    wave = 1.25 * np.sin(8 * u + key * 0.17) + 0.9 * np.cos(15 * u - 0.4) + 0.65 * np.sin(u * 17)
    r = np.abs(z - axis - 0.65 * wave) / (
        2.7 + 0.75 * np.sin(1.2 * u) + 0.37 * np.cos(3 * u) + 0.45 * wave
    )
    gleam = (
        0.19 * np.exp(-(((z - axis) / 9.2) ** 2))
        + 0.68 * smooth((1.24 - r) / 0.50)
        + 0.38 * smooth((4.9 - r) / 4.0) * np.maximum(0, np.cos(13 * u)) ** 6
    )
    gleam *= np.clip((1 - edge) * 5, 0, 1) * (0.76 + 0.24 * np.sin(4 * u + key)) * smooth((f + 0.1) * 2)
    gleam *= shine * (1 - 0.61 * back)
    a = 161.5 - dark + 48.0 * gleam
    b = 96.3 - 0.81 * dark + 49.0 * gleam
    c = 100.0 - 0.75 * dark + 46.0 * gleam
    return np.stack([a, b, c], axis=-1)


def emit(name, n, verts, paint, faces, ink=0.0, parent=True):
    data = bpy.data.meshes.new(name)
    p = np.array(verts).reshape(-1, 3)
    p = np.column_stack([p[:, 0] * K, Y(p[:, 1]), 140 - H(p[:, 2])]) * 0.01
    data.from_pydata(p, [], faces)
    data.update()
    o = bpy.data.objects.new(name, data)
    groups[n].objects.link(o)
    data.materials.append(hairmat)
    b = bmesh.new()
    b.from_mesh(data)
    bmesh.ops.recalc_face_normals(b, faces=b.faces)
    b.to_mesh(data)
    b.free()
    data.polygons.foreach_set("use_smooth", np.ones(len(data.polygons), "?"))
    h = np.asarray(paint).reshape(-1, 3)
    val = np.clip((h / 255.0 + 0.055) / 1.055, 0.0, 1.0) ** 2.4
    rgba = np.column_stack([val, np.ones(len(val))]).astype("f")
    att = data.color_attributes.new(name="Rose", type="FLOAT_COLOR", domain="POINT")
    att.data.foreach_set("color", rgba.ravel())
    data.color_attributes.active_color_index = data.color_attributes.find("Rose")
    data.color_attributes.render_color_index = data.color_attributes.find("Rose")
    if ink:
        data.materials.append(edgemat)
        m = o.modifiers.new("发丝轮廓  |  Ink", "SOLIDIFY")
        m.thickness = -ink * K * 0.01
        m.offset = -1
        m.material_offset = 1
        m.use_flip_normals = True
        m.use_rim = False
        m.show_viewport = False
    if parent:
        rig.rider(o)
    return o


def rings(name, n, x, y, z, rgb0, ink=0.14):
    x, y, z = np.broadcast_arrays(x, y, z)
    ny, nx = x.shape
    a = np.arange((ny - 1) * nx).reshape(-1, nx)
    b = np.roll(a, -1, axis=1)
    faces = np.stack([a, b, b + nx, a + nx], axis=-1).reshape(-1, 4).tolist()
    faces += [list(range(nx - 1, -1, -1)), list(range((ny - 1) * nx, ny * nx))]
    ob = emit(name, n, np.stack([x, y, z], axis=-1), rgb0, faces, ink)
    ob["ring_size"] = int(nx)
    return ob


def ellipse(N=30):
    a = (np.arange(N) * 2 * pi / N)[None, :]
    return np.cos(a), np.sin(a)


def foundation():
    a = np.linspace(-pi, pi, 192, endpoint=False)[None, :]
    v = np.linspace(0, 1, 64)[:, None]
    # The face is open. The undercut extends behind the ears, and curves inward below.
    u = np.abs(np.rad2deg(a))
    bottom = (
        324.0 + 22 * smooth((u - 16) / 46) + 24 * smooth((u - 45) / 27) + 71 * smooth((u - 70) / 34)
    )
    bottom -= np.where(a > 0, 25 * smooth((u - 62) / 18) * smooth((122 - u) / 24), 0)
    bottom -= 13 * smooth((u - 98) / 22)
    bottom += 3 * np.sin(21 * a)
    positive = hermite(
        u,
        [
            (0, 325),
            (32, 325),
            (48, 322),
            (56, 320),
            (61, 324),
            (75, 344),
            (88, 364),
            (99, 371),
            (105, 379),
            (112, 407),
            (115, 425),
            (120, 429),
            (145, 426),
            (180, 428),
        ],
    )
    bottom = np.where(a > 0, positive, bottom)
    z = 284.94 + (bottom - 284.94) * v**1.56
    inset = -(2.75 + 4.3 * smooth((z - 341) / 100)) * smooth((z - 285) / 12)
    x, y = shell(a, z, inset)
    x -= (
        6.3
        * smooth((z - 307) / 24)
        * smooth((268 - y) / 29)
        * smooth((x - 28) / 25)
        * smooth((z - bottom + 20) / 20)
    )
    # A second, receding surface makes the inside of the cap below the jaw.
    xi, yi = shell(a, z, inset - (4 + 19 * smooth((z - 381) / 64)) * smooth((z - 285) / 40))
    x = np.vstack([x, xi[::-1]])
    y = np.vstack([y, yi[::-1]])
    z = np.vstack([z, z[::-1] + 0.84])
    col0 = np.clip((z - 304) / 121, 0, 1)
    col = np.array([150, 88, 91]) - col0[:, :, None] * np.array([50, 34, 32])
    col[len(v) :] *= [0.83, 0.76, 0.76]
    rings("发底  |  fitted lining", 0, x, y, z, col, 0.3)


def mane():
    for s in [-1, 1]:
        phase = 0 if s == 1 else 1.28
        # Outer locks fan out from a narrow longitudinal parting line.
        bounds = np.array([57, 68, 78.8, 89, 99, 108.5, 119, 129, 138.5, 148.6, 158.4, 169.8, 180.8])
        if s == 1:
            bounds[:4] = [72.5, 80.6, 87, 94]
        ends = (
            [447.9, 454.1, 449.2, 455.0, 449.9, 446.9, 451.2, 450.1, 446.3, 449.5, 445.6, 451.2]
            if s < 0
            else [448.6, 453.3, 446.4, 454.2, 450.5, 453.0, 448.0, 445.8, 451.3, 446.0, 450.4, 447.8]
        )
        for i, (a, b) in enumerate(zip(bounds, bounds[1:])):
            key = i + phase
            mid = radians((a + b) / 2)
            fr = radians((b - a) / 2)
            q, f = ellipse(32)
            t = np.linspace(0, 1, 105)[:, None]
            z0 = 284.35 + 1.4 * np.cos(mid) ** 2
            z = z0 + (ends[i] - z0) * (0.4 * t + 0.6 * t * t)
            v = smooth((z - 285) / 57)
            roots = 1 - smooth((z - 284.5) / 25)
            end = smooth((z - 417) / (ends[i] - 417))
            width = 1.165 * (1 + 0.06 * np.sin(key * 4.33)) * (1 - end**2.55 * 0.993)
            A = (
                mid
                + 0.065 * (1 - v) * np.sin(key * 2 + 0.7)
                + 0.035 * np.sin(3 * t + key) * v
                - 0.075 * end
            )
            if s > 0:
                A = A + radians(35.0) * np.maximum(
                    0.0, (180 - np.rad2deg(A + q * fr * width)) / 107.5
                ) ** 1.75 * smooth((z - 318) / 61)
                A -= radians(13.0) * smooth((z - 389) / 55) * max(0, 1.0 - i / 7)
            elif s < 0 and i <= 1:
                A += 0.046 * np.sin(t * 4.1)
            A = s * (A + q * fr * width)
            r0 = -1.1 + (0.74 * np.cos(key * 3.4) + 0.38 * np.sin(11 * t + key)) * (0.15 + 0.85 * v)
            thick = (
                (2.17 + 0.4 * np.sin(key))
                * (0.14 + 0.86 * smooth((z - 284) / 36))
                * (1 - end**2.9 * 0.96)
            )
            x, y = shell(A, z, r0 * (1 - roots) + f * thick)
            x = x * (1 - 0.3 * roots) + s * (0.8 + 0.3 * np.sin(key)) * roots
            y = y + np.cos(mid) * (-5.4) * roots
            z = (
                z
                - 0.59 * roots * np.sin(A) ** 2 * (z - 284.5)
                - 0.1
                + 0.30 * np.sin(key) * roots
                - 0.65 * f * (1 - v)
            )
            x, y, z = np.broadcast_arrays(x, y, z)
            tcol = color(x, y, z, q, f, key, 1.6 * np.cos(5 * key) + 2, 0.75, 0.53)
            rings(("左" if s > 0 else "右") + f"  |  后发 {i + 1:02}", 1, x, y, z, tcol, 0.215)


def style(R):
    setup(R)
    foundation()
    mane()
    fringe()
    side_layers()
    braid()
    wisps()
    parting()


def lock(name, knots, key, shade=0, light=1, idx=2, stroke=0.18, N=14, sides=30):
    # Spline spine with a rotating section. The final row narrows to a real tip.
    v = spline(knots, N)
    a, b, h, width, d, turn = v.T
    q, f = ellipse(sides)
    an = np.radians(turn[:, None])
    w = np.maximum(0.05, width[:, None])
    r = np.maximum(0.055, d[:, None])
    x = a[:, None] + np.cos(an) * q * w + np.sin(an) * f * r
    y = b[:, None] + np.sin(an) * q * w - np.cos(an) * f * r
    z = h[:, None] + q * w * 0.046 - np.maximum(0, (321 - h[:, None]) / 37) * f * r * 0.49
    col = color(x, y, z, q, f, key, shade, light, 0.67)
    return rings(name, idx, x, y, z, col, stroke)


def fringe():
    lock(
        "刘海 01  |  中分长束",
        [
            (1, 262, 285.48, 1, 0.23, 0),
            (1, 241, 287.7, 6.5, 1.8, 1),
            (2.5, 220, 296, 9.4, 2.5, 3),
            (5.8, 203.3, 310, 10.1, 3, 5),
            (7.8, 196.2, 327, 9.6, 3.3, 7),
            (7.15, 193.45, 347, 8.6, 3.55, 7),
            (4.7, 194.1, 360, 7.4, 2.72, 4),
            (0.92, 195.6, 370.6, 5.25, 1.74, 5),
            (-2.8, 198.9, 376.55, 2.5, 0.94, 16),
            (-6.2, 201.2, 379.35, 0.055, 0.08, 25),
        ],
        2.11,
        0,
    )
    lock(
        "刘海 02  |  额前斜分",
        [
            (-1.6, 259, 285.36, 1.3, 0.62, -3),
            (-3, 237, 288.4, 5, 1.36, -8),
            (-5.45, 216.7, 297, 7.3, 1.83, -10),
            (-5.5, 202.7, 312.2, 9, 2.6, -8),
            (-5.9, 195.65, 331, 8.75, 3.55, -5),
            (-8.1, 194.1, 348, 6.15, 3.05, -7),
            (-10, 194.6, 364.2, 4.45, 2.4, -9),
            (-11.6, 198.8, 375.6, 0.08, 0.11, -12),
        ],
        5.5,
        -1,
    )
    lock(
        "刘海 03  |  右额弧",
        [
            (-3.5, 264, 285.7, 1.25, 0.68, -20),
            (-8.2, 241, 288.4, 5, 1.73, -27),
            (-13.4, 221.3, 296.6, 7.8, 2.3, -25),
            (-17.4, 206.8, 311, 9.8, 2.7, -23),
            (-21.6, 198.35, 331.6, 10.5, 3.7, -21),
            (-25.4, 198.3, 348, 8.58, 3.73, -23),
            (-27.9, 200.15, 364.3, 5.52, 2.12, -25),
            (-29.5, 203.4, 372, 2.2, 1.51, -21),
            (-30, 207.15, 376.9, 0.052, 0.06, -13),
        ],
        4.23,
        1.5,
    )
    lock(
        "刘海 04  |  右侧挑发",
        [
            (-2.4, 261, 285.95, 1.5, 0.9, -20),
            (-11.2, 238, 289.1, 5.3, 1.46, -27),
            (-21.5, 221, 299.8, 8.3, 2.2, -35),
            (-27.55, 211.7, 313.25, 8.6, 3.2, -33),
            (-33.9, 205.6, 331, 9.3, 3.5, -31),
            (-36, 202.3, 350.4, 6.9, 3, -34),
            (-36.2, 204, 368.5, 4.3, 1.6, -35),
            (-35.6, 206.6, 377.2, 0.12, 0.09, -32),
        ],
        7.3,
        0.3,
    )
    lock(
        "刘海 05  |  左额窄束",
        [
            (4.15, 263, 285.45, 1.0, 0.53, 16),
            (7.4, 238, 288, 4.85, 1.67, 17),
            (12, 221.65, 296, 7.1, 1.91, 19),
            (18.4, 205.2, 312, 8.5, 3, 25),
            (23.6, 200.1, 331, 9.4, 3.29, 21),
            (25.2, 198.05, 349.4, 7.22, 3.3, 22),
            (24.0, 199.55, 363.6, 4.3, 2.65, 20),
            (21.8, 202, 372.2, 2.55, 1.13, 18),
            (19.38, 203.65, 378.8, 0.054, 0.055, 17),
        ],
        3.7,
        1,
    )
    lock(
        "刘海 06  |  左额分叉",
        [
            (3.4, 259, 285.75, 1, 0.48, 20),
            (11.1, 237.2, 289.8, 5.8, 1.65, 28),
            (20.05, 221.5, 298.6, 8.2, 2.6, 31),
            (27.7, 209.9, 311, 8.5, 3.0, 32),
            (32.9, 205.7, 328, 8.9, 3.35, 32),
            (34.8, 202.8, 348, 7.4, 2.95, 32),
            (34.9, 204.25, 364.1, 5.25, 2.05, 31),
            (33.3, 207.6, 375, 2.25, 1.27, 30),
            (31.15, 209.2, 379.8, 0.062, 0.055, 22),
        ],
        9.9,
        0.5,
    )
    lock(
        "右鬓  |  贴颊内层",
        [
            (-5.1, 264, 285.75, 1, 0.25, -30),
            (-20, 235, 294, 6.8, 2.0, -34),
            (-37.4, 220.9, 311.9, 11.1, 3.1, -46),
            (-45.9, 215.7, 334.1, 9.47, 3.67, -44),
            (-49.1, 213.17, 358.5, 7.79, 4.2, -45),
            (-49.81, 215.1, 379.7, 6.51, 3.6, -41),
            (-47.7, 218.15, 397, 4.38, 2.3, -48),
            (-44.4, 218.4, 408.4, 2.13, 1.37, -38),
            (-40.8, 218.1, 416.1, 0.084, 0.085, -39),
        ],
        1.91,
        3,
    )
    lock(
        "右鬓  |  掩耳",
        [
            (-3, 267, 285.4, 1.3, 0.7, -48),
            (-18.5, 244.1, 289.9, 8.6, 2.6, -56),
            (-39.15, 227.6, 306.1, 13.4, 3.1, -65),
            (-53.9, 224.3, 331, 14.1, 3.9, -62),
            (-58.5, 223, 358.8, 13.25, 4.68, -58),
            (-59.02, 223.47, 385, 13, 4.65, -58),
            (-56.68, 227, 409, 12, 3.3, -51),
            (-50.77, 239.6, 431.1, 9.7, 2.7, -42),
            (-42.73, 251.5, 444, 5, 1.5, -39),
            (-36.0, 265, 452.5, 0.06, 0.08, -30),
        ],
        8.37,
        2,
    )
    lock(
        "右鬓  |  下颌碎发",
        [
            (-41.3, 232, 319.7, 2, 0.8, -30),
            (-54.9, 224, 352, 8.0, 3.0, -52),
            (-55.1, 229.8, 391.6, 9, 2.95, -54),
            (-49.25, 235.05, 417.3, 6.91, 2.83, -53),
            (-43, 243, 435, 4.8, 2.01, -54),
            (-34.8, 262.5, 446.3, 0.12, 0.13, -50),
        ],
        5,
        9,
        0.4,
    )
    lock(
        "左鬓  |  颊侧长缕",
        [
            (4.4, 263, 285.6, 1.1, 0.25, 35),
            (19.2, 236.6, 293, 6.4, 1.8, 42),
            (33.9, 222, 307.15, 7.56, 2.83, 46),
            (43.6, 219.1, 327.6, 7.01, 3.03, 42),
            (48.03, 222.47, 349.8, 5.4, 2.93, 40),
            (48.66, 227.3, 372, 4.20, 2.25, 38),
            (47.12, 228.45, 393.5, 2.88, 1.35, 37),
            (44.32, 223.0, 407.7, 1.63, 0.93, 40),
            (39.2, 218.01, 418.68, 0.075, 0.08, 42),
        ],
        8.67,
        1,
    )


def side_layers():
    # A second, shorter layer visible below the ear and through breaks at the nape.
    for s in (-1, 1):
        for j in range(5):
            k = 1 if s == 1 else 0
            x = [54.0, 54.0, 48.0, 43.0, 37.0][j]
            y = [285.0, 292.0, 300.0, 306.0, 310.0][j] if s == 1 else [278, 281, 289, 298, 302][j]
            h = [452, 449, 454, 448, 451][j] + 0.98 * sin(j * 4 + s)
            off = 4 if s < 0 else 0
            tip = [43, 38, 32, 29, 24][j] - off
            lock(
                ("左" if s > 0 else "右") + f"  |  内收发尾 {j + 1}",
                [
                    (s * x * 0.89, y, 351, 2, 0.8, s * 35),
                    (s * x, y + 2, 376, 10, 3.6, s * 30),
                    (s * (x + 2.3), y + 1, 403, 11.5, 5.2, s * 30),
                    (s * (x + 0.6), y - 4, 426, 10.2, 4.7, s * 34),
                    (s * (tip + 7), y - 10, 441, 6.7, 3.1, s * 25),
                    (s * tip, y - 12, h, 0.12, 0.09, s * 21),
                ],
                j + 3.78,
                20 + j * 2.0,
                0.2,
                1,
                0.17,
                7,
                20,
            )
    # Inner fringe between the exposed ear and the lateral cheek.
    lock(
        "左后发  |  耳后长层",
        [
            (29, 261, 300, 2, 0.8, 70),
            (48, 277, 330, 12, 4, 74),
            (60, 288, 358, 15, 6, 86),
            (66, 294, 386, 14, 6.2, 87),
            (65, 290, 412, 14, 6, 84),
            (59, 280, 432, 12, 5, 76),
            (48, 265, 451.3, 0.1, 0.12, 52),
        ],
        6,
        4,
        0.7,
    )
    lock(
        "左侧  |  编发上层",
        [
            (0, 263, 285.55, 2, 0.55, 32),
            (12, 244, 289, 7.2, 1.65, 43),
            (30, 230.1, 300.2, 10, 3.3, 51),
            (44.35, 230.3, 318.3, 9.7, 3.7, 56),
            (51.45, 241, 345, 6.55, 3.2, 61),
            (55.8, 254, 368.8, 0.2, 0.2, 61),
        ],
        8.75,
        1.7,
        0.96,
        2,
        0.13,
    )
    lock(
        "左侧  |  耳后收束",
        [
            (3, 264, 285.18, 1.6, 0.5, 54),
            (20.7, 252.1, 288.4, 7.85, 2, 61),
            (40.7, 244, 301.8, 12, 3.48, 67),
            (55, 248, 318.6, 13.23, 4.4, 74),
            (63, 260.4, 340, 12.53, 4.15, 83),
            (66.1, 272.2, 360.2, 11.52, 4.32, 93),
            (67.1, 284, 381, 9.7, 4.6, 102),
            (68, 289.9, 405, 5.4, 3.0, 103),
            (67, 287, 426, 0.1, 0.1, 99),
        ],
        5.5,
        1,
        0.78,
        2,
        0.16,
    )
    lock(
        "左侧  |  辫缘",
        [
            (10, 254.1, 286.9, 3.8, 1, 50),
            (31, 240, 296.5, 9.4, 2.7, 60),
            (47.4, 237.55, 311.3, 9.5, 3.3, 69),
            (57, 243.4, 329, 7.45, 3.6, 69),
            (60.5, 249.8, 342.2, 5.3, 2.3, 70),
            (61.9, 264.0, 361.9, 5.7, 2.4, 75),
            (63, 277, 380, 0.1, 0.1, 75),
        ],
        2,
        4,
        0.85,
        2,
        0.16,
    )


def braid():
    # Interwoven plait. Each of the three locks passes alternately over and under its neighbours.
    ctrl = [
        (33, 228, 305, 0.23, 51),
        (40, 227, 311, 1.55, 52),
        (47.7, 225.7, 321, 2.72, 57),
        (50.9, 228.9, 331, 2.93, 60),
        (54.35, 234.3, 342, 2.88, 66),
        (56.85, 242, 354, 2.48, 68),
        (57.7, 250.0, 365, 2.16, 70),
        (56.4, 258.6, 375, 1.86, 74),
        (55.2, 263.3, 383, 1.5, 78),
        (53, 269, 390, 0.1, 75),
    ]
    p = spline(ctrl, 24)
    u = np.linspace(0, 1, len(p))[:, None]
    for j in range(3):
        xx, yy, zz, w, rot = [e[:, None] for e in p.T]
        a = rot * pi / 180
        phase = 2 * pi * (u * 1.96 + float(j) / 3 - 0.11)
        arch = np.sin(phase)
        d = np.cos(phase * 2 + pi * 0.46)
        q, f = ellipse(22)
        horiz = w * (1.84 * arch + 1.09 * q)
        bulge = w * (0.84 * d + 0.94 * f)
        x = xx + horiz * np.cos(a) + bulge * np.sin(a) + 3.65 * np.sin(u * np.pi) ** 1.8
        y = yy + horiz * np.sin(a) - bulge * np.cos(a) + 2.2 * np.sin(u * np.pi)
        z = zz - 0.21 * horiz
        x -= 7.35 * smooth((z - 373.25) / 12.0)
        col = color(x, y, z, q, f, j * 1.3, 4.0 + j * 0.4, 0.44, 0.77)
        col += np.expand_dims(8 * np.sin(phase * 2 + 1.2) + np.zeros_like(q), -1)
        rings(f"左编发  |  第 {j + 1} 股", 3, x, y, z, col, 0.225)


def wisps():
    def tuft(label, knots, key, contrast=5, light=0.7, stroke=0.125):
        return lock(label, knots, key, contrast, light, 4, stroke, N=11, sides=18)

    tuft(
        "右鬓  |  沿额细束",
        [
            (-23, 218, 298, 1.45, 0.5, -35),
            (-31.2, 205.1, 318, 2.55, 0.97, -32),
            (-38.9, 202.25, 344, 2.82, 1.5, -34),
            (-41.3, 205.75, 363, 2.11, 1.07, -33),
            (-40.4, 210, 381.1, 0.07, 0.065, -28),
        ],
        4.2,
    )
    tuft(
        "额心  |  游丝一",
        [
            (-0.5, 214, 305, 1, 0.56, 3),
            (2, 194.5, 329, 2.54, 1.2, 2),
            (-0.4, 191.25, 351, 2, 1.05, 0),
            (-4, 193.1, 367.5, 1.87, 0.75, -1),
            (-8, 199.0, 378.6, 0.057, 0.07, 1),
        ],
        6.32,
        3,
        0.89,
        0.1,
    )
    tuft(
        "额心  |  游丝二",
        [
            (10, 209, 310, 1.22, 0.5, 4),
            (14.6, 197.1, 334, 2.35, 1, 12),
            (15.64, 195.3, 356, 1.45, 0.80, 15),
            (12.5, 200.12, 371, 0.059, 0.066, 14),
        ],
        6.6,
    )
    tuft(
        "右眉上  |  小尖发",
        [
            (-22.4, 212.6, 313.4, 1.4, 0.2, -14),
            (-23.0, 197.6, 331.4, 2.23, 1.4, -12),
            (-24.4, 194.6, 352.9, 0.8, 0.61, -21),
            (-24.1, 197.7, 370, 0.07, 0.06, -21),
        ],
        6.9,
        4,
    )
    tuft(
        "左眉上  |  小尖发",
        [
            (28, 209, 313, 1.3, 0.4, 29),
            (29.25, 198.7, 333.6, 2.3, 1, 22),
            (29.2, 197.55, 355.6, 1.5, 0.78, 23),
            (26.9, 201.5, 374.8, 0.12, 0.08, 22),
        ],
        11,
        1,
    )
    tuft(
        "右鬓  |  细尾",
        [
            (-65, 243, 340, 2, 1, -63),
            (-73.2, 254, 370, 2.31, 1.21, -73),
            (-76.6, 258, 398, 2.4, 1, -70),
            (-75.45, 256, 422, 1.85, 1, -72),
            (-69.7, 253, 437.5, 1.09, 0.86, -65),
            (-62.0, 251.0, 446.1, 0.09, 0.1, -65),
        ],
        9.0,
        10,
    )
    tuft(
        "左鬓  |  细尾",
        [
            (63.4, 269.1, 340, 2.0, 1.0, 85),
            (70.8, 286.7, 377, 2.56, 1.55, 98),
            (73.8, 289.25, 407.1, 2.6, 1.34, 100),
            (72.34, 284.72, 427.45, 2.35, 1.18, 98),
            (68.3, 280.7, 439.7, 1.12, 0.67, 90),
            (63.2, 277, 446.44, 0.065, 0.12, 84),
        ],
        1.41,
        11,
    )
    tuft(
        "左侧  |  辫下收尾",
        [
            (52.2, 252.8, 372, 2.7, 1.55, 43),
            (52.81, 259.35, 379.33, 3, 2.55, 43),
            (55.2, 268.3, 384.8, 1.22, 1.44, 55),
            (52.1, 276.4, 394, 0.12, 0.1, 55),
        ],
        4.25,
        20,
    )
    lock(
        "左  |  贴鬓内发",
        [
            (34.9, 235.1, 304, 4.0, 1.15, 53),
            (48.9, 235.0, 321.5, 10.8, 2.65, 59),
            (55.46, 243.5, 337.5, 13.4, 3.54, 68),
            (58.72, 254.3, 354.5, 14.75, 3.65, 78),
            (57.9, 265.1, 369.35, 13.37, 3.45, 83),
            (55.2, 273.15, 380.55, 10, 2.0, 86),
            (53.15, 278, 391, 0.15, 0.22, 93),
        ],
        6.41,
        14.2,
        0.54,
        2,
        0.13,
    )
    lock(
        "左  |  耳上柔发",
        [
            (43, 245, 319, 2, 1, 64),
            (54.4, 250.4, 338, 7.5, 2.1, 68),
            (60.3, 263.9, 354, 8.7, 3, 73),
            (60.16, 273.4, 364, 7.24, 2.5, 74),
            (57.5, 278.0, 374.4, 4.95, 1.4, 84),
            (55, 279, 381, 0.08, 0.09, 84),
        ],
        3.8,
        7.1,
        0.41,
        2,
        0.11,
    )
    tuft(
        "左额  |  细鬓角",
        [
            (34.01, 225.0, 313.9, 1.2, 0.62, 41),
            (41.3, 216.42, 331.0, 2.6, 1.6, 40),
            (43.17, 216.0, 345.8, 2.02, 1.45, 32),
            (43.6, 217.6, 364.0, 1.6, 0.9, 38),
            (42.9, 222, 382.6, 0.07, 0.08, 36),
        ],
        6.86,
        1.15,
    )
    # Thin articulated nape tips between outer locks, over the stepped lining.
    for s in (-1, 1):
        for j in range(2):
            tuft(
                ("左" if s > 0 else "右") + "侧  |  内尾 " + str(j + 1),
                [
                    (41 * s, 300, 390, 2, 2, 30 * s),
                    ((43 - 4 * j) * s, 297, 407, 8, 3, 40 * s),
                    ((40 - 5 * j) * s, 293, 429, 7, 3, 24 * s),
                    ((34 - 6 * j) * s, 283, 441, 4.4, 2, 17 * s),
                    ((25 - 3 * j) * s, 269, 450 + 4 * j, 0.05, 0.09, 16 * s),
                ],
                j,
                15 + j * 5,
                0.1,
            )


def parting():
    for s in [-1, 1]:
        # Narrow comb strokes on the crown and tucked ends behind the neck.
        lock(
            ("左" if s > 0 else "右") + "  |  后颈短束",
            [
                (s * 29, 305, 401, 4, 3, 20 * s),
                (s * 33, 300, 420, 10, 3.3, 33 * s),
                (s * 30.3, 291, 438, 8.3, 2.7, 41 * s),
                (s * 24.7, 282, 445, 5.5, 1.7, 40 * s),
                (s * 20.4, 279, 449.5, 0.08, 0.15, 40 * s),
            ],
            7.5,
            18,
            0.4,
            1,
            0.13,
            8,
            20,
        )
        lock(
            ("左" if s > 0 else "右") + "  |  分线",
            [
                (s * 0.34, 251.0, 286.6, 0.18, 0.31, 3 * s),
                (s * 1.6, 259.0, 284.91, 1.22, 0.43, 2 * s),
                (s * 2.1, 265.0, 284.74, 1.7, 0.6, 0),
                (s * 2.5, 271.0, 285.05, 1.8, 0.76, 10 * s),
                (s * 1.2, 281.0, 287.0, 0.13, 0.1, 22 * s),
            ],
            4.3,
            3.2,
            0.6,
            4,
            0.065,
            9,
            14,
        )
