from .paint import ink, lashmat, lips
from .eyes import eyey


def add_brows(arc, s, step, blink):
    def seat(u, v, d):
        return (s * u, -123 + 63 * (min(u, 109) / 108) ** 2.53 + d, v)

    arc(
        "双眼皮",
        [
            (33, 169, 0.01),
            (41, 162, 0.43),
            (54, 158.2, 0.76),
            (68, 157.7, 0.65),
            (78, 160, 0.34),
            (86, 165, 0.018),
        ],
        lips,
        0,
        lambda u, v, d: (s * u, eyey(u, 163) - 6 + d, v),
    )
    arc(
        "柳眉",
        [
            (31, 123, 0.11),
            (36, 123.8, 1.47),
            (45, 125.6, 1.91),
            (56, 126, 1.51),
            (72, 130, 1.02),
            (86, 134.3, 0.68),
            (94, 138.3, 0.032),
        ],
        lashmat,
        0.08,
        seat,
    )
