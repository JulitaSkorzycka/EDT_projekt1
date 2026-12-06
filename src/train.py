"""Trening i porównanie modeli sentymentu na zbiorze Amazon Reviews.

Uruchomienie:  python -m src.train
Wyniki: models/sentiment_model.joblib, reports/metrics_offline.json,
        reports/figures/*.png
"""
import json
import time
from collections import Counter

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, f1_score, roc_auc_score,
                             roc_curve, ConfusionMatrixDisplay)
from sklearn.model_selection import train_test_split
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC

from .config import (TRAIN_FILE, TEST_FILE, MODEL_FILE, METRICS_FILE,
                     FIGURES_DIR, RANDOM_STATE)
from .preprocessing import clean_text

TOKEN_PATTERN = r"(?u)\b[a-z][a-z]+\b|[!?]"
LABELS = ["negatywny", "pozytywny"]


def make_vectorizer():
    return TfidfVectorizer(
        preprocessor=clean_text,
        token_pattern=TOKEN_PATTERN,
        ngram_range=(1, 2),      # bigramy łapią negacje: "not good"
        min_df=3,
        max_df=0.9,
        max_features=300_000,
        sublinear_tf=True,
        dtype=np.float32,
    )


def eda(train):
    """Eksploracyjna analiza zbioru treningowego."""
    stats = {}
    lens = train.text.str.split().str.len()
    stats["n_train"] = int(len(train))
    stats["mean_len_words"] = float(lens.mean())
    stats["median_len_words"] = float(lens.median())

    fig, ax = plt.subplots(figsize=(7, 4))
    for lab, name, col in [(0, "negatywne", "#d1495b"), (1, "pozytywne", "#2e86ab")]:
        ax.hist(lens[train.label == lab], bins=60, range=(0, 250), alpha=.6,
                label=name, color=col)
    ax.set_xlabel("Długość recenzji [słowa]")
    ax.set_ylabel("Liczba recenzji")
    ax.set_title("Rozkład długości recenzji – Amazon (trening)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "eda_length_hist.png", dpi=150)
    plt.close(fig)

    # najczęstsze słowa w klasach (bez słów funkcyjnych)
    from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS
    stop = set(ENGLISH_STOP_WORDS) - {"not", "no", "never"}
    sample = train.sample(30_000, random_state=RANDOM_STATE)
    fig, axes = plt.subplots(1, 2, figsize=(11, 5))
    for ax, lab, name, col in [(axes[0], 0, "negatywne", "#d1495b"),
                               (axes[1], 1, "pozytywne", "#2e86ab")]:
        cnt = Counter()
        for t in sample.text[sample.label == lab]:
            cnt.update(w for w in clean_text(t).split()
                       if len(w) > 2 and w not in stop)
        words, freqs = zip(*cnt.most_common(20))
        ax.barh(words[::-1], freqs[::-1], color=col)
        ax.set_title(f"Najczęstsze słowa – recenzje {name}")
        stats[f"top_words_{lab}"] = list(words)
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "eda_top_words.png", dpi=150)
    plt.close(fig)
    return stats


def tune_lr_c(X, y):
    """Dobór parametru regularyzacji C na zbiorze walidacyjnym (20% treningu)."""
    Xtr, Xval, ytr, yval = train_test_split(X, y, test_size=0.2,
                                            random_state=RANDOM_STATE, stratify=y)
    res = {}
    for C in (0.25, 0.5, 1, 2, 4, 8):
        clf = LogisticRegression(C=C, max_iter=1000, solver="liblinear")
        clf.fit(Xtr, ytr)
        res[C] = f1_score(yval, clf.predict(Xval))
        print(f"    C={C:<5} F1(val)={res[C]:.4f}")
    best = max(res, key=res.get)
    return best, res


def main():
    train = pd.read_parquet(TRAIN_FILE)
    test = pd.read_parquet(TEST_FILE)
    print(f"Train {train.shape}, test {test.shape}")

    print("[1] EDA")
    eda_stats = eda(train)

    print("[2] Wektoryzacja TF-IDF")
    t0 = time.time()
    vec = make_vectorizer()
    Xtr = vec.fit_transform(train.text)
    Xte = vec.transform(test.text)
    print(f"    słownik: {len(vec.vocabulary_)} cech, {time.time()-t0:.0f}s")

    print("[3] Dobór C dla regresji logistycznej")
    best_c, c_scores = tune_lr_c(Xtr, train.label.values)

    models = {
        "Multinomial Naive Bayes": MultinomialNB(alpha=0.1),
        "Regresja logistyczna": LogisticRegression(C=best_c, max_iter=1000,
                                                   solver="liblinear"),
        "Liniowy SVM": LinearSVC(C=0.5),
    }

    print("[4] Trening i ewaluacja modeli")
    results, fitted = {}, {}
    fig_roc, ax_roc = plt.subplots(figsize=(6, 5))
    for name, clf in models.items():
        t0 = time.time()
        clf.fit(Xtr, train.label)
        fit_s = time.time() - t0
        pred = clf.predict(Xte)
        score = (clf.predict_proba(Xte)[:, 1] if hasattr(clf, "predict_proba")
                 else clf.decision_function(Xte))
        auc = roc_auc_score(test.label, score)
        fpr, tpr, _ = roc_curve(test.label, score)
        ax_roc.plot(fpr, tpr, label=f"{name} (AUC={auc:.3f})")
        results[name] = {
            "accuracy": accuracy_score(test.label, pred),
            "f1": f1_score(test.label, pred),
            "f1_macro": f1_score(test.label, pred, average="macro"),
            "roc_auc": auc,
            "train_time_s": fit_s,
            "report": classification_report(test.label, pred,
                                            target_names=LABELS, output_dict=True),
        }
        fitted[name] = clf
        print(f"    {name:<25} acc={results[name]['accuracy']:.4f} "
              f"F1={results[name]['f1']:.4f} AUC={auc:.4f} ({fit_s:.1f}s)")
    ax_roc.plot([0, 1], [0, 1], "k--", lw=.8)
    ax_roc.set_xlabel("False Positive Rate")
    ax_roc.set_ylabel("True Positive Rate")
    ax_roc.set_title("Krzywe ROC – zbiór testowy Amazon")
    ax_roc.legend(loc="lower right")
    fig_roc.tight_layout()
    fig_roc.savefig(FIGURES_DIR / "roc_offline.png", dpi=150)
    plt.close(fig_roc)

    # Do aplikacji wybieramy regresję logistyczną: wyniki porównywalne z SVM,
    # a dodatkowo zwraca kalibrowane prawdopodobieństwo (pewność predykcji).
    chosen = "Regresja logistyczna"
    clf = fitted[chosen]
    pred = clf.predict(Xte)
    cm = confusion_matrix(test.label, pred)
    disp = ConfusionMatrixDisplay(cm, display_labels=LABELS)
    fig, ax = plt.subplots(figsize=(5, 4.5))
    disp.plot(ax=ax, cmap="Blues", values_format="d", colorbar=False)
    ax.set_title(f"Macierz pomyłek – {chosen}\n(test Amazon, n={len(test)})")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "cm_offline.png", dpi=150)
    plt.close(fig)

    # najważniejsze cechy (współczynniki regresji logistycznej)
    names = np.array(vec.get_feature_names_out())
    coef = clf.coef_[0]
    top_pos = np.argsort(coef)[-20:]
    top_neg = np.argsort(coef)[:20]
    fig, ax = plt.subplots(figsize=(8, 7))
    idx = np.concatenate([top_neg, top_pos])
    ax.barh(names[idx], coef[idx],
            color=["#d1495b"] * 20 + ["#2e86ab"] * 20)
    ax.set_title("Najsilniejsze cechy (n-gramy) – współczynniki regresji logistycznej")
    ax.set_xlabel("Waga cechy")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "top_features.png", dpi=150)
    plt.close(fig)

    # zapis pełnego potoku: preprocessing + TF-IDF + klasyfikator
    pipe = Pipeline([("tfidf", vec), ("clf", clf)])
    joblib.dump(pipe, MODEL_FILE, compress=3)
    print(f"[5] Zapisano model: {MODEL_FILE}")

    metrics = {
        "eda": eda_stats,
        "n_test": int(len(test)),
        "vocabulary_size": int(len(vec.vocabulary_)),
        "lr_c_search": {str(k): v for k, v in c_scores.items()},
        "lr_best_c": best_c,
        "chosen_model": chosen,
        "confusion_matrix": cm.tolist(),
        "models": results,
        "top_features_pos": names[top_pos][::-1].tolist(),
        "top_features_neg": names[top_neg].tolist(),
    }
    METRICS_FILE.write_text(json.dumps(metrics, indent=2, ensure_ascii=False))
    print(f"    Metryki: {METRICS_FILE}")


if __name__ == "__main__":
    main()
