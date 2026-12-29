#!/usr/bin/env python3
"""Route the human-readable constraint table. No Python execution from the table."""

import argparse, json, re, sys
import retest
import face_reference
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[1] / "references" / "constraints.md"
TAGS = set(
    "ref face cheek symmetric eyes layers uv look blink mouth hair accessory bust rig keys retopo motion loop video lyra "
    "nose orbit sclera iris lashes brow lips cavity teeth tongue ears skin profile posed artfit cel clothes hands ribbon sheets apose body independent retest botharms likeness".split()
)


def read_table(text):
    result = {}
    for line in text.splitlines():
        if not line.startswith("|") or line.startswith(("| 编号", "| ---")):
            continue
        cells = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(cells) != 4 or not all(cells):
            raise ValueError("Invalid row " + line)
        name, cond, proof, fix = cells
        if not re.fullmatch("[a-z_]+", name) or name in result:
            raise ValueError("Invalid ID " + name)
        active(cond, set())
        result[name] = {"when": cond, "check": proof, "repair": fix}
    if not result or "scope" not in result or "reopen" not in result:
        raise ValueError("Incomplete table")
    return result


def active(expr, tags):
    if expr == "always":
        return True
    groups = []
    for term in expr.split(","):
        ok = True
        for atom in term.split("+"):
            word = atom.removeprefix("!")
            if word not in TAGS:
                raise ValueError("Unknown tag " + word)
            ok = ok and ((word in tags) != atom.startswith("!"))
        groups.append(ok)
    return any(groups)


def plan(table, tags):
    if not isinstance(tags, (list, set, tuple)) or not tags:
        raise ValueError("Supply nonempty scope tags")
    tags = set(tags)
    if tags - TAGS:
        raise ValueError("Unknown tags " + str(sorted(tags - TAGS)))
    return {k: r for k, r in table.items() if active(r["when"], tags)}


def assess(table, record, root=Path(".")):
    required = plan(table, record["tags"])
    evidence = record["evidence"]
    if not isinstance(evidence, dict) or set(evidence) - set(table):
        raise ValueError("Malformed evidence or unrecognised ID")
    outcomes = {}
    for code, r in required.items():
        item = evidence.get(code, {})
        if not isinstance(item, dict):
            raise ValueError("Invalid entry " + code)
        status = item.get("pass")
        if status is not None and type(status) is not bool:
            raise ValueError("Expected true, false or null")
        proof = item.get("proof", "")
        if not isinstance(proof, str):
            raise ValueError("Proof must be text")
        state = (
            "FAIL" if status is False else "PASS" if status is True and proof.strip() else "PENDING"
        )
        if code == "likeness_match" and state == "PASS":
            paths = record.get("likeness")
            if not isinstance(paths, dict) or not all(paths.get(k) for k in ("lock", "measured")):
                state = "PENDING"
            else:
                try:
                    report = face_reference.load_pair(root / paths["lock"], root / paths["measured"])
                    state = report["state"]
                    if report["rejected"]:
                        proof += " / " + ", ".join(report["rejected"])
                except (OSError, TypeError, ValueError, OverflowError) as e:
                    state, proof = "FAIL", str(e)
        if code == "local_retest" and state == "PASS":
            receipt = record.get("retest") or {}
            if not isinstance(receipt, dict) or not all(receipt.get(k) for k in ("before", "after", "model")):
                state = "PENDING"
            else:
                try:
                    report = retest.compare(*(root / receipt[k] for k in ("before", "after", "model")),
                                            tags=record["tags"])
                    state = report["state"]
                    if state != "PASS":
                        proof += " / " + ", ".join(report["rejected"])
                except (OSError, KeyError, ValueError, TypeError, OverflowError) as e:
                    state, proof = "FAIL", str(e)
        outcomes[code] = {
            "state": state,
            "proof": proof or None,
            "next": r["repair"] if state == "FAIL" else r["check"] if state == "PENDING" else None,
        }
    label = (
        "FAIL"
        if any(o["state"] == "FAIL" for o in outcomes.values())
        else "PENDING"
        if any(o["state"] == "PENDING" for o in outcomes.values())
        else "PASS"
    )
    return {"state": label, "checks": outcomes}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("record", nargs="?", type=Path)
    p.add_argument("--plan", nargs="+", choices=sorted(TAGS))
    a = p.parse_args()
    if bool(a.plan) == bool(a.record):
        p.error("Specify --plan with tags, or supply one completed JSON record")
    rules = read_table(DEFAULT.read_text(encoding="utf8"))
    if a.plan:
        doc = {
            "tags": a.plan,
            "evidence": {
                k: {"pass": None, "proof": "", "criterion": r["check"]}
                for k, r in plan(rules, a.plan).items()
            },
        }
    else:
        doc = assess(rules, json.loads(a.record.read_text(encoding="utf8")), a.record.resolve().parent)
    if a.plan and "local_retest" in doc["evidence"]:
        doc["retest"] = {"before": "", "after": "", "model": ""}
    print(json.dumps(doc, indent=2, ensure_ascii=False))
    if not a.plan:
        sys.exit({"PASS": 0, "FAIL": 1, "PENDING": 2}[doc["state"]])


if __name__ == "__main__":
    main()
