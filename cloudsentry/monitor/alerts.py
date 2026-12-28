"""Publishes incident changes to SNS when a topic is configured (AWS deployments)."""

import json
import logging
from dataclasses import asdict

from cloudsentry.monitor.engine import Incident


class Notifier:
    def __init__(self, topic_arn: str, log: logging.Logger, client: object | None = None) -> None:
        self.topic_arn = topic_arn
        self.log = log
        if client is None and topic_arn:
            import boto3

            client = boto3.client("sns")
        self.client = client

    def send(self, incident: Incident) -> None:
        state = "resolved" if incident.resolved_at else "open"
        level = logging.INFO if incident.resolved_at else logging.ERROR
        self.log.log(level, "Incident #%s %s: %s", incident.id, state, incident.summary)
        if not (self.topic_arn and self.client):
            return
        try:
            self.client.publish(
                TopicArn=self.topic_arn,
                Subject=f"[{incident.severity}] {incident.service} {state}",
                Message=json.dumps(asdict(incident)),
            )
        except Exception as exc:  # alert delivery must not stop monitoring
            self.log.warning("Alert delivery failed: %s", type(exc).__name__)
