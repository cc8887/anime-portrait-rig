"""从 50×96 圆盘点域颜色采样出方形 sRGB 贴图。图像不包含独立的高光模型。"""

import zlib, struct, bpy
import numpy as np


def png_rgb(dst, rgb):
    # 8-bit RGB, PNG colour space identified as sRGB. First row at the top.
    def block(t, b):
        return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b))

    h, w = rgb.shape[:2]
    px = b"".join(b"\0" + row.tobytes() for row in rgb)
    dst.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + block(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
        + block(b"sRGB", b"\0")
        + block(b"IDAT", zlib.compress(px, 9))
        + block(b"IEND", b"")
    )


def prepare_iris(ob, dst, size=768):
    mesh = ob.data
    assert len(mesh.vertices) == 4801
    s = 1 if mesh.vertices[0].co.x > 0 else -1
    side = "L" if s > 0 else "R"
    offset = mesh.vertices[0].co
    uv = mesh.uv_layers.new(name="IrisUV")
    for loop in mesh.loops:
        v = mesh.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = (0.5 + (v.x - offset.x) / 0.372, 0.5 + (v.z - offset.z) / 0.432)
    colors = np.empty((4801, 4), "f")
    mesh.color_attributes["Rose"].data.foreach_get("color", colors.ravel())
    rings = np.concatenate([np.tile(colors[0, :3], (1, 96, 1)), colors[1:, :3].reshape(50, 96, 3)])
    # Reproject X to the local iris axis, h positive down. Extend the dark rim to the edge.
    h, x = (
        (np.arange(size)[:, None] + 0.5) * 2 / size - 1,
        (np.arange(size)[None, :] + 0.5) * 2 / size - 1,
    )
    angle = np.arctan2(h, x * s) * 96 / (2 * np.pi) % 96
    r = np.minimum(np.hypot(h, x), 1) * 50
    j = np.minimum(r.astype(int), 49)
    k = angle.astype(int) % 96
    ur = (r - j)[..., None]
    ua = (angle % 1)[..., None]

    def row(i):
        return rings[i, k] * (1 - ua) + rings[i, (k + 1) % 96] * ua

    col = np.clip(row(j) * (1 - ur) + row(j + 1) * ur, 0, 1)
    gamma = np.where(col < 0.0031308, col * 12.92, 1.055 * col ** (1 / 2.4) - 0.055)
    dest = dst / "textures" / ("Iris_" + side + ".png")
    dest.parent.mkdir(exist_ok=True)
    png_rgb(dest, (gamma * 255 + 0.5).astype("uint8"))
    image = bpy.data.images.load(str(dest))
    image.colorspace_settings.name = "sRGB"
    image.pack()
    image.filepath = "//textures/" + dest.name
    # Use independent materials, while keeping the original colour pipeline as default.
    material = mesh.materials[0].copy()
    material.name = "虹膜 " + side + "  |  Rose + UV"
    mesh.materials[0] = material
    tree = material.node_tree
    src = next(n for n in tree.nodes if n.type == "VERTEX_COLOR")
    dst_socket = src.outputs[0].links[0].to_socket
    src.location = (-660, 80)
    u = tree.nodes.new("ShaderNodeUVMap")
    u.uv_map = uv.name
    u.location = (-904, -114)
    im = tree.nodes.new("ShaderNodeTexImage")
    im.image = image
    im.extension = "EXTEND"
    im.location = (-660, -112)
    toggle = tree.nodes.new("ShaderNodeMixRGB")
    toggle.label = toggle.name = "Use UV"
    toggle.location = (-284, 60)
    toggle.inputs[0].default_value = 0.0
    tree.links.new(u.outputs[0], im.inputs[0])
    tree.links.new(src.outputs[0], toggle.inputs[1])
    tree.links.new(im.outputs[0], toggle.inputs[2])
    tree.links.new(toggle.outputs[0], dst_socket)
