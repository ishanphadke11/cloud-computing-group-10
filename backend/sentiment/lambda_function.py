
import json
import logging
import re

from collectors import collect_all
from score import label_for, prepare, score_posts
from storage import save_results

logger = logging.getLogger()
logger.setLevel(logging.INFO)

TICKER_RE = re.compile(r"^[A-Z0-9][A-Z0-9.-]{0,9}$")


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Headers": "Content-Type",
            "Access-Control-Allow-Methods": "GET,OPTIONS"
        },
        "body": json.dumps(body)
    }


def lambda_handler(event, context):

    method = (
        event.get("httpMethod")
        or event.get("requestContext", {})
        .get("http", {})
        .get("method", "GET")
    )

    if method == "OPTIONS":
        return response(200, {"ok": True})

    if method != "GET":
        return response(405, {"error": "Method not allowed"})

    path_params = event.get("pathParameters") or {}

    ticker = (
        path_params.get("ticker")
        or (event.get("queryStringParameters") or {}).get("ticker")
        or ""
    ).strip().upper()

    if not TICKER_RE.fullmatch(ticker):
        return response(400, {
            "error": "Invalid ticker. Example: NVDA"
        })

    try:
        posts = collect_all(ticker)

    except Exception:
        logger.exception("Failed to collect headlines")

        return response(502, {
            "ticker": ticker,
            "error": "Unable to collect headlines"
        })

    # clean up titles, score them with score.py, and label each post
    posts = prepare(posts)
    summary = score_posts(posts)

    for post in posts:
        post["sentiment"] = label_for(post["score"])

    # Saving is a bonus: if it fails we still return the results
    saved_at = None
    if posts:
        try:
            saved_at = save_results(ticker, summary, posts)
        except Exception:
            logger.exception("Failed to save results for %s", ticker)

    return response(200, {
        "ticker": ticker,
        "posts_count": len(posts),
        "sentiment_status": "ok",
        "sentiment": summary,
        "saved_at": saved_at,
        "posts": posts
    })
