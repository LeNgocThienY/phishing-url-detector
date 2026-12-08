"""Compare every model under the three splits.

    python -m phishdet.evaluate      # writes reports/results.json and reports/results.md

The decision threshold is chosen on a domain-grouped validation slice of the
training data (target FPR = 1%), then applied unchanged to the test set.
"""

from __future__ import annotations

import json
import time

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit

from . import config
from .metrics import summarize, threshold_at_fpr
from .models import MODEL_NAMES, build, fit_model

SPLITS = ["random", "domain", "time"]


def fit_with_threshold(name: str, train: pd.DataFrame, seed: int = config.SEED):
    """Fit on 80% of ``train``; pick the threshold on the other 20% (unseen domains)."""
    gss = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=seed)
    fit_idx, val_idx = next(gss.split(train, train.label, groups=train.domain))
    fit_df, val_df = train.iloc[fit_idx], train.iloc[val_idx]
    from .data import platform_weights

    model = fit_model(build(name), fit_df.url.tolist(), fit_df.label.to_numpy(), platform_weights(fit_df))
    val_scores = model.predict_proba(val_df.url.tolist())[:, 1]
    thr = threshold_at_fpr(val_df.label, val_scores, config.TARGET_FPR)
    return model, thr


def run(df: pd.DataFrame, splits=SPLITS, models=MODEL_NAMES):
    from .data import split

    rows = []
    for how in splits:
        tr, te = split(df, how)
        train, test = df.iloc[tr], df.iloc[te]
        for name in models:
            t0 = time.perf_counter()
            model, thr = fit_with_threshold(name, train)
            scores = model.predict_proba(test.url.tolist())[:, 1]
            res = summarize(test.label, scores, thr)
            res.update(split=how, model=name, n_train=len(train), n_test=len(test),
                       seconds=round(time.perf_counter() - t0, 1))
            rows.append(res)
            print(f"{how:7s} {name:18s} pr_auc={res['pr_auc']:.3f} "
                  f"recall@fpr={res['recall']:.3f} fpr={res['fpr']:.3f} acc={res['accuracy']:.3f}")
    return rows


def to_markdown(rows) -> str:
    df = pd.DataFrame(rows)
    out = []
    for how in df.split.unique():
        sub = df[df.split == how][["model", "pr_auc", "roc_auc", "recall", "fpr", "precision", "accuracy"]]
        out.append(f"### split = {how}\n\n" + sub.to_markdown(index=False) + "\n")
    return "\n".join(out)


def main() -> None:
    df = pd.read_parquet(config.DATASET_FILE)
    np.random.seed(config.SEED)
    rows = run(df)
    config.REPORTS.mkdir(exist_ok=True)
    (config.REPORTS / "results.json").write_text(json.dumps(rows, indent=2))
    (config.REPORTS / "results.md").write_text(to_markdown(rows))


if __name__ == "__main__":
    main()
