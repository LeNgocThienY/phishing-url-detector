from __future__ import annotations

import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve


def threshold_at_fpr(y_true, scores, target_fpr: float) -> float:
    """Lowest threshold whose false-positive rate stays at or below ``target_fpr``."""
    fpr, _, thr = roc_curve(y_true, scores)
    ok = np.where(fpr <= target_fpr)[0]
    return float(thr[ok[-1]])


def summarize(y_true, scores, threshold: float) -> dict[str, float]:
    y_true = np.asarray(y_true)
    pred = (np.asarray(scores) >= threshold).astype(int)
    tp = int(((pred == 1) & (y_true == 1)).sum())
    fp = int(((pred == 1) & (y_true == 0)).sum())
    fn = int(((pred == 0) & (y_true == 1)).sum())
    tn = int(((pred == 0) & (y_true == 0)).sum())
    return {
        "roc_auc": round(float(roc_auc_score(y_true, scores)), 4),
        "pr_auc": round(float(average_precision_score(y_true, scores)), 4),
        "recall": round(tp / max(tp + fn, 1), 4),
        "fpr": round(fp / max(fp + tn, 1), 4),
        "precision": round(tp / max(tp + fp, 1), 4),
        "accuracy": round((tp + tn) / len(y_true), 4),
        "threshold": round(float(threshold), 6),
    }
