import io
import sys
import unittest
from copy import deepcopy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import artwork_fit as fit
import check_evidence
import plan_parts

HEADER = (ROOT / "assets/templates/artwork.csv").read_text()
ROWS = ("corner.R,mouth,fit,10,30,Lip,vertex,4\n"
        "corner.L,mouth,check,40,30,Marker,origin,\n"
        "wrist,arm,fit,20,80,Rig,tail,Arm.R\n")


def snapshot():
    size = [100, 120]
    return dict(lock={"size": size, "frame": 7}, anchors=fit.anchors(io.StringIO(HEADER + ROWS), size),
                projected={"corner.R": [13, 26], "corner.L": [40, 31], "wrist": [20, 80]})


class Artwork(unittest.TestCase):
    def test_observations(self):
        for rows in ("", ROWS * 2, ROWS.replace(",30,", ",nan,"), ROWS.replace("10,", "100,"),
                     ROWS.replace("origin,", "origin,0"), ROWS.replace("vertex,4", "vertex,-1"),
                     ROWS.replace("Arm.R", ""), ROWS.replace("check", "guess"), ROWS + "bad\n"):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                fit.anchors(io.StringIO(HEADER + rows), [100, 120])

    def test_before_after(self):
        base = snapshot()
        trial = snapshot()
        trial["projected"].update({"corner.R": [10, 30], "corner.L": [40, 36], "wrist": [-2, 80]})
        self.assertEqual(fit.residual(base, "corner.R"), [3, -4])
        result = fit.report(trial, fit.report(base))
        self.assertEqual(result["groups"]["mouth"]["fit"]["before_rms_px"], 5)
        self.assertEqual(result["groups"]["mouth"]["fit"]["rms_px"], 0)
        self.assertEqual(result["errors"]["corner.L"]["change_px"], 5)
        self.assertFalse(result["errors"]["wrist"]["in_frame"])
        self.assertEqual(result["errors"]["wrist"]["du_px"], -22)

    def test_locked(self):
        base = snapshot()
        for key in ("anchors", "lock"):
            altered = deepcopy(base)
            altered[key].clear()
            with self.assertRaises(ValueError):
                fit.report(altered, base)
            with self.assertRaises(ValueError):
                fit.propose(base, {"x": altered}, "mouth")

    def test_fit_does_not_optimize_checks_or_other_parts(self):
        base, x, y = snapshot(), snapshot(), snapshot()
        x["projected"].update({"corner.R": [18, 26], "corner.L": [45, 31], "wrist": [90, 0]})
        y["projected"]["corner.R"] = [13, 31]
        step = fit.propose(base, {"x": x, "y": y}, "mouth", damping_px=0.001)
        self.assertAlmostEqual(step["x"], -0.6)
        self.assertAlmostEqual(step["y"], 0.8)
        x["projected"]["corner.R"] = [13.1, 26]
        self.assertAlmostEqual(fit.propose(base, {"x": x}, "mouth", 0.001)["x"], -1)
        for group, damping in [("hair", 1), ("mouth", 0), ("mouth", float("nan"))]:
            with self.assertRaises(ValueError):
                fit.propose(base, {"x": x}, group, damping)

    def test_scoped_evidence(self):
        rules = check_evidence.read_table(check_evidence.DEFAULT.read_text())
        ids = {"artwork", "fit_residual", "fit_guard"}
        for tag in ("posed", "artfit"):
            plan = plan_parts.select(["lips"], [tag])
            self.assertIn("references/artwork-fit.md", plan["support"])
            self.assertTrue(ids <= plan["evidence"].keys())
            self.assertFalse({"standing", "neutral_views", "fingers"} & plan["evidence"].keys())
            self.assertEqual("neutral_pose" in plan["evidence"], tag == "posed")
            for row in plan["evidence"].values():
                row.update({"pass": True, "proof": "test"})
            del plan["evidence"]["fit_guard"]
            self.assertEqual(check_evidence.assess(rules, plan)["state"], "PENDING")
            plan["evidence"]["fit_guard"] = {"pass": False, "proof": "neutral drift"}
            self.assertEqual(check_evidence.assess(rules, plan)["state"], "FAIL")
        for other in (["ref", "profile"], ["sheets", "apose"], ["keys"]):
            self.assertFalse(ids & plan_parts.select(["face"], other)["evidence"].keys())
