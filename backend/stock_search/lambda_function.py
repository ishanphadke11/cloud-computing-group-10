
import json
import os
import urllib.parse
import urllib.request

ALPHAVANTAGE_API_KEY = os.environ.get("ALPHAVANTAGE_API_KEY", "")


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*"
        },
        "body": json.dumps(body)
    }


def lambda_handler(event, context):
    params = event.get("queryStringParameters") or {}
    query = (params.get("q") or "").strip()

    if len(query) < 2:
        return response(400, {
            "error": "Enter at least 2 characters."
        })

    if not ALPHAVANTAGE_API_KEY:
        return response(500, {
            "error": "Stock search API key is not configured."
        })

    url = "https://www.alphavantage.co/query?" + urllib.parse.urlencode({
        "function": "SYMBOL_SEARCH",
        "keywords": query,
        "apikey": ALPHAVANTAGE_API_KEY
    })

    try:
        request = urllib.request.Request(
            url,
            headers={"User-Agent": "StockSentimentProject/1.0"}
        )

        with urllib.request.urlopen(request, timeout=8) as result:
            data = json.loads(result.read().decode("utf-8"))

        # Alpha Vantage may return messages instead of search results
        if "Note" in data or "Information" in data:
            return response(429, {
                "error": "Stock search rate limit reached. Try again shortly."
            })

        if "Error Message" in data:
            return response(502, {
                "error": "Stock search provider returned an error."
            })

        matches = data.get("bestMatches", [])

        stocks = []

        for item in matches:
            symbol = item.get("1. symbol", "")
            name = item.get("2. name", "")

            if not symbol or not name:
                continue

            stocks.append({
                "symbol": symbol,
                "name": name,
                "type": item.get("3. type", ""),
                "region": item.get("4. region", ""),
                "currency": item.get("8. currency", "")
            })

        return response(200, {
            "query": query,
            "count": len(stocks),
            "results": stocks
        })

    except Exception:
        return response(502, {
            "error": "Unable to search stocks right now."
        })
