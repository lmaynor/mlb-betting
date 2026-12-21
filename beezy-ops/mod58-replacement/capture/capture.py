#!/usr/bin/env python3
"""MOD-58 replacement: state-and-quote capture poller (stdlib only).

Polls, per game in a slate config, at a 4s cadence:
  - Fox Bifrost event data   (primary state source)
  - CBS plays                (confirming state source)
  - CBS scoreboard           (confirming state source)
and appends every observation to an append-only JSONL ledger.

ESPN summary is polled at a slow cadence (default 30s) into a SEPARATE
ledger file and is marked async-only: it is reconciliation material,
never a serving/confirmation input (per Astra ruling
MOD-58-OPTIMIZATION-ASTRA-ULTRA-2026-12-20, section 1).

HTTP errors and parse errors are logged as feed_status rows; the poller
never crashes on a bad feed.

Usage:
  python3 capture.py --config slate.json --outdir ./run1 --until 1766000000
"""
import argparse, hashlib, json, os, sys, threading, time, urllib.error, urllib.request
from datetime import datetime, timezone

UA_DECLARED = "Beezy Research (beezy.fyi; research@beezy.fyi)"
UA_ESPN = "bayesratings-models/0.1 Beezy Research"  # plain UA; never an email UA for ESPN
FOX_KEY_DEFAULT = "jE7yBJVRNAwdDesMgTzTXUUSx1It41Fq"  # public Fox site key, per Dec 1 poller2_fox.py

FOX_EVENT_URL = "https://api.foxsports.com/bifrost/v1/nba/event/{eid}/data?apikey={key}"
CBS_PLAYS_URL = "https://api.cbssports.com/napi/resource/game/scoring/plays/{gid}"
CBS_SCOREBOARD_URL = "https://api.cbssports.com/napi/resource/game/scoring/scoreboard/{gid}"
ESPN_SUMMARY_URL = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event={eid}"


def iso(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat()


def parse_clock(value):
    """'7:32' / '7:32.5' / 452 / '452' -> seconds remaining (float), else None."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    s = str(value).strip()
    try:
        return float(s)
    except ValueError:
        pass
    if ":" in s:
        parts = s.split(":")
        try:
            return int(parts[0]) * 60 + float(parts[1])
        except (ValueError, IndexError):
            return None
    return None


def fetch(url, ua, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": ua})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read(), (time.time() - t0) * 1000.0
    except urllib.error.HTTPError as e:
        try:
            body = e.read()
        except Exception:
            body = b""
        return e.code, body, (time.time() - t0) * 1000.0
    except Exception as e:  # network error: status 0, body carries the message
        return 0, str(e).encode()[:300], (time.time() - t0) * 1000.0


# --------------------------------------------------------------------------
# Normalization
# --------------------------------------------------------------------------

def _deep_plays_fox(obj, out):
    """Collect dicts carrying leftTeamScore/rightTeamScore (Dec 1 convention)."""
    if isinstance(obj, dict):
        if "leftTeamScore" in obj and "rightTeamScore" in obj:
            out.append(obj)
        for v in obj.values():
            _deep_plays_fox(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _deep_plays_fox(v, out)


def _first_key(obj, keys):
    """Depth-first search for the first present key among `keys`."""
    if isinstance(obj, dict):
        for k in keys:
            if k in obj and obj[k] is not None:
                return obj[k]
        for v in obj.values():
            r = _first_key(v, keys)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = _first_key(v, keys)
            if r is not None:
                return r
    return None


def _flag(obj, keys):
    v = _first_key(obj, keys)
    return bool(v) if v is not None else None


def normalize_fox(payload):
    """Fox event payload -> normalized state. left = away, right = home."""
    plays = []
    _deep_plays_fox(payload, plays)
    away = home = None
    clock = None
    period = None
    last_play = None
    for p in plays:
        try:
            ls, rs = int(p.get("leftTeamScore")), int(p.get("rightTeamScore"))
        except (TypeError, ValueError):
            continue
        last_play = p
        away, home = ls, rs  # deep scan is document order; last scoring dict wins
    hdr = payload.get("header") or {}
    lt, rt = hdr.get("leftTeam") or {}, hdr.get("rightTeam") or {}
    if away is None and lt.get("score") is not None and rt.get("score") is not None:
        try:
            away, home = int(lt["score"]), int(rt["score"])
        except (TypeError, ValueError):
            away = home = None
    src = last_play if last_play is not None else payload
    if last_play is not None:
        clock = parse_clock(last_play.get("timeOfPlay") or last_play.get("time_of_play")
                            or last_play.get("clock"))
        period = last_play.get("period") or last_play.get("quarter")
    if period is None:
        period = _first_key(hdr, ["period", "quarter"])
    if clock is None:
        clock = parse_clock(_first_key(hdr, ["clock", "displayClock", "timeRemaining"]))
    return {
        "period": int(period) if isinstance(period, (int, float)) or (isinstance(period, str) and period.isdigit()) else period,
        "clock_seconds": clock,
        "home_score": home,
        "away_score": away,
        "possession": _first_key(src, ["possession", "possessionTeam", "teamWithBall"]),
        "ft_pending": _flag(src, ["ftPending", "freeThrowsPending", "isFreeThrow"]),
        "review": _flag(src, ["review", "underReview", "isReview", "reviewActive"]),
        "n_play_dicts": len(plays),
        "event_status": hdr.get("eventStatus"),
    }


def _scores_from_components(play):
    """CBS play scores live inside component sub-objects. Deep-scan a play
    (and its components) for an away/home score pair under common key names."""
    pairs = [("awayScore", "homeScore"), ("away_score", "home_score"),
             ("scoreAway", "scoreHome"), ("awayTeamScore", "homeTeamScore"),
             ("visitorScore", "homeScore")]
    stack = [play]
    found = (None, None)
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            for ak, hk in pairs:
                if node.get(ak) is not None and node.get(hk) is not None:
                    try:
                        found = (int(node[ak]), int(node[hk]))
                    except (TypeError, ValueError):
                        pass
            stack.extend(node.values())
        elif isinstance(node, list):
            stack.extend(node)
    return found


def normalize_cbs_plays(payload):
    """CBS plays payload -> (normalized state, per-play rows with raw components)."""
    plays = payload.get("plays") if isinstance(payload, dict) else None
    if not isinstance(plays, list):
        plays = []
    play_rows = []
    away = home = None
    period = clock = None
    for p in plays:
        if not isinstance(p, dict):
            continue
        a, h = _scores_from_components(p)
        components = p.get("components") or p.get("component") or p.get("details")
        row = {
            "play_id": p.get("id") or p.get("playId"),
            "real_clock": p.get("real_clock"),
            "period": p.get("period") or p.get("quarter"),
            "clock": p.get("clock") or p.get("timeRemaining"),
            "away_score": a,
            "home_score": h,
            "components_raw": components,  # raw component JSON: replay can re-derive scores
            "play_raw_keys": sorted(p.keys()),
        }
        play_rows.append(row)
        if a is not None and h is not None:
            away, home = a, h
            period = row["period"]
            clock = parse_clock(row["clock"])
    state = {
        "period": int(period) if isinstance(period, (int, float)) or (isinstance(period, str) and str(period).isdigit()) else period,
        "clock_seconds": clock,
        "home_score": home,
        "away_score": away,
        "possession": _first_key(payload, ["possession", "possessionTeam"]),
        "ft_pending": _flag(payload, ["ftPending", "freeThrowsPending"]),
        "review": _flag(payload, ["review", "underReview", "reviewActive"]),
        "n_plays": len(plays),
    }
    return state, play_rows


def normalize_espn_summary(payload):
    """ESPN summary (reconciliation only): header competitors carry the score."""
    away = home = None
    period = clock = None
    try:
        comp = (payload.get("header") or {}).get("competitions", [{}])[0]
        for c in comp.get("competitors", []):
            try:
                s = int(c.get("score"))
            except (TypeError, ValueError):
                continue
            if c.get("homeAway") == "home":
                home = s
            elif c.get("homeAway") == "away":
                away = s
        status = comp.get("status") or {}
        period = status.get("period")
        clock = parse_clock((status.get("clock") if isinstance(status.get("clock"), (int, float, str)) else None)
                            or status.get("displayClock"))
    except Exception:
        pass
    return {"period": period, "clock_seconds": clock, "home_score": home, "away_score": away,
            "possession": None, "ft_pending": None, "review": None}


def normalize_cbs_scoreboard(payload):
    a, h = _scores_from_components(payload if isinstance(payload, dict) else {})
    period = _first_key(payload, ["period", "quarter", "currentPeriod"])
    clock = parse_clock(_first_key(payload, ["clock", "displayClock", "timeRemaining"]))
    return {
        "period": int(period) if isinstance(period, (int, float)) or (isinstance(period, str) and str(period).isdigit()) else period,
        "clock_seconds": clock,
        "home_score": h,
        "away_score": a,
        "possession": _first_key(payload, ["possession", "possessionTeam"]),
        "ft_pending": _flag(payload, ["ftPending", "freeThrowsPending"]),
        "review": _flag(payload, ["review", "underReview", "reviewActive"]),
    }


# --------------------------------------------------------------------------
# Ledger
# --------------------------------------------------------------------------

class Ledger:
    def __init__(self, path):
        self.path = path
        self.lock = threading.Lock()
        self.seq = 0
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        if os.path.exists(path):  # resume: continue ingest_seq after existing rows
            with open(path) as f:
                for line in f:
                    try:
                        self.seq = max(self.seq, int(json.loads(line).get("ingest_seq", 0)))
                    except Exception:
                        pass

    def write(self, row):
        with self.lock:
            self.seq += 1
            row["ingest_seq"] = self.seq
            with open(self.path, "a") as f:
                f.write(json.dumps(row) + "\n")
            return self.seq


class Poller(threading.Thread):
    def __init__(self, ledger, source, game, url, ua, interval, until, parser):
        super().__init__(daemon=True)
        self.ledger, self.source, self.game = ledger, source, game
        self.url, self.ua, self.interval, self.until = url, ua, interval, until
        self.parser = parser
        self.last_hash = None
        self.source_event_id = {
            "fox_event": game.get("fox_event_id"),
            "cbs_plays": game.get("cbs_game_id"),
            "cbs_scoreboard": game.get("cbs_game_id"),
            "espn_summary": game.get("espn_event_id"),
        }.get(source)

    def base_row(self, kind):
        now = time.time()
        return {
            "kind": kind,
            "source": self.source,
            "game_id": self.game["game_id"],
            "source_event_id": self.source_event_id,
            "home_abbr": self.game.get("home_abbr"),
            "away_abbr": self.game.get("away_abbr"),
            "received_at": now,
            "received_at_iso": iso(now),
        }

    def run(self):
        while time.time() < self.until:
            t0 = time.time()
            status, body, ms = fetch(self.url, self.ua)
            now = time.time()
            if status != 200:
                row = self.base_row("feed_status")
                row.update({"http_status": status, "fetch_ms": round(ms, 1),
                            "error": body[:200].decode("utf-8", "replace") if status == 0 else f"HTTP {status}",
                            "received_at": now, "received_at_iso": iso(now)})
                self.ledger.write(row)
            else:
                try:
                    payload = json.loads(body)
                    parsed = self.parser(payload)
                    state = parsed[0] if isinstance(parsed, tuple) else parsed
                    extra = parsed[1] if isinstance(parsed, tuple) else None
                    digest = hashlib.sha256(body).hexdigest()
                    changed = digest != self.last_hash
                    self.last_hash = digest
                    row = self.base_row("observation")
                    row.update({
                        "received_at": now, "received_at_iso": iso(now),
                        "source_event_time": _first_key(payload, ["eventTime", "updatedAt", "timestamp", "lastUpdated"]),
                        "payload_hash": digest,
                        "payload_changed": changed,
                        "fetch_ms": round(ms, 1),
                        "http_status": status,
                        "normalized_state": state,
                    })
                    if self.source == "espn_summary":
                        row["async_only"] = True
                        row["use"] = "reconciliation_only_never_confirmation"
                    if extra is not None:
                        row["plays"] = extra
                    self.ledger.write(row)
                except Exception as e:
                    row = self.base_row("feed_status")
                    row.update({"http_status": status, "fetch_ms": round(ms, 1),
                                "error": f"parse_error: {e}"[:200],
                                "received_at": now, "received_at_iso": iso(now)})
                    self.ledger.write(row)
            dt = self.interval - (time.time() - t0)
            if dt > 0:
                time.sleep(dt)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", required=True, help="slate config JSON")
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--until", type=float, default=None, help="stop at this epoch (default: config until_epoch or +6h)")
    ap.add_argument("--interval", type=float, default=4.0, help="Fox/CBS poll cadence seconds")
    ap.add_argument("--espn-interval", type=float, default=30.0, help="ESPN summary cadence seconds (async reconciliation only)")
    ap.add_argument("--fox-key", default=os.environ.get("FOX_BIFROST_KEY", FOX_KEY_DEFAULT))
    args = ap.parse_args(argv)

    with open(args.config) as f:
        cfg = json.load(f)
    games = cfg["games"] if isinstance(cfg, dict) else cfg
    until = args.until or (cfg.get("until_epoch") if isinstance(cfg, dict) else None) or (time.time() + 6 * 3600)

    os.makedirs(args.outdir, exist_ok=True)
    ledger = Ledger(os.path.join(args.outdir, "capture_ledger.jsonl"))
    espn_ledger = Ledger(os.path.join(args.outdir, "espn_reconciliation.jsonl"))

    threads = []
    for g in games:
        if g.get("fox_event_id"):
            threads.append(Poller(ledger, "fox_event", g,
                                  FOX_EVENT_URL.format(eid=g["fox_event_id"], key=args.fox_key),
                                  UA_DECLARED, args.interval, until, normalize_fox))
        if g.get("cbs_game_id"):
            threads.append(Poller(ledger, "cbs_plays", g,
                                  CBS_PLAYS_URL.format(gid=g["cbs_game_id"]),
                                  UA_DECLARED, args.interval, until, normalize_cbs_plays))
            threads.append(Poller(ledger, "cbs_scoreboard", g,
                                  CBS_SCOREBOARD_URL.format(gid=g["cbs_game_id"]),
                                  UA_DECLARED, args.interval, until, normalize_cbs_scoreboard))
        if g.get("espn_event_id"):
            threads.append(Poller(espn_ledger, "espn_summary", g,
                                  ESPN_SUMMARY_URL.format(eid=g["espn_event_id"]),
                                  UA_ESPN, args.espn_interval, until,
                                  normalize_espn_summary))
    for t in threads:
        t.start()
    while time.time() < until:
        time.sleep(min(5.0, max(0.1, until - time.time())))
    for t in threads:
        t.join(timeout=15)
    return 0


if __name__ == "__main__":
    sys.exit(main())
