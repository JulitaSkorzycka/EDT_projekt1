"""Wspólna konfiguracja projektu (ścieżki, parametry)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DATA_DIR = ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
LIVE_DIR = DATA_DIR / "live"
MODELS_DIR = ROOT / "models"
REPORTS_DIR = ROOT / "reports"
FIGURES_DIR = REPORTS_DIR / "figures"

TRAIN_FILE = DATA_DIR / "amazon_train_sample.parquet"
TEST_FILE = DATA_DIR / "amazon_test_sample.parquet"
MODEL_FILE = MODELS_DIR / "sentiment_model.joblib"
METRICS_FILE = REPORTS_DIR / "metrics_offline.json"
LIVE_METRICS_FILE = REPORTS_DIR / "metrics_live.json"

# Zbiór Amazon Reviews Polarity (Zhang et al., 2015) - ten sam zbiór jest
# publikowany na Kaggle jako "Amazon Reviews for Sentiment Analysis".
HF_BASE = "https://huggingface.co/api/datasets/fancyzhx/amazon_polarity/parquet/amazon_polarity"
AMAZON_TRAIN_URL = f"{HF_BASE}/train/0.parquet"
AMAZON_TEST_URL = f"{HF_BASE}/test/0.parquet"

TRAIN_SAMPLE = 200_000
TEST_SAMPLE = 50_000
RANDOM_STATE = 42

for _d in (RAW_DIR, LIVE_DIR, MODELS_DIR, FIGURES_DIR):
    _d.mkdir(parents=True, exist_ok=True)
