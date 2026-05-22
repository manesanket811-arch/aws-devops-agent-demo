"""
payment_handler.py
------------------
Demo payment service Lambda for AWS DevOps Agent presentation.

Normal mode  → Processes payments successfully (fast, low error rate)
BREAK_MODE   → Injects a realistic "Stripe SDK breaking change" bug:
               raises InvalidRequestError on every payment call,
               simulating what happens after a bad SDK upgrade.

The bug is toggled via the BREAK_MODE environment variable so you can
flip it during your live demo without redeploying.
"""

import json
import os
import time
import random
import logging
import urllib.request
import urllib.error

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# ── Simulated Stripe SDK ──────────────────────────────────────────────────

class InvalidRequestError(Exception):
    """Simulates stripe.error.InvalidRequestError from stripe-node v13."""
    def __init__(self, message, param=None):
        self.message = message
        self.param = param
        super().__init__(message)

class StripeClientV12:
    """Simulates stripe-node v12 (working) API."""
    def create_payment_intent(self, amount, currency, payment_method, **kwargs):
        # Old API — works fine
        time.sleep(random.uniform(0.05, 0.15))
        return {
            "id": f"pi_{random.randint(100000, 999999)}",
            "amount": amount,
            "currency": currency,
            "status": "succeeded",
            "sdk_version": "12.1.0"
        }

class StripeClientV13:
    """
    Simulates stripe-node v13 (BROKEN) API.
    v13 changed paymentIntents.create() — it now requires
    'payment_method_types' as a list, not a string.
    Without that migration, every call raises InvalidRequestError.
    """
    def create_payment_intent(self, amount, currency, payment_method, **kwargs):
        # New API — breaks if caller passes old signature
        if isinstance(payment_method, str):
            raise InvalidRequestError(
                "Invalid 'payment_method_types' parameter: must be an array, not a string. "
                "See stripe-node v13 migration guide.",
                param="payment_method_types"
            )
        time.sleep(random.uniform(0.05, 0.15))
        return {
            "id": f"pi_{random.randint(100000, 999999)}",
            "amount": amount,
            "currency": currency,
            "status": "succeeded",
            "sdk_version": "13.0.0"
        }

# ── Handler ───────────────────────────────────────────────────────────────

def handler(event, context):
    break_mode  = os.environ.get("BREAK_MODE", "false").lower() == "true"
    error_rate  = int(os.environ.get("ERROR_RATE", "0"))
    service     = os.environ.get("SERVICE_NAME", "payment-service")

    logger.info(json.dumps({
        "event": "request_received",
        "service": service,
        "break_mode": break_mode,
        "path": event.get("path", "/payment"),
        "request_id": context.aws_request_id,
    }))

    # Parse body
    try:
        body = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        body = {}

    amount         = body.get("amount", 1000)
    currency       = body.get("currency", "usd")
    payment_method = body.get("payment_method", "pm_card_visa")  # string — old format
    order_id       = body.get("order_id", f"ord_{random.randint(10000, 99999)}")

    # Random error injection (for realistic background noise)
    if error_rate > 0 and random.randint(1, 100) <= error_rate:
        logger.error(json.dumps({
            "event": "random_error",
            "order_id": order_id,
            "error": "Transient upstream error"
        }))
        return _error_response(500, "Upstream error", order_id)

    # Choose SDK version
    stripe = StripeClientV13() if break_mode else StripeClientV12()

    try:
        result = stripe.create_payment_intent(
            amount=amount,
            currency=currency,
            payment_method=payment_method,
        )

        logger.info(json.dumps({
            "event": "payment_succeeded",
            "order_id": order_id,
            "payment_intent_id": result["id"],
            "sdk_version": result["sdk_version"],
            "duration_ms": random.randint(80, 200),
        }))

        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({
                "success": True,
                "order_id": order_id,
                "payment_intent_id": result["id"],
                "amount": amount,
                "currency": currency,
                "status": "succeeded",
            })
        }

    except InvalidRequestError as e:
        # This is the bug that DevOps Agent will investigate
        logger.error(json.dumps({
            "event": "stripe_sdk_error",
            "order_id": order_id,
            "error_type": "InvalidRequestError",
            "error_message": e.message,
            "error_param": e.param,
            "sdk_version": "13.0.0",
            "note": "Breaking change in stripe-node v13 — payment_method must be array",
        }))

        return _error_response(
            500,
            f"Stripe SDK error: {e.message}",
            order_id,
            error_code="invalid_request_error",
            error_param=e.param,
        )

    except Exception as e:
        logger.error(json.dumps({
            "event": "unexpected_error",
            "order_id": order_id,
            "error": str(e),
        }))
        return _error_response(500, "Internal server error", order_id)


def _error_response(status_code, message, order_id, **kwargs):
    body = {
        "success": False,
        "order_id": order_id,
        "error": message,
        **kwargs,
    }
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }
