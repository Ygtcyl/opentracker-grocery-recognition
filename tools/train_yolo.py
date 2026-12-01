"""Fine-tune YOLO26 on the OpenTracker dataset.

    python tools/train_yolo.py --data datasets/opentracker/data.yaml
    python tools/train_yolo.py --data ... --model yolo26s.pt --epochs 150 --device 0

Starts from COCO pre-trained weights, stops early when validation mAP does not
improve for --patience epochs (risk R1/R5 mitigation). The best weights are
copied to models/opentracker_yolo.pt and metrics to reports/yolo_metrics.json.
Ultralytics also saves curves and a confusion matrix in runs/.
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

from ultralytics import YOLO

ROOT = Path(__file__).resolve().parent.parent


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", required=True)
    p.add_argument("--model", default="yolo26n.pt")
    p.add_argument("--epochs", type=int, default=100)
    p.add_argument("--patience", type=int, default=20)
    p.add_argument("--imgsz", type=int, default=640)
    p.add_argument("--batch", type=int, default=16)
    p.add_argument("--device", default=None, help="0 for GPU, cpu, or empty = auto")
    p.add_argument("--name", default="opentracker")
    args = p.parse_args()

    model = YOLO(args.model)
    model.train(data=args.data, epochs=args.epochs, patience=args.patience,
                imgsz=args.imgsz, batch=args.batch, device=args.device,
                project=str(ROOT / "runs"), name=args.name, seed=0, plots=True)

    best = Path(model.trainer.save_dir) / "weights" / "best.pt"
    (ROOT / "models").mkdir(exist_ok=True)
    target = ROOT / "models" / "opentracker_yolo.pt"
    shutil.copy2(best, target)

    m = YOLO(str(target)).val(data=args.data, split="val", device=args.device,
                              plots=True, project=str(ROOT / "runs"), name=args.name + "_val")
    metrics = {"model": args.model, "epochs_requested": args.epochs,
               "mAP50": round(float(m.box.map50), 4),
               "mAP50_95": round(float(m.box.map), 4),
               "precision": round(float(m.box.mp), 4),
               "recall": round(float(m.box.mr), 4),
               "weights": str(target), "run_dir": str(model.trainer.save_dir)}
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "yolo_metrics.json").write_text(json.dumps(metrics, indent=2),
                                                        encoding="utf-8")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    sys.exit(main())
