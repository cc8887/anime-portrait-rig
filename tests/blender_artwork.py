"""Blender integration test. Synthetic scene, no character files or previous annotations."""
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import artwork_fit as fit

assert bpy.app.background
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.resolution_x, scene.render.resolution_y = 1600, 800
scene.render.resolution_percentage = 50
bpy.ops.object.camera_add(location=(0, 0, 10))
cam = scene.camera = bpy.context.object
cam.name = "Reference"
cam.data.type = "ORTHO"
cam.data.ortho_scale = 8
bpy.ops.object.armature_add(location=(-1, 0, 0))
arm = bpy.context.object
arm.name = "Rig"
bone = arm.pose.bones[0]
bone.name = "Control"
bpy.ops.object.empty_add(location=(1, 1, 0))
marker = bpy.context.object
marker.name = "Center"
mesh = bpy.data.meshes.new("Test")
mesh.from_pydata([(0, 0, 0), (0, 0, 1), (1, 1, 0)], [], [(0, 1, 2)])
face = bpy.data.objects.new("Face", mesh)
scene.collection.objects.link(face)
face.shape_key_add(name="Basis")
smile = face.shape_key_add(name="Smile")
smile.data[0].co.y = 1.
smile.value = 0.5
scene.frame_set(7)
size = [800, 400]


def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("Incompatible camera or frame was accepted")


with TemporaryDirectory(dir=Path.cwd()) as tmp:
    path = Path(tmp) / "anchors.csv"
    path.write_text((ROOT / "assets/templates/artwork.csv").read_text()
                    + "wrist,arm,fit,330,200,Rig,tail,Control\n"
                    + "elbow,arm,check,300,200,Rig,head,Control\n"
                    + "feature,face,fit,400,150,Face,vertex,0\n"
                    + "other,face,check,500,100,Center,origin,\n")
    with path.open() as stream:
        points = fit.anchors(stream, size)

    def sample():
        return fit.capture("Reference", size, points)

    base = sample()
    for name in ("elbow", "feature", "other"):
        assert max(map(abs, fit.residual(base, name))) < .001
    assert abs(fit.residual(base, "wrist")[0] + 30) < .001
    bone.location.x = 0.5
    proposal = fit.propose(base, {"slide": sample()}, "arm")
    bone.location.x = 0.5 * proposal["slide"]
    result = fit.report(sample(), base)
    assert result["groups"]["arm"]["fit"]["max_px"] < .02
    assert result["groups"]["arm"]["check"]["max_px"] > 29.9
    print("Fit improves, held-out point regresses. Revert.", result["groups"]["arm"])
    bone.location.x = 0.
    assert fit.report(sample(), base)["errors"]["wrist"]["change_px"] == 0

    before = Path(tmp) / "base.json"
    argv = ["--camera", "Reference", "--size", "800", "400", "--frame", "7"]
    fit.main([str(path), str(before), *argv])
    after = Path(tmp) / "candidate.json"
    fit.main([str(path), str(after), *argv, "--before", str(before)])
    assert json.loads(after.read_text())["errors"]["feature"]["change_px"] == 0

    cam.data.shift_x = .1
    reject(lambda: fit.report(sample(), base))
    cam.data.shift_x = 0
    cam.location.x = .2
    reject(lambda: fit.report(sample(), base))
    cam.location.x = 0
    cam.data.type = "PERSP"
    persp = sample()
    reject(lambda: fit.report(persp, base))
    marker.location.z = 5
    assert sample()["projected"]["other"][0] > persp["projected"]["other"][0]
    marker.location.z = 11
    reject(sample)
    marker.location.z = 0
    scene.frame_set(8)
    reject(lambda: fit.report(sample(), persp))
    reject(lambda: fit.capture("Reference", [800, 500], points))
    scene.render.use_border = True
    reject(sample)

print("Artwork camera, evaluated controls, projection and guard checks passed")
