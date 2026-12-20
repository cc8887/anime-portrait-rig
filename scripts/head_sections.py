"""Measure a neutral evaluated cranial mesh. Local +Z up, -Y front."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np


def bounds(points, edges, down):
    """Intersect edges with a horizontal plane, including interpolated crossings."""
    x, h = points.T
    above = h <= down
    pairs = edges[above[edges[:, 0]] != above[edges[:, 1]]]
    if not len(pairs):
        raise ValueError("Section misses the mesh")
    i, j = pairs.T
    cut = x[i] + (x[j] - x[i]) * ((down - h[i]) / (h[j] - h[i]))
    return [float(cut.min()), float(cut.max())]


def sections(vertices, edges, levels):
    p = np.asarray(vertices, dtype=float)
    e = np.asarray(edges)
    if (p.ndim != 2 or p.shape[1] != 3 or not len(p) or not np.isfinite(p).all()
            or e.ndim != 2 or e.shape[1] != 2 or not len(e)
            or not np.issubdtype(e.dtype, np.integer) or e.min() < 0 or e.max() >= len(p)):
        raise ValueError("Need finite xyz and valid edge indices")
    x, y, z = p.T
    height = float(np.ptp(z))
    if height <= 0:
        raise ValueError("Zero head height")
    down = 100 * (z.max() - z) / height
    width = lambda v: float(100 * np.ptp(v) / height)
    values = dict(H=height, W=width(x), depth=width(y))
    samples = {}
    levels = sorted(set([85, 95, *levels]))
    if any(not 0 < v < 100 for v in levels):
        raise ValueError("Sample strictly inside (0,100)")
    for angle in [0, 45, -45, 90, -90]:
        a = np.radians(angle)
        screen = np.column_stack(((x * np.cos(a) + y * np.sin(a)) * 100 / height, down))
        pairs = [bounds(screen, e, t) for t in levels]
        if angle == 0:
            for k in (85, 95):
                lo, hi = pairs[levels.index(k)]
                values["W" + str(k)] = hi - lo
        samples[str(angle)] = pairs
    return dict(values=values, levels=levels, extremes=samples)


def evaluated(obj, axes, graph, levels):
    """Call after frame_set. Keep world scale and only remove rigid head pose."""
    from mathutils import Matrix

    m = axes.evaluated_get(graph).matrix_world
    if m.to_3x3().determinant() <= 0:
        raise ValueError("Head axes must be right handed")
    rigid = Matrix.LocRotScale(m.translation, m.to_quaternion(), None)
    ref = obj.evaluated_get(graph)
    me = ref.to_mesh()
    try:
        t = np.asarray(rigid.inverted() @ ref.matrix_world)
        xyz = np.empty(len(me.vertices) * 3, dtype=np.float32)
        ij = np.empty(len(me.edges) * 2, dtype=np.int32)
        me.vertices.foreach_get("co", xyz)
        me.edges.foreach_get("vertices", ij)
        return sections(xyz.reshape(-1, 3) @ t[:3, :3].T + t[:3, 3], ij.reshape(-1, 2), levels)
    finally:
        ref.to_mesh_clear()


def main(argv):
    import bpy

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("head")
    parser.add_argument("output", type=Path)
    parser.add_argument("--axes", default="FACE_AXES")
    parser.add_argument("--frame", type=int, default=1)
    parser.add_argument("--levels", type=float, nargs="+", default=list(range(1, 100)))
    args = parser.parse_args(argv)
    scene = bpy.context.scene
    scene.frame_set(args.frame)
    head = scene.objects[args.head]
    for mod in head.modifiers:
        if mod.type == "SOLIDIFY" and mod.use_flip_normals:
            mod.show_viewport = False
        if mod.type == "SUBSURF":
            mod.levels = mod.render_levels
    bpy.context.view_layer.update()
    doc = evaluated(head, scene.objects[args.axes], bpy.context.evaluated_depsgraph_get(), args.levels)
    doc.update(frame=args.frame, head=args.head, axes=args.axes)
    with args.output.open("x", encoding="utf8") as f:
        json.dump(doc, f, indent=2, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:])
