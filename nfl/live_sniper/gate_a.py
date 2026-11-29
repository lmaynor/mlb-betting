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


def score_gate_a(meas_dir: str = MEAS_DIR,
                 w0: float = WINDOW_START, w1: float = WINDOW_END) -> dict:
    snaps = pd.DataFrame(_load("kalshi_snapshots.jsonl"))
    events = _load("espn_events.jsonl")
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

    kills = {}
    kills["a_latency_wall"] = bool(
        (med_lag is not None and med_lag < 3.0) or
        (share_stale_35 is not None and share_stale_35 < 0.15))
    kills["b_suspension_wall"] = bool(susp_share is not None and susp_share >= 0.80)
    kills["c_volume_floor"] = bool(n_stale_25 < 10)
    # (d) depth mirage needs book depth at surviving stale prices; scored
    # by depth_at_survivors() once kalshi_books.jsonl has live rows.
    out = {
        "window_utc": ["2026-11-29T18:00:00Z", "2026-11-30T00:00:00Z"],
        "major_events_seen": len(majors), "gradeable": n,
        "ungradeable": len(recs) - n, "injury_blob_events": injury_events,
        "median_repricing_lag_s": None if med_lag is None else round(med_lag, 2),
        "share_stale_at_3p5s": None if share_stale_35 is None else round(float(share_stale_35), 3),
        "n_stale_at_2p5s": n_stale_25,
        "share_suspended_at_print": None if susp_share is None else round(float(susp_share), 3),
        "kills_a_b_c": kills,
        "records": recs,
    }
    return out


if __name__ == "__main__":
    res = score_gate_a()
    slim = {k: v for k, v in res.items() if k != "records"}
    print(json.dumps(slim, indent=1))
