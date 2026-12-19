"""Ink strokes set on the same eyelid curvature as the aperture."""

from .core import stroke
from .paint import ink, lashmat
from .eyes import eyey
from .brows import add_brows


def lashlist(s, step=20, blink=0):
    label = "L  " if s > 0 else "R  "
    a = []

    def mapper(u, h, d):
        return (s * u, eyey(min(94, u), h) - 2.05 + d, h)

    def arc(name, p, ma=lashmat, border=0.08, mp=mapper):
        m = stroke(
            label + name,
            [(u, h, 0, w, min(0.48, max(0.04, 0.65 * w))) for u, h, w in p],
            "lash",
            mp,
            N=4,
            sides=8,
        )
        a.append((m, ma, None if not border else border))

    arc(
        "飞翘上睫",
        [
            (29.3, 187, 0.03),
            (32.7, 179.7, 0.88),
            (38.7, 173.6, 1.72),
            (46, 168.9, 2.47),
            (56, 166.2, 2.74),
            (66, 165.66, 2.97),
            (77, 166.9, 3.16),
            (86, 171.45, 3.22),
            (94, 178.7, 3.4),
            (100, 183.6, 2.13),
            (106, 183.3, 0.05),
        ],
    )
    arc(
        "外眼角",
        [
            (85, 171.6, 0.05),
            (91, 176.4, 2.36),
            (96, 182.7, 3.34),
            (94.8, 187.4, 2.46),
            (91.7, 194, 1.36),
            (86, 200, 0.08),
        ],
    )
    arc("燕尾", [(91, 177, 0.02), (94, 179.6, 1.26), (98, 180.6, 1.19), (101.5, 179.4, 0.06)])
    arc(
        "下眼线",
        [
            (35, 198, 0.01),
            (43, 203, 0.36),
            (53.5, 205.5, 0.39),
            (67, 205.75, 0.43),
            (79, 204.1, 0.44),
            (86, 200, 0.49),
            (90.3, 196.5, 0.03),
        ],
        ink,
        0,
    )
    arc("下睫", [(86, 201, 0.06), (89, 200, 0.91), (93.2, 198.5, 0.05)], ink, 0)
    add_brows(arc, s, step, blink)
    return a
