
from aws_cdk import (
    BundlingOptions,
    Stack,
    CfnOutput,
    Duration,
    aws_lambda as _lambda,
    aws_apigatewayv2 as apigwv2,
    aws_apigatewayv2_integrations as integrations,
    aws_s3_deployment as s3deploy,
)
from constructs import Construct

from .storage import Storage
import os

class CloudComputingGroup10Stack(Stack):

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
        
        fn = _lambda.Function(
            self, "HelloFn",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="app.handler",
            code=_lambda.Code.from_asset("backend/hello"),
        )

        url = fn.add_function_url(
            auth_type=_lambda.FunctionUrlAuthType.NONE
        )

        CfnOutput(self, "ApiUrl", value=url.url)

        # Sentiment collection Lmbda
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
            }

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

        # cnnect GET /sentiment/{ticker} to the sentiment Lambda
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

        # display the API URL after deployment
        CfnOutput(
            self,
            "SentimentApiUrl",
            value=sentiment_api.api_endpoint,
        )

    
