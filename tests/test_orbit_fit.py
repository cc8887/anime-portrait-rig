import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_evidence
from orbit_fit import Setback, eye_metrics, lower_support, seat_brow, section_turn, upper_relief
from plan_parts import select


class Fitting(unittest.TestCase):
    def test_side_local_depth(self):
        shift = Setback(4, .1, .3, .4)
        for sign in (-1, 1):
            for x, expected in zip((6, 10, 14), (.1, .3, .4)):
                u = sign * (sign * x - sign * 10)
                self.assertAlmostEqual(shift(u), expected)
        # Applying the same shift to each layer leaves their spacing intact.
        for u in (-5, -1, 2, 5):
            self.assertAlmostEqual((3.2 - shift(u)) - (3 - shift(u)), .2)
        self.assertRaises(ValueError, Setback, 0, 2, 0, 1)
        self.assertRaises(ValueError, shift, math.inf)

    def test_upper_tangents_and_scale(self):
        relief = lambda h: upper_relief(h, 2, 3, .6)
        self.assertEqual(relief(1), 0)
        for h, expected in ((2, 0), (5, .6)):
            for delta in (-1e-6, 1e-6):
                self.assertAlmostEqual((relief(h + delta) - relief(h)) / delta, expected, places=5)
        self.assertAlmostEqual(upper_relief(8, 4, 6, .6), 2 * relief(4))
        self.assertRaises(ValueError, upper_relief, 1, 0, -3, .1)

    def test_lower_limit_is_separate_from_rim(self):
        for cap in (-50, 50):
            self.assertEqual(lower_support(cap, 3, .5, 0), cap)
            self.assertLessEqual(abs(lower_support(cap, 3, .5, 1) - 3), .5)
        self.assertRaises(ValueError, lower_support, 4, 3, .5, 2)

    def test_brow_ring_samples_the_whole_width(self):
        self.assertEqual(seat_brow([2, 3, 4], [.2, 0, -.1]), [2.2, 3, 3.9])
        for gaps in ((.2, .1, .05), (-.2, -.1, 0), (0, -.1), (.1, -.1, math.nan)):
            self.assertRaises(ValueError, seat_brow, [2, 3, 4], gaps)
        self.assertRaises(ValueError, seat_brow, [2, None, 4], [.1, 0, -.1])

    def test_measured_sign_and_normalization(self):
        m = eye_metrics((2, 4), (-2, 4), 5, 10, 11)
        self.assertEqual(m, dict(brow_over_ipd=.25, bridge_to_iris=1))
        m = eye_metrics((-4, 8), (4, 8), 10, 22, 20)
        self.assertEqual(m, dict(brow_over_ipd=.25, bridge_to_iris=-2))
        self.assertRaises(ValueError, eye_metrics, (0, 1), (0, 1), 2, 3, 4)

    def test_section_on_consistent_height_grid(self):
        rows = [(0, 1, 0, 1, 0), (1, 1, 0, 2, 0), (2, 2, 0, 1, 1), (3, 3, 0, 2, 2)]
        peak = section_turn(rows, 1, 1)
        self.assertEqual(peak["height"], 1.5)
        self.assertAlmostEqual(peak["degrees"], 45)
        self.assertAlmostEqual(section_turn(rows, 1, 2)["degrees"], 0, places=5)
        self.assertRaises(ValueError, section_turn, rows[:1] + rows[2:], 1, 0)
        self.assertRaises(ValueError, section_turn, rows, 1, 4)
        self.assertRaises(ValueError, section_turn, rows, 0, 0)
        self.assertRaises(ValueError, section_turn, rows + [(4, 4, 0, 0, 0)], 1, 0)


class Planning(unittest.TestCase):
    def test_separate_and_combined_paths(self):
        brow = select(["brow"])
        self.assertIn("brow_position", brow["evidence"])
        self.assertNotIn("orbital_profile", brow["evidence"])
        self.assertEqual(brow["parts"], ["brow"])
        socket = select(["orbit"])
        self.assertIn("orbital_profile", socket["evidence"])
        self.assertTrue({"brow", "sclera", "iris", "lashes"} <= set(socket["inspect_only"]))
        self.assertIn("eye_depth", select(["sclera"])["evidence"])
        self.assertNotIn("eye_depth", select(["iris"])["evidence"])
        self.assertNotIn("references/orbit-fit.md", select(["nose"])["support"])
        full = select(["brow", "orbit", "iris"], ["blink", "look"])
        self.assertIn("references/orbit-fit.md", full["support"])
        codes = {"orbital_profile", "eye_depth", "brow_position", "closure", "coupled"}
        rules = check_evidence.read_table(check_evidence.DEFAULT.read_text(encoding="utf8"))
        report = check_evidence.assess(rules, full)
        for code in codes:
            self.assertEqual(report["checks"][code]["state"], "PENDING")


if __name__ == "__main__":
    unittest.main()
