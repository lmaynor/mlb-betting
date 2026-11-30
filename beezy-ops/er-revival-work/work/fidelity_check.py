"""Fidelity checks for the sports-leader export's MLB pitching game logs.

A. Internal consistency (export vs itself): per team-game, the sum of
   pitcher runs_allowed must equal the opponent's score in the export's
   games file, and sum(earned_runs) must be <= that score.
B. Independent counting stats (export vs our banked Statcast master):
   Statcast is MLB's own tracking feed, NOT ESPN — a genuinely different
   upstream. The screen's own Statcast derivation (pitching outs, hits
   allowed, walks, strikeouts per pitcher-game) is recomputed exactly as
   scripts/discovery_screen.py's actuals_mlb does it, bridged MLBAM ->
   name_key through the repo player map, and compared field-by-field
   against the export on (date, name_key, team). earned_runs itself has
   no Statcast counterpart — that is the gap being filled — but if the
   export's rows are correctly identified and its counting stats match
   an independent feed, the ER column rides in the same verified rows.
C. Date convention: the join in B is keyed on the export's game_date vs
   the Statcast game_date; the match rate measures date alignment.
"""
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.expanduser("~/workspace/mlb-betting-fixes/scripts"))
import discovery_screen as DS  # noqa: E402

WORK = os.path.expanduser("~/workspace/beezy/er-revival-work")
OUT = os.path.join(WORK, "outputs")
res = {}

logs = pd.read_parquet(os.path.join(WORK, "work", "pitching_logs_all.parquet"))
games = pd.concat([pd.read_parquet(os.path.join(WORK, "data", "mlb", "games", f"{y}.parquet"))
                   for y in range(2021, 2027)], ignore_index=True)

# ---- A. internal consistency -------------------------------------------
score = {}
for r in games.itertuples(index=False):
    score[(r.game_id, r.home_team_abbr)] = r.away_score
    score[(r.game_id, r.away_team_abbr)] = r.home_score
tg = logs.groupby(["game_id", "team_abbr"]).agg(
    ra=("runs_allowed", "sum"), er=("earned_runs", "sum"),
    n_pitchers=("player_id", "nunique")).reset_index()
tg["opp_score"] = [score.get((g, t)) for g, t in zip(tg.game_id, tg.team_abbr)]
tg = tg[tg.opp_score.notna()]
res["A_team_games_checked"] = int(len(tg))
res["A_ra_sum_exact"] = int((tg.ra == tg.opp_score).sum())
res["A_ra_sum_exact_rate"] = float((tg.ra == tg.opp_score).mean())
res["A_er_sum_le_score_rate"] = float((tg.er <= tg.opp_score).mean())
res["A_ra_abs_diff_total"] = int((tg.ra - tg.opp_score).abs().sum())
bad = tg[tg.ra != tg.opp_score]
res["A_ra_mismatch_examples"] = bad.head(5).to_dict("records")

# ---- B. Statcast cross-check -------------------------------------------
sc = pd.read_parquet(
    os.path.expanduser("~/workspace/beezy/p8-screen-cache/masters/statcast_master.parquet"),
    columns=["pitcher", "game_pk", "game_date", "home_team", "away_team",
             "inning_topbot", "events"])
sc = sc[sc["events"].notna() & (sc["events"] != "")].copy()
sc["bat_team"] = np.where(sc["inning_topbot"] == "Bot", sc["home_team"], sc["away_team"])
sc["pit_team"] = np.where(sc["inning_topbot"] == "Bot", sc["away_team"], sc["home_team"])
sc["is_hit"] = sc["events"].isin(["single", "double", "triple", "home_run"]).astype(int)
sc["is_k"] = sc["events"].isin(["strikeout", "strikeout_double_play"]).astype(int)
sc["is_bb"] = (sc["events"] == "walk").astype(int)
sc["outs"] = sc["events"].map({
    "field_out": 1, "force_out": 1, "fielders_choice_out": 1, "sac_fly": 1,
    "sac_bunt": 1, "strikeout": 1, "strikeout_double_play": 2, "double_play": 2,
    "triple_play": 3}).fillna(0).astype(int)
pit = sc.groupby(["game_date", "game_pk", "pitcher", "pit_team"], as_index=False).agg(
    sc_outs=("outs", "sum"), sc_hits=("is_hit", "sum"), sc_walks=("is_bb", "sum"),
    sc_ks=("is_k", "sum"))
bridge = DS._mlb_bridge()
pit["name_key"] = pit["pitcher"].map(bridge)
pit = pit[pit["name_key"].notna()].copy()
pit["date"] = pit["game_date"].astype(str)
# Statcast dialect -> ESPN dialect for the team check
pit["team_espn"] = pit["pit_team"].replace({"AZ": "ARI"})

ex = logs.copy()
ex["date"] = ex["game_date"].astype(str)
ex["name_key"] = ex["player_name"].map(DS.norm_name)
m = ex.merge(pit, left_on=["date", "name_key", "team_abbr"],
             right_on=["date", "name_key", "team_espn"], how="inner")
res["B_matched_pitcher_games"] = int(len(m))
res["B_export_rows_2024_2026"] = int((ex.season >= 2024).sum())
for a, b in [("outs", "sc_outs"), ("hits_allowed", "sc_hits"),
             ("walks", "sc_walks"), ("strikeouts", "sc_ks")]:
    agree = (m[a] == m[b]).mean()
    res[f"B_{a}_exact_rate"] = float(agree)
    res[f"B_{a}_abs_diff_total"] = int((m[a] - m[b]).abs().sum())
res["B_all_four_exact_rate"] = float(
    ((m.outs == m.sc_outs) & (m.hits_allowed == m.sc_hits)
     & (m.walks == m.sc_walks) & (m.strikeouts == m.sc_ks)).mean())
dis = m[(m.outs != m.sc_outs)].head(8)
res["B_outs_mismatch_examples"] = dis[["date", "player_name", "team_abbr", "outs", "sc_outs",
                                       "hits_allowed", "sc_hits"]].to_dict("records")
m.to_parquet(os.path.join(OUT, "fidelity_statcast_join.parquet"))

with open(os.path.join(OUT, "fidelity_result.json"), "w") as fh:
    json.dump(res, fh, indent=1, default=str)
print(json.dumps(res, indent=1, default=str))
