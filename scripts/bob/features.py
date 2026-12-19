"""Nasal surface and individual lip loops. Coordinates are in the drawing frame.
Run after section_fit.apply(). Keep the control cage, weights and rig editable.
"""

import bpy
import numpy as np
from reference import K, H
from registration import smooth
from section_fit import read, write, set_points
from mathutils.bvhtree import BVHTree


def rgb(code):
    v = np.array(list(bytes.fromhex(code))) / 255
    return np.append(np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4), 1)


def solid(mat, code):
    col = rgb(code)
    mat.diffuse_color = col
    next(n for n in mat.node_tree.nodes if n.type == "EMISSION").inputs[0].default_value = col


def nose(q):
    # Each row travels outward from the sagittal plane. A closely spaced group
    # above and below the apex sets the angle through the subdivision limit.
    rows = {
        11: [(0, 205.95, 387.7), (2.5, 206.35, 387.9), (5.15, 206.67, 388.1), (7.7, 207.02, 388.3)],
        12: [
            (0, 205.65, 392.36),
            (2.53, 205.98, 392.49),
            (5.15, 206.2, 392.76),
            (7.65, 206.57, 393.0),
        ],
        13: [
            (0, 204.66, 397.82),
            (2.36, 204.94, 397.89),
            (4.96, 205.44, 398.04),
            (7.82, 205.64, 398.21),
        ],
        14: [
            (0, 194.28, 403.31),
            (1.82, 195.37, 403.09),
            (4.46, 199.26, 402.09),
            (7.68, 202.54, 401.66),
        ],
        15: [
            (0, 190.64, 404.54),
            (1.72, 191.91, 404.54),
            (4.04, 195.53, 404.49),
            (7.22, 200.06, 404.92),
        ],
        16: [
            (0, 192.95, 407.15),
            (2.64, 194.34, 407.64),
            (5.46, 196.64, 408.29),
            (8.45, 199.72, 408.8),
        ],
    }
    for j, ring in rows.items():
        for m, co in enumerate(ring):
            q[j + 20 * m] = co
            if m:
                q[381 + j + 20 * m] = np.array(co) * [-1, 1, 1]
    for start, sign in [(0, 1), (381, -1)]:
        for i, (u, y, z) in {
            86: (13.9, 206.06, 398.57),
            87: (13.48, 205.16, 402),
            88: (12.57, 203.85, 405.48),
            89: (12.76, 201.76, 411.21),
        }.items():
            q[start + i] = [u * sign, y, z]


def lips(q, p):
    # Rim, lip roll, two support rings, and return loop. Only the lower lip
    # turns forward again below the crease, before easing under the mouth.
    ix = np.arange(36)
    faceup = (ix < 16) | (ix > 34)
    a = abs(p[926:962, 0]) / 10.85
    b = np.sqrt(np.maximum(0, 1 - a * a))
    crease = 425.19 - 1.00 * a**2 - 0.18 * a**6 + 0.06 * np.exp(-(((a - 0.34) / 0.21) ** 2))
    gap = (0.012 + 0.086 * np.exp(-(((a - 0.54) / 0.29) ** 2))) * b
    ids = 926 + ix
    q[ids, 0] *= 0.976
    q[ids, 2] = crease + np.where(faceup, -gap, gap)
    # Sweep the two commissures back into the cheek without turning the lip over.
    # Ring stations start at the upper midline and continue to the lower midline.
    zones = [
        (
            [
                197.34,
                197.61,
                198.54,
                200.25,
                201.18,
                202.30,
                203.68,
                205.21,
                206.63,
                208.09,
                209.44,
                210.74,
                211.08,
                210.69,
                209.88,
                209.05,
                208.57,
                208.17,
                208.03,
            ],
            [
                412.55,
                412.35,
                412.18,
                412.36,
                414.28,
                415.38,
                416.47,
                417.98,
                421.05,
                424.18,
                427.45,
                430.72,
                432.49,
                434,
                435.27,
                436.27,
                437.04,
                437.6,
                437.86,
            ],
        ),
        (
            [
                198.73,
                198.93,
                199.46,
                200.49,
                201.62,
                202.82,
                203.94,
                205.12,
                206.44,
                207.57,
                208.53,
                209.25,
                209.28,
                208.81,
                208.14,
                207.65,
                207.02,
                206.69,
                206.53,
            ],
            [
                416.63,
                416.62,
                416.59,
                416.62,
                417.14,
                417.84,
                418.86,
                420.05,
                422.02,
                424.21,
                426.81,
                429.18,
                430.44,
                431.36,
                432.12,
                432.78,
                433.31,
                433.55,
                433.67,
            ],
        ),
        (
            [
                199.01,
                199.19,
                199.81,
                200.71,
                201.76,
                202.96,
                204.06,
                205.18,
                206.15,
                207.05,
                207.56,
                207.63,
                207.03,
                206.05,
                204.87,
                203.79,
                203.08,
                202.62,
                202.47,
            ],
            [
                421.32,
                421.31,
                421.19,
                421.05,
                420.97,
                421.11,
                421.52,
                422.0,
                422.94,
                424.21,
                426.06,
                427.52,
                428.45,
                428.83,
                429.02,
                429.12,
                429.23,
                429.32,
                429.36,
            ],
        ),
        (
            [
                199.76,
                199.99,
                200.54,
                201.41,
                202.38,
                203.33,
                204.07,
                204.82,
                205.56,
                206.24,
                206.62,
                206.54,
                206.13,
                205.71,
                205.07,
                204.53,
                204.05,
                203.43,
                203.12,
            ],
            [
                424.58,
                424.33,
                423.95,
                423.69,
                423.55,
                423.37,
                423.16,
                423.09,
                423.4,
                424.11,
                425.38,
                426.14,
                426.67,
                427.04,
                427.27,
                427.39,
                427.12,
                426.51,
                426.10,
            ],
        ),
    ]
    for j, (ys, zs) in enumerate(zones):
        id0 = 782 + 36 * j
        t = np.arange(7, 26)
        for loop in [t, (14 - t) % 36]:
            q[id0 + loop, 1] = ys
            q[id0 + loop, 2] = zs
    ids = 926 + ix
    q[ids, 1] = np.where(faceup, 201.14 + 4.54 * a**1.74, 203.02 + 2.70 * a**1.89)
    # Local fit of the commissures. Keep both triangles in each quad facing
    # the same way at rest, smiling and with a depressed corner.
    adjust = np.array(
        [
            [
                [0.002, -0.005, 0.0],
                [0.001, -0.005, -0.0],
                [-0.009, 0.017, -0.002],
                [-0.04, 0.105, -0.004],
                [-0.058, 0.221, 0.012],
                [0.118, -0.124, 0.061],
                [0.055, -0.028, 0.025],
                [-0.014, 0.065, -0.004],
                [-0.021, 0.034, 0.002],
            ],
            [
                [0.01, 0.008, -0.02],
                [0.072, -0.074, 0.07],
                [0.106, -0.221, 0.345],
                [-0.259, -0.033, 0.412],
                [-0.803, 0.494, 0.304],
                [-0.102, -0.719, -0.012],
                [0.389, -0.861, 0.154],
                [0.251, -0.192, 0.133],
                [0.004, 0.09, -0.006],
            ],
            [
                [-0.0, 0.001, -0.0],
                [-0.011, -0.005, -0.007],
                [0.003, -0.037, -0.012],
                [0.053, 0.002, -0.019],
                [-0.108, 0.427, -0.107],
                [0.236, -0.195, 0.058],
                [-0.095, 0.013, 0.038],
                [-0.047, 0.055, 0.004],
                [0.0, 0.004, -0.0],
            ],
        ]
    )
    for j, change in enumerate(adjust):
        ix0 = 854 + 36 * j
        t = np.arange(12, 21)
        q[ix0 + t] += change
        q[ix0 + (14 - t) % 36] += change * [-1, 1, 1]
    ids = 926 + ix
    q[ids + 36] = q[ids] + [0, 1.35, 0]
    q[ids + 36, 2] += 0.04 * b * np.where(faceup, -1, 1)
    # Tuck the inner faces behind the upper vermilion. This keeps the
    # transition nearly closed in profile while retaining a real mouth.
    relief = np.exp(-((a / 0.53) ** 2))
    q[ids + 36, 1] += np.where(faceup, 0.66, 0.16) * relief
    q[ids + 36, 2] += np.where(faceup, 0.34, 0.44) * relief
    q[ids, 2] += 0.10 * relief
    # Roll the upper lip inward toward the palate. At rest the edge
    # shields the opening in profile. Jaw opening releases the roll.
    mid = np.maximum(0.0, 1 - a**2) ** 1.20 * faceup
    q[ids + 36, 1] += 2.02 * mid
    q[ids + 36, 2] -= 0.20 * relief * faceup
    q[ids + 72, 2] += 6.65 * mid
    q[ids + 72, 1] += 0.43 * mid
    q[ids, 1] += 0.32 * mid
    q[ids, 2] -= 0.10 * (1 - faceup) * b
    q[ids + 36, 2] -= 0.12 * (1 - faceup) * b
    lift = np.exp(-(((a - 0.685) / 0.29) ** 2)) * smooth((1.0 - a) / 0.23)
    q[ids, 1] -= np.where(faceup, 0.18, 1.18) * lift
    q[ids + 36, 1] -= np.where(faceup, 0.11, 1.10) * lift
    q[ids - 36, 1] -= np.where(faceup, 0.025, 0.39) * lift
    # Distinct open-mouth target: shallow upper bow, lower U, high corners.
    laugh = np.zeros_like(p)
    for j, mix in enumerate([0.04, 0.23, 0.51, 0.82, 1.0, 1.0, 0.78, 0.38, 0.14, 0.025]):
        ids = 782 + 36 * j + ix
        upper = np.interp(a, [0, 0.45, 0.70, 0.77, 0.92, 1], [1.50, 1.18, 0.72, 0.53, 0.02, -0.88])
        lower = np.interp(
            a, [0, 0.45, 0.70, 0.77, 0.92, 1], [-0.79, -0.58, -0.18, -0.12, -0.36, -0.88]
        )
        laugh[ids, 2] = mix * np.where(faceup, upper, lower)
        laugh[ids, 1] = mix * (0.45 + 0.42 * a * a)
        if j in (4, 5):
            laugh[ids, 0] = np.sign(p[ids, 0]) * 0.6 * a**4
    # Partial support on the new loops close to the open upper and lower rim.
    laugh[890:926, 2] += np.where(faceup, 0.35, -0.39) * b
    return laugh


def apply(head, groups, preview):
    p = read(head.data.vertices)
    q = p.copy()
    nose(q)
    delta = lips(q, p)
    moving = q - p
    mk = slice(782, 1142)

    def sculpt(tag, new, b):
        v = new + moving
        if tag == "Jaw open":
            v[mk] += (delta[mk] - moving[mk]) / 0.79
        return v

    set_points(head, sculpt)
    rig = next(ob for ob in bpy.context.scene.objects if ob.type == "ARMATURE")
    for side, sign in [("L", 1), ("R", -1)]:
        d = corner(q, sign)
        k = head.shape_key_add(name="Lip support." + side, from_mix=False)
        write(k.data, q + d)
        driver = k.driver_add("value").driver
        driver.type = "SCRIPTED"
        t = driver.variables.new()
        t.type = "TRANSFORMS"
        t.name = "corner"
        t.targets[0].id = rig
        t.targets[0].bone_target = "Corner." + side
        t.targets[0].transform_type = "LOC_Z"
        t.targets[0].transform_space = "LOCAL_SPACE"
        driver.expression = "max(0,min(1,-corner/0.175))"
    # Reduce the line width around the lip return and the hidden side of the
    # bridge. Same mask is used when exporting to glTF.
    group = head.vertex_groups.new(name="Contour weight")
    outline = next(m for m in head.modifiers if m.type == "SOLIDIFY")
    outline.vertex_group = group.name
    outline.thickness_vertex_group = 0.0
    f = np.ones(len(q))
    for i, (x, y, z) in enumerate(q):
        if 387 < z < 413 and abs(x) < 15 and y < 211:
            f[i] = 1 - (0.07 + 0.89 * smooth((abs(x) - 0.25) / 1.42)) * (
                1 - smooth((abs(x) - 7) / 8)
            ) * smooth((z - 389) / 8) * smooth((414 - z) / 5)
    for j, s in enumerate([0.95, 0.91, 0.78, 0.45, 0.32, 0.19, 0.18, 0.17, 0.16, 0.16]):
        sl = slice(782 + j * 36, 818 + j * 36)
        f[sl] = s
    f[1142] = 0.16
    for idx, w in enumerate(f):
        group.add([idx], float(max(0.065, w)), "REPLACE")
    head.data.update()
    bpy.context.view_layer.update()
    for o in groups[3].objects:
        if "唇角" in o.name:
            o.hide_render = True
            o.hide_viewport = True
    # Set the fine frontal nose accent directly on the subdivided tip.
    tree = BVHTree.FromObject(head, bpy.context.evaluated_depsgraph_get())

    def accent(key, p, b):
        arc = np.array(
            [
                (-0.24, 403.52, 0.009),
                (-0.34, 403.94, 0.089),
                (-0.41, 404.32, 0.159),
                (-0.44, 404.89, 0.211),
                (-0.43, 405.42, 0.23),
                (-0.35, 405.91, 0.194),
                (-0.24, 406.33, 0.128),
                (-0.10, 406.76, 0.066),
                (0.03, 407.19, 0.009),
            ]
        )
        x, z, w = arc.T
        angle = np.arange(10) * np.pi / 5
        x = (x[:, None] + w[:, None] * np.cos(angle)).ravel()
        z = np.repeat(z, 10)
        depths = []
        for xx, h in zip(x, z):
            pt = tree.ray_cast((xx * K * 0.01, -4, (140 - H(h)) * 0.01), (0, 1, 0))[0]
            depths.append(pt.y * 100 / K + 261)
        return np.column_stack([x, np.array(depths) - 0.113 + np.tile(0.021 * np.sin(angle), 9), z])

    for o in groups[3].objects:
        if "鼻尖" in o.name:
            set_points(o, accent)
            solid(o.data.materials[0], "b47e71")
            preview(o)
    for o in groups[4].objects:
        if "上齿" in o.name:

            def teeth(key, p, b):
                v = p.copy()
                v[:, 2] += 2.36 - 0.62 * (p[:, 0] / 18) ** 2
                v[:, 1] += 1.44 + 2.08 * (p[:, 0] / 18) ** 2
                return v

            set_points(o, teeth)
        elif "舌" in o.name:

            def tongue(key, p, b):
                v = p.copy()
                v[:, 0] *= 1.015
                v[:, 2] -= 0.26
                v[:, 1] += 0.56
                return v

            set_points(o, tongue)
            solid(o.data.materials[0], "eaa79c")
        preview(o)
    solid(head.data.materials[2], "9a6059")
    # Keep a small, warm blush on the tip in both hair display modes.
    for nm in ["Rose", "Rose bare"]:
        a = head.data.color_attributes[nm].data
        c = np.empty((len(a), 4), "f")
        a.foreach_get("color", c.ravel())
        x, y, h = q.T
        mask = (abs(x) < 12) & (y < 218) & (h > 394) & (h < 412)
        g = np.exp(-(((x - 0.6) / 2.46) ** 2) - ((h - 405.7) / 3.36) ** 2)
        c[mask, :3] = 1 - g[mask, None] * [0.044, 0.236, 0.213]
        a.foreach_set("color", c.ravel())
    head.data.update()
    preview(head)


def corner(q, sign):
    correct = np.zeros_like(q)
    for j, coeff in [(1, 0.58), (2, 0.98), (3, 1.0)]:
        ix = 782 + 36 * j + np.arange(36)
        x = q[ix, 0] * sign
        h = q[ix, 2]
        correct[ix, 2] = (
            coeff * smooth((x - 4.7) / 6.5) * smooth((19 - x) / 6.1) * smooth((h - 423.57) / 2.77)
        )
    return correct
