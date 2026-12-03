"""Cross-check the two ESPN-sourced CBB player-log banks (BNK-21).

Source A (shipped with the extraction): sportsdataverse player game logs
at ~/workspace/beezy/cbb/data/player_game_logs.parquet (hoopR pipeline,
banked Nov 29, 2026 for MOD-06).
Source B (cross-check): WalrusQuant/sportsleader-data (MIT, ESPN-sourced)
banked by RES-36 at ~/workspace/beezy/dataset-hunt/sportsleader/.

Both key on ESPN game_id + athlete_id. Compares coverage and stat
agreement (points, rebounds, assists, made threes) over the overlapping
full seasons (ending years 2022..2026), plus team point totals vs the
games master's final scores, plus a direct ESPN API sample validation
of 3 games for both sources. Memory-lean: column-projected reads,
per-season processing (an earlier full-frame version was OOM-killed
alongside the concurrent extraction).

Writes crosscheck_outcomes.json next to this script.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import requests

HERE = Path(__file__).resolve().parent
BEEZY = Path("/home/hatch/workspace/beezy")
OUT: dict = {}
SEASONS = [2022, 2023, 2024, 2025, 2026]  # ending years, full seasons

# ---------------------------------------------------------------- finals (vectorized)
games = pd.read_parquet(BEEZY / "cbb/data/games.parquet",
                        columns=["game_id", "season", "game_date", "home_id", "away_id",
                                 "home_abbrev", "away_abbrev", "home_score", "away_score",
                                 "completed"])
fin = games[games["completed"]].copy()
finals = pd.concat([
    fin[["game_id", "home_id", "home_score"]].rename(columns={"home_id": "team_id", "home_score": "final"}),
    fin[["game_id", "away_id", "away_score"]].rename(columns={"away_id": "team_id", "away_score": "final"}),
], ignore_index=True)
finals_map = {(g, t): f for g, t, f in zip(finals["game_id"], finals["team_id"], finals["final"])}

# ---------------------------------------------------------------- per-season compare
sdv_all = pd.read_parquet(
    BEEZY / "cbb/data/player_game_logs.parquet",
    columns=["game_id", "season", "athlete_id", "team_id", "minutes", "points",
             "orb", "drb", "ast", "fg3m", "did_not_play"])
sdv_all["reb"] = (sdv_all["orb"] + sdv_all["drb"]).astype("float32")
sdv_all = sdv_all.drop(columns=["orb", "drb"]).rename(columns={"points": "pts", "fg3m": "tpm"})

agg = {"sdv_rows": 0, "wq_rows": 0, "sdv_games": set(), "wq_games": set(),
       "sdv_ath": set(), "wq_ath": set(), "matched": 0, "both_played": 0,
       "min_exact": [0, 0]}
stat_agg = {s: {"n": 0, "exact": 0, "absdiff": 0.0, "max": 0.0} for s in ["pts", "reb", "ast", "tpm"]}
tot_agg = {"sdv": [0, 0, 0.0], "wq": [0, 0, 0.0]}  # n, exact, absdiff sum

for y in SEASONS:
    s = sdv_all[sdv_all["season"] == y][
        ["game_id", "athlete_id", "team_id", "minutes", "pts", "reb", "ast", "tpm", "did_not_play"]]
    w = pd.read_parquet(
        BEEZY / f"dataset-hunt/sportsleader/cbb_player_game_logs_{y}.parquet",
        columns=["game_id", "player_id", "team_id", "minutes", "points", "rebounds",
                 "assists", "fg3_made", "did_not_play"]).rename(
        columns={"player_id": "athlete_id", "points": "pts", "rebounds": "reb",
                 "assists": "ast", "fg3_made": "tpm"})
    agg["sdv_rows"] += len(s); agg["wq_rows"] += len(w)
    agg["sdv_games"] |= set(s["game_id"]); agg["wq_games"] |= set(w["game_id"])
    agg["sdv_ath"] |= set(s["athlete_id"]); agg["wq_ath"] |= set(w["athlete_id"])

    m = s.merge(w, on=["game_id", "athlete_id"], suffixes=("_sdv", "_wq"), how="inner")
    agg["matched"] += len(m)
    bp = m[(~m["did_not_play_sdv"]) & (~m["did_not_play_wq"])]
    agg["both_played"] += len(bp)
    for stat in stat_agg:
        a, b = bp[f"{stat}_sdv"], bp[f"{stat}_wq"]
        ok = a.notna() & b.notna()
        d = (a[ok] - b[ok]).abs()
        stat_agg[stat]["n"] += int(ok.sum())
        stat_agg[stat]["exact"] += int((d == 0).sum())
        stat_agg[stat]["absdiff"] += float(d.sum())
        stat_agg[stat]["max"] = max(stat_agg[stat]["max"], float(d.max()) if len(d) else 0.0)
    a, b = bp["minutes_sdv"], bp["minutes_wq"]
    ok = a.notna() & b.notna()
    agg["min_exact"][0] += int((a[ok] == b[ok]).sum()); agg["min_exact"][1] += int(ok.sum())

    for name, df in [("sdv", s), ("wq", w)]:
        played = df[~df["did_not_play"]]
        tot = played.groupby(["game_id", "team_id"])["pts"].sum().reset_index()
        tot["final"] = [finals_map.get((g, t)) for g, t in zip(tot["game_id"], tot["team_id"])]
        tot = tot.dropna(subset=["final"])
        d = (tot["pts"] - tot["final"]).abs()
        tot_agg[name][0] += len(tot)
        tot_agg[name][1] += int((d == 0).sum())
        tot_agg[name][2] += float(d.sum())
    del s, w, m, bp
    print(f"season {y} done")

OUT["sdv"] = {"rows": agg["sdv_rows"], "games": len(agg["sdv_games"]), "athletes": len(agg["sdv_ath"])}
OUT["walrusquant"] = {"rows": agg["wq_rows"], "games": len(agg["wq_games"]), "athletes": len(agg["wq_ath"])}
OUT["games_in_both"] = len(agg["sdv_games"] & agg["wq_games"])
OUT["games_sdv_only"] = len(agg["sdv_games"] - agg["wq_games"])
OUT["games_wq_only"] = len(agg["wq_games"] - agg["sdv_games"])
OUT["matched_player_games"] = agg["matched"]
OUT["matched_both_played"] = agg["both_played"]
OUT["agreement_both_played"] = {
    s: {"n": v["n"], "exact_rate": v["exact"] / v["n"] if v["n"] else None,
        "mean_abs_diff": v["absdiff"] / v["n"] if v["n"] else None,
        "max_abs_diff": v["max"]}
    for s, v in stat_agg.items()}
OUT["minutes_exact_rate"] = agg["min_exact"][0] / agg["min_exact"][1] if agg["min_exact"][1] else None
for name in ["sdv", "wq"]:
    n, ex, ad = tot_agg[name]
    OUT[f"{name}_team_totals_vs_finals"] = {
        "team_games_checked": n, "exact_rate": ex / n if n else None,
        "mean_abs_diff": ad / n if n else None}
print(json.dumps({k: OUT[k] for k in ["sdv", "walrusquant", "games_in_both", "games_sdv_only",
                                      "games_wq_only", "agreement_both_played"]}, indent=1))

# ---------------------------------------------------------------- direct ESPN sample
UA = {"User-Agent": "BeezyResearch/1.0"}  # plain named UA, no '@' (ESPN rule)
sample_ids = []
gm = games[games["completed"]]
for want_date, want_abbrev in [("2024-03-21", "MSST"), ("2023-03-17", "DUKE"), ("2026-03-19", "KU")]:
    cand = gm[(gm["game_date"] == want_date) &
              ((gm["home_abbrev"] == want_abbrev) | (gm["away_abbrev"] == want_abbrev))]
    if len(cand):
        sample_ids.append(int(cand.iloc[0]["game_id"]))
OUT["espn_sample_games"] = sample_ids

wq_sample_frames = []
for y in [2023, 2024, 2026]:
    wq_sample_frames.append(pd.read_parquet(
        BEEZY / f"dataset-hunt/sportsleader/cbb_player_game_logs_{y}.parquet",
        columns=["game_id", "player_id", "points", "rebounds", "assists", "fg3_made", "did_not_play"]
    ).rename(columns={"player_id": "athlete_id", "points": "pts", "rebounds": "reb",
                      "assists": "ast", "fg3_made": "tpm"}))
wq_sample = pd.concat(wq_sample_frames, ignore_index=True)
sdv_sample = sdv_all[["game_id", "athlete_id", "pts", "reb", "ast", "tpm", "did_not_play"]]

espn_rows = []
for gid in sample_ids:
    url = f"https://site.api.espn.com/apis/site/v2/sports/basketball/mens-college-basketball/summary?event={gid}"
    r = requests.get(url, headers=UA, timeout=60)
    if r.status_code != 200:
        espn_rows.append({"game_id": gid, "http": r.status_code})
        continue
    body = r.json()
    players = {}
    for team in body.get("boxscore", {}).get("players", []):
        for stat_block in team.get("statistics", []):
            labels = stat_block.get("labels", [])
            for ath in stat_block.get("athletes", []):
                stats = dict(zip(labels, ath.get("stats", [])))
                def num(k):
                    try:
                        return float(stats.get(k) or 0)
                    except Exception:
                        return np.nan
                fg3 = str(stats.get("3PT") or "0-0").split("-")[0]
                players[int(ath["athlete"]["id"])] = {
                    "pts": num("PTS"), "reb": num("REB"), "ast": num("AST"),
                    "tpm": float(fg3) if fg3.isdigit() else np.nan}
    rec = {"game_id": gid, "http": 200, "espn_players": len(players)}
    for name, src in [("sdv", sdv_sample), ("wq", wq_sample)]:
        sub = src[(src["game_id"] == gid) & (~src["did_not_play"])]
        n = exact_all = 0
        diffs = []
        for row in sub.itertuples():
            e = players.get(int(row.athlete_id))
            if e is None:
                continue
            n += 1
            d = max(abs(row.pts - e["pts"]), abs(row.reb - e["reb"]),
                    abs(row.ast - e["ast"]), abs(row.tpm - e["tpm"]))
            diffs.append(d)
            exact_all += int(d == 0)
        rec[f"{name}_players_compared"] = n
        rec[f"{name}_exact_all_four"] = exact_all
        rec[f"{name}_max_stat_diff"] = float(np.max(diffs)) if diffs else None
    espn_rows.append(rec)
    print("espn sample:", rec)
OUT["espn_direct_sample"] = espn_rows

(HERE / "crosscheck_outcomes.json").write_text(json.dumps(OUT, indent=1, default=str))
print("->", HERE / "crosscheck_outcomes.json")
