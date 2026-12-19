"""鼻梁参与上脸插值，鼻翼与鼻底参与颊区插值。鼻线和粉面另外制作。"""

from math import pi, sin
from .core import interp, line, mix, stroke
from .paint import lips, pink


def bridge_depth(i, nn, v, y):
    t = i / nn
    y0 = interp([(0, -119), (0.35, -114), (0.58, -115), (0.83, -121), (1, -131)], v)[0]
    y = mix(y0, y, t**1.7)
    return y


def tip_xyz(i, nn, t, x, y, h):
    v = i / nn
    x = mix(14, 9, t) * v if t < 0.95 else x
    h = mix(211 + 1.7 * v, 236 - 2.2 * v, t)
    y += (-18 + 13 * t) * sin(pi * t) ** 0.6 * (1 - 0.8 * v * v)
    if t < 0.52:
        y -= 6 * (1 - v)
    return x, y, h


def accents():
    stroke(
        "鼻尖  |  ink",
        [(-1.4, 229, -130, 0.02), (-2.5, 231.2, -129, 0.59), (-2.1, 233.4, -127, 0.04)],
        "tip",
    ).obj(line, lips, None, 0, 1)
    stroke(
        "鼻梁  |  blush",
        [(2, 204, -128, 0.03), (2, 210, -132, 4.4), (1, 214, -135, 4.45), (-1, 219, -136, 0.04)],
        "tip",
        N=3,
    ).obj(line, pink, None, 0, 2)
