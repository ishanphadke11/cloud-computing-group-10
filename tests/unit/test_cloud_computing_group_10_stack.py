import aws_cdk as core
import aws_cdk.assertions as assertions

from cloud_computing_group_10.cloud_computing_group_10_stack import CloudComputingGroup10Stack

# Skip Docker bundling in tests so they run without Docker installed.
NO_BUNDLING = {"aws:cdk:bundling-stacks": []}


def test_sentiment_lambda_has_storage_env_vars():
    app = core.App(context=NO_BUNDLING)
    stack = CloudComputingGroup10Stack(app, "cloud-computing-group-10")
    template = assertions.Template.from_stack(stack)

    template.has_resource_properties("AWS::Lambda::Function", {
        "Handler": "lambda_function.lambda_handler",
        "Environment": {
            "Variables": {
                "TABLE_NAME": assertions.Match.any_value(),
                "RAW_BUCKET": assertions.Match.any_value(),
            }
        },
    })
