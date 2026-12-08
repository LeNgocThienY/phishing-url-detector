# Phishing URL Detector

**Warns about phishing links from the URL alone, before the page loads**<br>
A scikit-learn + XGBoost model served by FastAPI to a Chrome extension, evaluated the way it is used: on newer phishing from unseen domains, at a fixed 1% false-alarm rate.

[![CI](https://github.com/LeNgocThienY/phishing-url-detector/actions/workflows/ci.yml/badge.svg)](https://github.com/LeNgocThienY/phishing-url-detector/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![scikit-learn](https://img.shields.io/badge/scikit--learn-1.x-F7931E?logo=scikitlearn&logoColor=white)
![XGBoost](https://img.shields.io/badge/XGBoost-3.x-189FDD)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)
![Chrome](https://img.shields.io/badge/Chrome_extension-MV3-4285F4?logo=googlechrome&logoColor=white)
[![Streamlit](https://img.shields.io/badge/Demo-Streamlit-FF4B4B?logo=streamlit&logoColor=white)](https://phishing-url-detector-demo.streamlit.app)

[**Live demo**](https://phishing-url-detector-demo.streamlit.app) · [Quick start](#quick-start) · [Tiếng Việt](README.vi.md)

<img src=".github/assets/extension_demo.gif" alt="Chrome extension blocking a phishing link, then opening a normal site" width="100%">

<table>
  <tr>
    <td><h3>0.63</h3>recall on newer phishing from unseen domains</td>
    <td><h3>1.3%</h3>safe links flagged at that threshold</td>
    <td><h3>0.949</h3>PR-AUC on the same test set</td>
    <td><h3>~2 ms</h3>per URL on a CPU, 5.6 MB model</td>
    <td><h3>99.6k</h3>URLs from PhishTank and Common Crawl</td>
  </tr>
</table>

## Contents

- [Problem](#problem)
- [Architecture](#architecture)
- [Results](#results)
- [Quick start](#quick-start)
- [How to run each part](#how-to-run-each-part)
- [Project structure](#project-structure)
- [Intended use and limitations](#intended-use-and-limitations)

## Problem

Most phishing pages are online for only hours or days, so blocklists are often too late. A model that reads only the URL can warn before the page loads, without sending page content anywhere. The hard part is not training a classifier but making its numbers mean something: public phishing URL datasets are full of shortcuts that let a model score above 90% without learning anything useful.

| Challenge | How the project handles it |
|---|---|
| **The data leaks the label.** Every legitimate URL in the public list was rewritten as `https://www.<host>`, and link shorteners appear only on the phishing side. A one-line rule ("phishing unless it starts with `https://www.`") scores 93% | Every URL is canonicalised (scheme and `www.` removed), shorteners and duplicates are dropped. The same rule then scores 60%, the share of the majority class, so no shortcut is left. See [`notebooks/01_data_audit.ipynb`](notebooks/01_data_audit.ipynb) |
| **Random splits reward memorising hosts.** `docs.google.com` or `bit.ly` can be in train and test at once | Three splits: random, by registered domain (public suffix list, private suffixes included) and by time (newest 30% of PhishTank as test, no domain shared with train). The time split is the headline number |
| **A browser warning must rarely fire on real sites** | The threshold is chosen on a validation slice so that 1% of legitimate URLs are flagged, and models are compared on recall at that point, not on accuracy |
| **Free hosting looked like phishing.** `web.app`, `vercel.app`, `streamlit.app` appeared almost only in the phishing list, so every site there was flagged | 5,321 fresh legitimate URLs collected from Common Crawl, 4,397 of them on 28 hosting platforms, and per-platform sample weights in training |
| **Training and serving can drift apart** | One `features.py` used by training, the API and the demo, with a feature version stored in the model; a regression test covers the shortener feature |
| **The model has to load anywhere** | The XGBoost booster is pickled as JSON (portable across OS and versions); the Docker image uses the CPU-only XGBoost build |

## Architecture

<img src=".github/assets/architecture.png" alt="Training pipeline and serving path" width="100%">

| Tool | Why it is used |
|---|---|
| **scikit-learn** | TF-IDF on character 3-5-grams + logistic regression, pipelines, grouped splits, metrics |
| **XGBoost** | Gradient-boosted trees on 26 hand-made URL features; SHAP contributions give the reasons shown to the user |
| **tld** (public suffix list) | Registered domain and suffix of a host, used for features, the domain split and the allowlist |
| **Common Crawl index + Tranco** | Source of current legitimate URLs, including pages on hosting platforms ([`scripts/fetch_legit_urls.py`](scripts/fetch_legit_urls.py)) |
| **FastAPI + Docker** | `/predict` endpoint with allowlist, shortener rule and reasons; slim image with CPU-only XGBoost |
| **Chrome extension (Manifest V3)** | Checks each navigation, redirects to a warning page, keeps "Continue anyway" and "Always trust this site" choices |
| **Streamlit** | Public web demo that loads the released model |
| **pytest + ruff + GitHub Actions** | 25 tests and lint on every push |

## Results

Test set of the **time split**: models are trained on older PhishTank submissions and tested on the newest 30%, with no registered domain on both sides. The threshold of each model is set on a validation slice at 1% false-positive rate.

| Model | PR-AUC | Recall | False-positive rate | Precision |
|---|---:|---:|---:|---:|
| Logistic regression, 26 features | 0.764 | 0.273 | 1.7% | 0.922 |
| XGBoost, 12 basic features | 0.860 | 0.436 | 2.1% | 0.936 |
| XGBoost, 26 features | 0.910 | 0.532 | 1.3% | 0.968 |
| TF-IDF character 3-5-grams + logistic regression | 0.931 | 0.601 | 1.5% | 0.967 |
| **Ensemble: mean of TF-IDF and XGBoost (served)** | **0.949** | **0.629** | **1.3%** | **0.973** |

<img src=".github/assets/results.png" alt="Recall at 1% false-positive rate for each model and split" width="100%">

**What the numbers show**

- **A random split overstates the model.** TF-IDF catches 92% of phishing on a random split but 60% of newer phishing from unseen domains. Reporting only the random split would hide a third of the misses.
- **The two model families fail differently.** Character n-grams spot look-alike words and paths; the hand-made features spot structure (IP hosts, brand names outside the real domain, suspicious TLDs). Averaging them gives the best recall on newer phishing, so the ensemble is served.
- **Richer features matter more than the model.** XGBoost goes from 0.44 to 0.53 recall when the 12 basic features are extended to 26.

<details>
<summary><b>How the numbers are measured</b></summary>

- Data after cleaning: 39,603 phishing URLs (PhishTank verified feed, 2025-10-14 snapshot) and 60,000 legitimate URLs (54,679 from an older public list, 5,321 from Common Crawl), 42,284 registered domains.
- Domain split: `GroupShuffleSplit` on the registered domain. Time split: phishing sorted by submission time, newest 30% in test; legitimate URLs split by domain; training rows whose domain is in the test set are removed.
- Threshold: each model is fitted on 80% of the training data and its threshold is set on the other 20% (domains not seen in fitting) at 1% FPR. FPR on the test set is therefore close to, not exactly, 1%.
- All splits and models: [`reports/results.md`](reports/results.md). Data counts and audit: [`reports/data_report.json`](reports/data_report.json).

</details>

## Quick start

```bash
git clone https://github.com/LeNgocThienY/phishing-url-detector.git
cd phishing-url-detector
pip install -e ".[dev]"
curl -L -o models/phish_model.joblib \
  https://github.com/LeNgocThienY/phishing-url-detector/releases/latest/download/phish_model.joblib
make serve        # API and demo page on http://127.0.0.1:8000
```

```bash
curl -X POST localhost:8000/predict -H "Content-Type: application/json" \
     -d '{"url": "https://appleid-unlock.web.app/signin"}'
# {"label":"phishing","probability":0.9697,"reasons":["words like login / verify / account",
#  "brand name outside the registered domain","path length"],"source":"model", ...}
```

Then open `chrome://extensions`, turn on Developer mode, click *Load unpacked* and choose the `extension/` folder.

## How to run each part

| Part | Command | Result |
|---|---|---|
| 1. Collect legitimate URLs (optional) | `make legit` | `data/raw/legit_urls_cc.csv` from Tranco and Common Crawl (slow; runs well on Colab) |
| 2. Build the dataset | `make data` | Cleaned `data/processed/urls.parquet` and `reports/data_report.json` |
| 3. Compare models | `make evaluate` | 6 models x 3 splits in `reports/results.md` and `results.json` |
| 4. Train the served model | `make train` | `models/phish_model.joblib` and `models/model_card.json` |
| 5. API | `make serve` | FastAPI on http://127.0.0.1:8000, docs at `/docs` |
| 6. API in Docker | `make docker` · `docker run -p 8000:8000 phishing-url-detector` | Same API; downloads the released model if `models/` has none |
| 7. Chrome extension | *Load unpacked* → `extension/` | Warning page for phishing links; API address on the options page |
| 8. Web demo | `streamlit run demo/streamlit_app.py` | The live demo, locally |
| 9. Tests / lint | `make test` · `make lint` | 25 tests · ruff |

Steps 2 to 4 need the raw CSV files in `data/raw/`; sources are listed in [`data/raw/README.md`](data/raw/README.md).

<details>
<summary><b>API response</b></summary>

| Field | Meaning |
|---|---|
| `label` | `phishing`, `legitimate` or `unknown` (link shorteners: the real address is hidden) |
| `probability` | Model score from 0 to 1; `null` when the domain is on the allowlist |
| `threshold` | Score above which a URL is labelled phishing |
| `reasons` | Up to 3 features that pushed the score most, in plain words |
| `source` | `model`, `allowlist` or `rule` |

</details>

## Project structure

```text
phishing-url-detector/
├── src/phishdet/
│   ├── features.py        # canonicalise URLs, 26 lexical features, shared by training and serving
│   ├── data.py            # load, clean, audit, add platform tags; random / domain / time splits
│   ├── models.py          # leakage probe, logistic regression, XGBoost, TF-IDF, ensemble
│   ├── evaluate.py        # threshold at 1% FPR, recall, PR-AUC for every model and split
│   ├── train.py           # fit the served model, write the bundle and model card
│   ├── predict.py         # load the bundle, score URLs, explain with SHAP contributions
│   └── config.py          # paths, seed, target false-positive rate
├── api/
│   ├── main.py            # FastAPI app: /predict, /health, demo page
│   ├── allowlist.txt      # popular domains skipped by the model
│   └── static/            # demo page served at /
├── extension/             # Chrome extension: background check, warning page, options page
├── demo/                  # Streamlit web demo (the live demo)
├── scripts/
│   └── fetch_legit_urls.py  # legitimate URLs from Tranco + Common Crawl
├── notebooks/
│   └── 01_data_audit.ipynb  # shortcuts in the raw data, hosting platforms, split comparison
├── reports/               # results.md / .json, data_report.json
├── tests/                 # 25 pytest tests: features, splits, models, API
├── data/raw/              # source description (CSV files are not committed)
├── Dockerfile             # API image, CPU-only XGBoost
├── Makefile               # data, evaluate, train, serve, test, lint, docker
└── .github/               # CI workflow, README images
```

## Intended use and limitations

**Intended use:** a first warning for links opened in a browser or pasted into a chat, where a false alarm can be overridden. **Not intended** as the only defence, or to block pages automatically without a way to continue.

- The URL alone cannot separate a phishing form from a real one on shared services such as `docs.google.com` or `sites.google.com`; page content or reputation data would be needed.
- Most legitimate URLs still come from an older list, and the Common Crawl sample is small (about 5k URLs). Platforms with few legitimate samples, such as `github.io`, can still be over-flagged; "Always trust this site" covers personal sites.
- Short links are not expanded; the API returns `unknown`.
- Phishing changes quickly. The time split shows a drop from older to newer attacks, so the model needs retraining on fresh PhishTank data.
- Every visited URL is sent to the API. The extension is meant to talk to a local or self-hosted API.

## License

Code: [MIT](LICENSE). Data: [PhishTank](https://phishtank.org/developer_info.php) and [Common Crawl](https://commoncrawl.org/terms-of-use) under their own terms; raw files are not included.
