#!/usr/bin/env python3
"""Settlement join probe (read-only). GETs a handful of markets whose tickers are banked
in tonight's tape: 3 admitted-fire legs (Thanksgiving games, expect NOT settled) and
4 Wednesday Nov 25 legs (expect finalized with a result). Key ID gated by length/shape
only; no credential value is ever printed."""
import os, re, subprocess, sys

PROJECT = "concrete-crow-445205-m4"
GCLOUD = os.path.expanduser("~/google-cloud-sdk/bin/gcloud")
REPO = os.environ.get("BEEZY_REPO", os.path.expanduser("~/workspace/mlb-betting-main"))
sys.path.insert(0, REPO)
UUID_RE = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")

def sm(secret):
    return subprocess.run([GCLOUD, "secrets", "versions", "access", "latest",
                           f"--secret={secret}", f"--project={PROJECT}"],
                          capture_output=True, check=True, timeout=60).stdout

key_id = sm("kalshi-prod-api-key-id").decode("ascii", errors="replace")
if len(key_id.encode()) != 36 or not UUID_RE.match(key_id or ""):
    print(f"REFUSED: key ID gate failed (length={len(key_id.encode())}). No Kalshi call made.")
    raise SystemExit(2)
print("key ID gate OK (36 chars, UUID shape; value not shown)")
pem = sm("kalshi-prod-private-key")

from mlb.execution.kalshi.rfq_client import RFQReadOnlyClient
client = RFQReadOnlyClient(key_id, pem)

FIRE = ["KXNFLPASSTDSPROT-26NOV26CHIDET-CHICWILLIAMS18-2",
        "KXNFLPASSTDSPROT-26NOV26CHIDET-DETJGOFF16-1",
        "KXNFLPASSTDSPROT-26NOV26KCBUF-BUFJALLEN17-1"]
WED = ["KXNBAGAME-26NOV25BKNMIL-BKN",
       "KXNCAAMBGAME-26NOV25EMUUTEP-UTEP",
       "KXNFLTOTAL-26NOV25GBLAR-52",
       "KXNBAGAME-26NOV25SACGSW-GSW"]

for label, tickers in (("FIRE (Thanksgiving, expect unsettled)", FIRE), ("WEDNESDAY Nov 25 (expect finalized)", WED)):
    print(f"--- {label} ---")
    for t in tickers:
        try:
            m = client.get_market(t)
            mk = m.get("market", m) if isinstance(m, dict) else {}
            print(f"{t}  status={mk.get('status')}  result={mk.get('result')!r}  close_time={mk.get('close_time')}")
        except Exception as e:
            print(f"{t}  ERROR {e!r}")
