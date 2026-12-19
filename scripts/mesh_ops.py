"""Array operations for coding a portrait. No bpy import or context mutations.

Use one local rest space throughout. XYZ with -Y forward. Coordinates measured
from the sheet must be converted before mixing pixel and Blender positions.
"""

import numpy as np


def points(values):
    p = np.asarray(values, dtype=float)
    if p.ndim != 2 or p.shape[1] != 3 or not len(p) or not np.isfinite(p).all():
        raise ValueError("expected finite, nonempty Nx3 coordinates")
    return p


def falloff(distance, radius, core=0.1):
    """Unit strength in the core, C1 transition, exact zero outside radius."""
    if not np.isfinite(radius) or radius <= 0 or not 0 <= core < 1:
        raise ValueError("invalid radius or core")
    t = np.clip((np.abs(distance) / radius - core) / (1 - core), 0, 1)
    return 1 - t * t * (3 - 2 * t)


def profile_delta(basis, center_xz, radii, advance, skin):
    """Confine a signed nose/lip adjustment to selected anterior skin.

    Return a delta to be reused on all keys for a static rest-shape repair.
    Never infer a facial selection from x and z alone (the back also matches).
    """
    p = points(basis)
    mask = np.asarray(skin, dtype=bool)
    if mask.shape != (len(p),) or not np.isfinite([*center_xz, advance]).all():
        raise ValueError("check skin membership and target")
    cx, cz = center_xz
    rx, rz = radii
    w = falloff(p[:, 0] - cx, rx) * falloff(p[:, 2] - cz, rz)
    delta = np.zeros_like(p)
    delta[mask, 1] = -advance * w[mask]
    return delta


def bridge(a, b, *, closed=True):
    """Equally sampled loops, already aligned at homologous corners."""
    a, b = list(a), list(b)
    if len(a) != len(b) or len(a) < (3 if closed else 2):
        raise ValueError("align loop lengths before bridging")
    if len(set(a + b)) != len(a + b) or min(a + b) < 0:
        raise ValueError("expected disjoint loops without duplicate endpoints")
    return [
        (a[i], a[(i + 1) % len(a)], b[(i + 1) % len(a)], b[i])
        for i in range(len(a) if closed else len(a) - 1)
    ]


def seated(points_xyz, shift_xz, depth, lift):
    """Move eye parts on one surface, where depth returns the sclera's Y."""
    out = points(points_xyz).copy()
    out[:, [0, 2]] += np.asarray(shift_xz, dtype=float)
    out[:, 1] = depth(out[:, 0], out[:, 2]) - lift
    return points(out)


def seal(upper, lower, t, share=0.72):
    """Independent arc samples from inner to outer corner. Anchor endpoints."""
    up, lo = points(upper), points(lower)
    if up.shape != lo.shape or len(up) < 3 or not 0 <= t <= 1 or not 0 <= share <= 1:
        raise ValueError("invalid lid correspondence, closure or travel")
    if not np.allclose(up[[0, -1]], lo[[0, -1]], atol=1e-7, rtol=0):
        raise ValueError("align the canthi first")
    meet = up + (lo - up) * share
    return (1 - t) * up + t * meet, (1 - t) * lo + t * meet


def folds(xyz, quads):
    """Return row numbers for degenerate or folded quads using both diagonals."""
    p = points(xyz)
    ids = np.asarray(quads)
    if ids.size == 0:
        return np.array([], dtype=int)
    if (
        ids.ndim != 2
        or ids.shape[1] != 4
        or ids.dtype.kind not in "iu"
        or ids.min() < 0
        or ids.max() >= len(p)
    ):
        raise ValueError("invalid quad indices")
    bad = np.zeros(len(ids), bool)
    for order in (ids, np.roll(ids, 1, axis=1)):
        a, b, c, d = p[order].transpose(1, 0, 2)
        bad |= (np.cross(b - a, c - a) * np.cross(c - a, d - a)).sum(axis=1) <= 0
    return np.flatnonzero(bad)


def translate_rest(obj, delta):
    """Apply a static per-vertex delta without changing expression offsets.

    Call in object mode in an unsaved working copy. Shape keys must use relative
    coordinates on this mesh. Preflight all writes before touching the Basis.
    """
    if obj.type != "MESH" or obj.mode != "OBJECT" or obj.data.users != 1:
        raise ValueError("use a single-user mesh in object mode")
    mesh = obj.data
    keys = mesh.shape_keys
    if keys and not keys.use_relative:
        raise ValueError("absolute shape keys require their own remap")
    delta = points(delta)
    if len(delta) != len(mesh.vertices):
        raise ValueError("rest mesh and offsets must have the same point order and size")
    collections = [mesh.vertices] + ([key.data for key in keys.key_blocks] if keys else [])
    writes = []
    for group in collections:
        p = np.empty((len(group), 3), dtype=np.float32)
        group.foreach_get("co", p.ravel())
        if p.shape != delta.shape:
            raise ValueError("key size mismatch")
        q = (p + delta).astype(np.float32)
        if not np.isfinite(q).all():
            raise ValueError("overflow in rest mesh")
        writes.append(q)
    for group, q in zip(collections, writes):
        group.foreach_set("co", q.ravel())
    mesh.update()
