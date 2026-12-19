"""Neck, collarbone planes and independent haircut."""

import bpy, numpy as np
from math import sin, cos, pi, exp
from starface.core import Mesh, rgb, spline, group
from starface.paint import mat, skinInk
from reference import K, H, Y, Z, p3, xyz
from registration import smooth
from mathutils import Vector


def tone(code):
    return np.array(rgb(code))


def bust(R):
    color = mat("颈肩  |  porcelain", "f6d9cb", "paint")
    cut = mat("肩底  |  cross section", "cc9987")
    c = group("06  /  颈肩  ·  Neck")
    m = Mesh("颈肩  |  clavicle & nape", "skin")
    # width, depth centre and radius, height at the side, offsets for front and back
    knots = [
        (24.5, 267.0, 25.3, 406, 0, 0),
        (22.7, 265, 24.7, 423, 0, 0),
        (20.2, 265, 23.8, 437, 0, 0),
        (19.45, 265.1, 22.6, 449, 0, 0),
        (19.75, 265.55, 21.3, 456, 0, 0),
        (21.7, 266, 22.2, 461, 1, 0.4),
        (27.7, 266, 24.3, 466, 2.2, 0.45),
        (35, 265.9, 26.4, 469.5, 5.6, 0.8),
        (42.8, 265.55, 29.8, 472, 10.4, 1.3),
        (49.3, 264.9, 33.9, 473.4, 16.4, 3.3),
        (55.7, 264, 37.8, 474.7, 23.2, 7.8),
        (58.8, 263.5, 40, 475.7, 29.3, 11.6),
        (59.4, 263.4, 40.4, 476.15, 30.0, 11.8),
    ]
    prev = None
    n = 112
    a = tone("ffecdf")
    b = tone("d8a79a")
    for w, cy, ry, h, front, back in spline(knots, 4):
        row = []
        for j in range(n):
            theta = j * 2 * pi / n
            u, v = sin(theta), cos(theta)
            x = w * u
            y = cy - ry * v
            z = h + front * max(0, v) ** 1.33 + back * max(0, -v) ** 1.07
            q = abs(x)
            anterior = max(0, v)
            cl = 482.5 + 5 * exp(-max(0, q - 6) / 6) + 0.0016 * (q - 34) ** 2 - 0.10 * (q - 18)
            f = exp(-(((q - 18.0) / 17.0) ** 2)) * anterior
            notch = exp(-(((z - 488) / 4) ** 2) - (x / 4.7) ** 2) * anterior
            line = f * exp(-(((z - cl) / 1.06) ** 2))
            ridge = f * exp(-(((z - cl - 2.4) / 1.8) ** 2))
            y += notch * 0.49 + line * 0.38 - ridge * 0.69
            cord = (
                exp(-(((q - 9 - (466 - z) * 0.18) / 3.5) ** 2) - ((z - 462) / 18) ** 2) * anterior
            )
            y -= cord * 0.71
            shade = 0.94 * smooth((463.5 - z - 0.53 * x + max(0, 0.30 * (y - 263))) / 15)
            shade += 0.13 * (1 - v) + line * 0.74 + notch * 0.44 - 0.08 * cord - 0.16 * ridge
            cc = a + (b - a) * min(1.25, max(-0.07, shade))
            cc[-1] = 1
            row.append(m.pt(p3(x, y, z), cc))
        if prev is None:
            m.face(row[::-1])
        else:
            m.bridge(prev, row)
        prev = row
    # Close the cut with an inset, gently bevelled base.
    for k in [0.995, 0.95, 0.79, 0.56, 0.29, 0.12]:
        row = []
        for j in range(n):
            theta = j * 2 * pi / n
            u, v = sin(theta), cos(theta)
            x = k * 59.4 * u
            y = 263.4 - k * 40.4 * v
            z = (
                484.6
                + k * (476.15 - 484.6 + 30 * max(0, v) ** 1.33 + 11.8 * max(0, -v) ** 1.07)
                - 3.6 * sin(pi * k)
            )
            row.append(m.pt(p3(x, y, z), tone("d2a698")))
        m.bridge(prev, row, "cut")
        prev = row
    point = m.pt(p3(0, 263.4, 484.6), tone("cf9689"))
    m.bridge(prev, [point] * n, "cut")
    ob = m.obj(c, {"*": color, "cut": cut}, skinInk, 0.77, 1)
    # The torso stays in world space. Only the top of the neck follows the head.
    w = np.array([smooth((468 - Z(p[2])) / 42) for p in m.V])
    R.skin(ob, {"DEF.Head": w, "DEF.Body": 1 - w})
    R.paint_preview(ob)


def add(R, F, C, out, plain, deform, preview):
    # Starting displacement before the full cranial and cheek loft.
    def relief(p):
        x, y, h = p.T
        u, z = np.abs(x) / K, Z(h)
        a = smooth((u - 4) / 18) * smooth((56 - u) / 18) * smooth((-y - 22) / 44)
        delta = -5.6 * np.exp(-(((z - 387) / 10.5) ** 2)) + 5.75 * np.exp(
            -(((z - 408) / 10.5) ** 2)
        )
        return np.stack([x, y + delta * K * a, h], axis=1)

    for obj in [F] + list(C[2].objects) + list(C[3].objects):
        deform(obj, relief)
        preview(obj)
    # Wide, low-contrast shadow transition on the cheek and the back of the head.
    ramp = next(v.color_ramp for v in F.data.materials[0].node_tree.nodes if v.type == "VALTORGB")
    for e, level, code in zip(
        ramp.elements,
        [0.0, 0.19, 0.37, 0.5, 0.7, 1],
        ["e9c7b8", "efd1c2", "f9e6d9", "fae8db", "fbe9dd", "ffeddf"],
    ):
        e.position = level
        e.color = rgb(code)
    from section_fit import apply

    apply(F, C, preview)
    import features

    features.apply(F, C, preview)
    bust(R)
    from haircut import style

    style(R)
