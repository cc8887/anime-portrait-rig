"""Place native renderings in the coordinate system of the turnaround.

Call with the output folder after render.py. Requires Pillow. No source
painting is embedded or used as the background.
"""

from pathlib import Path
import sys
from PIL import Image, ImageDraw


def assemble(root):
    # Orthographic cameras A to D and F share a 244-unit frame. The top
    # camera has a 191-unit frame, and looks at a different depth.
    f = 4
    canvas = Image.new("RGBA", (1344 * f, 756 * f), (0, 0, 0, 0))
    for i, x in enumerate([99, 261, 425.5, 590.5, 753, 915, 1079, 1245], start=1):
        with Image.open(next((root / "renders").glob(f"{i:02d}_*.png"))) as im:
            n = (191 if i == 3 else 244) * f
            layer = im.convert("RGBA").resize((n, n), Image.Resampling.LANCZOS)
        canvas.alpha_composite(layer, (round(x * f - n / 2), round(394.75 * f - n / 2)))
    canvas = canvas.resize((2688, 1512), Image.Resampling.LANCZOS)
    canvas.save(root / "Overlay.png")
    paper = Image.new("RGB", canvas.size, "#dadcde")
    line = ImageDraw.Draw(paper)
    for h in [284.5, 294.6, 378, 395, 448, 455, 506]:
        line.line((0, round(2 * h), 2688, round(2 * h)), fill="#c2c5c8", width=2)
    paper.paste(canvas, mask=canvas.getchannel("A"))
    paper.crop((0, 520, 2688, 1060)).save(root / "Sheet.png")


if __name__ == "__main__":
    assemble(Path(sys.argv[1]))
