"""
chaos_toggle.py
---------------
Chaos toggle Lambda — flips BREAK_MODE on the payment-service Lambda
without requiring a redeployment.

POST /chaos  {"mode": "on"}   → activates the Stripe SDK bug
POST /chaos  {"mode": "off"}  → restores normal operation
POST /chaos  {"mode": "status"} → returns current state

Use this during your live demo to trigger and then resolve the incident.
"""

import json
import os
import logging
import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

lambda_client = boto3.client("lambda", region_name=os.environ.get("AWS_REGION_NAME", "us-east-1"))
TARGET = os.environ.get("TARGET_FUNCTION", "")


def handler(event, context):
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        body = {}

    mode = body.get("mode", "status").lower()

    # Get current config
    current = lambda_client.get_function_configuration(FunctionName=TARGET)
    current_env = current.get("Environment", {}).get("Variables", {})
    current_mode = current_env.get("BREAK_MODE", "false")

    if mode == "status":
        return _response(200, {
            "function": TARGET,
            "break_mode": current_mode,
            "status": "broken 🔴" if current_mode == "true" else "healthy 🟢",
        })

    if mode not in ("on", "off"):
        return _response(400, {"error": "mode must be 'on', 'off', or 'status'"})

    new_break_mode = "true" if mode == "on" else "false"

    if current_mode == new_break_mode:
        return _response(200, {
            "message": f"BREAK_MODE already {new_break_mode}",
            "break_mode": new_break_mode,
        })

    # Update environment variable
    updated_env = {**current_env, "BREAK_MODE": new_break_mode}
    lambda_client.update_function_configuration(
        FunctionName=TARGET,
        Environment={"Variables": updated_env},
    )

    action = "🔴 BREAK_MODE ON — Stripe SDK bug injected" if mode == "on" else "🟢 BREAK_MODE OFF — Service restored"
    logger.info(json.dumps({
        "event": "chaos_toggle",
        "target": TARGET,
        "new_break_mode": new_break_mode,
        "action": action,
    }))

    return _response(200, {
        "action": action,
        "break_mode": new_break_mode,
        "message": "Payment service will start failing within seconds" if mode == "on"
                   else "Payment service restored to healthy state",
    })


def _response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }
