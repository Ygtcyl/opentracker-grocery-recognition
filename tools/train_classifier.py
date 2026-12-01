"""Train the scikit-learn second-check classifier on ground-truth box crops.

    python tools/train_classifier.py --data datasets/opentracker/data.yaml
    python tools/train_classifier.py --data ... --mode color      # no deep model

Crops every labelled box from the train split (at most --max-per-class per
class), extracts features, trains the classifier and evaluates it on the val
split crops. Output: models/second_check.joblib, reports/classifier_report.txt,
reports/classifier_confusion.csv
"""

import argparse
import csv
import random
import sys
import time
from pathlib import Path

import cv2
import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from otml.dataset import YoloDataset  # noqa: E402
from otml.features import FeatureExtractor, crop  # noqa: E402


def collect_crops(ds: YoloDataset, split: str, max_per_class: int, seed: int = 0):
    rnd = random.Random(seed)
    images = ds.images(split)
    rnd.shuffle(images)
    crops, labels, per_class = [], [], {}
    for img_path in images:
        boxes = [b for b in ds.boxes(img_path) if per_class.get(b.cls, 0) < max_per_class]
        if not boxes:
            continue
        img = cv2.imread(str(img_path))
        if img is None:
            continue
        h, w = img.shape[:2]
        for b in boxes:
            c = crop(img, b.xyxy(w, h))
            if c is not None and per_class.get(b.cls, 0) < max_per_class:
                crops.append(c)
                labels.append(ds.names[b.cls])
                per_class[b.cls] = per_class.get(b.cls, 0) + 1
    return crops, np.array(labels)


def build_model(mode: str):
    if mode == "embed":
        return make_pipeline(StandardScaler(),
                             LogisticRegression(max_iter=3000, C=0.5,
                                                class_weight="balanced"))
    return RandomForestClassifier(n_estimators=300, min_samples_leaf=2,
                                  class_weight="balanced", n_jobs=-1, random_state=0)


def train(ds: YoloDataset, mode: str, max_per_class: int, out_dir: Path,
          report_dir: Path, device=None, extractor=None):
    extractor = extractor or FeatureExtractor(mode, device=device)
    t0 = time.time()
    xtr_img, ytr = collect_crops(ds, "train", max_per_class)
    xva_img, yva = collect_crops(ds, "val", max_per_class // 2 or 1, seed=1)
    print(f"Kırpıntı: train {len(ytr)}, val {len(yva)}")
    xtr, xva = extractor(xtr_img), extractor(xva_img)

    model = build_model(mode).fit(xtr, ytr)
    pred = model.predict(xva)
    acc = accuracy_score(yva, pred)
    labels = sorted(set(ytr) | set(yva))

    out_dir.mkdir(parents=True, exist_ok=True)
    report_dir.mkdir(parents=True, exist_ok=True)
    bundle = {"model": model, "classes": list(model.classes_), "mode": mode,
              "embed_model": extractor.embed_model_name, "val_accuracy": acc}
    joblib.dump(bundle, out_dir / "second_check.joblib")

    rep = classification_report(yva, pred, labels=labels, zero_division=0)
    (report_dir / "classifier_report.txt").write_text(
        f"mode={mode}  train={len(ytr)}  val={len(yva)}  "
        f"val_accuracy={acc:.4f}  süre={time.time() - t0:.0f}s\n\n{rep}", encoding="utf-8")
    cm = confusion_matrix(yva, pred, labels=labels)
    with open(report_dir / "classifier_confusion.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["gerçek \\ tahmin"] + labels)
        for lab, row in zip(labels, cm):
            w.writerow([lab] + list(row))
    return acc, rep


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", required=True)
    p.add_argument("--mode", default="embed", choices=["embed", "color"])
    p.add_argument("--max-per-class", type=int, default=400)
    p.add_argument("--device", default=None)
    args = p.parse_args()
    acc, rep = train(YoloDataset(args.data), args.mode, args.max_per_class,
                     ROOT / "models", ROOT / "reports", args.device)
    print(rep)
    print(f"Val doğruluğu (kırpıntı sınıflandırma): {acc:.1%}")


if __name__ == "__main__":
    main()
