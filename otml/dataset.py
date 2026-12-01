"""Reading a YOLO dataset described by data.yaml (Roboflow / Ultralytics layout).

    <root>/train/images/x.jpg   <root>/train/labels/x.txt
    label line: class_id x_center y_center width height   (normalised 0..1)
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
SPLITS = ("train", "val", "test")


@dataclass
class Box:
    cls: int
    xc: float
    yc: float
    w: float
    h: float

    def xyxy(self, width: int, height: int):
        return ((self.xc - self.w / 2) * width, (self.yc - self.h / 2) * height,
                (self.xc + self.w / 2) * width, (self.yc + self.h / 2) * height)


class YoloDataset:
    def __init__(self, yaml_path: str | Path):
        self.yaml_path = Path(yaml_path).resolve()
        self.cfg = yaml.safe_load(self.yaml_path.read_text(encoding="utf-8"))
        names = self.cfg["names"]
        if isinstance(names, dict):
            names = [names[k] for k in sorted(names, key=int)]
        self.names: list[str] = list(names)
        base = self.cfg.get("path")
        self.base = (self.yaml_path.parent / base).resolve() if base else self.yaml_path.parent

    def image_dir(self, split: str) -> Path | None:
        rel = self.cfg.get(split)
        if not rel:
            return None
        for cand in (self.base / rel, self.base / str(rel).replace("../", "", 1),
                     self.yaml_path.parent / str(rel).lstrip("./").replace("../", "", 1)):
            if cand.resolve().is_dir():
                return cand.resolve()
        return None

    def images(self, split: str) -> list[Path]:
        d = self.image_dir(split)
        if d is None:
            return []
        return sorted(p for p in d.rglob("*") if p.suffix.lower() in IMG_EXT)

    @staticmethod
    def label_path(image: Path) -> Path:
        parts = list(image.parts)
        idx = len(parts) - 1 - parts[::-1].index("images")
        parts[idx] = "labels"
        return Path(*parts).with_suffix(".txt")

    @staticmethod
    def read_labels(label_file: Path) -> list[Box]:
        if not label_file.exists():
            return []
        boxes = []
        for line in label_file.read_text(encoding="utf-8").splitlines():
            v = line.split()
            if len(v) >= 5:
                boxes.append(Box(int(float(v[0])), *map(float, v[1:5])))
        return boxes

    def boxes(self, image: Path) -> list[Box]:
        return self.read_labels(self.label_path(image))
