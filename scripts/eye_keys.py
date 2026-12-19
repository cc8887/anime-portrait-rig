"""Build signed, surface-corrected gaze on a fresh iris or glint in Blender."""
import bpy
import numpy as np
from mesh_ops import quadratic_gaze, sampled_gaze


def bind_gaze(obj, bone, x_prop, z_prop, travel, depth, lift, *, atol, sampled=False):
    """Mesh-local XYZ must match the eye surface and both travel axes.
    Test the fit before writing. Existing rigs and shape keys are never replaced.
    """
    if obj.type != "MESH" or obj.mode != "OBJECT" or obj.data.users != 1 or obj.data.shape_keys:
        raise ValueError("use a new single-user mesh in object mode with no shape keys")
    if x_prop == z_prop or bone.id_data.type != "ARMATURE":
        raise ValueError("expected distinct properties on a pose bone")
    paths = {}
    for name, prop in (("x", x_prop), ("z", z_prop)):
        if not isinstance(bone.get(prop), float):
            raise ValueError("define both signed float controls on the pose bone first")
        paths[name] = bone.path_from_id() + '["' + bpy.utils.escape_identifier(prop) + '"]'
        bone.id_data.path_resolve(paths[name])
    basis = np.empty((len(obj.data.vertices), 3), dtype="f")
    obj.data.vertices.foreach_get("co", basis.ravel())
    fit = sampled_gaze if sampled else quadratic_gaze
    coeffs, error = fit(basis, travel, depth, lift, atol=atol)
    obj.shape_key_add(name="Basis", from_mix=False)
    for formula, delta in coeffs.items():
        if not np.any(delta):
            continue
        key = obj.shape_key_add(name="Gaze " + formula, from_mix=False)
        key.data.foreach_set("co", np.ascontiguousarray(basis + delta, dtype="f").ravel())
        key.slider_min, key.slider_max = -1., 1.
        drv = key.driver_add("value").driver
        drv.type = "SCRIPTED"
        for name, path in paths.items():
            if name in formula:
                var = drv.variables.new()
                var.type = "SINGLE_PROP"
                var.name = name
                var.targets[0].id = bone.id_data
                var.targets[0].data_path = path
        drv.expression = formula
    return error
