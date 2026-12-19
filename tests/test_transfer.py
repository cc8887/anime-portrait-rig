import itertools
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mesh_ops as ops
import plan_parts as guide
import check_evidence as checks


class Methods(unittest.TestCase):
    def test_projection_and_singular_view(self):
        c, s = np.cos(.26), np.sin(.26)
        r = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
        p = np.array([[1, -.6, 2], [-.2, .3, -1.5]])
        o = [.8, .7, .2]
        uv = (p @ r.T + o)[:, [0, 2]] * [65, -65] + [100, 160]
        np.testing.assert_allclose(ops.unproject_local(uv, p[:, 1], r, o, [100, 160], 65), p)
        for bad in (np.diag([1, 1, -1]), [[0, 1, 0], [-1, 0, 0], [0, 0, 1]]):
            self.assertRaises(ValueError, ops.unproject_local, uv, 0., bad, o, [100, 160], 65)

    def test_shared_corners_no_orphans(self):
        ids, faces, borders = ops.aperture_grid(18, 17, [(1, 6, 9, 14), (10, 15, 9, 14), (4, 12, 2, 6)])
        self.assertEqual((ids == -1).sum(), 4*4*2+7*3)
        self.assertEqual(set(itertools.chain(*faces)), set(range((ids >= 0).sum())))
        edges = {(a, b) for f in faces for a, b in zip(f, f[1:] + f[:1])}
        for loop in borders:
            self.assertEqual(len(loop), len(set(loop)))
            self.assertTrue(all((b, a) in edges and (a, b) not in edges
                                for a, b in zip(loop, loop[1:]+loop[:1])))
        for bad in [[(0, 3, 1, 4)], [(1, 2, 1, 3)], [(1, 4, 1, 4), (4, 6, 4, 6)]]:
            self.assertRaises(ValueError, ops.aperture_grid, 8, 8, bad)

    def test_mixed_quadratic_and_signed_travel(self):
        depth = lambda x, z: .4*x*x + .1*x - .24*x*z + .35*z*z
        p = ops.seated([[.5, 0, -.2], [-.4, 0, .3]], (0, 0), depth, .03)
        keys, err = ops.quadratic_gaze(p, (.2, .17), depth, .03, atol=1e-8)
        self.assertLess(err, 1e-12)
        for x, z in [(.7, -.33), (-.89, .62), (-.24, -.04)]:
            actual = p + x*keys["x"] + z*keys["z"] + x*x*keys["x*x"] + z*z*keys["z*z"] + x*z*keys["x*z"]
            np.testing.assert_allclose(actual, ops.seated(p, (x*.2, z*.17), depth, .03))

    def test_sampled_drivers_and_held_out_guard(self):
        surface = lambda x, z: .7*x**3 + .2*z*x + .8*x*z**4
        p = ops.seated([[.5, 0, -.2], [-.4, 0, .3]], (0, 0), surface, .03)
        keys, err = ops.sampled_gaze(p, (.2, .17), surface, .03, atol=1e-7)
        self.assertLess(err, 1e-12)
        x, z = -.673, .235
        actual = p + sum(delta * x**expr.count("x") * z**expr.count("z")
                         for expr, delta in keys.items())
        np.testing.assert_allclose(actual, ops.seated(p, (.2*x, .17*z), surface, .03))
        # This surface vanishes at all fitting nodes, but not between them.
        oscillation = lambda x, z: np.sin(x*2*np.pi)
        with self.assertRaisesRegex(ValueError, "gaze error"):
            ops.sampled_gaze([[0., 0., 0.]], (1., 1.), oscillation, 0., atol=.001)

    def test_curved_fit_rejects_wrong_basis_and_cubic(self):
        depth = lambda x, z: x*x*x + .1*z
        p = ops.seated([[.5, 0, -.2]], (0, 0), depth, .03)
        with self.assertRaisesRegex(ValueError, "gaze error"):
            ops.quadratic_gaze(p, (.3, .3), depth, .03, atol=1e-5)
        with self.assertRaisesRegex(ValueError, "gaze error"):
            ops.quadratic_gaze([[0, 1, 0]], (.3, .3), lambda x, z: x*x, .03, atol=1e-5)


class Workflow(unittest.TestCase):
    def test_pose_and_opt_in(self):
        r = guide.select(["lips"], ["ref", "posed"])
        self.assertIn("neutral_pose", r["evidence"])
        self.assertNotIn("tone_layers", r["evidence"])
        self.assertNotIn("wall_pairs", r["evidence"])
        self.assertNotIn("sleeve", guide.select(guide.BARE)["evidence"])
        self.assertEqual(len(guide.PARTS), 20)
        self.assertEqual(guide.select(["ribbon"])["inspect_only"], ["bust", "clothes"])
        p = guide.select(["hands", "clothes", "ribbon"], ["cel"])
        self.assertTrue({"sleeve", "fingers", "fastening", "ink_surface", "tone_layers"} <= p["evidence"].keys())
        self.assertNotIn("eye_stack", p["evidence"])
        for path in p["support"]:
            self.assertTrue((ROOT / path).is_file())

    def test_contact_and_reverse_lid_evidence(self):
        p = guide.select(["rig", "teeth", "iris"], ["look", "blink"])
        self.assertTrue({"wall_pairs", "speech", "reverse_lid", "gaze_depth"} <= p["evidence"].keys())
        table = checks.read_table(checks.DEFAULT.read_text(encoding="utf8"))
        for e in p["evidence"].values():
            e.update({"pass": True, "proof": "synthetic test"})
        p["evidence"]["wall_pairs"]["pass"] = False
        self.assertEqual(checks.assess(table, p)["state"], "FAIL")
