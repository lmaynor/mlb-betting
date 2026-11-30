#!/usr/bin/env python3
"""End-to-end self-test of the home-feed ingest, run from this VM.

Sends HMAC-signed synthetic plays with test=true (they land in
../nba_homefeed_selftest.jsonl, never in the audit tape), plus the
negative cases: bad signature, stale timestamp (replay window),
impossible state jump, oversized play. Verifies the written rows carry
cloud_ingest_utc stamps and sane hop_ms, that the production events
file stays clean, and that a test heartbeat does not disturb the real
HEALTHY/DEGRADED/DARK state.
"""
import hashlib, hmac, json, os, sys, time
from datetime import datetime, timezone

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
NBA_DIR = os.path.dirname(HERE)
URL = f"http://127.0.0.1:{os.environ.get('HOMEFEED_PORT', '8643')}/ingest"
STATUS_URL = URL.replace("/ingest", "/status")
GID = "TEST000001"

with open(os.path.join(HERE, "ingest_secret.txt")) as f:
    SECRET = bytes.fromhex(f.read().strip())

def post(payload, ts_offset=0.0, bad_sig=False):
    raw = json.dumps(payload).encode()
    ts_str = f"{time.time() + ts_offset:.3f}"
    sig = hmac.new(SECRET, (ts_str + ".").encode() + raw,
                   hashlib.sha256).hexdigest()
    if bad_sig:
        sig = "00" * 32
    return requests.post(URL, data=raw,
                         headers={"Content-Type": "application/json",
                                  "X-HF-Timestamp": ts_str,
                                  "X-HF-Signature": sig}, timeout=5)

def play(num, hs, as_, period=3, clock="PT7M30.00S", revised=False,
         desc="self-test play"):
    p = {"game_id": GID, "actionNumber": num, "period": period,
         "clock": clock, "scoreHome": hs, "scoreAway": as_,
         "actionType": "2pt", "subType": "Jump Shot",
         "description": desc, "teamTricode": "TST", "teamId": 0,
         "playerName": "Self Test", "personId": 0,
         "shotResult": "Made", "timeActual": "2026-11-29T22:00:00Z",
         "home_recv_t": time.time(),
         "home_recv_utc": datetime.now(timezone.utc).isoformat()}
    if revised:
        p["revised"] = True
    return p

results = []
def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(f"{'PASS' if cond else 'FAIL'}  {name}  {detail}")

# 1. test heartbeat
r = post({"type": "heartbeat", "test": True, "seq": 1,
          "home_utc": datetime.now(timezone.utc).isoformat(),
          "active_games": 1, "http_200_count": 10, "http_304_count": 4,
          "error_streak": 0, "p95_cdn_ms": 120.0, "ban_lock": False})
check("test heartbeat accepted", r.status_code == 200, f"HTTP {r.status_code}")
hb_resp = r.json() if r.status_code == 200 else {}
check("heartbeat returns cloud stamps",
      "cloud_recv_utc" in hb_resp and "cloud_send_utc" in hb_resp)

# 2. three good plays in one batch
r = post({"type": "plays", "test": True, "plays": [
    play(100, 70, 68, clock="PT7M30.00S"),
    play(101, 73, 68, clock="PT7M12.00S"),
    play(102, 73, 70, clock="PT6M58.00S")]})
d = r.json() if r.status_code == 200 else {}
check("3 synthetic plays accepted", r.status_code == 200 and
      d.get("accepted") == 3, f"HTTP {r.status_code} {d}")

# 3. revised play may move a score backwards
r = post({"type": "plays", "test": True, "plays": [
    play(101, 73, 69, clock="PT7M12.00S", revised=True,
         desc="official correction")]})
d = r.json() if r.status_code == 200 else {}
check("revised play accepted", r.status_code == 200 and
      d.get("accepted") == 1, f"HTTP {r.status_code} {d}")

# 4. bad signature
r = post({"type": "plays", "test": True, "plays": [play(103, 75, 70)]},
         bad_sig=True)
check("bad signature rejected 401", r.status_code == 401,
      f"HTTP {r.status_code}")

# 5. stale timestamp (replay window)
r = post({"type": "plays", "test": True, "plays": [play(103, 75, 70)]},
         ts_offset=-120)
check("stale timestamp rejected 401", r.status_code == 401,
      f"HTTP {r.status_code}")

# 6. impossible jump (+10 in one action, not a revision)
r = post({"type": "plays", "test": True, "plays": [
    play(104, 83, 69, clock="PT6M40.00S")]})
check("impossible jump rejected 422", r.status_code == 422 and
      r.json().get("accepted") == 0, f"HTTP {r.status_code} {r.text[:100]}")

# 7. oversized play (> 64 KB)
r = post({"type": "plays", "test": True, "plays": [
    play(105, 75, 70, clock="PT6M30.00S", desc="x" * 70000)]})
check("oversized play rejected 422", r.status_code == 422,
      f"HTTP {r.status_code}")

# 8. rows on disk: stamps + hop
time.sleep(0.3)
rows = [json.loads(ln) for ln in
        open(os.path.join(NBA_DIR, "nba_homefeed_selftest.jsonl"))]
mine = [x for x in rows if x.get("gid") == GID]
check("4 rows in selftest file", len(mine) == 4, f"found {len(mine)}")
if mine:
    hops = [x["hop_ms"] for x in mine]
    check("all rows stamped cloud_ingest_utc",
          all(x.get("cloud_ingest_utc") for x in mine))
    check("feed_source is CDN_HOME",
          all(x.get("feed_source") == "CDN_HOME" for x in mine))
    check("hop_ms small on localhost", all(0 <= h < 100 for h in hops),
          f"hops_ms={hops}")
    check("hop_ok true", all(x.get("hop_ok") for x in mine))
    check("revision flagged on corrected row",
          [x for x in mine if x["action_num"] == 101][-1]["revised"] is True)
    check("governing order: ingest >= home_recv",
          all(x["cloud_ingest_t"] >= x["home_recv_t"] for x in mine))

# 9. production tape untouched by the test game
prod = open(os.path.join(NBA_DIR, "nba_homefeed_events.jsonl")).read()
check("no test rows in production events file", GID not in prod)

# 10. status: real state undisturbed, selftest heartbeat visible
s = requests.get(STATUS_URL, timeout=5).json()
check("real feed state still DARK (no home heartbeat)",
      s["state"] == "DARK" and s["last_heartbeat"] is None,
      f"state={s['state']}")
check("selftest heartbeat recorded separately",
      s.get("selftest_heartbeat_utc") is not None)
check("ingest stats count the test plays",
      s["stats"]["plays_accepted"] >= 4 and
      s["stats"]["plays_rejected"] >= 2, f"stats={s['stats']}")

bad = [n for n, ok, _ in results if not ok]
print(f"\nSELF-TEST: {len(results) - len(bad)}/{len(results)} passed")
sys.exit(1 if bad else 0)
