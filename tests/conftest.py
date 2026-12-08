import joblib
import pytest

from phishdet.evaluate import fit_with_threshold
from phishdet.features import FEATURE_VERSION

LEGIT = [
    "https://www.wikipedia.org/wiki/Python_(programming_language)",
    "https://www.nytimes.com/2024/05/01/world/asia/vietnam.html",
    "https://www.github.com/pallets/flask/issues",
    "https://www.bbc.co.uk/news/technology",
    "https://www.python.org/downloads/release/python-3120/",
    "https://www.imdb.com/title/tt0111161/",
    "https://www.stackoverflow.com/questions/11227809",
    "https://www.example.edu/departments/physics/people",
]
PHISH = [
    "http://paypal-login.secure-verify.top/account/update",
    "https://appleid-unlock.web.app/signin",
    "http://192.168.10.5/banking/login.php?session=8812",
    "https://docs.google.com/forms/d/e/1FAIpQLSfVerify/viewform",
    "http://allegrolokalnie.pl-oferta-38752659027.icu/",
    "https://netflix-billing-update.xyz/confirm?id=7781",
    "https://metamask-wallet-recover.pages.dev/",
    "http://secure-chase.account-verify.live/login",
]


@pytest.fixture(scope="session")
def tiny_dataset():
    import pandas as pd

    from phishdet.features import registered_domain

    urls = (LEGIT + PHISH) * 6
    labels = [0] * len(LEGIT) * 1 + [1] * len(PHISH)
    labels = labels * 6
    df = pd.DataFrame({"url": urls, "label": labels})
    # unique fake domains so the grouped validation split has both classes
    df["domain"] = [f"{registered_domain(u)}#{i}" for i, u in enumerate(df.url)]
    df["source"] = "fixture"
    return df


@pytest.fixture(scope="session")
def model_path(tmp_path_factory, tiny_dataset):
    model, thr = fit_with_threshold("xgb_features", tiny_dataset)
    path = tmp_path_factory.mktemp("models") / "phish_model.joblib"
    joblib.dump({"model": model, "model_name": "xgb_features", "threshold": thr,
                 "feature_version": FEATURE_VERSION}, path)
    return path
