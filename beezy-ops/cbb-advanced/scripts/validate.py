#!/usr/bin/env python3
"""Validation for the CBB advanced layer (BNK-21).

(a) Join coverage: per season, Torvik's D1 team list (the canonical D1
    universe, 347-365 teams) matched into the banked tables via the beezy
    matcher; ESPN-side team counts; games-master cross-check for 2022+.
(b) Internal consistency: game-level factors recomputed here from ESPN box
    scores vs MOD-06's team_game_logs (whose possessions are PBP-counted)
    on matched team-games 2022-2026; league-level shot-profile plausibility;
    raw efficiency / tempo correlation with Torvik's adjusted numbers.
(c) Spot checks: Alabama 2024-25 (fast, rim+three profile), Houston 2024-25
    (slow, defensive, offensive-rebounding), UConn 2023-24 (elite eFG),
    and the highest-turnover D1 team-season of 2024-25.

Writes tables/validation.json and prints a summary.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
BEEZY = ROOT.parent
TABLES = ROOT / "tables"
sys.path.insert(0, str(BEEZY / "cbb-odds-backfill" / "team_match"))
from cbb_team_match import match_teams  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_layer import read_torvik, TORVIK_OVERRIDES  # noqa: E402

out = {}

season = pd.read_parquet(TABLES / "team_season_factors.parquet")
games = pd.read_parquet(TABLES / "team_game_factors.parquet")
style = pd.read_parquet(TABLES / "team_season_style.parquet")
out["row_counts"] = {"team_game_factors": int(len(games)),
                     "team_season_factors": int(len(season)),
                     "team_season_style": int(len(style))}

# ---------- (a) coverage ----------
cov = {}
for year, sdf in season.groupby("season"):
    tv = read_torvik(year)
    name2id = {}
    for _, r in sdf.iterrows():
        name2id.setdefault(str(r.team_name), r.team_id)
        name2id.setdefault(str(r.team_display_name), r.team_id)
    res = match_teams(list(tv.team), list(name2id))
    in_style = set(style.loc[style.season == year, "team_id"])
    matched_ids = {name2id[ref] for ref in res["mapping"].values()}
    unmatched = list(res["unmatched"])
    for tname in list(unmatched):
        if tname in TORVIK_OVERRIDES and TORVIK_OVERRIDES[tname] in set(sdf.team_id):
            matched_ids.add(TORVIK_OVERRIDES[tname])
            unmatched.remove(tname)
    n_matched = int(res["assisted_matched"]) + (
        int(res["n_source"]) - int(res["assisted_matched"]) - len(unmatched))
    cov[str(year)] = {
        "torvik_d1_teams": int(len(tv)),
        "matched_into_factors": n_matched,
        "match_pct": round(100 * n_matched / len(tv), 2),
        "unmatched_torvik": unmatched,
        "espn_teams_in_factors": int(sdf.team_id.nunique()),
        "matched_ids_also_in_style": int(len(matched_ids & in_style)),
        "torvik_cols_present_pct": round(
            100 * sdf.torvik_team.notna().mean(), 2),
    }
gm = pd.read_parquet(BEEZY / "cbb" / "data" / "games.parquet")
for year in range(2022, 2028):
    ids = set(gm.loc[gm.season == year, "home_id"]) | set(
        gm.loc[gm.season == year, "away_id"])
    banked = set(season.loc[season.season == year, "team_id"])
    cov[str(year)]["games_master_teams"] = int(len(ids))
    cov[str(year)]["games_master_teams_in_factors_pct"] = round(
        100 * len(ids & banked) / len(ids), 2) if ids else None
out["coverage"] = cov

# ---------- (b) consistency vs MOD-06 team_game_logs ----------
tgl = pd.read_parquet(BEEZY / "cbb" / "data" / "team_game_logs.parquet")
m = games.merge(tgl, on=["game_id", "team_id"], suffixes=("_adv", "_mod06"))
cons = {"matched_team_games": int(len(m))}
for col in ["efg", "ftr", "orb_pct"]:
    cons[f"{col}_mae"] = float((m[col + "_adv"] - m[col + "_mod06"]).abs().mean())
cons["poss_formula_mae"] = float(
    (m["poss_adv"] - m["poss_formula"]).abs().mean())
cons["tov_pct_mae"] = float((m["tov_pct_adv"] - m["tov_pct_mod06"]).abs().mean())
cons["note"] = ("efg/ftr/orb_pct do not use possessions and should match "
                "to rounding; tov_pct differs only through the possession "
                "basis (MOD-06 poss is PBP-counted where available, this "
                "layer is the box formula everywhere).")
out["consistency_vs_mod06"] = cons

lg = season[season.games >= 30].groupby("season").agg(
    rim_fg=("rim_fg_pct", "mean"), mid_fg=("mid_fg_pct", "mean"),
    def_rim_fg=("def_rim_fg_pct", "mean")).round(4)
out["league_shot_profile_means"] = lg.to_dict("index")
s25 = season[(season.season == 2025) & (season.games >= 30)]
out["tempo_corr_2025"] = float(
    s25[["poss_per_40", "adjt"]].corr().iloc[0, 1])
out["efficiency_corr_2025"] = float(
    s25[["ortg_raw", "adjoe"]].corr().iloc[0, 1])

# ---------- (c) spot checks ----------
def pick(df, name, year):
    r = df[(df.team_name == name) & (df.season == year)]
    if r.empty:
        return {"missing": name}
    r = r.iloc[0]
    keys = ["team_name", "season_label", "games", "poss_per_game", "efg",
            "tov_pct", "orb_pct", "ftr", "three_pt_rate", "rim_share_pbp",
            "rim_fg_pct", "mid_fg_pct", "def_efg", "def_orb_pct", "adjt",
            "adjoe", "adjde"]
    return {k: (float(r[k]) if isinstance(r[k], (int, float, np.floating))
                and k not in ("games",) else r[k]) for k in keys}

spots = {
    "alabama_2025": pick(season, "Alabama", 2025),
    "houston_2025": pick(season, "Houston", 2025),
    "uconn_2024": pick(season, "UConn", 2024),
}
d1_25 = season[(season.season == 2025) & season.torvik_team.notna()
               & (season.games >= 30)]
top_tov = d1_25.loc[d1_25.tov_pct.idxmax()]
spots["highest_tov_d1_2025"] = pick(season, top_tov.team_name, 2025)
out["spot_checks"] = spots

(TABLES / "validation.json").write_text(json.dumps(out, indent=1, default=str))
print(json.dumps(out, indent=1, default=str)[:4000])
