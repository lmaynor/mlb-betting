#!/usr/bin/env python3
"""Paper signal layer for the live NFL sniper (MAK-05 signal layer).

Owner framing (Luc, Nov 29): treat the Kalshi price like a stock price.
Our live fair is the valuation; a BUY signal fires when the market price
is cheap against our fair, a SELL signal when an open paper position's
price reaches or passes fair. PAPER ONLY. No orders, ever.

Model code is REUSED, not forked: this runner imports the committed
nfl/live_sniper package from ~/workspace/mlb-betting-live-sniper
(branch feat/live-nfl-sniper, HEAD cf2d46f): the market-free state
model + LiveFair (preview -> state edit -> live fair), previews_today
for fundamental previews, injuries.InjuryGuard for the injury state
machine, and gate_a._book_depth_dollars for touch depth.

Signal classes
--------------
EVENT : within 20s after a verified whitelist event (TD, FG, safety,
        verified turnover), graded at the book as of T_event + 2.7s
        (latency-adjusted). The executable book at that instant is the
        first snapshot print in [T+2.7, T+14.7] when one exists; when
        the book simply does not change (no print in the window), it is
        the last print at or before T+2.7, used only when that print is
        at most 15s old at the grading instant (one poll cycle of
        staleness in our knowledge, bounded). Fire when the executable
        touch differs from live fair by more than fee + 1.0c.
        Suspended/vanished book = no signal. Duplicate event prints
        (the poller re-emits plays with corrected text) are deduped by
        play_id.
VALUE : outside event windows; touch differs from live fair by more
        than fee + 1.0c sustained >= 10 consecutive seconds across
        snapshot prints of that ticker. Owner-directed stock class,
        labelled separately so grading can judge it on its own.

Sides: BUY_YES at the yes ask when fair_yes > ask by the bar;
BUY_NO at the no ask (= 1 - yes bid) when fair_yes < yes bid by the
bar. One open paper position per game+market (moneyline tickers only;
the tape's book file covers ML only). SELL (close) when the held side's
remaining edge at the current bid falls below 0.5c or flips sign;
positions still open at the final whistle settle at 1.0 / 0.0.

Injuries (step a2, unchanged): suspected injury to a tracked starter
(QB / RB1 / WR1, the only positions with measured deltas) freezes all
signals in that game; a confirmed exit (status Out) edits the preview
by the measured delta and only then does firing resume; a return
restores the prior preview. Injuries never trigger a signal.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

REPO = "/home/hatch/workspace/mlb-betting-live-sniper"
MEAS = "/home/hatch/workspace/beezy/live-odds-measurement"
OUTDIR = "/home/hatch/workspace/beezy/live-sniper-signals"
SIGNALS_PATH = f"{OUTDIR}/signals.jsonl"
STATE_PATH = f"{OUTDIR}/runner_state.json"
DATE = "2026-11-29"

os.chdir(REPO)
sys.path.insert(0, REPO)

from nfl.live_sniper.gate_a import _book_depth_dollars, fee  # noqa: E402
from nfl.live_sniper.injuries import InjuryGuard, surname  # noqa: E402
from nfl.live_sniper.live_fair import LiveFair, Preview  # noqa: E402
from nfl.live_sniper import previews_today  # noqa: E402

CT = ZoneInfo("America/Chicago")
LATENCY_S = 2.7          # latency adjustment for EVENT grading
EVENT_WINDOW_S = 20.0    # signal must be gradeable inside 20s of event
GRADE_SLACK_S = 12.0     # gate_a: first print in [tau, tau+12]
BAR_EXTRA = 0.01         # +1.0c beyond the taker fee
SELL_EDGE = 0.005        # close when remaining edge < 0.5c
SUSTAIN_S = 10.0         # VALUE class sustain requirement
MAX_SPREAD = 0.10        # wider than 10c = treated as suspended (gate_a)
ENTRY_CUTOFF_SEC = 300.0  # Luc, Nov 29: no new entries in the final 5:00
                         # of regulation; a position opened that late can
                         # only ride to settlement, never be managed out.
STATE_FRESH_S = 150.0    # scoreboard state older than this = no fair
HARD_STOP_EPOCH = 1796025600  # 2026-11-30 08:00 UTC

KALSHI2NFL = {"WSH": "WAS", "JAX": "JAC"}
ESPN2NFL = {"WSH": "WAS", "JAX": "JAC"}
INJURY_STATUSES = {"Questionable", "Out", "Doubtful", "Injured Reserve"}


def log(msg: str):
    print(f"[{datetime.now(timezone.utc).isoformat()}] {msg}", flush=True)


def iso_ct(t: float) -> str:
    return datetime.fromtimestamp(t, CT).isoformat()


def iso_utc(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).isoformat()


# ---------------------------------------------------------------- state
def fresh_state() -> dict:
    return {"offsets": {}, "games": {}}


def load_state() -> dict:
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH) as f:
            return json.load(f)
    return fresh_state()


def save_state(st: dict):
    # books and the live InjuryGuard object are runtime-only; the guard's
    # serializable state is synced into g["guard"] before every save.
    clean = {"offsets": st["offsets"], "games": {}}
    for c, g in st["games"].items():
        gg = {k: v for k, v in g.items() if k not in ("books", "_guard")}
        gg["books"] = {}
        clean["games"][c] = gg
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w") as f:
        json.dump(clean, f)
    os.replace(tmp, STATE_PATH)


def fresh_game(code: str) -> dict:
    return {
        "code": code,
        "event_ticker": f"KXNFLGAME-26NOV29{code}",
        "preview": None,          # {home, away, components, provenance}
        "preview_error": None,
        "tickers": {},            # tk -> {team_nfl, team_kalshi, is_home}
        "sb": None,               # latest scoreboard row (dict)
        "final": False,
        "positions": {},          # tk -> position dict
        "sustain": {},            # "tk|side" -> since epoch
        "pending_events": [],     # event dicts awaiting grading prints
        "seen_plays": [],         # play_ids already registered as events
        "last_snap": {},          # tk -> last snapshot row (quote fields)
        "guard": {"state": {}, "suspects": {}, "exits": {},
                  "freeze_windows": {}},
        "inj_map": None,          # {(team_nfl, surname): status}
        "inj_baseline_done": False,
        "books": {},              # tk -> [book rows]
        "stats": {"signals": 0, "events_seen": 0, "events_graded": 0},
    }


# ---------------------------------------------------------------- model
_MODELS = None
_DELTAS = None
_TOPS = None


def models():
    global _MODELS
    if _MODELS is None:
        _MODELS = previews_today._models()
    return _MODELS


def deltas():
    global _DELTAS
    if _DELTAS is None:
        with open("nfl/live_sniper/artifacts/injury_deltas.json") as f:
            _DELTAS = json.load(f)
    return _DELTAS


def top_players():
    global _TOPS
    if _TOPS is None:
        _TOPS = previews_today._top_players()
    return _TOPS


def build_preview_for(g: dict):
    """Build (or rebuild) the game's injury-adjusted fundamental preview
    via the committed previews_today pipeline. Called lazily at the
    game's first in-game row, when the archiver's T-85m roster capture
    exists and previews_today's roster_valid gate can pass."""
    res = previews_today.previews()
    entry = next((r for r in res if r.get("event") == g["event_ticker"]), None)
    if entry is None or "error" in entry or "home" not in entry:
        g["preview_error"] = (entry or {}).get("error", "matchup unresolved")
        log(f"{g['code']}: NO PREVIEW ({g['preview_error']}); no signals")
        return
    comp = entry["preview_injury_adjusted"]["components"]
    g["preview"] = {
        "home": entry["home"], "away": entry["away"],
        "components": {k: comp[k] for k in
                       ("off_h", "defa_h", "off_a", "defa_a")},
        "provenance": entry["preview_injury_adjusted"].get("provenance", {}),
        "injury_notes": entry.get("injury_notes"),
        "listed_qbs": entry.get("listed_qbs", {}),
    }
    # discover ML tickers from market meta
    meta = [json.loads(l) for l in open(f"{MEAS}/kalshi_market_meta.jsonl")]
    for m in meta:
        if m.get("series") == "KXNFLGAME" and m.get("ev") == g["event_ticker"]:
            suffix = m["tk"].rsplit("-", 1)[-1]
            team_nfl = KALSHI2NFL.get(suffix, suffix)
            g["tickers"][m["tk"]] = {
                "team_kalshi": suffix, "team_nfl": team_nfl,
                "is_home": team_nfl == entry["home"]}
    log(f"{g['code']}: preview built {entry['away']}@{entry['home']} "
        f"wp_home={entry['preview_injury_adjusted']['wp_home']} "
        f"tickers={list(g['tickers'])}")


def current_preview_obj(g: dict) -> Preview | None:
    """Preview object with any confirmed in-game exit edits applied."""
    pv = g["preview"]
    if pv is None:
        return None
    c = pv["components"]
    p = Preview(pv["home"], pv["away"], c["off_h"], c["defa_h"],
                c["off_a"], c["defa_a"], dict(pv.get("provenance") or {}))
    guard = guard_of(g)
    for ex in guard.exits.get(g["code"], []):
        if not ex.get("returned"):
            p = p.edited(ex["team"], delta_off=ex["delta_off_epa"],
                         reason=f"confirmed exit {ex['player']}")
    return p


def guard_of(g: dict) -> InjuryGuard:
    if "_guard" not in g:
        gr = InjuryGuard()
        saved = g["guard"]
        gr.state = saved.get("state", {})
        gr.suspects = saved.get("suspects", {})
        gr.exits = saved.get("exits", {})
        gr.freeze_windows = saved.get("freeze_windows", {})
        g["_guard"] = gr
    return g["_guard"]


def sync_guard(g: dict):
    gr = g.get("_guard")
    if gr is not None:
        g["guard"] = {"state": gr.state, "suspects": gr.suspects,
                      "exits": gr.exits, "freeze_windows": gr.freeze_windows}


def fair_yes(g: dict, tk: str, sd: float, sec: float, cur_total: float):
    """Model live fair for one ML ticker's YES at a game state."""
    p = current_preview_obj(g)
    if p is None:
        return None
    lf = LiveFair(models(), p)
    wp_home = lf.live_fair(sd, sec, cur_total)["wp_home"]
    return wp_home if g["tickers"][tk]["is_home"] else 1.0 - wp_home


def state_sd_sec(g: dict):
    """(sd, sec, cur_total) from the latest scoreboard state, or None."""
    sb = g["sb"]
    if sb is None or sb.get("state") != "in":
        return None
    sec = previews_today._sec_remaining(sb.get("qtr"), sb.get("clock"))
    if sec is None:
        return None
    hs, as_ = int(sb["hs"]), int(sb["as"])
    return hs - as_, float(sec), hs + as_


# ---------------------------------------------------------------- books
def buy_depth(g: dict, tk: str, t_ref: float, side: str, limit: float):
    rows = g["books"].get(tk, [])
    if not rows:
        return None
    return _book_depth_dollars(rows, tk, t_ref, side, limit)


def sell_depth(g: dict, tk: str, t_ref: float, side: str, price: float):
    """Depth at the exit touch, mirroring gate_a's dollar convention
    (sum of level size x price over the level at the exit price, on the
    bid side of the held contract)."""
    rows = [b for b in g["books"].get(tk, []) if b.get("t", 0) <= t_ref + 15]
    if not rows:
        return None
    ob = rows[-1].get("ob") or {}
    levels = ob.get("yes_dollars") if side == "YES" else ob.get("no_dollars")
    if not levels:
        return None
    tot = 0.0
    hit = False
    for p, s in levels:
        if abs(float(p) - price) < 1e-9:
            tot += float(s) * price
            hit = True
    return round(tot, 2) if hit else 0.0


# ---------------------------------------------------------------- signals
def emit(g: dict, sig: dict, backfill: bool):
    sig["backfill"] = backfill
    with open(SIGNALS_PATH, "a") as f:
        f.write(json.dumps(sig) + "\n")
    g["stats"]["signals"] += 1
    log(f"SIGNAL {sig['game']} {sig['class']} {sig['action']} "
        f"{sig['market_ticker']} @ {sig['price']} fair {sig['fair']} "
        f"gap {sig['gap_c']}c backfill={backfill}")


def try_buy(g: dict, tk: str, row: dict, fair: float, cls: str,
            backfill: bool, extra: dict):
    """Evaluate both buy sides on one executable book print. Opens a
    paper position and emits the signal if a side clears the bar."""
    if tk in g["positions"]:
        return
    sss = state_sd_sec(g)
    if sss is not None and sss[1] <= ENTRY_CUTOFF_SEC:
        if not g["stats"].get("cutoff_logged"):
            g["stats"]["cutoff_logged"] = True
            log(f"ENTRY CUTOFF {g['code']}: new entries blocked, "
                f"{sss[1]:.0f}s left in regulation")
        g["stats"]["cutoff_blocks"] = \
            g["stats"].get("cutoff_blocks", 0) + 1
        return
    if not guard_of(g).firing_allowed(g["code"]):
        return
    if row.get("status") != "active":
        return
    try:
        yb, ya = float(row["yb"]), float(row["ya"])
        nb, na = float(row["nb"]), float(row["na"])
    except (TypeError, ValueError, KeyError):
        return
    if ya - yb > MAX_SPREAD:
        return
    t = float(row["t"])
    cands = []
    gap_yes = fair - ya
    if gap_yes > fee(ya) + BAR_EXTRA:
        cands.append(("BUY_YES", "YES", ya, gap_yes))
    gap_no = yb - fair
    if gap_no > fee(na) + BAR_EXTRA:
        cands.append(("BUY_NO", "NO", na, gap_no))
    if not cands:
        return
    action, side, price, gap = max(cands, key=lambda c: c[3])
    fair_side = fair if side == "YES" else 1.0 - fair
    depth = buy_depth(g, tk, t, "yes" if side == "YES" else "no", price)
    g["positions"][tk] = {
        "side": side, "entry_price": price, "entry_t": t,
        "entry_class": cls, "entry_fair_yes": fair,
        "game": g["code"],
    }
    sig = {
        "ts_utc": iso_utc(t), "ts_ct": iso_ct(t), "game": g["code"],
        "market_ticker": tk, "class": cls, "action": action,
        "price": round(price, 4), "fair": round(fair_side, 4),
        "fair_yes": round(fair, 4), "gap_c": round(gap * 100, 2),
        "depth_at_touch": depth,
    }
    sig.update(extra)
    emit(g, sig, backfill)


def try_sell(g: dict, tk: str, row: dict, fair: float, backfill: bool):
    pos = g["positions"].get(tk)
    if pos is None or float(row["t"]) <= pos["entry_t"]:
        return
    if row.get("status") != "active":
        return
    try:
        yb, ya = float(row["yb"]), float(row["ya"])
        nb = float(row["nb"])
    except (TypeError, ValueError, KeyError):
        return
    t = float(row["t"])
    if pos["side"] == "YES":
        exit_price, edge = yb, fair - yb
    else:
        exit_price, edge = nb, (1.0 - fair) - nb
    if edge >= SELL_EDGE:
        return
    pnl = exit_price - pos["entry_price"]
    depth = sell_depth(g, tk, t, pos["side"], exit_price)
    sig = {
        "ts_utc": iso_utc(t), "ts_ct": iso_ct(t), "game": g["code"],
        "market_ticker": tk, "class": pos["entry_class"], "action": "SELL",
        "price": round(exit_price, 4),
        "fair": round(fair if pos["side"] == "YES" else 1.0 - fair, 4),
        "fair_yes": round(fair, 4), "gap_c": round(edge * 100, 2),
        "depth_at_touch": depth,
        "entry_price": pos["entry_price"], "entry_class": pos["entry_class"],
        "pnl_per_contract": round(pnl, 4), "pnl_c": round(pnl * 100, 2),
        "exit_reason": "edge_below_0.5c",
    }
    del g["positions"][tk]
    emit(g, sig, backfill)


def settle_game(g: dict, backfill: bool):
    sb = g["sb"]
    hs, as_ = int(sb["hs"]), int(sb["as"])
    t = float(sb["t"])
    for tk, pos in list(g["positions"].items()):
        info = g["tickers"].get(tk, {})
        team_score = hs if info.get("is_home") else as_
        opp_score = as_ if info.get("is_home") else hs
        yes_pays = 1.0 if team_score > opp_score else 0.0
        settle_price = yes_pays if pos["side"] == "YES" else 1.0 - yes_pays
        pnl = settle_price - pos["entry_price"]
        sig = {
            "ts_utc": iso_utc(t), "ts_ct": iso_ct(t), "game": g["code"],
            "market_ticker": tk, "class": pos["entry_class"],
            "action": "SELL", "price": settle_price,
            "fair": settle_price, "fair_yes": yes_pays,
            "gap_c": 0.0, "depth_at_touch": None,
            "entry_price": pos["entry_price"],
            "entry_class": pos["entry_class"],
            "pnl_per_contract": round(pnl, 4), "pnl_c": round(pnl * 100, 2),
            "exit_reason": "settlement",
            "final_score": f"{g['preview']['away'] if g['preview'] else ''} "
                           f"{as_} @ {g['preview']['home'] if g['preview'] else ''} {hs}",
        }
        del g["positions"][tk]
        emit(g, sig, backfill)
    g["final"] = True


# ---------------------------------------------------------------- injuries
def tracked_starters(g: dict) -> dict:
    """{(team_nfl, surname): (full_name, position)} for QB/RB1/WR1."""
    pv = g["preview"]
    out = {}
    if pv is None:
        return out
    tops = top_players()
    for team in (pv["home"], pv["away"]):
        qb = (pv.get("listed_qbs") or {}).get(team)
        if qb:
            out[(team, surname(qb))] = (qb, "QB")
        tp = tops.get(team, {})
        if tp.get("RB"):
            out[(team, surname(tp["RB"]))] = (tp["RB"], "RB")
        if tp.get("WR"):
            out[(team, surname(tp["WR"]))] = (tp["WR"], "WR")
    return out


def process_injury_blob(g: dict, row: dict):
    """Drive the InjuryGuard from ESPN summary injury-blob diffs.
    Only tracked starters (QB/RB1/WR1) can freeze or edit: the blob is
    a partial re-render of the summary injury section and cannot
    identify other in-game injuries reliably (gate_a's caveat)."""
    if g["preview"] is None:
        return
    tracked = tracked_starters(g)
    if not tracked:
        return
    t = float(row["t"])
    cur: dict[tuple, str] = {}
    names: dict[tuple, str] = {}
    for block in row.get("injuries") or []:
        team_espn = (block.get("team") or {}).get("abbreviation")
        team = ESPN2NFL.get(team_espn, team_espn)
        for p in block.get("injuries") or []:
            ath = p.get("athlete") or {}
            name = ath.get("displayName") or ath.get("fullName") or ""
            if not name:
                continue
            key = (team, surname(name))
            if key in tracked:
                cur[key] = p.get("status") or ""
                names[key] = name
    guard = guard_of(g)
    code = g["code"]
    if not g["inj_baseline_done"]:
        g["inj_map"] = {f"{k[0]}|{k[1]}": v for k, v in cur.items()}
        g["inj_baseline_done"] = True
        return
    prev = {(k.split("|", 1)[0], k.split("|", 1)[1]): v
            for k, v in (g["inj_map"] or {}).items()}
    d = deltas()
    for key, status in cur.items():
        old = prev.get(key)
        if status == old:
            continue
        full, pos = tracked[key]
        team = key[0]
        if status in INJURY_STATUSES and old not in INJURY_STATUSES:
            # suspected: freeze first, in either direction
            if guard.firing_allowed(code):
                guard.on_suspected(code, full, t, "espn_summary_blob")
                log(f"{code}: injury SUSPECTED {full} ({team} {pos}) "
                    f"status {old} -> {status}; firing frozen")
            if status == "Out":
                # ruled out on the report = confirmed exit
                if pos == "QB":
                    delta = d["qb_off_epa_delta_starter_out"]
                elif pos == "RB":
                    delta = (d.get("rb1_absence") or {}).get("delta_off_epa")
                else:
                    delta = (d.get("wr1_absence") or {}).get("delta_off_epa")
                if delta is None:
                    delta = 0.0
                guard.on_confirmed_exit(code, full, t, pos, float(delta))
                guard.exits[code][-1]["team"] = team
                guard.resume_after_edit(code, t)
                log(f"{code}: injury CONFIRMED EXIT {full} ({team} {pos}); "
                    f"preview edited by delta_off_epa={delta}; resumed")
        elif status not in INJURY_STATUSES and old in INJURY_STATUSES:
            # back to Active: clear suspicion / record a return
            exits = guard.exits.get(code, [])
            open_exit = next((e for e in exits
                              if e["player"] == full and not e.get("returned")),
                             None)
            if open_exit is not None:
                guard.on_returned(code, full, t)
                guard.resume_after_edit(code, t)
                log(f"{code}: injury RETURN {full} ({team} {pos}); "
                    f"preview restored; resumed")
            else:
                guard.on_cleared(code, t)
                log(f"{code}: injury CLEARED {full} ({team} {pos}); resumed")
    merged = dict(prev)
    merged.update(cur)
    g["inj_map"] = {f"{k[0]}|{k[1]}": v for k, v in merged.items()}


# ---------------------------------------------------------------- events
EVENT_POINTS = {"Touchdown": 6, "Field Goal": 3, "Safety": 2}


def pre_event_state(g: dict, row: dict, label: str, post_state):
    """Pre-event (sd, sec, cur_total): the post-event state with the
    play's points removed from the scoring team's side. Turnovers do
    not change the score, so pre == post. When the event row does not
    carry the post score itself, pre == post as well (the state delta
    is then zero and the anchored fair collapses to the pre-event mid:
    fail-closed for the executor's anchored gate)."""
    if post_state is None or label not in EVENT_POINTS:
        return post_state
    if row.get("hs") is None or row.get("as") is None:
        return post_state
    team = ESPN2NFL.get(row.get("team"), row.get("team"))
    home_teams = {info["team_nfl"] for info in g["tickers"].values()
                  if info.get("is_home")}
    if g["preview"] is not None:
        home_teams.add(g["preview"]["home"])
    if team is None or not home_teams:
        return post_state
    hs, as_ = int(row["hs"]), int(row["as"])
    pts = EVENT_POINTS[label]
    if team in home_teams:
        hs -= pts
    else:
        as_ -= pts
    _, sec, _ = post_state
    return hs - as_, sec, hs + as_


def is_verified_event(row: dict) -> str | None:
    """Whitelist label for a verified event row, else None.
    4th-down and red-zone explosive classes have no event source on
    this tape (the poller emits none; the ParlayAPI capture is
    match-state frames without play detail), so they cannot fire."""
    kind = row.get("kind")
    if kind == "scoring":
        st = row.get("scoring_type")
        if st in ("Touchdown", "Field Goal", "Safety"):
            return st
        return None
    if kind == "turnover_candidate":
        typ = row.get("type") or ""
        if "Interception" in typ or typ == "Fumble Recovery (Opponent)":
            return "Turnover"
        return None
    return None


def event_state(g: dict, row: dict):
    """Post-event (sd, sec, cur_total) from the event row itself when it
    carries the score (scoring rows do; TD rows are pre-PAT), else from
    the latest scoreboard state."""
    if row.get("hs") is not None and row.get("as") is not None:
        sec = previews_today._sec_remaining(row.get("qtr"), row.get("clock"))
        if sec is not None:
            hs, as_ = int(row["hs"]), int(row["as"])
            return hs - as_, float(sec), hs + as_
    return state_sd_sec(g)


# ---------------------------------------------------------------- stream
class Stream:
    def __init__(self, state: dict, codes: list[str], backfill: bool):
        self.state = state
        self.backfill = backfill
        for c in codes:
            state["games"].setdefault(c, fresh_game(c))
        self.games = {c: state["games"][c] for c in codes}
        for g in self.games.values():
            g.setdefault("_guard", None)
            g.pop("_guard", None)

    # -- row handlers -------------------------------------------------
    def on_scoreboard(self, g: dict, row: dict):
        g["sb"] = {k: row.get(k) for k in
                   ("t", "state", "detail", "qtr", "clock", "hs", "as")}
        if row.get("state") == "in" and g["preview"] is None \
                and g["preview_error"] is None:
            build_preview_for(g)
        if row.get("state") == "post" and not g["final"] \
                and g["positions"]:
            settle_game(g, self.backfill)
        elif row.get("state") == "post":
            g["final"] = True

    def on_event(self, g: dict, row: dict):
        kind = row.get("kind")
        if kind == "injury_blob_change":
            process_injury_blob(g, row)
            return
        if kind == "status" and row.get("to") == "in" \
                and g["preview"] is None and g["preview_error"] is None:
            build_preview_for(g)
            return
        label = is_verified_event(row)
        if label is None:
            return
        pid = row.get("play_id")
        if pid is not None:
            if pid in g["seen_plays"]:
                return  # poller re-print of an already-registered play
            g["seen_plays"].append(pid)
        g["stats"]["events_seen"] += 1
        st = event_state(g, row)
        # Anchored-fair inputs (Neon FLAG 2): the Kalshi mid on each
        # ticker as of the last snapshot at or before the event, and
        # the pre-event game state, so grading can compute
        # anchored_fair = pre_event_mid + (wp_post - wp_pre) with the
        # state-only WP delta.
        pre_mids = {}
        for tk in g["tickers"]:
            ls = g["last_snap"].get(tk)
            if ls is not None and ls.get("yb") is not None \
                    and ls.get("ya") is not None:
                pre_mids[tk] = round(
                    (float(ls["yb"]) + float(ls["ya"])) / 2.0, 4)
        g["pending_events"].append({
            "T": float(row["t"]), "label": label,
            "text": (row.get("text") or row.get("type") or "")[:120],
            "state": st, "graded_tks": [],
            "pre_state": pre_event_state(g, row, label, st),
            "pre_mids": pre_mids,
        })

    def on_book(self, g: dict, row: dict):
        tk = row.get("tk")
        lst = g["books"].setdefault(tk, [])
        lst.append(row)
        if len(lst) > 400:
            del lst[: len(lst) - 400]

    def on_snapshot(self, g: dict, row: dict):
        tk = row.get("tk")
        if tk not in g["tickers"]:
            return
        t = float(row["t"])
        # 1) grade pending EVENT checks. Fresh print inside the window
        # wins; otherwise fall back to the last print at or before the
        # latency point when our knowledge of the book is <= 15s old.
        for pe in list(g["pending_events"]):
            T = pe["T"]
            if tk in pe["graded_tks"] or t < T + LATENCY_S:
                continue
            grade_row, basis = None, None
            if t <= T + LATENCY_S + GRADE_SLACK_S:
                grade_row, basis = row, "fresh_print"
            else:
                ls = g["last_snap"].get(tk)
                if ls is not None and (T + LATENCY_S) - ls["t"] <= 15.0:
                    grade_row = dict(ls)
                    grade_row["t"] = T + LATENCY_S
                    basis = "last_print_at_latency_point"
                else:
                    pe["graded_tks"].append(tk)  # window missed: no signal
                    continue
            pe["graded_tks"].append(tk)
            if pe["state"] is None:
                continue
            sd, sec, cur = pe["state"]
            fair = fair_yes(g, tk, sd, sec, cur)
            if fair is None:
                continue
            g["stats"]["events_graded"] += 1
            # Anchored fair (Neon FLAG 2): market level + state-only
            # model delta. wp_pre uses the SAME (possibly edited)
            # preview at the pre-event state, so the preview's level
            # cancels out of the delta.
            wp_pre = None
            if pe.get("pre_state") is not None:
                wp_pre = fair_yes(g, tk, *pe["pre_state"])
            pre_mid = (pe.get("pre_mids") or {}).get(tk)
            anchored = None
            if pre_mid is not None and wp_pre is not None:
                anchored = round(min(1.0, max(0.0,
                                 pre_mid + (fair - wp_pre))), 4)
            try_buy(g, tk, grade_row, fair, "EVENT", self.backfill,
                    {"event": pe["label"], "event_text": pe["text"],
                     "event_t_utc": iso_utc(T), "grade_basis": basis,
                     "pre_event_mid": pre_mid,
                     "wp_pre": round(wp_pre, 4) if wp_pre is not None else None,
                     "wp_post": round(fair, 4),
                     "anchored_fair": anchored})
        g["last_snap"][tk] = {k: row.get(k) for k in
                              ("t", "yb", "ya", "nb", "na", "status")}
        g["pending_events"] = [
            pe for pe in g["pending_events"]
            if not (len(pe["graded_tks"]) >= max(1, len(g["tickers"]))
                    or t > pe["T"] + EVENT_WINDOW_S)]
        # 2) SELL check on the open position
        sss = state_sd_sec(g)
        if tk in g["positions"] and sss is not None:
            fair = fair_yes(g, tk, *sss)
            if fair is not None:
                try_sell(g, tk, row, fair, self.backfill)
        # 3) VALUE sustain check
        if tk not in g["positions"] and sss is not None \
                and guard_of(g).firing_allowed(g["code"]):
            fair = fair_yes(g, tk, *sss)
            if fair is not None:
                self.value_check(g, tk, row, fair)

    def value_check(self, g: dict, tk: str, row: dict, fair: float):
        if row.get("status") != "active":
            g["sustain"] = {k: v for k, v in g["sustain"].items()
                            if not k.startswith(tk + "|")}
            return
        try:
            yb, ya = float(row["yb"]), float(row["ya"])
            na = float(row["na"])
        except (TypeError, ValueError, KeyError):
            return
        t = float(row["t"])
        if ya - yb > MAX_SPREAD:
            g["sustain"] = {k: v for k, v in g["sustain"].items()
                            if not k.startswith(tk + "|")}
            return
        conds = {}
        if fair - ya > fee(ya) + BAR_EXTRA:
            conds["YES"] = ("BUY_YES", ya, fair - ya)
        if yb - fair > fee(na) + BAR_EXTRA:
            conds["NO"] = ("BUY_NO", na, yb - fair)
        for side in ("YES", "NO"):
            key = f"{tk}|{side}"
            if side not in conds:
                g["sustain"].pop(key, None)
                continue
            since = g["sustain"].get(key)
            if since is None:
                g["sustain"][key] = t
            elif t - since >= SUSTAIN_S:
                sb = g["sb"] or {}
                extra = {"state_desc":
                         f"Q{sb.get('qtr')} {sb.get('clock')} "
                         f"{g['preview']['away'] if g['preview'] else ''} "
                         f"{sb.get('as')} @ "
                         f"{g['preview']['home'] if g['preview'] else ''} "
                         f"{sb.get('hs')}"}
                try_buy(g, tk, row, fair, "VALUE", self.backfill, extra)
                g["sustain"].pop(key, None)

    # -- dispatch ------------------------------------------------------
    def process(self, rows: list[dict]):
        rows.sort(key=lambda r: r.get("t", 0))
        for row in rows:
            src = row.get("_src")
            code = row.get("code")
            if src == "snap":
                ev = row.get("ev", "")
                code = ev.replace("KXNFLGAME-26NOV29", "") if ev else None
            elif src == "book":
                tk = row.get("tk", "")
                code = tk.replace("KXNFLGAME-26NOV29", "").rsplit("-", 1)[0] \
                    if tk else None
            g = self.games.get(code or "")
            if g is None:
                continue
            if src == "sb":
                self.on_scoreboard(g, row)
            elif src == "ev":
                self.on_event(g, row)
            elif src == "book":
                self.on_book(g, row)
            elif src == "snap":
                if row.get("series") == "KXNFLGAME":
                    self.on_snapshot(g, row)
        for g in self.games.values():
            sync_guard(g)
            g.pop("_guard", None)


# ---------------------------------------------------------------- io
FILES = {"snap": "kalshi_snapshots.jsonl", "book": "kalshi_books.jsonl",
         "ev": "espn_events.jsonl", "sb": "espn_scoreboard.jsonl"}


def read_new(state: dict, src: str, to_eof: bool = True) -> list[dict]:
    path = f"{MEAS}/{FILES[src]}"
    off = state["offsets"].get(src, 0)
    size = os.path.getsize(path)
    if size < off:  # file rotated/truncated: restart from 0
        off = 0
    if size == off:
        return []
    rows = []
    with open(path, "rb") as f:
        f.seek(off)
        data = f.read()
    end = data.rfind(b"\n")
    if end < 0:
        return []
    chunk = data[: end + 1]
    state["offsets"][src] = off + len(chunk)
    for line in chunk.decode("utf-8", "replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        r["_src"] = src
        rows.append(r)
    return rows


def collect(state: dict) -> list[dict]:
    rows = []
    for src in FILES:
        rows.extend(read_new(state, src))
    return rows


# ---------------------------------------------------------------- modes
def run_backfill(code: str):
    state = load_state()
    stream = Stream(state, [code], backfill=True)
    rows = collect(state)
    stream.process(rows)
    save_state(state)
    g = state["games"][code]
    sync_guard(g)
    log(f"backfill {code} done: stats={g['stats']} "
        f"open_positions={list(g['positions'])} final={g['final']}")


def run_follow(codes: list[str]):
    state = load_state()
    stream = Stream(state, codes, backfill=False)
    log(f"follow start: {codes}")
    while True:
        rows = collect(state)
        if rows:
            stream.process(rows)
            save_state(state)
        done = all(state["games"][c]["final"] for c in codes)
        if done:
            log("all followed games final; exiting clean")
            return 0
        if time.time() > HARD_STOP_EPOCH:
            log("hard stop reached; exiting")
            return 0
        time.sleep(5)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backfill", metavar="CODE")
    ap.add_argument("--follow", nargs="+", metavar="CODE")
    a = ap.parse_args()
    if a.backfill:
        run_backfill(a.backfill)
        return 0
    if a.follow:
        return run_follow(a.follow)
    ap.error("one of --backfill / --follow is required")


if __name__ == "__main__":
    sys.exit(main())
