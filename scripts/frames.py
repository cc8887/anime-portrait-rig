#!/usr/bin/env python3
"""Extract original video frames at explicit seconds plus a labelled contact sheet."""

from pathlib import Path
import argparse, json, subprocess, shutil, math


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("video", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument(
        "--times", type=float, nargs="+", help="Seconds from the start. Default: 12 evenly spaced frames"
    )
    p.add_argument("--count", type=int, default=12)
    p.add_argument("--cols", type=int, default=4)
    p.add_argument("--width", type=int, default=336)
    a = p.parse_args()
    if not a.video.is_file() or not all(shutil.which(s) for s in ["ffmpeg", "ffprobe"]):
        p.error("Need a video, ffmpeg and ffprobe")
    if a.out.exists():
        p.error("Output directory already exists. Choose a new one")
    if min(a.cols, a.width, a.count) < 1:
        p.error("Use positive arguments")
    meta = json.loads(
        subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "format=duration:stream=width,height,avg_frame_rate",
                "-of",
                "json",
                str(a.video.resolve()),
            ]
        )
    )
    duration = float(meta["format"]["duration"])
    times = a.times or [(i + 0.5) * duration / a.count for i in range(a.count)]
    if any(not math.isfinite(x) or x < 0 or x >= duration for x in times):
        p.error("Times must lie inside the video")
    out = a.out.resolve()
    out.mkdir(parents=True)
    items = []
    for i, t in enumerate(times):
        name = f"frame_{i + 1:04d}.png"
        subprocess.run(
            [
                "ffmpeg",
                "-nostdin",
                "-loglevel",
                "error",
                "-ss",
                str(t),
                "-i",
                str(a.video.resolve()),
                "-map",
                "0:v:0",
                "-frames:v",
                "1",
                str(out / name),
            ],
            check=True,
        )
        if not (out / name).is_file():
            raise SystemExit(f"No frame near {t}. Try an earlier timestamp")
        items.append({"file": name, "requested_seconds": t})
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
    sheet = Image.new("RGB", (w * cols, (h + 26) * math.ceil(len(items) / cols)), "#161627")
    draw = ImageDraw.Draw(sheet)
    for i, (t, entry) in enumerate(zip(times, items)):
        with Image.open(out / entry["file"]) as im:
            thumb = ImageOps.contain(im.convert("RGB"), (w - 4, h - 4))
            x = i % cols * w
            y = i // cols * (h + 26)
            sheet.paste(thumb, (x + (w - thumb.width) // 2, y + (h - thumb.height) // 2))
            draw.text(
                (x + 10, y + h + 3), f"{i + 1:02d}    {int(t // 60):02d}:{t % 60:05.2f}", fill="#f7d697"
            )
    sheet.save(out / "sheet.jpg", quality=94)


if __name__ == "__main__":
    main()
