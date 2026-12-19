"""Triangulate homologous landmarks from calibrated orthographic drawings.

Coordinate origin is each camera's common aim, x right, y posterior, z up.
Set role=check to exclude an observation from solving and measure its residual.
"""

import argparse, csv, math
from pathlib import Path
import numpy as np


def main():
    p = argparse.ArgumentParser()
    p.add_argument("csv", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    samples = {}
    with args.csv.open(encoding="utf-8-sig", newline="") as fp:
        for row in csv.DictReader(fp):
            yaw, el, cx, cy, scale, u, v, w = (
                float(row[k]) for k in ("yaw", "elevation", "cx", "cy", "scale", "u", "v", "weight")
            )
            if not np.isfinite([yaw, el, cx, cy, scale, u, v, w]).all() or min(scale, w) <= 0:
                raise ValueError(row)
            role = row["role"]
            if role not in ("fit", "check"):
                raise ValueError(role)
            a, b = np.deg2rad([yaw, el])
            s, c = np.sin(a), np.cos(a)
            mat = np.array([[c, s, 0], [-s * np.sin(b), c * np.sin(b), np.cos(b)]]) * scale
            obs = np.array([u - cx, cy - v])
            samples.setdefault((row["stage"], row["pose"], row["point"]), []).append(
                (mat, obs, math.sqrt(w), role, row["view"])
            )
    if not samples:
        raise ValueError("没有有效观测")
    if args.out.exists() and any(args.out.iterdir()):
        raise FileExistsError(args.out)
    args.out.mkdir(exist_ok=True, parents=True)
    with (
        (args.out / "points.csv").open("w", newline="", encoding="utf-8-sig") as fp,
        (args.out / "residuals.csv").open("w", newline="", encoding="utf-8-sig") as fd,
    ):
        result = csv.writer(fp)
        details = csv.writer(fd)
        result.writerow(["stage", "pose", "point", "X", "Y", "Z", "rank", "condition", "status"])
        details.writerow(["stage", "pose", "point", "view", "role", "du_px", "dv_px", "error_px"])
        for key, group in samples.items():
            active = [(m * w, z * w) for m, z, w, r, _ in group if r == "fit"]
            if not active:
                raise ValueError("没有 fit 行 " + str(key))
            M, Y = zip(*active)
            x, _, rank, singular = np.linalg.lstsq(np.vstack(M), np.hstack(Y), rcond=None)
            if rank < 3:
                result.writerow([*key, "", "", "", rank, "", "缺少独立角度"])
                continue
            condition = singular[0] / singular[-1]
            result.writerow(
                [
                    *key,
                    *x.round(7),
                    rank,
                    round(condition, 3),
                    "角度过近，复核深度" if condition > 25 else "可解，复核残差",
                ]
            )
            for m, z, _, role, view in group:
                dx, dy = m @ x - z
                details.writerow(
                    [*key, view, role, round(dx, 4), round(-dy, 4), round(math.hypot(dx, dy), 4)]
                )
    print("Landmark groups", len(samples))


if __name__ == "__main__":
    main()
