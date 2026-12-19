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


def unproject_local(uv, depth, rotation, origin, center, pixels_per_unit):
    """Orthographic inverse with KNOWN local Y. Camera axes right/back/up.

    rotation and origin map head-local XYZ to the unscaled camera frame,
    center is the pixel location of its origin. Returns Nx3 in head units.
    """
    uv, r, o, c = (np.asarray(x, float) for x in (uv, rotation, origin, center))
    if uv.ndim != 2 or uv.shape[1] != 2 or not len(uv):
        raise ValueError("expected nonempty Nx2 pixels")
    d = np.broadcast_to(np.asarray(depth, float), (len(uv),))
    if r.shape != (3, 3) or o.shape != (3,) or c.shape != (2,):
        raise ValueError("check rotation, origin and image center")
    if not all(np.isfinite(v).all() for v in (uv, d, r, o, c, pixels_per_unit)) or pixels_per_unit <= 0:
        raise ValueError("invalid observation or scale")
    if not np.allclose(r.T @ r, np.eye(3), atol=1e-6) or np.linalg.det(r) < 0:
        raise ValueError("separate scale and mirroring from the rotation")
    plane = r[[0, 2], :]
    block = plane[:, [0, 2]]
    if np.linalg.cond(block) > 100:
        raise ValueError("near profile: use a different known axis or another view")
    rhs = (uv - c) * [1, -1] / pixels_per_unit - o[[0, 2]] - d[:, None] * plane[:, 1]
    x, z = np.linalg.solve(block, rhs.T)
    return points(np.column_stack((x, d, z)))


def aperture_grid(columns, rows, windows):
    """Number an open facial patch left-to-right, bottom-to-top.

    Each (left, right, bottom, top) is an inclusive rectangle in grid indices.
    Skip its strict interior BEFORE making vertices. Loops share patch IDs.
    The caller joins outer borders to the rest of the head.
    """
    if any(not isinstance(n, (int, np.integer)) or n < 2 for n in (columns, rows)):
        raise ValueError("invalid patch dimensions")
    ids = np.zeros((rows, columns), dtype=int)
    occupied = np.zeros_like(ids, dtype=bool)
    borders = []
    for l, r, b, t in windows:
        if not (0 < l < r < columns - 1 and 0 < b < t < rows - 1 and min(r-l, t-b) >= 2):
            raise ValueError("leave a support row outside each opening")
        if occupied[b:t+1, l:r+1].any():
            raise ValueError("windows cannot share vertices")
        occupied[b:t+1, l:r+1] = True
        ids[b+1:t, l+1:r] = -1
        borders.append([(i, b) for i in range(l, r)] + [(r, j) for j in range(b, t)]
                       + [(i, t) for i in range(r, l, -1)] + [(l, j) for j in range(t, b, -1)])
    ids[ids == 0] = np.arange(np.count_nonzero(ids == 0))
    cells = np.stack((ids[:-1, :-1], ids[:-1, 1:], ids[1:, 1:], ids[1:, :-1]), axis=-1)
    faces = cells[(cells >= 0).all(axis=2)].tolist()
    return ids, faces, [[int(ids[j, i]) for i, j in border] for border in borders]


def quadratic_gaze(basis, travel, depth, lift, *, atol):
    """Return *relative* key deltas and 5x5 validation error in local units.

    Exact for a consistent quadratic depth surface, including an XZ term.
    A sampled fit on other surfaces needs independent hold-out checks.
    """
    p = points(basis)
    dx, dz = travel
    if not np.isfinite([dx, dz, lift, atol]).all() or atol <= 0:
        raise ValueError("check travel, lift and tolerance")

    def delta(x, z):
        return seated(p, (dx*x, dz*z), depth, lift) - p

    xp, xm = delta(1, 0), delta(-1, 0)
    zp, zm = delta(0, 1), delta(0, -1)
    neutral = delta(0, 0)
    keys = {"x": (xp-xm)/2, "z": (zp-zm)/2,
            "x*x": (xp+xm)/2 - neutral, "z*z": (zp+zm)/2 - neutral,
            "x*z": (delta(1, 1)-delta(1, -1)-delta(-1, 1)+delta(-1, -1))/4}
    error = 0.
    for x in (-1., -.5, 0., .5, 1.):
        for z in (-1., -.5, 0., .5, 1.):
            estimated = (x*keys["x"] + z*keys["z"] + x*x*keys["x*x"]
                         + z*z*keys["z*z"] + x*z*keys["x*z"])
            error = max(error, float(np.max(np.abs(estimated - delta(x, z)))))
    if error > atol:
        raise ValueError(f"gaze error {error:.6g} exceeds {atol:g}: verify Basis or resample the eye surface")
    return keys, error


def sampled_gaze(basis, travel, depth, lift, *, atol):
    """Optional higher-cost fit for smooth nonquadratic surfaces on [-1,1]^2.

    Tensor interpolation of Y on five nodes per axis. Keep neutral and X/Z
    translation exact. Check half-grid offsets independently before binding.
    """
    p = points(basis)
    dx, dz = travel
    if not np.isfinite([dx, dz, lift, atol]).all() or atol <= 0:
        raise ValueError("check travel, lift and tolerance")

    def offset(x, z):
        return seated(p, (x*dx, z*dz), depth, lift)[:, 1] - p[:, 1]

    nodes = np.linspace(-1., 1., 5)
    # V @ coefficients @ V.T = sampled offsets for each eye vertex.
    grid = np.array([[offset(x, z) for z in nodes] for x in nodes])
    v = np.vander(nodes, increasing=True)
    inv = np.linalg.solve(v, np.eye(len(nodes)))
    coeff = np.einsum("ia,abn,jb->ijn", inv, grid, inv, optimize=True)
    coeff[0, 0] = 0.
    keys = {}
    for i, j in np.ndindex(5, 5):
        if i == j == 0:
            continue
        delta = np.zeros_like(p)
        delta[:, 1] = coeff[i, j]
        if (i, j) == (1, 0):
            delta[:, 0] = dx
        if (i, j) == (0, 1):
            delta[:, 2] = dz
        keys["*".join(["x"]*i + ["z"]*j)] = delta

    error = 0.
    for x in np.linspace(-1., 1., 9):
        for z in np.linspace(-1., 1., 9):
            prediction = np.polynomial.polynomial.polyval2d(x, z, coeff)
            error = max(error, float(np.max(np.abs(prediction - offset(x, z)))))
    if not np.isfinite(coeff).all() or error > atol:
        raise ValueError(f"gaze error {error:.6g} exceeds {atol:g}: inspect the eye surface and travel")
    return keys, error
