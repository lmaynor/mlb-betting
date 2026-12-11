#!/usr/bin/env python3
"""step2_auth_retest.py -- Spec Step 2: the 5-minute authenticated read-only retest.

Spec: ~/workspace/beezy/argon-rulings/RUL-20261125-rfq-widespread-spec-verbatim.md, Half 1, Step 2.
Run this ONLY after Luc has re-stored the Kalshi production key ID (Spec Step 1).

What it does, in order:
  1. FAIL-SAFE GATE: reads the stored key ID and asserts it is exactly 36 bytes of
     ASCII in UUID shape. If not, it prints the observed LENGTH (never the value)
     and exits 2 WITHOUT making any Kalshi call. A premature run fails safe.
  2. Loads the production private key, parses it, and runs a local RSA-PSS sign
     smoke test (Spec Step 1's signing criterion).
  3. Builds the recorder's own RFQReadOnlyClient and probes, 20 rounds at 15 s
     intervals (~5 minutes): GET /exchange/status, GET /portfolio/balance,
     GET /communications/rfqs. PASS = 20/20 rounds with all three endpoints
     returning HTTP 200 and payloads structurally valid for the tape v2
     recorder's intake (each RFQ carries an id). Any failure ends the run FAIL.

Read-only by construction, twice over: this script only calls GET helpers, and
KalshiClient.request() raises ProductionNotEnabled on any non-GET for the
production-readonly env before touching the network. Zero POSTs, zero orders.

Credential sources (first that works wins):
  a. Env vars KALSHI_PROD_API_KEY_ID / KALSHI_PROD_PRIVATE_KEY_PEM (the Cloud Run
     secret-env pattern; also how a VPS run injects them), or
  b. GCP Secret Manager via the gcloud CLI (secrets kalshi-prod-api-key-id and
     kalshi-prod-private-key, project concrete-crow-445205-m4). Values are held
     in memory only: never printed, never written to disk.

Run (from anywhere; BEEZY_REPO only if the repo lives somewhere else):
  ~/workspace/mod04d-fix/ci-venv/bin/python ~/workspace/beezy/rfq-deploy-prep/step2_auth_retest.py

Exit codes: 0 = PASS (Step 2 cleared), 1 = FAIL (a probe failed), 2 = REFUSED
(key-ID gate or credential load failed; no Kalshi call was made).
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import time

PROJECT = "concrete-crow-445205-m4"
KEY_ID_SECRET = "kalshi-prod-api-key-id"
PRIVATE_KEY_SECRET = "kalshi-prod-private-key"
GCLOUD = os.path.expanduser("~/google-cloud-sdk/bin/gcloud")
ROUNDS = 20
INTERVAL_S = 15.0
UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")

REPO = os.environ.get("BEEZY_REPO", os.path.expanduser("~/workspace/mlb-betting-main"))
sys.path.insert(0, REPO)


def _from_secret_manager(secret: str) -> bytes:
    out = subprocess.run(
        [GCLOUD, "secrets", "versions", "access", "latest",
         f"--secret={secret}", f"--project={PROJECT}"],
        capture_output=True, check=True, timeout=60,
    )
    return out.stdout


def _load_key_id() -> str:
    env_id = os.environ.get("KALSHI_PROD_API_KEY_ID")
    if env_id:
        return env_id
    return _from_secret_manager(KEY_ID_SECRET).decode("ascii", errors="replace")


def _load_private_key_pem() -> bytes:
    env_pem = os.environ.get("KALSHI_PROD_PRIVATE_KEY_PEM")
    if env_pem:
        return env_pem.encode()
    return _from_secret_manager(PRIVATE_KEY_SECRET)


def main() -> int:
    print("=== Step 2 retest: credential gate ===")
    # The key ID is loaded and gated FIRST, alone: nothing else is read and no
    # Kalshi call happens until this gate passes.
    try:
        key_id = _load_key_id()
    except Exception as e:  # noqa: BLE001 -- refuse cleanly, no Kalshi call made
        print(f"REFUSED: could not read the stored key ID ({e!r}). No Kalshi call was made.")
        return 2

    # --- Fail-safe gate: the exact Spec Step 1 pass criterion, length/shape only.
    raw = key_id.encode("utf-8", errors="replace")
    if len(raw) != 36 or not key_id.isascii() or not UUID_RE.match(key_id or ""):
        print(f"REFUSED: stored key ID fails the Step 1 criterion: length={len(raw)} "
              f"(expected exactly 36 ASCII chars, UUID shape). "
              "The key ID has not been re-stored correctly yet. No Kalshi call was made.")
        return 2
    print("Key ID gate: exactly 36 ASCII chars, UUID shape. OK (value not shown).")

    try:
        pem = _load_private_key_pem()
    except Exception as e:  # noqa: BLE001
        print(f"REFUSED: could not load the private key ({e!r}). No Kalshi call was made.")
        return 2

    # --- Local signing smoke (Spec Step 1: RSA-PSS signing must succeed locally).
    from mlb.execution.kalshi.client import load_private_key, sign

    try:
        key = load_private_key(pem)
        sig = sign(key, "0GET/trade-api/v2/exchange/status")
        assert sig
    except Exception as e:  # noqa: BLE001
        print(f"REFUSED: private key load/sign failed ({e!r}). No Kalshi call was made.")
        return 2
    print("Private key: parses and signs locally. OK.")

    # --- Probes through the recorder's own read-only client.
    from mlb.execution.kalshi.client import KalshiAPIError
    from mlb.execution.kalshi.rfq_client import RFQReadOnlyClient

    client = RFQReadOnlyClient(key_id, pem)
    print(f"=== Probing {ROUNDS} rounds x {INTERVAL_S:.0f}s "
          f"(status + balance + RFQs per round) ===")
    for rnd in range(1, ROUNDS + 1):
        t0 = time.monotonic()
        try:
            status = client.exchange_status()
            if not isinstance(status, dict) or "exchange_active" not in status:
                raise AssertionError(f"exchange/status payload malformed: keys={sorted(status) if isinstance(status, dict) else type(status)}")
            balance = client.get_balance()
            if not isinstance(balance, dict) or "balance" not in balance:
                raise AssertionError("portfolio/balance payload malformed: no 'balance' key")
            rfqs = client.get_rfqs(status="open", limit=100)
            if not isinstance(rfqs, list):
                raise AssertionError(f"communications/rfqs payload malformed: {type(rfqs)}")
            for r in rfqs:
                if not isinstance(r, dict) or not (r.get("id") or r.get("rfq_id")):
                    raise AssertionError("an RFQ record carries no id: tape v2 intake would reject it")
        except KalshiAPIError as e:
            print(f"FAIL at round {rnd}/{ROUNDS}: Kalshi HTTP {e.status} on {e.method} {e.path}. "
                  "Stop: fix auth before touching host placement (Spec Step 2 fail criterion).")
            return 1
        except Exception as e:  # noqa: BLE001
            print(f"FAIL at round {rnd}/{ROUNDS}: {e!r}. "
                  "Stop: fix auth before touching host placement (Spec Step 2 fail criterion).")
            return 1
        print(f"  round {rnd:2d}/{ROUNDS}: 200/200/200, rfqs_open={len(rfqs)}, "
              f"exchange_active={status.get('exchange_active')}, trading_active={status.get('trading_active')}")
        if rnd < ROUNDS:
            time.sleep(max(0.0, INTERVAL_S - (time.monotonic() - t0)))

    print(f"PASS: {ROUNDS}/{ROUNDS} rounds clean, zero non-200 responses, payloads parse. "
          "Spec Step 2 cleared; proceed to Step 3 (host placement test).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
