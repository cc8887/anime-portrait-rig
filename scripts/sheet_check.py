"""Diagnose vertical registration of two independently measured neutral views."""
import argparse
import csv
import json
import math
from pathlib import Path

HEADER = ["view", "crown", "eye", "chin", "nose_base", "mouth"]


def diagnose(stream):
    reader = csv.DictReader(stream)
    if reader.fieldnames != HEADER:
        raise ValueError("Expected columns: " + ",".join(HEADER))
    views = {}
    for row in reader:
        k = row["view"]
        if k not in ("front", "side") or k in views or None in row:
            raise ValueError("Expected one front row and one side row")
        v = {}
        for name in HEADER[1:]:
            cell = row[name]
            if cell is None:
                raise ValueError(f"Missing cell {k}.{name}")
            if not cell.strip() and name in ("nose_base", "mouth"):
                continue
            x = float(cell)
            if not math.isfinite(x):
                raise ValueError(f"Non-finite {k}.{name}")
            v[name] = x
        if not v["crown"] < v["eye"] < v["chin"]:
            raise ValueError(f"{k}: expected crown < eye < chin (y down)")
        for name in ("nose_base", "mouth"):
            if name in v and not v["eye"] < v[name] < v["chin"]:
                raise ValueError(f"Check {k}.{name} against eye and chin")
        if "mouth" in v and "nose_base" in v and v["mouth"] <= v["nose_base"]:
            raise ValueError(f"{k}: check nose_base and mouth order")
        views[k] = v
    if set(views) != {"front", "side"}:
        raise ValueError("Need both front and side")
    f, s = views["front"], views["side"]

    def ratio(start, end):
        return (f[end] - f[start]) / (s[end] - s[start])

    overall = ratio("crown", "chin")
    upper, lower = ratio("crown", "eye"), ratio("eye", "chin")
    errors = {}
    for k in HEADER[1:]:
        if k not in f or k not in s:
            errors[k] = None
            continue
        uniform = f["crown"] + overall * (s[k] - s["crown"])
        segmented = f["eye"] + (upper if s[k] < s["eye"] else lower) * (s[k] - s["eye"])
        errors[k] = {"uniform": uniform - f[k], "piecewise": segmented - f[k]}
    return {"raw_y_px": views, "side_to_front": {"whole": overall, "above_eye": upper,
            "below_eye": lower}, "residual_y_px": errors,
            "note": "Diagnostic only. Crown and chin constrain both fits. The eye also constrains the piecewise fit."}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    args = p.parse_args()
    try:
        with args.csv.open(encoding="utf-8-sig", newline="") as stream:
            print(json.dumps(diagnose(stream), indent=2, allow_nan=False))
    except (OSError, ValueError, csv.Error, OverflowError) as exc:
        p.error(str(exc))
