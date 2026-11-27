import urllib.parse
from ._rss import fetch_items

def fetch_yahoo(ticker: str, limit: int = 20) -> list[dict]:
    symbol = urllib.parse.quote(ticker)
    url = f"https://feeds.finance.yahoo.com/rss/2.0/headline?s={symbol}&region=US&lang=en-US"
    posts = []
    for item in fetch_items(url):
        title = (item.findtext("title") or "").strip()
        if not title:
            continue
        posts.append({
            "source": "yahoo_finance",
            "publisher": "Yahoo Finance",
            "text": title,
            "url": item.findtext("link") or "",
            "published": item.findtext("pubDate") or "",
        })
        if len(posts) >= limit:
            break
    return posts