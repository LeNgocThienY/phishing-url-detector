"""Web demo: score a URL with the released model.

    streamlit run demo/streamlit_app.py
"""

from __future__ import annotations

import html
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


ICON = ROOT / "extension" / "icons" / "icon128.png"
STYLE = """
<style>
.block-container {padding-top: 2.5rem; max-width: 760px;}
.hero {display: flex; align-items: center; gap: 14px; margin-bottom: .25rem;}
.hero h1 {font-size: 2.1rem; margin: 0; padding: 0;}
.lead {color: #475569; font-size: 1.05rem; margin: .4rem 0 1.4rem;}
.card {border-radius: 12px; padding: 20px 22px; margin-top: 18px; border: 1px solid;}
.card.phishing {background: #fef2f2; border-color: #fecaca;}
.card.legitimate {background: #f0fdf4; border-color: #bbf7d0;}
.card.unknown {background: #fffbeb; border-color: #fde68a;}
.verdict {font-size: 1.6rem; font-weight: 700; line-height: 1.2;}
.phishing .verdict {color: #b91c1c;} .legitimate .verdict {color: #15803d;}
.unknown .verdict {color: #b45309;}
.url {font-family: ui-monospace, Consolas, monospace; font-size: .9rem; color: #64748b;
      word-break: break-all; margin: 4px 0 14px;}
.scale {display: flex; justify-content: space-between; font-size: .85rem; color: #475569;}
.bar {position: relative; height: 12px; border-radius: 6px; background: #e2e8f0; margin: 6px 0 2px;}
.fill {position: absolute; left: 0; top: 0; bottom: 0; border-radius: 6px;}
.phishing .fill {background: #dc2626;} .legitimate .fill {background: #16a34a;}
.tick {position: absolute; top: -5px; bottom: -5px; width: 3px; border-radius: 2px; background: #0f172a;}
.chips {margin-top: 14px; display: flex; flex-wrap: wrap; gap: 8px;}
.chip {background: #fff; border: 1px solid #e2e8f0; border-radius: 999px; padding: 4px 12px;
       font-size: .88rem;}
.note {font-size: .88rem; color: #64748b; margin: 12px 0 0;}
</style>
"""
VERDICT = {"phishing": "Looks like phishing", "legitimate": "Looks safe", "unknown": "Cannot tell"}


def result_card(url: str, label: str, prob: float | None, threshold: float, reasons: list[str],
                note: str) -> str:
    out = [f'<div class="card {label}"><div class="verdict">{VERDICT[label]}</div>',
           f'<div class="url">{html.escape(url)}</div>']
    if prob is not None:
        pct, thr = min(prob * 100, 99.9), threshold * 100
        out.append(f'<div class="scale"><span>Phishing score <b>{pct:.1f}%</b></span>'
                   f"<span>warning above {thr:.0f}%</span></div>"
                   f'<div class="bar"><div class="fill" style="width:{pct:.1f}%"></div>'
                   f'<div class="tick" style="left:{thr:.1f}%"></div></div>')
    if reasons:
        out.append('<div class="chips">' + "".join(f'<span class="chip">{html.escape(r)}</span>'
                                                    for r in reasons) + "</div>")
    if note:
        out.append(f'<div class="note">{note}</div>')
    return "".join(out) + "</div>"


st.set_page_config(page_title="Phishing URL Detector", page_icon=str(ICON), layout="centered")
st.markdown(STYLE, unsafe_allow_html=True)

logo, title = st.columns([1, 12], vertical_alignment="center")
logo.image(str(ICON), width=52)
title.markdown('<div class="hero"><h1>Phishing URL Detector</h1></div>', unsafe_allow_html=True)
st.markdown('<p class="lead">Paste a link to see whether it looks like a phishing page. '
            "Only the text of the address is checked, so the page itself is never opened.</p>",
            unsafe_allow_html=True)

if "url" not in st.session_state:
    st.session_state.url = ""

url = st.text_input("Link to check", key="url", placeholder="https://example.com/login").strip()
st.caption("Or try an example (made-up addresses):")
cols = st.columns(len(EXAMPLES))
for col, (label, ex) in zip(cols, EXAMPLES.items(), strict=True):
    col.button(label, use_container_width=True, on_click=st.session_state.__setitem__, args=("url", ex))

if url:
    predictor = load_predictor()
    if allowlisted(url):
        label, prob, reasons = "legitimate", None, []
        note = "This domain is on the list of popular, well-known sites."
    else:
        p = predictor.predict([url])[0]
        label, prob, reasons = p.label, p.probability, p.reasons
        note = ("Short links hide the real address. Open it only if you trust the sender."
                if label == "unknown" else "")
    st.markdown(result_card(url, label, prob, predictor.threshold, reasons, note), unsafe_allow_html=True)

st.write("")
with st.expander("How it works"):
    st.markdown(
        "Two models score the URL and their scores are averaged: logistic regression on character "
        "n-grams of the URL, and XGBoost on 26 hand-made features (length, digits, suspicious words, "
        "brand names outside the real domain, free hosting platforms, ...). The warning threshold is set "
        "so that about 1 in 100 safe links is flagged."
    )
    a, b, c = st.columns(3)
    a.metric("URLs in the dataset", "99,603")
    b.metric("New phishing caught", "63%", help="Recall on the newest 30% of PhishTank links, "
             "from domains never seen in training")
    c.metric("Safe links flagged", "1.3%")
    st.caption("The URL alone cannot catch everything, for example a phishing form hosted on "
               f"docs.google.com. [Source code and evaluation on GitHub]({REPO_URL})")
