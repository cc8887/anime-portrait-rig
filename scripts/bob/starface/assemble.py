"""在独立的部件集合中装配裸头。形态键只生成一次，直接使用最终绑定版。"""

from .core import eyes, head, inside, line
from .paint import deep, earskin, fineInk, glint, iris, pink, sclera, skin, skinInk
from .head import face
from .ears import auricle
from .iris import iris_mesh, eye_glints
from .lashes import lashlist
from .mouth import add_corners
from .nose import accents
from .teeth import dental_arches
from .tongue import tongue_body


def assemble():
    a = face()
    ob = a.obj(head, {"*": skin, "eye": sclera, "cavity": deep}, skinInk, 0.91, 2)
    for name, v in [("Orbit.L", a.orbs[0]), ("Orbit.R", a.orbs[1]), ("Mouth rim", a.lippoints)]:
        gg = ob.vertex_groups.new(name=name)
        gg.add(v, 1.0, "REPLACE")
    for s in [1, -1]:
        ear = auricle(s)
        ear.V = [(x + (4.6 if x > 0 else -2.5), y, z) for x, y, z in ear.V]
        ear.obj(head, {"ear": earskin, "cavity": pink}, skinInk, 0.75, 2)
        for g, ma, w in lashlist(s):
            g.obj(line, ma, fineInk if w else None, w, 1)
        for m in [iris_mesh(s)] + eye_glints(s):
            m.obj(
                eyes, iris if m.default == "iris" else glint, None, 0, 0 if m.default == "iris" else 1
            )
    for m, ma in tongue_body() + dental_arches():
        m.obj(inside, ma, None, 0, 1)
    add_corners()
    accents()
    return ob, a
