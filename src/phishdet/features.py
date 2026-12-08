"""Lexical URL features shared by training and the API.

Every feature is computed on the *canonical* URL (see ``canonicalize``) so that
scheme and a leading ``www.`` never reach the model. In the raw data these two
tokens separate the classes almost perfectly for reasons unrelated to phishing.
"""

from __future__ import annotations

import ipaddress
import math
import re
from collections import Counter
from functools import lru_cache
from urllib.parse import urlsplit

import numpy as np
from tld import get_tld

FEATURE_VERSION = "3"

SHORTENERS = frozenset(
    """
    bit.ly bitly.com goo.gl tinyurl.com t.co ow.ly is.gd buff.ly cutt.ly rb.gy
    shorturl.at tiny.cc rebrand.ly s.id v.gd qrco.de q-r.to l.ead.me lnkd.in
    t.ly short.io bl.ink adf.ly shorte.st x.co u.to j.mp db.tt qr.ae po.st bc.vc
    """.split()
)

# Platforms where anyone can publish content under the platform's own domain.
SHARED_HOSTING = (
    "docs.google.com", "sites.google.com", "forms.gle", "drive.google.com",
    "storage.googleapis.com", "firebaseapp.com", "web.app", "appspot.com",
    "blogspot.com", "weebly.com", "wixsite.com", "wix.com", "webflow.io",
    "glide.page", "github.io", "gitbook.io", "netlify.app", "vercel.app",
    "pages.dev", "workers.dev", "glitch.me", "herokuapp.com", "000webhostapp.com",
    "dropbox.com", "dropboxusercontent.com", "onedrive.live.com", "1drv.ms",
    "sharepoint.com", "express.adobe.com", "notion.site", "typeform.com",
    "jotform.com", "wordpress.com", "square.site", "ipfs.io", "r2.dev",
    "streamlit.app", "onrender.com", "replit.app", "carrd.co", "framer.website",
    "godaddysites.com", "azurewebsites.net", "readthedocs.io", "substack.com",
)

SUSPICIOUS_TLDS = frozenset(
    "zip mov top xyz icu rest cfd sbs click link live shop online site store "
    "buzz monster cyou bond lol quest support help work tk ml ga cf gq".split()
)

SENSITIVE_WORDS = (
    "login", "log-in", "signin", "sign-in", "verify", "verification", "account",
    "secure", "update", "confirm", "banking", "password", "wallet", "invoice",
    "billing", "suspend", "unlock", "recover", "webscr", "authenticate",
)

BRANDS = (
    "paypal", "apple", "icloud", "microsoft", "office365", "outlook", "google",
    "facebook", "instagram", "whatsapp", "amazon", "netflix", "ebay", "dhl",
    "fedex", "usps", "allegro", "chase", "wellsfargo", "binance", "coinbase",
    "metamask", "adobe", "docusign", "linkedin", "steam", "telegram",
)

FEATURE_COLUMNS = [
    # kept from the original project
    "having_ip", "is_shortener", "tld_length", "digit_count", "dot_count",
    "at_count", "hyphen_count", "percent_count", "equal_count", "redirection",
    "path_depth", "first_dir_length",
    # added
    "url_length", "host_length", "path_length", "query_length", "subdomain_count",
    "host_digit_ratio", "host_entropy", "url_entropy", "has_port", "is_punycode",
    "suspicious_tld", "shared_hosting", "sensitive_word_count", "brand_mismatch",
]

_SCHEME = re.compile(r"^[a-z][a-z0-9+.-]*://", re.I)


def canonicalize(url: str) -> str:
    """Lower-case host, drop scheme and a leading ``www.``; keep path and query."""
    url = url.strip()
    url = _SCHEME.sub("", url)
    host, sep, rest = url.partition("/")
    host = host.lower()
    if host.startswith("www."):
        host = host[4:]
    return host + sep + rest


def _split(canon: str):
    parts = urlsplit("http://" + canon)
    return parts.hostname or "", parts.port if _safe_port(parts) else None, parts.path, parts.query


def _safe_port(parts) -> bool:
    try:
        return parts.port is not None
    except ValueError:
        return False


@lru_cache(maxsize=100_000)
def _tld_info(host: str) -> tuple[str, str]:
    """Return (public suffix, registered domain) for a host; empty on failure."""
    res = get_tld("http://" + host, fail_silently=True, as_object=True)
    if res is None:
        return "", host
    return res.tld, res.fld


def registered_domain(url: str) -> str:
    host = _split(canonicalize(url))[0]
    return _tld_info(host)[1]


def _entropy(s: str) -> float:
    if not s:
        return 0.0
    n = len(s)
    return -sum(c / n * math.log2(c / n) for c in Counter(s).values())


def _is_ip(host: str) -> int:
    try:
        ipaddress.ip_address(host)
        return 1
    except ValueError:
        return 0


def host_matches(host: str, suffixes) -> int:
    return int(any(host == s or host.endswith("." + s) for s in suffixes))


def hosting_platform(url: str) -> str | None:
    """The shared-hosting platform a URL lives on (``web.app``, ``sites.google.com``...), if any."""
    canon = canonicalize(url)
    host = canon.split("/", 1)[0].split(":", 1)[0]
    for p in SHARED_HOSTING:
        if host == p or host.endswith("." + p):
            return p
    return None


def extract_features(url: str) -> dict[str, float]:
    canon = canonicalize(url)
    host, port, path, query = _split(canon)
    suffix, fld = _tld_info(host) if host and not _is_ip(host) else ("", host)
    sub = host[: -len(fld)].rstrip(".") if fld and host.endswith(fld) else ""
    sld = fld[: -len(suffix) - 1] if suffix and fld.endswith("." + suffix) else fld
    segments = [s for s in path.split("/") if s]
    low = canon.lower()
    brand_hits = [b for b in BRANDS if b in low]
    return {
        "having_ip": _is_ip(host),
        "is_shortener": int(host in SHORTENERS),
        "tld_length": len(suffix),
        "digit_count": sum(c.isdigit() for c in canon),
        "dot_count": canon.count("."),
        "at_count": canon.count("@"),
        "hyphen_count": canon.count("-"),
        "percent_count": canon.count("%"),
        "equal_count": canon.count("="),
        "redirection": int("//" in canon),
        "path_depth": len(segments),
        "first_dir_length": len(segments[0]) if segments else 0,
        "url_length": len(canon),
        "host_length": len(host),
        "path_length": len(path),
        "query_length": len(query),
        "subdomain_count": sub.count(".") + 1 if sub else 0,
        "host_digit_ratio": sum(c.isdigit() for c in host) / max(len(host), 1),
        "host_entropy": _entropy(host),
        "url_entropy": _entropy(canon),
        "has_port": int(port is not None),
        "is_punycode": int("xn--" in host),
        "suspicious_tld": int(suffix.rsplit(".", 1)[-1] in SUSPICIOUS_TLDS),
        "shared_hosting": host_matches(host, SHARED_HOSTING),
        "sensitive_word_count": sum(low.count(w) for w in SENSITIVE_WORDS),
        # a brand name appears in the URL but the registered domain is not that brand
        "brand_mismatch": int(any(b != sld for b in brand_hits)),
    }


def features_matrix(urls, columns=FEATURE_COLUMNS) -> np.ndarray:
    """Feature matrix as a float array (no pandas, keeps the API process small)."""
    rows = [extract_features(u) for u in urls]
    return np.array([[r[c] for c in columns] for r in rows], dtype=float).reshape(len(rows), len(columns))


def features_frame(urls):
    import pandas as pd

    return pd.DataFrame([extract_features(u) for u in urls], columns=FEATURE_COLUMNS)
