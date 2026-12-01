"""Unit and integration tests (SQLite, fake detections – no model, no MySQL).

Run:  python -m unittest discover -v tests
"""

import tempfile
import unittest
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from opentracker.backend import CheckoutBackend
from opentracker.bridge import run_bridge
from opentracker.config import ROOT, load_config
from opentracker.db import Database
from opentracker.fake_detector import fake_stream
from opentracker.logformat import (LogFormatError, format_line, parse_line,
                                   parse_log)


class Clock:
    def __init__(self):
        self.t = datetime(2026, 11, 21, 10, 0, 0)

    def __call__(self):
        self.t += timedelta(seconds=1)
        return self.t


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.db = Database("sqlite", sqlite_path=":memory:")
        self.db.init_schema()
        self.db.load_catalog_csv(ROOT / "tests" / "fixtures" / "catalog_test.csv")
        self.cfg = load_config(self.dir / "none.ini")
        self.cfg["app"]["receipt_dir"] = str(self.dir / "receipts")
        self.backend = CheckoutBackend(self.db.products(), self.dir / "logs",
                                       min_frames=3, clock=Clock(), out=lambda s: None)

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def run_session(self, basket, noise=True):
        self.backend.start()
        for tid, label, conf in fake_stream(basket, frames=5, noise=noise):
            self.backend.on_detection(tid, label, conf)
        return self.backend.close()


class CatalogTests(Base):
    def test_catalog_loaded(self):
        p = self.db.products()
        self.assertEqual(len(p), 12)
        self.assertEqual(p["apple"].unit_price, Decimal("9.00"))

    def test_reload_updates_not_duplicates(self):
        self.db.load_catalog_csv(ROOT / "tests" / "fixtures" / "catalog_test.csv")
        self.assertEqual(len(self.db.products()), 12)


class LogFormatTests(unittest.TestCase):
    def test_roundtrip(self):
        line = format_line("2026-11-21 10:00:00", "ITEM", name="Dolmalık biber",
                           unit_price=Decimal("5.5"), key="bell_pepper")
        t, e, f = parse_line(line)
        self.assertEqual((t, e, f["name"], f["unit_price"]),
                         ("2026-11-21 10:00:00", "ITEM", "Dolmalık biber", "5.50"))

    def test_pipe_in_value_is_escaped(self):
        _, _, f = parse_line(format_line("t", "ITEM", name="a|b"))
        self.assertEqual(f["name"], "a/b")


class BackendTests(Base):
    def test_counts_each_object_once_and_ignores_noise(self):
        log = self.run_session(["apple", "apple", "banana"])
        s = parse_log(log)
        self.assertEqual([i.key for i in s.items], ["apple", "apple", "banana"])
        self.assertEqual(s.total, Decimal("30.50"))

    def test_no_detection_before_start(self):
        self.assertIsNone(self.backend.on_detection(1, "apple"))

    def test_empty_session(self):
        s = parse_log(self.run_session([]))
        self.assertEqual((len(s.items), s.total), (0, Decimal("0.00")))


class BridgeTests(Base):
    def test_end_to_end_receipt_matches_log(self):
        log = self.run_session(["apple", "bread", "apple", "simit"])
        r = run_bridge(log, self.db, self.cfg)
        self.assertEqual(r.total, "53.00")
        lines = {x["product_name"]: int(x["quantity"])
                 for x in self.db.receipt_lines(r.session_id)}
        self.assertEqual(lines, {"Elma": 2, "Ekmek": 1, "Simit": 1})
        text = r.receipt_path.read_text(encoding="utf-8")
        self.assertIn("53.00", text)
        self.assertEqual(self.db.find_session(r.session_code)["status"],
                         "RECEIPT_PRINTED")

    def test_bridge_is_idempotent(self):
        log = self.run_session(["apple"])
        a = run_bridge(log, self.db, self.cfg)
        b = run_bridge(log, self.db, self.cfg)
        self.assertEqual(a.session_id, b.session_id)
        self.assertEqual(len(self.db.receipt_lines(a.session_id)), 1)

    def test_unclosed_session_rejected(self):
        self.backend.start()
        for d in fake_stream(["apple"], frames=5, noise=False):
            self.backend.on_detection(*d)
        with self.assertRaises(LogFormatError):
            run_bridge(self.backend.log_path, self.db, self.cfg)

    def test_tampered_total_rejected(self):
        log = self.run_session(["apple"])
        text = log.read_text(encoding="utf-8").replace("total=9.00\n", "total=1.00\n")
        log.write_text(text, encoding="utf-8")
        with self.assertRaises(LogFormatError):
            run_bridge(log, self.db, self.cfg)


if __name__ == "__main__":
    unittest.main()
