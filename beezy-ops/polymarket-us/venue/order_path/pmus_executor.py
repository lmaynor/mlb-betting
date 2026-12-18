#!/usr/bin/env python3
"""Polymarket US order path CLI.

Modes:
  --mode dry (default)  Construction + caps + preview-shape only,
                        against a RecordingClient with no network
                        capability. Prints WOULD_SUBMIT or REFUSED.
  --mode live           The gated path. In the shipped state (the
                        triple lock unsatisfied) it exits 2 with
                        REFUSED before constructing anything and
                        writes nothing.
  --reconcile-only      Read-only account check through the SDK
                        (balances/positions/open orders vs the
                        ledger). Requires owner-provisioned keys in
                        the environment; run by the owner at arming
                        time, per BUILD-REPORT.md.

Nothing in this CLI sets env vars, removes LIVE.LOCK, or provisions
keys. Arming is an owner action, never a code path.
"""
import argparse
import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))

from venue.order_path import config as cfgmod          # noqa: E402
from venue.order_path.config import PMUSExecConfig     # noqa: E402
from venue.order_path.ledger import NightLedger        # noqa: E402
from venue.order_path.orders import OrderIntent, OrderRejected  # noqa: E402
from venue.order_path.venue import (PMUSVenue, RecordingClient,  # noqa: E402
                                    NotArmedError, KeysMissingError)


def tonight() -> str:
    return datetime.now(ZoneInfo("America/New_York")).strftime("%Y-%m-%d")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("dry", "live"), default="dry")
    ap.add_argument("--reconcile-only", action="store_true")
    ap.add_argument("--slug")
    ap.add_argument("--price", type=float)
    ap.add_argument("--qty", type=float)
    ap.add_argument("--intent", default="ORDER_INTENT_BUY_LONG")
    ap.add_argument("--night", default=None)
    args = ap.parse_args(argv)

    cfg = PMUSExecConfig.load()
    ledger = NightLedger.load(cfgmod.STATE_PATH)
    audit_path = cfgmod.AUDIT_PATH

    if args.reconcile_only:
        venue = PMUSVenue(cfg, ledger, audit_path)
        try:
            report = venue.reconcile()
        except KeysMissingError as e:
            print(f"REFUSED: {e}")
            return 2
        print(f"reconcile ok={report['ok']} {report}")
        return 0 if report["ok"] else 3

    if not (args.slug and args.price is not None and args.qty is not None):
        ap.error("--slug, --price and --qty are required")

    intent = OrderIntent(market_slug=args.slug, intent=args.intent,
                         limit_price=args.price, quantity=args.qty,
                         night=args.night or tonight())
    try:
        intent.validate()
    except OrderRejected as e:
        print(f"REFUSED {e.reason}: {e.detail}")
        return 2

    if args.mode == "dry":
        venue = PMUSVenue(cfg, ledger, audit_path,
                          client_factory=lambda env=None: RecordingClient())
        venue.inject_client(RecordingClient())
        verdict = venue.dry_verdict(intent)
        print(verdict)
        return 0

    # live mode: refuse on the lock before anything is constructed
    # (the venue re-checks again inside submit — defense in depth).
    if not cfgmod.live_armed():
        print("REFUSED NOT_ARMED: triple lock not satisfied "
              f"({cfgmod.LIVE_ENV}=1 + {cfgmod.PROD_ARM_ENV}=1 + "
              "LIVE.LOCK removed)")
        return 2
    venue = PMUSVenue(cfg, ledger, audit_path)
    try:
        venue.preview(intent)          # requires keys; still no write
        result = venue.submit(intent)
    except NotArmedError as e:
        print(f"REFUSED NOT_ARMED: {e}")
        return 2
    except KeysMissingError as e:
        print(f"REFUSED: {e}")
        return 2
    print(result)
    if result.get("verdict") == "SUBMITTED":
        ledger.save(cfgmod.STATE_PATH)
        return 0
    return 3


if __name__ == "__main__":
    sys.exit(main())
