"""Measure the nose and mouth in native transparent orthographic images.

Usage: python source/measure.py OUTPUT_DIRECTORY [OLD_RENDER_FOLDER]
Use the same zoom and camera framing as render.py for both versions.
The measurements include the rendered outline. They describe an image,
not unknown landmark depths in the original character design.
"""

from pathlib import Path
from PIL import Image
import numpy as np
import json
import sys


def measure(root):
    def unpack(i):
        a = np.array(Image.open(next(root.glob("%02d_*.png" % i))).convert("RGBA"))
        z, x = np.indices(a.shape[:2])
        x = (x + 0.5 - a.shape[1] / 2) / (a.shape[1] / 74.0)
        z = 415 + (z + 0.5 - a.shape[0] / 2) / (a.shape[0] / 74.0)
        return x, z, a

    def box(u, v, m):
        return [
            round(float(x), 2)
            for x in [u[m].min(), v[m].min(), u[m].max(), v[m].max(), np.ptp(u[m]), np.ptp(v[m])]
        ]

    x, z, a = unpack(21)
    mask = (z >= 400) & (z < 410) & (a[:, :, 3] > 127)
    xx = x + 210
    tip = xx[mask].min()
    h = np.median(z[mask & (xx == tip)])
    d = {"profile_nose_tip": [round(float(tip), 2), round(float(h), 2)]}
    area = (xx > 203.6) & (xx < 206) & (z > 424) & (z < 425.9)
    d["profile_background_pixels_inside_seam"] = int(np.sum((a[:, :, 3] < 128) & area))
    for pose, k in [("neutral", 20), ("laugh", 22)]:
        x, z, a = unpack(k)
        mouth = (abs(x) < 20) & (z > 417) & (z < 437) & (a[:, :, 1] < 180) & (a[:, :, 3] > 127)
        d[pose + "_ink_bounds"] = box(x, z, mouth)
        if pose == "neutral":
            central = mouth & (abs(x) < 0.5)
            d["neutral_centre_z"] = round(float(np.median(z[central])), 2)
        else:
            teeth = (abs(x) < 1) & (z > 417) & (z < 425) & (a[:, :, 1] > 240)
            if teeth.any():
                d["laugh_central_teeth_height"] = round(float(np.ptp(z[teeth])), 2)
    return d


if __name__ == "__main__":
    D = Path(sys.argv[1])
    renders = D / "renders"
    results = {
        "coordinates": "1344x756 sheet. Profile x in page, front x from midline. z down. Mouth ink boxes = [x0, z0, x1, z1, width, height]. Including visible outline.",
        "method": "Same orthographic close-ups, 12 samples per sheet unit on each axis. Alpha > 127. Mouth G < 180. Teeth G > 240 within the central upper lip opening. Seam check samples profile alpha in the box 203.6 < x < 206 and 424 < z < 425.9.",
        "V3": measure(renders),
    }
    if len(sys.argv) > 2:
        results["V2"] = measure(Path(sys.argv[2]))
    print(results)
    (D / "feature-check.json").write_text(json.dumps(results, indent=2))
