"""Integration tests: detections → controller → back-end → bridge → receipt.

Uses the real catalog (data/catalog.csv, 23 classes), SQLite and fake
detections, so no camera, model or MySQL is needed.
Run:  python -m unittest discover -v tests
"""

import csv
import tempfile
import unittest
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from opentracker.config import ROOT, load_config
from opentracker.controller import CheckoutController, catalog_mismatch
from opentracker.db import Database
from opentracker.detector import Detection
from opentracker.logformat import parse_log

MODEL_NAMES = ['Bitter melon', 'Brinjal', 'Cabbage', 'Calabash', 'Capsicum', 'Cauliflower',
               'Garlic', 'Ginger', 'Green Chili', 'Lady finger', 'Onion', 'Potato',
               'Sponge Gourd', 'Tomato', 'apple', 'banana', 'cucumber', 'dragon fruit',
               'guava', 'orange', 'pear', 'pineapple', 'sugar apple']


class Clock:
    def __init__(self, step=0.1):
        self.t, self.step = datetime(2026, 11, 23, 10, 0, 0), timedelta(seconds=step)

    def __call__(self):
        self.t += self.step
        return self.t


class Perf:
    """Monotonic clock advancing 0.1 s per call (≈ 10 FPS)."""
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        self.t += 0.1
        return self.t


def frames(basket, per_object=8, flicker=None):
    """One tracked object per item; `flicker` = {track_id: (label, n_frames)}."""
    for tid, label in enumerate(basket, 1):
        for i in range(per_object):
            lab = label
            if flicker and tid in flicker and i < flicker[tid][1]:
                lab = flicker[tid][0]
            yield [Detection(tid, lab, 0.8), Detection(500, "person", 0.9)]


class IntegrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.cfg = load_config(d / "none.ini")
        self.cfg["app"]["log_dir"] = str(d / "logs")
        self.cfg["app"]["receipt_dir"] = str(d / "receipts")
        self.cfg["app"]["min_frames"] = "5"
        self.db = Database("sqlite", sqlite_path=":memory:")
        self.db.init_schema()
        self.db.load_catalog_csv(ROOT / "data" / "catalog.csv")
        self.out = []
        self.ctrl = CheckoutController(self.db, self.cfg, out=self.out.append,
                                       clock=Clock(), perf_clock=Perf())

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def run_session(self, basket, **kw):
        self.ctrl.start()
        for dets in frames(basket, **kw):
            self.ctrl.feed(dets, infer_ms=45.0)
        return self.ctrl.close()

    def test_catalog_matches_model_classes(self):
        missing, unused = catalog_mismatch(MODEL_NAMES, self.db.products())
        self.assertEqual((missing, unused), ([], []))

    def test_mismatch_detected(self):
        missing, unused = catalog_mismatch(MODEL_NAMES + ["oren"],
                                           list(self.db.products())[:-1])
        self.assertIn("oren", missing)
        self.assertEqual(len(unused), 0)

    def test_end_to_end_receipt(self):
        r = self.run_session(["apple", "apple", "Tomato", "Green Chili", "banana"])
        # 2×9.00 + 7.00 + 3.00 + 12.50
        self.assertEqual(r.total, "40.50")
        lines = {x["product_name"]: int(x["quantity"])
                 for x in self.db.receipt_lines(r.session_id)}
        self.assertEqual(lines, {"Elma": 2, "Domates": 1, "Sivri biber": 1, "Muz": 1})
        self.assertIn("40.50", r.receipt_path.read_text(encoding="utf-8"))

    def test_flickering_label_uses_majority_vote(self):
        # track 1 is 'pear' for 2 of its first 5 frames, 'apple' for 3 → apple
        r = self.run_session(["apple"], flicker={1: ("pear", 2)})
        lines = [x["product_name"] for x in self.db.receipt_lines(r.session_id)]
        self.assertEqual(lines, ["Elma"])

    def test_two_sessions_back_to_back(self):
        a = self.run_session(["apple"])
        b = self.run_session(["banana", "banana"])
        self.assertNotEqual(a.session_code, b.session_code)
        self.assertEqual((a.total, b.total), ("9.00", "25.00"))

    def test_empty_session_gives_no_receipt(self):
        self.ctrl.start()
        self.ctrl.feed([Detection(500, "person", 0.9)] * 10)
        self.assertIsNone(self.ctrl.close())

    def test_speed_criterion_recorded(self):
        self.run_session(["apple", "pear"])
        s = self.ctrl.perf_summary()
        self.assertEqual(s["items"], 2)
        self.assertLess(s["max_delay_s"], 3.0)          # criterion 2
        with open(Path(self.cfg["app"]["log_dir"]) / "performance.csv",
                  encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["mean_infer_ms"], "45.0")

    def test_log_is_valid_for_bridge(self):
        r = self.run_session(["pineapple"])
        s = parse_log(Path(self.cfg["app"]["log_dir"]) / f"{r.session_code}.log")
        self.assertEqual(s.total, Decimal("120.00"))


class AppLoopTest(unittest.TestCase):
    """Runs app.run() headless with a fake detector instead of YOLO."""

    def test_run_headless(self):
        import opentracker.app as app

        class FakeDetector:
            class_names = MODEL_NAMES
            checker = None

            def stream(self, source):
                for dets in frames(["orange", "orange", "Onion"]):
                    yield None, dets, 40.0

        with tempfile.TemporaryDirectory() as d:
            cfg = load_config(Path(d) / "none.ini")
            cfg["database"]["sqlite_path"] = str(Path(d) / "t.db")
            cfg["app"]["log_dir"] = str(Path(d) / "logs")
            cfg["app"]["receipt_dir"] = str(Path(d) / "receipts")
            db = Database.from_config(cfg)
            db.init_schema()
            db.load_catalog_csv(ROOT / "data" / "catalog.csv")
            db.close()
            original = app.build_detector
            app.build_detector = lambda cfg: FakeDetector()
            try:
                app.run(cfg, source="0", show=False)
            finally:
                app.build_detector = original
            receipts = list((Path(d) / "receipts").glob("*.txt"))
            self.assertEqual(len(receipts), 1)
            self.assertIn("21.00", receipts[0].read_text(encoding="utf-8"))  # 2×8.50+4.00


if __name__ == "__main__":
    unittest.main()
