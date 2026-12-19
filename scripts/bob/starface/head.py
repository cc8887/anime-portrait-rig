"""面前区在同一张格网上焊接。预留眼口，分区成环后从外边界沿颞侧放样至后脑。"""

from math import cos, pi, sin
import numpy as np
from .core import Mesh, clip, ease, interp, mix, rect
from .paint import skincolor
from .nose import bridge_depth, tip_xyz
from .eyes import socket
from .mouth import lips_and_rim


def coarsebox(k):
    M = Mesh("Cube")
    nx = 1 if k == 0 else 2 if k <= 4 else 4
    ny = 1 if k == 0 else 2 if k <= 6 else 4
    nz = 1 if k == 0 else 2 if k <= 7 else 4
    for axis in range(3):
        ix, iy = (axis + 1) % 3, (axis + 2) % 3
        n, m = [nx, ny, nz][ix], [nx, ny, nz][iy]
        for s in [-1, 1]:
            vs = {}
            for a in range(n + 1):
                for b in range(m + 1):
                    p = np.zeros(3)
                    p[axis] = s
                    p[ix] = 2 * a / n - 1
                    p[iy] = 2 * b / m - 1
                    x, y, z = p.copy()
                    if k >= 2:
                        y *= 1.0 - 0.25 * abs(x) if abs(y) > 0.9 else 1.0
                    if k >= 3:
                        z += 0.30 * abs(x) * (1 + abs(z)) / 2
                    if k >= 4:
                        z -= 0.18 * y
                    if k >= 5:
                        rr = np.array([x, y, z - 0.1])
                        qq = rr / (np.linalg.norm(rr) + 1e-7)
                        x, y, z = mix(
                            rr, qq * (1.04, 1.14, 1.03), [0, 0.20, 0.50, 0.75, 0.87][min(k - 4, 4)]
                        )
                    vs[a, b] = M.pt((x * 109, y * 113, 114 + z * 108), weld=True)
            for a in range(n):
                for b in range(m):
                    ids = [vs[a, b], vs[a + 1, b], vs[a + 1, b + 1], vs[a, b + 1]]
                    x, y, h = np.mean([M.V[i] for i in ids], axis=0)
                    r = "skull" if k == 0 else ("temple" if y < 0 else "skull")
                    if axis == 1 and s == -1:
                        r = "cube" if h >= 119 or k == 0 else "brow"
                    M.face(ids, r)
    return M


# A rectangular cage is divided into forehead, eye frame, cheek, mouth and chin.
# Loops share actual vertex IDs. The rear dome is lofted from the face boundary.
def face(stage=40, opening=0, blink=0):
    M = Mesh("Face  |  主网格")
    if stage <= 8:
        return coarsebox(stage)
    q = stage
    nn = 0 if q < 15 else 1 if q < 33 else 2 if q < 36 else 3
    ew = 2 if q < 18 else 3 if q < 24 else 4 if q < 29 else 5 if q < 32 else 6 if q < 35 else 7
    eh = (
        2
        if q < 18
        else 3
        if q < 21
        else 4
        if q < 26
        else 5
        if q < 30
        else 6
        if q < 34
        else 7
        if q < 37
        else 8
    )
    nf = 2 if q < 19 else 4 if q < 32 else 5
    nc = 0 if q <= 11 else 1 if q < 25 else 2 if q < 31 else 3
    mh = 0 if q <= 11 else 1 if q <= 12 else 2 if q < 24 else 3 if q < 30 else 4
    nb = 0 if q < 13 else 1 if q < 28 else 2
    nx = ew + nn
    ny = nf + eh + nc + mh + nb
    wm = max(1, nx - (1 if nx <= 4 else 2 if nx <= 7 else 3))
    grid = {}
    orbs = []
    mouth = []
    eyes_grid = []
    lippoints = []
    border = []

    def gx(i, z=0):
        if not nn:
            return i / nx
        if i <= nn:
            return i / nn * (0.26 - 0.12 * z)
        return mix(0.26 - 0.12 * z, 1.0, (i - nn) / ew)

    def field(i, j):
        f = gx(i)
        a = 0
        if j <= nf:
            x, y, h = interp(
                [
                    (0, 91 * f, -82 + 28 * f * f, 20 + 28 * f**2.5),
                    (0.25, 102 * f, -107 + 41 * f**2.3, 42 + 23 * f**2.8),
                    (0.5, 107 * f, -119 + 52 * f**2.45, 71 + 18 * f**3),
                    (0.75, 109 * f, -122 + 56 * f**2.5, 103 + 15 * f**3),
                    (1, 107 * f, -119 + 57 * f**2.45, 131 + 15 * f**3.6),
                ],
                j / nf,
            )
            return (x, y, h)
        if j <= nf + eh:
            v = (j - nf) / eh
            f = gx(i, ease(v * 1.7))
            w = mix(107, 99, v**1.65)
            x = w * f
            h = 131 + 80 * v + (15 - 6 * v) * f**3 + 4 * v * sin(pi * f)
            y = -119 + 8 * sin(pi * v * 0.9) + (57 - 3 * v) * f**2.38
            if nn and i <= nn:
                y = bridge_depth(i, nn, v, y)
            return (x, y, h)
        if j <= nf + eh + nc:
            t = (j - nf - eh) / nc
            f = gx(i, 1)
            xx = 46 * (i / wm) ** 1.10 if i <= wm else mix(46, 93, (i - wm) / (nx - wm))
            x = mix(99 * f, xx, t)
            z = 211 + 9 * f**3 + 4 * sin(pi * f)
            h = mix(z, 237 + 7 * min(1, i / wm) ** 2 - 8 * max(0, (i - wm) / (nx - wm)), t)
            y = mix(-116 + 58 * f**2.38, -112 + 47 * (xx / 93) ** 2.2, t)
            if nn and i <= nn:
                x, y, h = tip_xyz(i, nn, t, x, y, h)
            return (x, y, h)
        if j <= ny - nb:
            t = (j - nf - eh - nc) / mh
            f = min(1, i / wm)
            o = max(0, (i - wm) / (nx - wm))
            if i <= wm:
                x = (46 + sin(t * pi) * 2 - 4 * t) * f**1.10
                h = mix(237 + 7 * f * f, 274 - 11 * f**1.7, t)
            else:
                x = mix(46 + sin(t * pi) * 2 - 4 * t, 93 - 16 * t, o)
                h = mix(244 + 19 * t, 236 + 17 * t, o)
            return (x, -112 + 10 * t + 46 * (x / 93) ** 2.3, h)
        t = (j - (ny - nb)) / nb
        f = min(1, i / wm)
        o = max(0, (i - wm) / (nx - wm))
        x = mix((42 * f**1.1 if i <= wm else 42 + 35 * o), 70 * (i / nx) ** 1.09, t)
        h = mix(274 - 11 * f**1.7 - 10 * o, 285 - 27 * (x / 70) ** 1.4, t)
        y = mix(-102 + 46 * (x / 93) ** 2.3, -92 + 27 * (x / 70) ** 1.7, t)
        return x, y, h

    def add(p, w=None):
        return M.pt(p, skincolor(p), w, weld=True)

    for sign in [1, -1]:
        for i in range(nx + 1):
            for j in range(ny + 1):
                if nn < i < nx and nf < j < nf + eh and q >= 10:
                    continue
                if i < wm and ny - nb - mh < j < ny - nb and q >= 14:
                    continue
                x, y, h = field(i, j)
                if q < 12 and j > nf:
                    h -= 5 * (j - nf) / eh
                if q == 12 and j == ny:
                    h += 5
                if q < 16 and nn and i <= nn and j > nf + eh:
                    y += 6
                grid[sign * i, j] = add((x * sign, y, h))
        for i in range(nx):
            for j in range(ny):
                if nn <= i < nx and nf <= j < nf + eh and q >= 10:
                    continue
                if i < wm and ny - nb - mh <= j < ny - nb and q >= 14:
                    continue
                r = "temple"
                if j < nf:
                    r = "brow"
                elif j < nf + eh:
                    r = "orbit" if i >= nn else "nose"
                elif j < nf + eh + nc and i < nn:
                    r = "tip" if j >= nf + eh + nc // 2 else "nose"
                M.face([grid[sign * x, y] for x, y in rect(i, i + 1, j, j + 1)], r)
        if q >= 10:
            orbs.append(socket(M, add, grid, sign, nn, nx, nf, eh, ew, q, blink))
    if q >= 14:
        lippoints = lips_and_rim(M, grid, add, wm, ny, nb, mh, q, opening)
    # continuous rectangular edge loops to the rear of the head
    rim = rect(-nx, nx, 0, ny)
    front = [grid[i, j] for i, j in rim]
    prev = front
    nback = 3 if q < 18 else 6 if q < 24 else 8 if q < 32 else 11

    def backpos(i, j):
        u = i / nx
        v = j / ny * 2 - 1
        return np.array(
            [
                u * 84 * (1 - 0.22 * v * v),
                133 - 31 * u * u - 32 * v * v,
                126 + 93 * v * (1 - 0.18 * u * u),
            ]
        )

    def midpos(i, j, orig):
        u = i / nx
        v = j / ny * 2 - 1
        X, Y, H = orig
        if j == 0:
            return np.array([102 * u, 8, 1 + 49 * abs(u) ** 2.5])
        if j == ny:
            return np.array([86 * u, 8, 247 - 17 * u**4])
        z = mix(51, 227, clip((H - 48) / (max(field(nx, ny)[2], 210) - 48)))
        width = (
            117 * (1 - 0.14 * ((z - 126) / 96) ** 2)
            - 10 * ease((z - 188) / 44)
            - 4.2 * ease((z - 214) / 15)
        )
        return np.array([width * (1 if i > 0 else -1), 8, z])

    for k in range(1, nback + 1):
        a = k / nback
        row = []
        for v, (i, j) in zip(front, rim):
            p = np.array(M.V[v])
            b = backpos(i, j)
            mid = midpos(i, j, p)
            if a < 0.50:
                f = 2 * a
                r = mix(p, mid, sin(f * pi * 0.5))
                r[1] = mix(p[1], mid[1], f)
                r[0] = mix(p[0], mid[0], sin(f * pi * 0.5))
                if j == ny:
                    r[2] = mix(p[2], mid[2], sin(f * pi * 0.5))
                    if q < 12:
                        r[2] = p[2]
            else:
                f = 2 * (a - 0.5)
                r = mix(mid, b, 1 - cos(pi * f * 0.5))
                r[1] = mix(mid[1], b[1], sin(f * pi * 0.5))
            row.append(add(r))
        for l, (i, j) in enumerate(rim):
            m = (l + 1) % len(row)
            g = "temple" if k <= max(1, int(nback * 0.26)) else "skull"
            if j == ny and rim[m][1] == ny and k < nback * 0.5:
                if 11 <= q < 21:
                    continue
                g = "chin"
            M.face((prev[l], prev[m], row[m], row[l]), g)
        prev = row
    rear = {c: v for c, v in zip(rim, prev)}
    for j in range(1, ny):
        for i in range(-nx + 1, nx):
            rear[i, j] = add(backpos(i, j))
    for j in range(ny):
        for i in range(-nx, nx):
            M.face([rear[t] for t in rect(i, i + 1, j, j + 1)], "skull")
    if 11 <= q < 21:
        used = sorted(set(i for f in M.F for i in f))
        newid = {v: i for i, v in enumerate(used)}
        M.V = [M.V[i] for i in used]
        M.colors = [M.colors[i] for i in used]
        M.F = [tuple(newid[v] for v in f) for f in M.F]
        orbs = [[newid[v] for v in ring] for ring in orbs]
        lippoints = [newid[i] for i in lippoints]
    M.orbs = orbs
    M.lippoints = lippoints
    return M
