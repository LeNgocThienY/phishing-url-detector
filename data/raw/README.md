# Raw data (not committed)

| File | Source | Notes |
| --- | --- | --- |
| `phishtank_verified_online.csv` | [PhishTank](https://phishtank.org/developer_info.php) `online-valid.csv` | Snapshot of 2025-10-14, 49,615 verified phishing URLs with `submission_time` |
| `legit_urls_cc.csv` | `python scripts/fetch_legit_urls.py` | Tranco top domains, page URLs sampled from the latest Common Crawl index. Used when present |
| `legit_urls.csv` | Public benign URL list | URLs are stored as `https://www.<host>`; features use a canonical form without scheme and `www.` |
