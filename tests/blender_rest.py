"""Run with blender -b --factory-startup --disable-autoexec --python-exit-code 1 -P tests/blender_rest.py."""

from pathlib import Path
import bpy, sys
import numpy as np
from tempfile import TemporaryDirectory

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "scripts"))
from mesh_ops import profile_delta, translate_rest


def face():
    return next(o for o in bpy.context.scene.objects if o.name.startswith("Face  |"))


def read(o):
    return np.array([[tuple(v.co) for v in key.data] for key in o.data.shape_keys.key_blocks])


assert bpy.app.background
bpy.ops.wm.open_mainfile(
    filepath=str(root / "assets/examples/amber/Portrait.blend"), load_ui=False, use_scripts=False
)
f = face()
p = read(f)
g = next(g for g in f.vertex_groups if g.name.startswith("Study 08"))
mask = [any(t.group == g.index for t in v.groups) for v in f.data.vertices]
ix = np.flatnonzero(mask)
tip = ix[np.argmin(p[0, ix, 1])]
delta = profile_delta(p[0], p[0, tip, [0, 2]], (0.13, 0.135), 0.008, mask)
assert 1 < np.count_nonzero(delta[:, 1]) <= len(ix)
translate_rest(f, delta)
with TemporaryDirectory(dir=Path.cwd()) as d:
    path = str(Path(d) / "check.blend")
    bpy.ops.wm.save_as_mainfile(filepath=path, copy=True)
    bpy.ops.wm.open_mainfile(filepath=path, load_ui=False, use_scripts=False)
    q = read(face())
    np.testing.assert_allclose(q, p + delta, atol=1.2e-7, rtol=0)
    np.testing.assert_allclose(q - q[0], p - p[0], atol=1.2e-7, rtol=0)
    np.testing.assert_array_equal(q[:, ~np.array(mask)], p[:, ~np.array(mask)])
    print(
        "Rest edit OK", len(p), "keys", len(ix), "allowed", np.count_nonzero(delta[:, 1]), "moved"
    )
