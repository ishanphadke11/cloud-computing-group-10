# Stock Market Sentiment Analyzer

A Cloud Computing group project focused on collecting financial news and analyzing market sentiment using AWS and Python.

## About the Project

For this project, we are building a Stock Market Sentiment Analyzer that looks at financial news and online discussions to get an idea of how people feel about different stocks.

The goal is to collect financial information, analyze the text, and determine whether the overall sentiment is positive, negative, or neutral. We plan to display the results through a simple web dashboard where users can explore sentiment related to different companies.

## Features

- Collect financial news from external sources.
- Analyze text to identify positive, negative, and neutral sentiment.
- Display sentiment results through a web dashboard.
- Explore news and sentiment related to different stocks.
- Use AWS services to process and store information.
- Automate parts of the deployment process using GitHub Actions.

## Technologies Used

| Technology | How We Use It |
|---|---|
| Python | Backend development and data processing |
| AWS Lambda | Run backend functions |
| Amazon API Gateway | Connect the frontend to the backend |
| AWS CDK | Define and deploy AWS infrastructure |
| HTML, CSS, JavaScript | Build the website |
| GitHub Actions | Automate deployment |

## How It Works

1. Collect financial news and related information.
2. Process the collected text using Python.
3. Analyze the text to determine its sentiment.
4. Store the results using AWS services.
5. Display the results on our website dashboard.

## API

`GET /sentiment/{ticker}` (for example `/sentiment/NVDA`)

1. Collects headlines from Google News and Yahoo Finance (`backend/sentiment/collectors/`).
2. Cleans the titles and scores each one with VADER plus our finance word list (`backend/sentiment/score.py`). Each headline is labeled bullish, bearish or neutral.
3. Averages the scores into an overall label: 0.15 or higher is bullish, -0.15 or lower is bearish, and anything else is neutral.
4. Saves the summary to the `sentiment-results` DynamoDB table and the raw headlines to the raw S3 bucket (`backend/sentiment/storage.py`).

Example response:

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
    { "source": "yahoo_finance", "publisher": "Yahoo Finance", "text": "...", "url": "...", "published": "...", "score": 0.6249, "sentiment": "bullish" }
  ]
}
```

Errors: `400` for an invalid ticker, `405` for anything other than GET, and `502` if the headlines can't be collected. If saving to DynamoDB/S3 fails, the API still returns results and `saved_at` is `null`.

The sentiment Lambda needs `vaderSentiment`, which is listed in `backend/sentiment/requirements.txt`. CDK installs it into the Lambda package with Docker during `cdk synth` / `cdk deploy`, so Docker has to be running when you deploy from your own machine. GitHub Actions already has Docker.

## Running Locally

```
pip install -r requirements.txt -r requirements-dev.txt boto3
python -m pytest
python local_server.py
```

Then open http://localhost:8000. Results aren't saved when running locally, and the stock search dropdown only works once deployed.

## AWS CDK Project

This project uses the **AWS Cloud Development Kit (CDK)** with Python to define and manage the AWS resources needed for the application.

The CDK allows us to describe our cloud infrastructure in code and deploy it through AWS CloudFormation.

The CDK project was initialized using the Python template. Some useful commands for working with it are:

- `cdk synth` — Generates the CloudFormation template.
- `cdk diff` — Shows changes between the current infrastructure and the deployed version.
- `cdk deploy` — Deploys the infrastructure to your AWS account.
- `cdk destroy` — Removes the deployed stack.

Before deploying, make sure the required dependencies are installed and your AWS account is configured.

## Repository Structure

```text
cloud-computing-group-10/
├── backend/                  # Backend code and APIs
├── website/                  # Website and dashboard
├── tests/                    # Project tests
├── .github/workflows/        # GitHub Actions workflows
├── cloud_computing_group_10/ # AWS CDK infrastructure
├── app.py                    # CDK application entry point
├── cdk.json                  # CDK configuration
├── requirements.txt          # Python dependencies
└── README.md
```

## What We Learned

- AWS cloud services and infrastructure.
- Serverless computing with AWS Lambda.
- Working with APIs and external data sources.
- Basic sentiment analysis and text processing.
- Connecting a frontend to a cloud backend.
- Using AWS CDK to manage cloud resources.
