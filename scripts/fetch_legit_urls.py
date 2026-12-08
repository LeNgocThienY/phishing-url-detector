"""Build a fresh list of legitimate URLs from Tranco and Common Crawl.

    python scripts/fetch_legit_urls.py --out data/raw/legit_urls_cc.csv

Two sources, written to one CSV (columns: source, domain, url, timestamp):

1. Popular sites: the top N domains of the Tranco list, with real page URLs (paths and query
   strings included) sampled from the latest Common Crawl index, subdomains included.
2. Hosting platforms (web.app, streamlit.app, github.io, ...): pages that users publish on
   shared domains. Phishing kits love these platforms, so without legitimate examples a model
   learns "platform = phishing".

Needs internet access to tranco-list.eu and index.commoncrawl.org. Resumable: domains already in
the output file are skipped, so an interrupted run can simply be started again.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

TRANCO = "https://tranco-list.eu/top-1m.csv.zip"
COLLINFO = "https://index.commoncrawl.org/collinfo.json"
UA = {"User-Agent": "phishing-url-detector-dataset-builder/1.2"}

PLATFORMS = [
    "web.app", "firebaseapp.com", "github.io", "streamlit.app", "vercel.app", "netlify.app",
    "pages.dev", "herokuapp.com", "onrender.com", "glitch.me", "blogspot.com", "wordpress.com",
    "wixsite.com", "weebly.com", "webflow.io", "notion.site", "gitbook.io", "square.site",
    "godaddysites.com", "sites.google.com", "000webhostapp.com", "carrd.co", "framer.website",
    "replit.app", "azurewebsites.net", "appspot.com", "readthedocs.io", "substack.com",
]


def get(url: str, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def get_retry(url: str, tries: int = 3) -> bytes | None:
    for attempt in range(tries):
        try:
            return get(url)
        except urllib.error.HTTPError as e:
            if e.code in (400, 404):  # no match / page out of range
                return None
            err = f"HTTP {e.code}"
        except Exception as e:  # timeouts, resets
            err = type(e).__name__
        wait = (5, 15, 30)[min(attempt, 2)]
        print(f"  retry in {wait}s ({err}): {url[:110]}", flush=True)
        time.sleep(wait)
    return None


def tranco_domains(n: int) -> list[str]:
    body = get_retry(TRANCO, tries=5)
    if body is None:
        sys.exit("Could not download the Tranco list; run the command again in a few minutes")
    z = zipfile.ZipFile(io.BytesIO(body))
    rows = csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8"))
    return [d for _, d in rows][:n]


def latest_index() -> str:
    body = get_retry(COLLINFO, tries=5)
    if body is None:
        sys.exit("Common Crawl is not answering; run the command again in a few minutes")
    return json.loads(body)[0]["cdx-api"]


def query(api: str, domain: str, limit: int, page: int | None = None) -> str:
    params = {
        "url": domain, "matchType": "domain", "output": "json", "limit": limit,
        "filter": ["status:200", "mime:text/html"], "fl": "url,timestamp",
    }
    if domain == "sites.google.com":  # user sites live under the path, not a subdomain
        params.update(url="sites.google.com/view/*", matchType="prefix")
    if page is not None:
        params["page"] = page
    return f"{api}?{urllib.parse.urlencode(params, doseq=True)}"


def parse(body: bytes | None) -> dict[str, str]:
    out = {}
    for line in (body or b"").decode("utf-8", "replace").splitlines():
        try:
            rec = json.loads(line)
            out[rec["url"]] = rec["timestamp"]
        except (ValueError, KeyError):
            continue
    return out


def num_pages(api: str, domain: str) -> int:
    body = get_retry(query(api, domain, 1) + "&showNumPages=true")
    try:
        return max(1, int(json.loads(body)["pages"]))
    except Exception:
        return 1


def sample(api: str, domain: str, n: int, source: str, rng: random.Random, pages: int = 1):
    """Up to n URLs of ``domain``; reads ``pages`` random index pages to avoid alphabetical bias."""
    recs: dict[str, str] = {}
    total = num_pages(api, domain) if pages > 1 else 1
    for page in rng.sample(range(total), k=min(pages, total)):
        recs.update(parse(get_retry(query(api, domain, min(n * 5, 1000), page if total > 1 else None))))
    items = sorted(recs.items())
    rng.shuffle(items)
    # one page per host keeps a single big site from filling a platform's quota
    seen, picked = set(), []
    for url, ts in items:
        host = urllib.parse.urlsplit(url).hostname or ""
        key = url if domain == "sites.google.com" else host
        if domain in PLATFORMS and key in seen:
            continue
        seen.add(key)
        picked.append((source, domain, url, ts))
        if len(picked) >= n:
            break
    return picked


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--domains", type=int, default=800, help="Tranco top-N domains")
    ap.add_argument("--per-domain", type=int, default=20)
    ap.add_argument("--per-platform", type=int, default=300)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--out", default="data/raw/legit_urls_cc.csv")
    args = ap.parse_args()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        with out.open(newline="") as f:
            done = {r["domain"] for r in csv.DictReader(f)}

    api = latest_index()
    print(f"Common Crawl index: {api}", flush=True)
    platform_set = set(PLATFORMS)
    jobs = [("platform", d, args.per_platform, 2) for d in PLATFORMS if d not in done]
    jobs += [("tranco", d, args.per_domain, 1) for d in tranco_domains(args.domains)
             if d not in done and d not in platform_set]
    print(f"{len(jobs)} domains to fetch ({len(done)} already done)", flush=True)

    def run(job):
        t0 = time.time()
        rows = sample(api, job[1], job[2], job[0], random.Random(f"42-{job[1]}"), job[3])
        return job, rows, time.time() - t0

    new_file = not out.exists()
    rows_written = 0
    t_start = time.time()
    with out.open("a", newline="") as f, ThreadPoolExecutor(args.workers) as pool:
        w = csv.writer(f)
        if new_file:
            w.writerow(["source", "domain", "url", "timestamp"])
        futures = [pool.submit(run, j) for j in jobs]
        for i, fut in enumerate(as_completed(futures), 1):
            job, rows, secs = fut.result()
            w.writerows(rows)
            f.flush()
            rows_written += len(rows)
            mins = (time.time() - t_start) / 60
            print(f"[{i}/{len(jobs)}] {job[1]}: {len(rows)} URLs in {secs:.0f}s "
                  f"(total {rows_written} URLs, {mins:.1f} min)", flush=True)
    if rows_written == 0 and not done:
        sys.exit("No URLs fetched: check internet access to index.commoncrawl.org")


if __name__ == "__main__":
    main()
