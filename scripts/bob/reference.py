"""Hand-plotted silhouettes from the front and lateral panels.
Coordinates are expressed in the setting sheet's image space for easy remeasurement.
X is relative to the face centre. Y corresponds to the horizontal profile coordinate.
"""

from pathlib import Path
import numpy as np
from starface.texture import png_rgb
from math import exp, cos, sin, pi

K = 280.85185 / 153.18


def H(z):
    return (z - 294.55) * K + 1.3962


def Z(h):
    return (h - 1.3962) / K + 294.55


def Y(y):
    return (y - 261.0) * K


def p3(x, y, z):
    return np.array([x * K, Y(y), H(z)])


def xyz(x, y, z):
    return (x * K * 0.01, Y(y) * 0.01, (140 - H(z)) * 0.01)


def hermite(x, pairs):
    # Smooth shape preserving interpolation, including flat points.
    u, v = np.array(pairs, float).T
    g = np.diff(v) / np.diff(u)
    m = np.zeros_like(v)
    m[0] = g[0]
    m[-1] = g[-1]
    for j in range(1, len(v) - 1):
        if g[j - 1] * g[j] > 0:
            m[j] = 2 / (1 / g[j - 1] + 1 / g[j])
    x = np.clip(x, u[0], u[-1])
    i = np.clip(np.searchsorted(u, x) - 1, 0, len(u) - 2)
    d = u[i + 1] - u[i]
    a = (x - u[i]) / d
    return (
        v[i]
        + (v[i + 1] - v[i]) * a * a * (3 - 2 * a)
        + d * a * (1 - a) * ((1 - a) * m[i] - a * m[i + 1])
    )


# Width is from centre to the skin boundary, excluding ears.
half = [
    (294.55, 0),
    (295, 7.9),
    (296, 14),
    (300, 24.5),
    (305, 33),
    (312, 41.5),
    (320, 48),
    (330, 52.9),
    (342, 55.45),
    (354, 56.0),
    (365, 55.4),
    (377, 54.1),
    (389, 52.2),
    (398, 49.2),
    (407, 46.1),
    (416, 42.5),
    (423, 38.15),
    (430, 31.4),
    (436, 23),
    (441, 14.2),
    (445, 6.7),
    (447.73, 0),
]
forward = [
    (294.55, 263),
    (295, 252),
    (298, 241),
    (304, 227.5),
    (315, 215.7),
    (327, 209),
    (341, 205.2),
    (352, 204.2),
    (364, 204.4),
    (374, 205.8),
    (384, 206),
    (393, 205),
    (398, 202),
    (402, 196),
    (404.6, 191.9),
    (406.5, 192.6),
    (410, 195.5),
    (415, 198.4),
    (419, 199.1),
    (422, 199),
    (424.4, 200.25),
    (426.7, 203.6),
    (429, 202.9),
    (431.1, 204.5),
    (435, 207.5),
    (440, 208.55),
    (444.2, 209.45),
    (447.73, 213),
]
rear = [
    (294.55, 263),
    (296, 277),
    (302, 292),
    (318, 311.8),
    (334, 322.4),
    (354, 327.5),
    (373, 328.7),
    (391, 326),
    (404, 321.4),
    (416, 313),
    (425, 301),
    (430, 285),
    (433, 268),
    (436, 249),
    (440, 233),
    (445, 221),
    (447.73, 213),
]


def eye_top(q):
    return hermite(
        q,
        [
            (13.35, 384.2),
            (15, 381.3),
            (19, 377.9),
            (23, 376.4),
            (28.4, 376),
            (33.9, 376.9),
            (38.7, 379.6),
            (42.1, 384.45),
        ],
    )


def eye_base(q):
    return hermite(
        q,
        [
            (13.35, 384.2),
            (15, 389.7),
            (19, 393.2),
            (23, 394.4),
            (31.7, 394.35),
            (36.8, 392.8),
            (40, 389.1),
            (42.1, 384.45),
        ],
    )


def iris_texture(path, side):
    # Concentric ink border, a small violet pupil, dark top glaze and bottom caustic.
    v, u = np.mgrid[-1:1:768j, -1:1:768j]
    r = np.hypot(u, v)
    phi = np.arctan2(v, u)
    tint = np.array(
        [
            [44, 34, 61],
            [74, 62, 104],
            [116, 101, 152],
            [150, 133, 187],
            [177, 151, 213],
            [165, 143, 196],
        ]
    )
    rgb = np.dstack([np.interp(v, [-1, -0.61, -0.14, 0.28, 0.75, 1], t) for t in tint.T])

    def paint(target, t):
        nonlocal rgb
        rgb += (np.asarray(target) - rgb) * np.clip(t, 0, 1)[:, :, None]

    rgb += (
        np.exp(-(((r - 0.61) / 0.25) ** 2))[:, :, None]
        * (np.cos(25 * phi + 1.3 * np.sin(5 * phi)) * 3.5 + 2 * np.cos(51 * phi + 0.6 * r))[:, :, None]
    )
    paint([207, 186, 246], np.exp(-(((r - 0.76) / 0.10) ** 2)) * np.clip(v * 0.65 + 0.2, 0, 1))
    q = np.hypot(u * 1.14, v - 0.005)
    paint([67, 55, 96], np.clip((0.39 - q) / 0.11, 0, 1) * 0.94)
    paint([43, 35, 61], np.clip((0.21 - q) / 0.10, 0, 1) * 0.65)
    paint([52, 37, 69], np.clip((r - 0.796) / 0.177, 0, 1) * 0.93)
    paint([221, 205, 247], 0.88 * np.exp(-(((u - 0.39) / 0.119) ** 2 + ((v - 0.49) / 0.085) ** 2)))
    paint([248, 235, 249], 0.44 * np.exp(-(((u + 0.50) / 0.064) ** 2 + ((v - 0.30) / 0.060) ** 2)))
    paint([169, 158, 212], np.exp(-(((u + 0.16) / 0.27) ** 2 + ((v - 0.71) / 0.045) ** 2)) * 0.5)
    png_rgb(path, np.clip(np.round(rgb), 0, 255).astype("uint8"))


def design(dest):
    dest.mkdir(exist_ok=True, parents=True)
    rows = np.linspace(294.55, 447.73, 620)
    w = hermite(rows, half)
    pts = {
        "head": {"rows": np.stack([H(rows), -K * w, K * w], axis=1)},
        "side_head": {
            "rows": np.stack([H(rows), Y(hermite(rows, forward)), Y(hermite(rows, rear))], axis=1)
        },
    }

    def box(x, z, u, h):
        return [float(min(x, u) * K), float(H(z)), float(max(x, u) * K), float(H(h))]

    def rgb(s):
        return list(bytes.fromhex(s))

    for side, s in [("L", 1), ("R", -1)]:
        u = np.linspace(13.35, 42.1, 212)
        pts["eye_" + side] = {
            "box": box(s * 13.35, 376, s * 42.1, 394.45),
            "columns": np.column_stack([u * s * K, H(eye_top(u)), H(eye_base(u))])[::s],
        }
        u = np.linspace(13.5, 43.5, 104)
        z = hermite(
            u,
            [(13.5, 361.9), (17, 360.26), (23.7, 359.78), (30.3, 360.33), (37, 362.1), (43.5, 364.55)],
        )
        pts["brow_" + side] = {
            "box": box(13.5 * s, 359.1, 43.5 * s, 364.7),
            "rgb": rgb("764340"),
            "columns": np.column_stack([u * K * s, H(z - 0.64), H(z + 0.64)])[::s],
        }
        pts["lash_" + side] = {"rgb": rgb("372638")}
        pts["ear_" + side] = {"box": box(s * 46.6, 378.55, s * 63.1, 413.2)}
        center = 25.15 * s
        pts["iris_" + side] = {"box": box(center - 8.18, 374.84, center + 8.18, 395.82)}
        pts["glint_" + side] = {
            "glints": [
                box(center - 5.95, 381.35, center - 3.48, 383.32),
                box(center + 4.4, 387.93, center + 5.56, 389.04),
            ]
        }
        iris_texture(dest / ("Iris_" + side + ".png"), side)
    u = np.linspace(-10.85, 10.85, 121)
    z = 425.34 - 0.94 * (u / 10.85) ** 2 - 0.39 * (u / 10.85) ** 6
    pts["mouth"] = {
        "box": box(-10.85, 423.9, 10.85, 425.5),
        "rgb": rgb("8a504c"),
        "columns": np.column_stack([u * K, H(z - 0.16), H(z + 0.16)]),
    }
    pts["nose"] = {"box": box(-0.6, 403.3, 0.7, 407.4), "rgb": rgb("b57668")}
    return {"canvas": [1344, 756], "parts": pts, "warnings": []}
