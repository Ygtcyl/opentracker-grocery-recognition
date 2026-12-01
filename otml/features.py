"""Feature extraction for the scikit-learn classifier.

Two modes:
  embed  – feature vector from a small pre-trained classification network
           (yolo26n-cls, ImageNet). Most accurate. Needs ultralytics.
  color  – hand-crafted HSV colour histogram + shape statistics. Very fast,
           no deep model, weaker on look-alike classes. Good as a baseline.
"""

from __future__ import annotations

import cv2
import numpy as np


def color_features(crop_bgr: np.ndarray) -> np.ndarray:
    img = cv2.resize(crop_bgr, (64, 64), interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    feats = []
    for ch, bins, rng in ((0, 18, 180), (1, 8, 256), (2, 8, 256)):
        h = cv2.calcHist([hsv], [ch], None, [bins], [0, rng]).ravel()
        feats.append(h / (h.sum() + 1e-6))
    stats = np.concatenate([hsv.reshape(-1, 3).mean(0) / 255.0,
                            hsv.reshape(-1, 3).std(0) / 255.0])
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 50, 150).mean() / 255.0
    h, w = crop_bgr.shape[:2]
    aspect = np.array([w / max(h, 1), edges])
    return np.concatenate(feats + [stats, aspect]).astype(np.float32)


class FeatureExtractor:
    def __init__(self, mode: str = "embed", embed_model: str = "yolo26n-cls.pt",
                 device: str | None = None):
        if mode not in ("embed", "color"):
            raise ValueError("mode: embed | color")
        self.mode = mode
        self.embed_model_name = embed_model
        self.device = device
        self._model = None

    def _embedder(self):
        if self._model is None:
            from ultralytics import YOLO
            self._model = YOLO(self.embed_model_name)
        return self._model

    def __call__(self, crops: list[np.ndarray], batch: int = 64) -> np.ndarray:
        if not crops:
            return np.zeros((0, 0), np.float32)
        if self.mode == "color":
            return np.stack([color_features(c) for c in crops])
        model, out = self._embedder(), []
        for i in range(0, len(crops), batch):
            embs = model.embed(crops[i:i + batch], device=self.device, verbose=False)
            out.extend(e.detach().cpu().numpy().ravel() for e in embs)
        return np.stack(out).astype(np.float32)


def crop(image: np.ndarray, xyxy, pad: float = 0.05) -> np.ndarray | None:
    """Cut a box out of an image with a small margin; None if too small."""
    h, w = image.shape[:2]
    x1, y1, x2, y2 = xyxy
    px, py = (x2 - x1) * pad, (y2 - y1) * pad
    x1, y1 = int(max(0, x1 - px)), int(max(0, y1 - py))
    x2, y2 = int(min(w, x2 + px)), int(min(h, y2 + py))
    if x2 - x1 < 8 or y2 - y1 < 8:
        return None
    return image[y1:y2, x1:x2]
