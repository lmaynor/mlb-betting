#!/usr/bin/env python3
"""NBA home-PC league-feed poller + diff forwarder.
RUL-20261129-nba-home-feed-design, Step 2.

Runs on the owner's home PC (residential connection). Polls the NBA's
own live feed (cdn.nba.com liveData) the polite way - browser TLS
impersonation, conditional GETs, jittered cadence - and pushes ONLY new
or changed plays to the cloud ingest, HMAC-signed. It holds no trading
credentials and can never touch an order path; its one secret is an
ingest-only key that can do nothing but append play rows.

Cadence (per the ruling):
  scoreboard discovery      every 45 s
  play-by-play Q1-Q2        every 2.5 s per live game
  play-by-play Q3-Q4 / OT   every 1.25 s per live game
  play-by-play Q4, |margin| <= 15   every 1.0 s
  jitter +/-15% on every loop; total CDN egress capped at 6 req/s.
On any 403/429: back off 5 s -> 15 s -> 45 s -> halt CDN polling, set
the ban lock, and keep heartbeating so the cloud side shows DARK.
Never hammer a 403.

Start (single command):  python home_poller.py
Stop: Ctrl+C.
"""
import ctypes, hashlib, hmac, json, os, random, sys, time
from collections import deque
from datetime import datetime, timezone

try:
    from curl_cffi import requests as cffi_requests
except ImportError:
    sys.exit("Missing dependency: run  pip install -r requirements.txt")
import requests as plain_requests

HERE = os.path.dirname(os.path.abspath(__file__))

# ---------------- CONFIG (Iggy sets these with you on Dec 1) ----------
INGEST_URL = os.environ.get(
    "HOMEFEED_INGEST_URL", "http://127.0.0.1:8643/ingest")
SECRET_PATH = os.path.join(HERE, "ingest_secret.txt")
# -----------------------------------------------------------------------

CDN = "https://cdn.nba.com/static/json/liveData"
SB_URL = f"{CDN}/scoreboard/todaysScoreboard_00.json"
PBP_URL = f"{CDN}/playbyplay/playbyplay_{{gid}}.json"
LOG_PATH = os.path.join(HERE, "home_poller.log")

SB_CAD = 45.0
SB_CAD_IDLE = 300.0        # no game near tip / all final
SB_CAD_EMPTY = 1800.0      # no games on the slate at all
CAD_EARLY = 2.5            # Q1-Q2
CAD_LATE = 1.25            # Q3-Q4 / OT
CAD_CLOSE = 1.0            # Q4 with |margin| <= 15
MIN_REQ_GAP = 1.0 / 6.0    # 6 req/s global cap
BACKOFF_STEPS = [5.0, 15.0, 45.0]
HB_EVERY = 5.0

def now():
    return time.time()

def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()

def log(msg):
    line = f"[{iso(now())}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_PATH, "a") as f:
            f.write(line + "\n")
    except OSError:
        pass

def load_secret():
    with open(SECRET_PATH) as f:
        s = f.read().strip()
    if "REPLACE" in s or not s:
        sys.exit("ingest_secret.txt still holds the placeholder. "
                 "Paste the real ingest key in first (see RUNBOOK.md).")
    return bytes.fromhex(s.split()[0])

SECRET = load_secret()

def signed_post(sess, payload):
    raw = json.dumps(payload).encode()
    ts_str = f"{now():.3f}"
    sig = hmac.new(SECRET, (ts_str + ".").encode() + raw,
                   hashlib.sha256).hexdigest()
    return sess.post(INGEST_URL, data=raw,
                     headers={"Content-Type": "application/json",
                              "X-HF-Timestamp": ts_str,
                              "X-HF-Signature": sig}, timeout=3)

# ---------------- CDN client (impersonated, conditional GETs) --------
cdn = cffi_requests.Session(impersonate="chrome")
validators = {}            # url -> (etag, last_modified)
last_req_t = 0.0
rtts_ms = deque(maxlen=300)
counters = {"n200": 0, "n304": 0}
error_streak = 0
ban_lock = False

class BanSignal(Exception):
    pass

def cdn_get(url):
    """Return (status, json_or_None, recv_t). Raises BanSignal on
    403/429 after the caller-visible streak handling here."""
    global last_req_t, error_streak
    gap = MIN_REQ_GAP - (now() - last_req_t)
    if gap > 0:
        time.sleep(gap)
    headers = {"Accept-Encoding": "gzip, br",
               "Accept": "application/json, text/plain, */*",
               "Referer": "https://www.nba.com/games"}
    et = validators.get(url)
    if et:
        if et[0]:
            headers["If-None-Match"] = et[0]
        if et[1]:
            headers["If-Modified-Since"] = et[1]
    t0 = now()
    try:
        r = cdn.get(url, headers=headers, timeout=10)
    except Exception as e:
        last_req_t = now()
        raise ConnectionError(str(e))
    recv_t = now()
    last_req_t = recv_t
    rtts_ms.append((recv_t - t0) * 1000.0)
    if r.status_code in (403, 429):
        raise BanSignal(f"HTTP {r.status_code}")
    if r.status_code == 304:
        counters["n304"] += 1
        error_streak = 0
        return 304, None, recv_t
    if r.status_code != 200:
        raise ConnectionError(f"HTTP {r.status_code}")
    counters["n200"] += 1
    error_streak = 0
    validators[url] = (r.headers.get("ETag"), r.headers.get("Last-Modified"))
    return 200, r.json(), recv_t

def p95_rtt():
    if not rtts_ms:
        return 0.0
    s = sorted(rtts_ms)
    return round(s[min(len(s) - 1, int(0.95 * len(s)))], 1)

# ---------------- push client -----------------------------------------
push = plain_requests.Session()
push_buffer = deque(maxlen=500)
hb_seq = 0

def push_plays(plays):
    if not plays:
        return True
    try:
        r = signed_post(push, {"type": "plays", "plays": plays})
        if r.status_code == 200:
            return True
        log(f"ingest rejected plays: HTTP {r.status_code} {r.text[:120]}")
    except Exception as e:
        log(f"ingest push failed ({e}); buffering {len(plays)} plays")
    push_buffer.extend(plays)
    return False

def flush_buffer():
    if not push_buffer:
        return
    batch = list(push_buffer)
    try:
        r = signed_post(push, {"type": "plays", "plays": batch})
        if r.status_code == 200:
            push_buffer.clear()
    except Exception:
        pass

def heartbeat(active_games):
    global hb_seq
    hb_seq += 1
    t0 = now()
    payload = {"type": "heartbeat", "seq": hb_seq, "home_utc": iso(t0),
               "active_games": active_games,
               "http_200_count": counters["n200"],
               "http_304_count": counters["n304"],
               "error_streak": error_streak,
               "p95_cdn_ms": p95_rtt(), "ban_lock": ban_lock}
    try:
        r = signed_post(push, payload)
        t3 = now()
        if r.status_code == 200:
            d = r.json()
            try:
                t1 = datetime.fromisoformat(
                    d["cloud_recv_utc"]).timestamp()
                t2 = datetime.fromisoformat(
                    d["cloud_send_utc"]).timestamp()
                offset_ms = ((t1 - t0) + (t2 - t3)) / 2 * 1000.0
                if abs(offset_ms) > 50:
                    log(f"WARNING clock offset {offset_ms:+.0f} ms "
                        f"(bar: warn > 50 ms, freeze audit > 200 ms)")
            except Exception:
                pass
    except Exception:
        pass  # a missed heartbeat shows as age on the cloud side

# ---------------- Windows sleep guard ---------------------------------
IS_WINDOWS = sys.platform.startswith("win")
_sleep_held = False

def set_sleep_guard(hold):
    global _sleep_held
    if not IS_WINDOWS or hold == _sleep_held:
        return
    try:
        # ES_CONTINUOUS | ES_SYSTEM_REQUIRED = 0x80000001; release = 0x80000000
        ctypes.windll.kernel32.SetThreadExecutionState(
            0x80000001 if hold else 0x80000000)
        _sleep_held = hold
        log(f"sleep guard {'HELD (PC will not sleep)' if hold else 'released'}")
    except Exception as e:
        log(f"sleep guard failed: {e}")

# ---------------- game state ------------------------------------------
games = {}        # gid -> {status, tip_ts, home, away}
pbp_state = {}    # gid -> {hashes: {actionNumber: hash}, seeded: bool,
                  #          period: int, margin: int, next_t: float}

def poll_scoreboard():
    status, d, _ = cdn_get(SB_URL)
    if status == 304 or not d:
        return
    sb = d.get("scoreboard") or {}
    for g in sb.get("games", []):
        gid = g.get("gameId")
        if not gid:
            continue
        tip = g.get("gameTimeUTC")
        tip_ts = None
        if tip:
            try:
                tip_ts = datetime.fromisoformat(
                    tip.replace("Z", "+00:00")).timestamp()
            except Exception:
                pass
        games[gid] = {"status": g.get("gameStatus"), "tip_ts": tip_ts,
                      "home": (g.get("homeTeam") or {}).get("teamTricode"),
                      "away": (g.get("awayTeam") or {}).get("teamTricode")}

def poll_game(gid):
    status, d, recv_t = cdn_get(PBP_URL.format(gid=gid))
    st = pbp_state.setdefault(
        gid, {"hashes": {}, "seeded": False, "period": 1, "margin": 99})
    if status == 304 or not d:
        return
    actions = (d.get("game") or {}).get("actions") or []
    fresh = []
    for a in actions:
        num = a.get("actionNumber")
        if num is None:
            continue
        h = hashlib.sha256(json.dumps(
            a, sort_keys=True, default=str).encode()).hexdigest()
        prev = st["hashes"].get(num)
        if prev == h:
            continue
        st["hashes"][num] = h
        if not st["seeded"]:
            continue  # first sight after (re)start: seed silently
        out = dict(a)
        out["game_id"] = gid
        out["home_recv_t"] = recv_t
        out["home_recv_utc"] = iso(recv_t)
        if prev is not None:
            out["revised"] = True
        fresh.append(out)
    st["seeded"] = True
    if actions:
        last = actions[-1]
        st["period"] = last.get("period") or st["period"]
        try:
            st["margin"] = abs(int(last.get("scoreHome") or 0) -
                               int(last.get("scoreAway") or 0))
        except (TypeError, ValueError):
            pass
    if fresh:
        push_plays(fresh)

def cadence_for(st):
    p, m = st["period"], st["margin"]
    if p <= 2:
        base = CAD_EARLY
    elif p == 4 and m <= 15:
        base = CAD_CLOSE
    else:
        base = CAD_LATE
    return base

def jitter(base):
    return base * random.uniform(0.85, 1.15)

def main():
    log(f"home poller start; ingest at {INGEST_URL}")
    next_sb = 0.0
    next_hb = 0.0
    backoff_until = 0.0
    backoff_idx = 0
    while True:
        try:
            t = now()
            live = [g for g, m in games.items() if m["status"] == 2]
            set_sleep_guard(bool(live))
            if t >= next_hb:
                next_hb = t + HB_EVERY
                heartbeat(len(live))
                flush_buffer()
            if ban_lock:
                time.sleep(1)
                continue
            if t < backoff_until:
                time.sleep(min(1, backoff_until - t))
                continue
            # scoreboard scheduling: 45 s near action, stretched when idle
            if t >= next_sb:
                try:
                    poll_scoreboard()
                    backoff_idx = 0
                except BanSignal as e:
                    error_streak_inc()
                    step = BACKOFF_STEPS[min(backoff_idx,
                                             len(BACKOFF_STEPS) - 1)]
                    backoff_idx += 1
                    if backoff_idx > len(BACKOFF_STEPS):
                        lock_ban(str(e))
                    else:
                        backoff_until = now() + step
                        log(f"CDN {e}: backing off {step:.0f}s")
                except ConnectionError as e:
                    log(f"scoreboard error: {e}")
                live = [g for g, m in games.items() if m["status"] == 2]
                near = any(m["tip_ts"] and abs(m["tip_ts"] - t) < 600
                           for m in games.values())
                if not games:
                    sb_cad = SB_CAD_EMPTY
                elif live or near:
                    sb_cad = SB_CAD
                else:
                    sb_cad = SB_CAD_IDLE
                next_sb = now() + sb_cad
            # per-game PBP polls
            for gid in live:
                st = pbp_state.setdefault(
                    gid, {"hashes": {}, "seeded": False, "period": 1,
                          "margin": 99, "next_t": 0.0})
                if t >= st.get("next_t", 0.0):
                    try:
                        poll_game(gid)
                        backoff_idx = 0
                    except BanSignal as e:
                        error_streak_inc()
                        step = BACKOFF_STEPS[min(backoff_idx,
                                                 len(BACKOFF_STEPS) - 1)]
                        backoff_idx += 1
                        if backoff_idx > len(BACKOFF_STEPS):
                            lock_ban(str(e))
                        else:
                            backoff_until = now() + step
                            log(f"CDN {e} on {gid}: backing off {step:.0f}s")
                        break
                    except ConnectionError as e:
                        log(f"playbyplay {gid} error: {e}")
                    st["next_t"] = now() + jitter(cadence_for(st))
            time.sleep(0.1)
        except KeyboardInterrupt:
            log("stopped by user")
            set_sleep_guard(False)
            break
        except Exception as e:
            log(f"cycle error: {e}")
            time.sleep(2)

def error_streak_inc():
    global error_streak
    error_streak += 1

def lock_ban(why):
    global ban_lock
    ban_lock = True
    log(f"BAN LOCK: CDN polling halted ({why}). Heartbeats continue so "
        f"the cloud side shows DARK. Restart the poller to retry.")

if __name__ == "__main__":
    main()
