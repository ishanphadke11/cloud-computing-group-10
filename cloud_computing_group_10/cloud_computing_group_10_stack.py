from aws_cdk import Stack, CfnOutput, aws_lambda as _lambda
from constructs import Construct
from .storage import Storage

class CloudComputingGroup10Stack(Stack):
    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)
        self.storage = Storage(self, "Storage")
        fn = _lambda.Function(
            self, "HelloFn",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="app.handler",
            code=_lambda.Code.from_asset("backend/hello"),
        )
        url = fn.add_function_url(auth_type=_lambda.FunctionUrlAuthType.NONE)
        CfnOutput(self, "ApiUrl", value=url.url)
