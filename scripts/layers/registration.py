"""Fit the same smooth field to the base cage, attachments, and each expression target.
Coordinates are x to camera right, y away from camera and h downwards from the crown.
"""

import numpy as np

TOP, BOTTOM = 1.3962, 282.24805
ROWS = np.linspace(TOP + 0.6, BOTTOM - 0.6, 280)


def smooth(x):
    t = np.clip(x, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def blur(x, r=3):
    w = np.hanning(2 * r + 3)[1:-1]
    return np.convolve(np.pad(x, r, mode="edge"), w / w.sum(), mode="valid")


def between(x, left, lo, hi, right):
    return smooth((x - left) / (lo - left)) * smooth((right - x) / (right - hi))


def remap(x, a, b, c, d):
    return (x - a) * (d - c) / (b - a) + c


def lerp(x, y, t):
    return x + (y - x) * t


def curve(x, arr):
    a = np.asarray(arr)
    return np.array([np.interp(x, a[:, 0], v) for v in a[:, 1:].T])


def bbox(p):
    return np.array([p[:, 0].min(), p[:, 2].min(), p[:, 0].max(), p[:, 2].max()])


def eye_lines(ring):
    # Split a consistent cyclic eye loop at the two canthi.
    p = ring[:, [0, 2]]
    p = np.roll(p, -np.argmin(p[:, 0]), axis=0)
    j = p[:, 0].argmax()
    a, b = p[: j + 1], np.vstack([p[j:], p[:1]])[::-1]
    if a[:, 1].mean() > b[:, 1].mean():
        a, b = b, a
    return a, b


def envelopes(F):
    """Exact horizontal intersections of the subdivided skin edges, excluding the ink shell."""
    import bpy

    mods = [m for m in F.modifiers if m.type == "SOLIDIFY"]
    states = [m.show_viewport for m in mods]
    for m in mods:
        m.show_viewport = False
    bpy.context.view_layer.update()
    m = F.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    p = np.empty((len(m.vertices), 3), "f")
    m.vertices.foreach_get("co", p.ravel())
    p = p.astype("d") * [100.0, 100.0, -100.0] + [0, 0, 140]
    ij = np.empty((len(m.edges), 2), "i")
    m.edges.foreach_get("vertices", ij.ravel())
    a, b = p[ij[:, 0]], p[ij[:, 1]]
    ia = np.searchsorted(ROWS, np.minimum(a[:, 2], b[:, 2]))
    ib = np.searchsorted(ROWS, np.maximum(a[:, 2], b[:, 2]))
    n = ib - ia
    k = np.repeat(np.arange(len(a)), n)
    j = np.arange(len(k)) + np.repeat(ia - n.cumsum() + n, n)
    t = (ROWS[j] - a[k, 2]) / (b[k, 2] - a[k, 2])
    xy = lerp(a[k, :2], b[k, :2], t[:, None])
    v = []
    for x in xy.T:
        lo = np.full(len(ROWS), np.inf)
        hi = -lo
        np.minimum.at(lo, j, x)
        np.maximum.at(hi, j, x)
        for arr in [lo, hi]:
            ok = np.isfinite(arr)
            v.append(np.interp(ROWS, ROWS[ok], arr[ok]))
    for m, enabled in zip(mods, states):
        m.show_viewport = enabled
    return np.array(v)


class Fit:
    def __init__(self, art, front, original):
        self.art = art
        self.parts = parts = art["parts"]
        self.src = front
        self.eyes = {}
        for s, side, off in [(1, "L", 310), (-1, "R", 691)]:
            ring = original[off : off + 30]
            self.eyes[side] = (
                bbox(ring),
                np.array(parts["eye_" + side]["box"]),
                eye_lines(ring),
                np.array(parts["eye_" + side]["columns"]),
            )
        eyes = np.mean([z[1] for z in self.eyes.values()], axis=0)
        self.mcols = mc = np.array(parts["mouth"]["columns"])
        mc[:, 1:] = np.mean(mc[:, 1:], axis=1, keepdims=True)
        mc[:, 1] = mc[:, 2] = blur(mc[:, 1], 3)
        self.mouth = mp = parts["mouth"]["box"]
        self.midx = (mp[0] + mp[2]) / 2
        self.midy = float(np.interp(self.midx, mc[:, 0], mc[:, 1]))
        tip = parts.get("nose", {}).get("box", [0.0, 229, 0.0, 233])
        brow = np.mean([parts.get("brow_" + s, {}).get("box", [0, 123, 0, 138])[1] for s in "LR"])
        self.h0 = np.array([TOP, 61, 123, 167.07, 205.95, 231.1, 255, BOTTOM])
        self.h1 = np.array(
            [
                TOP,
                61 + (brow - 123) * 0.22,
                brow,
                eyes[1],
                eyes[3],
                (tip[1] + tip[3]) / 2,
                self.midy,
                BOTTOM,
            ]
        )
        if np.min(np.diff(self.h1)) < 5:
            raise ValueError("眉眼、鼻底或闭嘴线高度重叠，请核对部件位置。鼻标记取鼻底的短线")
        self.hgrid = np.linspace(-30, 305, 1100)
        self.hvalues = blur(np.interp(self.hgrid, self.h0, self.h1), 12)
        self.hvalues[self.hgrid < 7] = self.hgrid[self.hgrid < 7]
        self.hvalues[self.hgrid > 278] = np.interp(
            np.minimum(282.24, self.hgrid[self.hgrid > 278]), self.h0, self.h1
        ) + np.maximum(0, self.hgrid[self.hgrid > 278] - 282.24)
        dest = self.z(ROWS)
        self.goal = np.vstack(
            [
                curve(ROWS, parts["head"]["rows"]),
                curve(ROWS, parts["side_head"]["rows"]) if "side_head" in parts else front[2:],
            ]
        )
        self.dx = np.array([blur(x, 5) for x in curve(dest, parts["head"]["rows"]) - front[:2]])
        self.dy = np.zeros((2, len(ROWS)))
        if "side_head" in parts:
            delta = curve(dest, parts["side_head"]["rows"]) - front[2:]
            self.dy[0] = np.clip(blur(delta[0], 5), -19, 19)
            self.dy[1] = np.clip(blur(delta[1], 11), -17, 17)
        self.tested_profile = "side_head" in parts
        # At the chin the front and back sections coalesce. Preserve translation
        # there instead of tapering back to the template's chin, which can cause
        # a hooked profile even when the measured rows above it fit well.
        self.chin_shift = 0.0
        if self.tested_profile:
            self.chin_shift = float(np.clip(np.median(delta[:, -4:].mean(axis=0)), -18, 18))
        # Broad changes in skull depth may reach the cheeks. The high-frequency
        # difference from this curve belongs to the centre of the nose or lips.
        self.plane = blur(self.dy[0], 29)
        self.profile_options = art.get("profile_options", {})
        self.radius_nose = float(self.profile_options.get("nose_radius", 30))
        self.radius_lip = float(self.profile_options.get("lip_radius", 43))
        if not (0 < self.radius_nose <= 100 and 0 < self.radius_lip <= 100):
            raise ValueError("局部影响半径必须在 0 到 100 个模板工作单位之间")

    def z(self, h):
        return np.interp(h, self.hgrid, self.hvalues)

    def depth(self, x, y, h):
        f, b = [np.interp(h, ROWS, u) for u in self.src[2:]]
        dl, dr = [np.interp(h, ROWS, u) for u in self.dy]
        alpha = smooth((y - f) / np.maximum(b - f, 2))
        low = np.interp(h, ROWS, self.plane)
        # h and x here are rest-template coordinates, before scale and remapping.
        nose = between(h, 195, 218, 235, 248)
        lip = between(h, 231, 248, 259, 274)
        radius = lerp(self.radius_nose, self.radius_lip, smooth((h - 234) / 15))
        u = np.abs(x) / radius
        local = 1 - smooth((u - 0.10) / 0.90)
        broad = lerp(dl, low, np.maximum(nose, lip))
        anterior = broad + local * (dl - broad)
        shift = lerp(anterior, dr, alpha)
        shift = lerp(shift, self.chin_shift, smooth((h - 277) / 6))
        return y + shift * smooth((h - 1) / 13)

    def warp(self, p, mode="all"):
        x, y, h = p.T
        u = np.abs(x)
        hh = self.z(h)
        right = x >= 0
        edge = np.where(right, np.interp(h, ROWS, self.src[1]), np.interp(h, ROWS, self.src[0]))
        off = np.where(right, np.interp(h, ROWS, self.dx[1]), np.interp(h, ROWS, self.dx[0]))
        xx = x + off * np.minimum(1.03, u / np.maximum(np.abs(edge), 12)) ** 2 * between(
            h, 1, 8, 275, 285
        )
        yy = self.depth(x, y, h)
        for s, side in [(1, "L"), (-1, "R")]:
            src, dst, (up, dn), cols = self.eyes[side]
            i = (s * x > 0) & (h > 126) & (h < 239) & (y < -18)
            if not i.any():
                continue
            x0 = x[i]
            aim = remap(x0, src[0], src[2], dst[0], dst[2])
            active = (
                between(u[i], 5, 28, 95, 114)
                * between(h[i], 126, 157, 208, 239)
                * smooth((-y[i] - 18) / 33)
            )
            if mode == "lash":
                active = np.ones_like(active)
            elif mode == "all" and len(p) in (2466, 2526):
                # Use the five true orbital support rings. Moving the outside grid with
                # the lid would pull the silhouette inward just below the ear.
                off = 310 if s == 1 else 691
                ids = np.nonzero(i)[0]
                t = np.floor_divide(ids - off, 30)
                inside = (ids >= off - 120) & (ids < off + 91)
                active = np.where(inside, np.clip(1 + t / 5, 0, 1), 0.0)
                active[(ids >= 2466)] = 1.0
            else:
                active *= smooth((-y[i] - 48) / 21)
            xx[i] = lerp(xx[i], aim, active)
            # Follow top and bottom arcs, attenuating unreliable samples near the sharp corners.
            norm = (x0 - src[0]) / (src[2] - src[0])
            a = np.interp(x0, up[:, 0], up[:, 1])
            b = np.interp(x0, dn[:, 0], dn[:, 1])
            ca, cb = curve(aim, cols)
            w = np.clip((h[i] - a) / np.maximum(b - a, 1), 0, 1)
            dh = lerp(ca - self.z(a), cb - self.z(b), w)
            hh[i] += np.clip(dh, -5, 5) * between(norm, -0.01, 0.13, 0.87, 1.01) * active
        m = between(h, 218, 240, 268, 283) * smooth((-y - 36) / 36) * smooth((54 - u) / 34)
        if mode == "oral":
            m = np.ones_like(h)
        mx = remap(x, -18, 18, self.mouth[0], self.mouth[2])
        # The lower back of the head is nearly horizontal in profile. Anchor this
        # part vertically, preventing very large forward steps for a tiny height error.
        if self.tested_profile and mode == "all":
            use = (ROWS > 201) & (ROWS < 277)
            o = np.interp(y, self.src[3, use][::-1], ROWS[use][::-1])
            d = np.interp(yy, self.goal[3, use][::-1], ROWS[use][::-1])
            hh += (
                np.clip(d - self.z(o), -6, 6)
                * smooth(1 - np.abs(h - o) / 29)
                * between(y, -67, -31, 64, 97)
                * smooth((110 - u) / 64)
            )
        xx = lerp(xx, mx, m)
        mp0 = 255 - 2.35 * np.minimum(1, (x / 18) ** 2)
        mp1 = np.interp(mx, self.mcols[:, 0], self.mcols[:, 1])
        hh += np.clip(mp1 - self.z(mp0), -4, 4) * m * between(h, 226, 247, 258, 275)
        return np.column_stack([xx, yy, hh])

    def attachment(self, p, base, key):
        # The ear keeps its thickness. The eyebrow is subsequently seated on the skin.
        if key not in self.parts:
            return self.warp(p)
        src = bbox(base)
        dst = self.parts[key]["box"]
        x, y, h = p.T
        xx = remap(x, src[0], src[2], dst[0], dst[2])
        hh = remap(h, src[1], src[3], dst[1], dst[3])
        if key.startswith("brow"):
            cols = self.parts[key]["columns"]
            # Retain the swept section as each ring centre moves to the painted arc.
            mid = np.mean(base[:, 2].reshape(-1, 8), 1).repeat(8)
            xx0 = remap(base[:, 0], src[0], src[2], dst[0], dst[2])
            hh = curve(xx0, cols).mean(0) + (h - mid)
        return np.column_stack([xx, self.depth(x, y, h), hh])
