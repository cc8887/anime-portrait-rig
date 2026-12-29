import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_evidence
import face_reference
import plan_parts


class Likeness(unittest.TestCase):
    def setUp(self):
        self.lock = json.loads((ROOT / "assets/templates/face-reference.json").read_text(encoding="utf8"))
        self.new = dict(space=self.lock["space"], source="candidate, neutral front",
                        values={k: v["target"] for k, v in self.lock["metrics"].items()})

    def test_no_compensation_between_features(self):
        self.assertEqual(face_reference.compare(self.lock, self.new)["state"], "PASS")
        self.new["values"]["left_outer_rise"] = 4.5
        result = face_reference.compare(self.lock, self.new)
        self.assertEqual(result["rejected"], ["left_outer_rise"])
        self.assertGreater(result["metrics"]["left_outer_rise"]["improvement"], 0)

    def test_units_and_missing_observations(self):
        for bad in (None, True, float("nan"), float("inf"), "2"):
            self.assertRaises(ValueError, face_reference.compare, self.lock,
                              dict(self.new, values=dict(self.new["values"], jaw_width_95=bad)))
        for new in (dict(self.new, space="different camera"), dict(self.new, values={})):
            self.assertRaises(ValueError, face_reference.compare, self.lock, new)
        self.lock["metrics"]["jaw_width_95"]["tolerance"] = -1
        self.assertRaises(ValueError, face_reference.compare, self.lock, self.new)

    def test_plan_and_recheck(self):
        doc = plan_parts.select(["face", "nose", "orbit"], ["likeness"])
        self.assertIn("references/face-design.md", doc["support"])
        self.assertTrue({"eyelid_design", "nasal_design", "contour_design"} <= doc["evidence"].keys())
        self.assertNotIn("likeness", plan_parts.select(["hands"]))
        rules = check_evidence.read_table(check_evidence.DEFAULT.read_text(encoding="utf8"))
        doc["evidence"]["likeness_match"].update({"pass": True, "proof": "front and side"})
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)

            def state():
                return check_evidence.assess(rules, doc, root)["checks"]["likeness_match"]["state"]

            self.assertEqual(state(), "PENDING")
            doc["likeness"] = dict(lock="lock.json", measured="result.json")
            self.assertEqual(state(), "FAIL")
            (root / "lock.json").write_text(json.dumps(self.lock), encoding="utf8")
            (root / "result.json").write_text(json.dumps(self.new), encoding="utf8")
            self.assertEqual(state(), "PASS")
            self.new["values"]["tip_retreat_ratio"] = 1.2
            (root / "result.json").write_text(json.dumps(self.new), encoding="utf8")
            self.assertEqual(state(), "FAIL")
