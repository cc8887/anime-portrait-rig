import io
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import sheet_check
import plan_parts

HEADER = "view,crown,eye,chin,nose_base,mouth\n"


class Neutral(unittest.TestCase):
    def test_registration(self):
        out = sheet_check.diagnose(io.StringIO(HEADER + "front,20,80,120,100,110\nside,10,40,80,60,72\n"))
        self.assertEqual(out["side_to_front"]["above_eye"], 2)
        self.assertEqual(out["side_to_front"]["below_eye"], 1)
        residuals = out["residual_y_px"]
        self.assertLess(residuals["eye"]["uniform"], 0)
        self.assertEqual(residuals["nose_base"]["piecewise"], 0)
        self.assertEqual(residuals["mouth"]["piecewise"], 2)

    def test_absent_and_bad_rows(self):
        a = "side,0,100,180,,\n"
        b = "front,10,110,190,140,160\n"
        self.assertIsNone(sheet_check.diagnose(io.StringIO(HEADER + a + b))["residual_y_px"]["mouth"])
        for line in ("", b, a.replace("100", "nan"), a.replace("100", "0"), a.rstrip() + ",3\n"):
            with self.assertRaises(ValueError):
                sheet_check.diagnose(io.StringIO(HEADER + b + line))

    def test_scope(self):
        r = plan_parts.select(["body", "rig", "hands"], ["sheets", "apose", "posed", "motion", "independent"])
        self.assertTrue({"register", "standing", "independent_run", "travel", "artwork", "neutral_views", "provenance"} <= r["evidence"].keys())
        self.assertIn("references/neutral.md", r["support"])
        self.assertNotIn("standing", plan_parts.select(["face"], ["sheets"])["evidence"])
        self.assertNotIn("travel", plan_parts.select(["body"], ["apose"])["evidence"])
        self.assertNotIn("register", plan_parts.select(["iris"], ["look"])["evidence"])
        self.assertNotIn("body", plan_parts.BARE)
