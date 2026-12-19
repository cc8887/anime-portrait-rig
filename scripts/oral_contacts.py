"""Blender worker for portrait.py mouth. World-space contact candidates, not clearance."""
import argparse
import hashlib
import itertools
import json
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils.bvhtree import BVHTree


def parse(argv):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("out", type=Path)
    for part in ("face", "upper", "lower", "tongue"):
        p.add_argument("--" + part, required=True)
    p.add_argument("--lip", action="append", default=[], help="additional exterior lip mesh")
    wall = p.add_mutually_exclusive_group(required=True)
    wall.add_argument("--lining", help="separate inner wall mesh")
    wall.add_argument("--lining-group", help="any vertex above the threshold selects the entire face")
    wall.add_argument("--lining-material", type=int, help="zero-based face material slot")
    p.add_argument("--weight", type=float, default=.25)
    p.add_argument("--outline", action="append", default=[], help="exact name of a flipped contour Solidify modifier")
    p.add_argument("--frames", default="current", help="current, all or comma separated frames")
    p.add_argument("--action", help="optional action to activate in memory")
    p.add_argument("--rig", help="owner of that action")
    a = p.parse_args(argv)
    if not 0 <= a.weight < 1 or bool(a.rig) != bool(a.action):
        p.error("use 0 <= weight < 1 and supply --rig and --action together")
    return a


def parts(scene, args):
    names = [args.face, *args.lip, args.upper, args.lower, args.tongue]
    if args.lining:
        names.append(args.lining)
    if len(set(names)) != len(names):
        raise ValueError("a mesh may only fill one role, use a group or material for a shared wall")
    objects = [scene.objects[n] for n in names]
    excluded = []
    for ob in objects:
        if ob.type != "MESH" or ob.name not in bpy.context.view_layer.objects:
            raise ValueError(f"expected a mesh in the evaluated view layer: {ob.name}")
        for md in ob.modifiers:
            if md.name in args.outline:
                if md.type != "SOLIDIFY" or not md.use_flip_normals:
                    raise ValueError("only flipped Solidify outlines can be excluded")
                md.show_viewport = False
                excluded.append([ob.name, md.name])
    if set(args.outline) != {n for _, n in excluded}:
        raise ValueError("requested outline was not found")
    return objects, excluded


def partition(obj, mesh, args):
    if obj.name != args.face or args.lining:
        return set()
    if args.lining_group:
        group = obj.vertex_groups[args.lining_group]
        inside = {v.index for v in mesh.vertices
                  if any(g.group == group.index and g.weight > args.weight for g in v.groups)}
        return {f.index for f in mesh.polygons if not inside.isdisjoint(f.vertices)}
    return {f.index for f in mesh.polygons if f.material_index == args.lining_material}


def evaluate(scene, objects, args, frame):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    graph = bpy.context.evaluated_depsgraph_get()
    # Map each candidate back to the evaluated object's polygon, not the Basis.
    buckets = {k: ([], [], []) for k in ("outer", "wall", "upper", "lower", "tongue")}
    role = {args.upper: "upper", args.lower: "lower", args.tongue: "tongue", args.lining: "wall"}
    for obj in objects:
        ev = obj.evaluated_get(graph)
        mesh = ev.data
        if not mesh.polygons:
            raise ValueError("empty mesh " + obj.name)
        v = np.empty((len(mesh.vertices), 3), dtype="f")
        mesh.vertices.foreach_get("co", v.ravel())
        tr = np.asarray(ev.matrix_world, dtype="f")
        v = v @ tr[:3, :3].T + tr[:3, 3]
        if not np.isfinite(v).all():
            raise ValueError("nonfinite coordinates in " + obj.name)
        default = role.get(obj.name, "outer")
        inside = partition(obj, mesh, args)
        if obj.name == args.face and not args.lining and not 0 < len(inside) < len(mesh.polygons):
            raise ValueError("empty wall or empty exterior: verify the group or material")
        offsets = {}
        for poly in mesh.polygons:
            name = "wall" if poly.index in inside else default
            xyz, faces, source = buckets[name]
            if name not in offsets:
                offsets[name] = len(xyz)
                xyz.extend(v.tolist())
            faces.append(tuple(i + offsets[name] for i in poly.vertices))
            source.append((obj.name, poly.index))
    trees = {name: BVHTree.FromPolygons(coords, faces)
             for name, (coords, faces, _) in buckets.items()}
    details = {}
    for a, b in PAIRS:
        hits = trees[a].overlap(trees[b])
        details[a + "/" + b] = {
            "count": len(hits),
            "examples": [[buckets[a][2][i], buckets[b][2][j]] for i, j in hits[:3]],
        }
    return {"polygons": {k: len(v[1]) for k, v in buckets.items()}, "pairs": details}


MOVING = ("upper", "lower", "tongue")
PAIRS = list(itertools.product(MOVING, ("outer", "wall"))) + list(itertools.combinations(MOVING, 2))


def main():
    if not bpy.app.background or not bpy.data.filepath:
        raise RuntimeError("use portrait.py mouth on a saved project")
    args = parse(sys.argv[sys.argv.index("--") + 1:])
    scene = bpy.context.scene
    if args.action:
        rig = scene.objects[args.rig]
        if rig.type != "ARMATURE":
            raise ValueError("expected armature")
        rig.animation_data_create().action = bpy.data.actions[args.action]
    objects, excluded = parts(scene, args)
    if args.frames == "all":
        frames = range(scene.frame_start, scene.frame_end + 1)
    elif args.frames == "current":
        frames = [scene.frame_current]
    else:
        frames = list(dict.fromkeys(map(int, args.frames.split(","))))
    if not frames:
        raise ValueError("empty frame range")
    source = Path(bpy.data.filepath)
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    result = {f: evaluate(scene, objects, args, f) for f in frames}
    actions = {o.name: o.animation_data.action.name for o in scene.objects
               if o.type == "ARMATURE" and o.animation_data and o.animation_data.action}
    report = dict(source_sha256=digest, blender=bpy.app.version_string,
                  selection={k: v for k, v in vars(args).items() if k != "out"},
                  active_rig_actions=actions, excluded=excluded, frames=result,
                  candidate_frames=[f for f, v in result.items() if any(p["count"] for p in v["pairs"].values())],
                  note="Evaluated viewport meshes. Candidate polygon pairs, no signed depth or containment test.")
    with args.out.open("x", encoding="utf8") as fp:
        json.dump(report, fp, ensure_ascii=False, indent=2)
        fp.write("\n")


if __name__ == "__main__":
    main()
