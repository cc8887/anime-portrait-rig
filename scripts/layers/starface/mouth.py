"""闭合唇缘和五道唇部环，角点在两侧共用。入口向后延伸见 cavity.py。"""

from math import atan2, cos, pi, sin
import numpy as np
from .core import line, mix, rect, stroke
from .cavity import inner_wall
from .paint import lips


def lips_and_rim(M, grid, add, wm, ny, nb, mh, q, opening):
    coords = rect(-wm, wm, ny - nb - mh, ny - nb)
    outside = [grid[c] for c in coords]
    aperture = []
    for i, j in coords:
        # remap mouth perimeter to rounded slit, keeping both commissures
        u = i / wm
        v = 2 * (j - (ny - nb - mh)) / mh - 1
        t = atan2(v * 0.84, u)
        a = cos(t)
        b = sin(t)
        x = 18 * a
        h = 255 - 2.35 * a * a + 0.28 * b
        if q <= 16:
            h = 254 + 6.7 * b - 2 * a * a
            x = 22 * a
        if opening:
            x *= 1 - 0.25 * opening
            h = mix(h, 255 + 9.8 * b, opening)
        y = -111.4 + 3.0 * a * a
        aperture.append(np.array((x, y, h)))
    nlip = 1 + (q >= 17) + (q >= 20) + (q >= 28) + (q >= 31)
    prev = outside
    for l in range(1, nlip + 1):
        row = []
        for v, p in zip(outside, aperture):
            t = l / nlip
            x, y, h = mix(np.array(M.V[v]), p, t)
            y -= 1.1 * sin(t * pi)
            row.append(add((x, y, h)))
        M.bridge(prev, row, "lip")
        prev = row
    lippoints = prev
    if q >= 20:
        inner_wall(M, prev, aperture, coords, wm, ny, nb, mh)
    return lippoints


def add_corners():
    for s in [-1, 1]:
        g = stroke(
            "唇角",
            [
                (s * x, h, -113 + 0.01 * x * x, w)
                for x, h, w in [
                    (2, 255.1, 0.02),
                    (10, 254.4, 0.21),
                    (16, 252.85, 0.37),
                    (18.4, 252.25, 0.03),
                ]
            ],
            "lip",
        )
        g.obj(line, lips)
