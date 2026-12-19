"""Optional Blender helpers for NEW components. World space BVH, linear RGB.
Evaluate real surfaces before adding contours. No original image is sampled.
"""
import math
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def _unit(v):
    v = Vector(v)
    if len(v) != 3 or not math.isfinite(v.length) or v.length < 1.e-10:
        raise ValueError("expected nonzero 3D direction")
    return v.normalized()


class Surface:
    """Snapshot of explicitly selected evaluated world meshes at this pose."""

    def __init__(self, objects):
        bpy.context.view_layer.update()
        graph = bpy.context.evaluated_depsgraph_get()
        points, faces, self.owners = [], [], []
        for obj in objects:
            if obj.type != "MESH" or obj.name not in bpy.context.view_layer.objects:
                raise ValueError("surface must be a mesh in the current view layer")
            if any(m.type == "SOLIDIFY" and m.use_flip_normals and m.show_viewport for m in obj.modifiers):
                raise ValueError("isolate the physical surface from the flipped outline first")
            ev = obj.evaluated_get(graph)
            start = len(points)
            points.extend(ev.matrix_world @ v.co for v in ev.data.vertices)
            for poly in ev.data.polygons:
                faces.append(tuple(i + start for i in poly.vertices))
                self.owners.append(obj.name)
        if not faces:
            raise ValueError("empty target")
        self.tree = BVHTree.FromPolygons(points, faces)

    def strokes(self, rays, *, lift, max_step):
        """Split at misses, owner changes or jumps. Return world points per run."""
        if not math.isfinite(max_step) or not math.isfinite(lift) or max_step <= 0 or lift < 0:
            raise ValueError("invalid stroke offset or step")
        segments, run, owner = [], [], None
        for origin, direction in rays:
            d = _unit(direction)
            pos, normal, i, _ = self.tree.ray_cast(origin, d)
            if i is None:
                run, owner = [], None
                continue
            p = pos + normal * (lift if normal.dot(d) <= 0 else -lift)
            if self.owners[i] != owner or (run and (p - run[-1]).length > max_step):
                run = []
            owner = self.owners[i]
            if run and (p - run[-1]).length < 1.e-10:
                continue
            run.append(p)
            if len(run) == 2:
                segments.append((owner, run))
        return segments

    def coverage(self, points, directions, distance):
        """Fraction of light rays occluded by this surface, same order as input."""
        rays = [_unit(d) for d in directions]
        if not rays or not math.isfinite(distance) or distance <= 0:
            raise ValueError("provide light directions and cutoff distance")
        return np.array([sum(self.tree.ray_cast(p, d, distance)[2] is not None for d in rays) / len(rays)
                         for p in points], dtype=np.float32)


def multiply_layer(mesh, name, coverage, tint):
    """Separate POINT color multiplier with white as its neutral value."""
    k = np.asarray(coverage, dtype=np.float32)
    tint = np.asarray(tint, dtype=np.float32)
    if mesh.users > 1 or not name or mesh.attributes.get(name) is not None:
        raise ValueError("use a new attribute name on a single-user mesh")
    if k.shape != (len(mesh.vertices),) or tint.shape != (3,):
        raise ValueError("one weight per Basis vertex and a linear RGB tint required")
    if not np.isfinite(k).all() or not np.isfinite(tint).all() or np.any((k < 0) | (k > 1)):
        raise ValueError("invalid tint or weights")
    rgba = np.ones((len(k), 4), dtype=np.float32)
    rgba[:, :3] += k[:, None] * (tint - 1)
    attr = mesh.color_attributes.new(name=name, type="FLOAT_COLOR", domain="POINT")
    attr.data.foreach_set("color", rgba.ravel())
    mesh.update()
    return attr


def cel_material(name, base, bands, light, *, cast=None):
    """Make a NEW point-color material. bands = [(position, linear RGB), ...].
    'Tone' and 'Cast' factors can be turned down to zero independently.
    """
    axis = _unit(light)
    if not 2 <= len(bands) <= 32:
        raise ValueError("provide 2 to 32 ramp stops")
    last = -1.
    for u, color in bands:
        if not 0 <= u <= 1 or u <= last or len(color) != 3 or not np.isfinite(color).all():
            raise ValueError("supply ordered ramp stops and finite linear RGB")
        last = u
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    tree = mat.node_tree
    tree.nodes.clear()
    link = tree.links.new

    def node(kind, x, y):
        n = tree.nodes.new("ShaderNode" + kind)
        n.location = (x, y)
        return n

    def pigment(layer, x, y):
        n = node("VertexColor", x, y)
        n.layer_name = layer
        return n.outputs["Color"]

    def multiply(title, a, b, x):
        n = node("MixRGB", x, 120)
        n.name = n.label = title
        n.blend_type = "MULTIPLY"
        n.inputs[0].default_value = 1.
        link(a, n.inputs[1])
        link(b, n.inputs[2])
        return n.outputs[0]

    dot = node("VectorMath", -900, -80)
    dot.operation = "DOT_PRODUCT"
    dot.inputs[1].default_value = axis
    link(node("NewGeometry", -1100, -80).outputs["Normal"], dot.inputs[0])
    bias = node("Math", -680, -80)
    bias.operation = "MULTIPLY_ADD"
    bias.inputs[1].default_value = bias.inputs[2].default_value = .5
    link(dot.outputs["Value"], bias.inputs[0])
    ramp = node("ValToRGB", -460, -80)
    link(bias.outputs[0], ramp.inputs[0])
    stops = ramp.color_ramp.elements
    stops.remove(stops[1])
    for j, (t, rgb) in enumerate(bands):
        el = stops.new(t) if j else stops[0]
        el.position = t
        el.color = (*rgb, 1.)
    color = multiply("Tone", pigment(base, -400, 170), ramp.outputs[0], -80)
    if cast:
        color = multiply("Cast", color, pigment(cast, -80, -160), 150)
    emission = node("Emission", 390, 120)
    link(color, emission.inputs[0])
    link(emission.outputs[0], node("OutputMaterial", 610, 120).inputs["Surface"])
    return mat


def outline(obj, width, color, name="Contour"):
    """Add a toggleable inverted hull to a new opaque mesh. Width in local units."""
    if obj.type != "MESH" or obj.data.users != 1 or not obj.data.materials or obj.modifiers.get(name):
        raise ValueError("single-user mesh with base material and fresh modifier name required")
    if not math.isfinite(width) or width <= 0 or len(color) != 3 or not np.isfinite(color).all():
        raise ValueError("invalid contour thickness or linear RGB")
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = True
    t = mat.node_tree
    t.nodes.clear()
    out = t.nodes.new("ShaderNodeOutputMaterial")
    mix = t.nodes.new("ShaderNodeMixShader")
    ink = t.nodes.new("ShaderNodeEmission")
    ink.inputs[0].default_value = (*color, 1.)
    transparent = t.nodes.new("ShaderNodeBsdfTransparent")
    side = t.nodes.new("ShaderNodeNewGeometry")
    for n, x, y in ((out, 430, 0), (mix, 210, 0), (ink, -20, 0), (transparent, -20, -150), (side, -260, 130)):
        n.location = (x, y)
    t.links.new(side.outputs["Backfacing"], mix.inputs[0])
    t.links.new(ink.outputs[0], mix.inputs[1])
    t.links.new(transparent.outputs[0], mix.inputs[2])
    t.links.new(mix.outputs[0], out.inputs[0])
    obj.data.materials.append(mat)
    md = obj.modifiers.new(name, "SOLIDIFY")
    md.thickness = width
    md.offset = 1.
    md.use_flip_normals = True
    md.use_rim = False
    md.material_offset = len(obj.data.materials) - 1
    return md
