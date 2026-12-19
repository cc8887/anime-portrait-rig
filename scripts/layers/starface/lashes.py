"""上睫与眼尾、内钩、墨线、下睫与下睑，可通过 step 查看构造顺序。"""

from .core import mix, prism, stroke
from .paint import ink, lashmat
from .brows import add_brows
from .eyes import eyey, lidheight


def lashlist(s, step=20, blink=0):
    ans = []
    label = "L  " if s > 0 else "R  "

    def mapper(u, v, d):
        h = v + (lidheight(u) - v) * blink * 0.947 if u < 87 else v + blink * (lidheight(87) - 179) * 0.947
        if u >= 87:
            h -= blink * 0.72 * (u - 87)
        return (s * u, eyey(min(94, u), v if u < 87 else 190) - 3.1 + d, h)

    def arc(name, ps, ma=lashmat, border=0.24, mp=mapper):
        m = stroke(
            label + name,
            [(*v[:2], 0, v[2], min(0.57, max(0.04, v[2] * 0.67))) for v in ps],
            "lash",
            mp,
            N=4,
            sides=8,
        )
        ans.append((m, ma, border))

    if step < 2:
        ans.append(
            (
                prism("Plane | 切分", 57, -124, 185, 40, 1, (40 if step == 0 else 2), "lash", 0.018, 16),
                lashmat,
                0,
            )
        )
        return ans
    main = [
        (22, 171, 0.03),
        (29, 170, 0.52),
        (42, 166, 1.69),
        (53, 165, 2.07),
        (68, 167, 2.45),
        (81, 172.2, 2.76),
        (91, 180.1, 3.3),
        (98, 185.2, 2.78),
        (105, 188, 2.07),
        (110, 187.3, 1.14),
        (111, 184, 0.53),
        (109, 183, 0.02),
    ]
    if step == 2:
        main = main[2:7]
    if step == 3:
        main = main[2:9]
    arc("飞翘上睫", main)
    if step >= 3:
        arc("外眼角", [(82, 173, 0.13), (91, 181, 2.23), (94, 190, 1.93), (92, 198, 1.16), (86, 204, 0.05)])
    if step >= 4:
        arc(
            "燕尾",
            [(90, 181, 0.1), (94, 187, 2.24), (98, 192, 1.42), (104, 195.6, 0.86), (108, 194.9, 0.025)],
        )
    if step >= 5:
        arc(
            "内钩",
            [(46, 166, 0.08), (36, 168, 1.14), (31, 172, 0.89), (31, 175, 0.54), (34, 176, 0.023)],
            lashmat,
            0.14,
        )
        arc(
            "上缘墨线",
            [
                (18, 171, 0.017),
                (28, 170, 0.31),
                (44, 164.5, 0.46),
                (59, 163.3, 0.45),
                (74, 167, 0.35),
                (90, 177, 0.08),
            ],
            ink,
            0,
        )
    if step >= 6:

        def lower(u, v, d):
            return (s * u, eyey(u, 204) - 2.45 + d, mix(v, lidheight(u), blink))

        for u in (72, 78, 84):
            v = 206.2 - 0.014 * (u - 72) ** 2
            arc("下睫", [(u - 1, v, 0.045), (u, v + 0.17, 1.08), (u + 2.25, v + 2.94, 0.03)], ink, 0, lower)
    if step >= 7:
        arc(
            "下眼线",
            [
                (37, 205, 0.08),
                (50, 205.95, 0.57),
                (59, 206, 0.76),
                (67, 206, 0.6),
                (78, 205.8, 0.16),
                (88, 203.6, 0.09),
            ],
            ink,
            0,
            lower,
        )
    add_brows(arc, s, step, blink)
    return ans
