"""Load a saved model and score URLs, with short human-readable reasons.

    python -m phishdet.predict "http://paypal-login.example-verify.top/account"
"""

from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
import xgboost as xgb

from . import config
from .features import FEATURE_COLUMNS, FEATURE_VERSION, SHORTENERS, canonicalize, features_frame

REASON_TEXT = {
    "having_ip": "host is a raw IP address",
    "is_shortener": "link shortener",
    "tld_length": "top-level domain",
    "digit_count": "digits in the URL",
    "dot_count": "number of dots",
    "at_count": "contains '@'",
    "hyphen_count": "hyphens in the URL",
    "percent_count": "encoded characters",
    "equal_count": "query parameters",
    "redirection": "contains an embedded '//' redirect",
    "path_depth": "path depth",
    "first_dir_length": "first path segment",
    "url_length": "URL length",
    "host_length": "host name length",
    "path_length": "path length",
    "query_length": "query string",
    "subdomain_count": "number of subdomains",
    "host_digit_ratio": "digits in the host name",
    "host_entropy": "random-looking host name",
    "url_entropy": "random-looking URL",
    "has_port": "explicit port number",
    "is_punycode": "punycode (look-alike characters) in host",
    "suspicious_tld": "top-level domain often used for abuse",
    "shared_hosting": "hosted on a free site builder or file-sharing service",
    "sensitive_word_count": "words like login / verify / account",
    "brand_mismatch": "brand name outside the registered domain",
}
# yes/no features: only worth mentioning when present
BINARY = {"having_ip", "is_shortener", "at_count", "redirection", "has_port", "is_punycode",
          "suspicious_tld", "shared_hosting", "sensitive_word_count", "brand_mismatch"}


@dataclass
class Prediction:
    url: str
    label: str  # "phishing" | "legitimate" | "unknown"
    probability: float | None
    threshold: float
    reasons: list[str]


class Predictor:
    def __init__(self, path: Path | str = config.MODELS / "phish_model.joblib"):
        bundle = joblib.load(path)
        if bundle["feature_version"] != FEATURE_VERSION:
            raise RuntimeError(
                f"model built with features v{bundle['feature_version']}, code is v{FEATURE_VERSION}"
            )
        self.model = bundle["model"]
        self.threshold = float(bundle["threshold"])
        self.card = {k: v for k, v in bundle.items() if k != "model"}
        self._booster = self._find_booster(self.model)

    @staticmethod
    def _find_booster(model):
        members = getattr(model, "members_", [model])
        for m in members:
            last = m.steps[-1][1] if hasattr(m, "steps") else m
            if isinstance(last, xgb.XGBClassifier):
                return last.get_booster()
        return None

    def _reasons(self, feats: np.ndarray, k: int = 3) -> list[list[str]]:
        if self._booster is None:
            return [[] for _ in range(len(feats))]
        contrib = self._booster.predict(xgb.DMatrix(feats), pred_contribs=True)[:, :-1]
        out = []
        for row, vals in zip(contrib, feats, strict=True):
            order = [i for i in np.argsort(row)[::-1] if row[i] > 0
                     and not (FEATURE_COLUMNS[i] in BINARY and vals[i] == 0)]
            out.append([REASON_TEXT[FEATURE_COLUMNS[i]] for i in order[:k]])
        return out

    def predict(self, urls: list[str]) -> list[Prediction]:
        results: list[Prediction | None] = [None] * len(urls)
        todo = []
        for i, u in enumerate(urls):
            host = canonicalize(u).split("/", 1)[0].split(":", 1)[0]
            if host in SHORTENERS:
                results[i] = Prediction(u, "unknown", None, self.threshold,
                                        ["link shortener: destination not visible in the URL"])
            else:
                todo.append(i)
        if todo:
            batch = [urls[i] for i in todo]
            scores = self.model.predict_proba(batch)[:, 1]
            reasons = self._reasons(features_frame(batch).to_numpy(dtype=float))
            for i, s, r in zip(todo, scores, reasons, strict=True):
                phish = s >= self.threshold
                results[i] = Prediction(urls[i], "phishing" if phish else "legitimate",
                                        round(float(s), 4), self.threshold, r if phish else [])
        return results


if __name__ == "__main__":
    p = Predictor()
    for r in p.predict(sys.argv[1:]):
        print(r)
