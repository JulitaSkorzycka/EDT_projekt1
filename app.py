"""Inteligentny system monitorowania opinii – aplikacja GUI (Tkinter).

Uruchomienie:  .venv/bin/python app.py
"""
import json
import queue
import threading
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import joblib
import matplotlib
matplotlib.use("TkAgg")
import numpy as np
import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from src.config import MODEL_FILE, METRICS_FILE, LIVE_METRICS_FILE, LIVE_DIR
from src.preprocessing import join_title_content, is_english, clean_text
from src.scraper import search_apps, fetch_reviews

POS_COLOR, NEG_COLOR = "#2e86ab", "#d1495b"
COUNTRIES = ["us", "gb", "ca", "au", "ie", "nz"]


class SentimentModel:
    """Opakowanie potoku TF-IDF + regresja logistyczna."""

    def __init__(self, path=MODEL_FILE):
        self.pipe = joblib.load(path)
        self.vec = self.pipe.named_steps["tfidf"]
        self.clf = self.pipe.named_steps["clf"]
        self.features = np.array(self.vec.get_feature_names_out())

    def predict_proba(self, texts):
        return self.pipe.predict_proba(list(texts))[:, 1]

    def explain(self, text, k=8):
        """Najbardziej wpływowe n-gramy w danym tekście (waga × tf-idf)."""
        x = self.vec.transform([text])
        idx = x.indices
        contrib = x.data * self.clf.coef_[0][idx]
        order = np.argsort(contrib)
        neg = [(self.features[idx[i]], contrib[i]) for i in order[:k] if contrib[i] < 0]
        pos = [(self.features[idx[i]], contrib[i]) for i in order[::-1][:k] if contrib[i] > 0]
        return pos, neg


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Inteligentny system monitorowania opinii – EDT")
        self.geometry("1280x820")
        self.minsize(1100, 700)
        try:
            self.model = SentimentModel()
        except FileNotFoundError:
            messagebox.showerror("Brak modelu",
                                 "Nie znaleziono modelu. Uruchom najpierw:\n"
                                 "python -m src.data_prep && python -m src.train")
            self.destroy()
            return
        self.q = queue.Queue()
        self.apps = []
        self.df = pd.DataFrame()

        style = ttk.Style(self)
        style.configure("Big.TLabel", font=("Helvetica", 20, "bold"))
        style.configure("Head.TLabel", font=("Helvetica", 13, "bold"))

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=6, pady=6)
        self._build_monitor_tab(nb)
        self._build_text_tab(nb)
        self._build_model_tab(nb)
        self.after(100, self._poll_queue)

    # ------------------------------------------------------------------ #
    # Zakładka 1: monitor App Store
    # ------------------------------------------------------------------ #
    def _build_monitor_tab(self, nb):
        tab = ttk.Frame(nb, padding=8)
        nb.add(tab, text="  Monitor opinii (App Store)  ")

        left = ttk.Frame(tab)
        left.pack(side="left", fill="y")
        ttk.Label(left, text="1. Wyszukaj aplikację", style="Head.TLabel").pack(anchor="w")
        row = ttk.Frame(left)
        row.pack(fill="x", pady=4)
        self.search_var = tk.StringVar(value="spotify")
        e = ttk.Entry(row, textvariable=self.search_var, width=22)
        e.pack(side="left")
        e.bind("<Return>", lambda _e: self.on_search())
        self.country_var = tk.StringVar(value="us")
        ttk.Combobox(row, textvariable=self.country_var, values=COUNTRIES,
                     width=4, state="readonly").pack(side="left", padx=4)
        self.search_btn = ttk.Button(row, text="Szukaj", command=self.on_search)
        self.search_btn.pack(side="left")

        self.app_list = tk.Listbox(left, width=42, height=14, exportselection=False)
        self.app_list.pack(fill="x", pady=4)
        self.app_list.bind("<Double-Button-1>", lambda _e: self.on_fetch())

        ttk.Label(left, text="2. Pobierz i analizuj", style="Head.TLabel").pack(anchor="w", pady=(10, 0))
        row2 = ttk.Frame(left)
        row2.pack(fill="x", pady=4)
        ttk.Label(row2, text="Liczba stron (×50):").pack(side="left")
        self.pages_var = tk.IntVar(value=4)
        ttk.Spinbox(row2, from_=1, to=10, textvariable=self.pages_var, width=4).pack(side="left", padx=4)
        self.en_only = tk.BooleanVar(value=True)
        ttk.Checkbutton(left, text="Tylko recenzje w języku angielskim",
                        variable=self.en_only).pack(anchor="w")
        self.fetch_btn = ttk.Button(left, text="Pobierz recenzje i analizuj sentyment",
                                    command=self.on_fetch)
        self.fetch_btn.pack(fill="x", pady=6)
        self.progress = ttk.Progressbar(left, mode="determinate")
        self.progress.pack(fill="x")
        self.status = ttk.Label(left, text="Gotowy.", wraplength=300)
        self.status.pack(anchor="w", pady=4)

        ttk.Label(left, text="Podsumowanie", style="Head.TLabel").pack(anchor="w", pady=(10, 0))
        self.summary = ttk.Label(left, text="—", justify="left", font=("Helvetica", 12))
        self.summary.pack(anchor="w")
        ttk.Button(left, text="Eksportuj wyniki do CSV",
                   command=self.on_export).pack(fill="x", side="bottom")

        right = ttk.Frame(tab)
        right.pack(side="left", fill="both", expand=True, padx=(10, 0))
        self.fig = Figure(figsize=(9, 3.2), dpi=90)
        self.canvas = FigureCanvasTkAgg(self.fig, master=right)
        self.canvas.get_tk_widget().pack(fill="x")
        self._draw_empty()

        frow = ttk.Frame(right)
        frow.pack(fill="x", pady=(6, 2))
        ttk.Label(frow, text="Filtr:").pack(side="left")
        self.filter_var = tk.StringVar(value="wszystkie")
        cb = ttk.Combobox(frow, textvariable=self.filter_var, state="readonly", width=24,
                          values=["wszystkie", "pozytywne", "negatywne",
                                  "niezgodne z gwiazdkami"])
        cb.pack(side="left", padx=4)
        cb.bind("<<ComboboxSelected>>", lambda _e: self._fill_table())
        ttk.Label(frow, text="(podwójne kliknięcie = pełna treść i wyjaśnienie)").pack(side="left", padx=8)

        cols = ("date", "stars", "sent", "p", "title")
        tv_frame = ttk.Frame(right)
        tv_frame.pack(fill="both", expand=True)
        self.tree = ttk.Treeview(tv_frame, columns=cols, show="headings")
        for c, h, w in [("date", "Data", 90), ("stars", "Ocena", 60),
                        ("sent", "Sentyment", 90), ("p", "P(poz.)", 70),
                        ("title", "Tytuł / treść", 600)]:
            self.tree.heading(c, text=h)
            self.tree.column(c, width=w, anchor="w" if c == "title" else "center")
        sb = ttk.Scrollbar(tv_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="left", fill="y")
        self.tree.tag_configure("pos", foreground=POS_COLOR)
        self.tree.tag_configure("neg", foreground=NEG_COLOR)
        self.tree.bind("<Double-Button-1>", self.on_review_details)

    def _draw_empty(self):
        self.fig.clear()
        ax = self.fig.add_subplot(111)
        ax.text(.5, .5, "Wybierz aplikację i pobierz recenzje", ha="center",
                va="center", fontsize=14, color="grey")
        ax.axis("off")
        self.canvas.draw()

    # --- akcje ---
    def on_search(self):
        term = self.search_var.get().strip()
        if not term:
            return
        self.search_btn.state(["disabled"])
        self.status.config(text=f"Szukam „{term}”…")
        self._run_bg(lambda: ("search", search_apps(term, self.country_var.get())))

    def on_fetch(self):
        sel = self.app_list.curselection()
        if not sel:
            messagebox.showinfo("Wybierz aplikację", "Najpierw wyszukaj i zaznacz aplikację.")
            return
        app = self.apps[sel[0]]
        pages = self.pages_var.get()
        country = self.country_var.get()
        self.fetch_btn.state(["disabled"])
        self.progress.config(maximum=pages, value=0)
        self.status.config(text=f"Pobieram recenzje: {app['name']}…")

        def job():
            df = fetch_reviews(app["app_id"], country=country, pages=pages,
                               progress=lambda p, n, k: self.q.put(("progress", (p, n, k))))
            if df.empty:
                return "fetched", (app, df)
            df["text"] = [join_title_content(t, c) for t, c in zip(df.title, df.content)]
            df["english"] = df.text.map(is_english)
            df["p_pos"] = self.model.predict_proba(df.text)
            df["pred"] = np.where(df.p_pos >= .5, "pozytywny", "negatywny")
            return "fetched", (app, df)

        self._run_bg(job)

    def _run_bg(self, fn):
        def wrapper():
            try:
                self.q.put(fn())
            except Exception as exc:  # błąd sieci itp.
                self.q.put(("error", str(exc)))
        threading.Thread(target=wrapper, daemon=True).start()

    def _poll_queue(self):
        try:
            while True:
                kind, payload = self.q.get_nowait()
                if kind == "search":
                    self.search_btn.state(["!disabled"])
                    self.apps = payload
                    self.app_list.delete(0, "end")
                    for a in payload:
                        r = f"{a['avg_rating']:.1f}★" if a["avg_rating"] else "–"
                        self.app_list.insert("end", f"{a['name']}  ({a['developer']}, {r})")
                    if payload:
                        self.app_list.selection_set(0)
                    self.status.config(text=f"Znaleziono {len(payload)} aplikacji. "
                                            "Zaznacz i kliknij „Pobierz”.")
                elif kind == "progress":
                    p, n, k = payload
                    self.progress.config(value=p)
                    self.status.config(text=f"Strona {p}/{n} – pobrano {k} recenzji")
                elif kind == "fetched":
                    self._on_fetched(*payload)
                elif kind == "error":
                    self.search_btn.state(["!disabled"])
                    self.fetch_btn.state(["!disabled"])
                    self.status.config(text="Błąd")
                    messagebox.showerror("Błąd", payload)
        except queue.Empty:
            pass
        self.after(100, self._poll_queue)

    def _on_fetched(self, app, df):
        self.fetch_btn.state(["!disabled"])
        if df.empty:
            self.status.config(text="Brak recenzji dla tej aplikacji / kraju.")
            return
        n_all = len(df)
        if self.en_only.get():
            df = df[df.english].copy()
        self.df = df.sort_values("date", ascending=False).reset_index(drop=True)
        self.current_app = app
        self.status.config(text=f"Przeanalizowano {len(df)} recenzji "
                                f"(pobrano {n_all}).")
        self._update_summary()
        self._draw_charts()
        self._fill_table()

    def _update_summary(self):
        df = self.df
        if df.empty:
            self.summary.config(text="Brak recenzji po filtrze języka.")
            return
        pos = (df.pred == "pozytywny").mean()
        binary = df[df.rating != 3]
        agree_str = (f"{((binary.rating >= 4) == (binary.pred == 'pozytywny')).mean():.1%}"
                     if not binary.empty else "brak ocen ≠ 3★")
        idx = 1 + 4 * df.p_pos.mean()           # indeks nastroju w skali 1–5
        self.summary.config(text=(
            f"Aplikacja: {self.current_app['name']}\n"
            f"Recenzji: {len(df)}\n"
            f"Pozytywne: {pos:.1%}   Negatywne: {1-pos:.1%}\n"
            f"Średnia ocena (★): {df.rating.mean():.2f}\n"
            f"Indeks nastroju modelu (1–5): {idx:.2f}\n"
            f"Zgodność z gwiazdkami*: {agree_str}\n"
            f"*bez ocen 3★, n={len(binary)}"))

    def _draw_charts(self):
        df = self.df
        self.fig.clear()
        if df.empty:
            self._draw_empty()
            return
        ax1, ax2, ax3 = (self.fig.add_subplot(1, 3, i) for i in (1, 2, 3))
        counts = df.pred.value_counts()
        ax1.pie([counts.get("pozytywny", 0), counts.get("negatywny", 0)],
                labels=["pozytywne", "negatywne"], colors=[POS_COLOR, NEG_COLOR],
                autopct="%1.0f%%", startangle=90, textprops={"fontsize": 9})
        ax1.set_title("Rozkład sentymentu", fontsize=10)

        # dobór kroku agregacji do zakresu czasu pobranych recenzji
        valid_dates = df.dropna(subset=["date"])
        if valid_dates.empty:
            ax2.text(.5, .5, "Brak poprawnych dat", ha="center", va="center", color="grey")
            ax2.axis("off")
        else:
            span = valid_dates.date.max() - valid_dates.date.min()
            freq, fname = (("2h", "2 h") if span < pd.Timedelta(days=2) else
                           ("12h", "12 h") if span < pd.Timedelta(days=10) else
                           ("D", "1 dzień") if span < pd.Timedelta(days=60) else
                           ("W", "tydzień"))
            ts = (valid_dates.set_index("date").p_pos.ge(.5)
                  .resample(freq).agg(["mean", "count"]))
            ts = ts[ts["count"] >= 3]               # pomijamy okna z <3 recenzjami
            if ts.empty:
                ax2.text(.5, .5, "Za mało recenzji\nw oknach czasowych",
                         ha="center", va="center", color="grey")
                ax2.set_title(f"Udział opinii pozytywnych [%] (okno {fname})", fontsize=10)
                ax2.axis("off")
            else:
                ax2.plot(ts.index, ts["mean"] * 100, marker="o", color=POS_COLOR, ms=3)
                ax2.set_ylim(0, 100)
                ax2.set_title(f"Udział opinii pozytywnych [%] (okno {fname})", fontsize=10)
                ax2.tick_params(axis="x", labelrotation=35, labelsize=7)
                ax2.tick_params(axis="y", labelsize=8)

        means = df.groupby("rating").p_pos.mean().reindex(range(1, 6))
        ax3.bar([f"{s}★" for s in range(1, 6)], means.fillna(0),
                color=[NEG_COLOR, NEG_COLOR, "#aaaaaa", POS_COLOR, POS_COLOR])
        ax3.set_ylim(0, 1)
        ax3.set_title("Średnie P(poz.) wg liczby gwiazdek", fontsize=10)
        ax3.tick_params(labelsize=8)
        self.fig.tight_layout()
        self.canvas.draw()

    def _fill_table(self):
        self.tree.delete(*self.tree.get_children())
        df = self.df
        if df.empty:
            return
        f = self.filter_var.get()
        if f == "pozytywne":
            df = df[df.pred == "pozytywny"]
        elif f == "negatywne":
            df = df[df.pred == "negatywny"]
        elif f.startswith("niezgodne"):
            df = df[(df.rating != 3) & ((df.rating >= 4) != (df.pred == "pozytywny"))]
        for i, r in df.iterrows():
            txt = f"{r.title} — {r.content}".replace("\n", " ")
            date_str = r.date.strftime("%Y-%m-%d") if pd.notna(r.date) else "–"
            self.tree.insert("", "end", iid=str(i), tags=("pos" if r.pred == "pozytywny" else "neg",),
                             values=(date_str, "★" * r.rating, r.pred,
                                     f"{r.p_pos:.2f}", txt[:160]))

    def on_review_details(self, _event):
        sel = self.tree.selection()
        if not sel:
            return
        r = self.df.loc[int(sel[0])]
        self._show_explanation(f"{r.title}\n\n{r.content}", r.text, r.p_pos,
                               extra=f"Ocena autora: {'★' * r.rating}  |  wersja {r.version}")

    def on_export(self):
        if self.df.empty:
            messagebox.showinfo("Brak danych", "Najpierw pobierz recenzje.")
            return
        raw_name = self.current_app["name"].split(":")[0]
        name = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in raw_name).strip("_") or "app"
        path = filedialog.asksaveasfilename(
            initialdir=str(LIVE_DIR), initialfile=f"wyniki_{name}.csv",
            defaultextension=".csv", filetypes=[("CSV", "*.csv")])
        if path:
            self.df.drop(columns=["english"]).to_csv(path, index=False)
            self.status.config(text=f"Zapisano: {path}")

    # ------------------------------------------------------------------ #
    # Zakładka 2: analiza własnego tekstu
    # ------------------------------------------------------------------ #
    def _build_text_tab(self, nb):
        tab = ttk.Frame(nb, padding=12)
        nb.add(tab, text="  Analiza własnego tekstu  ")
        ttk.Label(tab, text="Wpisz lub wklej opinię (w języku angielskim):",
                  style="Head.TLabel").pack(anchor="w")
        self.input_text = tk.Text(tab, height=8, wrap="word", font=("Helvetica", 13))
        self.input_text.pack(fill="x", pady=6)
        self.input_text.insert("1.0", "The app is great, but after the last update it "
                                      "keeps crashing and support never answers.")
        ttk.Button(tab, text="Analizuj sentyment", command=self.on_analyze_text).pack(anchor="w")
        self.text_result = ttk.Label(tab, text="", style="Big.TLabel")
        self.text_result.pack(anchor="w", pady=10)
        self.text_expl = ttk.Label(tab, text="", justify="left", font=("Courier", 12))
        self.text_expl.pack(anchor="w")

    def on_analyze_text(self):
        text = self.input_text.get("1.0", "end").strip()
        if not text:
            return
        p = float(self.model.predict_proba([text])[0])
        lab = "POZYTYWNY" if p >= .5 else "NEGATYWNY"
        self.text_result.config(text=f"Sentyment: {lab}   (P(pozytywny) = {p:.3f})",
                                foreground=POS_COLOR if p >= .5 else NEG_COLOR)
        self.text_expl.config(text=self._explanation_text(text))

    def _explanation_text(self, text):
        pos, neg = self.model.explain(text)
        lines = ["Tekst po przetworzeniu:", "  " + clean_text(text)[:110], "",
                 "Cechy przemawiające za POZYTYWNYM:"]
        lines += [f"  {w:<28} {c:+.3f}" for w, c in pos] or ["  –"]
        lines += ["", "Cechy przemawiające za NEGATYWNYM:"]
        lines += [f"  {w:<28} {c:+.3f}" for w, c in neg] or ["  –"]
        return "\n".join(lines)

    def _show_explanation(self, display, text, p, extra=""):
        win = tk.Toplevel(self)
        win.title("Szczegóły recenzji")
        win.geometry("760x560")
        lab = "POZYTYWNY" if p >= .5 else "NEGATYWNY"
        ttk.Label(win, text=f"Sentyment: {lab}  (P = {p:.3f})", style="Head.TLabel",
                  foreground=POS_COLOR if p >= .5 else NEG_COLOR).pack(anchor="w", padx=10, pady=6)
        if extra:
            ttk.Label(win, text=extra).pack(anchor="w", padx=10)
        t = tk.Text(win, height=10, wrap="word", font=("Helvetica", 12))
        t.insert("1.0", display)
        t.config(state="disabled")
        t.pack(fill="x", padx=10, pady=6)
        ttk.Label(win, text=self._explanation_text(text), justify="left",
                  font=("Courier", 11)).pack(anchor="w", padx=10)

    # ------------------------------------------------------------------ #
    # Zakładka 3: informacje o modelu
    # ------------------------------------------------------------------ #
    def _build_model_tab(self, nb):
        tab = ttk.Frame(nb, padding=12)
        nb.add(tab, text="  O modelu  ")
        lines = ["Model: TF-IDF (1-2-gramy) + regresja logistyczna",
                 "Dane treningowe: Amazon Reviews Polarity (200 000 recenzji, 50/50)",
                 "Dane do predykcji: Apple App Store (iTunes Search API + RSS JSON)", ""]
        if METRICS_FILE.exists():
            m = json.loads(METRICS_FILE.read_text())
            lines.append(f"Wyniki na zbiorze testowym Amazon (n={m['n_test']}):")
            for name, r in m["models"].items():
                lines.append(f"  {name:<26} accuracy={r['accuracy']:.4f}  "
                             f"F1={r['f1']:.4f}  ROC-AUC={r['roc_auc']:.4f}")
            lines.append("")
        if LIVE_METRICS_FILE.exists():
            m = json.loads(LIVE_METRICS_FILE.read_text())
            lines.append(f"Wyniki na recenzjach App Store ({m['date'][:10]}, "
                         f"n={m['n_eval_binary']}, etykieta z gwiazdek):")
            lines.append(f"  accuracy={m['accuracy']:.4f}  balanced acc="
                         f"{m['balanced_accuracy']:.4f}  F1 macro={m['f1_macro']:.4f}  "
                         f"ROC-AUC={m['roc_auc']:.4f}")
        ttk.Label(tab, text="\n".join(lines), justify="left",
                  font=("Courier", 12)).pack(anchor="w")


if __name__ == "__main__":
    app = App()
    if app.winfo_exists():
        app.mainloop()
