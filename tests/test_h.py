"""Tests on a small synthetic dataset (no YOLO / GPU needed).

Run:  python -m unittest discover -v tests
"""

import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from check_dataset import rebuild, report  # noqa: E402
from otml.dataset import YoloDataset  # noqa: E402
from otml.metrics import Tally, iou, match  # noqa: E402
from otml.second_check import SecondCheck, decide  # noqa: E402
from train_classifier import train  # noqa: E402

NAMES = ['Bitter melon', 'Brinjal', 'Cabbage', 'Calabash', 'Capsicum', 'Cauliflower',
         'Garlic', 'Ginger', 'Green Chili', 'Lady finger', 'Onion', 'Potato',
         'Sponge Gourd', 'Tomato', 'apple', 'banana', 'cucumber', 'dragon fruit',
         'guava', 'orange', 'oren', 'pear', 'pineapple', 'sugar apple']
COLORS = {"apple": (30, 30, 200), "banana": (40, 220, 230), "orange": (20, 140, 250),
          "oren": (20, 140, 250), "cucumber": (40, 160, 40), "pear": (90, 200, 160)}


def make_dataset(root: Path, n_train=25, n_val=8):
    rnd = np.random.RandomState(0)
    for split, n in (("train", n_train), ("valid", n_val)):
        (root / split / "images").mkdir(parents=True)
        (root / split / "labels").mkdir(parents=True)
        for cname, color in COLORS.items():
            cid = NAMES.index(cname)
            for i in range(n):
                img = rnd.randint(0, 60, (160, 160, 3)).astype(np.uint8)
                cx, cy = rnd.randint(50, 110, 2)
                ax, ay = rnd.randint(20, 35, 2)
                jitter = rnd.randint(-15, 15, 3)
                col = tuple(int(np.clip(c + j, 0, 255)) for c, j in zip(color, jitter))
                cv2.ellipse(img, (int(cx), int(cy)), (int(ax), int(ay)), 0, 0, 360, col, -1)
                stem = f"{cname.replace(' ', '_')}_{i}"
                cv2.imwrite(str(root / split / "images" / f"{stem}.jpg"), img)
                (root / split / "labels" / f"{stem}.txt").write_text(
                    f"{cid} {cx/160:.4f} {cy/160:.4f} {2*ax/160:.4f} {2*ay/160:.4f}\n")
    (root / "data.yaml").write_text(yaml.safe_dump(
        {"train": "../train/images", "val": "../valid/images", "names": NAMES}))
    return root / "data.yaml"


class DatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.yaml = make_dataset(Path(cls.tmp.name) / "raw")
        cls.ds = YoloDataset(cls.yaml)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_roboflow_relative_paths_resolved(self):
        self.assertEqual(len(self.ds.images("train")), 25 * len(COLORS))
        self.assertEqual(len(self.ds.images("val")), 8 * len(COLORS))

    def test_report_lists_classes(self):
        text = report(self.ds)
        self.assertIn("oren", text)
        self.assertIn("Sınıf sayısı: 24", text)

    def test_merge_oren_into_orange_and_make_test(self):
        out = Path(self.tmp.name) / "clean"
        new = YoloDataset(rebuild(self.ds, out, {"oren": "orange"}, make_test=0.1))
        self.assertEqual(len(new.names), 23)
        self.assertNotIn("oren", new.names)
        self.assertEqual(new.names.index("orange"), 19)
        self.assertEqual(new.names.index("pear"), 20)
        ids = {new.names[b.cls] for img in new.images("train") for b in new.boxes(img)}
        self.assertNotIn("oren", ids)
        oren_imgs = [p for p in new.images("train") + new.images("test")
                     if p.name.startswith("oren_")]
        self.assertTrue(all(new.names[new.boxes(p)[0].cls] == "orange" for p in oren_imgs))
        self.assertGreater(len(new.images("test")), 0)
        self.assertEqual(len(new.images("train")) + len(new.images("test")),
                         25 * len(COLORS))

    def test_color_classifier_trains_and_second_check_loads(self):
        models, reports = Path(self.tmp.name) / "models", Path(self.tmp.name) / "reports"
        merged = YoloDataset(rebuild(self.ds, Path(self.tmp.name) / "m2",
                                     {"oren": "orange"}, 0))
        acc, _ = train(merged, "color", 100, models, reports)
        self.assertGreater(acc, 0.85)
        sc = SecondCheck(str(models / "second_check.joblib"))
        img = cv2.imread(str(merged.images("val")[0]))
        label, prob = sc.classify(img[40:120, 40:120])
        self.assertIn(label, merged.names)
        self.assertTrue((reports / "classifier_confusion.csv").exists())


class DecisionTests(unittest.TestCase):
    def test_confident_yolo_kept(self):
        self.assertEqual(decide("apple", 0.9, ("pear", 0.99)).source, "yolo")

    def test_classifier_confirms(self):
        d = decide("apple", 0.5, ("apple", 0.7))
        self.assertEqual((d.label, d.source, d.confidence), ("apple", "confirmed", 0.7))

    def test_classifier_overrides(self):
        d = decide("orange", 0.4, ("Tomato", 0.9))
        self.assertEqual((d.label, d.source), ("Tomato", "classifier"))

    def test_uncertain(self):
        d = decide("orange", 0.4, ("Tomato", 0.5))
        self.assertEqual((d.label, d.source), ("orange", "uncertain"))


class MetricTests(unittest.TestCase):
    def test_iou(self):
        self.assertAlmostEqual(iou((0, 0, 10, 10), (5, 0, 15, 10)), 1 / 3)
        self.assertEqual(iou((0, 0, 1, 1), (2, 2, 3, 3)), 0)

    def test_match_and_tally(self):
        gts = [((0, 0, 10, 10), "apple"), ((20, 20, 30, 30), "pear"),
               ((50, 50, 60, 60), "banana")]
        preds = [((1, 1, 10, 10), "apple", 0.9), ((20, 20, 29, 30), "apple", 0.8),
                 ((80, 80, 90, 90), "apple", 0.7)]
        pairs, missed, fp = match(preds, gts)
        self.assertEqual((pairs, missed, fp), ([(0, 0), (1, 1)], [2], [2]))
        t = Tally()
        for pi, gi in pairs:
            t.add(gts[gi][1], preds[pi][1])
        for gi in missed:
            t.add(gts[gi][1])
        t.fp += len(fp)
        s = t.summary()
        self.assertAlmostEqual(s["accuracy"], 1 / 3)
        self.assertAlmostEqual(s["accuracy_on_detected"], 1 / 2)
        self.assertAlmostEqual(s["recall"], 2 / 3)


if __name__ == "__main__":
    unittest.main()
