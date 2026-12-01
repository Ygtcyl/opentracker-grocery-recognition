"""YOLO + scikit-learn 'second check' (risk R1 mitigation).

Decision for one detected box:
  1. YOLO confidence >= yolo_trust            → keep YOLO's label
  2. classifier agrees with YOLO              → keep label (confirmed)
  3. classifier disagrees with prob >= clf_override → use classifier's label
  4. otherwise                                → keep YOLO's label, mark uncertain
     (Sprint 4 / J can treat 'uncertain' as unknown)
"""

from __future__ import annotations

from dataclasses import dataclass

import joblib
import numpy as np

from .features import FeatureExtractor


@dataclass
class Decision:
    label: str
    confidence: float
    source: str          # yolo | confirmed | classifier | uncertain


class SecondCheck:
    def __init__(self, bundle_path: str, yolo_trust: float = 0.70,
                 clf_override: float = 0.80, device: str | None = None):
        b = joblib.load(bundle_path)
        self.model, self.classes = b["model"], list(b["classes"])
        self.extractor = FeatureExtractor(b["mode"], b.get("embed_model", "yolo26n-cls.pt"),
                                          device)
        self.yolo_trust, self.clf_override = yolo_trust, clf_override

    def classify(self, crop_bgr: np.ndarray) -> tuple[str, float]:
        proba = self.model.predict_proba(self.extractor([crop_bgr]))[0]
        i = int(np.argmax(proba))
        return self.classes[i], float(proba[i])

    def decide(self, yolo_label: str, yolo_conf: float, crop_bgr) -> Decision:
        return decide(yolo_label, yolo_conf,
                      None if crop_bgr is None or yolo_conf >= self.yolo_trust
                      else self.classify(crop_bgr),
                      self.yolo_trust, self.clf_override)


def decide(yolo_label: str, yolo_conf: float, clf: tuple[str, float] | None,
           yolo_trust: float = 0.70, clf_override: float = 0.80) -> Decision:
    """Pure decision rule (unit-tested)."""
    if yolo_conf >= yolo_trust or clf is None:
        return Decision(yolo_label, yolo_conf, "yolo")
    c_label, c_prob = clf
    if c_label == yolo_label:
        return Decision(yolo_label, max(yolo_conf, c_prob), "confirmed")
    if c_prob >= clf_override:
        return Decision(c_label, c_prob, "classifier")
    return Decision(yolo_label, yolo_conf, "uncertain")
