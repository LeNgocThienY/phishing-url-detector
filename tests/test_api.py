import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture()
def client(model_path, monkeypatch):
    monkeypatch.setenv("MODEL_PATH", str(model_path))
    import api.main as m

    importlib.reload(m)
    return TestClient(m.app)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_predict_schema(client):
    r = client.post("/predict", json={"url": "http://paypal-login.secure-verify.top/account/update"})
    assert r.status_code == 200
    body = r.json()
    assert body["label"] in {"phishing", "legitimate"}
    assert 0 <= body["probability"] <= 1
    assert body["source"] == "model"


def test_allowlist_skips_model(client):
    body = client.post("/predict", json={"url": "https://github.com/pallets/flask"}).json()
    assert body == body | {"label": "legitimate", "source": "allowlist", "probability": None}


def test_login_page_of_allowlisted_site(client):
    body = client.post("/predict", json={"url": "https://chatgpt.com/auth/login"}).json()
    assert body["label"] == "legitimate"


def test_shared_hosting_is_not_allowlisted(client):
    body = client.post("/predict", json={"url": "https://docs.google.com/forms/d/e/x/viewform"}).json()
    assert body["source"] == "model"


def test_shortener_is_unknown(client):
    body = client.post("/predict", json={"url": "https://bit.ly/3abc"}).json()
    assert body["label"] == "unknown"
    assert body["source"] == "rule"


def test_rejects_bad_input(client):
    assert client.post("/predict", json={"url": "abc"}).status_code == 422
    assert client.post("/predict", json={}).status_code == 422


def test_demo_page(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "Phishing URL Detector" in r.text
