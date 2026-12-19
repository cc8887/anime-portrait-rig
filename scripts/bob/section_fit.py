"""Make the skull and cheeks a single loft constrained from the front AND side.
All measurements in the setting sheet frame: X lateral, Y posterior, Z down.
The lip and eye loops keep their indexing, so expressions follow the resculpt.
"""

import numpy as np
from reference import K, H, hermite, half
from registration import smooth, lerp

# Height, temple/jaw apex, anterior plane excluding nose, occipital/underjaw
# envelope, flattening of the frontal arc. The chin turns underneath rather
# than tapering on a straight line all the way back to the ear.
sections = [
    (294.55, 263, 263, 263, 0.0),
    (295, 263, 253.8, 271.2, 0.0),
    (296, 263, 247.9, 277.3, 0.0),
    (298, 263, 240.1, 283.6, 0.015),
    (304, 263.3, 227.2, 296.3, 0.04),
    (315, 264, 215.5, 309.4, 0.08),
    (327, 264, 208.8, 318.7, 0.14),
    (341, 263, 205.0, 324.8, 0.196),
    (352, 262, 204.05, 327.6, 0.227),
    (364, 260, 204.25, 328.6, 0.25),
    (375, 257, 205.75, 328.7, 0.259),
    (384, 254, 206.05, 327.65, 0.260),
    (391, 251.8, 205.92, 326.1, 0.246),
    (398, 249.5, 205.07, 324.0, 0.203),
    (405, 247.5, 203.55, 321.6, 0.159),
    (411, 245.5, 201.4, 318.4, 0.127),
    (417, 242.6, 199.52, 313.4, 0.082),
    (421, 240.6, 199.42, 308.5, 0.056),
    (424, 238.8, 200.36, 303.5, 0.034),
    (427, 236.7, 202.85, 297, 0.012),
    (430, 234.3, 203.8, 288, 0.008),
    (433, 231.45, 206.15, 274.7, 0.0),
    (436, 227.65, 208.0, 257.5, 0.0),
    (439, 224.5, 208.7, 247.6, 0.0),
    (441.7, 221.25, 209.0, 240.3, 0.0),
    (444, 218.95, 209.54, 232.55, 0.0),
    (446, 216.8, 210.2, 225.45, 0.0),
    (447.15, 215.25, 211.3, 219.95, 0.0),
    (447.86, 213.6, 213.6, 213.6, 0.0),
]
t = np.arange(293, 450, 0.025)
tp = np.array(sections)
M, F, B, C = (hermite(t, list(zip(tp[:, 0], v))) for v in tp[:, 1:].T)
ws = list(half[:-3]) + [(438, 19.85), (441, 14.43), (445, 6.6), (447, 3.3), (447.86, 0)]
W = np.sqrt(np.maximum(hermite(t, [(a, b * b) for a, b in ws]), 0))
# Factor in the shortening of the subdivision limit surface.
W += smooth((t - 295) / 5) * smooth((447.9 - t) / 4) * (0.18 + 0.17 * smooth((t - 410) / 24))


def sample(z, a):
    return np.interp(z, t, a)


def curve(u, z):
    w, m, c = (sample(z, i) for i in (W, M, C))
    r = np.minimum((u / np.maximum(w, 0.1)) ** 2, 0.99999)
    return m - (m - sample(z, F)) * np.sqrt(1 - r) * (1 + c * r)


def field(p):
    x, y, z = p.T
    zz = np.clip(z, 294.69, 447.62)
    w, m, c, f, b = (sample(zz, i) for i in (W, M, C, F, B))
    # Use signed distances near the poles to avoid arcs folding over the crown.
    u = np.minimum((x / w) ** 2, 1.3)
    scale = np.where(y < m, (m - f) * (1 + c * u), b - m)
    g = x * x + ((y - m) * w / scale) ** 2 - w * w
    return np.where(
        z < 294.69, g + (294.69 - z) * 141, np.where(z > 447.62, g + (z - 447.62) * 12, g)
    )


def closest(p, iterations):
    p = p.copy()
    for _ in range(iterations):
        grad = np.array([(field(p + d) - field(p - d)) / 0.04 for d in np.eye(3) * 0.02]).T
        p -= grad * (field(p) / np.maximum((grad * grad).sum(axis=1), 1))[:, None]
    return p


def sphere(p, edges):
    """Slide free points tangentially on a variable elliptical cross-section.
    This prevents the bridge and the seams of the face patch from stamping a
    second profile onto the cheek, earlobe or posterior vault.
    """
    x, y, z = p.T.copy()
    u = abs(x)
    ix = np.arange(len(p))
    face = (ix < 190) | ((ix >= 401) & (ix < 571))
    loft = (ix >= 1143) & (ix < 2466)
    weight = np.maximum(smooth((u - 29) / 20), smooth((343 - z) / 23))
    weight = np.maximum(weight, smooth((z - 436) / 9) * smooth((u - 6) / 12))
    weight = np.maximum(weight, smooth((y - 210) / 13) * smooth((z - 428) / 8))
    weight[loft] = 1
    weight[~(face | loft)] = 0
    q = p.copy()
    # Redistribute the underside before relaxing the ring spacing.
    q[loft, 2] += (
        smooth((z[loft] - 378) / 43)
        * (1 - smooth((y[loft] - 287) / 39))
        * (4 + 7 * smooth((y[loft] - 223) / 48))
    )
    q[face, 1] = curve(u[face], z[face])
    q[face, 1] = lerp(q[face, 1], y[face], smooth((u[face] - 29) / 12))
    q[face, 1] += np.where((z[face] > 400) & (z[face] < 430), 3 * smooth((u[face] - 30) / 15), 0)
    ids = np.where(weight > 0)[0]
    q[ids] = closest(q[ids], 7)
    # The front-facing grid and the posterior dome are connected continuously.
    inside = face | loft
    edge = edges[inside[edges].all(axis=1)]
    a, b = np.concatenate([edge, edge[:, ::-1]]).T
    cnt = np.bincount(a, minlength=len(p))[ids, None]
    lock = np.zeros(len(p))
    for off in [0, 381]:
        lock[
            off
            + np.array(
                [
                    65,
                    85,
                    98,
                    111,
                    124,
                    140,
                    156,
                    172,
                    180,
                    157,
                    141,
                    125,
                    112,
                    99,
                    86,
                    73,
                    72,
                    71,
                    70,
                    69,
                    68,
                    67,
                    66,
                ]
            )
        ] = 0.98
        lock[off + np.arange(173, 180)] = 0.78
        lock[off + np.arange(128, 133)] = 0.90
    damp = weight[ids, None] * (1 - lock[ids, None])
    for _ in range(22):
        mean = (
            np.column_stack([np.bincount(a, weights=v[b], minlength=len(p)) for v in q.T])[ids]
            / cnt
        )
        q[ids] = closest(q[ids] + 0.36 * damp * (mean - q[ids]), 2)
    # Establish stable frontal rows where the mouth and nose join the cheeks.
    q[face & (weight == 0), 1] = curve(u[face & (weight == 0)], z[face & (weight == 0)])
    return q


def eye(u, z):
    return 209.18 + 0.00752 * u * u + 0.0049 * (z - 385.5) ** 2


def refine(p, edges):
    q = sphere(p, edges)
    # Refine the bridge and tip locally. Control points compensate for CC rounding.
    x, y, z = q.T
    u = np.abs(x)
    mask = np.r_[np.arange(190), np.arange(401, 571)]
    ns = mask[(z[mask] >= 380) & (z[mask] <= 414) & (u[mask] < 15)]
    h = z[ns]
    off = hermite(
        h,
        [
            (380, 0),
            (386, 0.22),
            (392.1, 0.68),
            (396.6, 2.25),
            (400.28, 5.4),
            (403.9, 14.68),
            (409.5, 6.85),
            (414, 3.1),
        ],
    )
    sig = hermite(h, [(380, 5), (395, 6.3), (403.9, 5.9), (409.5, 8.2), (414, 10.3)])
    q[ns, 1] -= off * np.exp(-((u[ns] / sig) ** 2))
    tip = ns[(h >= 403.3) & (h < 404.1)]
    q[tip, 2] += 0.97 * np.exp(-((u[tip] / 6) ** 2))
    for off, sign in [(0, 1), (381, -1)]:
        q[76 + off] = [8.6 * sign, 201.3, 409.4]
        q[88 + off] = [13.1 * sign, 204.4, 405.7]
        q[89 + off] = [13.3 * sign, 202.05, 410.86]
    # Keep a small round chin pad where the jaw turns under.
    for side in (0, 381):
        for j in range(4):
            if j == 0 and side:
                continue
            a = side + 20 * j
            q[a + 17 : a + 20, 1:] = [
                (208.65 + 0.153 * j * j, 440.75 - 0.226 * j * j),
                (209.05 + 0.200 * j * j, 445.38 - 0.254 * j * j),
                (212.46 + 0.285 * j * j, 448.77 - 0.432 * j**1.97),
            ]
    # Keep the chin round between both projections.
    # Smooth the footprint at the turn of the mandible in three-quarter views.
    for off, sign in [(0, 1), (381, -1)]:
        for idx, val in {
            77: (9.64, 210.03, 438.97),
            78: (9.18, 211.74, 442.69),
            79: (8.66, 215.55, 444.85),
            90: (13.15, 211.64, 437.47),
            91: (13.74, 214.44, 440.06),
            92: (13.72, 219.16, 441.93),
            103: (16.8, 213.24, 435.71),
            104: (17.54, 216.89, 437.96),
            105: (17.95, 222.07, 439.44),
            116: (20.02, 214.26, 434.17),
            117: (21.31, 219.01, 436.1),
            118: (21.94, 225.18, 437.08),
        }.items():
            q[off + idx] = np.array(val) * [sign, 1, 1]
    # Lip phasing is specific to each ring. At the seam the lower lip sits
    # fractionally behind the upper lip so the smile reads in profile too.
    for j, (a, b) in enumerate(
        [(197.31, 208.38), (198.52, 207.54), (199.16, 204.04), (198.54, 202.96), (200.97, 202.64)]
    ):
        ids = np.arange(782 + 36 * j, 818 + 36 * j)
        cx = u[ids]
        d = curve(cx, z[ids])
        ttop = (np.arange(36) < 16) | (np.arange(36) > 34)
        if j >= 3:
            lipa = a + 0.041 * cx**2
            lipb = b + 0.028 * cx**2
        else:
            lipa = a + (0.016 + 0.004 * j) * cx**2
            lipb = b + (0.009 + 0.0035 * j) * cx**2
        wt = 1 - smooth((cx - 7) / 14)
        val = lerp(d, np.where(ttop, lipa, lipb), wt)
        if j == 4:
            val = lerp(val, 200.74 + 0.04 * cx**2, smooth((cx - 6) / 4.9))
        q[ids, 1] = val
    # Follow the lip rim into the mouth. No change in cavity connectivity.
    q[962:998, 1] = q[926:962, 1] + 1.31
    q[998:1034, 1] += 1.8
    # Blend from the outer orbital ring to a compact corneal arc. The eye
    # white and iris are recessed by independent, small, consistent amounts.
    for j, k in [(310, 2466), (691, 2496)]:
        inner = np.arange(j, j + 30)
        outer = []
        for i in inner - 120:
            v = edges[(edges == i).any(axis=1)].ravel()
            outer.append(v[v < j - 120][0])
        outer = np.array(outer)
        for level in range(1, 6):
            g = level / 5
            ids = inner - 30 * (5 - level)
            q[ids] = lerp(q[outer], q[inner], g)
            r = q[ids]
            plane = curve(abs(r[:, 0]), r[:, 2])
            inset = eye(abs(r[:, 0]), r[:, 2])
            q[ids, 1] = lerp(plane, inset, smooth(g)) - 0.28 * np.sin(g * np.pi)
        q[k : k + 30] = q[inner] + [0, 2.1, 0]
        ids = np.arange(j + 30, j + 91)
        q[ids, 1] = eye(u[ids], z[ids]) + 2.20
    return q


def read(block):
    a = np.empty((len(block), 3), "f")
    block.foreach_get("co", a.ravel())
    return (a.astype("d") * [100.0, 100.0, -100.0] + [0, 0, 140 - 1.3962]) / K + [0, 261, 294.55]


def write(block, p):
    q = (p - [0, 261, 294.55]) * [K, K, -K] + [0, 0, 140 - 1.3962]
    block.foreach_set("co", np.ascontiguousarray(q * 0.01, "f").ravel())


def set_points(o, fn):
    base = read(o.data.vertices)
    write(o.data.vertices, fn("Basis", base, base))
    if o.data.shape_keys:
        for k in o.data.shape_keys.key_blocks:
            write(k.data, fn(k.name, read(k.data), base))
    o.data.update()


def depth_targets(tag, p, base, q):
    d = p - base
    if tag.startswith("Lid") or tag.startswith("Lower lid"):
        j, k = (310, 2466) if tag.endswith(".L") else (691, 2496)
        for a, n in [(j - 120, 211), (k, 30)]:
            ix = np.arange(a, a + n)
            strength = np.clip(((ix - j) // 30 + 5) / 5, 0, 1)
            # Roll the upper and lower lids over the same cornea.
            d[ix, 1] = strength * (eye(q[ix, 0], q[ix, 2] + d[ix, 2]) - eye(q[ix, 0], q[ix, 2]))
            if tag.startswith("Lower lid"):
                d[ix, 1] -= 0.11 * strength
    if tag in ("Funnel", "Jaw open", "Teeth spread", "Width", "Lip roll", "Vowel O", "Mouth purse"):
        for j in range(10):
            ids = np.arange(782, 818) + 36 * j
            factor = [0.13, 0.34, 0.57, 0.8, 1.0, 1.0, 0.83, 0.49, 0.18, 0.03][j]
            if tag == "Jaw open":
                k = np.arange(36)
                up = (k < 16) | (k > 34)
                a = np.minimum(abs(base[926:962, 0]) / 10.85, 1)
                d[ids, 1] = factor * (np.where(up, -0.65, 1.75) * (1 - a * a) + 0.4 * a * a)
            if tag == "Width":
                d[ids, 1] = 1.52 * factor * (abs(base[926:962, 0]) / 10.85) ** 2
    return q + d


def apply(head, groups, preview):
    import bpy
    from mathutils.bvhtree import BVHTree

    base = read(head.data.vertices)
    edges = np.array([e.vertices[:] for e in head.data.edges])
    q = refine(base, edges)
    set_points(head, lambda key, p, b: depth_targets(key, p, b, q))
    # Widen the support of the lip corners into the two neighbouring rings.
    # Keep the weights normalized and the original jaw contribution intact.
    for j, amount in enumerate([0.18, 0.40, 0.65, 0.875, 1.0, 1.0, 0.84]):
        for i in range(36):
            idx = 782 + 36 * j + i
            a = base[926 + i, 0] / 10.85
            if abs(a) < 0.001:
                continue
            w = min(1.0, abs(a)) ** 2.15 * amount
            corner = head.vertex_groups["DEF.Corner." + ("L" if a > 0 else "R")]
            if j in (4, 5):
                w *= 0.962
            jaw = next(
                (
                    g.weight
                    for g in head.data.vertices[idx].groups
                    if g.group == head.vertex_groups["DEF.Jaw"].index
                ),
                0.0,
            )
            w = min(w, 1.0 - jaw)
            corner.add([idx], w, "REPLACE")
            head.vertex_groups["DEF.Head"].add([idx], 1.0 - jaw - w, "REPLACE")
    # Paint a soft gradient under the cheek instead of a crease at ear height.
    u, y, z = q.T
    mandible = (
        smooth((y - 221) / 30)
        * smooth((z - 435 + 0.453 * (y - 231)) / 12)
        * smooth((z - 393) / 21)
        * smooth((315 - y) / 41)
    )
    for name in ("Rose", "Rose bare"):
        attr = head.data.color_attributes[name].data
        paint = np.empty((len(q), 4), "f")
        attr.foreach_get("color", paint.ravel())
        paint[:, :3] *= 1 - mandible[:, None] * [0.063, 0.206, 0.202]
        attr.foreach_set("color", paint.ravel())
    head.data.update()
    bpy.context.view_layer.update()
    tree = BVHTree.FromObject(head, bpy.context.evaluated_depsgraph_get())

    def surface(x, z):
        pt = tree.ray_cast((x * K * 0.01, -4, (140 - H(z)) * 0.01), (0, 1, 0))[0]
        return pt.y * 100 / K + 261 if pt else curve(abs(x), z)

    for o in groups[4].objects:
        if "下齿" in o.name:

            def arch(key, p, b):
                # Keep the lower molars under the cheek through the jaw arc.
                q = p.copy()
                q[:, 0] *= 0.68
                q[:, 2] -= 1.8 + 2.85 * (abs(p[:, 0]) / 20) ** 2
                return q

            set_points(o, arch)
            preview(o)
    for o in groups[1].objects:
        if o == head:
            continue
        set_points(o, auricle)
        ear_paint(o)
        o.data.update()
        preview(o)
    for o in groups[2].objects:

        def iris(key, p, b):
            v = p.copy()
            dx, dz = {
                "Left": (-12.4, 0),
                "Right": (12.4, 0),
                "Up": (0, -7.8),
                "Down": (0, 7.8),
                "Basis": (0, 0),
            }[key]
            if "iris" in o.name:
                rad = ((abs(p[:, 0]) - 25.15) / 8.18) ** 2 + ((p[:, 2] - 385.33) / 10.49) ** 2
                depth = 0.94 + 0.12 * rad
            else:
                depth = 0.61 + 0.13 * (p[:, 1] - p[:, 1].mean())
            v[:, 1] = eye(p[:, 0] + dx / K, p[:, 2] + dz / K) + depth
            return v

        set_points(o, iris)
        preview(o)
    for o in groups[3].objects:
        if o.hide_render:
            continue

        def line(key, p, b):
            v = p.copy()
            x, y, z = p.T
            u = abs(x)
            if "鼻" in o.name or "柳眉" in o.name:
                sides = 10 if "鼻" in o.name else 8
                strip = b.reshape(-1, sides, 3)
                center = strip.mean(1)
                depth = np.repeat([surface(x0, z0) for x0, _, z0 in center], sides)
                v[:, 1] = (
                    depth
                    - (0.135 if sides == 10 else 0.46)
                    + (b[:, 1] - center[:, 1].repeat(sides)) * 0.48
                )
            elif "唇角" in o.name:
                v[:, 1] = 200.54 + 0.039 * u * u + (0.35 * (y - y.mean()))
                if key == "Tuck":
                    v[:, 1] += 6
            else:
                # Each lash follows the moving outer lid, including its wing.
                dz = z - z.reshape(-1, 8).mean(1).repeat(8)
                depth = y - y.reshape(-1, 8).mean(1).repeat(8)
                offset = 0.89
                if "双眼皮" in o.name:
                    offset = 1.95
                if "下" in o.name:
                    offset = 0.44
                if key == "Close":
                    offset += 0.44
                v[:, 1] = eye(x, z) - offset + depth * 0.42 - 0.06 * dz
                if "飞翘" in o.name or "燕尾" in o.name:
                    v[:, 1] -= 2.15 * smooth((u - 41.5) / 5)
            return v

        set_points(o, line)
        preview(o)
    preview(head)


def auricle(tag, v, base):
    # Cartilage is modelled as two irregular sweeps around the bowl.
    rim = np.array(
        [
            (264.2, 380.9),
            (270.6, 378.1),
            (276.9, 379.3),
            (279.35, 384.6),
            (279.25, 391.2),
            (277.0, 397.6),
            (273.4, 403.2),
            (268.2, 408.2),
            (265.1, 412.0),
            (260.45, 413.5),
            (257.5, 410.8),
            (257.6, 405.2),
            (258.6, 400.6),
            (257.9, 393.7),
            (258.6, 388.5),
            (260.81, 384.3),
        ]
    )
    concha = np.array(
        [
            (265.7, 391.3),
            (267.7, 389.15),
            (270.1, 388.6),
            (272.35, 390.4),
            (271.2, 393.0),
            (268.3, 396.05),
            (268.3, 399.4),
            (267.6, 401.8),
            (265.5, 404.3),
            (263.5, 404.8),
            (262.5, 402.7),
            (264.09, 399.0),
            (264.7, 396.6),
            (263.52, 395.0),
            (263.1, 393.5),
            (264.3, 392.2),
        ]
    )
    rows = []
    sign = np.sign(base[:, 0].mean())
    for i, (r, d) in enumerate(
        [
            (0.71, -12.3),
            (0.979, -3.25),
            (1, 0.42),
            (0.91, 2.8),
            (0.822, 3.06),
            (0.739, 0.57),
            (0.681, 0.14),
            (0.561, 2.65),
            (0.40, 1.4),
            (0.32, -0.82),
            (0.14, -2.5),
        ]
    ):
        row = (rim - [267.5, 395]) * r + [267.5, 395]
        goal = (concha - [266.5, 396.1]) * r / 0.48 + [266.5, 396.1]
        t = [0, 0, 0, 0.03, 0.094, 0.23, 0.42, 0.65, 0.87, 0.93, 1][i]
        y, z = lerp(row, goal, t).T
        x = 53.9 + 0.555 * (y - 267) - 0.134 * (z - 395) + d
        if i in [3, 4, 5, 6]:
            x[11:15] += [0.24, 1.24, 1.51, 0.21]
            y[11:15] += [0, 0.16, 0.51, 0.14]
        rows.append(np.stack([sign * x, y, z], axis=1))
    return np.concatenate(rows)


def ear_paint(o):
    # Continuous shading across the sculpted helix, antihelix, tragus and bowl.
    row = np.array(
        [
            [235, 191, 180],
            [240, 204, 192],
            [250, 222, 205],
            [255, 232, 213],
            [254, 229, 210],
            [192, 127, 116],
            [220, 167, 151],
            [255, 225, 204],
            [248, 211, 191],
            [198, 135, 122],
            [207, 149, 134],
        ],
        float,
    )
    colors = np.repeat(row[:, None, :], 16, 1)
    colors[5:7, 7:13] = [246, 211, 192]
    colors[5:7, 6] = [238, 200, 186]
    colors[4:7, 9:12] = [249, 219, 202]
    colors[7, 9:13] = [238, 196, 178]
    colors[7, 0:4] = [236, 194, 173]
    colors[8:10, 3:6] = [231, 186, 169]
    colors[9:11, 0:3] = [185, 124, 115]
    colors[6:8, 13:15] = [225, 173, 157]
    values = np.ones((len(o.data.vertices), 4), "f")
    values[:, :3] = ((colors.reshape(-1, 3) / 255 + 0.055) / 1.055) ** 2.4
    mat = o.data.materials[0].copy()
    mat.name = "耳轮与耳甲  |  " + o.name[0]
    node = mat.node_tree
    vtx = node.nodes.new("ShaderNodeVertexColor")
    vtx.layer_name = "Rose"
    vtx.location = (-230, -80)
    em = next(n for n in node.nodes if n.type == "EMISSION")
    node.links.new(vtx.outputs["Color"], em.inputs[0])
    o.data.materials[0] = mat
    for poly in o.data.polygons:
        poly.material_index = 0
    a = o.data.color_attributes.get("Rose") or o.data.color_attributes.new(
        name="Rose", type="FLOAT_COLOR", domain="POINT"
    )
    a.data.foreach_set("color", values.ravel())
