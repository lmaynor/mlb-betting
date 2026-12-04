"""Loaders that assemble fleet-backtest frame rows from banked sources.

Each loader returns a frame-schema DataFrame (see frame.py). Loaders never
invent prices: a missing price side stays NaN and the coverage statement in
BACKTEST-PREP-2026-12-02.md says which families are price-ungradeable.

Only the rebounds loader is exercised end to end by the prep lane's plumbing
test. The rest encode the correct banked paths and join keys for the grading
lanes that dispatch after wave 4 is parent-verified.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import frame as F

BEEZY = "/home/hatch/workspace/beezy"
DESK = f"{BEEZY}/live-sniper-signals/nba/props_taker_desk"


def load_rebounds() -> pd.DataFrame:
    """MOD-REB-v2 graded rows (both walk-forward folds) + softest/median prices
    bridged from the RES-07 priced panel on (game, player, line)."""
    g = pd.read_parquet(f"{BEEZY}/mod-reb-v2/outputs/graded_rows.parquet")
    d = pd.DataFrame({
        "date": g["game_date"].astype(str), "cluster": g["game_id"].astype(str),
        "season": g["season_start"].astype(int), "family": "nba_rebounds",
        "entity": g["person_id"].astype(str), "strike": g["line"].astype(float),
        "y": g["over"].astype(float), "p_model": g["p_model"], "p_model_raw": g["p_model_raw"],
        "p_cons": g["p_cons"],
        # walk-forward folds as built: each scored season's parameters were fit
        # on strictly earlier seasons (grading lane re-confirms vs BUILD-REPORT)
        "fit_max_season": g["season_start"].astype(int) - 1,
    })
    # Price bridge: the panel's id space is BettingPros, the model's is the
    # NBA's, so ids never join directly. The producing build bridged on
    # (date, home team) -> game, then surname within (game, team), validated
    # by realized-stat equality (mod-reb-v2/code/build_rows.py: bridge()).
    # This loader uses the lighter (date, surname, line) key with ambiguous
    # keys dropped; the grading lane swaps in the build's exact bridge.
    pg = pd.read_parquet(f"{BEEZY}/refit-program/duck02/player_game_repaired.parquet",
                         columns=["game_id", "person_id", "player_name"]).drop_duplicates()
    names = dict(zip(zip(pg["game_id"], pg["person_id"]), pg["player_name"]))
    d["_name"] = [names.get((g, p)) for g, p in zip(d["cluster"].astype(int), d["entity"].astype(int))]
    d["_surname"] = d["_name"].astype(str).str.lower().str.split().str[-1]
    priced = pd.read_parquet(f"{BEEZY}/res07-work/out/nba/priced.parquet")
    extras = pd.read_parquet(f"{BEEZY}/res07-work/out/nba/extras.parquet")
    pre = priced[(priced["bp_stat"] == "reb") & (priced["pregame"] == True)]  # noqa: E712
    p = pre[["game_date", "player_norm", "line", "best_over_odds", "best_under_odds",
             "event_id", "player_id"]].copy()
    e = extras[extras["stat"] == "reb"][["event_id", "player_id", "line", "med_o", "med_u"]]
    p = p.merge(e, on=["event_id", "player_id", "line"], how="left")
    p["_surname"] = p["player_norm"].astype(str).str.split().str[-1]
    p["date"] = p["game_date"].astype(str)
    key = ["date", "_surname", "line"]
    p = p.groupby(key).filter(lambda x: len(x) == 1)
    d = d.merge(p[key + ["best_over_odds", "best_under_odds", "med_o", "med_u"]],
                left_on=["date", "_surname", "strike"], right_on=key, how="left")
    d = d.drop(columns=["_name", "_surname"])
    d["best_over_dec"] = d["best_over_odds"].map(
        lambda a: F.american_to_decimal(a) if pd.notna(a) else np.nan)
    d["best_under_dec"] = d["best_under_odds"].map(
        lambda a: F.american_to_decimal(a) if pd.notna(a) else np.nan)
    d["med_over_dec"] = d["med_o"]; d["med_under_dec"] = d["med_u"]
    return F.validate_frame(d)


def load_res07_nba_panel(stat: str) -> pd.DataFrame:
    """The historical BettingPros panel side (prices + consensus + outcomes are
    NOT here — outcomes/model attach in the family lane). Returns the priced
    panel rows for one stat: ast, pra, pts, reb, threes. This is the ONLY
    historical NBA prop price source; it carries no other stats."""
    p = pd.read_parquet(f"{BEEZY}/res07-work/out/nba/priced.parquet")
    p = p[p["bp_stat"] == stat]
    return p


def load_hf_nhl_closing() -> pd.DataFrame:
    """HF NHL closing odds, 2025-26: 1,394 games with closing ML/spread/total
    fairs AND final scores — the NHL game-lines price+outcome bank."""
    return pd.read_csv(f"{BEEZY}/nhl-closing-odds/nhl_2025_26_closing_odds.csv")


def load_desk_audit() -> pd.DataFrame:
    """Props desk verification audit (rebounds only, Nov 30 - Dec 1, 2026):
    carries p_model_side / p_blend_side and the Kalshi candidate touch.
    Closing snapshots bank separately (see coverage statement: as of the
    Dec 2 audit the live closing_snapshots.jsonl does not exist yet)."""
    rows = [json.loads(l) for l in open(f"{DESK}/verification_audit.jsonl")]
    return pd.DataFrame(rows)


def bp_library(series_id: str, date_from: str | None = None, date_to: str | None = None):
    """BettingPros library v1 (GCS bucket concrete-crow-445205-m4-mlb-data),
    read through its own manifest-driven reader. This is the deep historical
    price bank the RES-07 panel was extracted from — and it carries series
    the RES-07 extract never pulled: nba/props/steals (1,124,594 rows),
    nba/props/blocks (1,061,768), nba/props/double-double (626,147),
    nba/props/first-basket (519,115), nba/games q1-q4 + half markets,
    ncaab/games moneyline/spread/total (2021-11-01..2026-11-26), and
    nhl/props/blocked-shots (FIX status; reader serves 2026 rows only).
    Rows carry per-book odds with is_open/is_main flags and updated stamps:
    closing consensus = the is_open=False snapshot side, the same convention
    the RES-07 panel used. NEVER join on the library's `team` column (it is
    the player's CURRENT team); player identity keys on player_id.
    Requires GOOGLE_APPLICATION_CREDENTIALS (ADC) in the environment."""
    import sys
    sys.path.insert(0, f"{BEEZY}/bettingpros-library-v1")
    from reader import load  # noqa: PLC0415
    return load(series_id, date_from, date_to)


def bestbook_panel(date_from: str, date_to: str, league: str, market: str,
                   path: str = f"{BEEZY}/live-odds-measurement/bestbook_books.jsonl"):
    """Stream a FILTERED slice of a BestBook normalized tape (never materialize
    a whole tape — tape-layer rule). Yields row dicts for one league+market
    whose event date falls in [date_from, date_to]. Note the tapes are live
    captures: the live-odds tape's events start 2026-12-02 and the desk tape's
    rotated segments reach back to 2026-11-30. There is no historical
    (pre-Nov-30-2026) BestBook price history."""
    import datetime as _dt
    lo = _dt.date.fromisoformat(date_from); hi = _dt.date.fromisoformat(date_to)
    with open(path) as f:
        for line in f:
            if f'"{market}"' not in line:
                continue
            r = json.loads(line)
            if r.get("market") != market:
                continue
            ev = (r.get("bb_event") or "").split(":")
            if len(ev) < 3 or ev[0] != league:
                continue
            try:
                ed = _dt.date.fromisoformat(ev[1])
            except ValueError:
                continue
            if lo <= ed <= hi:
                yield r
