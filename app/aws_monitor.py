
import os
from datetime import datetime, timedelta, timezone

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from flask import Blueprint, jsonify

aws = Blueprint("aws", __name__)

AWS_REGION = os.getenv("AWS_REGION", "ap-south-1")
AWS_PROFILE = os.getenv("AWS_PROFILE", "devops-simulator")
INSTANCE_ID = os.getenv("AWS_EC2_INSTANCE_ID")


def get_aws_session():
    return boto3.Session(
        profile_name=AWS_PROFILE or None,
        region_name=AWS_REGION
    )


def aws_error(error):
    if isinstance(error, ClientError):
        details = error.response.get("Error", {})
        return {
            "success": False,
            "error": details.get("Code", "AWSClientError"),
            "message": details.get("Message", "AWS request failed")
        }

    return {
        "success": False,
        "error": "AWSConnectionError",
        "message": str(error)
    }


@aws.route("/api/aws/health")
def aws_health():
    try:
        session = get_aws_session()
        identity = session.client("sts").get_caller_identity()

        return jsonify({
            "success": True,
            "status": "connected",
            "account": identity.get("Account"),
            "arn": identity.get("Arn"),
            "region": AWS_REGION
        })

    except (BotoCoreError, ClientError) as error:
        return jsonify(aws_error(error)), 503


@aws.route("/api/aws/instances")
def aws_instances():
    try:
        if not INSTANCE_ID:
            return jsonify({
                "success": False,
                "error": "AWS_EC2_INSTANCE_ID is not configured"
            }), 400

        ec2 = get_aws_session().client("ec2")

        response = ec2.describe_instances(
            InstanceIds=[INSTANCE_ID]
        )

        instances = []

        for reservation in response.get("Reservations", []):
            for instance in reservation.get("Instances", []):
                name = next(
                    (
                        tag["Value"]
                        for tag in instance.get("Tags", [])
                        if tag["Key"] == "Name"
                    ),
                    None
                )

                instances.append({
                    "instance_id": instance.get("InstanceId"),
                    "name": name,
                    "state": instance.get("State", {}).get("Name"),
                    "instance_type": instance.get("InstanceType"),
                    "public_ip": instance.get("PublicIpAddress"),
                    "private_ip": instance.get("PrivateIpAddress"),
                    "availability_zone": instance.get(
                        "Placement", {}
                    ).get("AvailabilityZone")
                })

        return jsonify({
            "success": True,
            "total_instances": len(instances),
            "instances": instances
        })

    except (BotoCoreError, ClientError) as error:
        return jsonify(aws_error(error)), 503


@aws.route("/api/aws/metrics")
def aws_metrics():
    try:
        if not INSTANCE_ID:
            return jsonify({
                "success": False,
                "error": "AWS_EC2_INSTANCE_ID is not configured"
            }), 400

        cloudwatch = get_aws_session().client("cloudwatch")

        end_time = datetime.now(timezone.utc)
        start_time = end_time - timedelta(hours=1)

        response = cloudwatch.get_metric_statistics(
            Namespace="AWS/EC2",
            MetricName="CPUUtilization",
            Dimensions=[
                {
                    "Name": "InstanceId",
                    "Value": INSTANCE_ID
                }
            ],
            StartTime=start_time,
            EndTime=end_time,
            Period=300,
            Statistics=["Average"]
        )

        datapoints = sorted(
            response.get("Datapoints", []),
            key=lambda point: point["Timestamp"]
        )

        readings = [
            {
                "timestamp": point["Timestamp"].isoformat(),
                "average_cpu": round(point["Average"], 2),
                "unit": point["Unit"]
            }
            for point in datapoints
        ]

        return jsonify({
            "success": True,
            "instance_id": INSTANCE_ID,
            "metric": "CPUUtilization",
            "period_seconds": 300,
            "datapoints": readings,
            "latest_cpu": (
                readings[-1]["average_cpu"] if readings else None
            )
        })

    except (BotoCoreError, ClientError) as error:
        return jsonify(aws_error(error)), 503
