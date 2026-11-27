
from aws_cdk import (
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


class CloudComputingGroup10Stack(Stack):

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # Existing storage resources: DynamoDB and S3
        self.storage = Storage(self, "Storage")
        s3deploy.BucketDeployment(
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
            code=_lambda.Code.from_asset("backend/sentiment"),
            timeout=Duration.seconds(30),
            memory_size=256,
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

        # cnnect GET /sentiment/{ticker} to the sentiment Lambda
        sentiment_api.add_routes(
            path="/sentiment/{ticker}",
            methods=[apigwv2.HttpMethod.GET],
            integration=integrations.HttpLambdaIntegration(
                "SentimentIntegration",
                sentiment_fn,
            ),
        )

        # display the API URL after deployment
        CfnOutput(
            self,
            "SentimentApiUrl",
            value=sentiment_api.api_endpoint,
        )

    
