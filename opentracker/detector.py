"""YOLO tracking + optional scikit-learn second check (from activity H)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class Detection:
    track_id: int
    label: str
    conf: float
    xyxy: tuple = ()
    source: str = "yolo"       # yolo | confirmed | classifier | uncertain


class Detector:
    def __init__(self, weights: str, classifier: str | None = None, conf: float = 0.5,
                 imgsz: int = 640, device: str | None = None,
                 tracker: str = "bytetrack.yaml", yolo_trust: float = 0.70,
                 clf_override: float = 0.90):
        from ultralytics import YOLO
        self.model = YOLO(weights)
        self.conf, self.imgsz, self.device, self.tracker = conf, imgsz, device or None, tracker
        self.checker = None
        if classifier and Path(classifier).exists():
            from otml.second_check import SecondCheck
            self.checker = SecondCheck(classifier, yolo_trust, clf_override, device)

    @property
    def class_names(self) -> list[str]:
        return list(self.model.names.values())

    def stream(self, source):
        """Yields (ultralytics Result, [Detection], inference ms) per frame."""
        from otml.features import crop
        for r in self.model.track(source=source, stream=True, persist=True,
                                  conf=self.conf, imgsz=self.imgsz, device=self.device,
                                  tracker=self.tracker, verbose=False):
            dets = []
            b = r.boxes
            if b is not None and b.id is not None:
                for xy, tid, c, cf in zip(b.xyxy.tolist(), b.id.int().tolist(),
                                          b.cls.int().tolist(), b.conf.tolist()):
                    label, src = r.names[c], "yolo"
                    if self.checker and cf < self.checker.yolo_trust:
                        d = self.checker.decide(label, cf, crop(r.orig_img, xy))
                        label, src = d.label, d.source
                    dets.append(Detection(tid, label, float(cf), tuple(xy), src))
            yield r, dets, sum(r.speed.values())
