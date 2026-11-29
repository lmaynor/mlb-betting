"""Single-game tick-by-tick timeline for the live NFL sniper lane
(MAK-05, owner request Nov 29): take one recorded game apart event by
event -- when our ESPN feed printed each major event, when Kalshi's
moneyline / headline spread / headline total actually moved, whether
the market suspended, how long any stale window past fee+1c survived,
and the executable depth inside it.

Reads ONLY the measurement lane's tape (read-only). Output is a
markdown section that can land in the measurement memo or stand alone
as a companion memo.

Definitions mirror gate_a.py exactly (same fee, same settled-level and
lag conventions) so the single-game read and the slate Gate A read are
comparable. Resolution honesty from gate_a applies: Kalshi snapshots
are on-change writes from a 10s poll and ESPN events from a 15s poll,
so every lag here is an upper bound quantised to the poll grid.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone, timedelta

import numpy as np
import pandas as pd

from .gate_a import MEAS_DIR, _load, _mid, _book_depth_dollars, fee, ALIAS

CT = timezone(timedelta(hours=-6))


def _ct(ts_epoch: float) -> str:
    return datetime.fromtimestamp(ts_epoch, CT).strftime("%H:%M:%S")


def _headline_tickers(meta: list, code: str, dk_spread_home: float | None,
                      dk_total: float | None):
    """Pick the headline spread and total tickers from market meta:
    the spread ticker whose strike is nearest the pregame DK line for
    its team, and the total ticker nearest the DK over/under."""
    rows = [m for m in meta if code in str(m.get("tk", ""))]
    spreads = [m for m in rows if m.get("series") == "KXNFLSPREAD"]
    totals = [m for m in rows if m.get("series") == "KXNFLTOTAL"]
    sp = None
    if spreads and dk_spread_home is not None:
        # DK spread is quoted for the home team (negative = home favoured).
        # Kalshi spread ticker: "<TEAM> wins by over X.5".
        target = abs(dk_spread_home)
        sp = min(spreads, key=lambda m: abs(float(m["floor_strike"]) - target))
    tot = None
    if totals and dk_total is not None:
        tot = min(totals, key=lambda m: abs(float(m["floor_strike"]) - dk_total))
    return (sp["tk"] if sp else None), (tot["tk"] if tot else None)


def _series_for(by_tk: dict, snaps: pd.DataFrame, tk: str):
    g = by_tk.get(tk)
    return g


def _move_block(g: pd.DataFrame, T: float, books: list, tk: str,
                side_hint: str | None):
    """Repricing block for one market around one event time T."""
    if g is None or not len(g):
        return None
    pre = g[g["t"] <= T]
    post = g[(g["t"] >= T + 45) & (g["t"] <= T + 75)]
    post_mids = [m for m in (_mid(r) for _, r in post.iterrows()) if m is not None]
    if not len(pre) or not post_mids:
        return None
    m_pre = _mid(pre.iloc[-1])
    if m_pre is None:
        return None
    new_level = float(np.median(post_mids))
    lag = None
    after = g[g["t"] >= T]
    for _, r in after.iterrows():
        m = _mid(r)
        if m is not None and abs(m - new_level) <= fee(m) + 0.01:
            lag = float(r["t"] - T)
            break
        if r["t"] - T > 180:
            break
    susp = None
    first_move_t = None
    if len(after):
        r0 = after.iloc[0]
        susp = bool(r0.get("status") != "active" or r0.get("ya") is None
                    or r0.get("yb") is None
                    or float(r0["ya"]) - float(r0["yb"]) > 0.10)
        for _, r in after.iterrows():
            m = _mid(r)
            if m is not None and abs(m - m_pre) > 0.005:
                first_move_t = float(r["t"] - T)
                break
            if r["t"] - T > 180:
                break

    def stale(tau):
        cand = g[(g["t"] >= T + tau) & (g["t"] <= T + tau + 12)]
        if not len(cand):
            return None
        r = cand.iloc[0]
        if r.get("status") != "active" or r.get("ya") is None or r.get("yb") is None:
            return {"stale": False, "reason": "suspended/no quote"}
        ya, yb = float(r["ya"]), float(r["yb"])
        if ya - yb > 0.10:
            return {"stale": False, "reason": "spread >10c"}
        if new_level >= m_pre:  # price moved up: stale = ask still cheap
            edge = new_level - ya
            if edge > fee(ya) + 0.01:
                d = _book_depth_dollars(books, tk, T + tau, "yes", ya)
                return {"stale": True, "edge_c": round(edge * 100, 2),
                        "ask": ya, "depth_usd": d}
        else:  # moved down: stale = bid still rich
            edge = yb - new_level
            if edge > fee(1.0 - yb) + 0.01:
                d = _book_depth_dollars(books, tk, T + tau, "no", 1.0 - yb)
                return {"stale": True, "edge_c": round(edge * 100, 2),
                        "bid": yb, "depth_usd": d}
        return {"stale": False, "reason": "already repriced"}

    return {
        "pre_mid": round(float(m_pre), 4), "settled_mid": round(new_level, 4),
        "move_c": round((new_level - m_pre) * 100, 2),
        "first_move_s": None if first_move_t is None else round(first_move_t, 1),
        "lag_to_settled_s": None if lag is None else round(lag, 1),
        "suspended_at_print": susp,
        "stale_2p5": stale(2.5), "stale_3p5": stale(3.5),
    }


def build_timeline(code: str, meas_dir: str = MEAS_DIR) -> dict:
    snaps = pd.DataFrame(_load("kalshi_snapshots.jsonl"))
    events = _load("espn_events.jsonl")
    board = _load("espn_scoreboard.jsonl")
    try:
        books = _load("kalshi_books.jsonl")
    except FileNotFoundError:
        books = []
    try:
        meta = _load("kalshi_market_meta.jsonl")
    except FileNotFoundError:
        meta = []
    ev_tk = f"KXNFLGAME-26NOV29{code}"
    snaps = snaps.sort_values("t")
    by_tk = {tk: g.reset_index(drop=True) for tk, g in snaps.groupby("tk")}
    ml_tks = [tk for tk, g in by_tk.items()
              if g["ev"].iloc[0] == ev_tk and g["series"].iloc[0] == "KXNFLGAME"]

    brow = next((r for r in board if r.get("code") == code), {})
    dk_spread = None
    try:
        dk_spread = float(str(brow["dk_spread"]["home"]["close"]["line"]))
    except Exception:
        dk_spread = None
    dk_total = brow.get("dk_ou")
    sp_tk, tot_tk = _headline_tickers(meta, code, dk_spread, dk_total)

    game_events = [e for e in events if e.get("code") == code]
    game_events.sort(key=lambda e: e["t"])

    # score progression from the scoreboard file
    scores = []
    last = None
    for r in board:
        if r.get("code") != code:
            continue
        key = (r.get("hs"), r.get("as"), r.get("qtr"), r.get("state"))
        if key != last:
            scores.append({"t": r["t"], "hs": r.get("hs"), "as": r.get("as"),
                           "qtr": r.get("qtr"), "clock": r.get("clock"),
                           "state": r.get("state"), "detail": r.get("detail")})
            last = key

    rows = []
    for e in game_events:
        T = e["t"]
        kind = e.get("kind")
        fav_tk = None
        if kind == "scoring" and e.get("team"):
            team = ALIAS.get(e["team"], e["team"])
            fav_tk = next((tk for tk in ml_tks if tk.endswith("-" + team)), None)
        if fav_tk is None and ml_tks:
            # most-moved ML market as the reference side
            best, best_mv = None, -1
            for tk in ml_tks:
                blk = _move_block(by_tk[tk], T, books, tk, None)
                if blk and abs(blk["move_c"]) > best_mv:
                    best, best_mv = tk, abs(blk["move_c"])
            fav_tk = best
        rows.append({
            "t_feed_ct": _ct(T), "t": T, "kind": kind,
            "scoring_type": e.get("scoring_type"), "team": e.get("team"),
            "text": e.get("text"),
            "ml": _move_block(by_tk.get(fav_tk), T, books, fav_tk, None)
            if fav_tk else None,
            "ml_ticker": fav_tk,
            "spread": _move_block(by_tk.get(sp_tk), T, books, sp_tk, None)
            if sp_tk else None,
            "spread_ticker": sp_tk,
            "total": _move_block(by_tk.get(tot_tk), T, books, tot_tk, None)
            if tot_tk else None,
            "total_ticker": tot_tk,
        })
    final = scores[-1] if scores else {}
    return {"code": code, "event_ticker": ev_tk,
            "ml_tickers": ml_tks, "spread_ticker": sp_tk,
            "total_ticker": tot_tk, "dk_spread_home": dk_spread,
            "dk_total": dk_total, "n_events": len(rows),
            "score_progression": scores, "final": final, "events": rows}


def render_markdown(tl: dict) -> str:
    L = []
    L.append(f"## Single-game timeline: {tl['code']} "
             f"({tl['event_ticker']})")
    L.append("")
    f = tl.get("final") or {}
    L.append(f"Final scoreboard state on the tape: home {f.get('hs')} - "
             f"away {f.get('as')} ({f.get('state')}, {f.get('detail')}). "
             f"Headline markets tracked: ML {tl['ml_tickers']}, spread "
             f"{tl['spread_ticker']}, total {tl['total_ticker']} "
             f"(pregame DK witness only: spread {tl['dk_spread_home']}, "
             f"total {tl['dk_total']}).")
    L.append("")
    L.append("All times CT are our ESPN feed's print times (15s poll). "
             "Kalshi snapshots are on-change writes from a 10s poll, so "
             "every lag below is an upper bound quantised to the poll "
             "grid. 'Stale' means the executable quote still sat past "
             "the taker fee (0.07*P*(1-P)) plus 1c away from the "
             "post-event settled level at the first poll print at or "
             "after T_feed+tau. Depth is the recorded dollar depth at "
             "that stale touch (ML books only).")
    L.append("")
    if not tl["events"]:
        L.append("No major events for this game were printed by the "
                 "event feed inside the window.")
        return "\n".join(L)
    L.append("| Feed print (CT) | Event | ML move (c) | First ML move | "
             "ML settled lag | Suspended at print | Stale @2.5s | "
             "Stale @3.5s | Depth in stale window |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for r in tl["events"]:
        ml = r.get("ml") or {}
        label = r.get("scoring_type") or r.get("kind") or "event"
        if r.get("team"):
            label += f" ({r['team']})"
        if r.get("text"):
            label += f": {r['text']}"

        def fmt_stale(s):
            if s is None:
                return "n/a"
            if s.get("stale"):
                return f"YES, +{s.get('edge_c')}c"
            return f"no ({s.get('reason', 'repriced')})"
        depth = ""
        for s in (ml.get("stale_2p5"), ml.get("stale_3p5")):
            if s and s.get("stale") and s.get("depth_usd") is not None:
                depth = f"${s['depth_usd']:,.0f}"
                break
        L.append(
            f"| {r['t_feed_ct']} | {label} | {ml.get('move_c', 'n/a')} | "
            f"{ml.get('first_move_s', 'n/a')}s | "
            f"{ml.get('lag_to_settled_s', 'n/a')}s | "
            f"{ml.get('suspended_at_print')} | {fmt_stale(ml.get('stale_2p5'))} | "
            f"{fmt_stale(ml.get('stale_3p5'))} | {depth} |")
    L.append("")
    L.append("Spread and total detail per event (headline tickers "
             "above):")
    L.append("")
    L.append("| Feed print (CT) | Event | Spread move (c) / lag | "
             "Total move (c) / lag |")
    L.append("|---|---|---|---|")
    for r in tl["events"]:
        label = r.get("scoring_type") or r.get("kind") or "event"
        sp, tot = r.get("spread") or {}, r.get("total") or {}
        L.append(f"| {r['t_feed_ct']} | {label} | "
                 f"{sp.get('move_c', 'n/a')} / {sp.get('lag_to_settled_s', 'n/a')}s | "
                 f"{tot.get('move_c', 'n/a')} / {tot.get('lag_to_settled_s', 'n/a')}s |")
    L.append("")
    return "\n".join(L)


if __name__ == "__main__":
    import sys
    code = sys.argv[1] if len(sys.argv) > 1 else "BALHOU"
    tl = build_timeline(code)
    print(render_markdown(tl))
    with open(f"/home/hatch/workspace/beezy/live-odds-{code.lower()}-"
              f"timeline-2026-11-29.md", "w") as fh:
        fh.write(render_markdown(tl))
    with open(f"/home/hatch/workspace/beezy/live-odds-{code.lower()}-"
              f"timeline-2026-11-29.json", "w") as fh:
        json.dump(tl, fh, indent=1, default=str)
