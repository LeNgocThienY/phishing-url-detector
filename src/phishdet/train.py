"""Train the serving model on all data and save it with its decision threshold.

    python -m phishdet.train [--model ensemble]   # writes models/phish_model.joblib + models/model_card.json
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone

import joblib
import pandas as pd

from . import config
from .evaluate import fit_with_threshold
from .features import FEATURE_VERSION

MODEL_FILE = config.MODELS / "phish_model.joblib"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="ensemble")
    args = ap.parse_args()

    df = pd.read_parquet(config.DATASET_FILE)
    model, threshold = fit_with_threshold(args.model, df)
    card = {
        "model_name": args.model,
        "threshold": threshold,
        "target_fpr": config.TARGET_FPR,
        "feature_version": FEATURE_VERSION,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "train_rows": df.label.value_counts().to_dict(),
        "legit_sources": df[df.label == 0].source.value_counts().to_dict(),
    }
    config.MODELS.mkdir(exist_ok=True)
    joblib.dump({"model": model, **card}, MODEL_FILE, compress=3)
    (config.MODELS / "model_card.json").write_text(json.dumps(card, indent=2))
    print(json.dumps(card, indent=2))


if __name__ == "__main__":
    main()
