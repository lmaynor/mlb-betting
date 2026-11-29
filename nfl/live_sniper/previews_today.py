"""Pregame previews for today's games (MAK-05): fundamental preview
per matchup, raw and injury-adjusted, with the market open carried
only as a labelled outside witness. Also emits decomposition samples
(preview / state edit / live fair) from recorded scoreboard states.

Usage:
  previews_today.py previews   -> JSON of previews for today's games
  previews_today.py decompose  -> JSON of decomposition samples from
                                  the measurement tape's scoreboard
"""
from __future__ import annotations

import json
import pickle
import sys

import numpy as np
import pandas as pd

from .injuries import load_availability
from .live_fair import LiveFair, apply_pregame_injuries, build_preview
from .team_strength import latest_strengths
from .state_model import load_pbp

DATE = "2026-11-29"
WEEK = 12
SEASON = 2026
MEAS = "/home/hatch/workspace/beezy/live-odds-measurement"
KALSHI2NFL = {"WSH": "WAS", "JAX": "JAC", "JAC": "JAX"}


def _models():
    return pickle.load(open("nfl/live_sniper/artifacts/production_models.pkl", "rb"))


def _top_players() -> dict:
    ps = pd.read_parquet(
        "/home/hatch/workspace/beezy/modeling-build1-cache/NFL/nflverse/"
        "player_stats/player_stats_2026.parquet",
        columns=["player_display_name", "position", "team", "carries", "targets"])
    out = {}
    for pos, col in (("RB", "carries"), ("WR", "targets")):
        top = (ps[ps["position"] == pos]
               .groupby(["team", "player_display_name"], as_index=False)[col].sum()
               .sort_values(col, ascending=False).drop_duplicates("team"))
        for r in top.itertuples():
            out.setdefault(r.team, {})[pos] = r.player_display_name.split()[-1]
    return out


def _matchups() -> list[dict]:
    meta = [json.loads(l) for l in open(f"{MEAS}/kalshi_market_meta.jsonl")]
    games: dict[str, list[str]] = {}
    for r in meta:
        if r["series"] != "KXNFLGAME":
            continue
        suffix = r["tk"].rsplit("-", 1)[-1]
        games.setdefault(r["ev"], []).append(
            KALSHI2NFL.get(suffix, suffix))
    sb = [json.loads(l) for l in open(f"{MEAS}/espn_scoreboard.jsonl")]
    gid_by_code = {}
    for r in sb:
        gid_by_code.setdefault(r["code"], r["gid"])
    sched = pd.read_parquet(
        "/home/hatch/workspace/beezy/modeling-build1-cache/NFL/nflverse/"
        "schedules/schedules.parquet")
    sched = sched[(sched["season"] == SEASON) & (sched["week"] == WEEK)]
    pair_info = {}
    for r in sched.itertuples():
        pair_info[frozenset((r.home_team, r.away_team))] = {
            "home": r.home_team, "away": r.away_team,
            "home_qb": r.home_qb_name, "away_qb": r.away_qb_name,
            "gameday": str(r.gameday), "gametime": str(r.gametime)}
    out = []
    for ev, abbrs in sorted(games.items()):
        code = ev.split("26NOV29", 1)[1]
        g = {"event": ev, "code": code, "gid": gid_by_code.get(code)}
        info = pair_info.get(frozenset(abbrs))
        if info:
            g.update(info)
        out.append(g)
    return out


def previews() -> list[dict]:
    models = _models()
    pbp = load_pbp([2025, 2026])
    strengths = latest_strengths(pbp)
    avail = load_availability(DATE)
    deltas = json.load(open("nfl/live_sniper/artifacts/injury_deltas.json"))
    tops = _top_players()
    res = []
    for g in _matchups():
        if "home" not in g:
            res.append({"event": g["event"], "error": "matchup unresolved"})
            continue
        home, away = g["home"], g["away"]
        raw = build_preview(home, away, strengths,
                            provenance={"source": "EPA strength, as-of latest banked game"})
        qb_names = {home: g["home_qb"], away: g["away_qb"]}
        # roster evidence is valid only for a genuine T-85m capture:
        # kickoff (ET, UTC-5 on Nov 29) minus the roster capture time
        # must sit in [0.5h, 3h].
        roster_valid = False
        if not avail.empty and g.get("gametime"):
            ko = pd.Timestamp(f"{g['gameday']} {g['gametime']}", tz="US/Eastern")
            cr = avail[(avail["kind"] == "core_roster")
                       & (avail["event_id"].astype(str) == str(g["gid"]))]
            if len(cr):
                cap = pd.Timestamp(cr["captured_at_utc"].max())
                hrs = (ko - cap.tz_convert("US/Eastern")).total_seconds() / 3600
                roster_valid = 0.5 <= hrs <= 3.0
        adj = apply_pregame_injuries(raw, avail, g["gid"], qb_names, deltas,
                                     tops, roster_valid=roster_valid)
        lf_raw, lf_adj = LiveFair(models, raw), LiveFair(models, adj)
        res.append({
            "event": g["event"], "gid": g["gid"], "home": home, "away": away,
            "listed_qbs": qb_names,
            "preview_raw": lf_raw.preview_fair(),
            "preview_injury_adjusted": lf_adj.preview_fair(),
            "injury_notes": adj.provenance.get("injuries"),
        })
    return res


def _sec_remaining(qtr, clock):
    try:
        mm, ss = str(clock).split(":")
        in_q = int(mm) * 60 + int(ss)
    except Exception:
        return None
    if qtr is None or qtr < 1 or qtr > 4:
        return None
    return (4 - int(qtr)) * 900 + in_q


def decompose_samples(n_big: int = 3) -> list[dict]:
    models = _models()
    pbp = load_pbp([2025, 2026])
    strengths = latest_strengths(pbp)
    prev = {p["event"]: p for p in previews() if "home" in p}
    sb = [json.loads(l) for l in open(f"{MEAS}/espn_scoreboard.jsonl")]
    by_gid: dict[str, list] = {}
    for r in sb:
        by_gid.setdefault(r["gid"], []).append(r)
    samples = []
    for g in prev.values():
        rows = by_gid.get(g["gid"], [])
        lf = LiveFair(models, build_preview(g["home"], g["away"], strengths))
        best = None
        for r in rows:
            if r.get("state") != "in":
                continue
            sec = _sec_remaining(r.get("qtr"), r.get("clock"))
            if sec is None:
                continue
            sd = int(r["hs"]) - int(r["as"])
            cur = int(r["hs"]) + int(r["as"])
            d = lf.decompose(sd, sec, cur)
            edit = abs(d["moneyline_wp_home"]["state_edit_pp"])
            if best is None or edit > best[0]:
                best = (edit, r, d)
        if best:
            samples.append({"event": g["event"], "home": g["home"],
                            "away": g["away"], "moment": {
                                "qtr": best[1].get("qtr"),
                                "clock": best[1].get("clock"),
                                "score": f"{best[1].get('as')}-{best[1].get('hs')}"},
                            "decomposition": best[2],
                            "_edit": best[0]})
    samples.sort(key=lambda x: -x["_edit"])
    for s in samples:
        s.pop("_edit", None)
    return samples[:n_big]


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "previews"
    if mode == "previews":
        print(json.dumps(previews(), indent=1))
    elif mode == "decompose":
        print(json.dumps(decompose_samples(), indent=1))
