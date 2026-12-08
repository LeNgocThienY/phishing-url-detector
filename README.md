# Phishing URL Detector

[![CI](https://github.com/LeNgocThienY/phishing-url-detector/actions/workflows/ci.yml/badge.svg)](https://github.com/LeNgocThienY/phishing-url-detector/actions/workflows/ci.yml)

[Tiếng Việt](README.vi.md)

Detects phishing links from the URL alone, before the page loads. A model trained on PhishTank data is served by a FastAPI service; a Chrome extension checks every navigation and shows a warning page with the reasons.

![Warning page](docs/images/warning_page.png)

## Highlights

- **Data audit.** The first version scored 92.6% accuracy, but a one-line rule ("phishing unless the URL starts with `https://www.`") scored 98.5% on the same data: every legitimate URL had been rewritten with that prefix. Link shorteners also appeared only in the phishing list. Both artifacts are removed; see [`notebooks/01_data_audit.ipynb`](notebooks/01_data_audit.ipynb).
- **Honest evaluation.** Three splits (random, by registered domain, by submission time) and recall at a fixed 1% false-positive rate, the operating point a browser warning needs.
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
| Logistic regression, 26 features | 0.879 | 0.331 | 1.3% | 0.951 |
| XGBoost, original 12 features | 0.892 | 0.499 | 1.4% | 0.965 |
| XGBoost, 26 features | 0.961 | 0.756 | 1.7% | 0.973 |
| TF-IDF char 3–5-grams + logistic regression | 0.969 | 0.658 | 1.0% | 0.981 |
| **Ensemble (mean of TF-IDF and XGBoost)** | **0.985** | **0.840** | 1.6% | 0.977 |

![Recall by split](docs/images/recall_by_split.png)

TF-IDF is the best model when test URLs resemble training URLs, but loses a third of its recall on newer phishing. The ensemble is the most stable across splits and is the served model. All splits: [`reports/results.md`](reports/results.md).

Dataset after cleaning: 39,603 phishing (PhishTank, 2025-10-14 snapshot) and 60,000 legitimate URLs, 40,385 registered domains.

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
# {"label":"phishing","probability":0.9994,"reasons":["...","words like login / verify / account",
#  "hosted on a free site builder or file-sharing service"],"source":"model", ...}
```

**Extension:** open `chrome://extensions`, enable Developer mode, *Load unpacked* → `extension/`. The API address can be changed on the extension's options page.

## Project structure

```
src/phishdet/   data.py (cleaning, splits) · features.py · models.py · evaluate.py · train.py · predict.py
api/            FastAPI app, allowlist
extension/      Chrome extension (Manifest V3)
scripts/        fetch_legit_urls.py (Tranco + Common Crawl)
notebooks/      01_data_audit.ipynb
tests/          features, data splits, API
```

## Limitations

- The legitimate list is an older crawl: modern TLDs such as `.app` and `.dev` are rare in it, so the model may over-flag them and the numbers above are optimistic. `scripts/fetch_legit_urls.py` builds a fresh list from Tranco and Common Crawl; `make data` uses it automatically when present.
- The URL alone cannot separate a phishing form from a real one on shared platforms (`docs.google.com`, `sites.google.com`, `web.app`). Page content or reputation data would be needed.
- Shortened links are not resolved; the API returns `unknown`.

## License

MIT
