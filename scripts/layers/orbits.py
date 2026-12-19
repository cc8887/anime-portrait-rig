"""Rebuild the five orbital rings and put the moving pieces on the same arc.

For the bundled topology only. Coefficients are starting proportions, calibrated
from the current eye apertures, upper face depth, and width, not a fixed sheet.
"""

import numpy as np
from registration import ROWS, lerp, smooth


def fair_cheeks(q, center, width, mouth):
    """Fit gently curved patches across the seam of the front grid and skull loft.

    Work only on the template's lateral cheek. The eye boundary, nose, lip,
    facial midline and under-jaw contour are anchors. A local quadratic fit
    removes row-to-row differences without flattening the entire cheek.
    """
    atlas = np.r_[0:190, 401:571, 782:818, 1143:2466]
    x, y, h = q[atlas].T
    side = np.abs(x) / width
    weight = smooth((side - 0.085) / 0.125) * (1 - smooth((side - 0.43) / 0.065))
    weight *= smooth((h - center + 9) / 30) * (1 - smooth((h - mouth + 9) / 19))
    weight *= 1 - smooth((y + 46) / 40)
    fixed = q[atlas].copy()
    for _ in range(3):
        surface = q[atlas].copy()
        for i in np.flatnonzero(weight > 0.001):
            d = surface - surface[i]
            distance = np.linalg.norm(d, axis=1) / np.clip(0.189 * width, 30, 48)
            local = distance < 1
            if local.sum() < 10:
                continue
            w = (1 - distance[local] ** 2) ** 2
            a = d[local]
            axes = np.linalg.eigh((a * w[:, None]).T @ a)[1]
            n = axes[:, 0]
            z, u, v = (a @ axes).T
            design = np.column_stack([np.ones_like(u), u, v, u * u, u * v, v * v])
            coef, _, rank, _ = np.linalg.lstsq(design * w[:, None], z * w, rcond=1e-6)
            if rank < 6:
                continue
            trial = surface[i] + n * np.clip(coef[0], -2, 2) * weight[i]
            change = trial - fixed[i]
            q[atlas[i]] = fixed[i] + change * min(1.0, 3.4 / max(1.0e-6, np.linalg.norm(change)))


def refit(fit, face, collections, plain, coords, write):
    base = plain(face)
    assert base.shape == (2526, 3)
    edges = np.array([e.vertices[:] for e in face.data.edges])
    dst = np.mean([e[1] for e in fit.eyes.values()], axis=0)
    top, bottom = dst[1], dst[3]
    center = (top + bottom) * 0.5
    width = np.interp(center, ROWS, fit.goal[1] - fit.goal[0])
    lateral = 217 / max(width, 100)
    origin = np.median(np.interp(np.linspace(top - 9, top + 4, 11), ROWS, fit.goal[2])) + 0.8
    amount = float(fit.profile_options.get("cornea_offset", 0))

    def eye(x, h):
        return origin + amount + 0.00343 * lateral * x * x + 0.0024 * (h - center) ** 2

    def apply(o, fn):
        b = plain(o)
        write(o.data.vertices, fn("Basis", b, b))
        if o.data.shape_keys:
            for k in o.data.shape_keys.key_blocks:
                write(k.data, fn(k.name, coords(k.data), b))
        o.data.update()

    q = base.copy()
    # Establish an independent cheek arc between the orbit and mouth.
    # Neither the nasal extremum nor the lip seam defines this plane.
    cheek = np.r_[np.arange(0, 190), np.arange(401, 571)]
    x, y, h = q[cheek].T
    u = np.abs(x)
    face_at_mouth = np.interp(fit.midy - 10, ROWS, fit.goal[2])
    blend = smooth((h - bottom + 2) / max(fit.midy - bottom, 10))
    plane = lerp(origin - 1.35, face_at_mouth, blend) + 0.00357 * lateral * x * x
    mask = smooth((u - 10) / 19) * (1 - smooth((u - 0.26 * width) / (0.17 * width)))
    mask *= smooth((h - center) / 10) * (1 - smooth((h - fit.midy + 22) / 24))
    q[cheek, 1] += mask * np.clip(plane - y, -7, 7)
    fair_cheeks(q, center, width, fit.midy)
    for j, k in [(310, 2466), (691, 2496)]:
        inner = j + np.arange(30)
        outer = []
        for cur in inner - 120:
            v = edges[(edges == cur).any(axis=1)].ravel()
            outer.append(v[v < j - 120][0])
        outer = np.array(outer)
        q[inner, 1] = eye(q[inner, 0], q[inner, 2])
        for level in range(1, 5):
            g = level / 5
            ix = inner - 30 * (5 - level)
            q[ix] = lerp(q[outer], q[inner], g)
            q[ix, 1] -= 0.56 * np.sin(np.pi * g)
        q[k : k + 30] = q[inner] + [0, 3.8, 0]
        ids = np.arange(j + 30, j + 91)
        q[ids, 1] = eye(q[ids, 0], q[ids, 2]) + 4.05

    def head(key, p, b):
        d = p - b
        if key.startswith(("Lid seal.", "Lower lid.")):
            j, k = (310, 2466) if key.endswith(".L") else (691, 2496)
            for first, n in [(j - 120, 211), (k, 30)]:
                ix = first + np.arange(n)
                g = np.clip(((ix - j) // 30 + 5) / 5, 0, 1)
                x, h = q[ix, 0], q[ix, 2]
                d[ix, 1] = g * (eye(x, h + d[ix, 2]) - eye(x, h))
                if key.startswith("Lower lid."):
                    d[ix, 1] -= 0.18 * g
        return q + d

    apply(face, head)
    for ob in collections[2].objects:

        def cap(key, p, b):
            dx, dh = {
                "Basis": (0, 0),
                "Right": (12.4, 0),
                "Left": (-12.4, 0),
                "Up": (0, -7.8),
                "Down": (0, 7.8),
            }[key]
            v = p.copy()
            offset = 1.78 if "iris" in ob.name else 1.12
            v[:, 1] = eye(p[:, 0] + dx, p[:, 2] + dh) + offset
            return v

        apply(ob, cap)
    for ob in collections[3].objects:
        if ob.hide_render or any(s in ob.name for s in ["眉", "唇角", "鼻"]):
            continue

        def lash(key, p, b):
            v = p.copy()
            x, y, h = p.T
            dh = h - h.reshape(-1, 8).mean(axis=1).repeat(8)
            dy = y - y.reshape(-1, 8).mean(axis=1).repeat(8)
            offset = 3.4 if "双眼皮" in ob.name else (0.9 if "下" in ob.name else 1.85)
            if key == "Close":
                offset += 0.88
            v[:, 1] = eye(x, h) - offset + 0.42 * dy - 0.06 * dh
            if "飞翘" in ob.name or "燕尾" in ob.name:
                v[:, 1] -= 4 * smooth((abs(x) - 0.34 * width) / (0.06 * width))
            return v

        apply(ob, lash)
