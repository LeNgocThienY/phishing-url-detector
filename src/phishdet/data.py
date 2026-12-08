"""Build the cleaned URL dataset and the three evaluation splits.

    python -m phishdet.data          # writes data/processed/urls.parquet + reports/data_report.json
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
from sklearn.model_selection import GroupShuffleSplit, train_test_split

from . import config
from .features import SHORTENERS, canonicalize, hosting_platform, registered_domain


def load_raw() -> pd.DataFrame:
    phish = pd.read_csv(config.PHISH_FILE, usecols=["url", "submission_time"])
    phish["label"] = 1
    phish["source"] = "phishtank"
    # public benign URL list + (when built) Tranco / Common Crawl URLs, which add current sites
    # and pages on hosting platforms
    old = pd.read_csv(config.LEGIT_FILE, usecols=["url"]).assign(source="legit_list")
    parts = [old]
    if config.LEGIT_CC_FILE.exists():
        parts.append(pd.read_csv(config.LEGIT_CC_FILE, usecols=["source", "url"]))
    legit = pd.concat(parts, ignore_index=True)
    legit["label"] = 0
    legit["submission_time"] = pd.NA
    return pd.concat([phish, legit], ignore_index=True)


def prefix_rule_accuracy(urls: pd.Series, labels: pd.Series) -> float:
    """Format check: accuracy of 'phishing unless the URL starts with https://www.'.

    URL lists from different sources are formatted differently; on canonical URLs this rule
    should do no better than always answering the majority class.
    """
    pred = (~urls.str.lower().str.startswith("https://www.")).astype(int)
    return float((pred == labels).mean())


def clean(raw: pd.DataFrame, legit_sample: int = config.LEGIT_SAMPLE, seed: int = config.SEED):
    report: dict[str, object] = {"raw_rows": raw.label.value_counts().to_dict()}
    df = raw.dropna(subset=["url"]).copy()
    df["url"] = df.url.astype(str).str.strip()
    df = df[df.url.str.len().between(4, 2048)]
    df["canon"] = df.url.map(canonicalize)
    df = df[df.canon.str.contains(r"^[^/]+\.[^/]+", regex=True)]  # host must have a dot

    # Shortener / QR-redirect links only occur in the phishing feed, so the model would learn
    # "shortener = phishing". Their destination is not visible in the URL: drop them here and let
    # the API answer "unknown" for them instead.
    host = df.canon.str.split("/", n=1).str[0].str.split(":", n=1).str[0]
    is_short = host.isin(SHORTENERS)
    report["shortener_urls_dropped"] = df[is_short].label.value_counts().to_dict()
    df = df[~is_short]

    # same canonical URL under both labels -> ambiguous, drop everywhere
    both = df.groupby("canon").label.nunique()
    conflict = set(both[both > 1].index)
    report["conflicting_urls_dropped"] = len(conflict)
    df = df[~df.canon.isin(conflict)].drop_duplicates("canon")

    phish = df[df.label == 1]
    legit = df[df.label == 0]
    # keep every Common Crawl URL (scarce, current); fill up with the public list
    fresh = legit[legit.source != "legit_list"]
    rest = legit[legit.source == "legit_list"]
    rest = rest.sample(n=max(0, min(legit_sample - len(fresh), len(rest))), random_state=seed)
    legit = pd.concat([fresh, rest])
    df = pd.concat([phish, legit], ignore_index=True)

    df["domain"] = df.url.map(registered_domain)
    df["platform"] = df.url.map(hosting_platform)
    df["submission_time"] = pd.to_datetime(df.submission_time, utc=True, errors="coerce")
    report["clean_rows"] = df.label.value_counts().to_dict()
    report["prefix_rule_accuracy_raw"] = round(prefix_rule_accuracy(df.url, df.label), 4)
    report["prefix_rule_accuracy_canonical"] = round(
        prefix_rule_accuracy("https://www." + df.canon, df.label), 4
    )
    report["unique_domains"] = int(df.domain.nunique())
    plat = df[df.platform.notna()].groupby(["platform", "label"]).size().unstack(fill_value=0)
    report["platform_rows"] = {k: [int(v.get(0, 0)), int(v.get(1, 0))] for k, v in plat.iterrows()}
    return df[["url", "canon", "domain", "platform", "label", "source", "submission_time"]], report


MAX_PLATFORM_WEIGHT = 20.0


def platform_weights(df: pd.DataFrame) -> np.ndarray:
    """Up-weight legitimate pages on each hosting platform to match its phishing count.

    Phishing feeds are full of web.app / weebly.com / pages.dev pages while legitimate samples on
    those platforms are scarce, so an unweighted model learns "platform = phishing". Balancing the
    weight per platform (capped) makes it look at the rest of the URL instead.
    """
    w = np.ones(len(df))
    if "platform" not in df:
        return w
    plat = df.platform.to_numpy()
    label = df.label.to_numpy()
    for p in pd.unique(plat[pd.notna(plat)]):
        on = plat == p
        n1, n0 = int((on & (label == 1)).sum()), int((on & (label == 0)).sum())
        if n0:
            w[on & (label == 0)] = min(MAX_PLATFORM_WEIGHT, max(1.0, n1 / n0))
    return w


def split(df: pd.DataFrame, how: str, seed: int = config.SEED, test_size: float = config.TEST_SIZE):
    """Return (train_idx, test_idx) as numpy arrays of positional indices.

    random  -- rows shuffled; the same domain can sit on both sides
    domain  -- no registered domain appears in both train and test
    time    -- phishing split by submission time (newest 30% in test); legit by domain
    """
    idx = np.arange(len(df))
    if how == "random":
        return train_test_split(idx, test_size=test_size, random_state=seed, stratify=df.label)
    if how == "domain":
        gss = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
        return next(gss.split(idx, df.label, groups=df.domain))
    if how == "time":
        is_phish = df.label.to_numpy() == 1
        p_idx = idx[is_phish]
        order = np.argsort(df.submission_time.iloc[p_idx].dt.tz_localize(None).to_numpy())
        cut = int(len(p_idx) * (1 - test_size))
        p_train, p_test = p_idx[order[:cut]], p_idx[order[cut:]]
        l_idx = idx[~is_phish]
        gss = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=seed)
        lt, le = next(gss.split(l_idx, groups=df.domain.to_numpy()[~is_phish]))
        train = np.concatenate([p_train, l_idx[lt]])
        test = np.concatenate([p_test, l_idx[le]])
        # keep the time split honest on the domain axis too
        test_domains = set(df.domain.to_numpy()[test])
        train = train[~np.isin(df.domain.to_numpy()[train], list(test_domains))]
        return train, test
    raise ValueError(f"unknown split: {how}")


def main() -> None:
    config.DATA_PROCESSED.mkdir(parents=True, exist_ok=True)
    config.REPORTS.mkdir(parents=True, exist_ok=True)
    df, report = clean(load_raw())
    df.to_parquet(config.DATASET_FILE, index=False)
    (config.REPORTS / "data_report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
