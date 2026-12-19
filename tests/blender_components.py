"""Headless smoke test using a synthetic rig. Does not load any character."""
from pathlib import Path
from tempfile import TemporaryDirectory
import bpy
import numpy as np
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from eye_keys import bind_gaze
from mesh_ops import seated
from surface import Surface, multiply_layer, cel_material, outline

assert bpy.app.background
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.object.armature_add()
arm = bpy.context.object
control = arm.pose.bones[0]
for prop in ("Look.X", "Look.Z"):
    control[prop] = 0.
    control.id_properties_ui(prop).update(min=-1., max=1.)

def depth(x, z):
    return .15*x + .18*x*x + .12*z*z - .08*x*z

def curved(x, z):
    return depth(x, z) + .28*x**3 - .17*z**4

layers = (("iris", .02, depth), ("glint", .04, depth), ("sampled", .06, curved))
rest = np.array([[-.1, 0., -.1], [.1, 0., -.1], [.1, 0., .1], [-.1, 0., .1]])
shift = np.array([.15, .12])
for name, lift, surface in layers:
    me = bpy.data.meshes.new(name)
    me.from_pydata(seated(rest, (0, 0), surface, lift), [], [(0, 1, 2, 3)])
    disk = bpy.data.objects.new(name, me)
    sc.collection.objects.link(disk)
    assert bind_gaze(disk, control, "Look.X", "Look.Z", shift, surface, lift, atol=1e-6, sampled=surface is curved) < 1e-6
    assert 1 < len(me.shape_keys.key_blocks) <= (25 if surface is curved else 6)

bpy.ops.mesh.primitive_plane_add(size=2, location=(0, 0, .1))
plane = bpy.context.object
plane.name = "paint"
bpy.ops.mesh.primitive_plane_add(size=1, location=(2, 0, .1))
other = bpy.context.object
cast = Surface([plane, other])
rays = [((x, 0, 2), (0, 0, -1)) for x in (-.9, -.8, .2, .3, 1.25, .9, .95, 1.6, 1.65)]
runs = cast.strokes(rays, lift=.01, max_step=.75)
assert [len(row) for _, row in runs] == [2, 2, 2, 2]
assert runs[-1][0] == other.name
assert abs(runs[0][1][0].z - .11) < 1e-5
weights = cast.coverage([(0, 0, 0), (3, 0, 0)], [(0, 0, 1), (0, 0, -1)], 1.)
np.testing.assert_allclose(weights, [.5, 0])
multiply_layer(plane.data, "base", [1]*4, (.95, .83, .7))
multiply_layer(plane.data, "cast", [0, 1, .5, .2], (.5, .4, .3))
mat = cel_material("Test", "base", [(0, (.5, .5, .5)), (.5, (.9, .9, .9)), (1, (1, 1, 1))],
                   (1, 0, 0), cast="cast")
plane.data.materials.append(mat)
outline(plane, .012, (.08, .02, .03))
try:
    Surface([plane])
except ValueError:
    pass
else:
    raise AssertionError("outline was included in projection")

with TemporaryDirectory(dir=Path.cwd()) as d:
    target = str(Path(d) / "roundtrip.blend")
    bpy.ops.wm.save_as_mainfile(filepath=target, copy=True)
    bpy.ops.wm.open_mainfile(filepath=target, load_ui=False, use_scripts=False)
    sc = bpy.context.scene
    arm = sc.objects["Armature"]
    control = arm.pose.bones[0]
    for x in [-1., -.5, 0., .5, 1., .32]:
        for z in [-1., -.5, 0., .5, 1., -.63]:
            control["Look.X"], control["Look.Z"] = x, z
            arm.update_tag(refresh={"OBJECT"})
            bpy.context.view_layer.update()
            graph = bpy.context.evaluated_depsgraph_get()
            for name, lift, surface in layers:
                obj = sc.objects[name]
                actual = [tuple(v.co) for v in obj.evaluated_get(graph).data.vertices]
                np.testing.assert_allclose(actual, seated(rest, shift*[x, z], surface, lift), atol=1e-6)
                assert all(fc.driver.is_valid for fc in obj.data.shape_keys.animation_data.drivers)
    plane = sc.objects["paint"]
    assert plane.modifiers["Contour"].use_flip_normals
    np.testing.assert_allclose(plane.data.color_attributes["cast"].data[2].color[:3], [.75, .7, .65])
    assert all(plane.data.materials[0].node_tree.nodes[k].inputs[0].default_value == 1 for k in ("Cast", "Tone"))
    bpy.ops.object.camera_add(location=(0, 0, 5))
    sc.camera = bpy.context.object
    sc.camera.data.type = "ORTHO"
    sc.camera.data.ortho_scale = 3
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 2
    sc.cycles.use_denoising = False
    sc.render.resolution_x = sc.render.resolution_y = 64
    sc.render.resolution_percentage = 100
    centers = []
    for j, (cast, tone) in enumerate(((1, 1), (0, 1), (0, 0))):
        for k, val in (("Cast", cast), ("Tone", tone)):
            plane.data.materials[0].node_tree.nodes[k].inputs[0].default_value = val
        path = Path(d) / f"check-{j}.png"
        sc.render.filepath = str(path)
        bpy.ops.render.render(write_still=True)
        buf = bpy.data.images.load(str(path), check_existing=False)
        centers.append(np.array(buf.pixels[:]).reshape(64, 64, 4)[32, 32, :3])
    print("Centre color of each layer", centers)
    assert np.all(np.diff(centers,axis=0)>0)
print("PASS: 36 signed gaze pairs x 3 layers, projections, contour exclusion, saved materials and 3 renders")
