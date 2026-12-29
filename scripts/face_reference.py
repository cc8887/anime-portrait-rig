"""Compare a measured candidate against an explicit, potentially older design."""
import argparse
import json
import math
from pathlib import Path


def text(value, field):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be nonempty text")
    return value


def number(value, field):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{field} must be a finite number")
    return value


def compare(lock, measured):
    if not isinstance(lock, dict) or not isinstance(measured, dict):
        raise ValueError("Expected two JSON objects")
    for key in ("reference", "baseline", "space"):
        text(lock.get(key), key)
    text(measured.get("source"), "source")
    if measured.get("space") != lock["space"]:
        raise ValueError("Coordinate, projection or measurement conventions differ")
    metrics, values = lock.get("metrics"), measured.get("values")
    if not isinstance(metrics, dict) or not metrics or not isinstance(values, dict):
        raise ValueError("Expected nonempty metrics and corresponding values")
    if values.keys() != metrics.keys():
        raise ValueError(f"Metric mismatch: {sorted(metrics.keys() ^ values.keys())}")
    rows = {}
    for name, fields in metrics.items():
        text(name, "metric")
        if not isinstance(fields, dict):
            raise ValueError(f"{name} needs a target, baseline, unit and tolerance")
        unit = text(fields.get("unit"), name)
        target, before, tol = (number(fields.get(k), name) for k in ("target", "before", "tolerance"))
        if tol < 0:
            raise ValueError(f"Negative tolerance for {name}")
        after = number(values[name], name)
        diff, prev = number(after - target, name), number(before - target, name)
        rows[name] = dict(unit=unit, target=target, before=before, after=after, tolerance=tol,
                          previous_error=prev, error=diff, improvement=abs(prev)-abs(diff),
                          ok=abs(diff) <= tol)
    failed = [name for name, row in rows.items() if not row["ok"]]
    return dict(state="FAIL" if failed else "PASS", rejected=failed, metrics=rows,
                reference=lock["reference"], baseline=lock["baseline"], source=measured["source"],
                space=lock["space"], unseen=lock.get("unseen", {}))


def load_pair(lock, measured):
    if lock.resolve() == measured.resolve():
        raise ValueError("Keep the approved measurements separate from the candidate")
    return compare(*(json.loads(p.read_text(encoding="utf8")) for p in (lock, measured)))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lock", type=Path)
    parser.add_argument("measured", type=Path)
    args = parser.parse_args()
    try:
        result = load_pair(args.lock, args.measured)
    except (OSError, TypeError, ValueError, OverflowError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(int(bool(result["rejected"])))
