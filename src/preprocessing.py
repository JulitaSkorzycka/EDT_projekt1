"""Wstępne przetwarzanie tekstu (wspólne dla treningu i predykcji).

Ta sama funkcja jest używana dla recenzji Amazon (trening) i recenzji
z App Store (predykcja), dzięki czemu oba zbiory przechodzą identyczny
potok przetwarzania.
"""
import html
import re

# Najczęstsze emoji w recenzjach aplikacji -> słowa niosące sentyment.
# W zbiorze Amazon emoji praktycznie nie występują, więc bez tego mapowania
# model "nie widziałby" tej informacji.
EMOJI_MAP = {
    "😍": " love ", "❤": " love ", "♥": " love ", "🥰": " love ", "😘": " love ",
    "👍": " good ", "👌": " good ", "😊": " happy ", "😀": " happy ", "😃": " happy ",
    "😄": " happy ", "🙂": " happy ", "🔥": " great ", "💯": " great ", "⭐": " great ",
    "🙏": " thanks ", "👏": " great ",
    "👎": " bad ", "😡": " angry ", "🤬": " angry ", "😠": " angry ", "😤": " angry ",
    "😞": " disappointed ", "😢": " sad ", "😭": " sad ", "💩": " terrible ",
    "🤮": " terrible ", "😒": " annoying ", "🙄": " annoying ",
}

CONTRACTIONS = {
    r"won't": "will not", r"can't": "can not", r"n't": " not",
    r"'re": " are", r"'s": " is", r"'d": " would", r"'ll": " will",
    r"'ve": " have", r"'m": " am",
}

_URL_RE = re.compile(r"https?://\S+|www\.\S+")
_HTML_RE = re.compile(r"<[^>]+>")
_NON_ALPHA_RE = re.compile(r"[^a-z!?\s]")
_REPEAT_RE = re.compile(r"(.)\1{2,}")          # "soooo" -> "soo"
_PUNCT_RE = re.compile(r"([!?])")
_SPACES_RE = re.compile(r"\s+")


def clean_text(text: str) -> str:
    """Normalizuje pojedynczy tekst recenzji."""
    if not isinstance(text, str):
        return ""
    text = html.unescape(text)
    for emo, word in EMOJI_MAP.items():
        text = text.replace(emo, word)
    text = text.lower().replace("’", "'")
    text = _URL_RE.sub(" ", text)
    text = _HTML_RE.sub(" ", text)
    for pat, rep in CONTRACTIONS.items():
        text = text.replace(pat, rep)
    text = _NON_ALPHA_RE.sub(" ", text)
    text = _REPEAT_RE.sub(r"\1\1", text)
    text = _PUNCT_RE.sub(r" \1 ", text)          # "!" i "?" jako osobne tokeny
    return _SPACES_RE.sub(" ", text).strip()


def join_title_content(title, content) -> str:
    """Obie platformy (Amazon i App Store) mają tytuł + treść recenzji."""
    title = title if isinstance(title, str) else ""
    content = content if isinstance(content, str) else ""
    return f"{title}. {content}".strip(". ")


def clean_series(series):
    return series.map(clean_text)


_EN_STOPWORDS = {
    "the", "and", "is", "it", "to", "i", "a", "of", "this", "that", "for", "in",
    "my", "you", "not", "but", "with", "app", "on", "was", "have", "be", "so",
    "are", "me", "just", "very", "can", "all", "love", "great", "good", "use",
    "bad", "hate", "worst", "terrible", "horrible", "awful", "trash", "garbage",
    "broken", "useless", "annoying", "disappointed", "slow", "crash", "crashes",
    "crashing", "bug", "bugs", "ads", "work", "works", "working", "fix", "update",
    "money", "pay", "time", "like", "more", "too", "even", "from", "they", "them",
    "their", "what", "when", "why", "how", "been", "were", "will", "would", "has",
    "had", "only", "really", "still", "after", "now", "please", "best", "nice",
    "amazing", "awesome", "excellent", "perfect", "fun", "never", "do", "does",
    "did", "dont", "doesnt", "didnt", "cant", "wont", "isnt", "wasnt", "arent",
    "im", "ive", "its", "youre", "thank", "thanks",
}


def is_english(text: str, min_ratio: float = 0.15) -> bool:
    """Prosta heurystyka językowa: udział popularnych angielskich słów.

    Recenzje z amerykańskiego App Store bywają pisane po hiszpańsku itp.;
    model trenowany na angielskim zbiorze nie powinien ich oceniać.
    """
    normalized = str(text).lower().replace("’", "").replace("'", "")
    tokens = re.findall(r"[a-z]+", normalized)
    if not tokens:
        return False
    if len(tokens) <= 3:                       # bardzo krótkie: "Great app", "Worst app"
        return any(t in _EN_STOPWORDS for t in tokens)
    hits = sum(t in _EN_STOPWORDS for t in tokens)
    return hits / len(tokens) >= min_ratio
