"""Single entry point. All paths may be absolute. All jobs write into a fresh directory."""

from pathlib import Path
import argparse, json, shutil, subprocess, sys, os

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent


def main():
    cli = argparse.ArgumentParser(description="二次元头像重建 · 试建、复盘与检查")
    cli.add_argument("--blender", default=os.environ.get("BLENDER", "blender"))
    cli.add_argument("--threads", type=int, default=4)
    sub = cli.add_subparsers(dest="job", required=True)

    def mode(name, help, source=True):
        cmd = sub.add_parser(name, help=help)
        if source:
            cmd.add_argument("source", type=Path)
        cmd.add_argument("out", type=Path)
        return cmd

    draft = mode("draft", "用 PNG 目录、像素层 PSD 或手工描点 JSON 制作可动裸头初稿")
    draft.add_argument("--nose-radius", type=float, default=30)
    draft.add_argument("--lip-radius", type=float, default=43)
    draft.add_argument("--cornea-offset", type=float, default=0)
    bob = mode("replay", "重新生成栗棕短发 V3 专例", False)
    bob.add_argument(
        "--deliverables",
        action="store_true",
        help="追加 GLB、查看器、23 个机位和表情渲染及轮廓测量",
    )
    chk = mode("audit", "复查已有 blend，-- 后可追加 audit.py 参数")
    mouth = mode("mouth", "对求值网格分开检查外皮、内壁、上下牙弓和舌体")
    for cmd in (chk, mouth):
        cmd.add_argument("options", nargs=argparse.REMAINDER)
    for cmd in (draft, bob):
        cmd.add_argument("--render", choices=["none", "clay", "color", "both"], default="both")
        cmd.add_argument("--size", type=int, default=400)
        cmd.add_argument("--samples", type=int, default=5)
    for cmd in (draft, bob, chk, mouth):
        cmd.add_argument(
            "--strict",
            action="store_true",
            help="发现待查项时，保留证据并返回状态码 2。audit 和 mouth 时本选项放在 source 之前。",
        )
    args = cli.parse_args()
    blender = shutil.which(args.blender)
    if not blender:
        cli.error("找不到 Blender，请用 --blender 指向可执行文件。")
    if args.threads < 1:
        cli.error("--threads 需要正整数")
    root = args.out.resolve()
    src = args.source.resolve() if hasattr(args, "source") else None
    if src and not src.exists():
        cli.error("找不到源文件 " + str(src))
    if root.exists() and (not root.is_dir() or any(root.iterdir())):
        cli.error("输出目录非空，请用新目录。")
    root.mkdir(exist_ok=True, parents=True)
    logs = root / "logs"
    logs.mkdir()

    def execute(tag, argv):
        log = logs / (tag + ".txt")
        print(tag, "→", log, flush=True)
        with log.open("w", encoding="utf8") as fp:
            result = subprocess.run([str(x) for x in argv], stdout=fp, stderr=subprocess.STDOUT)
        if result.returncode:
            print(log.read_text(encoding="utf8", errors="replace")[-1800:], file=sys.stderr)
            raise SystemExit(result.returncode)

    def bl(tag, script, *more, blend=None):
        cmd = [blender, "-b", "--factory-startup", "--disable-autoexec", "-t", args.threads]
        if blend:
            cmd += [blend]
        execute(tag, [*cmd, "--python-exit-code", "1", "-P", HERE / script, "--", *more])

    def py(tag, script, *more):
        execute(tag, [sys.executable, "-B", HERE / script, *more])

    if args.job == "draft":
        data = root / "measurement"
        py("01-read", "layers/read_art.py", src, data)
        path = data / "art.json"
        info = json.loads(path.read_text(encoding="utf8"))
        info["profile_options"] = dict(
            nose_radius=args.nose_radius,
            lip_radius=args.lip_radius,
            cornea_offset=args.cornea_offset,
        )
        path.write_text(json.dumps(info, ensure_ascii=False, indent=1), encoding="utf8")
        for warning in info["warnings"]:
            print("输入提醒", warning, flush=True)
        bl("02-build", "layers/build.py", data, root)
        bl("03-reopen", "layers/verify.py", root)
    if args.job == "replay":
        bl("01-build", "bob/build.py", root)
        blend = root / "Portrait.blend"
        bl("02-rig", "bob/check.py", root / "checks.json", blend=blend)
        bl("03-contacts", "bob/profile_check.py", root / "profile-check.json", blend=blend)
        if args.deliverables:
            bl("04-portable", "bob/portable.py", root / "Portrait.glb", blend=blend)
            py("05-viewer", "bob/viewer.py", root / "Portrait.glb")
            bl("06-render", "bob/render.py", root / "renders", blend=blend)
            py("07-measure", "bob/measure.py", root)
            py("08-layout", "bob/layout.py", root)
    if args.job in ("audit", "mouth"):
        if not src.is_file() or src.suffix.lower() != ".blend":
            cli.error(f"{args.job} 需要 .blend 文件")
        blend = src
        opts = args.options
        if opts and opts[0] == "--":
            opts = opts[1:]
    else:
        blend = root / "Portrait.blend"
        opts = ["--render", args.render, "--size", args.size, "--samples", args.samples]
    if args.job == "mouth":
        output = root / "contacts.json"
        bl("01-mouth", "oral_contacts.py", output, *opts, blend=blend)
        report = json.loads(output.read_text(encoding="utf8"))
        flagged = report["candidate_frames"]
        print("有交叉候选的帧数", len(flagged), "/", len(report["frames"]), output)
        if flagged and args.strict:
            raise SystemExit(2)
        return
    check = root / "review"
    bl("09-audit", "audit.py", check, *opts, blend=blend)
    from report import make_report

    flagged = make_report(check)
    if args.job == "replay":
        metrics = json.loads((root / "profile-check.json").read_text())
        if metrics["frames_with_intersections"]:
            flagged = True
            print("演示动作中有相交候选，检查 profile-check.json")
    print("复核入口", check / "Review.html")
    print("有自动检查项待排查" if flagged else "未触发自动警告，仍需对照原画复核")
    if flagged and args.strict:
        raise SystemExit(2)


if __name__ == "__main__":
    main()
