# Stock Market Sentiment Analyzer

A serverless web app that collects recent financial news headlines for a stock ticker, scores how positive or negative they are, and shows the results on a dashboard alongside a live price chart and a history of past readings.

Built on AWS (Lambda, API Gateway, DynamoDB, S3, CloudWatch) and defined with the AWS CDK in Python. GitHub Actions tests and deploys it. Cloud Computing final project, Group 10.

## Features

- **Ticker autocomplete**: suggests symbols as you type, using the Alpha Vantage symbol search API.
- **Headline collection**: pulls recent headlines for a ticker from Google News and Yahoo Finance RSS feeds at the same time.
- **Finance-aware sentiment scoring**: VADER sentiment analysis plus a custom market word list, so words like "surges", "downgraded" or "bankruptcy" score the way a trader would read them.
- **Bullish, bearish or neutral labels** for each headline and for the ticker overall, with a count breakdown.
- **Sentiment history**: every lookup that finds headlines is saved, and the dashboard charts past readings for the ticker.
- **Price chart**: an embedded TradingView chart for the selected ticker.
- **Monitoring**: a CloudWatch dashboard tracks API traffic, errors, Lambda duration and DynamoDB usage.
- **CI/CD**: tests and `cdk synth` run on every pull request; every merge to `main` deploys automatically.

## Architecture

```text
                    ┌──────────────────────────────┐
  Browser ─────────▶│ S3 static website            │  index.html + generated config.js
     │              └──────────────────────────────┘
     │ fetch()
     ▼
┌──────────────────────────┐
│ API Gateway (HTTP API)   │
└──────────────────────────┘
     │
     ├── GET /sentiment/{ticker} ─▶ SentimentFunction ──▶ Google News RSS, Yahoo Finance RSS
     │                                    │
     │                                    ├──▶ DynamoDB "sentiment-results" (summary per lookup)
     │                                    └──▶ S3 raw bucket (raw headlines as JSON)
     │
     ├── GET /history/{ticker} ───▶ HistoryFunction ───▶ DynamoDB "sentiment-results" (read)
     │
     └── GET /stocks/search?q= ───▶ StockSearchFunction ─▶ Alpha Vantage SYMBOL_SEARCH

  All three Lambdas log to CloudWatch Logs (1-week retention) and feed the
  "stock-sentiment" CloudWatch dashboard.
```

### AWS resources

All resources are defined in `cloud_computing_group_10/` and deployed as one CloudFormation stack, `CloudComputingGroup10Stack`.

| Resource | Purpose |
|---|---|
| `SentimentFunction` (Lambda, Python 3.12, 256 MB, 30 s) | Collects, scores and saves headlines |
| `HistoryFunction` (Lambda, Python 3.12, 128 MB, 10 s) | Reads past readings for a ticker |
| `StockSearchFunction` (Lambda, Python 3.12, 128 MB, 10 s) | Ticker autocomplete through Alpha Vantage |
| `SentimentHttpApi` (API Gateway HTTP API) | Public REST endpoints, CORS open for `GET` |
| `sentiment-results` (DynamoDB, on-demand) | Partition key `ticker`, sort key `sort_key` (UTC timestamp) |
| Raw bucket (S3, private, encrypted, SSL only) | Raw headline snapshots at `raw/{TICKER}/{timestamp}.json` |
| Website bucket (S3 static website hosting) | Hosts `website/index.html` and a generated `config.js` |
| `stock-sentiment` (CloudWatch dashboard) | API requests and 4xx/5xx errors, Lambda invocations, errors and duration, DynamoDB capacity |

Every resource uses `RemovalPolicy.DESTROY`, so `cdk destroy` removes all of it, data included.

## How sentiment is scored

The logic lives in `backend/sentiment/score.py`.

1. **Collect** (`backend/sentiment/collectors/`). Google News (`"{TICKER} stock"`, up to 25 items) and Yahoo Finance (up to 20 items) are fetched in parallel. If Yahoo returns an empty feed, the ticker is treated as unknown, because Google News returns loosely related headlines for any text. Duplicate titles are dropped.
2. **Clean**. Publisher suffixes such as `" - CNBC"` are removed and duplicates are dropped again.
3. **Score**. Each headline gets a VADER compound score from -1 to +1. The VADER word list is extended with 137 finance terms (for example `surge` +3.2, `downgrade` -2.8, `bankruptcy` -4.0). Words that are misleading in market headlines, such as `shares`, `interest`, `credit` and `free`, are set to 0.
4. **Label**. A score of **0.15 or higher is bullish**, **-0.15 or lower is bearish**, and anything in between is neutral. The ticker's overall label comes from the average score across all its headlines.

## API reference

The base URL is printed as the `SentimentApiUrl` stack output after deployment. Responses from the Lambdas are JSON with `Access-Control-Allow-Origin: *`. Only `GET` routes exist, so any other method gets API Gateway's own `404 {"message":"Not Found"}`, which doesn't carry that header.

### `GET /sentiment/{ticker}`

Collects and scores current headlines, then saves the result.

```json
{
  "ticker": "NVDA",
  "posts_count": 3,
  "sentiment_status": "ok",
  "sentiment": {
    "label": "bullish",
    "score": 0.2817,
    "counts": { "bullish": 2, "bearish": 0, "neutral": 1 },
    "post_count": 3
  },
  "saved_at": "2026-12-01T23:00:00Z",
  "posts": [
    {
      "source": "yahoo_finance",
      "publisher": "Yahoo Finance",
      "text": "...",
      "url": "...",
      "published": "...",
      "score": 0.6249,
      "sentiment": "bullish"
    }
  ]
}
```

| Status | When |
|---|---|
| `200` | Success. If saving to DynamoDB/S3 fails, results are still returned with `saved_at: null`. An unknown ticker returns `posts_count: 0`. So does a lookup where both news feeds fail, because each collector's errors are caught. |
| `400` | Invalid ticker (must match `^[A-Z0-9][A-Z0-9.-]{0,9}$` after uppercasing) |
| `502` | Unexpected failure while collecting headlines (feed errors alone don't trigger it; see the `200` row) |

### `GET /history/{ticker}?limit=30`

Returns the most recent saved readings for a ticker, oldest first, ready for charting. `limit` defaults to 30 and is capped between 1 and 100.

```json
{
  "ticker": "NVDA",
  "count": 1,
  "points": [
    {
      "timestamp": "2026-12-01T23:00:00Z",
      "label": "bullish",
      "average_score": 0.2817,
      "bullish": 2,
      "bearish": 0,
      "neutral": 1,
      "posts_count": 3
    }
  ]
}
```

Errors: `400` for an invalid ticker, `502` if the DynamoDB query fails.

### `GET /stocks/search?q={query}`

Ticker autocomplete. `q` must be at least 2 characters.

```json
{
  "query": "nvid",
  "count": 1,
  "results": [
    { "symbol": "NVDA", "name": "NVIDIA Corp", "type": "Equity", "region": "United States", "currency": "USD" }
  ]
}
```

Errors: `400` if the query is too short, `429` if Alpha Vantage replies with a notice instead of results (usually its rate limit, but it can also mean an invalid key or a premium-only request), `500` if no API key is configured, `502` for any other provider error.

## Frontend

`website/index.html` is a single page with inline CSS and plain JavaScript; there is no build step. It shows:

- a search box with autocomplete
- the overall sentiment label, average score and a bullish/bearish/neutral breakdown bar
- a sentiment history chart (inline SVG, built from `/history`)
- a TradingView advanced chart for the ticker
- a paginated list of headlines (5 at a time), each tagged with its label

The page reads its API base URL from `window.API_URL` in `config.js`. CDK writes that file into the website bucket at deploy time, so every deployment points at its own API. When you open `index.html` straight from disk there is no `config.js`, and the page falls back to a hardcoded API URL.

## Repository structure

```text
cloud-computing-group-10/
├── app.py                              # CDK app entry point
├── cdk.json                            # CDK configuration and feature flags
├── requirements.txt                    # CDK + vaderSentiment
├── requirements-dev.txt                # pytest
├── cloud_computing_group_10/
│   ├── cloud_computing_group_10_stack.py   # Lambdas, HTTP API, website deploy, CloudWatch dashboard
│   └── storage.py                          # DynamoDB table, raw S3 bucket, website S3 bucket
├── backend/
│   ├── sentiment/
│   │   ├── lambda_function.py          # GET /sentiment/{ticker} handler
│   │   ├── score.py                    # VADER + finance word list scoring
│   │   ├── storage.py                  # Writes to S3 and DynamoDB
│   │   ├── requirements.txt            # Bundled into the Lambda (vaderSentiment)
│   │   └── collectors/                 # Google News and Yahoo Finance RSS collectors
│   ├── history/handler.py              # GET /history/{ticker} handler
│   ├── stock_search/lambda_function.py # GET /stocks/search handler
│   └── hello/app.py                    # Placeholder from the initial commit (not deployed)
├── website/index.html                  # Dashboard UI
├── tests/unit/                         # pytest suite
└── .github/workflows/                  # CI, deploy and destroy workflows
```

## Getting started

### Prerequisites

- Python 3.12
- Node.js 20 and the AWS CDK CLI (`npm install -g aws-cdk`)
- **Docker**, running. CDK uses it to install `vaderSentiment` into the sentiment Lambda package during `cdk synth` and `cdk deploy`.
- AWS credentials configured locally (`aws configure` or SSO), with the target account/region bootstrapped once via `cdk bootstrap`
- An [Alpha Vantage](https://www.alphavantage.co/support/#api-key) API key for ticker autocomplete (optional; without one, search returns `500` but sentiment still works). The key is read from your shell when CDK synthesizes the stack, so deploying from your machine without `ALPHAVANTAGE_API_KEY` set clears the key on the deployed search Lambda until the next deploy that has it.

### Setup

```bash
python3 -m venv .venv
source .venv/bin/activate          # On Windows: .venv\Scripts\activate.bat (or run source.bat)
pip install -r requirements.txt -r requirements-dev.txt
```

### Run the tests

```bash
python -m pytest
```

The tests cover the scoring rules, the sentiment Lambda handler (with collectors and storage mocked), the storage layer, and the synthesized CDK template. They skip Docker bundling, so they don't need Docker or AWS credentials.

### Deploy from your machine

```bash
export ALPHAVANTAGE_API_KEY=your-key   # read at synth time and passed to the search Lambda
cdk deploy
```

When it finishes, CDK prints these outputs:

| Output | Meaning |
|---|---|
| `WebsiteUrl` | Public URL of the dashboard |
| `SentimentApiUrl` | Base URL of the HTTP API |
| `DashboardUrl` | Link to the CloudWatch dashboard |
| `TableName`, `RawBucketName`, `WebsiteBucketName` | Storage resource names |

Other useful commands: `cdk synth` (print the CloudFormation template), `cdk diff` (compare against what is deployed), `cdk destroy` (delete everything).

## CI/CD

| Workflow | Trigger | What it does |
|---|---|---|
| `ci.yml` | Every pull request | Installs dependencies, runs `pytest`, runs `cdk synth` |
| `deploy.yml` | Push to `main`, or manual run | `cdk deploy --all --require-approval never` |
| `destroy.yml` | Manual run only | `cdk destroy --all --force` |

Deploy and destroy authenticate to AWS through GitHub OIDC; no long-lived AWS keys are stored. Before they will work, the repository needs:

- **Variables**: `AWS_ROLE_ARN` (an IAM role that trusts GitHub's OIDC provider for this repo) and `AWS_REGION`
- **Secret**: `ALPHAVANTAGE_API_KEY`

Deploy runs share a concurrency group, so only one deploy runs at a time. The destroy workflow is not in that group, so don't run it while a deploy is in progress.

## Known limitations

- The ticker check only looks at the format; whether a symbol exists is decided by the Yahoo feed coming back empty. If the Yahoo request fails instead, that check is skipped and Google News results are scored on their own.
- Headlines are scored on their titles alone, and VADER is a lexicon model, so sarcasm, context and comparisons ("better buy") aren't understood.
- The website is served over plain HTTP from S3 website hosting, without CloudFront or HTTPS.
- The free Alpha Vantage tier is rate limited, so autocomplete can return `429` under heavy typing.
- The "Stock price movement" field on the dashboard is a placeholder and is not filled in yet.

## Technologies

Python 3.12 · AWS Lambda · Amazon API Gateway (HTTP API) · Amazon DynamoDB · Amazon S3 · Amazon CloudWatch · AWS CDK v2 · vaderSentiment · HTML/CSS/JavaScript · TradingView widgets · Alpha Vantage · GitHub Actions
