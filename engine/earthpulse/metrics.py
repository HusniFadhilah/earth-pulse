"""Segmentation / classification metrics computed from a confusion matrix."""
from __future__ import annotations

import numpy as np


def confusion(y_true, y_pred, classes) -> np.ndarray:
    """Rows are reference classes, columns are predicted classes."""
    classes = np.asarray(classes)
    k = len(classes)
    t = np.searchsorted(classes, y_true)
    p = np.searchsorted(classes, y_pred)
    return np.bincount(t * k + p, minlength=k * k).reshape(k, k)


def classification_report(y_true, y_pred, classes) -> dict:
    cm = confusion(y_true, y_pred, classes)
    tp = np.diag(cm).astype(float)
    fp = cm.sum(0) - tp
    fn = cm.sum(1) - tp

    def div(a, b):
        return np.divide(a, b, out=np.zeros_like(a, dtype=float), where=b > 0)

    precision, recall = div(tp, tp + fp), div(tp, tp + fn)
    iou = div(tp, tp + fp + fn)
    dice = div(2 * tp, 2 * tp + fp + fn)
    support = cm.sum(1)
    seen = support > 0
    per_class = {
        int(c): dict(precision_users=round(float(precision[i]), 4), recall_producers=round(float(recall[i]), 4),
                     f1_dice=round(float(dice[i]), 4), iou=round(float(iou[i]), 4), support=int(support[i]))
        for i, c in enumerate(classes)}
    return dict(
        overall_accuracy=round(float(tp.sum() / max(cm.sum(), 1)), 4),
        balanced_accuracy=round(float(recall[seen].mean()), 4),
        mean_iou=round(float(iou[seen].mean()), 4),
        macro_f1=round(float(dice[seen].mean()), 4),
        per_class=per_class, confusion_matrix=cm.tolist(), classes=[int(c) for c in classes])


def expected_calibration_error(conf, correct, bins: int = 15) -> float:
    edges = np.linspace(0, 1, bins + 1)
    ece = 0.0
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            ece += m.mean() * abs(float(correct[m].mean()) - float(conf[m].mean()))
    return float(ece)
