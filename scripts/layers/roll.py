"""Keep the corner transition quads locally convex on the bundled topology.

Solve small rest-cage corrections, then transfer equal offsets to all shape keys.
No transfers by index to an unknown mesh. Limits are in template work units.
"""

import numpy as np


def quality(q):
    a, b, c, d = q.transpose(1, 0, 2)
    n = np.cross(b - a, c - a)
    m = np.cross(c - a, d - a)
    return np.sum(n * m, axis=1) / np.maximum(
        np.linalg.norm(n, axis=1) * np.linalg.norm(m, axis=1), 1e-14
    )


def correct(points, faces):
    if points.shape != (2526, 3):
        raise ValueError("仅支持随包主脸布线")
    f = faces[(faces.min(1) >= 818) & (faces.max(1) < 962)]
    if not len(f):
        raise ValueError("找不到预期口环")
    # A stepped, traced jaw may also pinch the lateral loft. Restrict any
    # relaxation to the neighbourhood of the affected quads.
    loft = faces[(faces.min(1) >= 1143) & (faces.max(1) < 2466)]
    if len(loft):
        bent = loft[(quality(points[loft]) < 0) | (quality(points[np.roll(loft, 1, axis=1)]) < 0)]
        if len(bent):
            f = np.vstack([f, loft[np.isin(loft, bent).any(1)]])
    f = np.concatenate([f, np.roll(f, 1, axis=1)])
    p = points.copy()
    # Include both choices of diagonal. Keep the visible lip ring near the
    # drawing and allow the wider supporting loops to move more freely.
    probe = np.eye(12).reshape(12, 4, 3) * 0.0005
    for _ in range(70):
        score = quality(p[f])
        bad = np.flatnonzero(score < 0.38)
        if not len(bad):
            break
        for j in bad[np.argsort(score[bad])]:
            ids = f[j]
            quad = p[ids]
            vals = quality(quad + probe)
            val = quality(quad[None])[0]
            if val >= 0.38:
                continue
            grad = ((vals - val) / 0.0005).reshape(4, 3)
            inv = np.where((ids >= 926) & (ids < 962), 0.18, 1.0)[:, None]
            step = (
                inv * grad * min(0.60, 0.42 - val) / max(float(np.sum(inv * grad * grad)), 0.0001)
            )
            step *= min(1, 0.17 / max(np.linalg.norm(step), 1e-6))
            delta = p[ids] - points[ids] + step
            radius = np.where((ids >= 926) & (ids < 962), 0.32, 1.8)
            p[ids] = (
                points[ids]
                + delta
                * np.minimum(1, radius / np.maximum(1e-8, np.linalg.norm(delta, axis=1)))[:, None]
            )
    return p - points
