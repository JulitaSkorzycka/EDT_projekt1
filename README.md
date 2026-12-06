# Inteligentny system monitorowania opinii (projekt EDT)

Aplikacja pobiera recenzje aplikacji mobilnych z **Apple App Store** (publiczne API:
iTunes Search API + Customer Reviews RSS/JSON), klasyfikuje ich sentyment
(pozytywny / negatywny) i prezentuje wyniki w GUI (Tkinter + matplotlib).

Model: **TF-IDF (1-2-gramy) + regresja logistyczna**, uczony na zbiorze
**Amazon Reviews Polarity** (Kaggle: *Amazon Reviews for Sentiment Analysis*),
próbka 200 000 recenzji.

| Zbiór | Accuracy | ROC-AUC |
|---|---|---|
| Test Amazon (50 000) | 0.928 | 0.978 |
| App Store, 10 aplikacji (3 945, etykieta z gwiazdek) | 0.871 | 0.937 |

## Uruchomienie

Wymagany jest Python 3.9+ z modułem `tkinter` (na macOS np. Python z python.org w `/Library/Frameworks/Python.framework/Versions/3.13/bin/python3`, ponieważ część instalacji z Homebrew nie zawiera `tkinter`).

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python app.py                  # GUI (model jest już wytrenowany)
```

Na macOS można też dwukrotnie kliknąć `uruchom.command` (automatycznie wyszuka Pythona z `tkinter`).

Odtworzenie całego potoku i testy:

```bash
.venv/bin/python -m src.data_prep        # pobranie zbioru Amazon (~380 MB) i próbkowanie
.venv/bin/python -m src.train            # EDA, porównanie NB/LR/SVM, zapis modelu
.venv/bin/python -m src.evaluate_live    # ewaluacja na recenzjach pobranych z App Store
.venv/bin/python build_report.py         # wygenerowanie Sprawozdanie_EDT.docx
.venv/bin/python -m pytest -q            # testy jednostkowe
```

## Struktura

- `app.py` – GUI
- `src/scraper.py` – pobieranie danych z App Store
- `src/preprocessing.py` – czyszczenie tekstu, filtr języka
- `src/data_prep.py`, `src/train.py`, `src/evaluate_live.py` – dane, trening, ewaluacja
- `models/` – wytrenowany model, `reports/` – metryki i wykresy, `data/` – dane
- `Sprawozdanie_EDT.docx` – sprawozdanie
