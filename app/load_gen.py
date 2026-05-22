#!/usr/bin/env python3
"""
load_gen.py
-----------
Generates realistic traffic against the demo payment API.
Run this in the background before your presentation starts,
then use chaos_toggle to inject the bug mid-demo.

Usage:
  # Normal traffic (run before demo starts)
  python3 load_gen.py --url https://<api-id>.execute-api.<region>.amazonaws.com/demo

  # With chaos — injects error after 60 seconds automatically
  python3 load_gen.py --url <api-url> --auto-chaos

  # Custom rate
  python3 load_gen.py --url <api-url> --rps 5
"""

import argparse
import json
import random
import time
import urllib.request
import urllib.error
import threading
import sys
from datetime import datetime

# ── Config ─────────────────────────────────────────────────────────────────

CURRENCIES = ["usd", "eur", "gbp", "sgd", "aud"]
AMOUNTS    = [500, 999, 1499, 2000, 4999, 9999, 14999]
PM_METHODS = ["pm_card_visa", "pm_card_mastercard", "pm_card_amex"]

stats = {
    "total": 0, "success": 0, "error": 0,
    "start_time": time.time()
}
lock = threading.Lock()


def make_payment(base_url):
    payload = json.dumps({
        "amount":         random.choice(AMOUNTS),
        "currency":       random.choice(CURRENCIES),
        "payment_method": random.choice(PM_METHODS),
        "order_id":       f"ord_{random.randint(100000, 999999)}",
    }).encode()

    req = urllib.request.Request(
        f"{base_url}/payment",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.loads(resp.read())
            with lock:
                stats["total"]   += 1
                stats["success"] += 1
            return True, body
    except urllib.error.HTTPError as e:
        body = json.loads(e.read())
        with lock:
            stats["total"] += 1
            stats["error"] += 1
        return False, body
    except Exception as e:
        with lock:
            stats["total"] += 1
            stats["error"] += 1
        return False, {"error": str(e)}


def toggle_chaos(base_url, mode):
    payload = json.dumps({"mode": mode}).encode()
    req = urllib.request.Request(
        f"{base_url}/chaos",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read())
    except Exception as e:
        return {"error": str(e)}


def print_stats():
    elapsed = time.time() - stats["start_time"]
    total   = stats["total"]
    success = stats["success"]
    error   = stats["error"]
    err_pct = (error / total * 100) if total > 0 else 0
    rps     = total / elapsed if elapsed > 0 else 0

    bar_len = 30
    err_bar = int(err_pct / 100 * bar_len)
    bar     = "#" * err_bar + "." * (bar_len - err_bar)

    color_err = "\033[91m" if err_pct > 10 else "\033[92m"
    reset = "\033[0m"

    print(
        f"\r[{datetime.now().strftime('%H:%M:%S')}] "
        f"Total: {total:5d} | "
        f"OK {success:5d} | "
        f"{color_err}ERR {error:4d} ({err_pct:5.1f}%){reset} | "
        f"[{bar}] | "
        f"{rps:.1f} req/s",
        end="", flush=True
    )


def main():
    parser = argparse.ArgumentParser(description="Demo load generator")
    parser.add_argument("--url",        required=True,       help="API base URL (no trailing slash)")
    parser.add_argument("--rps",        type=float, default=3, help="Requests per second (default: 3)")
    parser.add_argument("--auto-chaos", action="store_true",   help="Auto-inject bug after 60s, restore after 180s")
    parser.add_argument("--duration",   type=int,  default=600, help="Total run duration in seconds (default: 600)")
    args = parser.parse_args()

    base_url = args.url.rstrip("/")
    interval = 1.0 / args.rps
    auto_chaos = args.auto_chaos
    duration = args.duration

    print(f"\n{'='*70}")
    print(f"  AWS DevOps Agent Demo — Load Generator")
    print(f"  API: {base_url}")
    print(f"  Rate: {args.rps} req/s | Duration: {duration}s")
    if auto_chaos:
        print(f"  Auto-chaos: Bug injected at T+60s, restored at T+180s")
    print(f"{'='*70}\n")

    chaos_on  = False
    chaos_restored = False
    start = time.time()

    try:
        while time.time() - start < duration:
            elapsed = time.time() - start

            # Auto-chaos: inject bug at 60s
            if auto_chaos and elapsed > 60 and not chaos_on:
                result = toggle_chaos(base_url, "on")
                print(f"\n  [CHAOS ON]  {result.get('action', 'Bug injected')}\n")
                chaos_on = True

            # Auto-chaos: restore at 180s
            if auto_chaos and elapsed > 180 and not chaos_restored:
                result = toggle_chaos(base_url, "off")
                print(f"\n  [CHAOS OFF] {result.get('action', 'Service restored')}\n")
                chaos_restored = True

            t0 = time.time()
            make_payment(base_url)
            print_stats()

            # Maintain target RPS
            sleep_time = interval - (time.time() - t0)
            if sleep_time > 0:
                time.sleep(sleep_time)

    except KeyboardInterrupt:
        print(f"\n\n  Stopped by user. Final stats:")
        print(f"  Total: {stats['total']} | Success: {stats['success']} | Errors: {stats['error']}")
        sys.exit(0)

    print(f"\n\n  Done. Total: {stats['total']} | Success: {stats['success']} | Errors: {stats['error']}")


if __name__ == "__main__":
    main()
