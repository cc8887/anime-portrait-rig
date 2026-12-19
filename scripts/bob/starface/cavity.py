"""从真实的唇缘环连续向后形成五道内壁，最后在腔底收束。"""

from math import atan2, sin
from .core import clip, mix


def inner_wall(M, prev, aperture, coords, wm, ny, nb, mh):
    for u, d in [(1.005, 2.2), (1.23, 10), (1.4, 24), (0.91, 36), (0.46, 41)]:
        row = []
        for (x, y, h), ij in zip(aperture, coords):
            a = atan2(0.84 * (2 * (ij[1] - (ny - nb - mh)) / mh - 1), ij[0] / wm)
            row.append(
                M.pt(
                    (
                        x * u,
                        y + d,
                        mix(h, 255 + 12 * sin(a), clip((d - 2.2) / 10)) * 1.0
                        if d < 24
                        else 255 + 10 * u * sin(a),
                    )
                )
            )
        M.bridge(prev, row, "cavity")
        prev = row
    M.bridge(prev, [M.pt((0, -65, 255))] * len(prev), "cavity")
