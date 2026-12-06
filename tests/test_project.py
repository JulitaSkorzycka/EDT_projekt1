"""Testy jednostkowe dla potoku przetwarzania, modelu i parsera App Store."""
import pandas as pd

from src.preprocessing import clean_text, is_english, join_title_content
from src.scraper import _parse_entry
import app as gui_app


def test_clean_text_preserves_negation_and_maps_emoji():
    out = clean_text("Don't download!!! It's sooooo SLOW 👎 https://apple.com")
    assert out == "do not download ! ! it is soo slow bad"


def test_join_title_content():
    assert join_title_content("Great", "Works well") == "Great. Works well"
    assert join_title_content(None, "Only body") == "Only body"


def test_is_english_handles_short_negative_and_contractions():
    assert is_english("Great app")
    assert is_english("Worst app")
    assert is_english("Terrible")
    assert is_english("Unusable. App doesn’t even work anymore. Nothing loads, everything freezes")
    assert is_english("No more adds. I don’t like adds")
    assert not is_english("La amo. Mi app de música favorita")
    assert not is_english("Оценка. Очень хорошее приложение")


def test_parse_entry_extracts_fields():
    entry = {
        "id": {"label": "123"},
        "author": {"name": {"label": "alice"}},
        "updated": {"label": "2026-11-24T12:00:00Z"},
        "im:rating": {"label": "5"},
        "im:version": {"label": "1.2.3"},
        "title": {"label": "Nice"},
        "content": {"label": "Works great"},
    }
    parsed = _parse_entry(entry)
    assert parsed["review_id"] == "123"
    assert parsed["rating"] == 5
    assert parsed["version"] == "1.2.3"


def test_sentiment_model_prediction_and_explain():
    model = gui_app.SentimentModel()
    probs = model.predict_proba([
        "Great app, love it! Best music player ever.",
        "Terrible update, keeps crashing and waste of money.",
    ])
    assert probs[0] > 0.7
    assert probs[1] < 0.3

    pos, neg = model.explain("The app is great, but after the last update it keeps crashing.")
    assert any(w == "great" for w, _ in pos)
    assert any(w == "great but" for w, _ in neg)


def test_live_predictions_file_consistency():
    df = pd.read_csv("data/live/appstore_predictions.csv")
    assert {"review_id", "rating", "p_pos", "pred", "label"}.issubset(df.columns)
    assert len(df) > 0
