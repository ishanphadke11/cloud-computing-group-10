import urllib.parse
from ._rss import fetch_items

def fetch_google_news(ticker: str, limit: int = 25) -> list[dict]:
    query = urllib.parse.quote_plus(f"{ticker} stock")
    url = f"https://news.google.com/rss/search?q={query}&hl=en&gl=US&ceid=US:en"
    posts = []
    for item in fetch_items(url):
        title = (item.findtext("title") or "").strip()
        if not title:
            continue
        source_el = item.find("source")
        publisher = (source_el.text or "").strip() if source_el is not None else ""
        posts.append({
            "source": "google_news",
            "publisher": publisher or "Google News",
            "text": title,
            "url": item.findtext("link") or "",
            "published": item.findtext("pubDate") or "",
        })
        if len(posts) >= limit:
            break
    return posts