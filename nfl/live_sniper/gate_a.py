"""Gate A scoring for the live NFL sniper lane (MAK-05).

Implements RUL-20261129-live-nfl-sniper-design Q4 Gate A verbatim in
spirit and thresholds: four kills scored on the measurement lane's
read-only tape for the Sunday 12:00-18:00 CT window. If ANY kill hits,
the lane stops before detector/shadow machinery is built.

Definitions (all times are the measurement feed's own print times):
  T_feed      when espn_events.jsonl printed the event (ESPN poll
              observation time; the feed Luc's stack would trade on).
  major event scoring play with scoring_type Touchdown or Safety, or a
              turnover_candidate. injury_blob_change rows are counted
              and reported separately (the tape cannot confirm the
              injured player is a starter).
  new level   median Kalshi ML mid for the favoured team over snapshots
              in [T_feed+45s, T_feed+75s] (post-event settled level).
  favoured    scoring team for scores; for turnovers, the side whose
              ML mid moved most over the event window (tape carries no
              possession attribution for turnover candidates).
  stale(tau)  at the first snapshot in [T_feed+tau, T_feed+tau+12s]
              (one Kalshi poll cycle of slack), the favoured team's YES
              ask is still below new_level - fee(ask) - 1c, the market
              is active, and the quoted spread is <= 10c.
  lag         first snapshot >= T_feed with |mid - new_level| <=
              fee(mid) + 1c, minus T_feed (censored at 180s).

Resolution honesty: Kalshi snapshots are on-change writes from a 10s
poll, ESPN events from a 15s poll. Lags and survival are therefore
quantised to the poll grid; a measured lag is an upper bound on the
true repricing time and survival at T+2.5s is observed at the first
poll print at or after T+2.5s. The Dec 6 shadow exists precisely to
re-measure at detector cadence if Gate A passes.
"""
from __future__ import annotations

import json
import numpy as np
import pandas as pd

MEAS_DIR = "/home/hatch/workspace/beezy/live-odds-measurement"
WINDOW_START = pd.Timestamp("2026-11-29 18:00:00", tz="UTC").timestamp()
WINDOW_END = pd.Timestamp("2026-11-30 00:00:00", tz="UTC").timestamp()
ALIAS = {"WSH": "WAS", "JAX": "JAC"}


def fee(p: float) -> float:
    return 0.07 * p * (1.0 - p)


def _load(name):
    rows = []
    with open(f"{MEAS_DIR}/{name}") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _mid(r):
    if r.get("yb") is None or r.get("ya") is None:
        return None
    return (float(r["yb"]) + float(r["ya"])) / 2.0


def _book_depth_dollars(books: list, tk: str, t_ref: float, side: str,
                        limit: float):
    """Executable depth in dollars at the touch for one side, from the
    measurement lane's top-5 orderbook file (ML markets only).

    Kalshi book semantics: yes_dollars levels are bids to buy YES at
    that price; no_dollars levels are bids to buy NO. Buying YES at the
    ask matches NO bids priced (1 - ask); depth at the stale price =
    size resting at that best level, valued at the price paid.
    Returns None when no usable book row exists."""
    cand = [b for b in books if b.get("tk") == tk and b.get("t", 0) <= t_ref + 15]
    if not cand:
        return None
    ob = cand[-1].get("ob") or {}
    levels = ob.get("no_dollars") if side == "yes" else ob.get("yes_dollars")
    if not levels:
        return None
    try:
        parsed = [(float(p), float(s)) for p, s in levels]
    except Exception:
        return None
    if side == "yes":
        touch = [(p, s) for p, s in parsed if abs((1.0 - p) - limit) < 1e-9]
        return round(sum(s * limit for _, s in touch), 2) if touch else 0.0
    touch = [(p, s) for p, s in parsed if abs((1.0 - p) - limit) < 1e-9]
    return round(sum(s * limit for _, s in touch), 2) if touch else 0.0


def _dedup_events(events: list) -> tuple[list, int]:
    """Drop poller-restart re-emissions. The measurement poller keeps
    its event-diff state in memory; every restart (three VM reboots on
    Nov 29) re-emitted already-printed plays and injury blobs in a
    burst. An event is a duplicate when an earlier event in the same
    game has the same kind and the same payload (scoring text, or the
    canonical injury blob). Legitimate repeats of an identical scoring
    text (e.g. two 41-yard FGs by one kicker) would also be dropped;
    the burst timestamps make the restart origin of the repeats
    verifiable, and the count dropped is reported."""
    seen = set()
    kept, dropped = [], 0
    for e in sorted(events, key=lambda x: x["t"]):
        if e.get("kind") == "injury_blob_change":
            payload = json.dumps(e.get("injuries"), sort_keys=True,
                                 default=str)
        else:
            payload = e.get("text") or ""
        key = (e.get("code"), e.get("kind"), e.get("scoring_type"),
               payload)
        if key in seen:
            dropped += 1
            continue
        seen.add(key)
        kept.append(e)
    return kept, dropped


def score_gate_a(meas_dir: str = MEAS_DIR,
                 w0: float = WINDOW_START, w1: float = WINDOW_END) -> dict:
    snaps = pd.DataFrame(_load("kalshi_snapshots.jsonl"))
    events_raw = _load("espn_events.jsonl")
    events, n_dup_dropped = _dedup_events(events_raw)
    try:
        books = _load("kalshi_books.jsonl")
    except FileNotFoundError:
        books = []
    snaps = snaps[(snaps["series"] == "KXNFLGAME")]
    snaps = snaps.sort_values("t")

    # per-ticker snapshot lists for fast slicing
    by_tk = {tk: g.reset_index(drop=True) for tk, g in snaps.groupby("tk")}

    majors = []
    injury_events = 0
    for e in events:
        if not (w0 <= e["t"] < w1):
            continue
        if e.get("kind") == "scoring" and e.get("scoring_type") in ("Touchdown", "Safety"):
            majors.append(e)
        elif e.get("kind") == "turnover_candidate":
            majors.append(e)
        elif e.get("kind") == "injury_blob_change":
            injury_events += 1

    recs = []
    for e in majors:
        code = e.get("code")
        ev_tk = f"KXNFLGAME-26NOV29{code}"
        tks = [tk for tk, g in by_tk.items() if g["ev"].iloc[0] == ev_tk]
        if len(tks) != 2:
            recs.append({"event": e, "gradeable": False, "why": "ml markets not found"})
            continue
        T = e["t"]
        # favoured side
        if e.get("kind") == "scoring" and e.get("team"):
            team = ALIAS.get(e["team"], e["team"])
            fav = next((tk for tk in tks if tk.endswith("-" + team)), None)
            if fav is None:
                recs.append({"event": e, "gradeable": False, "why": "scoring team ticker not found"})
                continue
        else:
            moves = {}
            for tk in tks:
                g = by_tk[tk]
                pre = g[g["t"] <= T]
                post = g[(g["t"] >= T + 45) & (g["t"] <= T + 75)]
                if len(pre) and len(post):
                    moves[tk] = abs(_mid(post.iloc[len(post) // 2]) - _mid(pre.iloc[-1]))
            if not moves:
                recs.append({"event": e, "gradeable": False, "why": "no pre/post mids"})
                continue
            fav = max(moves, key=moves.get)
        g = by_tk[fav]
        post = g[(g["t"] >= T + 45) & (g["t"] <= T + 75)]
        post_mids = [m for m in (_mid(r) for _, r in post.iterrows()) if m is not None]
        if not post_mids:
            recs.append({"event": e, "gradeable": False, "why": "no settled window snapshots"})
            continue
        new_level = float(np.median(post_mids))

        def obs_at(tau):
            cand = g[(g["t"] >= T + tau) & (g["t"] <= T + tau + 12)]
            return cand.iloc[0] if len(cand) else None

        def stale_at(tau):
            r = obs_at(tau)
            if r is None:
                return None
            if r.get("status") != "active" or r.get("ya") is None or r.get("yb") is None:
                return False
            ya, yb = float(r["ya"]), float(r["yb"])
            if ya - yb > 0.10:
                return False
            return (new_level - ya) > fee(ya) + 0.01

        # repricing lag
        lag = None
        after = g[g["t"] >= T]
        for _, r in after.iterrows():
            m = _mid(r)
            if m is not None and abs(m - new_level) <= fee(m) + 0.01:
                lag = float(r["t"] - T)
                break
            if r["t"] - T > 180:
                break
        # suspension at print: first snapshot at/after T_feed
        susp = None
        if len(after):
            r0 = after.iloc[0]
            if r0.get("status") != "active" or r0.get("ya") is None or r0.get("yb") is None:
                susp = True
            elif float(r0["ya"]) - float(r0["yb"]) > 0.10:
                susp = True
            else:
                susp = False
        recs.append({
            "event": {k: e.get(k) for k in ("kind", "scoring_type", "code", "text", "t", "ts")},
            "gradeable": True, "fav_ticker": fav, "new_level": round(new_level, 4),
            "lag_s": None if lag is None else round(lag, 1),
            "stale_2p5": stale_at(2.5), "stale_3p5": stale_at(3.5),
            "suspended_at_print": susp,
        })

    # --- injury events, reported separately (Luc, Nov 29) -------------
    # For each injury_blob_change our feed printed, had Kalshi already
    # repriced BEFORE the print? Measure: the share of the total move
    # (pre-print mid -> settled mid) that had already happened by the
    # last snapshot at or before T_feed, on the game's most-moved ML
    # market. >=50% of the move already in, and that pre-move itself
    # > fee+1c, means Kalshi was ahead of our injury feed.
    inj_recs = []
    for e in events:
        if e.get("kind") != "injury_blob_change" or not (w0 <= e["t"] < w1):
            continue
        code = e.get("code")
        ev_tk = f"KXNFLGAME-26NOV29{code}"
        tks = [tk for tk, g in by_tk.items() if g["ev"].iloc[0] == ev_tk]
        T = e["t"]
        best = None
        for tk in tks:
            g = by_tk[tk]
            pre = g[g["t"] <= T]
            post = g[(g["t"] >= T + 45) & (g["t"] <= T + 75)]
            if not len(pre) or not len(post):
                continue
            m_pre = _mid(pre.iloc[-1])
            post_mids = [m for m in (_mid(r) for _, r in post.iterrows())
                         if m is not None]
            if m_pre is None or not post_mids:
                continue
            m_set = float(np.median(post_mids))
            total_move = m_set - m_pre
            # move already printed 60s BEFORE our feed's print vs at print
            pre60 = g[g["t"] <= T - 60]
            m_pre60 = _mid(pre60.iloc[-1]) if len(pre60) else None
            share_before = None
            if m_pre60 is not None and abs(total_move) > 1e-9:
                share_before = (m_pre - m_pre60) / total_move
            rec = {"tk": tk, "total_move": round(float(total_move), 4),
                   "m_pre": round(float(m_pre), 4), "m_settled": round(float(m_set), 4),
                   "share_of_move_before_our_print":
                       None if share_before is None else round(float(share_before), 3)}
            if best is None or abs(rec["total_move"]) > abs(best["total_move"]):
                best = rec
        ahead = None
        survivor = None
        if best is not None:
            ahead = bool(best["share_of_move_before_our_print"] is not None
                         and best["share_of_move_before_our_print"] >= 0.5
                         and abs(best["total_move"]) > fee(0.5) + 0.01)
            # Defense-only test (Luc): did any post-injury stale window
            # past fee+1c survive to T_feed+2.5s at real depth? This is
            # evidence FOR Luc to revisit, never a v1 trigger.
            g = by_tk[best["tk"]]
            cand = g[(g["t"] >= T + 2.5) & (g["t"] <= T + 14.5)]
            if len(cand):
                r = cand.iloc[0]
                if r.get("status") == "active" and r.get("ya") is not None \
                        and r.get("yb") is not None:
                    ya, yb = float(r["ya"]), float(r["yb"])
                    m_set = best["m_settled"]
                    if best["total_move"] > 0:
                        edge = m_set - ya
                        side, limit = "yes", ya
                    else:
                        edge = yb - m_set
                        side, limit = "no", 1.0 - yb
                    if ya - yb <= 0.10 and edge > fee(limit) + 0.01:
                        survivor = {
                            "tk": best["tk"], "side": side,
                            "edge_c": round(edge * 100, 2),
                            "depth_usd": _book_depth_dollars(
                                books, best["tk"], T + 2.5, side, limit)}
        inj_recs.append({"event": {k: e.get(k) for k in ("kind", "code", "t", "ts")},
                         "most_moved_market": best,
                         "kalshi_ahead_of_our_feed": ahead,
                         "stale_survivor_at_2p5s": survivor})
    n_inj_graded = sum(1 for r in inj_recs if r["kalshi_ahead_of_our_feed"] is not None)
    n_inj_ahead = sum(1 for r in inj_recs if r["kalshi_ahead_of_our_feed"])

    gr = [r for r in recs if r["gradeable"]]
    lags = [r["lag_s"] for r in gr if r["lag_s"] is not None]
    n = len(gr)
    share_stale_35 = (np.mean([r["stale_3p5"] for r in gr if r["stale_3p5"] is not None])
                      if any(r["stale_3p5"] is not None for r in gr) else None)
    n_stale_25 = sum(1 for r in gr if r["stale_2p5"])
    susp_share = (np.mean([r["suspended_at_print"] for r in gr
                           if r["suspended_at_print"] is not None])
                  if any(r["suspended_at_print"] is not None for r in gr) else None)
    med_lag = float(np.median(lags)) if lags else None

    # --- kill (d): depth mirage, over the stale-at-2.5s survivors ----
    depth_usds, gross_ev = [], 0.0
    for r in gr:
        if not r.get("stale_2p5"):
            continue
        T = r["event"]["t"]
        g = by_tk[r["fav_ticker"]]
        cand = g[(g["t"] >= T + 2.5) & (g["t"] <= T + 14.5)]
        if not len(cand):
            continue
        row = cand.iloc[0]
        if row.get("ya") is None:
            continue
        ya = float(row["ya"])
        edge = r["new_level"] - ya
        d = _book_depth_dollars(books, r["fav_ticker"], T + 2.5, "yes", ya)
        r["depth_usd_at_stale"] = d
        if d is not None:
            depth_usds.append(d)
            gross_ev += edge * (d / ya if ya > 0 else 0.0)
    med_depth = float(np.median(depth_usds)) if depth_usds else None

    kills = {}
    kills["a_latency_wall"] = bool(
        (med_lag is not None and med_lag < 3.0) or
        (share_stale_35 is not None and share_stale_35 < 0.15))
    kills["b_suspension_wall"] = bool(susp_share is not None and susp_share >= 0.80)
    kills["c_volume_floor"] = bool(n_stale_25 < 10)
    kills["d_depth_mirage"] = (
        None if med_depth is None else bool(med_depth < 25.0 or gross_ev < 50.0))
    out = {
        "window_utc": ["2026-11-29T18:00:00Z", "2026-11-30T00:00:00Z"],
        "events_raw": len(events_raw),
        "duplicate_events_dropped": n_dup_dropped,
        "major_events_seen": len(majors), "gradeable": n,
        "ungradeable": len(recs) - n, "injury_blob_events": injury_events,
        "median_repricing_lag_s": None if med_lag is None else round(med_lag, 2),
        "share_stale_at_3p5s": None if share_stale_35 is None else round(float(share_stale_35), 3),
        "n_stale_at_2p5s": n_stale_25,
        "share_suspended_at_print": None if susp_share is None else round(float(susp_share), 3),
        "median_depth_usd_at_survivors": None if med_depth is None
            else round(med_depth, 2),
        "gross_slate_ev_usd": round(gross_ev, 2),
        "kills": kills,
        "injury_events_graded": n_inj_graded,
        "injury_events_kalshi_ahead": n_inj_ahead,
        "injury_stale_survivors_at_2p5s": sum(
            1 for r in inj_recs if r.get("stale_survivor_at_2p5s")),
        "injury_records": inj_recs,
        "records": recs,
    }
    return out


if __name__ == "__main__":
    res = score_gate_a()
    slim = {k: v for k, v in res.items() if k != "records"}
    print(json.dumps(slim, indent=1))
