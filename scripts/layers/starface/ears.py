"""从耳根向外耳轮、卷边、耳甲、耳垂折回。两侧分别有轻微位置微调。"""

from math import sin
from .core import Mesh, interp, mix


def auricle(sign, phase=10):
    M = Mesh(("L" if sign == 1 else "R") + "  |  耳廓", "ear")
    prof = [
        (0, -4, -23),
        (1, 6, -26),
        (2, 14, -22),
        (3, 16, -14),
        (4, 14, -5),
        (5, 10, 4),
        (6, 4, 15),
        (7, -3, 24),
        (8, -10, 27),
        (9, -15, 25),
        (10, -17, 18),
        (11, -17, 10),
        (12, -18, 0),
        (13, -17, -9),
        (14, -14, -16),
        (15, -10, -20),
        (16, -4, -23),
    ]
    N = 8 if phase < 3 else 12 if phase < 6 else 16
    levels = [
        (0.77, -8),
        (1, -3),
        (0.99, 1),
        (0.90, 4.3),
        (0.76, 4.6),
        (0.68, 1),
        (0.58, -1),
        (0.43, 1.8),
        (0.31, 1.0),
        (0.21, -3),
        (0.08, -4),
    ]
    if phase < 2:
        levels = [(0.9, -5), (0.96, 1), (0.64, 2)]
    elif phase < 4:
        levels = levels[:3] + [(0.68, 2.6), (0.30, 1)]
    elif phase < 6:
        levels = levels[:5] + [(0.55, 1.8), (0.33, 1)]
    elif phase < 8:
        levels = levels[:7] + [(0.4, -1)]
    prev = None
    for li, (scale, d) in enumerate(levels):
        row = []
        for k in range(N):
            u, v = interp(prof, k * 16 / N)
            u *= scale
            v *= scale
            if phase <= 2:
                u = mix(u, 15 * (1 if u > 0 else -1), 0.32)
            if phase < 5:
                v *= 0.83
            if li > 6:
                u += 3 * sin(v / 10 + 0.5)
            x = 113 + 0.48 * u - 0.075 * v + 0.92 * d
            y = -7 + 0.91 * u - 0.34 * d
            h = 185 + v * 1.06
            row.append(M.pt((x * sign, y, h)))
        if prev:
            M.bridge(prev, row, "ear" if li < 5 or li == 7 else "cavity")
        else:
            M.face(row[::-1])
        prev = row
    M.face(row, "cavity")
    return M
