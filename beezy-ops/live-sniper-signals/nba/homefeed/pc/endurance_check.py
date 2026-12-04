#!/usr/bin/env python3
"""NBA home-PC league-feed ENDURANCE CHECK.
RUL-20261129-nba-home-feed-design, Step 1. Run this FIRST, during a
live game, before starting the production poller.

For 30 minutes it polls cdn.nba.com exactly the way the production
poller will: browser TLS impersonation (curl_cffi Chrome profile),
conditional GETs (ETag / If-Modified-Since), the scoreboard every 45 s,
and play-by-play for up to 2 live games at a 1.5 s cadence. Every
response is logged (endurance_log.jsonl next to this script) and the
run ends with a plain PASS / FAIL verdict against the ruling's bars:

  PASS requires ALL of:
    - more than 99% of responses are HTTP 200 or 304
    - zero HTTP 403 and zero HTTP 429 (any ban answer fails the run)
    - p95 round-trip time under 400 ms
  If no game is live during the run, the verdict is INCONCLUSIVE:
  the test must overlap live play, so just run it again during a game.

Start (single command):  python endurance_check.py
Options: --minutes 30  --games 2
"""
import argparse, json, os, sys, time
from datetime import datetime, timezone

try:
    from curl_cffi import requests as cffi_requests
except ImportError:
    sys.exit("Missing dependency: run  pip install -r requirements.txt")

HERE = os.path.dirname(os.path.abspath(__file__))
CDN = "https://cdn.nba.com/static/json/liveData"
SB_URL = f"{CDN}/scoreboard/todaysScoreboard_00.json"
PBP_URL = f"{CDN}/playbyplay/playbyplay_{{gid}}.json"
LOG_PATH = os.path.join(HERE, "endurance_log.jsonl")
PBP_CAD = 1.5
SB_CAD = 45.0

def iso(t):
    return datetime.fromtimestamp(t, timezone.utc).isoformat()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=30.0)
    ap.add_argument("--games", type=int, default=2)
    args = ap.parse_args()
    deadline = time.time() + args.minutes * 60

    sess = cffi_requests.Session(impersonate="chrome")
    validators = {}
    records = []           # (status, rtt_ms)
    live_games = []
    saw_live = False
    f_log = open(LOG_PATH, "a", buffering=1)

    def get(url, target):
        headers = {"Accept-Encoding": "gzip, br",
                   "Accept": "application/json, text/plain, */*",
                   "Referer": "https://www.nba.com/games"}
        et = validators.get(url)
        if et:
            if et[0]:
                headers["If-None-Match"] = et[0]
            if et[1]:
                headers["If-Modified-Since"] = et[1]
        t0 = time.time()
        try:
            r = sess.get(url, headers=headers, timeout=10)
            status = r.status_code
        except Exception as e:
            rtt = (time.time() - t0) * 1000
            records.append((0, rtt))
            f_log.write(json.dumps({"ts": iso(t0), "target": target,
                                    "status": 0, "rtt_ms": round(rtt, 1),
                                    "error": str(e)[:100]}) + "\n")
            return 0, None
        rtt = (time.time() - t0) * 1000
        records.append((status, rtt))
        f_log.write(json.dumps({"ts": iso(t0), "target": target,
                                "status": status,
                                "rtt_ms": round(rtt, 1)}) + "\n")
        if status == 200:
            validators[url] = (r.headers.get("ETag"),
                               r.headers.get("Last-Modified"))
            try:
                return 200, r.json()
            except Exception:
                return 200, None
        return status, None

    print(f"Endurance check: {args.minutes:.0f} minutes, up to "
          f"{args.games} live games at {PBP_CAD}s cadence.")
    print("Leave this window open. Ctrl+C stops early and still scores "
          "the partial run.")
    next_sb = 0.0
    next_poll = {}         # gid -> next poll time
    last_summary = 0.0
    try:
        while time.time() < deadline:
            t = time.time()
            if t >= next_sb:
                next_sb = t + SB_CAD
                status, d = get(SB_URL, "scoreboard")
                if d:
                    sb = d.get("scoreboard") or {}
                    live_games = [g.get("gameId") for g in
                                  sb.get("games", [])
                                  if g.get("gameStatus") == 2
                                  and g.get("gameId")][:args.games]
                    if live_games:
                        saw_live = True
                        for i, gid in enumerate(live_games):
                            if gid not in next_poll:
                                # stagger first polls so the games
                                # interleave instead of bursting
                                next_poll[gid] = t + i * (PBP_CAD /
                                                          len(live_games))
            for gid in list(live_games):
                if t >= next_poll.get(gid, 0.0):
                    # 1.5 s cadence PER GAME (the ruling's ~2,400
                    # requests over 30 min across 2 games)
                    next_poll[gid] = t + PBP_CAD
                    get(PBP_URL.format(gid=gid), f"pbp:{gid}")
            if t - last_summary >= 30:
                last_summary = t
                n = len(records)
                ok = sum(1 for s, _ in records if s in (200, 304))
                bans = sum(1 for s, _ in records if s in (403, 429))
                print(f"  [{iso(t)}] requests={n} ok={ok} bans={bans} "
                      f"live_games={len(live_games)}", flush=True)
            time.sleep(0.1)
    except KeyboardInterrupt:
        print("Stopped early; scoring what we have.")

    n = len(records)
    if n == 0:
        print("VERDICT: INCONCLUSIVE - no requests completed.")
        return 2
    ok = sum(1 for s, _ in records if s in (200, 304))
    bans = sum(1 for s, _ in records if s in (403, 429))
    n403 = sum(1 for s, _ in records if s == 403)
    n429 = sum(1 for s, _ in records if s == 429)
    errs = sum(1 for s, _ in records if s == 0)
    rtts = sorted(r for _, r in records)
    p95 = rtts[min(len(rtts) - 1, int(0.95 * len(rtts)))]
    pct_ok = 100.0 * ok / n
    print("\n================ ENDURANCE RESULT ================")
    print(f"requests total      : {n}")
    print(f"HTTP 200/304        : {ok}  ({pct_ok:.2f}%)   bar: > 99%")
    print(f"HTTP 403            : {n403}   bar: 0")
    print(f"HTTP 429            : {n429}   bar: 0")
    print(f"connection errors   : {errs}")
    print(f"p95 round trip      : {p95:.0f} ms   bar: < 400 ms")
    print(f"live games covered  : {'yes' if saw_live else 'NO'}")
    if not saw_live:
        print("VERDICT: INCONCLUSIVE - no game was live during the "
              "run. Run it again while a game is being played.")
        return 2
    passed = pct_ok > 99.0 and bans == 0 and p95 < 400
    print(f"VERDICT: {'PASS' if passed else 'FAIL'}")
    if not passed:
        print("Tell Iggy this verdict before starting the poller.")
    print("==================================================")
    return 0 if passed else 1

if __name__ == "__main__":
    sys.exit(main())
