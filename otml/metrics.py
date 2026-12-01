"""Box matching and classification metrics for the evaluation."""

from __future__ import annotations


def iou(a, b) -> float:
    ix1, iy1 = max(a[0], b[0]), max(a[1], b[1])
    ix2, iy2 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def match(preds, gts, thr: float = 0.5):
    """Greedy, class-agnostic matching.
    preds: [(xyxy, label, conf)], gts: [(xyxy, label)]
    Returns (pairs [(pred_idx, gt_idx)], unmatched_gt_idx, unmatched_pred_idx)."""
    order = sorted(range(len(preds)), key=lambda i: -preds[i][2])
    free, pairs, fp = set(range(len(gts))), [], []
    for pi in order:
        best, best_iou = None, thr
        for gi in free:
            v = iou(preds[pi][0], gts[gi][0])
            if v >= best_iou:
                best, best_iou = gi, v
        if best is None:
            fp.append(pi)
        else:
            free.discard(best)
            pairs.append((pi, best))
    return pairs, sorted(free), sorted(fp)


class Tally:
    """Counts per class: ground-truth objects, detected, correctly classified."""

    def __init__(self):
        self.gt, self.det, self.ok, self.fp = {}, {}, {}, 0

    def add(self, gt_label, pred_label=None):
        self.gt[gt_label] = self.gt.get(gt_label, 0) + 1
        if pred_label is not None:
            self.det[gt_label] = self.det.get(gt_label, 0) + 1
            if pred_label == gt_label:
                self.ok[gt_label] = self.ok.get(gt_label, 0) + 1

    def summary(self) -> dict:
        gt, det, ok = (sum(d.values()) for d in (self.gt, self.det, self.ok))
        return {"gt_objects": gt, "detected": det, "correct": ok, "false_positives": self.fp,
                "accuracy": ok / gt if gt else 0.0,              # main metric (strict)
                "accuracy_on_detected": ok / det if det else 0.0,
                "recall": det / gt if gt else 0.0}

    def per_class(self) -> dict:
        return {c: {"gt": n, "correct": self.ok.get(c, 0),
                    "accuracy": self.ok.get(c, 0) / n} for c, n in sorted(self.gt.items())}
