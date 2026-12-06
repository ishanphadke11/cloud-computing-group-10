from aws_cdk import (
    BundlingOptions,
    Stack,
    CfnOutput,
    Duration,
    RemovalPolicy,
    aws_lambda as _lambda,
    aws_apigatewayv2 as apigwv2,
    aws_apigatewayv2_integrations as integrations,
    aws_s3_deployment as s3deploy,
    aws_cloudwatch as cw,
    aws_logs as logs,
)
from constructs import Construct

from .storage import Storage
import os


class CloudComputingGroup10Stack(Stack):

    def _log_group(self, name: str) -> logs.LogGroup:
        # one-week retention, and removed when the stack is destroyed
        return logs.LogGroup(
            self, name,
            retention=logs.RetentionDays.ONE_WEEK,
            removal_policy=RemovalPolicy.DESTROY,
        )

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Existing storage resources: DynamoDB and S3
        self.storage = Storage(self, "Storage")
        website_deployment = s3deploy.BucketDeployment(
            self,
            "DeployWebiste",
            sources=[
                s3deploy.Source.asset("website")
            ],
            destination_bucket=self.storage.website_bucket,
            prune=False,
        )

        # Sentiment collection Lambda
        sentiment_fn = _lambda.Function(
            self, "SentimentFunction",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="lambda_function.lambda_handler",
            # installs backend/sentiment/requirements.txt (vaderSentiment for score.py)
            # into the Lambda package. This step runs in Docker.
            code=_lambda.Code.from_asset(
                "backend/sentiment",
                bundling=BundlingOptions(
                    image=_lambda.Runtime.PYTHON_3_12.bundling_image,
                    command=[
                        "bash", "-c",
                        "pip install -r requirements.txt -t /asset-output && cp -au . /asset-output",
                    ],
                ),
            ),
            timeout=Duration.seconds(30),
            memory_size=256,
            environment={
                "TABLE_NAME": self.storage.table.table_name,
                "RAW_BUCKET": self.storage.raw_bucket.bucket_name,
            },
            log_group=self._log_group("SentimentLogs"),
        )

        # let the Lambda write results to DynamoDB and raw headlines to S3
        self.storage.table.grant_write_data(sentiment_fn)
        self.storage.raw_bucket.grant_put(sentiment_fn)

        stock_search_fn = _lambda.Function(
            self, "StockSearchFunction",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="lambda_function.lambda_handler",
            code=_lambda.Code.from_asset("backend/stock_search"),
            timeout=Duration.seconds(10),
            memory_size=128,
            environment={
                "ALPHAVANTAGE_API_KEY": os.environ.get("ALPHAVANTAGE_API_KEY", "")
            },
            log_group=self._log_group("StockSearchLogs"),
        )

        # HTTP API Gateway
        sentiment_api = apigwv2.HttpApi(
            self, "SentimentHttpApi",
            cors_preflight=apigwv2.CorsPreflightOptions(
                allow_origins=["*"],
                allow_methods=[apigwv2.CorsHttpMethod.GET],
                allow_headers=["content-type"],
            ),
        )

        # Write this deployment's API URL into the site, so a fresh stack
        # always points at its own API instead of a hardcoded one
        website_deployment.add_source(
            s3deploy.Source.data(
                "config.js",
                f"window.API_URL = '{sentiment_api.api_endpoint}';",
            )
        )

        # connect GET /sentiment/{ticker} to the sentiment Lambda
        sentiment_api.add_routes(
            path="/sentiment/{ticker}",
            methods=[apigwv2.HttpMethod.GET],
            integration=integrations.HttpLambdaIntegration(
                "SentimentIntegration",
                sentiment_fn,
            ),
        )

        # Stock autocomplete route
        sentiment_api.add_routes(
            path="/stocks/search",
            methods=[apigwv2.HttpMethod.GET],
            integration=integrations.HttpLambdaIntegration(
                "StockSearchIntegration",
                stock_search_fn,
            ),
        )

        # History: read-only Lambda returning past readings for a ticker
        history_fn = _lambda.Function(
            self, "HistoryFunction",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="handler.lambda_handler",
            code=_lambda.Code.from_asset("backend/history"),
            timeout=Duration.seconds(10),
            memory_size=128,
            environment={"TABLE_NAME": self.storage.table.table_name},
            log_group=self._log_group("HistoryLogs"),
        )
        self.storage.table.grant_read_data(history_fn)

        sentiment_api.add_routes(
            path="/history/{ticker}",
            methods=[apigwv2.HttpMethod.GET],
            integration=integrations.HttpLambdaIntegration(
                "HistoryIntegration",
                history_fn,
            ),
        )

        # ---------- Observability: CloudWatch dashboard and alarm ----------
        fns = {
            "Sentiment": sentiment_fn,
            "History": history_fn,
            "Search": stock_search_fn,
        }
        one_min = Duration.minutes(1)

        def api_metric(name: str) -> cw.Metric:
            return cw.Metric(
                namespace="AWS/ApiGateway",
                metric_name=name,
                dimensions_map={"ApiId": sentiment_api.http_api_id},
                statistic="Sum",
                period=one_min,
            )

        dashboard = cw.Dashboard(
            self, "SentimentDashboard",
            dashboard_name="stock-sentiment",
        )
        dashboard.add_widgets(
            cw.TextWidget(
                markdown="# Stock Sentiment Analyzer: live metrics",
                width=24, height=1,
            )
        )
        dashboard.add_widgets(
            cw.GraphWidget(
                title="API requests", width=12,
                left=[api_metric("Count")],
            ),
            cw.GraphWidget(
                title="API errors (4xx and 5xx)", width=12,
                left=[api_metric("4xx"), api_metric("5xx")],
            ),
        )
        dashboard.add_widgets(
            cw.GraphWidget(
                title="Lambda invocations", width=12,
                left=[f.metric_invocations(period=one_min, label=n) for n, f in fns.items()],
            ),
            cw.GraphWidget(
                title="Lambda errors", width=12,
                left=[f.metric_errors(period=one_min, label=n) for n, f in fns.items()],
            ),
        )
        dashboard.add_widgets(
            cw.GraphWidget(
                title="Lambda duration (avg ms)", width=12,
                left=[f.metric_duration(period=one_min, label=n) for n, f in fns.items()],
            ),
            cw.GraphWidget(
                title="DynamoDB consumed capacity", width=12,
                left=[
                    self.storage.table.metric_consumed_read_capacity_units(period=one_min),
                    self.storage.table.metric_consumed_write_capacity_units(period=one_min),
                ],
            ),
        )

        cw.Alarm(
            self, "SentimentErrorsAlarm",
            metric=sentiment_fn.metric_errors(period=Duration.minutes(5)),
            threshold=1,
            evaluation_periods=1,
            treat_missing_data=cw.TreatMissingData.NOT_BREACHING,
            alarm_description="Sentiment Lambda is throwing errors",
        )

        # display the API URL after deployment
        CfnOutput(
            self,
            "SentimentApiUrl",
            value=sentiment_api.api_endpoint,
        )

        CfnOutput(
            self,
            "DashboardUrl",
            value=(
                f"https://{self.region}.console.aws.amazon.com/cloudwatch/home"
                f"?region={self.region}#dashboards:name=stock-sentiment"
            ),
        )