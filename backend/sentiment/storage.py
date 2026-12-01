import json
import os
from datetime import datetime, timezone
from decimal import Decimal

import boto3


def save_results(ticker, summary, posts):
    """Save the raw headlines to S3 and the summary to DynamoDB.

    Returns the sort_key used, or None if storage isn't configured
    (for example when running the code locally).
    """
    table_name = os.environ.get("TABLE_NAME")
    bucket_name = os.environ.get("RAW_BUCKET")

    if not table_name or not bucket_name:
        return None

    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    raw_key = f"raw/{ticker}/{timestamp}.json"

    s3 = boto3.client("s3")
    s3.put_object(
        Bucket=bucket_name,
        Key=raw_key,
        Body=json.dumps({"ticker": ticker, "collected_at": timestamp, "posts": posts}),
        ContentType="application/json",
    )

    # DynamoDB doesn't accept Python floats, so the average is stored as a Decimal
    table = boto3.resource("dynamodb").Table(table_name)
    table.put_item(Item={
        "ticker": ticker,
        "sort_key": timestamp,
        "label": summary["label"],
        "average_score": Decimal(str(summary["score"])),
        "bullish_count": summary["counts"]["bullish"],
        "bearish_count": summary["counts"]["bearish"],
        "neutral_count": summary["counts"]["neutral"],
        "posts_count": len(posts),
        "raw_key": raw_key,
    })

    return timestamp
