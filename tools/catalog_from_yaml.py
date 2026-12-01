"""Create data/catalog.csv from the class names of a YOLO dataset.

    python tools/catalog_from_yaml.py path/to/data.yaml

The class order in data.yaml becomes model_class_id. Fill in name_tr,
category and price_tl afterwards, then run:
    python -m opentracker load-catalog data/catalog.csv
"""

import argparse
import csv
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def main():
    p = argparse.ArgumentParser()
    p.add_argument("yaml")
    p.add_argument("--out", default=str(ROOT / "data" / "catalog.csv"))
    args = p.parse_args()

    names = yaml.safe_load(Path(args.yaml).read_text(encoding="utf-8"))["names"]
    if isinstance(names, dict):
        names = [names[k] for k in sorted(names, key=int)]

    out = Path(args.out)
    if out.exists():
        out.rename(out.with_suffix(".csv.bak"))
        print(f"Eski katalog yedeklendi: {out.with_suffix('.csv.bak')}")
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "key", "name_tr", "category", "unit", "price_tl"])
        for i, n in enumerate(names):
            w.writerow([i, n, n, "", "adet", "0.00"])
    print(f"{len(names)} sınıf yazıldı → {out}. name_tr, category ve price_tl'yi doldurun.")


if __name__ == "__main__":
    main()
