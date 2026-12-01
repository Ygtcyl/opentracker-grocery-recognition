"""Evaluate the trained system against the success criteria.

    python tools/evaluate.py --data datasets/opentracker/data.yaml
    python tools/evaluate.py --data ... --split test --no-second-check

For every image: run YOLO, match predictions to ground truth (IoU >= 0.5),
optionally re-check uncertain boxes with the classifier, and measure time.

Main metric (success criterion 1, target >= 85 %):
    accuracy = correctly classified objects / all ground-truth objects
(missed objects count as wrong). Also reported: accuracy on detected objects,
recall, false positives, per-class accuracy, latency (criterion 2: < 3 s).
Output: reports/evaluation_<split>.md and .json
"""

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

import cv2
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from otml.dataset import YoloDataset  # noqa: E402
from otml.features import crop  # noqa: E402
from otml.metrics import Tally, match  # noqa: E402
from otml.second_check import SecondCheck  # noqa: E402

TARGET_ACC, TARGET_SEC = 0.85, 3.0


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", required=True)
    p.add_argument("--weights", default=str(ROOT / "models" / "opentracker_yolo.pt"))
    p.add_argument("--classifier", default=str(ROOT / "models" / "second_check.joblib"))
    p.add_argument("--no-second-check", action="store_true")
    p.add_argument("--split", default="val", choices=["val", "test"])
    p.add_argument("--conf", type=float, default=0.25)
    p.add_argument("--device", default=None)
    p.add_argument("--limit", type=int, default=0, help="evaluate only N images")
    args = p.parse_args()

    ds = YoloDataset(args.data)
    model = YOLO(args.weights)
    checker = None
    if not args.no_second_check and Path(args.classifier).exists():
        checker = SecondCheck(args.classifier, device=args.device)

    images = ds.images(args.split)[: args.limit or None]
    if not images:
        raise SystemExit(f"'{args.split}' split'inde görüntü yok.")
    yolo_t, sc_t, times, sources = Tally(), Tally(), [], {}
    model.predict(cv2.imread(str(images[0])), device=args.device, verbose=False)  # warm-up

    for img_path in images:
        img = cv2.imread(str(img_path))
        if img is None:
            continue
        h, w = img.shape[:2]
        gts = [(b.xyxy(w, h), ds.names[b.cls]) for b in ds.boxes(img_path)]
        t0 = time.perf_counter()
        r = model.predict(img, conf=args.conf, device=args.device, verbose=False)[0]
        preds = [(tuple(xy), r.names[int(c)], float(cf)) for xy, c, cf in
                 zip(r.boxes.xyxy.tolist(), r.boxes.cls.tolist(), r.boxes.conf.tolist())]
        final = [p_[1] for p_ in preds]
        if checker:
            for i, (xy, lab, cf) in enumerate(preds):
                d = checker.decide(lab, cf, crop(img, xy))
                final[i] = d.label
                sources[d.source] = sources.get(d.source, 0) + 1
        times.append(time.perf_counter() - t0)

        pairs, missed, fps = match(preds, gts)
        for pi, gi in pairs:
            yolo_t.add(gts[gi][1], preds[pi][1])
            sc_t.add(gts[gi][1], final[pi])
        for gi in missed:
            yolo_t.add(gts[gi][1])
            sc_t.add(gts[gi][1])
        yolo_t.fp += len(fps)
        sc_t.fp += len(fps)

    ms = sorted(t * 1000 for t in times)
    lat = {"mean_ms": round(statistics.mean(ms), 1),
           "p95_ms": round(ms[int(0.95 * (len(ms) - 1))], 1), "max_ms": round(ms[-1], 1)}
    res = {"split": args.split, "images": len(times), "weights": args.weights,
           "yolo_only": yolo_t.summary(),
           "with_second_check": sc_t.summary() if checker else None,
           "second_check_decisions": sources, "latency": lat,
           "per_class": (sc_t if checker else yolo_t).per_class()}
    best = res["with_second_check"] or res["yolo_only"]
    res["criterion_accuracy_pass"] = best["accuracy"] >= TARGET_ACC
    res["criterion_speed_pass"] = lat["max_ms"] / 1000 < TARGET_SEC

    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / f"evaluation_{args.split}.json").write_text(
        json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    md = to_markdown(res)
    (ROOT / "reports" / f"evaluation_{args.split}.md").write_text(md, encoding="utf-8")
    print(md)


def to_markdown(r: dict) -> str:
    def row(name, s):
        return (f"| {name} | {s['accuracy']:.1%} | {s['accuracy_on_detected']:.1%} | "
                f"{s['recall']:.1%} | {s['false_positives']} |")
    L = [f"# OpenTracker – Değerlendirme ({r['split']}, {r['images']} görüntü)", "",
         "| Sistem | Doğruluk (ana) | Tespit edilenlerde doğruluk | Recall | Yanlış pozitif |",
         "|---|---:|---:|---:|---:|", row("Sadece YOLO", r["yolo_only"])]
    if r["with_second_check"]:
        L.append(row("YOLO + sınıflandırıcı", r["with_second_check"]))
    lat = r["latency"]
    L += ["", f"**Süre (kare başına):** ort. {lat['mean_ms']} ms · p95 {lat['p95_ms']} ms · "
              f"maks. {lat['max_ms']} ms", "",
          f"- Kriter 1 – doğruluk ≥ %85: **{'GEÇTİ' if r['criterion_accuracy_pass'] else 'KALDI'}**",
          f"- Kriter 2 – süre < 3 sn: **{'GEÇTİ' if r['criterion_speed_pass'] else 'KALDI'}**"]
    if r["second_check_decisions"]:
        L += ["", "İkinci kontrol kararları: " + ", ".join(
            f"{k}={v}" for k, v in sorted(r["second_check_decisions"].items()))]
    L += ["", "## Sınıf bazında doğruluk", "", "| Sınıf | Nesne | Doğru | Doğruluk |",
          "|---|---:|---:|---:|"]
    for c, v in sorted(r["per_class"].items(), key=lambda kv: kv[1]["accuracy"]):
        L.append(f"| {c} | {v['gt']} | {v['correct']} | {v['accuracy']:.1%} |")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    main()
