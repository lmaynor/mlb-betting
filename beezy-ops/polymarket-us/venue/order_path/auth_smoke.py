#!/usr/bin/env python3
"""One-shot auth smoke with DUMMY keys — the order path's acceptance
check that the signing path reaches the venue and is rejected.

Uses a format-valid but certainly-fake key pair (a fixed UUID and the
base64 of 32 0x01 bytes). Expected outcome: an authentication error
from the venue (401 / AuthenticationError). A success would mean the
keys were real, which these are not. No real key material is ever
used by this script; real keys are owner-provisioned in the
environment only, and this script deliberately does NOT read them.
"""
import base64
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.dirname(os.path.abspath(__file__)))))

DUMMY_KEY_ID = "00000000-0000-0000-0000-000000000000"
DUMMY_SECRET = base64.b64encode(b"\x01" * 32).decode()


def main() -> int:
    for var in ("no_proxy", "NO_PROXY"):
        val = os.environ.get(var)
        if val and "[" in val:
            os.environ[var] = ",".join(
                p for p in val.split(",") if "[" not in p)
    from polymarket_us import PolymarketUS
    from polymarket_us import AuthenticationError
    client = PolymarketUS(key_id=DUMMY_KEY_ID, secret_key=DUMMY_SECRET)
    try:
        client.orders.list({"limit": 1})
    except AuthenticationError as e:
        print(f"AUTH_REJECTED_AS_EXPECTED: {type(e).__name__}: {e}")
        return 0
    except Exception as e:
        print(f"AUTH_OTHER_ERROR: {type(e).__name__}: {e}")
        return 0 if "401" in str(e) or "403" in str(e) else 1
    print("UNEXPECTED: dummy keys were accepted — investigate")
    return 1


if __name__ == "__main__":
    sys.exit(main())
