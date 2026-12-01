"""Checkout back-end: receives detections, prints and logs counted items.

The detector (YOLO via opentracker.detector, or fake_detector) calls
on_detection() for every tracked object in every frame. An object is counted
once, after it has been seen in `min_frames` frames.
"""

from __future__ import annotations

import time
from collections import Counter
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from .db import Product
from .logformat import TIME_FMT, format_line


class CheckoutBackend:
    def __init__(self, products: dict[str, Product], log_dir: str | Path = "logs",
                 min_frames: int = 5, clock=None, out=print, perf_clock=None):
        self.products = products
        self.min_frames = min_frames
        self._clock = clock or datetime.now
        self._perf = perf_clock or time.monotonic
        self._out = out
        self._votes: dict[int, Counter] = {}
        self._first_seen: dict[int, float] = {}
        self.delays: list[float] = []   # first seen → printed, seconds (criterion 2)
        self._seen: dict[int, int] = {}
        self._counted: set[int] = set()
        self.basket: dict[str, int] = {}
        self.total = Decimal("0.00")
        self.log_dir = Path(log_dir)
        self.log_path: Path | None = None
        self.session_code: str | None = None

    @property
    def is_open(self) -> bool:
        return self.session_code is not None

    def _now(self) -> str:
        return self._clock().strftime(TIME_FMT)

    def _emit(self, event: str, **fields) -> str:
        line = format_line(self._now(), event, **fields)
        self._out(line)
        with self.log_path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")
            f.flush()
        return line

    # ------------------------------------------------------------------
    def start(self) -> str:
        if self.is_open:
            raise RuntimeError("Açık bir oturum var.")
        # milliseconds included: a new session can start in the same second
        self.session_code = "S" + self._clock().strftime("%Y%m%d-%H%M%S-%f")[:-3]
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.log_path = self.log_dir / f"{self.session_code}.log"
        self._seen.clear(); self._counted.clear(); self.basket.clear()
        self._votes.clear(); self._first_seen.clear(); self.delays = []
        self.total = Decimal("0.00")
        self._emit("SESSION_START", session=self.session_code)
        return self.session_code

    def on_detection(self, track_id: int, label: str, conf: float = 1.0):
        """Returns the printed line when an item is counted, else None.

        The label of a tracked object can flicker between frames, so each
        frame is a vote; when the object has been seen in `min_frames` frames
        it is counted with the most frequent label."""
        if not self.is_open or track_id in self._counted:
            return None
        if label not in self.products:
            return None                 # unknown objects: Sprint 4 (J)
        votes = self._votes.setdefault(track_id, Counter())
        votes[label] += 1
        self._first_seen.setdefault(track_id, self._perf())
        self._seen[track_id] = self._seen.get(track_id, 0) + 1
        if self._seen[track_id] < self.min_frames:
            return None

        label = votes.most_common(1)[0][0]
        product = self.products[label]
        self.delays.append(self._perf() - self._first_seen[track_id])
        self._counted.add(track_id)
        self.basket[label] = self.basket.get(label, 0) + 1
        self.total += product.unit_price
        return self._emit("ITEM", name=product.name, qty=1,
                          in_basket=self.basket[label],
                          unit_price=product.unit_price,
                          line_total=product.unit_price,
                          total=self.total, key=label)

    def close(self) -> Path:
        """Ends the session and returns the log path for the bridge."""
        if not self.is_open:
            raise RuntimeError("Açık oturum yok.")
        self._emit("SESSION_END", items=sum(self.basket.values()), total=self.total)
        path, self.session_code = self.log_path, None
        return path
