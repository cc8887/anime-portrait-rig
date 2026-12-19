"""Lightweight asset previews from the current head. Restore the neutral board after rendering."""

from mathutils import Matrix
import bpy


def pose_previews(rig, out):
    s = rig.S
    cam = s.camera
    res = s.render.resolution_x, s.render.resolution_y
    samples = s.cycles.samples
    loc = cam.location.copy()
    width = cam.data.ortho_scale
    render = s.render.filepath
    dest = out / "poses"
    dest.mkdir(exist_ok=True)
    cam.data.ortho_scale = 2.83
    cam.location.z -= 0.21
    s.render.resolution_x = s.render.resolution_y = 184
    s.cycles.samples = 3
    s.render.use_simplify = True
    s.render.simplify_subdivision_render = 1
    for a in bpy.data.actions:
        if not a.name.startswith("Pose  "):
            continue
        rig.rig.animation_data_create().action = a
        s.frame_set(1)
        bpy.context.view_layer.update()
        s.render.filepath = str(dest / (a.name[6:8] + ".png"))
        bpy.ops.render.render(write_still=True)
        with bpy.context.temp_override(id=a):
            bpy.ops.ed.lib_id_load_custom_preview(filepath=s.render.filepath)
    s.render.use_simplify = False
    s.render.filepath = render
    s.render.resolution_x, s.render.resolution_y = res
    s.cycles.samples = samples
    cam.data.ortho_scale = width
    cam.location = loc
    rig.rig.animation_data.action = None
    for n, *_ in rig.board + rig.extra:
        rig.pbs[n].matrix_basis = Matrix.Identity(4)
    s.frame_set(1)
    bpy.context.view_layer.update()
