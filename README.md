# Phishing URL Detector

**Detects phishing links from the URL alone, before the page loads.**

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
    <td><h3>0.63</h3>recall on new phishing from unseen domains</td>
    <td><h3>1.3%</h3>safe links flagged</td>
    <td><h3>0.949</h3>PR-AUC</td>
    <td><h3>~2 ms</h3>per URL on CPU</td>
    <td><h3>99.6k</h3>URLs in the dataset</td>
  </tr>
</table>

## Contents

- [Problem](#problem)
- [Architecture](#architecture)
- [Results](#results)
- [Quick start](#quick-start)
- [How to run each part](#how-to-run-each-part)
- [Project structure](#project-structure)
- [Limitations](#limitations)

## Problem

Phishing pages often go offline within hours, before blocklists catch them. This project scores a link from its URL text only, so the browser can warn before the page opens.

| Challenge | Solution |
|---|---|
| Sources write the same host in different ways. | Normalize every URL (remove the scheme and `www.`) before extracting features. |
| A random split can put the same domain in train and test, so the model memorizes domains. | Evaluate on three splits (random, by domain, by time) and report the time split. |
| Users ignore a warning that often fires on safe sites. | Set every threshold at a 1% false-positive rate and compare models by recall. |
| Attackers and normal sites both use free hosting such as `web.app` or `pages.dev`. | Add 5.3k safe URLs from 28 hosting platforms and weight samples per platform. |
| Features can differ between training and the API. | Share one `features.py` and check its version when the model loads. |

## Architecture

<img src=".github/assets/architecture.png" alt="Training pipeline and serving path" width="100%">

| Tool | Role |
|---|---|
| **scikit-learn** | TF-IDF character n-grams, logistic regression, grouped splits, metrics |
| **XGBoost** | Gradient-boosted trees on 26 URL features; SHAP values explain each warning |
| **tld** | Extracts the registered domain for features, splits and the allowlist |
| **Common Crawl, Tranco** | Sources of safe URLs ([`scripts/fetch_legit_urls.py`](scripts/fetch_legit_urls.py)) |
| **FastAPI, Docker** | `/predict` endpoint in a CPU-only image |
| **Chrome extension (MV3)** | Checks each page load and shows a warning page |
| **Streamlit** | Public web demo |
| **pytest, ruff, GitHub Actions** | Tests and lint on every push |

## Results

Models train on older PhishTank reports and are tested on the newest 30%, from domains not seen in training. Each threshold is set at a 1% false-positive rate on a validation set.

| Model | PR-AUC | Recall | False-positive rate | Precision |
|---|---:|---:|---:|---:|
| Logistic regression, 26 features | 0.764 | 0.273 | 1.7% | 0.922 |
| XGBoost, 12 basic features | 0.860 | 0.436 | 2.1% | 0.936 |
| XGBoost, 26 features | 0.910 | 0.532 | 1.3% | 0.968 |
| TF-IDF character 3-5-grams + logistic regression | 0.931 | 0.601 | 1.5% | 0.967 |
| **Ensemble: TF-IDF + XGBoost (served)** | **0.949** | **0.629** | **1.3%** | **0.973** |

<img src=".github/assets/results.png" alt="Recall at 1% false-positive rate for each model and split" width="100%">

**Key findings**

- **Random splits overstate accuracy:** TF-IDF catches 92% of phishing on a random split but 60% on the time split.
- **The ensemble works best:** n-grams catch look-alike words, and URL features catch structure such as IP hosts or brand names in subdomains. Their average reaches 0.63 recall.
- **Features matter more than the model:** XGBoost recall rises from 0.44 to 0.53 when 12 features grow to 26.

<details>
<summary><b>Evaluation setup</b></summary>

- **Data:** 39,603 phishing URLs (PhishTank, October 2025) and 60,000 safe URLs, from 42,284 registered domains.
- **Domain split:** `GroupShuffleSplit` by registered domain.
- **Time split:** the newest 30% of phishing goes to test; training rows that share a test domain are removed.
- **Threshold:** set on a held-out 20% of the training data, so test FPR is close to 1%, not exact.
- **Full results:** [`reports/results.md`](reports/results.md) and [`reports/data_report.json`](reports/data_report.json).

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

To install the extension, open `chrome://extensions`, turn on **Developer mode**, click **Load unpacked** and select `extension/`.

## How to run each part

| Part | Command | Output |
|---|---|---|
| 1. Collect safe URLs (optional) | `make legit` | `data/raw/legit_urls_cc.csv` (slow; Colab recommended) |
| 2. Build the dataset | `make data` | `data/processed/urls.parquet`, `reports/data_report.json` |
| 3. Compare models | `make evaluate` | 5 models x 3 splits in `reports/results.md` |
| 4. Train the served model | `make train` | `models/phish_model.joblib`, `models/model_card.json` |
| 5. API | `make serve` | http://127.0.0.1:8000, docs at `/docs` |
| 6. API in Docker | `make docker` · `docker run -p 8000:8000 phishing-url-detector` | Same API in a container |
| 7. Chrome extension | **Load unpacked** → `extension/` | Warning page for phishing links |
| 8. Web demo | `streamlit run demo/streamlit_app.py` | Live demo, locally |
| 9. Tests and lint | `make test` · `make lint` | 26 tests, ruff |

Steps 2 to 4 need the raw CSV files described in [`data/raw/README.md`](data/raw/README.md).

<details>
<summary><b>API response</b></summary>

- **`label`:** `phishing`, `legitimate` or `unknown` (for short links).
- **`probability`:** model score from 0 to 1; `null` for allowlisted domains.
- **`threshold`:** score above which a URL is labeled phishing.
- **`reasons`:** up to three features that raised the score most.
- **`source`:** `model`, `allowlist` or `rule`.

</details>

## Project structure

```text
phishing-url-detector/
├── src/phishdet/
│   ├── features.py        # URL normalization and 26 features, shared by training and serving
│   ├── data.py            # loading, cleaning, random / domain / time splits
│   ├── models.py          # logistic regression, XGBoost, TF-IDF, ensemble
│   ├── evaluate.py        # thresholds at 1% FPR, recall, PR-AUC
│   ├── train.py           # trains and saves the served model
│   ├── predict.py         # scores URLs and explains them with SHAP
│   └── config.py          # paths, seed, target FPR
├── api/                   # FastAPI app, allowlist, demo page
├── extension/             # Chrome extension
├── demo/                  # Streamlit demo
├── scripts/               # safe-URL collection from Common Crawl
├── notebooks/             # data exploration
├── reports/               # results and data report
├── tests/                 # pytest tests
├── Dockerfile             # API image
└── Makefile               # data, evaluate, train, serve, test, lint, docker
```

## Limitations

**Intended use:** an early warning that the user can override, not a standalone defense.

- **Shared services:** the URL alone cannot tell a fake form from a real one on `docs.google.com`.
- **Small hosting sample:** platforms with few safe examples, such as `github.io`, can be over-flagged.
- **Login pages:** the safe data has few real login pages, so a login page on a site outside the allowlist can be flagged.
- **Short links:** not expanded; the API returns `unknown`.
- **Drift:** phishing changes fast, so the model needs regular retraining on new PhishTank data.
- **Privacy:** the extension sends each visited URL to the API, so run the API locally or self-host it.

## License

Code: [MIT](LICENSE). Data: [PhishTank](https://phishtank.org/developer_info.php) and [Common Crawl](https://commoncrawl.org/terms-of-use), under their own terms; raw files are not included.
