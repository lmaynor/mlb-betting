#!/usr/bin/env python3
"""NBA home-feed cloud ingest (RUL-20261129-nba-home-feed-design, Step 2).

Accepts signed pushes from the owner's home-PC poller, verifies them,
stamps cloud_ingest_utc (the governing timestamp), and appends play rows
to ../nba_homefeed_events.jsonl in the same JSONL conventions as the
other NBA capture files, so the Stage 0 audit can join on
(gid, period, clock_sec, hs, as) and grade staleness from
cloud_ingest_utc.

Security posture (per the ruling):
  - HMAC-SHA256 over "<timestamp>.<raw body>", header X-HF-Signature,
    with a +/-30 s replay window (X-HF-Timestamp, sender epoch seconds).
  - The secret is ingest-only (ingest_secret.txt next to this file). It
    grants nothing but the right to append play rows here. No trading
    credentials exist anywhere in this system.
  - Schema validation: play objects <= 64 KB, required fields typed,
    impossible state jumps rejected (single-action point delta > 4, or
    non-monotonic clock/score) unless the action is flagged revised.
  - Rate limit: 20 requests/second.
  - TRANSPORT GAP (honest): this Stage 0 build serves plain HTTP. The
    ruling's production transport is WSS/TLS over a Tailscale ACL. HMAC
    still authenticates every payload and rejects tampering/replay, but
    payloads are not confidential in transit until the Dec 1 hardening
    (Tailscale or TLS) lands. See RUNBOOK.md.

Messages (POST /ingest, JSON body):
  {"type": "plays", "plays": [ <cdn action + home stamps>, ... ]}
  {"type": "heartbeat", "seq": n, "home_utc": iso, "active_games": n,
   "http_200_count": n, "http_304_count": n, "error_streak": n,
   "p95_cdn_ms": f, "ban_lock": bool}
Either may carry "test": true, which routes rows to
../nba_homefeed_selftest.jsonl and keeps test state fully separate.

GET /status returns the heartbeat state machine
(HEALTHY / DEGRADED / DARK) also kept in homefeed_status.json.
"""
import hashlib, hmac, json, os, re, sys, threading, time
from collections import deque
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
NBA_DIR = os.path.dirname(HERE)
EVENTS_OUT = os.path.join(NBA_DIR, "nba_homefeed_events.jsonl")
SELFTEST_OUT = os.path.join(NBA_DIR, "nba_homefeed_selftest.jsonl")
HB_OUT = os.path.join(HERE, "homefeed_heartbeats.jsonl")
STATUS_OUT = os.path.join(HERE, "homefeed_status.json")
SECRET_PATH = os.path.join(HERE, "ingest_secret.txt")

PORT = int(os.environ.get("HOMEFEED_PORT", "8643"))
REPLAY_WINDOW_S = 30.0
MAX_PLAY_BYTES = 64 * 1024
MAX_BODY_BYTES = 512 * 1024
RATE_LIMIT_PER_S = 20

def now():
    return time.time()

def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()

def load_secret():
    with open(SECRET_PATH) as f:
        s = f.read().strip()
    return bytes.fromhex(s)

SECRET = load_secret()

def sign(ts_str, raw_body):
    return hmac.new(SECRET, (ts_str + ".").encode() + raw_body,
                    hashlib.sha256).hexdigest()

def clock_seconds(clock):
    """liveData clock: ISO-8601 duration 'PT10M23.00S' remaining."""
    if not clock:
        return None
    m = re.match(r"PT(?:(\d+)M)?([\d.]+)S", str(clock))
    if not m:
        return None
    return int(m.group(1) or 0) * 60 + float(m.group(2))

# ---------------- shared state ----------------
lock = threading.Lock()
status_lock = threading.Lock()   # serializes status-file write+replace
game_state = {}        # (test, gid) -> {period, clock_sec, hs, as}
req_times = deque()    # /ingest POST receipt times (rate limit)
hb = {"received": False, "t": 0.0, "data": None, "state": "DARK",
      "detail": "no heartbeat received yet"}
hb_test = {"received": False, "t": 0.0, "data": None}
stats = {"plays_accepted": 0, "plays_rejected": 0, "heartbeats": 0,
         "auth_failures": 0, "started": iso(now())}

f_events = open(EVENTS_OUT, "a", buffering=1)
f_selftest = open(SELFTEST_OUT, "a", buffering=1)
f_hb = open(HB_OUT, "a", buffering=1)

def log(msg):
    print(f"[{iso(now())}] {msg}", flush=True)

def hb_state_for(age, data):
    if data is None:
        return "DARK", "no heartbeat received yet"
    if data.get("ban_lock"):
        return "DARK", "ban lock reported by home poller (403/429 halt)"
    es = int(data.get("error_streak") or 0)
    if age > 15 or es >= 3:
        return "DARK", f"heartbeat age {age:.1f}s, error_streak {es}"
    if age > 10 or es >= 1:
        return "DEGRADED", f"heartbeat age {age:.1f}s, error_streak {es}"
    return "HEALTHY", "ok"

def write_status():
  with status_lock:
    with lock:
        age = now() - hb["t"] if hb["received"] else None
        state, detail = (hb_state_for(age, hb["data"]) if hb["received"]
                         else ("DARK", "no heartbeat received yet"))
        prev = hb["state"]
        hb["state"] = state
        doc = {
            "updated_utc": iso(now()),
            "feed_source": "CDN_HOME",
            "state": state,
            "detail": detail,
            "heartbeat_age_s": round(age, 2) if age is not None else None,
            "last_heartbeat": hb["data"],
            "last_heartbeat_utc": iso(hb["t"]) if hb["received"] else None,
            "selftest_heartbeat_utc": (iso(hb_test["t"])
                                       if hb_test["received"] else None),
            "stats": dict(stats),
            "governing_timestamp": "cloud_ingest_utc",
        }
    tmp = f"{STATUS_OUT}.{os.getpid()}.{threading.get_ident()}.tmp"
    with open(tmp, "w") as f:
        json.dump(doc, f, indent=1)
    os.replace(tmp, STATUS_OUT)
    if prev != state:
        log(f"home feed state: {prev} -> {state} ({detail})")
    return doc

def status_ticker():
    while True:
        try:
            write_status()
        except Exception as e:
            log(f"status write error: {e}")
        time.sleep(2)

# ---------------- validation ----------------
def validate_play(p, test):
    """Return (row, None) or (None, reason)."""
    if not isinstance(p, dict):
        return None, "play is not an object"
    if len(json.dumps(p)) > MAX_PLAY_BYTES:
        return None, "play exceeds 64 KB"
    gid = p.get("game_id") or p.get("gid")
    num = p.get("actionNumber", p.get("action_num"))
    period = p.get("period")
    clock = p.get("clock")
    hs, as_ = p.get("scoreHome"), p.get("scoreAway")
    if not gid or not isinstance(gid, str):
        return None, "missing game_id"
    if not isinstance(num, int) or num < 0:
        return None, "missing/invalid actionNumber"
    if not isinstance(period, int) or not (1 <= period <= 8):
        return None, "missing/invalid period"
    csec = clock_seconds(clock)
    if csec is None:
        return None, "missing/invalid clock"
    if not isinstance(hs, int) or not isinstance(as_, int) or hs < 0 or as_ < 0:
        return None, "missing/invalid scores"
    home_recv_t = p.get("home_recv_t")
    if not isinstance(home_recv_t, (int, float)):
        return None, "missing home_recv_t"
    revised = bool(p.get("revised"))
    key = (test, gid)
    with lock:
        st = game_state.get(key)
        if st is not None and not revised:
            d_h, d_a = hs - st["hs"], as_ - st["as"]
            if d_h < 0 or d_a < 0:
                return None, "score moved backwards without revision flag"
            if d_h + d_a > 4:
                return None, f"impossible single-action point delta {d_h + d_a}"
            if period == st["period"] and csec > st["clock_sec"] + 0.01:
                return None, "clock moved backwards without revision flag"
            if period < st["period"]:
                return None, "period moved backwards without revision flag"
        # accept: advance state (revisions re-anchor it)
        game_state[key] = {"period": period, "clock_sec": csec,
                           "hs": hs, "as": as_}
    t_ing = now()
    hop_ms = round((t_ing - float(home_recv_t)) * 1000.0, 2)
    row = {
        "t": round(t_ing, 3), "ts": iso(t_ing), "kind": "play",
        "feed_source": "CDN_HOME",
        "gid": gid, "game_id": gid,
        "action_num": num, "action_number": num,
        "period": period, "clock": clock, "clock_sec": csec,
        "hs": hs, "as": as_, "score_h": hs, "score_a": as_,
        "action_type": p.get("actionType"), "sub_type": p.get("subType"),
        "descriptor": p.get("descriptor"), "text": p.get("description"),
        "team": p.get("teamTricode"), "team_id": p.get("teamId"),
        "player": p.get("playerName"), "person_id": p.get("personId"),
        "shot_result": p.get("shotResult"),
        "nba_time_actual": p.get("timeActual"),
        "home_recv_utc": p.get("home_recv_utc") or iso(float(home_recv_t)),
        "home_recv_t": float(home_recv_t),
        "cloud_ingest_utc": iso(t_ing), "cloud_ingest_t": round(t_ing, 3),
        "hop_ms": hop_ms,
        "hop_ok": -50.0 <= hop_ms <= 500.0,
        "revised": revised,
    }
    return row, None

# ---------------- HTTP ----------------
class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def _reply(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path in ("/status", "/health"):
            doc = write_status()
            self._reply(200, doc)
        else:
            self._reply(404, {"error": "not found"})

    def do_POST(self):
        t_recv = now()
        if self.path != "/ingest":
            return self._reply(404, {"error": "not found"})
        with lock:
            while req_times and req_times[0] < t_recv - 1.0:
                req_times.popleft()
            if len(req_times) >= RATE_LIMIT_PER_S:
                return self._reply(429, {"error": "rate limit"})
            req_times.append(t_recv)
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            return self._reply(400, {"error": "bad content-length"})
        if n <= 0 or n > MAX_BODY_BYTES:
            return self._reply(413, {"error": "body size out of bounds"})
        raw = self.rfile.read(n)
        ts_str = self.headers.get("X-HF-Timestamp") or ""
        sig = self.headers.get("X-HF-Signature") or ""
        try:
            ts_val = float(ts_str)
        except ValueError:
            with lock:
                stats["auth_failures"] += 1
            return self._reply(401, {"error": "bad timestamp"})
        if abs(t_recv - ts_val) > REPLAY_WINDOW_S:
            with lock:
                stats["auth_failures"] += 1
            return self._reply(401, {"error": "timestamp outside replay window"})
        if not hmac.compare_digest(sign(ts_str, raw), sig):
            with lock:
                stats["auth_failures"] += 1
            return self._reply(401, {"error": "bad signature"})
        try:
            msg = json.loads(raw)
        except Exception:
            return self._reply(400, {"error": "body is not JSON"})
        test = bool(msg.get("test"))
        mtype = msg.get("type")
        if mtype == "heartbeat":
            data = {k: msg.get(k) for k in
                    ("seq", "home_utc", "active_games", "http_200_count",
                     "http_304_count", "error_streak", "p95_cdn_ms",
                     "ban_lock")}
            with lock:
                if test:
                    hb_test.update(received=True, t=t_recv, data=data)
                else:
                    hb.update(received=True, t=t_recv, data=data)
                    stats["heartbeats"] += 1
                f_hb.write(json.dumps({
                    "t": round(t_recv, 3), "ts": iso(t_recv),
                    "kind": "heartbeat", "test": test, **data}) + "\n")
            write_status()
            # 4-timestamp clock math for the home side: it has its own
            # send/receive stamps; we return our receive + send stamps.
            return self._reply(200, {"ok": True,
                                     "cloud_recv_utc": iso(t_recv),
                                     "cloud_send_utc": iso(now())})
        if mtype == "plays":
            plays = msg.get("plays")
            if not isinstance(plays, list) or not plays:
                return self._reply(400, {"error": "plays must be a non-empty list"})
            out = f_selftest if test else f_events
            accepted, rejected = 0, []
            rows = []
            for p in plays:
                row, err = validate_play(p, test)
                if row is None:
                    rejected.append(err)
                    with lock:
                        stats["plays_rejected"] += 1
                else:
                    rows.append(row)
                    accepted += 1
                    with lock:
                        stats["plays_accepted"] += 1
            with lock:
                for row in rows:
                    out.write(json.dumps(row) + "\n")
            return self._reply(200 if accepted else 422,
                               {"ok": accepted > 0, "accepted": accepted,
                                "rejected": rejected})
        return self._reply(400, {"error": f"unknown type {mtype!r}"})

def main():
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    threading.Thread(target=status_ticker, daemon=True).start()
    write_status()
    log(f"home-feed ingest listening on 0.0.0.0:{PORT} "
        f"(plain HTTP - see transport gap note); events -> {EVENTS_OUT}")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass

if __name__ == "__main__":
    main()
