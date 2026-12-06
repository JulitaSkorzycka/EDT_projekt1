"""Ewaluacja modelu na danych pobranych z Internetu (App Store).

Recenzje z App Store mają ocenę w gwiazdkach, którą traktujemy jako etykietę
referencyjną: 1-2★ = negatywna, 4-5★ = pozytywna, 3★ = neutralna (pomijana
w metrykach binarnych). Pozwala to sprawdzić, jak model wytrenowany na
Amazonie przenosi się na inną domenę (transfer między domenami).

Uruchomienie:  python -m src.evaluate_live
"""
import json
from datetime import datetime

import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from sklearn.metrics import (accuracy_score, balanced_accuracy_score,
                             classification_report, confusion_matrix,
                             f1_score, roc_auc_score, ConfusionMatrixDisplay)

from .config import MODEL_FILE, LIVE_DIR, LIVE_METRICS_FILE, FIGURES_DIR
from .preprocessing import join_title_content, is_english
from .scraper import fetch_reviews

APPS = {
    324684580: "Spotify",
    389801252: "Instagram",
    570060128: "Duolingo",
    368677368: "Uber",
    363590051: "Netflix",
    297606951: "Amazon Shopping",
    835599320: "TikTok",
    284882215: "Facebook",
    553834731: "Candy Crush Saga",
    547702041: "Tinder",
}


def stars_to_label(r):
    return 1 if r >= 4 else (0 if r <= 2 else -1)


def collect(pages=10):
    frames = []
    for app_id, name in APPS.items():
        df = fetch_reviews(app_id, pages=pages)
        df["app"] = name
        print(f"    {name:<18} {len(df)} recenzji")
        frames.append(df)
    df = pd.concat(frames, ignore_index=True)
    out = LIVE_DIR / f"appstore_reviews_{datetime.now():%Y%m%d}.csv"
    df.to_csv(out, index=False)
    print(f"    zapisano {out.name} ({len(df)} wierszy)")
    return df


def main():
    print("[1] Pobieranie recenzji z App Store")
    df = collect()
    df["text"] = [join_title_content(t, c) for t, c in zip(df.title, df.content)]
    n_all = len(df)
    df = df[df.text.map(is_english)].copy()
    print(f"    po filtrze języka: {len(df)}/{n_all}")

    model = joblib.load(MODEL_FILE)
    df["p_pos"] = model.predict_proba(df.text)[:, 1]
    df["pred"] = (df.p_pos >= 0.5).astype(int)
    df["label"] = df.rating.map(stars_to_label)
    df.to_csv(LIVE_DIR / "appstore_predictions.csv", index=False)

    ev = df[df.label >= 0]
    y, p = ev.label, ev.pred
    metrics = {
        "date": datetime.now().isoformat(timespec="seconds"),
        "n_downloaded": int(n_all),
        "n_english": int(len(df)),
        "n_eval_binary": int(len(ev)),
        "n_neutral_3star": int((df.label == -1).sum()),
        "share_positive_true": float(y.mean()),
        "share_positive_pred": float(p.mean()),
        "accuracy": accuracy_score(y, p),
        "balanced_accuracy": balanced_accuracy_score(y, p),
        "f1_pos": f1_score(y, p),
        "f1_macro": f1_score(y, p, average="macro"),
        "roc_auc": roc_auc_score(y, ev.p_pos),
        "confusion_matrix": confusion_matrix(y, p).tolist(),
        "report": classification_report(y, p, target_names=["negatywny", "pozytywny"],
                                        output_dict=True),
        "per_app": {},
        "mean_p_pos_by_stars": df.groupby("rating").p_pos.mean().round(3).to_dict(),
    }
    for app, g in ev.groupby("app"):
        metrics["per_app"][app] = {
            "n": int(len(g)),
            "accuracy": accuracy_score(g.label, g.pred),
            "f1_macro": f1_score(g.label, g.pred, average="macro"),
            "true_pos_share": float(g.label.mean()),
            "pred_pos_share": float(g.pred.mean()),
            "avg_stars": float(df[df.app == app].rating.mean()),
        }
    metrics["mean_p_pos_by_stars"] = {str(k): v for k, v in
                                      metrics["mean_p_pos_by_stars"].items()}

    # błędne klasyfikacje do analizy jakościowej w sprawozdaniu
    wrong = ev[ev.label != ev.pred].copy()
    wrong["conf"] = (wrong.p_pos - 0.5).abs()
    metrics["examples_wrong"] = (wrong.sort_values("conf", ascending=False)
                                 .head(8)[["app", "rating", "p_pos", "text"]]
                                 .assign(text=lambda d: d.text.str.slice(0, 300))
                                 .to_dict("records"))
    LIVE_METRICS_FILE.write_text(json.dumps(metrics, indent=2, ensure_ascii=False,
                                            default=float))

    print(f"[2] accuracy={metrics['accuracy']:.4f}  "
          f"balanced_acc={metrics['balanced_accuracy']:.4f}  "
          f"F1_macro={metrics['f1_macro']:.4f}  AUC={metrics['roc_auc']:.4f}")

    # --- wykresy ---
    fig, ax = plt.subplots(figsize=(5, 4.5))
    ConfusionMatrixDisplay(confusion_matrix(y, p),
                           display_labels=["negatywny", "pozytywny"]).plot(
        ax=ax, cmap="Greens", values_format="d", colorbar=False)
    ax.set_title(f"Macierz pomyłek – App Store (n={len(ev)})")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "cm_live.png", dpi=150)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 4))
    data = [df[df.rating == s].p_pos for s in range(1, 6)]
    ax.boxplot(data, tick_labels=[f"{s}★" for s in range(1, 6)], showfliers=False)
    ax.axhline(0.5, color="grey", ls="--", lw=.8)
    ax.set_xlabel("Ocena w gwiazdkach (App Store)")
    ax.set_ylabel("P(pozytywny) wg modelu")
    ax.set_title("Prawdopodobieństwo sentymentu pozytywnego a liczba gwiazdek")
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "live_proba_vs_stars.png", dpi=150)
    plt.close(fig)

    pa = pd.DataFrame(metrics["per_app"]).T.sort_values("true_pos_share")
    fig, ax = plt.subplots(figsize=(8, 4.5))
    xs = range(len(pa))
    ax.bar([x - .2 for x in xs], pa.true_pos_share, .4, label="wg gwiazdek (4-5★)",
           color="#9bc1bc")
    ax.bar([x + .2 for x in xs], pa.pred_pos_share, .4, label="wg modelu",
           color="#2e86ab")
    ax.set_xticks(list(xs))
    ax.set_xticklabels(pa.index, rotation=35, ha="right")
    ax.set_ylabel("Udział opinii pozytywnych")
    ax.set_title("Udział opinii pozytywnych – rzeczywisty vs. przewidziany")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURES_DIR / "live_per_app.png", dpi=150)
    plt.close(fig)
    print(f"[3] Zapisano {LIVE_METRICS_FILE.name} i wykresy")


if __name__ == "__main__":
    main()
