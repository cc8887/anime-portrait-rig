"""Render the orthographic reference views and intermediate angles to transparent PNGs."""

from pathlib import Path
import bpy, sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from mathutils import Vector
from math import sin, cos, radians
from reference import xyz, K

root = Path(sys.argv[sys.argv.index("--") + 1]).resolve()
root.mkdir(parents=True, exist_ok=True)
scene = bpy.context.scene
scene.render.resolution_percentage = 100
scene.render.use_persistent_data = True
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.cycles.use_denoising = False
hair = next(c for c in scene.collection.children if c.name.startswith("05"))
cam = scene.camera


def image(
    name, yaw, frame=1, bald=False, angle=0, z=394.75, width=244, center=261, size=1080, samples=6
):
    hair.hide_render = bald
    scene.frame_set(frame)
    a, b = map(radians, [yaw, angle])
    direction = Vector((sin(a) * cos(b), -cos(a) * cos(b), sin(b)))
    cam.location = Vector(xyz(0, center, z)) + direction * 10
    cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
    cam.data.ortho_scale = width * K * 0.01
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.cycles.samples = samples
    scene.render.filepath = str(root / (name + ".png"))
    bpy.context.view_layer.update()
    bpy.ops.render.render(write_still=True)


image("21_Profile", 90, bald=True, z=415, width=74, center=210, size=888, samples=9)
image("20_Lips", 0, bald=True, z=415, width=74, size=888, samples=9)
image("22_Laugh", 0, 120, bald=True, z=415, width=74, size=888, samples=9)
image("23_Oblique", 60, bald=True, z=415, width=74, center=207, size=888, samples=9)
image("02_Side", 90, size=1536, samples=10)
image("13_Sixty", 60, size=1240)
image("09_ThreeQuarter", 45, size=1400)
image("01_Front", 0, size=1440, samples=10)
image("10_Reverse", -45)
image("14_OppositeSide", -90)
image("04_Back", 180)
image("03_Crown", 0, angle=90, z=364, width=191, center=264)
image("06_Smile", 0, 30)
image("07_Frown", 0, 72)
image("08_Laugh", 0, 120)
image("12_Blink", 0, 44)
image("15_SideSmile", 60, 30)
image("16_SideFrown", 60, 72)
image("17_SideLaugh", 60, 120)
image("18_SideBlink", 60, 44)
image("11_NoHair-Side", 90, bald=True, size=1400)
image("05_NoHair", 0, bald=True)
image("19_NoHair-ThreeQuarter", 45, bald=True)
