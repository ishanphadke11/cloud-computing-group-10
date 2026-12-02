import json
import logging
import os
import re
from decimal import Decimal

import boto3
from boto3.dynamodb.conditions import Key

logger = logging.getLogger()
logger.setLevel(logging.INFO)

TABLE = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
TICKER_RE = re.compile(r"^[A-Z0-9][A-Z0-9.-]{0,9}$")


def _number(value):
    # DynamoDB returns numbers as Decimal, which json can't write
    if isinstance(value, Decimal):
        return int(value) if value == value.to_integral_value() else float(value)
    raise TypeError(f"Unserializable: {type(value)}")


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body, default=_number),
    }


def lambda_handler(event, context):
    ticker = ((event.get("pathParameters") or {}).get("ticker") or "").strip().upper()
    if not TICKER_RE.fullmatch(ticker):
        return response(400, {"error": "Invalid ticker. Example: NVDA"})

    params = event.get("queryStringParameters") or {}
    try:
        limit = max(1, min(int(params.get("limit", 30)), 100))
    except ValueError:
        limit = 30

    try:
        result = TABLE.query(
            KeyConditionExpression=Key("ticker").eq(ticker),
            ScanIndexForward=False,  # newest first, so Limit keeps the latest readings
            Limit=limit,
        )
    except Exception:
        logger.exception("History query failed for %s", ticker)
        return response(502, {"ticker": ticker, "error": "Unable to load history"})

    # Oldest first, which is the order a chart wants
    points = [
        {
            "timestamp": item["sort_key"],
            "label": item.get("label"),
            "average_score": item.get("average_score"),
            "bullish": item.get("bullish_count"),
            "bearish": item.get("bearish_count"),
            "neutral": item.get("neutral_count"),
            "posts_count": item.get("posts_count"),
        }
        for item in reversed(result["Items"])
    ]
    return response(200, {"ticker": ticker, "count": len(points), "points": points})