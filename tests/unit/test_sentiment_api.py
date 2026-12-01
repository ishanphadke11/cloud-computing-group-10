import json
import os
import sys
import types
from decimal import Decimal

# The Lambda code imports its modules as top-level names, the same way
# Lambda loads them, so add its folder to the path.
SENTIMENT_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "backend", "sentiment")
sys.path.insert(0, os.path.abspath(SENTIMENT_DIR))

# boto3 is built into the Lambda runtime but isn't in requirements.txt,
# so use an empty stand-in module when it isn't installed.
try:
    import boto3  # noqa: F401
except ImportError:
    sys.modules["boto3"] = types.ModuleType("boto3")

import lambda_function
import score
import storage

LABELS = ("bullish", "bearish", "neutral")


def make_event(ticker="NVDA", method="GET"):
    return {
        "requestContext": {"http": {"method": method}},
        "pathParameters": {"ticker": ticker},
    }


def fake_posts():
    return [
        {"source": "yahoo_finance", "text": "Nvidia stock surges after earnings beat"},
        {"source": "google_news", "text": "Nvidia shares plunge on chip export fears - CNBC"},
        {"source": "google_news", "text": "What to expect from Nvidia this week"},
    ]


# ---------- lambda handler ----------

def test_invalid_ticker_returns_400():
    result = lambda_function.lambda_handler(make_event(ticker="bad ticker!"), None)
    assert result["statusCode"] == 400


def test_wrong_method_returns_405():
    result = lambda_function.lambda_handler(make_event(method="POST"), None)
    assert result["statusCode"] == 405


def test_options_returns_200():
    result = lambda_function.lambda_handler(make_event(method="OPTIONS"), None)
    assert result["statusCode"] == 200


def test_successful_request_includes_sentiment(monkeypatch):
    saved = {}

    def fake_save(ticker, summary, posts):
        saved["ticker"] = ticker
        return "2026-01-01T00:00:00Z"

    monkeypatch.setattr(lambda_function, "collect_all", lambda ticker: fake_posts())
    monkeypatch.setattr(lambda_function, "save_results", fake_save)

    result = lambda_function.lambda_handler(make_event(ticker="nvda"), None)
    body = json.loads(result["body"])

    assert result["statusCode"] == 200
    assert body["ticker"] == "NVDA"
    assert body["posts_count"] == 3
    assert body["sentiment_status"] == "ok"
    assert body["sentiment"]["label"] in LABELS
    assert body["sentiment"]["post_count"] == 3
    assert body["saved_at"] == "2026-01-01T00:00:00Z"
    assert saved["ticker"] == "NVDA"

    for post in body["posts"]:
        assert post["sentiment"] in LABELS
        assert "score" in post

    # score.prepare strips the " - CNBC" publisher suffix
    assert body["posts"][1]["text"] == "Nvidia shares plunge on chip export fears"


def test_collector_error_returns_502(monkeypatch):
    def broken(ticker):
        raise RuntimeError("network down")

    monkeypatch.setattr(lambda_function, "collect_all", broken)

    result = lambda_function.lambda_handler(make_event(), None)
    assert result["statusCode"] == 502


def test_storage_error_still_returns_results(monkeypatch):
    def broken_save(ticker, summary, posts):
        raise RuntimeError("dynamodb unavailable")

    monkeypatch.setattr(lambda_function, "collect_all", lambda ticker: fake_posts())
    monkeypatch.setattr(lambda_function, "save_results", broken_save)

    result = lambda_function.lambda_handler(make_event(), None)
    body = json.loads(result["body"])

    assert result["statusCode"] == 200
    assert body["saved_at"] is None
    assert body["posts_count"] == 3


def test_no_posts_skips_saving(monkeypatch):
    def should_not_run(ticker, summary, posts):
        raise AssertionError("save_results should not be called")

    monkeypatch.setattr(lambda_function, "collect_all", lambda ticker: [])
    monkeypatch.setattr(lambda_function, "save_results", should_not_run)

    result = lambda_function.lambda_handler(make_event(ticker="ZZZZ"), None)
    body = json.loads(result["body"])

    assert result["statusCode"] == 200
    assert body["posts_count"] == 0
    assert body["sentiment"]["label"] == "neutral"


# ---------- storage ----------

class FakeS3:
    def __init__(self):
        self.objects = []

    def put_object(self, **kwargs):
        self.objects.append(kwargs)


class FakeTable:
    def __init__(self):
        self.items = []

    def put_item(self, Item):
        self.items.append(Item)


class FakeDynamo:
    def __init__(self, table):
        self.table = table

    def Table(self, name):
        return self.table


def test_save_results_skips_without_env_vars(monkeypatch):
    monkeypatch.delenv("TABLE_NAME", raising=False)
    monkeypatch.delenv("RAW_BUCKET", raising=False)

    assert storage.save_results("NVDA", score.score_posts([]), []) is None


def test_save_results_writes_to_s3_and_dynamodb(monkeypatch):
    s3 = FakeS3()
    table = FakeTable()

    monkeypatch.setenv("TABLE_NAME", "sentiment-results")
    monkeypatch.setenv("RAW_BUCKET", "raw-bucket")
    monkeypatch.setattr(storage.boto3, "client", lambda name: s3, raising=False)
    monkeypatch.setattr(storage.boto3, "resource", lambda name: FakeDynamo(table), raising=False)

    posts = score.prepare(fake_posts())
    summary = score.score_posts(posts)
    sort_key = storage.save_results("NVDA", summary, posts)

    assert len(s3.objects) == 1
    assert s3.objects[0]["Bucket"] == "raw-bucket"
    assert s3.objects[0]["Key"] == f"raw/NVDA/{sort_key}.json"

    item = table.items[0]
    assert item["ticker"] == "NVDA"
    assert item["sort_key"] == sort_key
    assert isinstance(item["average_score"], Decimal)
    assert item["bullish_count"] + item["bearish_count"] + item["neutral_count"] == 3
    assert item["posts_count"] == 3
