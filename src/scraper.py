"""Pobieranie opinii z Internetu - Apple App Store.

Wykorzystywane są dwa publiczne interfejsy Apple (bez klucza API):
  * iTunes Search API  - wyszukiwanie aplikacji po nazwie
    https://itunes.apple.com/search?term=...&entity=software
  * Customer Reviews RSS (JSON) - najnowsze recenzje aplikacji
    https://itunes.apple.com/{kraj}/rss/customerreviews/page={n}/id={id}/sortby=mostrecent/json
    (maks. 10 stron po 50 recenzji = 500 recenzji na aplikację i kraj)
"""
import time
import warnings

warnings.filterwarnings("ignore", message=".*OpenSSL.*")

import pandas as pd
import requests

SEARCH_URL = "https://itunes.apple.com/search"
REVIEWS_URL = ("https://itunes.apple.com/{country}/rss/customerreviews/"
               "page={page}/id={app_id}/sortby=mostrecent/json")
HEADERS = {"User-Agent": "EDT-sentiment-monitor/1.0 (student project)"}
MAX_PAGES = 10


def search_apps(term, country="us", limit=15):
    """Zwraca listę słowników: id, nazwa, wydawca, średnia ocena, liczba ocen."""
    params = {"term": term, "entity": "software", "country": country, "limit": limit}
    r = requests.get(SEARCH_URL, params=params, headers=HEADERS, timeout=20)
    r.raise_for_status()
    out = []
    for it in r.json().get("results", []):
        out.append({
            "app_id": it["trackId"],
            "name": it.get("trackName", ""),
            "developer": it.get("artistName", ""),
            "avg_rating": it.get("averageUserRating"),
            "rating_count": it.get("userRatingCount"),
        })
    return out


def _parse_entry(e):
    return {
        "review_id": e["id"]["label"],
        "author": e["author"]["name"]["label"],
        "date": e["updated"]["label"],
        "rating": int(e["im:rating"]["label"]),
        "version": e.get("im:version", {}).get("label", ""),
        "title": e["title"]["label"],
        "content": e["content"]["label"],
    }


def fetch_reviews(app_id, country="us", pages=MAX_PAGES, progress=None, delay=0.3):
    """Pobiera do `pages` stron recenzji (50/stronę). Zwraca DataFrame."""
    rows = []
    pages = max(1, min(int(pages), MAX_PAGES))
    for page in range(1, pages + 1):
        url = REVIEWS_URL.format(country=country, page=page, app_id=app_id)
        try:
            r = requests.get(url, headers=HEADERS, timeout=20)
            r.raise_for_status()
            entries = r.json().get("feed", {}).get("entry", [])
        except (requests.RequestException, ValueError):
            break
        if isinstance(entries, dict):          # pojedynczy wpis -> dict
            entries = [entries]
        # w starszych odpowiedziach 1. wpis opisuje samą aplikację
        entries = [e for e in entries if "im:rating" in e]
        if not entries:
            break
        rows.extend(_parse_entry(e) for e in entries)
        if progress:
            progress(page, pages, len(rows))
        time.sleep(delay)
    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.drop_duplicates("review_id")
        df["date"] = pd.to_datetime(df["date"], utc=True, errors="coerce")
    return df


if __name__ == "__main__":
    apps = search_apps("spotify")
    print(apps[:3])
    df = fetch_reviews(apps[0]["app_id"], pages=2)
    print(df.shape)
    print(df.head())
