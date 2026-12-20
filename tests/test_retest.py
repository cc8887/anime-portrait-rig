import json
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import check_evidence
import head_sections
import plan_parts
import retest


def save(path, data):
    path.write_text(json.dumps(data), encoding="utf8")
    return path


class Review(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.groups = ["head", "neck", "arm.L", "arm.R", "pose", "motion"]
        fields, views = retest.required(self.groups)
        self.spec = save(self.root / "limits.json", dict(
            groups=self.groups, limits={k: [10, 1] for k in fields}))
        self.data = dict(lock=dict(frame=1, camera="source", scale=6),
                         values=dict.fromkeys(fields, 10), views=dict.fromkeys(views, "grid.png"),
                         review="Checked the turn", visual_ok=True)
        self.before = self.stamp("draft")
        self.final = self.root / "next" / "model.blend"

    def stamp(self, name):
        d = self.root / name
        d.mkdir()
        model = d / "model.blend"
        model.write_bytes(name.encode())
        Image.new("RGB", (4, 4)).save(d / "grid.png")
        raw = save(d / "data.json", self.data)
        return save(d / "stamp.json", retest.collect(d, self.spec, model, raw))

    def test_block_each_regression(self):
        for key in ("front90", "back45", "H", "pose_width", "arm.R.skin", "arm.L.cuff"):
            self.data["values"][key] = 12
            receipt = self.stamp(key)
            r = retest.compare(self.before, receipt, receipt.parent / "model.blend")
            self.assertEqual(r["rejected"], [key])
            self.assertEqual(r["state"], "FAIL")
            self.data["values"][key] = 10

    def test_visual_rejection(self):
        self.data["visual_ok"] = False
        r = retest.compare(self.before, self.stamp("next"), self.final)
        self.assertEqual(r["rejected"], ["visual"])

    def test_same_camera_and_inputs(self):
        self.data["lock"]["scale"] = 5
        with self.assertRaisesRegex(ValueError, "camera"):
            retest.compare(self.before, self.stamp("next"), self.final)
        self.data["lock"]["scale"] = 6
        self.data["views"]["art"] = "../draft/grid.png"
        old = self.stamp("same")
        with self.assertRaisesRegex(ValueError, "separate"):
            retest.compare(self.before, old, old.parent / "model.blend")

    def test_missing_views_nonfinite_and_unseen(self):
        spec = retest.read(self.spec)
        self.data["values"]["notch"] = float("nan")
        with self.assertRaises(ValueError):
            retest.validate(spec, self.data)
        del spec["limits"]["notch"], self.data["values"]["notch"]
        with self.assertRaises(ValueError):
            retest.validate(spec, self.data)
        spec["unseen"] = {"notch": "obscured"}
        retest.validate(spec, self.data)
        del self.data["views"]["arm_side"]
        with self.assertRaises(ValueError):
            retest.validate(spec, self.data)

    def test_both_arms(self):
        s = retest.read(self.spec)
        s["groups"].remove("arm.R")
        for k in list(s["limits"]):
            if k.startswith("arm.R"):
                del s["limits"][k], self.data["values"][k]
        save(self.spec, s)
        a = self.stamp("a")
        b = self.stamp("next")
        self.assertEqual(retest.compare(a, b, self.final, ["hands"])["state"], "PASS")
        with self.assertRaises(ValueError):
            retest.compare(a, b, self.final, ["hands", "botharms"])

    def test_evidence_rechecks_files(self):
        plan = plan_parts.select(["face", "bust", "hands"], ["posed", "motion", "botharms"])
        rules = check_evidence.read_table(check_evidence.DEFAULT.read_text())
        for item in plan["evidence"].values():
            item.update({"pass": True, "proof": "checked"})
        state = lambda: check_evidence.assess(rules, plan, self.root)["state"]
        self.assertEqual(state(), "PENDING")
        self.stamp("next")
        plan["retest"].update(before="draft/stamp.json", after="next/stamp.json", model="next/model.blend")
        self.assertEqual(state(), "PASS")
        plan["retest"]["model"] = "draft/model.blend"
        self.assertEqual(state(), "FAIL")
        plan["retest"]["model"] = "next/model.blend"
        self.final.write_bytes(b"modified after capture")
        self.assertEqual(state(), "FAIL")

    def test_edge_interpolation(self):
        p = [(-1, -0.7, 2), (1, 0.5, 2), (0, 0, 0)]
        d = head_sections.sections(p, [[0, 2], [1, 2]], [50])
        np.testing.assert_allclose(list(d["values"].values()), [2, 100, 60, 15, 5])
        np.testing.assert_allclose(d["extremes"]["90"][0], [-17.5, 12.5])
        with self.assertRaises(ValueError):
            head_sections.sections(p, [[0, 2]], [100])
