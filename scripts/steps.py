"""Export the bundled 94-step study. Read only, no external .blend input required."""

import csv
import sys
from pathlib import Path
import bpy
import numpy as np

if not bpy.app.background:
    raise RuntimeError("仅在独立的后台 Blender 中运行")
home = Path(__file__).resolve().parents[1]
out = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
if out.exists() and (not out.is_dir() or any(out.iterdir())):
    raise FileExistsError("请提供空目录或新目录")
out.mkdir(exist_ok=True, parents=True)
with (home / "measurements/Steps.csv").open(encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))
bpy.ops.wm.open_mainfile(
    filepath=str(home / "assets/examples/Steps.blend"), load_ui=False, use_scripts=False
)
scene = bpy.context.scene
assert len(rows) == len(scene.timeline_markers) == 94
with (out / "index.csv").open("w", encoding="utf-8-sig", newline="") as f:
    log = csv.writer(f)
    log.writerow(["步骤", "操作目标", "配图取样帧", "原片开始秒", "文件", "点", "边", "面"])
    for i, row in enumerate(rows, 1):
        frame = int(row["配图取样帧"])
        assert int(row["步骤"]) == i and int(row["起始帧"]) <= frame <= int(row["结束帧"])
        scene.frame_set(frame)
        objects = [
            o
            for o in scene.objects
            if o.type == "MESH" and not o.hide_viewport and not o.hide_render
        ]
        if len(objects) != 1 or int(objects[0].name[:2]) != i:
            raise ValueError(f"第 {i} 步可见快照有误")
        ob = objects[0]
        mesh = ob.data
        n = len(mesh.vertices), len(mesh.edges), len(mesh.polygons)
        if n != tuple(int(row[k]) for k in ("整步顶点", "整步边", "整步面")):
            raise ValueError(f"第 {i} 步记录与工程不符 {n}")
        xyz = np.empty((n[0], 3), dtype="f")
        edges = np.empty((n[1], 2), dtype="i")
        indices = np.empty(len(mesh.loops), dtype="i")
        offsets = np.empty(n[2] + 1, dtype="i")
        mesh.vertices.foreach_get("co", xyz.ravel())
        transform = np.asarray(ob.matrix_world)
        xyz = xyz @ transform[:3, :3].T + transform[:3, 3]
        mesh.edges.foreach_get("vertices", edges.ravel())
        mesh.loops.foreach_get("vertex_index", indices)
        mesh.polygons.foreach_get("loop_start", offsets[:-1])
        offsets[-1] = len(indices)
        assert np.isfinite(xyz).all() and np.all(np.diff(offsets) >= 3)
        assert all(v.min() >= 0 and v.max() < n[0] for v in [edges, indices])
        path = out / f"stage_{i:02d}.npz"
        np.savez_compressed(path, xyz=xyz, edges=edges, indices=indices, offsets=offsets)
        log.writerow([i, row["操作目标"], frame, row["原片开始秒"], path.name, *n])
print("已核对并导出", len(rows), "个独立的等效重建快照", out, flush=True)
