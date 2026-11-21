import aws_cdk as core
import aws_cdk.assertions as assertions

from cloud_computing_group_10.cloud_computing_group_10_stack import CloudComputingGroup10Stack

# example tests. To run these tests, uncomment this file along with the example
# resource in cloud_computing_group_10/cloud_computing_group_10_stack.py
def test_sqs_queue_created():
    app = core.App()
    stack = CloudComputingGroup10Stack(app, "cloud-computing-group-10")
    template = assertions.Template.from_stack(stack)

#     template.has_resource_properties("AWS::SQS::Queue", {
#         "VisibilityTimeout": 300
#     })
