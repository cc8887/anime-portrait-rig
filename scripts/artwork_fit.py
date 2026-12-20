"""Project evaluated landmarks into one locked artwork camera. Never write the .blend."""

import argparse
import csv
from copy import deepcopy
import json
import math
import sys
from pathlib import Path

HEADER = "name,group,role,u,v,object,kind,element".split(",")


def anchors(stream, size):
    """Read visible artwork correspondences. Unseen, inferred points belong in notes."""
    w, h = size
    reader = csv.DictReader(stream)
    if reader.fieldnames != HEADER or min(w, h) <= 0:
        raise ValueError("Check canvas size and CSV header: " + ",".join(HEADER))
    points = {}
    for row in reader:
        if None in row or None in row.values():
            raise ValueError(f"Malformed CSV row {reader.line_num}")
        name, group, role, u, v, obj, kind, element = (row[k].strip() for k in HEADER)
        u, v = float(u), float(v)
        if not all((name, group, obj)) or name in points or role not in ("fit", "check"):
            raise ValueError(f"Invalid or duplicate landmark at row {reader.line_num}")
        if not (0 <= u < w and 0 <= v < h):
            raise ValueError(f"{name}: target outside original canvas")
        if (kind not in ("origin", "vertex", "head", "tail")
                or (kind == "origin") != (not element)
                or (kind == "vertex" and not element.isdecimal())):
            raise ValueError(f"{name}: expected origin, vertex index, or bone head/tail")
        points[name] = dict(group=group, role=role, target=[u, v], binding=[obj, kind, element])
    if not points:
        raise ValueError("No observed landmarks")
    return points


def _world(obj, kind, element):
    if kind == "origin":
        return obj.matrix_world.translation
    if kind == "vertex":
        if obj.type != "MESH" or int(element) >= len(obj.data.vertices):
            raise ValueError(f"{obj.name}: missing evaluated vertex {element}")
        local = obj.data.vertices[int(element)].co
    else:
        if obj.type != "ARMATURE" or element not in obj.pose.bones:
            raise ValueError(f"{obj.name}: missing pose bone {element}")
        local = getattr(obj.pose.bones[element], kind)
    return obj.matrix_world @ local


def capture(camera, size, points):
    """Call after setting the target frame or perturbing a single control in Blender."""
    import bpy
    from bpy_extras.object_utils import world_to_camera_view

    scene = bpy.context.scene
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    if not scene.camera or scene.camera.name != camera:
        raise ValueError("Use the active artwork camera at the selected frame")
    cam = scene.camera.evaluated_get(graph)
    data, r = cam.data, scene.render
    w, h = size
    if min(w, h) <= 0:
        raise ValueError("Expected positive canvas dimensions")
    if data.type not in ("ORTHO", "PERSP") or r.use_border:
        raise ValueError("Expected a full orthographic or perspective camera frame")
    aspect = r.resolution_x * r.pixel_aspect_x / (r.resolution_y * r.pixel_aspect_y)
    if not math.isclose(aspect, w / h, rel_tol=1e-6):
        raise ValueError("Artwork and render aspect ratios do not match")
    lock = dict(
        camera=camera,
        view_layer=bpy.context.view_layer.name,
        frame=scene.frame_current,
        subframe=scene.frame_subframe,
        size=list(size),
        projection=data.type,
        world=[list(v) for v in cam.matrix_world],
        gate=[list(v) for v in data.view_frame(scene=scene)],
        clip=[data.clip_start, data.clip_end],
        render=[r.resolution_x, r.resolution_y, r.resolution_percentage,
                r.pixel_aspect_x, r.pixel_aspect_y],
    )
    projected = {}
    for name, point in points.items():
        obj, kind, element = point["binding"]
        if obj not in bpy.context.view_layer.objects:
            raise ValueError(f"{name}: missing object {obj} in active view layer")
        world = _world(scene.objects[obj].evaluated_get(graph), kind, element)
        x, y, depth = world_to_camera_view(scene, cam, world)
        if not (data.clip_start <= depth <= data.clip_end and math.isfinite(x) and math.isfinite(y)):
            raise ValueError(f"{name}: invalid projection or outside camera depth range")
        projected[name] = [w * x, h * (1 - y)]
    return dict(lock=lock, anchors=deepcopy(points), projected=projected)


def _compatible(base, other):
    if base["lock"] != other["lock"]:
        raise ValueError("Camera, frame or canvas changed. Rebuild the baseline.")
    if base["anchors"] != other["anchors"]:
        raise ValueError("Anchor definitions changed. Rebuild the baseline.")


def residual(snapshot, name):
    return [x - t for x, t in zip(snapshot["projected"][name], snapshot["anchors"][name]["target"])]


def report(current, before=None):
    """Positive residuals point right/down. Positive changes in distance mean regression."""
    if before is not None:
        _compatible(current, before)
    groups, detail = {}, {}
    w, h = current["lock"]["size"]
    for name, p in current["anchors"].items():
        du, dv = residual(current, name)
        u, v = current["projected"][name]
        d = math.hypot(du, dv)
        item = dict(du_px=du, dv_px=dv, error_px=d, in_frame=0 <= u < w and 0 <= v < h)
        if before is not None:
            item["before_px"] = math.hypot(*residual(before, name))
            item["change_px"] = d - item["before_px"]
        detail[name] = item
        groups.setdefault(p["group"], {}).setdefault(p["role"], []).append(name)
    for roles in groups.values():
        for role, names in roles.items():
            worst = max(names, key=lambda k: detail[k]["error_px"])
            summary = dict(count=len(names), worst=worst, max_px=detail[worst]["error_px"])
            for field, label in [("error_px", "rms_px"), ("before_px", "before_rms_px")]:
                if field in detail[worst]:
                    summary[label] = math.sqrt(sum(detail[k][field] ** 2 for k in names) / len(names))
            roles[role] = summary
    return dict(current, errors=detail, groups=groups)


def propose(base, probes, group, damping_px=1.0):
    """One bounded least-squares step in units of each control's signed trial increment."""
    import numpy as np

    names = [k for k, p in base["anchors"].items() if p["group"] == group and p["role"] == "fit"]
    if not names or not probes or not math.isfinite(damping_px) or damping_px <= 0:
        raise ValueError("Need fit points, independent probes and positive damping")

    def vector(sample):
        _compatible(base, sample)
        return np.array([residual(sample, n) for n in names], dtype=float).ravel()

    error = vector(base)
    jac = np.column_stack([vector(sample) - error for sample in probes.values()])
    # Each column is the pixel change from one trial, in that control’s own units.
    system = np.vstack([jac, damping_px * np.eye(len(probes))])
    step = np.linalg.lstsq(system, np.r_[-error, np.zeros(len(probes))], rcond=None)[0]
    step /= max(1.0, float(np.max(np.abs(step))))
    return dict(zip(probes, step.tolist()))


def main(argv):
    import bpy

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--camera", required=True)
    parser.add_argument("--frame", required=True, type=int)
    parser.add_argument("--size", nargs=2, type=int, required=True, metavar=("WIDTH", "HEIGHT"))
    parser.add_argument("--before", type=Path)
    args = parser.parse_args(argv)
    with args.csv.open(encoding="utf-8-sig", newline="") as stream:
        points = anchors(stream, args.size)
    bpy.context.scene.frame_set(args.frame)
    base = json.loads(args.before.read_text(encoding="utf8")) if args.before else None
    result = report(capture(args.camera, args.size, points), base)
    text = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2)
    with args.output.open("x", encoding="utf8") as out:
        out.write(text + "\n")
    print(json.dumps(result["groups"], ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[sys.argv.index("--") + 1:])
