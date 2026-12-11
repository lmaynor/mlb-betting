#!/usr/bin/env python3
"""Stage 0 latency / stale-book audit (RUL-20261129-nba-live-port-design).

Read-only measurement. Joins ESPN NBA play-by-play (receive timestamps)
to Kalshi KXNBAGAME moneyline book snapshots and scores Gate 0:

  PASS needs >=15% of qualified plays leaving the touch stale by >=4.5c
  for >=3.0s with >=$500 resting depth at touch, over >=15 games and
  >=100 qualified plays. FAIL if Kalshi reprices before our feed on
  >85% of qualified plays.

Qualified play: Q3/Q4 scoring or turnover play whose win-probability
jump under the analytical Stern+possession measuring stick (Part 1(a)
of the ruling; measurement tooling only, NOT the trading model) is
>= 5.0c:

  WP(D,t,p) = Phi( (D + 0.57*p_home) / (13.5 * sqrt(t/2880)) )
  D = home margin, t = seconds left in regulation, p_home = +1/-1/0
  possession, 13.5 = sigma48 at league-average total 225.

Anchored fair: fair_post = mid_pre + dWP (per ruling Part 1(c)).
Stale size at a snapshot = fair_post - best YES ask on the benefiting
team's moneyline market, in cents.

Because both feeds are poll-based (ESPN ~12s cycle; Kalshi book cycle
measured empirically, ~65s per market tonight), classifications are
provability-based:
  STALE_PROVEN  - first snapshot at >= feed+3.0s still shows stale
                  >=4.5c (touch provably survived >=3.0s; in practice
                  it survived to that snapshot, usually far longer).
  BEAT_FEED     - a snapshot in (wallclock, feed_receive] already
                  shows stale <4.5c: book repriced before feed printed.
  INDETERMINATE - touch gone by first snapshot >= feed+3.0s, death
                  time inside the snapshot gap is unobservable.
  NO_BOOK       - missing pre or post snapshots.

Usage: stage0_audit.py [nba_dir] [out_json]
"""
import json, math, os, sys
from datetime import datetime, timezone

NBA_DIR = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
OUT_JSON = sys.argv[2] if len(sys.argv) > 2 else os.path.join(NBA_DIR, "stage0_results.json")

ALIAS = {"SA": "SAS", "NY": "NYK", "UTAH": "UTA", "GS": "GSW", "NO": "NOP"}
POSS_PTS = 0.57
SIGMA48 = 13.5
QUAL_DWP = 0.05
STALE_MIN_C = 4.5
DEPTH_MIN_USD = 500.0


def phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def wp(D, t, p_home):
    if t <= 5:
        if D > 0: return 1.0
        if D < 0: return 0.0
        return 0.5
    return phi((D + POSS_PTS * p_home) / (SIGMA48 * math.sqrt(t / 2880.0)))


def parse_clock(c):
    if c is None: return None
    c = str(c)
    if ":" in c:
        m, s = c.split(":", 1)
        return int(m) * 60 + float(s)
    try: return float(c)
    except ValueError: return None


def parse_ts(s):
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()
    except Exception:
        return None


def load_jsonl(path):
    out = []
    if not os.path.exists(path): return out
    with open(path) as f:
        for ln in f:
            ln = ln.strip()
            if ln:
                try: out.append(json.loads(ln))
                except json.JSONDecodeError: pass
    return out


def book_touch(ob):
    """(best_yes_bid, best_yes_ask, ask_rung_contracts) from orderbook_fp."""
    yes = [(float(p), float(s)) for p, s in ob.get("yes_dollars", [])]
    no = [(float(p), float(s)) for p, s in ob.get("no_dollars", [])]
    if not yes or not no: return None
    yb = max(yes)
    nb = max(no)
    ask = round(1.0 - nb[0], 4)
    return yb[0], ask, nb[1]


def main():
    meta = load_jsonl(os.path.join(NBA_DIR, "nba_kalshi_market_meta.jsonl"))
    events = load_jsonl(os.path.join(NBA_DIR, "nba_espn_events.jsonl"))
    books = load_jsonl(os.path.join(NBA_DIR, "nba_kalshi_books.jsonl"))

    # ---- market map: event ticker -> {team_abbrev: ticker} (ML only) ----
    ml_by_ev = {}
    ev_suffixes = set()
    for m in meta:
        if m.get("series") != "KXNBAGAME": continue
        ev = m["ev"]; tk = m["tk"]
        team = tk.rsplit("-", 1)[-1]
        ml_by_ev.setdefault(ev, {})[team] = tk
        ev_suffixes.add(ev.split("26NOV29")[-1] if "26NOV29" in ev else ev)

    # date tag is embedded in event tickers; collect suffixes generically
    ev_suffixes = set()
    for ev in ml_by_ev:
        parts = ev.split("-")
        ev_suffixes.add(parts[-1])

    # ---- snapshots per ticker ----
    snaps = {}
    for r in books:
        if r.get("series") != "KXNBAGAME": continue
        bt = book_touch(r.get("ob") or {})
        if bt is None: continue
        snaps.setdefault(r["tk"], []).append(
            {"t": r["t"], "bid": bt[0], "ask": bt[1], "ask_sz": bt[2]})
    for tk in snaps:
        snaps[tk].sort(key=lambda s: s["t"])

    # ---- cadence diagnostic (per ML ticker snapshot gaps) ----
    gaps = []
    for tk, ss in snaps.items():
        for a, b in zip(ss, ss[1:]):
            gaps.append(b["t"] - a["t"])
    gaps.sort()

    def pct(v, q):
        if not v: return None
        return round(v[min(len(v) - 1, int(q * len(v)))], 2)

    # ---- ESPN games / plays ----
    games_meta = {}   # gid -> code
    plays_by_gid = {}
    latencies = []
    for r in events:
        if r.get("kind") == "scoreboard":
            games_meta[r["gid"]] = r.get("code")
        if r.get("kind") == "play":
            plays_by_gid.setdefault(r["gid"], []).append(r)
            tw = parse_ts(r.get("wallclock") or "")
            if tw is not None:
                latencies.append(r["t"] - tw)
    latencies.sort()
    # steady state: exclude each game's seeding burst (plays first written
    # within 60s of that game's first play row in the file)
    first_play_t = {}
    for r in events:
        if r.get("kind") == "play":
            g = r["gid"]
            if g not in first_play_t or r["t"] < first_play_t[g]:
                first_play_t[g] = r["t"]
    lat_steady = []
    for r in events:
        if r.get("kind") == "play" and r["t"] > first_play_t.get(r["gid"], 0) + 60:
            tw = parse_ts(r.get("wallclock") or "")
            if tw is not None:
                lat_steady.append(r["t"] - tw)
    lat_steady.sort()

    def match_event(code):
        """ESPN code (away+home, ESPN abbrevs) -> Kalshi event ticker."""
        if not code: return None, None, None
        for ev, tks in ml_by_ev.items():
            seg = ev.rsplit("-", 1)[-1]  # e.g. 26NOV29MIACLE
            for i in range(1, len(code)):
                a, h = code[:i], code[i:]
                ka, kh = ALIAS.get(a, a), ALIAS.get(h, h)
                if seg.endswith(ka + kh) and {ka, kh} == set(tks.keys()):
                    return ev, kh, ka
        return None, None, None

    results = []
    per_game = {}
    for gid, plays in plays_by_gid.items():
        code = games_meta.get(gid)
        ev, home_ab, away_ab = match_event(code)
        plays = sorted({p["play_id"]: p for p in plays}.values(),
                       key=lambda p: int(p.get("seq") or 0))
        # pass 1: team_id -> side, from unambiguous scoring plays
        team_side = {}
        prev = None
        for p in plays:
            if prev is not None and p.get("scoring"):
                dh = (p.get("hs") or 0) - (prev.get("hs") or 0)
                da = (p.get("as") or 0) - (prev.get("as") or 0)
                tid = p.get("team_id")
                if tid and dh > 0 and da == 0: team_side[tid] = "home"
                elif tid and da > 0 and dh == 0: team_side[tid] = "away"
            prev = p
        # pass 2: walk plays, possession tracker, WP deltas
        poss = 0  # +1 home ball, -1 away ball, 0 unknown (home perspective)
        prev = None
        for idx, p in enumerate(plays):
            period = p.get("period") or 0
            clk = parse_clock(p.get("clock"))
            hs, as_ = p.get("hs"), p.get("as")
            if hs is None or as_ is None or clk is None:
                prev = p; continue
            side = team_side.get(p.get("team_id"))
            sv = p.get("score_value") or 0
            if prev is not None and prev.get("hs") is not None:
                d_pre = (prev.get("hs") or 0) - (prev.get("as") or 0)
            elif side and p.get("scoring"):
                d_pre = (hs - as_) - (sv if side == "home" else -sv)
            else:
                d_pre = hs - as_
            d_post = hs - as_
            t_rem = (4 - period) * 720 + clk if 1 <= period <= 4 else None
            ptype = (p.get("type") or "")
            is_to = "Turnover" in ptype
            is_score = bool(p.get("scoring")) and sv > 0
            p_pre, p_post = poss, poss
            if side:
                sgn = 1 if side == "home" else -1
                if p.get("shooting") or is_to or is_score:
                    p_pre = sgn
                if is_score:
                    p_post = -sgn
                elif is_to:
                    p_post = -sgn
                elif "Defensive Rebound" in ptype:
                    p_post = sgn
                elif "Offensive Rebound" in ptype:
                    p_post = sgn
            if (is_score or is_to) and t_rem is not None and period in (3, 4):
                wpre = wp(d_pre, t_rem, p_pre)
                wpost = wp(d_post, t_rem, p_post)
                dwp = wpost - wpre
                if abs(dwp) >= QUAL_DWP:
                    results.append({
                        "gid": gid, "code": code, "ev": ev,
                        "play_id": p.get("play_id"), "period": period,
                        "clock": p.get("clock"), "type": ptype,
                        "text": p.get("text"), "dwp_home_c": round(dwp * 100, 2),
                        "feed_t": p["t"],
                        "wallclock_t": parse_ts(p.get("wallclock") or ""),
                        "home_ab": home_ab, "away_ab": away_ab,
                    })
            poss = p_post
            prev = p

    # ---- join qualified plays to books ----
    for q in results:
        ev = q["ev"]
        benefit_home = q["dwp_home_c"] > 0
        tk = None
        if ev and ev in ml_by_ev:
            tk = ml_by_ev[ev].get(q["home_ab"] if benefit_home else q["away_ab"])
        q["ticker"] = tk
        q["class"] = "NO_BOOK"
        q["stale_at_3s_c"] = None
        q["depth_at_3s_usd"] = None
        q["survival_lb_s"] = None
        if tk and tk in snaps:
            ss = snaps[tk]
            tw = q["wallclock_t"] or q["feed_t"]
            tf = q["feed_t"]
            pre = [s for s in ss if s["t"] <= tw] or [s for s in ss if s["t"] <= tf]
            if pre:
                sp = pre[-1]
                mid_pre = (sp["bid"] + sp["ask"]) / 2.0
                dwp_side = abs(q["dwp_home_c"]) / 100.0
                fair_post = mid_pre + dwp_side
                q["mid_pre_c"] = round(mid_pre * 100, 2)
                q["fair_post_c"] = round(fair_post * 100, 2)
                q["pre_ask_c"] = round(sp["ask"] * 100, 2)
                q["pre_snap_age_s"] = round(tw - sp["t"], 1)

                def stale(s): return round((fair_post - s["ask"]) * 100, 2)

                post = [s for s in ss if s["t"] > tw]
                beat = any(tw < s["t"] <= tf and stale(s) < STALE_MIN_C for s in post)
                first3 = next((s for s in post if s["t"] >= tf + 3.0), None)
                first_after_feed = next((s for s in post if s["t"] > tf), None)
                if first_after_feed is not None:
                    q["stale_first_after_feed_c"] = stale(first_after_feed)
                    q["feed_first"] = stale(first_after_feed) >= STALE_MIN_C
                s25 = next((s for s in post if s["t"] >= tf + 2.5), None)
                if s25 is not None: q["stale_at_2p5s_firstsnap_c"] = stale(s25)
                if beat:
                    q["class"] = "BEAT_FEED"
                elif first3 is not None:
                    q["stale_at_3s_c"] = stale(first3)
                    q["depth_at_3s_usd"] = round(first3["ask"] * first3["ask_sz"], 2)
                    q["depth_at_3s_contracts"] = first3["ask_sz"]
                    if stale(first3) >= STALE_MIN_C:
                        q["class"] = "STALE_PROVEN"
                        q["survival_lb_s"] = round(first3["t"] - tf, 1)
                    else:
                        q["class"] = "INDETERMINATE"
                elif post:
                    q["class"] = "NO_POST3_BOOK"
        per_game[q["gid"]] = per_game.get(q["gid"], 0) + 1

    n = len(results)
    cls = {}
    for q in results: cls[q["class"]] = cls.get(q["class"], 0) + 1
    stale_ok = [q for q in results if q["class"] == "STALE_PROVEN"
                and (q["depth_at_3s_usd"] or 0) >= DEPTH_MIN_USD]
    beat = cls.get("BEAT_FEED", 0)
    games_with_q = len(per_game)
    summary = {
        "qualified_plays": n,
        "games_with_qualified": games_with_q,
        "classes": cls,
        "stale_proven_share_of_qualified": round(cls.get("STALE_PROVEN", 0) / n, 4) if n else None,
        "stale_proven_with_depth_share": round(len(stale_ok) / n, 4) if n else None,
        "beat_feed_share_of_qualified": round(beat / n, 4) if n else None,
        "feed_first_share": round(sum(1 for q in results if q.get("feed_first")) / n, 4) if n else None,
        "gate0_sample_ok": games_with_q >= 15 and n >= 100,
        "gate0_pass_share_ok": (len(stale_ok) / n >= 0.15) if n else False,
        "gate0_fail_beat_ok": (beat / n > 0.85) if n else False,
        "book_snapshot_gap_s": {"median": pct(gaps, 0.5), "p90": pct(gaps, 0.9), "n": len(gaps)},
        "espn_latency_all_s": {"median": pct(latencies, 0.5), "p75": pct(latencies, 0.75), "p90": pct(latencies, 0.9), "n": len(latencies)},
        "espn_latency_steady_s": {"median": pct(lat_steady, 0.5), "p75": pct(lat_steady, 0.75), "p90": pct(lat_steady, 0.9), "n": len(lat_steady)},
        "per_game_qualified": per_game,
    }
    with open(OUT_JSON, "w") as f:
        json.dump({"summary": summary, "plays": results}, f, indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
