"""Turn Blender audit data into a portable contact sheet and inspection log."""

from pathlib import Path
import base64, html, json, csv


def make_report(out):
    a = json.loads((out / "audit.json").read_text(encoding="utf8"))
    prof = a["profile"]
    base = a["base"]
    X = html.escape

    def number(v):
        return "未取到" if v is None else format(v, ".2f")

    def photo(v):
        raw = base64.b64encode((out / v["file"]).read_bytes()).decode()
        return f'<figure><img src="data:image/png;base64,{raw}" alt="{v["angle"]}°"><figcaption>{v["angle"]}°</figcaption></figure>'

    lines = list(csv.DictReader((out / "depth.csv").open(encoding="utf-8")))
    pts = [
        (
            float(r["x_over_width"]),
            float(r["forward_change_percent_H"]) if r["forward_change_percent_H"] else None,
        )
        for r in lines
    ]
    extent = max([abs(y) for x, y in pts if y is not None] + [0.1])
    path = ""
    move = True
    for x, y in pts:
        if y is None:
            move = True
            continue
        path += ("M" if move else "L") + f"{460 + x * 886:.1f} {117 - y * 89 / extent:.1f} "
        move = False
    body = "".join(
        f"<h2>{title}</h2><section>"
        + "".join(photo(v) for v in a["views"] if v["style"] == mode)
        + "</section>"
        for mode, title in [("clay", "主脸素模"), ("color", "材质与五官")]
        if any(v["style"] == mode for v in a["views"])
    )
    notices = "".join("<li>" + X(s) + "</li>" for s in a["warnings"])
    driver = (
        "无驱动异常记录"
        if not a["invalid_drivers"]
        else "异常帧 " + str(list(a["invalid_drivers"]))
    )
    message = "有项目待排查" if notices else "未触发自动警告，仍须视觉复核"
    nums = "　/　".join(number(y) for y in prof["delta_percent_H"])
    ratios = "　/　".join(number(y) for y in prof["ratio"])
    up, down = prof["levels"]
    h = f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>头像复核 · {X(a["file"])}</title>
<style>body{{max-width:1320px;margin:auto;padding:26px;background:#f8f6f2;color:#372e34;font:16px/1.7 system-ui,sans-serif}}h1,h2{{margin:.7em 0 .3em}}h1{{font-size:27px}}h2{{font-size:19px}}p{{margin:6px 0}}strong{{color:#8a3945}}section{{display:grid;grid-template-columns:repeat(7,1fr);gap:2px}}figure{{margin:0;text-align:center}}img{{width:100%;background:#eae7e2;cursor:zoom-in}}dialog{{border:none;border-radius:10px;background:#f7f0ea}}dialog img{{width:min(80vw,640px);cursor:zoom-out}}svg{{max-width:930px;width:100%;background:#fffdfa}}small{{color:#62595a}}@media(max-width:800px){{body{{padding:12px}}section{{grid-template-columns:repeat(3,1fr)}}}}</style>
<small>{X(a["file"])}　/　{X(a["head"])}　/　第 {a["frame"]} 帧</small>
<h1>头像复核　<strong>{message}</strong></h1>
<p>控制笼共 {base["vertices"]} 点、{base["faces"]} 面。检查 {base["quads_checked"]} 个皮肤四边面，扭折 {len(base["folds"])} 处，边界边 {base["boundary"]} 条，其他非流形边 {base["other_nonmanifold"]} 条，极小面 {base["tiny"]} 个。</p>
<p>采样 {len(a["checked_frames"])} 帧，得到 {a["unique_shapes"]} 种几何状态。{len(a["contacts"])} 帧有相交候选。{driver}，检查驱动数 {a["driver_count"]}。</p>
<small>口内部件　{X("、".join(a["oral"]) or "无，未检查牙舌")}　　活动动作　{X("、".join(a["active_actions"]) or "无骨架活动动作")}</small>
<ul>{notices}</ul>{body}
<h2>鼻部到脸颊的前凸变化</h2>
<p>在头高的 {100 * up:.1f}% 和 {100 * down:.1f}% 处取样。中线、画面左、画面右的前凸变化依次为 {nums}（占头高的百分比）。两侧偏移头宽的 {100 * prof["lateral"]:.1f}%，相对中线的比值为 {ratios}。</p>
<svg viewBox="0 0 920 245"><g font-size="15" fill="#746771"><text x="12" y="23">+{extent:.1f}%</text><text x="12" y="122">0</text><text x="12" y="213">−{extent:.1f}%</text><text x="60" y="238">画面左</text><text x="446" y="238">中线</text><text x="810" y="238">画面右</text></g><path d="M60 117H860 M460 10V218" stroke="#d5c8be"/><path d="{path}" fill="none" stroke="#166e6f" stroke-width="3"/></svg>
<p>横轴为脸宽方向，纵轴为下方皮肤比上方皮肤前凸的距离。缺口表示未采到近侧皮肤。检查取样是否穿过眼裂或唇缝。侧面深度属于三维模型，只凭手绘图无法唯一确定。</p>
<small>点击图片可放大。数据见 audit.json 与 depth.csv。按 visual.csv 逐项写下观察、修正与复核证据。</small>
<dialog><img alt="放大图"></dialog><script>const dlg=document.querySelector('dialog');document.querySelectorAll('figure img').forEach(im=>im.onclick=()=>{{dlg.querySelector('img').src=im.src;dlg.showModal()}});dlg.onclick=()=>dlg.close()</script></html>"""
    (out / "Review.html").write_text(h, encoding="utf-8")
    if not (out / "visual.csv").exists():
        with (out / "visual.csv").open("w", encoding="utf-8-sig", newline="") as fp:
            w = csv.writer(fp)
            w.writerow(["文件", "帧", "角度", "关注点", "结论", "修改和复核证据"])
            for v in a["views"]:
                w.writerow(
                    [
                        v["file"],
                        a["frame"],
                        v["angle"],
                        "鼻颊过渡、下颌、眼眶"
                        if v["style"] == "clay"
                        else "远眼遮挡、睫毛、唇缝、鼻线",
                        "待复核",
                        "",
                    ]
                )
    return bool(a["warnings"])


if __name__ == "__main__":
    import sys

    make_report(Path(sys.argv[1]))
