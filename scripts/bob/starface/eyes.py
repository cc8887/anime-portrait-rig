"""眼裂采样表与眼表深度共用。支撑环、眼缘与眼白在主脸拓扑内相连。"""

from math import cos, exp, pi, sin
import numpy as np
from .core import ease, interp, mix, rect, rgb


def eyey(x, h=188):
    return -107.8 + 0.00445 * x * x + 0.003 * (h - 188) ** 2 - 3.5 * exp(-(((abs(x) - 60) / 26) ** 2))


def lidheight(x):
    return 191 + 2.6 * ((abs(x) - 55) / 36) ** 2 + 0.035 * (abs(x) - 57)


def eyept(t):
    A = [
        (0, 35, 176.85),
        (0.24, 45, 170.1),
        (0.52, 61, 167.1),
        (0.79, 76, 168.65),
        (1, 86, 173.63),
        (1.32, 91, 179.6),
        (1.50, 94.5, 184.9),
        (1.78, 92, 192.9),
        (2, 86, 199.4),
        (2.24, 80, 203),
        (2.5, 64, 205.9),
        (2.8, 47, 205.15),
        (3, 37, 200.9),
        (3.24, 32.45, 195.5),
        (3.5, 30.5, 184.5),
        (3.76, 32, 180.6),
        (4, 35, 176.85),
    ]
    x, h = interp(A, t)
    return np.array((x, eyey(x, h), h))


def socket(M, add, grid, sign, nn, nx, nf, eh, ew, q, blink):
    coords = rect(nn, nx, nf, nf + eh)
    outside = [grid[sign * i, j] for i, j in coords]
    aperture = []
    for l, (i, j) in enumerate(coords):
        t = [(i - nn) / ew, 1 + (j - nf) / eh, 2 + (nx - i) / ew, 3 + (nf + eh - j) / eh]
        t = t[0 if l < ew else 1 if l < ew + eh else 2 if l < ew * 2 + eh else 3]
        x, y, h = eyept(t)
        if q == 10:
            x = 60 + 25 * cos((t - 1.5) * pi / 2)
            h = 186 + 14 * sin((t - 1.5) * pi / 2)
            if abs(t % 1) < 0.01:
                x = mix(60, x, 0.66)
                h = mix(186, h, 0.66)
            y = eyey(x, h)
        h = mix(h, lidheight(x), blink * 0.985)
        aperture.append((sign * x, y, h))
    nr = 1 + (q >= 21) + (q >= 27) + (q >= 32) + (q >= 35)
    prev = outside
    for l in range(1, nr + 1):
        row = []
        for v, p in zip(outside, aperture):
            t = l / nr
            x, y, h = mix(np.array(M.V[v]), np.array(p), t)
            y -= sin(pi * t) * (2 + 3 * exp(-(((h - 210) / 17) ** 2)))
            row.append(add((x, y, h)))
        M.bridge(prev, row, "orbit")
        prev = row
    edge = prev
    if q >= 22:
        rings = [0.66, 0.34] if q >= 23 else []
        for radius in rings:
            row = []
            for x, y, h in aperture:
                xx = mix(60 * sign, x, radius)
                hh = mix(mix(187.3, lidheight(60), blink), h, radius)
                yy = eyey(xx, hh) + 0.25 * blink
                col = mix(np.array(rgb("fff4eb")), np.array(rgb("ffd7e6")), ease((185 - hh) / 11))
                row.append(M.pt((xx, yy, hh), col))
            M.bridge(prev, row, "eye")
            prev = row
        cen = M.pt((sign * 60, eyey(60), mix(187.3, lidheight(60), blink)), rgb("fff2ec"))
        M.bridge(prev, [cen] * len(prev), "eye")
    return edge
