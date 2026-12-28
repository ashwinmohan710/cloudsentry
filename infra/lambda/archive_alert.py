"""Archives each incident notification from SNS to S3."""

import os
from datetime import datetime, timezone

import boto3

s3 = boto3.client("s3")


def handler(event, context):
    for record in event["Records"]:
        message = record["Sns"]
        now = datetime.now(timezone.utc)
        key = f"incidents/{now:%Y/%m/%d}/{message['MessageId']}.json"
        s3.put_object(
            Bucket=os.environ["ARCHIVE_BUCKET"],
            Key=key,
            Body=message["Message"].encode(),
            ContentType="application/json",
        )
    return {"archived": len(event["Records"])}
