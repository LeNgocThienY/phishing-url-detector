"""HTTP API for the phishing URL model.

    uvicorn api.main:app --port 8000
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from phishdet.features import SHARED_HOSTING, canonicalize, host_matches, registered_domain
from phishdet.predict import Predictor

DEFAULT_MODEL = Path(__file__).resolve().parents[1] / "models" / "phish_model.joblib"
MODEL_PATH = Path(os.getenv("MODEL_PATH", DEFAULT_MODEL))
ALLOWLIST_PATH = Path(__file__).with_name("allowlist.txt")
DEMO_PAGE = Path(__file__).with_name("static") / "index.html"

app = FastAPI(title="Phishing URL Detector", version="2.0")
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^chrome-extension://.*$",
    allow_methods=["POST", "GET"],
    allow_headers=["Content-Type"],
)


class PredictRequest(BaseModel):
    url: str = Field(min_length=4, max_length=2048, examples=["http://paypal-login.secure-verify.top/account"])


class PredictResponse(BaseModel):
    url: str
    label: str  # phishing | legitimate | unknown
    probability: float | None
    threshold: float
    reasons: list[str]
    source: str  # model | allowlist | rule


@lru_cache(maxsize=1)
def predictor() -> Predictor:
    return Predictor(MODEL_PATH)


@lru_cache(maxsize=1)
def allowlist() -> frozenset[str]:
    lines = ALLOWLIST_PATH.read_text().splitlines()
    return frozenset(x.strip().lower() for x in lines if x.strip() and not x.startswith("#"))


def allowlisted(url: str) -> bool:
    host = canonicalize(url).split("/", 1)[0].split(":", 1)[0]
    if host_matches(host, SHARED_HOSTING):
        return False
    return registered_domain(url) in allowlist()


@lru_cache(maxsize=10_000)
def _score(url: str) -> PredictResponse:
    if allowlisted(url):
        return PredictResponse(url=url, label="legitimate", probability=None,
                               threshold=predictor().threshold, reasons=[], source="allowlist")
    p = predictor().predict([url])[0]
    return PredictResponse(url=url, label=p.label, probability=p.probability, threshold=p.threshold,
                           reasons=p.reasons, source="rule" if p.label == "unknown" else "model")


@app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(DEMO_PAGE)


@app.get("/favicon.svg", include_in_schema=False)
def favicon() -> FileResponse:
    return FileResponse(DEMO_PAGE.with_name("favicon.svg"), media_type="image/svg+xml")


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "model": predictor().card}


@app.post("/predict", response_model=PredictResponse)
def predict(req: PredictRequest) -> PredictResponse:
    url = req.url.strip()
    if not url.lower().startswith(("http://", "https://")) and "." not in url:
        raise HTTPException(status_code=422, detail="not a URL")
    return _score(url)
