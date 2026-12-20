"""Bind each measurement to a saved model, locked design and fresh inspection images."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path

# Each role is a separate observation, even when one contact sheet covers several views.
FIELDS = {
    "head": "H W W85 W95 depth front45 back45 front90 back90",
    "neck": "neck_width notch rest_clear rest_visible",
    "pose": "art_error",
    "motion": "return_error",
}
VIEWS = {"head": "front oblique side", "neck": "bare_collar dressed",
         "pose": "art", "motion": "mid return"}
ARM = "shoulder elbow wrist forearm skin cuff bone".split()


def required(groups):
    if not isinstance(groups, list) or len(groups) != len(set(groups)):
        raise ValueError("Expected unique groups")
    fields, views = set(), {"detail"}
    for g in groups:
        if g in ("arm.L", "arm.R"):
            fields.update(g + "." + k for k in ARM)
            views.update(["arms", "arm_side"])
        elif g in FIELDS:
            fields.update(FIELDS[g].split())
            views.update(VIEWS[g].split())
        else:
            raise ValueError("Unknown group " + str(g))
    if {"neck", "pose"} <= set(groups):
        fields.update(["pose_height", "pose_width", "pose_clear_width"])
        views.add("bare_art")
    return fields, views


def read(path):
    def unique(items):
        data = dict(items)
        if len(data) != len(items):
            raise ValueError("Duplicate JSON key")
        return data
    return json.loads(Path(path).read_text(encoding="utf8"), object_pairs_hook=unique)


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    if h.digest() == hashlib.sha256().digest():
        raise ValueError("Empty evidence " + str(path))
    return h.hexdigest()


def number(x):
    return type(x) in (float, int) and math.isfinite(x)


def validate(spec, data):
    fields, views = required(spec["groups"])
    limits, unknown = spec["limits"], spec.get("unseen", {})
    if not isinstance(limits, dict) or not limits or not isinstance(unknown, dict):
        raise ValueError("Need measured limits and an optional unseen map")
    if set(limits) & set(unknown) or any(not isinstance(s, str) or not s.strip() for s in unknown.values()):
        raise ValueError("Explain each unobservable metric and exclude it from scores")
    missing = fields - limits.keys() - unknown.keys()
    if missing:
        raise ValueError("Missing criteria " + str(sorted(missing)))
    for g in spec["groups"]:
        measured = {"head": {"H", "W", "W85", "W95", "depth"},
                    "neck": {"neck_width"}}.get(g, set())
        if g.startswith("arm."):
            measured = {g + ".bone", g + ".forearm"}
        if measured - limits.keys():
            raise ValueError("Missing measurable geometry for " + g)
        own = set(FIELDS[g].split()) if g in FIELDS else {g + "." + f for f in ARM}
        if not own.intersection(limits):
            raise ValueError("No measured metric for " + g)
    for k, pair in limits.items():
        if (not k.strip() or not isinstance(pair, list) or len(pair) != 2 or
                not all(map(number, pair)) or pair[1] < 0):
            raise ValueError("Need [target, nonnegative tolerance] for " + k)
    values = data["values"]
    if not isinstance(values, dict) or set(values) != set(limits) or not all(map(number, values.values())):
        raise ValueError("Measure every declared value with a finite number")
    if not isinstance(data["lock"], dict) or not data["lock"]:
        raise ValueError("Include the actual camera and frame lock")
    json.dumps(data["lock"], allow_nan=False)
    if not isinstance(data["views"], dict) or views - data["views"].keys():
        raise ValueError("Need inspection images " + str(sorted(views)))
    if not isinstance(data["review"], str) or not data["review"].strip():
        raise ValueError("Record observations from the actual views")
    if type(data["visual_ok"]) is not bool:
        raise ValueError("Set visual_ok only after inspecting all views")


def collect(root, spec_path, model_path, data_path):
    spec, data = read(spec_path), read(data_path)
    validate(spec, data)
    def item(path):
        return {"path": os.path.relpath(path, root), "sha256": digest(path)}
    views = {}
    for role, name in data["views"].items():
        p = Path(data_path).parent / name
        if p.suffix.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
            raise ValueError("Use a rendered image for " + role)
        with p.open("rb") as stream:
            sig = stream.read(12)
        if not (sig.startswith((b"\x89PNG\r\n\x1a\n", b"\xff\xd8\xff")) or
                (sig[:4] == b"RIFF" and sig[8:] == b"WEBP")):
            raise ValueError("Invalid image header for " + role)
        views[role] = item(p)
    return dict(spec=item(spec_path), model=item(model_path), data=item(data_path), views=views)


def load(path):
    path = Path(path).resolve()
    s = read(path)
    spec, model, data = [path.parent / s[k]["path"] for k in ("spec", "model", "data")]
    if s != collect(path.parent, spec, model, data):
        raise ValueError("Stale receipt, files changed after capture: " + str(path))
    return s, read(spec), read(data)


def compare(before, after, model, tags=()):
    old, _, a = load(before)
    new, spec, b = load(after)
    if old["spec"]["sha256"] != new["spec"]["sha256"] or a["lock"] != b["lock"]:
        raise ValueError("Design or camera changed. Re-measure both versions")
    if new["model"]["sha256"] != digest(model):
        raise ValueError("Final model differs from the measured candidate")
    if new["model"]["sha256"] == old["model"]["sha256"]:
        raise ValueError("Duplicate model. Supply the actual before and after versions")
    if set(a["views"]) != set(b["views"]):
        raise ValueError("Different inspection views")
    # Identical pixels are valid for unaffected regions, reusing a source path is not.
    paths = lambda p, row: {(Path(p).parent / v["path"]).resolve() for v in row["views"].values()}
    if paths(before, old) & paths(after, new):
        raise ValueError("Preserve separate before and after renders")
    groups = set(spec["groups"])
    needed = {g for g, t in [("head", {"face", "profile"}), ("neck", {"bust"}),
                              ("pose", {"artfit", "posed"}), ("motion", {"motion"})]
              if set(tags) & t}
    if "botharms" in tags:
        needed.update(["arm.L", "arm.R"])
    if needed - groups or ("hands" in tags and not groups.intersection({"arm.L", "arm.R"})):
        raise ValueError("Retest does not cover task scope")
    rows = {}
    for k, (target, tolerance) in spec["limits"].items():
        x, y = a["values"][k], b["values"][k]
        rows[k] = dict(before=x, after=y, delta=y-x, target=target, tolerance=tolerance,
                       error=y-target, ok=abs(y-target) <= tolerance)
    rejected = [k for k, r in rows.items() if not r["ok"]]
    if not b["visual_ok"]:
        rejected.append("visual")
    return dict(state="FAIL" if rejected else "PASS", rejected=rejected, metrics=rows,
                unseen=spec.get("unseen", {}), review=b["review"], model=new["model"]["sha256"])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="action", required=True)
    capture = sub.add_parser("stamp")
    for key in ("spec", "model", "data", "out"):
        capture.add_argument(key, type=Path)
    check = sub.add_parser("check")
    for key in ("before", "after", "model"):
        check.add_argument(key, type=Path)
    args = cli.parse_args()
    try:
        if args.action == "stamp":
            result = collect(args.out.resolve().parent, args.spec, args.model, args.data)
            with args.out.open("x", encoding="utf8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            return 0
        result = compare(args.before, args.after, args.model)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return int(result["state"] != "PASS")
    except (ValueError, OSError, KeyError, TypeError, OverflowError) as e:
        cli.error(str(e))


if __name__ == "__main__":
    raise SystemExit(main())
