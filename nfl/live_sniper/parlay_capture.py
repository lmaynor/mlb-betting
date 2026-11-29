"""ParlayAPI live play-by-play capture for the BAL@HOU worked test
(MAK-05; owner authorization Nov 29: ParlayAPI credits green-lit from
the testing fund for the sniper's measurement work).

Purpose: an independent, timestamped event clock for one game, as a
cross-check on our ESPN poll feed (15s cadence) and the Kalshi tape.
ParlayAPI PBP arrives over SSE (GET /v1/sports/{sport}/live/sse,
5 credits per connection per the published credit table); every frame
is banked verbatim with our receive timestamp so the memo can compare
event clocks honestly.

The API key is read from the PARLAY_API_KEY environment variable
(populated from GCP Secret Manager by the launcher); it is never
written to disk by this script. Usage accounting (calls, per-call
credit costs from the published table, and any credit headers the API
returns) is appended to parlay_usage.jsonl next to the capture.
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone

import requests

BASE = "https://parlay-api.com"
SPORT = "americanfootball_nfl"
OUT_DIR = "/home/hatch/workspace/beezy/live-odds-measurement"
UA = {"User-Agent": "Beezy Research (beezy.fyi; research@beezy.fyi)"}

# Published credit costs (api.parlay-api.com/docs, checked 2026-11-29)
CREDIT_COSTS = {"live_sse_connect": 5, "live_points": 1, "sports_list": 0}


def _now():
    t = time.time()
    return t, datetime.fromtimestamp(t, timezone.utc).isoformat()


def _log_usage(kind: str, credits: int, extra: dict | None = None):
    t, ts = _now()
    row = {"t": t, "ts": ts, "kind": kind, "credits": credits}
    if extra:
        row.update(extra)
    with open(f"{OUT_DIR}/parlay_usage.jsonl", "a") as f:
        f.write(json.dumps(row) + "\n")


def _credit_headers(resp) -> dict:
    return {k: v for k, v in resp.headers.items()
            if "credit" in k.lower() or "ratelimit" in k.lower()
            or "x-usage" in k.lower()}


def points_snapshot(key: str) -> dict | None:
    """One REST PBP snapshot (1 credit). Used at startup and on SSE
    reconnect to re-sync state, per the vendor's own guidance."""
    try:
        r = requests.get(f"{BASE}/v1/sports/{SPORT}/live/points",
                         headers={"X-API-Key": key, **UA}, timeout=20)
        _log_usage("live_points", CREDIT_COSTS["live_points"],
                   {"status": r.status_code,
                    "headers": _credit_headers(r)})
        if r.status_code == 200:
            t, ts = _now()
            with open(f"{OUT_DIR}/parlay_points.jsonl", "a") as f:
                f.write(json.dumps({"t": t, "ts": ts,
                                    "body": r.json()}) + "\n")
            return r.json()
        print(f"[parlay] points snapshot HTTP {r.status_code}: "
              f"{r.text[:200]}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[parlay] points snapshot failed: {e}", flush=True)
    return None


def sse_capture(key: str) -> int:
    """Stream PBP frames until the connection drops or all games are
    final. Returns process exit code: 0 = clean finish (caller stops),
    1 = drop (caller restarts)."""
    url = f"{BASE}/v1/sports/{SPORT}/live/sse"
    with requests.get(url, headers={"X-API-Key": key, **UA},
                      stream=True, timeout=(10, 90)) as r:
        _log_usage("live_sse_connect", CREDIT_COSTS["live_sse_connect"],
                   {"status": r.status_code,
                    "headers": _credit_headers(r)})
        if r.status_code != 200:
            print(f"[parlay] SSE connect HTTP {r.status_code}: "
                  f"{r.text[:300]}", flush=True)
            return 1
        print(f"[parlay] SSE connected {datetime.now(timezone.utc)}",
              flush=True)
        out = open(f"{OUT_DIR}/parlay_pbp.jsonl", "a")
        event_buf = []
        for raw in r.iter_lines(decode_unicode=True):
            t, ts = _now()
            if raw is None:
                continue
            if raw == "":
                if event_buf:
                    out.write(json.dumps(
                        {"t": t, "ts": ts,
                         "frame": "\n".join(event_buf)}) + "\n")
                    out.flush()
                    event_buf = []
                continue
            event_buf.append(raw)
        out.close()
    return 1


def main() -> int:
    key = os.environ.get("PARLAY_API_KEY", "").strip()
    if not key:
        print("[parlay] PARLAY_API_KEY not set", flush=True)
        return 2
    points_snapshot(key)
    return sse_capture(key)


if __name__ == "__main__":
    sys.exit(main())
