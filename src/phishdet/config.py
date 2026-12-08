from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
DATA_PROCESSED = ROOT / "data" / "processed"
MODELS = ROOT / "models"
REPORTS = ROOT / "reports"

PHISH_FILE = DATA_RAW / "phishtank_verified_online.csv"
LEGIT_FILE = DATA_RAW / "legit_urls.csv"  # public benign URL list
LEGIT_CC_FILE = DATA_RAW / "legit_urls_cc.csv"  # scripts/fetch_legit_urls.py
DATASET_FILE = DATA_PROCESSED / "urls.parquet"

SEED = 42
LEGIT_SAMPLE = 60_000  # legit URLs kept after cleaning (phishing: all)
TEST_SIZE = 0.3
TARGET_FPR = 0.01  # at most 1 legitimate page in 100 flagged
