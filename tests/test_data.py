import numpy as np
import pandas as pd

from phishdet.data import clean, shortcut_accuracy, split


def _raw():
    phish = [f"http://login-{i}.secure-update{i}.top/verify" for i in range(60)]
    phish += ["https://bit.ly/abc", "https://www.shared.com/x"]
    legit = [f"https://www.site{i % 20}.com/page/{i}" for i in range(80)] + ["https://www.shared.com/x"]
    df = pd.DataFrame({"url": phish + legit, "label": [1] * len(phish) + [0] * len(legit)})
    df["source"] = "t"
    df["submission_time"] = pd.NaT
    df.loc[df.label == 1, "submission_time"] = pd.date_range("2025-01-01", periods=len(phish), freq="D")
    return df


def test_clean_drops_shorteners_and_conflicts():
    df, report = clean(_raw(), legit_sample=1000)
    assert not df.canon.str.startswith("bit.ly").any()
    assert report["conflicting_urls_dropped"] == 1
    assert not df.canon.duplicated().any()


def test_shortcut_rule_is_neutralised_by_canonical_form():
    df, report = clean(_raw(), legit_sample=1000)
    assert report["shortcut_rule_accuracy_raw"] > 0.95
    assert report["shortcut_rule_accuracy_canonical"] < 0.7


def test_domain_split_has_no_overlap():
    df, _ = clean(_raw(), legit_sample=1000)
    tr, te = split(df, "domain")
    assert not set(df.domain.iloc[tr]) & set(df.domain.iloc[te])


def test_time_split_puts_newest_phishing_in_test():
    df, _ = clean(_raw(), legit_sample=1000)
    tr, te = split(df, "time")
    t = df.submission_time
    ph = df.label == 1
    assert t[ph].iloc[np.isin(np.where(ph)[0], te)].min() >= t[ph].iloc[np.isin(np.where(ph)[0], tr)].max()
    assert not set(df.domain.iloc[tr]) & set(df.domain.iloc[te])


def test_shortcut_accuracy():
    s = pd.Series(["https://www.a.com", "http://b.com"])
    assert shortcut_accuracy(s, pd.Series([0, 1])) == 1.0
