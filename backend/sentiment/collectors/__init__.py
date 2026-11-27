import logging
from concurrent.futures import ThreadPoolExecutor

from .news import fetch_google_news
from .yahoo import fetch_yahoo

log = logging.getLogger(__name__)

# To add a source: write a fetch_xxx(ticker) function and add it here.
COLLECTORS = [fetch_google_news, fetch_yahoo]

def collect_all(ticker: str) -> list[dict]:
    # Run all sources at the same time
    with ThreadPoolExecutor(max_workers=len(COLLECTORS)) as pool:
        futures = [(c.__name__, pool.submit(c, ticker)) for c in COLLECTORS]

    results = {}
    for name, future in futures:
        try:
            results[name] = future.result()
        except Exception as exc:
            log.warning("%s failed: %s", name, exc)

    # Yahoo returns nothing for symbols that don't exist, while Google News
    # returns unrelated headlines for any text. If Yahoo answered with an
    # empty list, treat the ticker as unknown.
    if results.get("fetch_yahoo") == []:
        return []

    posts, seen = [], set()
    for batch in results.values():
        for post in batch:
            key = post["text"].lower()
            if key not in seen:
                seen.add(key)
                posts.append(post)
    return posts