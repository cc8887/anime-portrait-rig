"""Extract indexed reference frames only. Times are relative to the video start."""

import argparse, csv, json, shutil, subprocess, math
from pathlib import Path
from fractions import Fraction


def main():
    p = argparse.ArgumentParser(description="视频取样并记录时间。只读取本地视频。")
    p.add_argument("video", type=Path)
    p.add_argument("out", type=Path)
    choice = p.add_mutually_exclusive_group()
    choice.add_argument("--count", type=int, default=12)
    choice.add_argument("--times", nargs="+", type=float)
    choice.add_argument("--steps", type=Path, help="CSV 须有原片开始秒，可选步骤与部位列")
    p.add_argument("--cols", type=int, default=4)
    p.add_argument("--width", type=int, default=336)
    args = p.parse_args()
    if args.width < 16 or args.cols < 1:
        p.error("width 至少为 16，cols 至少为 1")
    v = args.video.resolve()
    if not v.is_file():
        p.error("找不到视频")
    for app in ("ffmpeg", "ffprobe"):
        if not shutil.which(app):
            p.error("请准备 " + app)
    meta = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height,avg_frame_rate,duration,nb_frames:format=duration",
                "-of",
                "json",
                str(v),
            ]
        )
    )
    stream = meta["streams"][0]
    duration = float(stream.get("duration") or meta["format"]["duration"])
    try:
        fps = float(Fraction(stream["avg_frame_rate"]))
    except (KeyError, ZeroDivisionError, ValueError):
        fps = None
    if not 1 <= args.count <= 1000:
        p.error("count 应为 1–1000")
    if args.steps:
        with args.steps.open(encoding="utf-8-sig", newline="") as fp:
            items = [
                (float(r["原片开始秒"]), r.get("步骤", ""), r.get("部位", ""))
                for r in csv.DictReader(fp)
            ]
    else:
        items = [
            (s, "", "")
            for s in (args.times or [duration * (i + 0.5) / args.count for i in range(args.count)])
        ]
    if not items or any(not 0 <= s < duration for s, _, _ in items):
        p.error("检查视频长度与取样时间")
    root = args.out
    if root.exists() and any(root.iterdir()):
        raise FileExistsError(root)
    root.mkdir(parents=True, exist_ok=True)
    (root / "source.json").write_text(
        json.dumps(dict(name=v.name, metadata=meta), ensure_ascii=False, indent=2), encoding="utf-8"
    )
    with (root / "frames.csv").open("w", newline="", encoding="utf-8-sig") as fp:
        log = csv.writer(fp)
        log.writerow(
            [
                "文件",
                "请求秒",
                "估计原片帧号_从0起",
                "步骤",
                "部位",
                "可见变化",
                "推断操作",
                "待证实",
            ]
        )
        for i, (t, step, part) in enumerate(items, 1):
            f = root / f"frame_{i:04d}.png"
            subprocess.run(
                [
                    "ffmpeg",
                    "-loglevel",
                    "error",
                    "-nostdin",
                    "-n",
                    "-ss",
                    f"{t:.7f}",
                    "-i",
                    str(v),
                    "-map",
                    "0:v:0",
                    "-frames:v",
                    "1",
                    "-threads",
                    "1",
                    str(f),
                ],
                check=True,
            )
            if not f.is_file() or not f.stat().st_size:
                raise ValueError(f"未取到 {t} 秒的帧，请向前移动取样时间")
            log.writerow(
                [f.name, round(t, 6), round(t * fps) if fps else "", step, part, "", "", ""]
            )
    print(len(items), root / "frames.csv")
    times = [t for t, _, _ in items]
    index = [{"file": f"frame_{i:04d}.png", "requested_seconds": t} for i, t in enumerate(times, 1)]
    contact_sheet(root, meta, index, times, args)


def contact_sheet(out, meta, items, times, a):
    (out / "index.json").write_text(
        json.dumps({"media": meta, "frames": items}, ensure_ascii=False, indent=2), encoding="utf8"
    )
    try:
        from PIL import Image, ImageDraw, ImageOps
    except ImportError:
        print("Frames and index saved. Install Pillow for the optional contact sheet")
        return
    w = a.width
    h = round(w * 0.64)
    cols = min(len(items), a.cols)
    if w * cols * (h + 26) * math.ceil(len(items) / cols) > 100_000_000:
        print("已保存原帧与索引。拼图过大，请缩小 --width 或减少帧数")
        return
    sheet = Image.new("RGB", (w * cols, (h + 26) * math.ceil(len(items) / cols)), "#161627")
    draw = ImageDraw.Draw(sheet)
    for i, (t, entry) in enumerate(zip(times, items)):
        with Image.open(out / entry["file"]) as im:
            thumb = ImageOps.contain(im.convert("RGB"), (w - 4, h - 4))
            x = i % cols * w
            y = i // cols * (h + 26)
            sheet.paste(thumb, (x + (w - thumb.width) // 2, y + (h - thumb.height) // 2))
            draw.text(
                (x + 10, y + h + 3),
                f"{i + 1:02d}    {int(t // 60):02d}:{t % 60:05.2f}",
                fill="#f7d697",
            )
    sheet.save(out / "sheet.jpg", quality=94)


if __name__ == "__main__":
    main()
