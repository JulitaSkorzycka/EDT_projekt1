"""Generuje sprawozdanie (Sprawozdanie_EDT.docx) na podstawie wyników projektu.

Uruchomienie:  .venv/bin/python build_report.py
"""
import json
from datetime import date

import pandas as pd
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.shared import Cm, Pt, RGBColor

from src.config import ROOT, METRICS_FILE, LIVE_METRICS_FILE, FIGURES_DIR, LIVE_DIR

OUT = ROOT / "Sprawozdanie_EDT.docx"
off = json.loads(METRICS_FILE.read_text())
live = json.loads(LIVE_METRICS_FILE.read_text())
pred = pd.read_csv(LIVE_DIR / "appstore_predictions.csv")
train = pd.read_parquet(ROOT / "data" / "amazon_train_sample.parquet")

doc = Document()
st = doc.styles["Normal"]
st.font.name = "Calibri"
st.font.size = Pt(11)
for s in doc.sections:
    s.left_margin = s.right_margin = Cm(2.5)
    s.top_margin = s.bottom_margin = Cm(2.2)

fig_no = [0]
tab_no = [0]


def pct(x, d=1):
    return f"{100 * x:.{d}f}%".replace(".", ",")


def num(x, d=4):
    return f"{x:.{d}f}".replace(".", ",")


def para(text, bold=False, italic=False, align=None, size=None, space_after=6):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.bold, r.italic = bold, italic
    if size:
        r.font.size = Pt(size)
    if align:
        p.alignment = align
    else:
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.space_after = Pt(space_after)
    return p


def bullets(items, style="List Bullet"):
    for it in items:
        p = doc.add_paragraph(style=style)
        if isinstance(it, tuple):
            p.add_run(it[0]).bold = True
            p.add_run(it[1])
        else:
            p.add_run(it)


def code(text):
    p = doc.add_paragraph()
    r = p.add_run(text)
    r.font.name = "Courier New"
    r.font.size = Pt(9)
    p.paragraph_format.left_indent = Cm(0.8)
    return p


def figure(fname, caption, width=15):
    doc.add_picture(str(FIGURES_DIR / fname), width=Cm(width))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    fig_no[0] += 1
    p = para(f"Rys. {fig_no[0]}. {caption}", italic=True,
             align=WD_ALIGN_PARAGRAPH.CENTER, size=9)
    return fig_no[0]


def table(header, rows, caption, widths=None):
    tab_no[0] += 1
    para(f"Tabela {tab_no[0]}. {caption}", italic=True, size=9, space_after=2,
         align=WD_ALIGN_PARAGRAPH.LEFT)
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Light Grid Accent 1"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, h in enumerate(header):
        t.rows[0].cells[i].text = h
        t.rows[0].cells[i].paragraphs[0].runs[0].bold = True
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = str(v)
    for row in t.rows:
        for c in row.cells:
            for p in c.paragraphs:
                for r in p.runs:
                    r.font.size = Pt(9.5)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph()
    return tab_no[0]


def placeholder(text):
    p = para(f"[ {text} ]", italic=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    p.runs[0].font.color.rgb = RGBColor(0xC0, 0x30, 0x30)


# ======================================================================
# Strona tytułowa
# ======================================================================
for _ in range(4):
    doc.add_paragraph()
para("Eksploracja danych tekstowych", bold=True, size=16, align=WD_ALIGN_PARAGRAPH.CENTER)
para("Projekt zaliczeniowy", size=13, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=30)
para("Inteligentny system monitorowania opinii", bold=True, size=22,
     align=WD_ALIGN_PARAGRAPH.CENTER)
para("Analiza sentymentu recenzji aplikacji mobilnych pobieranych z Apple App Store "
     "z wykorzystaniem modelu uczonego na zbiorze Amazon Reviews",
     italic=True, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=60)
for line in ["Autor: ............................................",
             "Nr albumu: ......................................",
             "Kierunek / grupa: ...............................",
             "Prowadzący: .....................................",
             f"Data: {date.today():%d.%m.%Y}"]:
    para(line, size=12, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=4)
doc.add_page_break()

# ======================================================================
# Spis treści (pole Worda – aktualizuje się po otwarciu: F9)
# ======================================================================
doc.add_heading("Spis treści", level=1)
p = doc.add_paragraph()
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
r = p.add_run()
for tag, attr in [("w:fldChar", {"w:fldCharType": "begin"}),
                  ("w:instrText", None),
                  ("w:fldChar", {"w:fldCharType": "separate"})]:
    el = OxmlElement(tag)
    if attr:
        for k, v in attr.items():
            el.set(qn(k), v)
    else:
        el.set(qn("xml:space"), "preserve")
        el.text = 'TOC \\o "1-2" \\h \\z \\u'
    r._r.append(el)
r2 = p.add_run("Kliknij prawym przyciskiem → „Aktualizuj pole”, aby wygenerować spis treści.")
r2.italic = True
el = OxmlElement("w:fldChar")
el.set(qn("w:fldCharType"), "end")
r2._r.append(el)
doc.add_page_break()

# ======================================================================
# 1. Wstęp
# ======================================================================
doc.add_heading("1. Wstęp i cel projektu", level=1)
para("Opinie publikowane w Internecie – recenzje produktów, komentarze w mediach "
     "społecznościowych czy oceny aplikacji – są cennym źródłem informacji o odbiorze "
     "produktu przez klientów. Ich ręczna analiza jest jednak niemożliwa przy dużej skali: "
     "popularne aplikacje mobilne otrzymują setki recenzji dziennie. Celem projektu było "
     "zbudowanie aplikacji, która automatycznie pobiera takie opinie z Internetu, ocenia "
     "ich wydźwięk (sentyment pozytywny lub negatywny) i prezentuje wyniki w prostym "
     "graficznym interfejsie użytkownika.")
para("Zrealizowany system spełnia wymagania projektu w następujący sposób:")
table(["Wymaganie", "Realizacja"], [
    ["Pobieranie tekstów z Internetu (API / scraping)",
     "Publiczne API Apple: iTunes Search API (wyszukiwanie aplikacji) oraz kanał "
     "Customer Reviews RSS w formacie JSON (recenzje) – moduł src/scraper.py"],
    ["Automatyczna analiza sentymentu (poz./neg.)",
     "Model TF-IDF (unigramy i bigramy) + regresja logistyczna, zwracający klasę "
     "i prawdopodobieństwo – src/train.py"],
    ["Prosty GUI", "Aplikacja okienkowa Tkinter z wykresami matplotlib – app.py"],
    ["Dowolne źródło danych", "Recenzje aplikacji mobilnych w Apple App Store"],
    ["Model trenowany na danych zgromadzonych wcześniej",
     f"Amazon Reviews Polarity (benchmark z Kaggle: „Amazon Reviews for Sentiment Analysis”, "
     f"pobrany w formacie Parquet z Hugging Face), próbka {off['eda']['n_train']:,} recenzji".replace(",", " ")],
    ["Dane do predykcji z Internetu",
     "Recenzje pobierane na żądanie z App Store w momencie analizy"],
    ["Spójność zbiorów treningowego i predykcyjnego",
     "Oba zbiory to anglojęzyczne recenzje konsumenckie o strukturze tytuł + treść "
     "z oceną gwiazdkową – szczegóły w rozdz. 3.3"],
], "Mapowanie wymagań projektu na elementy rozwiązania.", widths=[5.5, 10.5])

# ======================================================================
# 2. Architektura
# ======================================================================
doc.add_heading("2. Architektura systemu", level=1)
para("System składa się z dwóch ścieżek przetwarzania: ścieżki uczenia (wykonywanej "
     "jednorazowo, offline) oraz ścieżki predykcji (wykonywanej przy każdym użyciu "
     "aplikacji). Kluczowe jest to, że obie ścieżki korzystają z tej samej funkcji "
     "przetwarzania wstępnego i tego samego, zapisanego na dysku wektoryzatora TF-IDF – "
     "zapisany obiekt Pipeline zawiera cały potok, co eliminuje ryzyko rozbieżności "
     "między treningiem a predykcją.")
code("ŚCIEŻKA UCZENIA (offline)\n"
     "  Amazon Reviews Polarity ──► data_prep.py (próbkowanie, tytuł+treść)\n"
     "        ──► preprocessing.clean_text ──► TF-IDF (1-2-gramy)\n"
     "        ──► porównanie NB / LR / SVM ──► models/sentiment_model.joblib\n"
     "\n"
     "ŚCIEŻKA PREDYKCJI (online, w GUI)\n"
     "  Użytkownik wpisuje nazwę aplikacji ──► iTunes Search API (lista aplikacji)\n"
     "        ──► Customer Reviews RSS/JSON (do 500 najnowszych recenzji)\n"
     "        ──► filtr języka ──► sentiment_model.joblib ──► P(pozytywny)\n"
     "        ──► statystyki, wykresy, tabela, wyjaśnienie predykcji, eksport CSV")
para("Struktura katalogu projektu:")
code("EDT/\n"
     "├── app.py                  – aplikacja GUI (punkt wejścia)\n"
     "├── build_report.py         – generator niniejszego sprawozdania\n"
     "├── uruchom.command         – uruchomienie GUI dwuklikiem (macOS)\n"
     "├── requirements.txt, README.md\n"
     "├── src/\n"
     "│   ├── config.py           – ścieżki i parametry\n"
     "│   ├── preprocessing.py    – czyszczenie tekstu, filtr języka\n"
     "│   ├── data_prep.py        – pobranie i próbkowanie zbioru Amazon\n"
     "│   ├── scraper.py          – klient API App Store\n"
     "│   ├── train.py            – EDA, trening, porównanie modeli\n"
     "│   └── evaluate_live.py    – ewaluacja na danych z Internetu\n"
     "├── data/                   – próbki treningowe, pobrane recenzje (CSV)\n"
     "├── models/                 – zapisany model\n"
     "└── reports/                – metryki (JSON) i wykresy (PNG)")

# ======================================================================
# 3. Dane
# ======================================================================
doc.add_heading("3. Dane", level=1)
doc.add_heading("3.1. Zbiór treningowy – Amazon Reviews Polarity", level=2)
para("Do uczenia modelu wykorzystano zbiór Amazon Reviews Polarity (Zhang, Zhao, LeCun, "
     "2015), dostępny m.in. na platformie Kaggle jako „Amazon Reviews for Sentiment "
     "Analysis” oraz w repozytorium Hugging Face (fancyzhx/amazon_polarity). Zbiór "
     "zawiera 3,6 mln recenzji treningowych i 400 tys. testowych. Każda recenzja ma "
     "tytuł, treść oraz etykietę: recenzje z oceną 1–2★ oznaczono jako negatywne, "
     "a 4–5★ jako pozytywne (recenzje 3★ zostały przez autorów zbioru pominięte).")
para(f"Ze względu na czas obliczeń wylosowano warstwowo {off['eda']['n_train']:,} "
     f"recenzji treningowych (po 50% każdej klasy) z pierwszego fragmentu zbioru "
     f"treningowego oraz {off['n_test']:,} recenzji ze zbioru testowego. Średnia długość "
     f"recenzji wynosi {off['eda']['mean_len_words']:.0f} słów "
     f"(mediana {off['eda']['median_len_words']:.0f}).".replace(",", " "))
figure("eda_length_hist.png", "Rozkład długości recenzji w zbiorze treningowym.", 13)
figure("eda_top_words.png", "Najczęstsze słowa (bez słów funkcyjnych) w recenzjach "
       "negatywnych i pozytywnych.", 16)
para("Analiza najczęstszych słów pokazuje, że wiele z nich występuje w obu klasach "
     "(„book”, „movie”, „like”, „good”), a słowo „not” jest najczęstsze w obu "
     "grupach. Oznacza to, że pojedyncze słowa niosą ograniczoną informację, a istotny "
     "jest kontekst – dlatego w reprezentacji tekstu wykorzystano bigramy (np. „not good”, "
     "„not worth”), a słów przeczących nie usuwano jako stop-words.")

doc.add_heading("3.2. Dane do predykcji – recenzje z Apple App Store", level=2)
para("Dane do predykcji pobierane są z Internetu w momencie użycia aplikacji, "
     "z wykorzystaniem dwóch publicznych interfejsów Apple niewymagających klucza API:")
bullets([
    ("iTunes Search API", " – https://itunes.apple.com/search?term=<nazwa>&entity=software "
     "– zwraca listę aplikacji (identyfikator, nazwa, wydawca, średnia ocena)."),
    ("Customer Reviews RSS (JSON)", " – https://itunes.apple.com/<kraj>/rss/customerreviews/"
     "page=<n>/id=<id>/sortby=mostrecent/json – zwraca najnowsze recenzje (50 na stronę, "
     "maksymalnie 10 stron). Dla każdej recenzji dostępne są: autor, data, ocena 1–5★, "
     "wersja aplikacji, tytuł i treść."),
])
para("Moduł scraper.py parsuje odpowiedź JSON do ramki danych pandas, usuwa duplikaty "
     "i stosuje krótkie opóźnienie między zapytaniami, aby nie obciążać serwera. "
     "Ponieważ w sklepie amerykańskim część recenzji pisana jest w innych językach "
     "(głównie po hiszpańsku), zastosowano prosty heurystyczny filtr języka oparty na "
     "udziale popularnych angielskich słów – model uczony na tekstach angielskich nie "
     "powinien oceniać tekstów w innym języku.")
n_dl, n_en = live["n_downloaded"], live["n_english"]
para(f"Na potrzeby ewaluacji (rozdz. 6) pobrano {n_dl} recenzji dziesięciu popularnych "
     f"aplikacji (po 500 na aplikację); filtr języka zachował {n_en} z nich "
     f"({pct(n_en / n_dl)}).")

doc.add_heading("3.3. Spójność zbiorów", level=2)
plen = pred.text.str.split().str.len()
tlen = train.text.str.split().str.len()
table(["Cecha", "Amazon Reviews (trening)", "App Store (predykcja)"], [
    ["Rodzaj tekstu", "recenzja konsumencka produktu", "recenzja konsumencka aplikacji"],
    ["Język", "angielski", "angielski (sklep US, filtr języka)"],
    ["Struktura", "tytuł + treść", "tytuł + treść"],
    ["Ocena autora", "1–5★ (przekształcona na etykietę)", "1–5★ (dostępna w danych)"],
    ["Definicja etykiety", "1–2★ neg., 4–5★ poz.", "1–2★ neg., 4–5★ poz. (do ewaluacji)"],
    ["Średnia / mediana długości [słowa]",
     f"{tlen.mean():.0f} / {tlen.median():.0f}", f"{plen.mean():.0f} / {plen.median():.0f}"],
    ["Charakterystyczne cechy", "dłuższe, staranniejsze teksty",
     "krótsze, potoczne, emoji, wielkie litery"],
], "Porównanie zbioru treningowego i zbioru danych do predykcji.", widths=[4.5, 5.5, 6])
para("Oba zbiory mają tę samą strukturę (tytuł + treść + ocena gwiazdkowa) i ten sam "
     "charakter (subiektywna opinia klienta o produkcie, który kupił lub używa), a "
     "etykiety definiowane są identycznie na podstawie liczby gwiazdek. Różnią się "
     "domeną (książki, filmy, elektronika vs. aplikacje mobilne) oraz stylem – recenzje "
     "aplikacji są ok. 2× krótsze i bardziej potoczne. Aby ograniczyć wpływ różnic, "
     "w przetwarzaniu wstępnym zamieniono najczęstsze emoji na słowa o tym samym "
     "wydźwięku (np. 😍 → „love”, 👎 → „bad”), gdyż w zbiorze Amazon emoji nie występują. "
     "Wpływ przesunięcia domeny zmierzono empirycznie w rozdz. 6.")

# ======================================================================
# 4. Przetwarzanie i reprezentacja
# ======================================================================
doc.add_heading("4. Przetwarzanie wstępne i reprezentacja tekstu", level=1)
doc.add_heading("4.1. Przetwarzanie wstępne", level=2)
para("Funkcja clean_text (src/preprocessing.py) wykonuje kolejno następujące kroki:")
bullets([
    "dekodowanie encji HTML (&amp; → &) i usunięcie znaczników HTML oraz adresów URL,",
    "zamiana wybranych emoji na słowa niosące sentyment,",
    "zamiana na małe litery i ujednolicenie apostrofów (’ → '),",
    "rozwinięcie form skróconych: „don't” → „do not”, „can't” → „can not”, "
    "„I'm” → „I am” – dzięki temu negacja zawsze ma postać tokenu „not”,",
    "usunięcie cyfr i znaków innych niż litery, z wyjątkiem „!” i „?”, które "
    "zachowano jako osobne tokeny (wykrzykniki wzmacniają emocje),",
    "skrócenie wydłużonych znaków: „sooooo” → „soo”, „!!!!!” → „!!”,",
    "normalizacja białych znaków.",
], style="List Number")
para("Celowo nie zastosowano usuwania stop-words ani stemmingu. Lista stop-words "
     "zawiera słowa przeczące („not”, „no”), kluczowe dla sentymentu, a stemming "
     "łączy słowa o różnym wydźwięku (np. „disappointing” i „disappointed” mają inne "
     "wagi), zaś przy 200 tys. dokumentów rzadkie formy fleksyjne nie stanowią problemu. "
     "Przykład działania:")
from src.preprocessing import clean_text as _ct
_ex = "Don't download!!! It's sooooo SLOW 👎 https://apple.com"
code(f'WEJŚCIE : "{_ex}"\nWYJŚCIE : "{_ct(_ex)}"')

doc.add_heading("4.2. Reprezentacja TF-IDF", level=2)
para("Teksty reprezentowano w modelu przestrzeni wektorowej z ważeniem TF-IDF "
     "(TfidfVectorizer z biblioteki scikit-learn) z parametrami:")
bullets([
    ("ngram_range=(1, 2)", " – unigramy i bigramy; bigramy uchwytują negacje i "
     "frazy („not worth”, „highly recommend”, „waste of”),"),
    ("min_df=3, max_df=0.9", " – pominięcie n-gramów skrajnie rzadkich (literówki) "
     "i występujących w ponad 90% dokumentów,"),
    ("max_features=300 000", " – ograniczenie słownika do najczęstszych n-gramów,"),
    ("sublinear_tf=True", " – waga tf zastąpiona przez 1 + log(tf), co zmniejsza "
     "wpływ wielokrotnych powtórzeń słowa,"),
    ("token_pattern", " – tokeny złożone z co najmniej 2 liter oraz znaki „!” i „?”."),
])
para(f"Wynikowy słownik zawiera {off['vocabulary_size']:,} cech; macierz dokument–cecha "
     f"jest rzadka, co pozwala na trening modeli liniowych w ciągu kilku sekund."
     .replace(",", " "))

# ======================================================================
# 5. Modele
# ======================================================================
doc.add_heading("5. Modele i wyniki na zbiorze testowym Amazon", level=1)
doc.add_heading("5.1. Porównywane klasyfikatory", level=2)
bullets([
    ("Multinomial Naive Bayes", " (α = 0,1) – klasyczny probabilistyczny model "
     "bazowy dla klasyfikacji tekstu,"),
    ("Regresja logistyczna", f" (solver liblinear, C = {off['lr_best_c']}) – model "
     "liniowy zwracający kalibrowane prawdopodobieństwo klasy,"),
    ("Liniowy SVM", " (LinearSVC, C = 0,5) – maksymalizujący margines klasyfikator liniowy."),
])
para("Parametr regularyzacji C regresji logistycznej dobrano na zbiorze walidacyjnym "
     "(20% danych treningowych, podział warstwowy); dla pozostałych dwóch klasyfikatorów "
     "przyjęto ustalone parametry bazowe (NB α = 0,1; LinearSVC C = 0,5):")
table(["C"] + list(off["lr_c_search"].keys()),
      [["F1 (walidacja)"] + [num(v) for v in off["lr_c_search"].values()]],
      "Dobór parametru C regresji logistycznej.")
para(f"Wynik rośnie wraz z osłabianiem regularyzacji aż do nasycenia (na granicy siatki "
     f"wybrano C = {off['lr_best_c']}).")

doc.add_heading("5.2. Wyniki", level=2)
rows = []
for name, r in off["models"].items():
    rows.append([name, num(r["accuracy"]), num(r["f1"]), num(r["f1_macro"]),
                 num(r["roc_auc"]), f"{r['train_time_s']:.1f}".replace(".", ",")])
table(["Model", "Accuracy", "F1 (poz.)", "F1 macro", "ROC-AUC", "Czas uczenia [s]"],
      rows, f"Wyniki na zbiorze testowym Amazon (n = {off['n_test']} recenzji).")
figure("roc_offline.png", "Krzywe ROC porównywanych modeli.", 11)
lr = off["models"]["Regresja logistyczna"]
svm = off["models"]["Liniowy SVM"]
para(f"Modele liniowe (regresja logistyczna i SVM) osiągnęły praktycznie identyczne "
     f"wyniki (accuracy {pct(lr['accuracy'], 2)} vs {pct(svm['accuracy'], 2)}), wyraźnie "
     f"lepsze od Naive Bayes. Do aplikacji wybrano regresję logistyczną, ponieważ – "
     f"w przeciwieństwie do SVM – zwraca prawdopodobieństwo klasy (dobrze skalibrowane "
     f"na rozkładzie treningowym Amazon), które w GUI służy jako miara pewności predykcji "
     f"oraz do budowy indeksu nastroju. Dodatkowo jej współczynniki są łatwe do interpretacji.")
cm = off["confusion_matrix"]
figure("cm_offline.png", "Macierz pomyłek regresji logistycznej – test Amazon.", 9)
para(f"Błędy rozkładają się symetrycznie: {cm[0][1]} recenzji negatywnych "
     f"sklasyfikowano jako pozytywne i {cm[1][0]} pozytywnych jako negatywne – model nie "
     f"faworyzuje żadnej klasy.")

doc.add_heading("5.3. Interpretacja modelu", level=2)
figure("top_features.png", "N-gramy o największych dodatnich (niebieskie) i ujemnych "
       "(czerwone) wagach w regresji logistycznej.", 14)
para("Najsilniejsze cechy pozytywne to m.in. „" + "”, „".join(off["top_features_pos"][:8]) +
     "”, a negatywne – „" + "”, „".join(off["top_features_neg"][:8]) + "”. "
     "Model nauczył się poprawnie obsługiwać negację: bigramy „not disappointed” i "
     "„not bad” mają silnie dodatnie wagi, mimo że „disappointed” i „bad” są silnie "
     "negatywne. Widać też artefakty domeny Amazon – frazy „four stars” / „two stars” "
     "(automatyczne tytuły recenzji) oraz „is must” (np. „this book is a must read”).")

# ======================================================================
# 6. Ewaluacja na danych z Internetu
# ======================================================================
doc.add_heading("6. Ewaluacja na danych pobranych z Internetu", level=1)
para("Dobre wyniki na zbiorze testowym Amazon nie gwarantują skuteczności na danych "
     "z innego źródła. Ponieważ recenzje w App Store mają ocenę gwiazdkową, możliwa jest "
     "obiektywna ocena modelu na rzeczywistych danych pobranych z Internetu – przy "
     "zastosowaniu tej samej reguły etykietowania co w zbiorze Amazon (1–2★ negatywne, "
     "4–5★ pozytywne, 3★ pominięte). Skrypt src/evaluate_live.py pobrał po 500 "
     "najnowszych recenzji dziesięciu aplikacji "
     f"({live['date'][:10]}).")
table(["Miara", "Wartość"], [
    ["Pobrane recenzje / po filtrze języka", f"{live['n_downloaded']} / {live['n_english']}"],
    ["Recenzje neutralne 3★ (pominięte)", live["n_neutral_3star"]],
    ["Recenzje użyte w ewaluacji", live["n_eval_binary"]],
    ["Udział pozytywnych – wg gwiazdek / wg modelu",
     f"{pct(live['share_positive_true'])} / {pct(live['share_positive_pred'])}"],
    ["Accuracy", num(live["accuracy"])],
    ["Balanced accuracy", num(live["balanced_accuracy"])],
    ["F1 macro", num(live["f1_macro"])],
    ["ROC-AUC", num(live["roc_auc"])],
], "Wyniki modelu na recenzjach z App Store.", widths=[9, 5])
para(f"Na danych z innej domeny accuracy spadło z {pct(lr['accuracy'])} do "
     f"{pct(live['accuracy'])}, a ROC-AUC z {num(lr['roc_auc'], 3)} do "
     f"{num(live['roc_auc'], 3)}. Spadek o ok. 6 punktów procentowych jest typowym "
     f"efektem przesunięcia domeny (domain shift) i – jak pokazuje analiza błędów – "
     f"w dużej części wynika z niedoskonałości samych etykiet gwiazdkowych.")
figure("cm_live.png", "Macierz pomyłek – recenzje z App Store.", 9)
figure("live_proba_vs_stars.png", "Rozkład przewidywanego prawdopodobieństwa "
       "sentymentu pozytywnego w zależności od liczby gwiazdek.", 13)
mp = live["mean_p_pos_by_stars"]
para("Średnie P(pozytywny) rośnie monotonicznie z liczbą gwiazdek: " +
     ", ".join(f"{k}★: {num(v, 2)}" for k, v in mp.items()) + ". "
     "Recenzje 3★ mają rozkład przesunięty ku niższym wartościom – użytkownicy, "
     "wystawiając ocenę neutralną, opisują zwykle głównie problemy. Model, choć "
     "binarny, dobrze odwzorowuje więc także skalę natężenia opinii.")

rows = []
for app, r in sorted(live["per_app"].items(), key=lambda kv: -kv[1]["accuracy"]):
    rows.append([app, r["n"], f"{r['avg_stars']:.2f}".replace(".", ","),
                 pct(r["true_pos_share"]), pct(r["pred_pos_share"]),
                 num(r["accuracy"], 3)])
table(["Aplikacja", "n", "Śr. ocena", "% poz. (★)", "% poz. (model)", "Accuracy"],
      rows, "Wyniki w podziale na aplikacje.")
figure("live_per_app.png", "Udział opinii pozytywnych według gwiazdek i według "
       "modelu dla poszczególnych aplikacji.", 14)
para("Dla 9 z 10 aplikacji udział opinii pozytywnych przewidziany przez model różni się "
     "od rzeczywistego o co najwyżej ok. 8 punktów procentowych, co oznacza, że system dobrze nadaje "
     "się do monitorowania ogólnego nastroju wokół produktu. Wyraźnym wyjątkiem jest "
     "TikTok (accuracy ok. 68%). Analiza błędów wykazała, że w okresie pobierania danych "
     "wielu użytkowników wystawiało 4–5★, jednocześnie domagając się nowej funkcji "
     "(„GIVE ME THE BANNER”, „i need the banner update”) lub zgłaszając błędy. Treść "
     "takich recenzji jest negatywna lub roszczeniowa, a etykieta gwiazdkowa – pozytywna; "
     "model ocenia tu tekst poprawnie, a błąd leży w etykiecie.")

doc.add_heading("6.1. Analiza jakościowa błędów", level=2)
para("Poniżej zestawiono recenzje, w których model był najbardziej pewny, a mimo to "
     "jego decyzja nie zgadzała się z liczbą gwiazdek:")
rows = [[e["app"], "★" * int(e["rating"]), num(e["p_pos"], 2),
         e["text"][:170] + ("…" if len(e["text"]) > 170 else "")]
        for e in live["examples_wrong"][:6]]
table(["Aplikacja", "Ocena", "P(poz.)", "Tekst recenzji (fragment)"], rows,
      "Przykłady niezgodności modelu z oceną gwiazdkową.", widths=[2.6, 1.8, 1.4, 10.2])
para("Znaczna część najbardziej pewnych rozbieżności wynika z szumu w etykietach: użytkownik wystawił "
     "1–2★ pisząc entuzjastyczną opinię („I absolutely love Netflix so much!”) lub "
     "5★ pisząc skargę („ABSOLUTE MONEY GRAB”, „Annoying garbage”). Pomyłki tego typu "
     "są w App Store częste, ponieważ część użytkowników myli kierunek skali lub "
     "wykorzystuje recenzję jako kanał zgłaszania problemów. Rzeczywista skuteczność "
     "modelu w ocenie wydźwięku tekstu jest więc wyższa niż zmierzona względem gwiazdek "
     "(choć dokładny udział szumu w całej próbie błędów wymagałby ręcznej adnotacji). "
     "Prawdziwe błędy modelu dotyczą głównie: (1) opinii mieszanych („świetna aplikacja, "
     "ale…”), (2) sarkazmu, (3) bardzo krótkich tekstów oraz (4) słownictwa "
     "specyficznego dla aplikacji, nieobecnego w recenzjach Amazon („crash”, "
     "„glitch”, „ads”, „banned”).")

# ======================================================================
# 7. GUI
# ======================================================================
doc.add_heading("7. Aplikacja z graficznym interfejsem użytkownika", level=1)
para("Interfejs zbudowano w bibliotece Tkinter (standardowa biblioteka Pythona) "
     "z osadzonymi wykresami matplotlib. Pobieranie danych odbywa się w osobnym wątku, "
     "a wyniki przekazywane są do wątku GUI przez kolejkę – dzięki temu okno nie "
     "„zamarza” podczas komunikacji z API. Aplikacja ma trzy zakładki.")
doc.add_heading("7.1. Zakładka „Monitor opinii (App Store)”", level=2)
bullets([
    "wyszukiwanie aplikacji po nazwie w wybranym sklepie krajowym (us, gb, ca, au, ie, nz),",
    "wybór liczby pobieranych stron recenzji (1–10, po 50 recenzji) i opcja "
    "filtrowania recenzji nieangielskich,",
    "pasek postępu pobierania,",
    "podsumowanie: liczba recenzji, odsetek opinii pozytywnych i negatywnych, średnia "
    "ocena gwiazdkowa, indeks nastroju modelu w skali 1–5 (1 + 4·średnie P(poz.)) oraz "
    "zgodność predykcji z gwiazdkami,",
    "trzy wykresy: rozkład sentymentu, udział opinii pozytywnych w czasie (krok agregacji "
    "dobierany automatycznie do zakresu dat) i średnie P(poz.) dla każdej liczby gwiazdek,",
    "tabela recenzji kolorowana sentymentem, z filtrem (wszystkie / pozytywne / negatywne / "
    "niezgodne z gwiazdkami),",
    "podwójne kliknięcie recenzji otwiera okno z pełną treścią i wyjaśnieniem predykcji,",
    "eksport wyników do pliku CSV.",
])
figure("gui_charts_spotify.png", "Wykresy generowane w GUI – przykład dla aplikacji "
       "Spotify (500 najnowszych recenzji).", 16)
placeholder("Miejsce na zrzut ekranu: zakładka „Monitor opinii” (Cmd+Shift+4, spacja, "
            "kliknięcie okna)")
doc.add_heading("7.2. Zakładka „Analiza własnego tekstu”", level=2)
para("Pozwala wpisać dowolną opinię i otrzymać klasyfikację wraz z prawdopodobieństwem. "
     "Wyświetlany jest tekst po przetworzeniu oraz lista n-gramów, które w największym "
     "stopniu przesunęły decyzję w stronę klasy pozytywnej i negatywnej. Wkład cechy "
     "obliczany jest jako iloczyn jej wartości TF-IDF i wagi regresji logistycznej – "
     "jest to dokładna dekompozycja logitu modelu liniowego, a więc wyjaśnienie wierne "
     "modelowi. Przykład dla zdania „The app is great, but after the last update it keeps "
     "crashing and support never answers.”:")
from src.config import MODEL_FILE
import joblib
import numpy as np
_pipe = joblib.load(MODEL_FILE)
_vec, _clf = _pipe.named_steps["tfidf"], _pipe.named_steps["clf"]
_txt = ("The app is great, but after the last update it keeps crashing and "
        "support never answers.")
_x = _vec.transform([_txt])
_names = _vec.get_feature_names_out()
_contrib = sorted(zip(_names[_x.indices], _x.data * _clf.coef_[0][_x.indices]),
                  key=lambda t: t[1])
_p = _pipe.predict_proba([_txt])[0, 1]
code(f"P(pozytywny) = {_p:.3f}  →  {'POZYTYWNY' if _p >= .5 else 'NEGATYWNY'}\n"
     "za negatywnym: " + ", ".join(f"{w} ({c:+.2f})" for w, c in _contrib[:5]) + "\n"
     "za pozytywnym: " + ", ".join(f"{w} ({c:+.2f})" for w, c in _contrib[::-1][:5]))
para("Przykład dobrze ilustruje ograniczenie modelu bag-of-words wobec opinii mieszanych: "
     "silnie pozytywne słowo „great” przeważa nad kilkoma słabszymi sygnałami negatywnymi "
     "(„great but”, „support”, „never”, „crashing”), przez co całość – dla człowieka raczej "
     "negatywna – otrzymuje umiarkowanie pozytywną ocenę z niską pewnością. Słowo „crashing” "
     "ma małą wagę, bo w recenzjach Amazon (książki, filmy) występuje rzadko. Wyjaśnienie "
     "pozwala użytkownikowi takie przypadki zauważyć i ocenić wiarygodność wyniku.")
placeholder("Miejsce na zrzut ekranu: zakładka „Analiza własnego tekstu”")
doc.add_heading("7.3. Zakładka „O modelu”", level=2)
para("Prezentuje opis modelu i źródeł danych oraz metryki odczytane z plików "
     "reports/metrics_offline.json i reports/metrics_live.json.")

# ======================================================================
# 8. Uruchomienie
# ======================================================================
doc.add_heading("8. Instrukcja uruchomienia", level=1)
para("Wymagany jest Python 3.9+ z modułem tkinter. W katalogu projektu:")
code("python3 -m venv .venv\n"
     ".venv/bin/pip install -r requirements.txt\n"
     ".venv/bin/python -m src.data_prep        # pobranie danych (~380 MB) i próbkowanie\n"
     ".venv/bin/python -m src.train            # trening (~1 min), wykresy, metryki\n"
     ".venv/bin/python -m src.evaluate_live    # (opcjonalnie) ewaluacja na App Store\n"
     ".venv/bin/python app.py                  # uruchomienie GUI\n"
     ".venv/bin/python build_report.py         # (opcjonalnie) odtworzenie sprawozdania")
para("Wytrenowany model jest dołączony do projektu (models/sentiment_model.joblib), "
     "więc do samego uruchomienia GUI wystarczą dwa pierwsze polecenia i ostatnie z "
     "„app.py” (na macOS także dwuklik w plik uruchom.command).")

# ======================================================================
# 9. Wnioski
# ======================================================================
doc.add_heading("9. Wnioski", level=1)
bullets([
    f"Zbudowano kompletny system monitorowania opinii: od pobierania recenzji przez "
    f"publiczne API, przez klasyfikację sentymentu, po wizualizację w GUI.",
    f"Klasyczne podejście TF-IDF z bigramami i regresją logistyczną osiągnęło "
    f"{pct(lr['accuracy'])} accuracy na zbiorze testowym Amazon przy czasie uczenia "
    f"rzędu sekund i natychmiastowej predykcji – bez potrzeby GPU.",
    f"Model przeniesiony na inną domenę (recenzje aplikacji) zachował wysoką "
    f"skuteczność: {pct(live['accuracy'])} accuracy i ROC-AUC {num(live['roc_auc'], 3)} "
    f"względem ocen gwiazdkowych, a zagregowany udział opinii pozytywnych dla większości "
    f"aplikacji różnił się od rzeczywistego o kilka p.p.",
    "Ocena gwiazdkowa jest zaszumioną etykietą – znaczna część „błędów” modelu to "
    "recenzje, w których treść przeczy liczbie gwiazdek. Pokazuje to też praktyczną "
    "wartość systemu: wykrywanie takich niezgodności (filtr w GUI) pozwala znaleźć np. "
    "skargi ukryte w wysoko ocenionych recenzjach.",
    "Ograniczenia: tylko język angielski, klasyfikacja binarna (brak klasy neutralnej), "
    "brak obsługi sarkazmu i opinii mieszanych, limit 500 najnowszych recenzji na "
    "aplikację i kraj wynikający z API Apple.",
    "Możliwe rozszerzenia: dotrenowanie modelu na recenzjach aplikacji (etykiety "
    "z gwiazdek są dostępne za darmo), model transformerowy (np. DistilBERT) dla lepszej "
    "obsługi kontekstu, analiza sentymentu na poziomie aspektów (reklamy, stabilność, "
    "cena), wsparcie języka polskiego, cykliczne pobieranie i alerty o spadku nastroju.",
])

# ======================================================================
# Bibliografia
# ======================================================================
doc.add_heading("Bibliografia", level=1)
bullets([
    "Zhang X., Zhao J., LeCun Y. (2015). Character-level Convolutional Networks for Text "
    "Classification. Advances in Neural Information Processing Systems 28.",
    "Amazon Reviews for Sentiment Analysis, Kaggle: "
    "https://www.kaggle.com/datasets/bittlingmayer/amazonreviews",
    "Amazon Polarity, Hugging Face: https://huggingface.co/datasets/fancyzhx/amazon_polarity",
    "Apple, iTunes Search API: https://performance-partners.apple.com/search-api",
    "Pedregosa F. i in. (2011). Scikit-learn: Machine Learning in Python. JMLR 12, "
    "s. 2825–2830.",
    "Manning C. D., Raghavan P., Schütze H. (2008). Introduction to Information Retrieval. "
    "Cambridge University Press (rozdz. 6: ważenie TF-IDF).",
    "Liu B. (2012). Sentiment Analysis and Opinion Mining. Morgan & Claypool.",
    "Pang B., Lee L. (2008). Opinion Mining and Sentiment Analysis. Foundations and Trends "
    "in Information Retrieval 2(1–2).",
], style="List Number")

doc.save(OUT)
print(f"Zapisano {OUT}")
