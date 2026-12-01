"""Check a YOLO dataset and optionally merge duplicate classes.

    python tools/check_dataset.py path/to/data.yaml
    python tools/check_dataset.py path/to/data.yaml --merge oren:orange --out datasets/opentracker

Report: images, boxes per class and split, images without labels, empty
label files, unknown class ids. With --merge a cleaned copy is written to
--out (images are hard-linked when possible, otherwise copied) with a new
data.yaml; class ids are renumbered so there are no gaps.
With --make-test 0.1 a test split is carved from train if the dataset has none.
"""

import argparse
import os
import random
import shutil
import sys
from collections import Counter
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from otml.dataset import SPLITS, YoloDataset  # noqa: E402

SPLIT_DIR = {"train": "train", "val": "valid", "test": "test"}


def report(ds: YoloDataset) -> str:
    lines = [f"Dataset: {ds.yaml_path}", f"Sınıf sayısı: {len(ds.names)}", ""]
    per_split = {}
    for split in SPLITS:
        imgs = ds.images(split)
        boxes, no_label, empty, bad = Counter(), 0, 0, 0
        for img in imgs:
            lp = ds.label_path(img)
            if not lp.exists():
                no_label += 1
                continue
            b = ds.read_labels(lp)
            if not b:
                empty += 1
            for x in b:
                if 0 <= x.cls < len(ds.names):
                    boxes[x.cls] += 1
                else:
                    bad += 1
        per_split[split] = boxes
        lines.append(f"{split:<5}: {len(imgs):>6} görüntü, {sum(boxes.values()):>6} kutu, "
                     f"etiketsiz {no_label}, boş etiket {empty}, geçersiz sınıf id {bad}"
                     + ("" if imgs else "   (split YOK)"))
    lines += ["", f"{'id':>3}  {'sınıf':<16}{'train':>7}{'val':>7}{'test':>7}"]
    for i, n in enumerate(ds.names):
        c = [per_split[s][i] for s in SPLITS]
        flag = "  ← az örnek" if c[0] < 100 else ""
        lines.append(f"{i:>3}  {n:<16}{c[0]:>7}{c[1]:>7}{c[2]:>7}{flag}")
    return "\n".join(lines)


def link_or_copy(src: Path, dst: Path):
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def rebuild(ds: YoloDataset, out: Path, merges: dict[str, str], make_test: float):
    for src, dst in merges.items():
        for n in (src, dst):
            if n not in ds.names:
                raise SystemExit(f"'{n}' sınıf listesinde yok.")
    new_names = [n for n in ds.names if n not in merges]
    old_to_new = {i: new_names.index(merges.get(n, n)) for i, n in enumerate(ds.names)}

    split_images = {s: ds.images(s) for s in SPLITS}
    if make_test and not split_images["test"]:
        rnd = random.Random(0)
        train = split_images["train"][:]
        rnd.shuffle(train)
        k = int(len(train) * make_test)
        split_images["test"], split_images["train"] = sorted(train[:k]), sorted(train[k:])

    for split, imgs in split_images.items():
        for img in imgs:
            name = img.name
            link_or_copy(img, out / SPLIT_DIR[split] / "images" / name)
            lines = [f"{old_to_new[b.cls]} {b.xc:.6f} {b.yc:.6f} {b.w:.6f} {b.h:.6f}"
                     for b in ds.boxes(img) if 0 <= b.cls < len(ds.names)]
            lp = out / SPLIT_DIR[split] / "labels" / Path(name).with_suffix(".txt")
            lp.parent.mkdir(parents=True, exist_ok=True)
            lp.write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")

    cfg = {"path": str(out.resolve()), "train": "train/images", "val": "valid/images",
           "names": new_names}
    if split_images["test"]:
        cfg["test"] = "test/images"
    (out / "data.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False),
                                   encoding="utf-8")
    return out / "data.yaml"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("yaml")
    p.add_argument("--merge", nargs="*", default=[], help="src:dst, e.g. oren:orange")
    p.add_argument("--make-test", type=float, default=0.0)
    p.add_argument("--out", help="output folder for the cleaned copy")
    args = p.parse_args()

    ds = YoloDataset(args.yaml)
    print(report(ds))
    if args.merge or args.make_test:
        if not args.out:
            raise SystemExit("--merge / --make-test için --out gerekli.")
        merges = dict(m.split(":", 1) for m in args.merge)
        new_yaml = rebuild(ds, Path(args.out), merges, args.make_test)
        print(f"\nTemizlenmiş kopya yazıldı: {new_yaml}\n")
        print(report(YoloDataset(new_yaml)))


if __name__ == "__main__":
    main()
