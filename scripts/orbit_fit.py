"""Local eye fitting helpers. X across, H up, D forward (= -Y in Blender).
Distances share one unit. No defaults from a particular character or scene.
"""
from dataclasses import dataclass
from math import acos, degrees, dist, hypot, isfinite, tanh


def _finite(*values):
    if any(not isfinite(v) for v in values):
        raise ValueError("Missing or non-finite eye sample")


@dataclass(frozen=True)
class Setback:
    """Quadratic displacement at u = -radius, 0, radius, positive toward ear.

    Subtract the result from D. Evaluate on the complete moving eye surface.
    Only the surrounding skin receives a spatial mask.
    """
    radius: float
    inner: float
    middle: float
    outer: float

    def __post_init__(self):
        _finite(self.radius, self.inner, self.middle, self.outer)
        if self.radius <= 0:
            raise ValueError("Expected a positive horizontal half-span")

    def __call__(self, u):
        _finite(u)
        t = u / self.radius
        return (self.middle + (self.outer - self.inner) * t / 2
                + ((self.inner + self.outer) / 2 - self.middle) * t * t)


def upper_relief(height, start, run, slope_gain):
    """C1 forward offset above the upper lid, for the skin support only.

    Ramp the derivative from zero to slope_gain over run. Blend the result
    back to the forehead with a smooth outer weight before leaving the orbit.
    """
    _finite(height, start, run, slope_gain)
    if run <= 0:
        raise ValueError("Expected a positive transition length")
    t = max(0., height - start)
    if t >= run:
        return slope_gain * (t - run / 2)
    return slope_gain * t * t / (2 * run)


def lower_support(cap, cheek, limit, weight):
    """Smoothly limit the ocular tail below the lid. Keep weight zero at rim."""
    _finite(cap, cheek, limit, weight)
    if limit <= 0 or not 0 <= weight <= 1:
        raise ValueError("Expected positive depth limit and a weight in [0, 1]")
    soft = cheek + limit * tanh((cap - cheek) / limit)
    return cap + (soft - cap) * weight


def seat_brow(skin_depths, offsets):
    """Seat a solid brow ring on skin sampled separately at each vertex.

    Offsets are signed depths from the skin. A solid section should have
    a visible front and a buried back. This is not a test for a decal.
    """
    skin, gap = tuple(skin_depths), tuple(offsets)
    if len(skin) != len(gap) or len(gap) < 3 or any(d is None for d in skin):
        raise ValueError("Need one skin hit per vertex in a solid brow ring")
    _finite(*skin, *gap)
    if not min(gap) < 0 < max(gap):
        raise ValueError("Section does not straddle the skin")
    return [d + g for d, g in zip(skin, gap)]


def eye_metrics(pupil_xh, other_xh, brow_h, iris_depth, midline_depth):
    """Measure a level neutral front and same-height side section per eye.

    Use the full iris surface at the pupil, excluding highlights. The
    profile distance is positive when the iris is behind the nasal bridge.
    """
    x, h = pupil_xh
    ox, oh = other_xh
    _finite(x, h, ox, oh, brow_h, iris_depth, midline_depth)
    ipd = dist((x, h), (ox, oh))
    if ipd == 0:
        raise ValueError("Coincident pupil centres")
    return dict(brow_over_ipd=(brow_h - h) / ipd,
                bridge_to_iris=midline_depth - iris_depth)


def section_turn(samples, stride, min_height):
    """Peak normal turn on a vertical cut. Rows are (H,D,nX,nD,nH).

    Sample equal height intervals, with consistent outward normals. Compare
    only cuts with identical spacing, stride and mesh evaluation settings.
    min_height clips the interval midpoints, e.g. to exclude the lash line.
    """
    rows = list(samples)
    if type(stride) is not int or not 0 < stride < len(rows):
        raise ValueError("Invalid sample stride or too few section samples")
    _finite(min_height)
    step = rows[1][0] - rows[0][0]
    normals = []
    for i, (h, d, nx, nd, nh) in enumerate(rows):
        _finite(h, d, nx, nd, nh)
        if step <= 0 or abs(h - rows[0][0] - i * step) > 1e-5 * step:
            raise ValueError("Check sample order, missing hits and spacing")
        length = hypot(nx, nd, nh)
        if length == 0:
            raise ValueError("Invalid surface normal")
        normals.append((nx / length, nd / length, nh / length))
    peak = None
    for i in range(len(rows) - stride):
        j = i + stride
        h = (rows[i][0] + rows[j][0]) / 2
        if h < min_height:
            continue
        dot = sum(a * b for a, b in zip(normals[i], normals[j]))
        turn = degrees(acos(max(-1., min(1., dot))))
        if peak is None or turn > peak["degrees"]:
            peak = dict(height=h, degrees=turn, span=step * stride)
    if peak is None:
        raise ValueError("No valid intervals above the chosen height")
    return peak
