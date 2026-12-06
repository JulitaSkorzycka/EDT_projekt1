"""Pobranie i przygotowanie zbioru treningowego (Amazon Reviews Polarity).

Uruchomienie:  python -m src.data_prep
"""
import requests
import pandas as pd

from .config import (RAW_DIR, TRAIN_FILE, TEST_FILE, AMAZON_TRAIN_URL,
                     AMAZON_TEST_URL, TRAIN_SAMPLE, TEST_SAMPLE, RANDOM_STATE)
from .preprocessing import join_title_content


def download(url, dest):
    if dest.exists():
        print(f"[=] {dest.name} już istnieje")
        return
    print(f"[↓] Pobieranie {url}")
    with requests.get(url, stream=True, timeout=60) as r:
        r.raise_for_status()
        with open(dest, "wb") as f:
            for chunk in r.iter_content(1 << 20):
                f.write(chunk)


def build_sample(src, n):
    df = pd.read_parquet(src)
    # próbkowanie warstwowe: tyle samo recenzji pozytywnych i negatywnych
    df = pd.concat([df[df.label == lab].sample(n // 2, random_state=RANDOM_STATE)
                    for lab in (0, 1)])
    df = df.sample(frac=1, random_state=RANDOM_STATE).reset_index(drop=True)
    df["text"] = [join_title_content(t, c) for t, c in zip(df.title, df.content)]
    return df[["text", "label"]]


def main():
    raw_train = RAW_DIR / "amazon_train0.parquet"
    raw_test = RAW_DIR / "amazon_test.parquet"
    download(AMAZON_TRAIN_URL, raw_train)
    download(AMAZON_TEST_URL, raw_test)

    train = build_sample(raw_train, TRAIN_SAMPLE)
    test = build_sample(raw_test, TEST_SAMPLE)
    train.to_parquet(TRAIN_FILE, index=False)
    test.to_parquet(TEST_FILE, index=False)
    print(f"[✓] train: {train.shape}, test: {test.shape}")
    print(train.label.value_counts())


if __name__ == "__main__":
    main()
