#!/usr/bin/env python3
"""PROT P(C) measurement: probability a player enters in the first half, never plays after halftime
(including overtime), and has not reached a threshold.  Analysis script only (not production code).

Inputs (read-only copies of GCS NBA/hoopr/pbp and NBA/hoopr/player_boxscores):
  play_by_play_{Y}.parquet, player_box_{Y}.parquet for Y in YEARS (hoopR season = ending year).
Outputs: player_game.parquet (one row per player-game) and results.json (all tables).

Method (all rules fixed before any P(C) was looked at):
  * Lineups: start from the box score's five starters per team, apply every Substitution event in play order
    (athlete_id_1 enters, athlete_id_2 leaves).  A player is "present" in a period if he is on court at the first
    live-action event of that period (after zero-clock substitutions) or enters later in the period.
  * in_1H = present in period 1 or 2; in_2H = present in any period >= 3 (overtime included).
  * Exit event E = in_1H and not in_2H.  Threshold event for strike K on stat S: E and S_final < K.
  * Population: regular season (season_type 2) players with in_1H, did not "did_not_play".
  * Starter flag = the box score's starter flag for that game.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

YEARS = [2023, 2024, 2025, 2026]
DIR = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
NON_ACTION = {"Substitution", "End Period", "Start Period", "Full Timeout", "Official Timeout", "Short Timeout",
              "20 Second Timeout", "End Game", "Jumpball"}


def wilson(k, n, z=1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def game_presence(ev: pd.DataFrame, starters: dict[int, set]):
    """Return (presence dict {pid: [in1H, in2H]}, validity flags)."""
    oncourt = {t: set(s) for t, s in starters.items()}
    pres: dict[float, list] = {}
    ok = True
    per_seen_action: set[int] = set()
    sizes_bad = 0
    for row in ev.itertuples(index=False):
        per = int(row.period_number)
        tt = row.type_text
        if tt == "Substitution":
            t = row.team_id
            ein, eout = row.athlete_id_1, row.athlete_id_2
            if t not in oncourt:
                continue
            if eout in oncourt[t]:
                oncourt[t].discard(eout)
            else:
                sizes_bad += 1  # leaving player not known to be on court (lineup drift)
            oncourt[t].add(ein)
            if per in per_seen_action:  # entering after the period's first action: present now
                h = pres.setdefault(ein, [False, False])
                h[0 if per <= 2 else 1] = True
            continue
        if tt in NON_ACTION:
            continue
        if per not in per_seen_action:
            per_seen_action.add(per)
            for t, s in oncourt.items():
                if len(s) != 5:
                    sizes_bad += 1
                for pid in s:
                    h = pres.setdefault(pid, [False, False])
                    h[0 if per <= 2 else 1] = True
    return pres, sizes_bad


def build():
    out = []
    qa = {"games": 0, "games_bad_starters": 0, "games_lineup_drift": 0}
    for y in YEARS:
        box = pd.read_parquet(DIR / f"player_box_{y}.parquet")
        box = box[box.season_type.isin([2, 3, 5])].copy()
        pbp = pd.read_parquet(
            DIR / f"play_by_play_{y}.parquet",
            columns=["game_id", "season_type", "type_text", "period_number", "athlete_id_1", "athlete_id_2",
                     "team_id", "game_play_number"],
        )
        pbp = pbp[pbp.game_id.isin(box.game_id.unique())]
        pbp = pbp.sort_values(["game_id", "game_play_number"], kind="mergesort")
        boxg = {g: d for g, d in box.groupby("game_id")}
        for gid, ev in pbp.groupby("game_id", sort=False):
            b = boxg.get(gid)
            if b is None:
                continue
            qa["games"] += 1
            starters = {}
            for tid, d in b[b.starter == True].groupby("team_id"):  # noqa: E712
                starters[tid] = set(d.athlete_id.astype(float))
            if len(starters) != 2 or any(len(s) != 5 for s in starters.values()):
                qa["games_bad_starters"] += 1
                continue
            starters = {float(k): v for k, v in starters.items()}
            pres, bad = game_presence(ev, starters)
            if bad:
                qa["games_lineup_drift"] += 1
            bb = b[(b.did_not_play != True)].copy()  # noqa: E712
            bb["athlete_id_f"] = bb.athlete_id.astype(float)
            bb["in_1h"] = bb.athlete_id_f.map(lambda p: pres.get(p, [False, False])[0])
            bb["in_2h"] = bb.athlete_id_f.map(lambda p: pres.get(p, [False, False])[1])
            bb["lineup_drift_game"] = bool(bad)
            out.append(bb[["game_id", "season", "season_type", "game_date", "athlete_id", "athlete_display_name",
                           "team_id", "minutes", "points", "rebounds", "assists", "three_point_field_goals_made",
                           "starter", "ejected", "in_1h", "in_2h", "lineup_drift_game"]])
    pg = pd.concat(out, ignore_index=True)
    pg["game_date"] = pd.to_datetime(pg.game_date)
    return pg, qa


def add_trailing(pg: pd.DataFrame) -> pd.DataFrame:
    pg = pg.sort_values(["athlete_id", "game_date", "game_id"]).reset_index(drop=True)
    pg["pra"] = pg.points + pg.rebounds + pg.assists
    g = pg.groupby("athlete_id", sort=False)
    for col in ["minutes", "points", "rebounds", "assists", "three_point_field_goals_made", "pra"]:
        pg[f"mu_{col}"] = g[col].transform(lambda s: s.shift(1).rolling(15, min_periods=10).mean())
    return pg


FAMILIES = {"PTS": ("points", "mu_points"), "REB": ("rebounds", "mu_rebounds"), "AST": ("assists", "mu_assists"),
            "3PT": ("three_point_field_goals_made", "mu_three_point_field_goals_made"), "PRA": ("pra", "mu_pra")}
RATIOS = [0.6, 0.8, 1.0, 1.2, 1.5]


def half_round(x: float) -> float:
    return max(0.5, math.floor(x) + 0.5)


def role(row_min: float, starter: bool) -> str:
    if starter:
        return "starter"
    if row_min >= 20:
        return "bench_20plus"
    if row_min >= 12:
        return "bench_12_20"
    return "bench_under12"


def summarize(pg: pd.DataFrame):
    res: dict = {}
    base = pg[(pg.season_type == 2) & pg.in_1h].copy()
    base = base[base.mu_minutes.notna()].copy()
    base["exit"] = ~base.in_2h
    base["role"] = [role(m, bool(s)) for m, s in zip(base.mu_minutes, base.starter)]
    # Unconditional exit rate (any threshold) by starter flag and role, and by season
    def rate(df, name):
        n = len(df); k = int(df.exit.sum()); lo, hi = wilson(k, n)
        return {"n": n, "exits": k, "p": k / n if n else None, "lo95": lo, "hi95": hi, "group": name}
    res["exit_by_starter"] = [rate(base[base.starter == s], "starter" if s else "bench") for s in (True, False)]
    res["exit_by_role"] = [rate(base[base.role == r], r) for r in ["starter", "bench_20plus", "bench_12_20", "bench_under12"]]
    res["exit_by_season_starter"] = [
        {**rate(base[(base.season == y) & (base.starter == s)], f"{y}-{'starter' if s else 'bench'}"), "season": int(y)}
        for y in sorted(base.season.unique()) for s in (True, False)]
    res["exit_by_season_role"] = [
        {**rate(base[(base.season == y) & (base.role == r)], f"{y}-{r}"), "season": int(y), "role": r}
        for y in sorted(base.season.unique()) for r in ["starter", "bench_20plus", "bench_12_20", "bench_under12"]]
    # Threshold-region table: P(exit and stat < K) for K = half-rounded(ratio * trailing mean)
    thr = []
    for fam, (col, mu) in FAMILIES.items():
        d = base[base[mu].notna() & (base[mu] > 0.4)].copy()
        for r in RATIOS:
            K = d[mu].map(lambda m: half_round(r * m))
            hit = d.exit & (d[col] < K)
            for rl in ["starter", "bench_20plus", "bench_12_20", "bench_under12"]:
                m = d.role == rl
                n = int(m.sum()); k = int(hit[m].sum()); lo, hi = wilson(k, n)
                thr.append({"family": fam, "ratio": r, "role": rl, "n": n, "events": k,
                            "p": k / n if n else None, "lo95": lo, "hi95": hi})
    res["threshold_table"] = thr
    # Sensitivity: playoffs and play-in separately, ejected flag, lineup-drift games removed
    pf = pg[(pg.season_type != 2) & pg.in_1h].copy()
    pf = pf[pf.mu_minutes.notna()]
    pf["exit"] = ~pf.in_2h
    res["playoff_playin_exit_by_starter"] = [
        {"starter": bool(s), **{k: v for k, v in rate(pf[pf.starter == s], "").items() if k != "group"}} for s in (True, False)]
    clean = base[~base.lineup_drift_game]
    res["exit_by_starter_no_drift_games"] = [rate(clean[clean.starter == s], "starter" if s else "bench") for s in (True, False)]
    res["exit_ejected_share"] = {"exits": int(base.exit.sum()), "ejected_among_exits": int(base[base.exit].ejected.fillna(False).astype(bool).sum())}
    # Box-minutes coverage check: players with minutes>0 but presence missing in both halves
    allp = pg[(pg.season_type == 2) & (pg.minutes > 0)]
    res["coverage"] = {"player_games_min_gt0": int(len(allp)),
                       "no_presence_detected": int((~allp.in_1h & ~allp.in_2h).sum()),
                       "share_no_presence": float((~allp.in_1h & ~allp.in_2h).mean())}
    # Plausibility check: exit players' box minutes (should be small / consistent with 1H-only play)
    ex = base[base.exit]
    res["exit_minutes_quantiles"] = {q: float(ex.minutes.quantile(q)) for q in (0.1, 0.5, 0.9, 0.99)}
    res["population"] = {"regular_season_in1h_with_history": int(len(base)),
                         "starters": int(base.starter.sum()), "bench": int((~base.starter).sum()),
                         "seasons": sorted(int(x) for x in base.season.unique()),
                         "games": int(base.game_id.nunique())}
    return res


if __name__ == "__main__":
    pg, qa = build()
    pg = add_trailing(pg)
    pg.to_parquet(DIR / "player_game.parquet")
    res = summarize(pg)
    res["qa"] = qa
    (DIR / "results.json").write_text(json.dumps(res, indent=1, default=float))
    print(json.dumps({"qa": qa, "population": res["population"], "coverage": res["coverage"],
                      "exit_by_starter": res["exit_by_starter"], "exit_by_role": res["exit_by_role"]}, indent=1, default=float))
