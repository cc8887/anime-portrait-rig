#!/usr/bin/env python3
"""Rebuild Lyra in a fresh directory with stock Blender. Never open a working file."""

import argparse, os, subprocess, shutil, time
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", type=Path, help="New, nonexistent directory")
    ap.add_argument("--blender", default="blender")
    ap.add_argument("--threads", type=int, default=4)
    ap.add_argument("--skip-tests", action="store_true", help="Create files only. No validation claim.")
    ap.add_argument(
        "--stills", action="store_true", help="Render frames 16 and 52 from the rebuilt animation"
    )
    a = ap.parse_args()
    if not shutil.which(a.blender):
        ap.error("Blender executable unavailable")
    dest = a.out.resolve()
    if dest.exists():
        ap.error("Choose a new output directory to protect existing files")
    if a.threads < 1:
        ap.error("Use at least one thread")
    dest.mkdir(parents=True)
    for src in (HERE / "examples/lyra").glob("*.py"):
        shutil.copy2(src, dest / src.name)

    def run(tag, *opts):
        log = dest / (tag + ".log")
        opts = [str(dest / q) if q.endswith((".blend", ".py")) else q for q in opts]
        cmd = [
            a.blender,
            "-b",
            "--factory-startup",
            "-t",
            str(a.threads),
            "--python-exit-code",
            "1",
            *opts,
        ]
        print("Running", tag, flush=True)
        with log.open("w") as f:
            r = subprocess.run(
                cmd,
                cwd=dest,
                env=dict(os.environ, OPENBLAS_NUM_THREADS="1", PWD=str(dest)),
                stdout=f,
                stderr=subprocess.STDOUT,
            )
        if r.returncode:
            raise SystemExit(f"{tag} failed, see {log}")

    run("01_model", "-P", "build_lyra.py")
    if not a.skip_tests:
        run("02_cage", "Lyra_v3.blend", "-P", "verify_lyra.py")
    run("03_bind", "Lyra_v3.blend", "-P", "bind_lyra.py")
    if not a.skip_tests:
        for i, n in enumerate(("Rig", "Wink"), 4):
            run(f"0{i}_{n}", f"Lyra_{n}_v5.blend", "-P", "verify_rig.py")
    if a.stills:
        run("06_stills", "Lyra_Wink_v5.blend", "-o", "//preview_####", "-F", "PNG", "-f", "16,52")
    for n in ["Lyra_v3.blend", "Lyra_Rig_v5.blend", "Lyra_Wink_v5.blend"]:
        if not (dest / n).is_file():
            raise SystemExit(f"Missing {n}")
    print("Built only" if a.skip_tests else "Build and regression tests completed", dest)


if __name__ == "__main__":
    main()
