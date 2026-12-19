"""分离的上下牙弓。坐标为绑定前的构造值，绑定修正见 rig.py。"""

import numpy as np
from .core import stroke
from .paint import tooth


def dental_arches():
    a = []
    for s in [-1, 1]:
        ps = [
            (x, 255 + s * 8.1 + 0.65 * (x / 15) ** 2, -105 + 0.048 * x * x, 1.9, 2.55)
            for x in np.linspace(-17, 17, 15)
        ]
        a.append((stroke("上齿弓" if s < 0 else "下齿弓", ps, "tooth", N=2, sides=10), tooth))
    return a
