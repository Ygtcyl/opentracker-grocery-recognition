"""Session controller: detections → back-end → (on close) bridge → receipt.

Kept free of camera/UI code so the full pipeline can be tested with fake
detections (tests/test_integration.py).
"""

from __future__ import annotations

import csv
import statistics
from pathlib import Path

from .backend import CheckoutBackend
from .bridge import BridgeResult, run_bridge
from .config import resolve
from .db import Database


def catalog_mismatch(model_names, catalog_keys):
    """Class names the model can output but the catalog lacks (these items
    would never be charged), and catalog keys the model never outputs."""
    m, c = set(model_names), set(catalog_keys)
    return sorted(m - c), sorted(c - m)


class CheckoutController:
    def __init__(self, db: Database, cfg, out=print, clock=None, perf_clock=None):
        self.db, self.cfg, self.out = db, cfg, out
        self.backend = CheckoutBackend(db.products(), resolve(cfg["app"]["log_dir"]),
                                       cfg["app"].getint("min_frames"), clock=clock,
                                       out=out, perf_clock=perf_clock)
        self.infer_ms: list[float] = []

    @property
    def is_open(self):
        return self.backend.is_open

    def start(self) -> str:
        self.infer_ms = []
        code = self.backend.start()
        return code

    def feed(self, detections, infer_ms: float | None = None):
        if infer_ms is not None:
            self.infer_ms.append(infer_ms)
        for d in detections:
            self.backend.on_detection(d.track_id, d.label, d.conf)

    def close(self) -> BridgeResult | None:
        """Close the session; returns the bridge result, or None if empty."""
        if not self.is_open:
            return None
        code, items = self.backend.session_code, sum(self.backend.basket.values())
        log = self.backend.close()
        self._write_perf(code)
        if items == 0:
            self.out("Boş oturum kapatıldı, fiş üretilmedi.")
            return None
        res = run_bridge(log, self.db, self.cfg)
        for w in res.warnings:
            self.out(f"UYARI: {w}")
        if res.receipt_path.suffix == ".txt":
            self.out("\n" + res.receipt_path.read_text(encoding="utf-8"))
        self.out(f"Fiş: {res.receipt_path}")
        return res

    def perf_summary(self) -> dict:
        d, ms = self.backend.delays, sorted(self.infer_ms)
        return {"items": len(d),
                "max_delay_s": round(max(d), 3) if d else 0.0,
                "mean_delay_s": round(statistics.mean(d), 3) if d else 0.0,
                "frames": len(ms),
                "mean_infer_ms": round(statistics.mean(ms), 1) if ms else 0.0,
                "p95_infer_ms": round(ms[int(0.95 * (len(ms) - 1))], 1) if ms else 0.0}

    def _write_perf(self, session_code: str):
        """Append one row per session to logs/performance.csv (criterion 2, K)."""
        s = self.perf_summary()
        path = Path(self.backend.log_dir) / "performance.csv"
        new = not path.exists()
        with path.open("a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["session"] + list(s))
            if new:
                w.writeheader()
            w.writerow({"session": session_code, **s})
        if s["items"]:
            self.out(f"Süre: ürün başına ilk görülmeden konsola ort. {s['mean_delay_s']} sn, "
                     f"maks. {s['max_delay_s']} sn · çıkarım ort. {s['mean_infer_ms']} ms")
