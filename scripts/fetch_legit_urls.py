"""Build a fresh list of legitimate URLs: Tranco top domains -> real page URLs from Common Crawl.

    python scripts/fetch_legit_urls.py --domains 3000 --per-domain 20 --out data/raw/legit_urls_cc.csv

Needs internet access to tranco-list.eu and index.commoncrawl.org. Resumable: domains
already present in the output file are skipped. Takes roughly 30-60 minutes for 3000 domains.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import random
import time
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

TRANCO = "https://tranco-list.eu/top-1m.csv.zip"
COLLINFO = "https://index.commoncrawl.org/collinfo.json"
UA = {"User-Agent": "phishing-url-detector-dataset-builder/1.0"}


def get(url: str, timeout: int = 60) -> bytes:
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def tranco_domains(n: int, skip: int) -> list[str]:
    z = zipfile.ZipFile(io.BytesIO(get(TRANCO)))
    rows = csv.reader(io.TextIOWrapper(z.open(z.namelist()[0]), encoding="utf-8"))
    return [d for _, d in rows][skip : skip + n]


def latest_index() -> str:
    return json.loads(get(COLLINFO))[0]["cdx-api"]


def urls_for(api: str, domain: str, per_domain: int, seed: int) -> list[tuple[str, str]]:
    q = urllib.parse.urlencode(
        {"url": f"{domain}/*", "output": "json", "limit": per_domain * 10,
         "filter": ["status:200", "mime:text/html"], "fl": "url,timestamp"},
        doseq=True,
    )
    for attempt in range(4):
        try:
            lines = get(f"{api}?{q}").decode().splitlines()
            break
        except Exception:
            time.sleep(2 ** attempt * 3)
    else:
        return []
    recs = {json.loads(x)["url"]: json.loads(x)["timestamp"] for x in lines if x.strip()}
    items = list(recs.items())
    random.Random(seed).shuffle(items)
    return [(domain, u, ts) for u, ts in items[:per_domain]]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--domains", type=int, default=3000)
    ap.add_argument("--skip", type=int, default=0, help="skip the N highest-ranked domains")
    ap.add_argument("--per-domain", type=int, default=20)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--out", default="data/raw/legit_urls_cc.csv")
    args = ap.parse_args()

    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        with out.open() as f:
            done = {r["domain"] for r in csv.DictReader(f)}
    domains = [d for d in tranco_domains(args.domains, args.skip) if d not in done]
    api = latest_index()
    print(f"{len(domains)} domains to fetch from {api}")

    new_file = not out.exists()
    with out.open("a", newline="") as f, ThreadPoolExecutor(args.workers) as pool:
        w = csv.writer(f)
        if new_file:
            w.writerow(["domain", "url", "timestamp"])
        jobs = pool.map(lambda d: urls_for(api, d, args.per_domain, 42), domains)
        for i, rows in enumerate(jobs, 1):
            w.writerows(rows)
            if i % 50 == 0:
                f.flush()
                print(f"{i}/{len(domains)} domains")


if __name__ == "__main__":
    main()
