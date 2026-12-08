"""Candidate models. Every model maps a list of raw URLs to a phishing score in [0, 1]."""

from __future__ import annotations

import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FunctionTransformer, make_pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import Booster, XGBClassifier

from .config import SEED
from .features import FEATURE_COLUMNS, canonicalize, features_frame

ORIGINAL_12 = FEATURE_COLUMNS[:12]  # the feature set of the first version of the project


class ShortcutRule(BaseEstimator, ClassifierMixin):
    """'Phishing unless the raw URL starts with https://www.' -- a leakage probe, not a model."""

    def fit(self, urls, y, sample_weight=None):
        self.classes_ = np.array([0, 1])
        return self

    def predict_proba(self, urls):
        p = np.array([0.0 if u.lower().startswith("https://www.") else 1.0 for u in urls])
        return np.column_stack([1 - p, p])


def _feats(urls):
    return features_frame(urls).to_numpy(dtype=float)


def _feats_original(urls):
    return features_frame(urls)[ORIGINAL_12].to_numpy(dtype=float)


class PortableXGBClassifier(XGBClassifier):
    """XGBClassifier that pickles its booster as JSON.

    The default pickle stores XGBoost's internal binary buffer, which can fail to load on another
    platform or XGBoost build ("input stream corrupted"). JSON is the documented portable format.
    """

    def __getstate__(self):
        state = self.__dict__.copy()
        booster = state.pop("_Booster", None)
        if booster is not None:
            state["_booster_json"] = bytes(booster.save_raw("json"))
        return state

    def __setstate__(self, state):
        raw = state.pop("_booster_json", None)
        self.__dict__.update(state)
        if raw is not None:
            booster = Booster()
            booster.load_model(bytearray(raw))
            self._Booster = booster


def _xgb():
    return PortableXGBClassifier(
        n_estimators=400, max_depth=6, learning_rate=0.1, subsample=0.9,
        colsample_bytree=0.8, eval_metric="logloss", n_jobs=4, random_state=SEED,
    )


class AverageEnsemble(BaseEstimator, ClassifierMixin):
    """Mean of the TF-IDF and XGBoost scores."""

    def fit(self, urls, y, sample_weight=None):
        self.members_ = [fit_model(build(n), urls, y, sample_weight)
                         for n in ("tfidf_char_logreg", "xgb_features")]
        self.classes_ = np.array([0, 1])
        return self

    def predict_proba(self, urls):
        p = np.mean([m.predict_proba(urls)[:, 1] for m in self.members_], axis=0)
        return np.column_stack([1 - p, p])


def _canon(urls):
    return [canonicalize(u) for u in urls]


def build(name: str):
    if name == "shortcut_rule":
        return ShortcutRule()
    if name == "logreg_features":
        return make_pipeline(
            FunctionTransformer(_feats),
            StandardScaler(),
            LogisticRegression(max_iter=2000, C=1.0),
        )
    if name == "tfidf_char_logreg":
        return make_pipeline(
            FunctionTransformer(_canon),
            TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=3,
                            max_features=300_000, sublinear_tf=True),
            LogisticRegression(max_iter=2000, C=4.0, solver="liblinear"),
        )
    if name == "xgb_original12":
        return make_pipeline(FunctionTransformer(_feats_original), _xgb())
    if name == "xgb_features":
        return make_pipeline(FunctionTransformer(_feats), _xgb())
    if name == "ensemble":
        return AverageEnsemble()
    raise ValueError(f"unknown model: {name}")


def fit_model(model, urls, y, sample_weight=None):
    """Fit any model from ``build`` with optional per-row weights."""
    if sample_weight is None:
        return model.fit(urls, y)
    if hasattr(model, "steps"):
        return model.fit(urls, y, **{f"{model.steps[-1][0]}__sample_weight": sample_weight})
    return model.fit(urls, y, sample_weight=sample_weight)


MODEL_NAMES = [
    "shortcut_rule", "logreg_features", "xgb_original12", "xgb_features",
    "tfidf_char_logreg", "ensemble",
]
