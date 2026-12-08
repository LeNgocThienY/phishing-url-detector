# Phishing URL Detector

[![CI](https://github.com/LeNgocThienY/phishing-url-detector/actions/workflows/ci.yml/badge.svg)](https://github.com/LeNgocThienY/phishing-url-detector/actions/workflows/ci.yml)

[Live demo](https://phishing-url-detector.onrender.com) (free hosting: the first visit may take about a minute to wake up) · [Tiếng Việt](README.vi.md)

Detects phishing links from the URL alone, before the page loads. A model trained on PhishTank data is served by a FastAPI service; a Chrome extension checks every navigation and shows a warning page with the reasons.

![Warning page](docs/images/warning_page.png)

## Highlights

- **Data audit.** The first version scored 92.6% accuracy, but a one-line rule ("phishing unless the URL starts with `https://www.`") scored 98.5% on the same data: every legitimate URL had been rewritten with that prefix. Link shorteners also appeared only in the phishing list. Both artifacts are removed; see [`notebooks/01_data_audit.ipynb`](notebooks/01_data_audit.ipynb).
- **Honest evaluation.** Three splits (random, by registered domain, by submission time) and recall at a fixed 1% false-positive rate, the operating point a browser warning needs.
- **Hosting platforms.** Free hosting (`web.app`, `vercel.app`, `streamlit.app`, ...) appeared almost only in the phishing list, so any site on it was flagged. Legitimate pages from 28 platforms were collected from Common Crawl and weighted per platform during training.
- **One feature module** (`src/phishdet/features.py`) shared by training and the API. The first version had two copies and a regex bug that made the shortener feature always 0 in production; a regression test now covers it.
- **Explanations.** The API returns the top contributing features (XGBoost SHAP contributions) as plain-text reasons.
- **Serving.** FastAPI + Docker, allowlist for popular domains, `unknown` verdict for shortened links, Manifest V3 extension with "continue anyway" (this session) and "always trust this site" (saved, removable on the options page).

## Pipeline

```
PhishTank feed ─┐
                ├─> clean + canonicalise ─> features ─> train / evaluate ─> model + threshold
Legit URL list ─┘   (drop scheme, www,       (26 lexical)   (3 splits)          │
                     shorteners, dupes)                                         ▼
Chrome extension ──> FastAPI /predict ──> same feature module ──> ensemble ──> warning page
```

## Results

Test set of the **time split** (train on older PhishTank submissions, test on the newest 30%; no registered domain shared between train and test). Threshold picked on a validation slice at 1% FPR.

| Model | PR-AUC | Recall | FPR | Precision |
| --- | ---: | ---: | ---: | ---: |
| Logistic regression, 26 features | 0.764 | 0.273 | 1.7% | 0.922 |
| XGBoost, original 12 features | 0.860 | 0.436 | 2.1% | 0.936 |
| XGBoost, 26 features | 0.910 | 0.532 | 1.3% | 0.968 |
| TF-IDF char 3–5-grams + logistic regression | 0.931 | 0.601 | 1.5% | 0.967 |
| **Ensemble (mean of TF-IDF and XGBoost)** | **0.949** | **0.629** | 1.3% | 0.973 |

![Recall by split](docs/images/recall_by_split.png)

TF-IDF is the best model on the random split (recall 0.922) but drops to 0.601 on newer phishing from unseen domains. The ensemble is the most stable across splits and is the served model. All splits: [`reports/results.md`](reports/results.md).

Dataset after cleaning: 39,603 phishing (PhishTank, 2025-10-14 snapshot) and 60,000 legitimate URLs (54,679 from an older list, 5,321 fresh from Common Crawl, including 4,397 pages on hosting platforms such as `github.io`, `vercel.app`, `streamlit.app`), 42,284 registered domains.

## Quick start

```bash
pip install -e ".[dev]"
# put the raw CSVs in data/raw/ (see data/raw/README.md)
make data evaluate train     # dataset -> reports/results.* -> models/phish_model.joblib
make serve                   # http://127.0.0.1:8000/docs
```

Or download `phish_model.joblib` from the latest release into `models/` and run the API in Docker:

```bash
docker build -t phishing-url-detector .
docker run -p 8000:8000 phishing-url-detector
```

```bash
curl -X POST localhost:8000/predict -H "Content-Type: application/json" \
     -d '{"url": "https://appleid-unlock.web.app/signin"}'
# {"label":"phishing","probability":0.9697,"reasons":["words like login / verify / account",
#  "brand name outside the registered domain","path length"],"source":"model", ...}
```

**Extension:** open `chrome://extensions`, enable Developer mode, *Load unpacked* → `extension/`. The API address can be changed on the extension's options page, for example to the hosted demo `https://phishing-url-detector.onrender.com`.

## Project structure

```
src/phishdet/   data.py (cleaning, splits) · features.py · models.py · evaluate.py · train.py · predict.py
api/            FastAPI app, allowlist, demo page (static/index.html)
extension/      Chrome extension (Manifest V3)
scripts/        fetch_legit_urls.py (Tranco + Common Crawl)
notebooks/      01_data_audit.ipynb
tests/          features, data splits, API
```

## Limitations

- Most legitimate URLs still come from an older list, and the Common Crawl sample is small (about 5k URLs). Platforms with few legitimate samples, such as `github.io`, are still over-flagged; the extension's "Always trust this site" button covers personal sites.
- The URL alone cannot separate a phishing form from a real one on shared platforms (`docs.google.com`, `sites.google.com`, `web.app`). Page content or reputation data would be needed.
- Shortened links are not resolved; the API returns `unknown`.

## License

MIT
