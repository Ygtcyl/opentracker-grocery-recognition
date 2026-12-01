"""Fake detections, so the back-end and bridge can be tested without YOLO.

Each item in the basket appears as one tracked object for `frames` frames.
Some noise is added: a non-catalog object and a short flicker that must not
be counted.
"""

from __future__ import annotations

import random


def fake_stream(basket: list[str], frames: int = 8, noise: bool = True, seed: int = 1):
    """Yields (track_id, label, confidence) tuples, frame by frame."""
    rnd = random.Random(seed)
    track = 1
    for label in basket:
        for _ in range(frames):
            yield track, label, round(rnd.uniform(0.6, 0.95), 2)
            if noise and rnd.random() < 0.3:
                yield 900, "person", 0.8           # not in catalog → ignored
        track += 1
    if noise and basket:
        for _ in range(2):                          # flicker → below min_frames
            yield 999, basket[0], 0.4
