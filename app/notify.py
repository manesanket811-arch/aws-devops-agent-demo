"""
notify.py
---------
Receives SNS alarm notifications, posts to Slack, and triggers
a DevOps Agent investigation when an ALARM fires.
"""

import json
import os
import urllib.request
import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from botocore.credentials import Credentials
import logging

logger = logging.getLogger()
logger.setLevel(logging.INFO)

AGENT_SPACE_ID = os.environ.get("AGENT_SPACE_ID", "")
AWS_REGION     = os.environ.get("AWS_REGION_NAME", "us-east-1")


def handler(event, context):
    slack_param = os.environ.get("SLACK_PARAM", "")
    ssm = boto3.client("ssm", region_name=AWS_REGION)

    try:
        webhook_url = ssm.get_parameter(Name=slack_param, WithDecryption=True)["Parameter"]["Value"]
    except Exception as e:
        logger.error(f"Failed to fetch Slack webhook: {e}")
        webhook_url = None

    for record in event.get("Records", []):
        sns         = record.get("Sns", {})
        subject     = sns.get("Subject", "AWS CloudWatch Alarm")
        message_raw = sns.get("Message", "")

        try:
            msg        = json.loads(message_raw)
            alarm_name = msg.get("AlarmName", subject)
            new_state  = msg.get("NewStateValue", "")
            reason     = msg.get("NewStateReason", "")
            region     = msg.get("Region", AWS_REGION)
        except Exception:
            alarm_name = subject
            new_state  = ""
            reason     = message_raw[:300]
            region     = AWS_REGION

        # Post to Slack
        if webhook_url:
            icon = ":red_circle:" if new_state == "ALARM" else ":large_green_circle:"
            text = (
                f"{icon} *{alarm_name}* transitioned to *{new_state}*\n"
                f">*Reason:* {reason}\n"
                f">*Region:* {region}"
            )
            _post_slack(webhook_url, text)

        # Trigger DevOps Agent investigation on ALARM
        if new_state == "ALARM" and AGENT_SPACE_ID:
            _trigger_investigation(alarm_name, reason)


def _post_slack(url, text):
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps({"text": text}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            logger.info(f"Slack notified: {resp.status}")
    except Exception as e:
        logger.error(f"Slack post failed: {e}")


def _trigger_investigation(alarm_name, reason):
    """Call DevOps Agent CreateBacklogTask via SigV4-signed HTTP (boto3 bundled in Lambda is too old)."""
    try:
        session = boto3.Session()
        creds   = session.get_credentials().get_frozen_credentials()

        url     = f"https://dp.aidevops.{AWS_REGION}.api.aws/backlog/agent-space/{AGENT_SPACE_ID}/tasks"
        body    = json.dumps({
            "taskType":    "INVESTIGATION",
            "title":       f"Alarm: {alarm_name}",
            "description": f"CloudWatch alarm '{alarm_name}' entered ALARM state.\nReason: {reason}\nRegion: {AWS_REGION}",
            "priority":    "HIGH",
        }).encode()

        aws_req = AWSRequest(method="POST", url=url, data=body, headers={"Content-Type": "application/json"})
        SigV4Auth(creds, "aidevops", AWS_REGION).add_auth(aws_req)

        req = urllib.request.Request(url, data=body, headers=dict(aws_req.headers), method="POST")
        with urllib.request.urlopen(req, timeout=15) as resp:
            result = json.loads(resp.read())
            task_id = result.get("task", {}).get("taskId", "unknown")
            logger.info(f"DevOps Agent investigation started: taskId={task_id}")
    except Exception as e:
        logger.error(f"Failed to start DevOps Agent investigation: {e}")
