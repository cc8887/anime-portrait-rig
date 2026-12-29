"""Select component guides and evidence without opening Blender or editing the model."""

import argparse
import json
from pathlib import Path
import check_evidence as checks

GUIDES = Path(__file__).resolve().parents[1] / "references" / "components"
# Order also controls guide order. Dependencies are read-only inspection targets.
PARTS = {
    "face": ("face", "nose orbit lips ears"),
    "nose": ("face nose", "face lips"),
    "orbit": ("face eyes orbit", "face brow sclera iris lashes"),
    "sclera": ("eyes layers sclera", "orbit iris"),
    "iris": ("eyes iris", "sclera orbit"),
    "lashes": ("eyes lashes", "orbit"),
    "brow": ("brow", "face orbit"),
    "lips": ("face lips", "nose cavity"),
    "cavity": ("cavity", "lips teeth tongue"),
    "teeth": ("teeth", "cavity lips tongue"),
    "tongue": ("tongue", "cavity teeth lips"),
    "ears": ("ears", "face hair"),
    "skin": ("skin", "face"),
    "hair": ("hair", "face ears brow"),
    "bust": ("bust", "face clothes"),
    "clothes": ("clothes", "bust hands ribbon"),
    "hands": ("hands", "clothes"),
    "ribbon": ("ribbon", "clothes bust"),
    "accessory": ("accessory", "ears nose lashes"),
    "rig": ("rig", "orbit lips"),
    "body": ("body", "bust clothes rig"),
}
BARE = "face nose orbit sclera iris lashes brow lips cavity teeth tongue ears skin".split()


def select(parts, extra=()):
    tags = set(extra)
    ordered = [k for k in PARTS if k in parts]
    if not ordered or set(parts) - PARTS.keys():
        raise ValueError("unknown or empty component list")
    touched = set()
    for k in ordered:
        scope, check = PARTS[k]
        tags.update(scope.split())
        touched.update(check.split())
    files = {k: f"references/components/{k}.md" for k in ordered}
    for k in files:
        if not (GUIDES / (k + ".md")).is_file():
            raise FileNotFoundError(files[k])
    exact = checks.plan(checks.read_table(checks.DEFAULT.read_text(encoding="utf8")), tags)
    support = []
    if tags & {"face", "nose", "orbit", "likeness"}:
        support.append("references/face-design.md")
    if tags & {"orbit", "brow", "sclera", "iris", "lashes"}:
        support.append("references/orbit-fit.md")
    if tags & {"sheets", "apose", "independent"}:
        support.append("references/neutral.md")
    if tags & {"posed", "artfit", "sheets"}:
        support.append("references/input.md")
    if tags & {"posed", "artfit"}:
        support.append("references/artwork-fit.md")
    if "local_retest" in exact:
        support.append("references/retest.md")
    if "cel" in tags:
        support.append("references/cel.md")
    if any(k in tags for k in ("mouth", "cavity", "teeth", "tongue")):
        support.append("references/validation.md")
    result = dict(
        parts=ordered,
        support=support,
        read=files,
        inspect_only=sorted(touched - set(ordered)),
        tags=sorted(tags),
        evidence={
            k: {"pass": None, "proof": "", "criterion": v["check"]} for k, v in exact.items()
        },
    )
    if "local_retest" in exact:
        result["retest"] = {"before": "", "after": "", "model": ""}
    if "likeness" in tags:
        result["likeness"] = {"lock": "", "measured": ""}
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("parts", nargs="+", choices=list(PARTS) + ["bare"])
    p.add_argument("--tags", nargs="+", choices=sorted(checks.TAGS), default=[])
    args = p.parse_args()
    parts = [k for k in args.parts if k != "bare"]
    if "bare" in args.parts:
        parts += BARE
    print(json.dumps(select(parts, args.tags), ensure_ascii=False, indent=2))
