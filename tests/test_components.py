import itertools, json, re, sys, unittest
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mesh_ops as ops
import plan_parts as guide
import check_evidence as checks


class Geometry(unittest.TestCase):
    def test_profile_preserves_cheeks_back_and_non_skin(self):
        p = np.array([[1, -4, 2], [2, -4, 2], [1, 2, 2], [1, -4, 2.9], [1.5, -4, 2], [1, -3, 2]])
        delta = ops.profile_delta(p, (1, 2), (1, 0.9), 0.04, [1, 1, 0, 1, 1, 0])
        self.assertAlmostEqual(delta[0, 1], -0.04)
        self.assertTrue(-0.04 < delta[4, 1] < 0)
        np.testing.assert_allclose(delta[[1, 2, 3, 5]], 0, atol=1e-12)
        np.testing.assert_allclose(delta[:, [0, 2]], 0)
        self.assertRaises(ValueError, ops.profile_delta, p, (1, 2), (0, 1), 0.04, [1] * 6)

    def test_rings(self):
        a = [4, 3, 2, 1]
        b = [8, 7, 6, 5]
        self.assertEqual(ops.bridge(a, b)[-1], (1, 4, 8, 5))
        self.assertEqual(len(ops.bridge(a, b, closed=False)), 3)
        self.assertRaises(ValueError, ops.bridge, a, b[:3])
        self.assertRaises(ValueError, ops.bridge, a, a)

    def test_corner_and_reopen(self):
        up = np.array([[1, 0, 0], [2, -0.1, 1], [3, 0, 0.2]])
        lo = up.copy()
        lo[1, 2] = -0.4
        for t in [0, 0.25, 0.5, 1, 0.5, 0]:
            a, b = ops.seal(up, lo, t)
            np.testing.assert_allclose(a - b, (up - lo) * (1 - t), atol=1e-8)
            np.testing.assert_allclose(a[[0, -1]], up[[0, -1]])
        self.assertRaises(ValueError, ops.seal, up, lo[::-1], 0.5)

    def test_gaze_and_depth_order(self):
        p = np.array([[1, 0, 0.2], [-1, 0, 0.2]])
        depth = lambda x, z: 0.6 * x * x + 0.35 * z * z
        for dx, dz in itertools.product((-0.2, 0, 0.2), repeat=2):
            q = [ops.seated(p, (dx, dz), depth, s) for s in (0, 0.02, 0.03)]
            for r in q:
                np.testing.assert_allclose(r[:, [0, 2]], p[:, [0, 2]] + [dx, dz])
            np.testing.assert_allclose(q[0][:, 1] - q[1][:, 1], 0.02)
            self.assertTrue(np.all(q[1][:, 1] > q[2][:, 1]))

    def test_both_diagonals(self):
        p = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0], [0.2, 0.2, 0]])
        self.assertEqual(ops.folds(p, [[0, 1, 2, 3], [0, 1, 4, 3], [0, 2, 1, 3]]).tolist(), [1, 2])


class Scope(unittest.TestCase):
    def setUp(self):
        self.rules = checks.read_table(checks.DEFAULT.read_text(encoding="utf8"))

    def test_all_components(self):
        for k in guide.PARTS:
            plan = guide.select([k])
            self.assertEqual(plan["parts"], [k])
            self.assertTrue(set(plan["inspect_only"]).isdisjoint(plan["parts"]))
            self.assertTrue(set(plan["inspect_only"]) <= guide.PARTS.keys())
            self.assertEqual(checks.assess(self.rules, plan)["state"], "PENDING")
        self.assertEqual(len(guide.select(guide.BARE)["parts"]), 13)

    def test_local_edits(self):
        plan = guide.select(["nose", "lips"], ["profile", "keys"])
        self.assertEqual(plan["inspect_only"], ["cavity", "face"])
        self.assertTrue(
            {"reproject", "isolation", "seal", "rest", "drape"} <= plan["evidence"].keys()
        )
        self.assertFalse({"full_disc", "fringe", "fixture"} & plan["evidence"].keys())
        plan["evidence"]["seal"]["pass"] = False
        self.assertEqual(checks.assess(self.rules, plan)["state"], "FAIL")

    def test_eye_attachments(self):
        plan = guide.select(["iris"], ["layers", "uv", "look", "blink"])
        self.assertTrue(
            {
                "eye_stack",
                "full_disc",
                "signed",
                "visibility",
                "contact",
                "closure",
                "coupled",
                "shading",
            }
            <= plan["evidence"].keys()
        )
        self.assertEqual(plan["parts"], ["iris"])
        self.assertNotIn("dental", plan["evidence"])

    def test_lifecycle(self):
        record = guide.select(["ears"])
        for row in record["evidence"].values():
            row.update({"pass": True, "proof": "frame 10 on test copy"})
        self.assertEqual(checks.assess(self.rules, record)["state"], "PASS")
        record["evidence"]["pinna"]["proof"] = " "
        self.assertEqual(checks.assess(self.rules, record)["state"], "PENDING")

    def test_attachment_regression(self):
        words = ["motion", "rig", "loop", "video", "hair", "accessory"]
        for i in range(1, 64):
            tags = [k for j, k in enumerate(words) if i & (1 << j)]
            self.assertEqual("follow" in checks.plan(self.rules, tags), bool(i & 15 and i & 48))

    def test_document_links(self):
        for doc in ROOT.rglob("*.md"):
            for url in re.findall(r'\]\(([^)]+)\)|src="([^"]+)"', doc.read_text(encoding="utf8")):
                path = (url[0] or url[1]).split("#")[0]
                if not path or path.startswith("https://"):
                    continue
                file = (doc.parent / path).resolve()
                self.assertTrue(file.is_relative_to(ROOT) and file.exists(), f"{doc} -> {path}")


if __name__ == "__main__":
    unittest.main()
