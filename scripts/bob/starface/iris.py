"""按左右眼分别计算虹膜色、瞳孔和外缘，独立生成两片高光、星屑与星芒。"""

from math import atan2, cos, exp, hypot, sin
import numpy as np
from .core import Mesh, circmesh, clip, ease, mix, oval, rgb, stroke
from .eyes import eyey


def grad(colors, t):
    a, b = colors[0], colors[-1]
    for i in range(1, len(colors)):
        if t < colors[i][0]:
            a, b = colors[i - 1 : i + 1]
            break
    return mix(np.array(rgb(a[1])), np.array(rgb(b[1])), clip((t - a[0]) / (b[0] - a[0])))


def iris_color(s, a, b, r):
    if s < 0:
        c = grad(
            [
                (-1, "1b172e"),
                (-0.52, "1a1939"),
                (-0.12, "262359"),
                (0.27, "3951a0"),
                (0.70, "7ceaff"),
                (0.87, "a2feff"),
                (1, "6ddbf3"),
            ],
            b,
        )
        q = hypot(a * 1.38, b - 0.025)
        c = mix(c, np.array(rgb("320f44")), ease((0.45 - q) / 0.15))
        c += np.array([0.065, 0.18, 0.32, 0]) * exp(-(((r - 0.77) / 0.085) ** 2)) * ease((b + 0.12) * 3)
    else:
        y = b - 0.03 - 1.05 * a * a
        c = grad(
            [
                (-2, "0d0c26"),
                (-0.77, "101029"),
                (-0.30, "12132c"),
                (-0.09, "263a53"),
                (-0.04, "7099a4"),
                (0.035, "fff7e1"),
                (0.14, "dffbfc"),
                (0.51, "9bc6ff"),
                (0.74, "9f94ff"),
                (1, "80efff"),
            ],
            y,
        )
        if b > 0 and r < 0.92:
            t = sin(15 * a + b * 7) + 0.5 * sin(34 * b - a * 24) + 0.34 * sin(41 * a - 19 * b)
            if -0.83 < a < -0.20 and b < 0.74 - a * a * 0.4:
                c = mix(c, np.array(rgb("7a9258")), ease(t + 0.44) * 0.6)
            if 0.22 < a < 0.86 and b < 0.55:
                c = mix(c, np.array(rgb("48c5be")), ease(t + 0.53) * 0.62)
        q = hypot(a - 0.015, b + 0.055)
        c = mix(c, np.array(rgb("202329")), ease((0.36 - q) / 0.063))
        c += np.array([0.18, 0.19, 0.12, 0]) * exp(-(((q - 0.36) / 0.033) ** 2))
    c = mix(c, np.array(rgb("241633")), ease((r - 0.84) / 0.13))
    c[:3] *= 1 + 0.065 * cos(atan2(b, a) * 46) * ease(b + 0.3)
    return tuple(c)


def iris_mesh(s, detailed=True):
    M = Mesh(("L  紫晶" if s > 0 else "R  紫晶") + "  |  iris", "iris")
    nr, n = (50, 96) if detailed else (2, 44)
    prev = None
    for j in range(nr + 1):
        r = j / nr
        row = []
        for co, si in circmesh(n):
            a, b = co * r, si * r
            x = s * (56.7 + 18.6 * a) + 1.6
            h = 187 + 21.6 * b
            y = eyey(x, h) - 0.72 - 1.15 * (1 - r * r)
            row.append(M.pt((x, y, h), iris_color(s, a, b, r) if detailed else None, weld=True))
        if prev:
            M.bridge(prev, row)
        prev = row
    return M


def eye_glints(s, detailed=True):
    ans = []
    C = s * 56.7 + 1.6
    for k, (dx, dz, a, b) in enumerate([(-14.8, -4, 6.8, 2.25), (13.1, 8.1, 4.1, 1.53)]):
        x = C + dx
        h = 187 + dz

        def mapper(x, y, h):
            ht = h + 0.063 * (x - C)
            return (x, eyey(x, ht) - 2.4 + y, ht)

        ans.append(oval("反光  " + str(s) + "·" + str(k), x, 0, h, a, 0.54, b, "light", 16, 8, mapper))
    if detailed:
        rng = np.random.default_rng(515 + s)
        for i in range(46 if s == 1 else 14):
            a, b = rng.uniform(-0.82, 0.82, 2)
            sz = rng.uniform(0.1, 0.49)
            if 0.42 < hypot(a, b) < 0.86 and (s > 0 or b > 0.08):
                x = C + a * 18.6
                h = 187 + b * 21.6
                ans.append(oval("星屑", x, eyey(x, h) - 2.16, h, sz, 0.11, sz * 1.08, "light", 7, 4))
        x = C + 10.8
        ans.append(
            stroke(
                "星芒",
                [(x, 185, 0, 0.01), (x, 192, 0, 0.44), (x, 196, 0, 0.015)],
                "light",
                lambda u, v, d: (u, eyey(u, v) - 2.24 + d, v),
                3,
                6,
            )
        )
    return ans
