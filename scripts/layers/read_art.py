"""Read an aligned transparent PNG directory or a simple layered PSD. Requires Pillow, NumPy and optionally psd-tools."""

from pathlib import Path
import argparse, json
import numpy as np
from PIL import Image
from collections import deque

NEED = ["head", "eye_L", "eye_R", "mouth"]
NAMES = (
    NEED
    + ["side_head", "nose"]
    + [f"{t}_{s}" for t in ["ear", "brow", "iris", "glint", "lash"] for s in "LR"]
)
H0, H1 = 1.3962, 282.24805


def load(src):
    maps = {}
    if src.is_dir():
        for key in NAMES:
            p = src / (key + ".png")
            if p.is_file():
                with Image.open(p) as im:
                    maps[key] = im.convert("RGBA")
    elif src.suffix.lower() == ".json":
        # A plain sheet can be measured manually. These are synthetic masks
        # in the source coordinate system, not crops or painted texture maps.
        from PIL import ImageDraw

        data = json.loads(src.read_text(encoding="utf-8-sig"))
        w, h = data["canvas"]
        if min(w, h) < 24 or w * h > 32_000_000:
            raise ValueError("检查标注画布大小")
        for name, entry in data["traces"].items():
            if name not in NAMES or name.startswith(("iris_", "glint_")):
                raise ValueError("手工轮廓只接收头、侧面、眼裂、耳、鼻、唇、眉睫 " + name)
            im = Image.new("RGBA", (w, h))
            pen = ImageDraw.Draw(im)
            pts = [tuple(p) for p in entry["points"]]
            if not all(0 < x < w - 1 and 0 < y < h - 1 for x, y in pts):
                raise ValueError("标记超出画布 " + name)
            ink = entry.get(
                "color",
                "#ffdfce"
                if name in ("head", "side_head") or name.startswith("ear_")
                else "#fff8f2"
                if name.startswith("eye_")
                else "#794642",
            )
            if name in ("nose", "mouth") or name.startswith(("brow_", "lash_")):
                if len(pts) < 2:
                    raise ValueError("折线至少需要两个点 " + name)
                pen.line(pts, fill=ink, width=max(1, int(entry.get("width", 2))))
            else:
                if len(pts) < 3:
                    raise ValueError("闭合轮廓需要至少三个点 " + name)
                pen.polygon(pts, fill=ink)
            maps[name] = im
    elif src.suffix.lower() == ".psd":
        from psd_tools import PSDImage

        psd = PSDImage.open(src)
        for layer in psd.descendants():
            name = layer.name.strip()
            if layer.is_group() or name not in NAMES:
                continue
            if name in maps:
                raise ValueError("同名图层 " + name)
            if layer.kind != "pixel":
                raise ValueError("请将此图层光栅化后再试 " + name)
            tile = layer.topil()
            if tile is None:
                continue
            canvas = Image.new("RGBA", psd.size)
            canvas.paste(tile.convert("RGBA"), (layer.left, layer.top))
            maps[name] = canvas
    else:
        raise ValueError("输入应为 PSD 文件、标注 JSON 或透明 PNG 目录")
    for key in NEED:
        if key not in maps:
            raise ValueError(f"缺少 {key}")
    if len(set(im.size for im in maps.values())) > 1:
        raise ValueError("请将各个图层按原画布尺寸导出，保留原偏移")
    return maps


def bounds(a):
    j, i = np.nonzero(a)
    if not len(i):
        raise ValueError("图层没有可见内容")
    return np.array([i.min(), j.min(), i.max() + 1, j.max() + 1], float)


def trace(a, rows, xform, other):
    # Return the two boundaries as pixel edges. Interpolate through tiny breaks.
    b = a if rows else a.T
    ind = np.flatnonzero(b.any(axis=1))
    lo = b[ind].argmax(axis=1)
    hi = b.shape[1] - b[ind, ::-1].argmax(axis=1)
    return np.stack([xform(ind + 0.5), other(lo), other(hi)], axis=1)


def sample(im, x, y):
    a = np.asarray(im)
    return a[np.clip(y.astype("i"), 0, im.height - 1), np.clip(x.astype("i"), 0, im.width - 1)]


def components(mask):
    a = mask.copy()
    bb = bounds(a).astype(int)
    x0, y0, x1, y1 = bb
    out = []
    m = np.pad(a[y0:y1, x0:x1], 1)
    for j, i in np.argwhere(m):
        if not m[j, i]:
            continue
        q = deque([(j, i)])
        m[j, i] = False
        lx, ly, hx, hy = i, j, i, j
        n = 0
        while q:
            y, x = q.popleft()
            lx = min(lx, x)
            ly = min(ly, y)
            hx = max(hx, x)
            hy = max(hy, y)
            n += 1
            for dy, dx in [(0, 1), (1, 0), (0, -1), (-1, 0)]:
                if m[y + dy, x + dx]:
                    m[y + dy, x + dx] = False
                    q.append((y + dy, x + dx))
        out.append((n, [x0 + lx - 1, y0 + ly - 1, x0 + hx, y0 + hy]))
    return [b for n, b in sorted(out, reverse=True)[:2] if n >= 5]


def calibrated(im, dest, scale, cx, top):
    # Orthographic Blender camera F/H covers a square 320 x 320 work area.
    # Convert the original rectangular canvas to those camera bounds as a review overlay.
    r = 1600
    transform = (320 / r / scale, 0, cx - 160 / scale, 0, 320 / r / scale, top - (18 + H0) / scale)
    im.transform(
        (r, r), Image.Transform.AFFINE, transform, resample=Image.Resampling.BILINEAR
    ).save(dest)


def read(src, out):
    raw = load(src)
    masks = {k: np.asarray(v)[:, :, 3] >= 128 for k, v in raw.items()}
    size = raw["head"].size
    for k, m in masks.items():
        if not m.any():
            raise ValueError(f"{k} 为空，请移除空白可选图层")
        if m[[0, -1], :].any() or m[:, [0, -1]].any():
            raise ValueError(f"{k} 碰到画布边缘，请检查是否裁切或保留了不透明背景")
    l, t, r, b = bounds(masks["head"])
    if b - t < 240:
        if b - t < 24:
            raise ValueError("头部像素过少，改用标志点或手工放样")
    scale = (H1 - H0) / (b - t)
    cx = (l + r) * 0.5
    X = lambda x: (x - cx) * scale
    H = lambda y: (y - t) * scale + H0
    box = lambda a: [X(a[0]), H(a[1]), X(a[2]), H(a[3])]
    data = {
        "canvas": [int(i) for i in size],
        "calibration": [cx, t, scale],
        "parts": {},
        "warnings": [],
        "origin": "Front X is image right, work H increases down. L is the character left. Profile looks to image left.",
    }
    if b - t < 240:
        data["warnings"].append("低分辨率原画。需手工复核鼻尖、口角、眼角与虹膜边缘。")
    for side in "LR":
        if "glint_" + side in raw and "iris_" + side not in raw:
            data["warnings"].append("缺少对应完整虹膜，独立高光层未用于试建 " + side)
        if "iris_" + side in raw and "glint_" + side not in raw:
            data["warnings"].append("保留虹膜原色，不叠加模板反光 " + side)
    if src.suffix.lower() == ".json":
        data["warnings"].append("标注轮廓来自手工取样。颜色为引导色，虹膜与缺失部位为模板试形。")
    dest = out / "plates"
    dest.mkdir(exist_ok=True, parents=True)
    for k, m in masks.items():
        bb = bounds(m)
        v = {"box": box(bb)}
        data["parts"][k] = v
        x0, y0, x1, y1 = v["box"]
        im = raw[k]
        if k.endswith("_L") and (x0 + x1) <= 0 or k.endswith("_R") and (x0 + x1) >= 0:
            raise ValueError(f"{k} 位于错误一侧，请按角色自身的左右命名")
        if k == "head":
            v["rows"] = trace(m, True, H, X)
            # Transfer albedo onto point colours. No front-facing bitmap planes are built.
            hh, xx = np.mgrid[-18:302:480j, -160:160:480j]
            pix = sample(im, xx / scale + cx, (hh - H0) / scale + t)
            np.save(dest / "skin.npy", pix, allow_pickle=False)
            reference = (src if src.is_dir() else src.parent) / "Front.png"
            if not reference.exists() and src.is_dir() and src.name == "layers":
                reference = src.parent / "Front.png"
            if reference.exists() and src.suffix.lower() != ".json":
                with Image.open(reference) as painted:
                    if painted.size != im.size:
                        raise ValueError("Front.png 应保留原画布尺寸")
                    calibrated(painted.convert("RGBA"), dest / "head.png", scale, cx, t)
            else:
                calibrated(im, dest / "head.png", scale, cx, t)
        if k == "side_head":
            sx = (H1 - H0) / (bb[3] - bb[1])
            v["rows"] = trace(
                m,
                True,
                lambda y: (y - bb[1]) * sx + H0,
                lambda x: (x - (bb[2] + bb[0]) / 2) * sx + 1.0,
            )
            calibrated(im, dest / "side_head.png", sx, (bb[2] + bb[0]) / 2 - 1 / sx, bb[1])
        if k.startswith(("eye_", "brow_")) or k == "mouth":
            v["columns"] = trace(m, False, X, H)
        if k.startswith("eye_"):
            if not 40 < x1 - x0 < 83 or not 21 < y1 - y0 < 55:
                data["warnings"].append(k + " 与示例眼窗大小差异大，请复查眼角和闭眼")
            if np.mean(m[int(bb[1]) : int(bb[3]), int(bb[0]) : int(bb[2])]) < 0.38:
                raise ValueError(k + " 应为填满的眼裂轮廓，请补齐虹膜后方空缺")
        if k.startswith("glint_"):
            v["glints"] = [box(q) for q in components(m)]
        if k.startswith(("brow_", "lash_")) or k in ("mouth", "nose"):
            v["rgb"] = np.median(np.asarray(im)[m, :3], axis=0)
        if k.startswith("iris_"):
            # A complete iris is needed for gaze. Keep highlights on a separate layer.
            side = k[-1]
            if np.mean(m[int(bb[1]) : int(bb[3]), int(bb[0]) : int(bb[2])]) < 0.61:
                raise ValueError(k + " 请提交未被眼皮裁去的完整虹膜，瞳孔可直接画在其中")
            uv = np.arange(768, dtype=float) / 768 * 2 - 1 + 1 / 768
            u, vv = np.meshgrid(uv, uv)
            rr = np.maximum(
                1, np.hypot(u, vv) / max(0.82, 1 - 4 / min(bb[2] - bb[0], bb[3] - bb[1]))
            )
            uvx = (bb[0] + bb[2] + (bb[2] - bb[0]) * u / rr) / 2
            uvy = (bb[1] + bb[3] + (bb[3] - bb[1]) * vv / rr) / 2
            img = sample(im, uvx, uvy)
            # Extend into transparent corners with the nearest opaque radial sample.
            for t0 in (0.97, 0.92, 0.85, 0.7, 0.5):
                miss = img[:, :, 3] < 128
                if not np.any(miss):
                    break
                img[miss] = sample(
                    im,
                    (uvx[miss] - (bb[0] + bb[2]) / 2) * t0 + (bb[0] + bb[2]) / 2,
                    (uvy[miss] - (bb[1] + bb[3]) / 2) * t0 + (bb[1] + bb[3]) / 2,
                )
            Image.fromarray(img[:, :, :3]).save(dest / f"Iris_{side}.png")
    if not "side_head" in raw:
        data["warnings"].append("没有侧面，保留星涡模板的头深、鼻梁与后脑曲线")
    if not 24 < data["parts"]["mouth"]["box"][2] - data["parts"]["mouth"]["box"][0] < 59:
        data["warnings"].append("嘴宽与示例差异较大，张嘴、露齿和收圆需要人工复核")
    if data["parts"]["mouth"]["box"][3] - data["parts"]["mouth"]["box"][1] > 11:
        raise ValueError("mouth 请输入中性闭嘴缝线，张口图用于后续表情校正")

    def norm(v):
        if isinstance(v, dict):
            return {k: norm(j) for k, j in v.items()}
        if isinstance(v, (list, tuple)):
            return [norm(j) for j in v]
        if isinstance(v, np.ndarray):
            return np.round(v, 5).tolist()
        if isinstance(v, (float, np.floating)):
            return round(float(v), 6)
        return v

    (out / "art.json").write_text(
        json.dumps(norm(data), ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8"
    )
    print(len(raw), "plates", size, "head pixels", int(b - t), data["warnings"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("art", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    read(args.art, args.out)
