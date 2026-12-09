#!/usr/bin/env python3

import aws_cdk as cdk

from cloud_computing_group_10.cloud_computing_group_10_stack import CloudComputingGroup10Stack


app = cdk.App()
CloudComputingGroup10Stack(app, "CloudComputingGroup10Stack")

app.synth()
