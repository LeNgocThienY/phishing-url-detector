"""Web demo: score a URL with the released model.

    streamlit run demo/streamlit_app.py
"""

from __future__ import annotations

import sys
import tempfile
import urllib.request
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from phishdet.features import SHARED_HOSTING, canonicalize, host_matches, registered_domain  # noqa: E402
from phishdet.predict import Predictor  # noqa: E402

MODEL_URL = ("https://github.com/LeNgocThienY/phishing-url-detector/releases/latest/download/"
             "phish_model.joblib")
REPO_URL = "https://github.com/LeNgocThienY/phishing-url-detector"
EXAMPLES = {
    "Fake PayPal": "http://paypal-login.secure-verify.top/account/update",
    "Fake MetaMask": "https://metamask-wallet-restore.pages.dev/",
    "Streamlit app": "https://olist-lakehouse-demo.streamlit.app/",
    "Python docs": "https://docs.python.org/3/library/urllib.parse.html",
    "Short link": "https://bit.ly/3xYz12",
}


@st.cache_resource(show_spinner="Loading model...")
def load_predictor() -> Predictor:
    local = ROOT / "models" / "phish_model.joblib"
    if not local.exists():
        local = Path(tempfile.gettempdir()) / "phish_model.joblib"
        if not local.exists():
            urllib.request.urlretrieve(MODEL_URL, local)
    return Predictor(local)


@st.cache_resource
def allowlist() -> frozenset[str]:
    lines = (ROOT / "api" / "allowlist.txt").read_text().splitlines()
    return frozenset(x.strip().lower() for x in lines if x.strip() and not x.startswith("#"))


def allowlisted(url: str) -> bool:
    host = canonicalize(url).split("/", 1)[0].split(":", 1)[0]
    return not host_matches(host, SHARED_HOSTING) and registered_domain(url) in allowlist()


st.set_page_config(page_title="Phishing URL Detector", layout="centered")
st.title("Phishing URL Detector")
st.write("Checks whether a link looks like phishing from the URL alone, without opening the page. "
         "Model: TF-IDF character n-grams + XGBoost ensemble trained on PhishTank and Common Crawl URLs.")

if "url" not in st.session_state:
    st.session_state.url = ""

st.caption("Try an example (fake addresses, nothing is opened):")
cols = st.columns(len(EXAMPLES))
for col, (label, ex) in zip(cols, EXAMPLES.items(), strict=True):
    if col.button(label, use_container_width=True):
        st.session_state.url = ex

url = st.text_input("URL", key="url", placeholder="https://example.com/login").strip()

if url:
    predictor = load_predictor()
    if allowlisted(url):
        label, prob, reasons = "legitimate", None, []
        note = "Domain is on the allowlist of popular sites, so the model was skipped."
    else:
        p = predictor.predict([url])[0]
        label, prob, reasons = p.label, p.probability, p.reasons
        note = ("Shortened links hide the real address and are not expanded, so no verdict is given."
                if label == "unknown" else "")

    color = {"phishing": "#b91c1c", "legitimate": "#15803d", "unknown": "#b45309"}[label]
    title = {"phishing": "Looks like phishing", "legitimate": "Looks legitimate",
             "unknown": "Cannot tell"}[label]
    st.markdown(f"<h3 style='color:{color};margin-bottom:0'>{title}</h3>", unsafe_allow_html=True)
    st.code(url, language=None)
    if prob is not None:
        st.progress(min(prob, 1.0), text=f"Phishing score {prob:.1%} "
                    f"(warning threshold {predictor.threshold:.1%})")
    if reasons:
        st.markdown(("**Main signals**" if label == "phishing" else "**Signals considered**") + "\n"
                    + "\n".join(f"- {r}" for r in reasons))
    if note:
        st.caption(note)

st.divider()
st.caption("The URL alone cannot catch every attack, for example a phishing form hosted on docs.google.com. "
           f"[Source code on GitHub]({REPO_URL})")
