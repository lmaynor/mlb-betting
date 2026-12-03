#!/usr/bin/env python3
"""Signal vs Noise, NHL edition (RES-31).

Season-over-season design: 2024-25 stats vs 2025-26 targets, regular season only.
PREDICTS = Pearson corr(stat in 2024-25, declared target in 2025-26).
REPEATS  = Pearson corr(stat in 2024-25, same stat in 2025-26).

Sources (beezy banks only):
  - res07-work/data/nhlroot/NHL/skater_boxscores_master.csv
  - res07-work/data/nhlroot/NHL/goalie_boxscores_master.csv
  - res07-work/data/nhlroot/NHL/team_boxscores_master.csv
  - res07-work/data/nhlroot/NHL/shots/shots_{2024,2025}.csv  (PBP shot bank)

No xG-derived field is used anywhere (raw distance only for close range),
so the tip-in era relabeling rule does not apply to any stat here.
"""
import json
import numpy as np
import pandas as pd

ROOT = "/home/hatch/workspace/beezy"
NHL = f"{ROOT}/res07-work/data/nhlroot/NHL"
OUT = f"{ROOT}/signal-vs-noise-nhl"
S24, S25 = 2024, 2025  # season_year = start year: 2024 = 2024-25, 2025 = 2025-26

SKATER_MIN_GP = 40
GOALIE_MIN_STARTS = 25
SHOOTING_MIN_SOG = 50
FO_GATE_ACTIVE_GAMES = 20   # adapted gate, see report: no faceoff-attempts column exists in any bank
SPLIT_MIN_HOME_ROAD_GP = 10

# ---------------------------------------------------------------- skaters (box)
sk = pd.read_csv(
    f"{NHL}/skater_boxscores_master.csv",
    usecols=["game_id", "season_year", "game_type", "date", "is_home", "player_id",
             "name", "position", "toi_sec", "played", "goals", "assists", "points",
             "plus_minus", "hits", "sog", "faceoff_pct", "power_play_points"],
)
sk = sk[(sk.game_type == 2) & (sk.season_year.isin([S24, S25])) & (sk.played == True)].copy()
sk["date"] = pd.to_datetime(sk["date"])

# points per game in the player's last 5 games of EACH season (recency row;
# repeats needs the same stat in 2025-26, so it is computed for both seasons)
sk = sk.sort_values(["player_id", "season_year", "date", "game_id"])
last5 = (
    sk.groupby(["player_id", "season_year"]).tail(5)
    .groupby(["player_id", "season_year"])["points"].mean().rename("pts_last5_pg")
    .reset_index()
)

def skater_agg(df):
    g = df.groupby(["player_id", "season_year"])
    a = g.agg(
        name=("name", "first"), position=("position", "first"),
        gp=("game_id", "count"),
        goals=("goals", "sum"), assists=("assists", "sum"), points=("points", "sum"),
        sog=("sog", "sum"), hits=("hits", "sum"), plus_minus=("plus_minus", "sum"),
        toi_min=("toi_sec", lambda s: s.sum() / 60.0),
        pp_points=("power_play_points", "sum"),
        # faceoff_pct is 0.0 (not NaN) in games with no faceoffs taken, and no bank
        # carries a faceoff-attempts column. Active game = pct > 0 (at least one draw
        # won, which proves at least one taken). Season pct = mean over active games.
        fo_active_games=("faceoff_pct", lambda s: int((s > 0).sum())),
        fo_pct=("faceoff_pct", lambda s: s[s > 0].mean() if (s > 0).any() else np.nan),
        home_gp=("is_home", "sum"),
    ).reset_index()
    a["road_gp"] = a["gp"] - a["home_gp"]
    # home / road points per game
    hr = df.groupby(["player_id", "season_year", "is_home"])["points"].mean().unstack()
    a = a.merge(hr.rename(columns={True: "pts_home_pg", False: "pts_road_pg"}),
                on=["player_id", "season_year"], how="left")
    a["pts_pg"] = a["points"] / a["gp"]
    a["goals_pg"] = a["goals"] / a["gp"]
    a["sog_pg"] = a["sog"] / a["gp"]
    a["toi_pg"] = a["toi_min"] / a["gp"]
    a["ppp_pg"] = a["pp_points"] / a["gp"]
    a["hits_pg"] = a["hits"] / a["gp"]
    a["pm_pg"] = a["plus_minus"] / a["gp"]
    a["shoot_pct"] = np.where(a["sog"] > 0, a["goals"] / a["sog"], np.nan)
    a["home_road_split"] = np.where(
        (a["home_gp"] >= SPLIT_MIN_HOME_ROAD_GP) & (a["road_gp"] >= SPLIT_MIN_HOME_ROAD_GP),
        a["pts_home_pg"] - a["pts_road_pg"], np.nan)
    return a

sk_agg = skater_agg(sk)
sk_agg = sk_agg.merge(last5, on=["player_id", "season_year"], how="left")

# ---------------------------------------------------------------- shots (PBP bank)
def load_shots(yr):
    d = pd.read_csv(
        f"{NHL}/shots/shots_{yr}.csv",
        usecols=["game_id", "event", "shooter_id", "dist_ft"],
    )
    # game_id encodes game type in digits 5-6: 02 = regular season
    d = d[((d.game_id // 10000) % 100) == 2]
    d["is_sog"] = d.event.isin(["goal", "sog"])
    d["close"] = d.dist_ft <= 20.0
    g = d.groupby("shooter_id").agg(
        attempts=("event", "count"), sog_bank=("is_sog", "sum"),
        close_shots=("close", "sum")).reset_index()
    g["season_year"] = yr
    return g.rename(columns={"shooter_id": "player_id"})

shots = pd.concat([load_shots(S24), load_shots(S25)], ignore_index=True)
sk_agg = sk_agg.merge(shots, on=["player_id", "season_year"], how="left")
sk_agg["attempts_pg"] = sk_agg["attempts"] / sk_agg["gp"]
sk_agg["close_pg"] = sk_agg["close_shots"] / sk_agg["gp"]

# sanity: shot-bank SOG vs box SOG per player-season
both = sk_agg.dropna(subset=["sog_bank"])
sog_agree = np.corrcoef(both["sog"], both["sog_bank"])[0, 1]
sog_mae = float((both["sog"] - both["sog_bank"]).abs().mean())

# ---------------------------------------------------------------- goalies
gb = pd.read_csv(
    f"{NHL}/goalie_boxscores_master.csv",
    usecols=["game_id", "season_year", "game_type", "player_id", "name", "played",
             "starter", "shots_against", "saves", "goals_against"],
)
gb = gb[(gb.game_type == 2) & (gb.season_year.isin([S24, S25])) & (gb.played == True)].copy()
gb["starter"] = gb["starter"] == True
gst = gb[gb.starter].copy()  # rate stats computed over started games only

def goalie_agg(df):
    g = df.groupby(["player_id", "season_year"])
    a = g.agg(name=("name", "first"), starts=("game_id", "count"),
              saves=("saves", "sum"), shots_against=("shots_against", "sum"),
              goals_against=("goals_against", "sum")).reset_index()
    a["saves_per_start"] = a["saves"] / a["starts"]
    a["ga_per_start"] = a["goals_against"] / a["starts"]
    a["save_pct"] = a["saves"] / a["shots_against"]
    return a

go_agg = goalie_agg(gst)

# ---------------------------------------------------------------- teams
tb = pd.read_csv(
    f"{NHL}/team_boxscores_master.csv",
    usecols=["game_id", "season_year", "game_type", "team_id", "team_abbr",
             "goals", "goals_against", "shots_against"],
)
tb = tb[(tb.game_type == 2) & (tb.season_year.isin([S24, S25]))].copy()

def team_agg(df):
    g = df.groupby(["team_id", "season_year"])
    a = g.agg(team_abbr=("team_abbr", "first"), gp=("game_id", "count"),
              goals=("goals", "sum"), goals_against=("goals_against", "sum"),
              shots_against=("shots_against", "sum")).reset_index()
    a["shots_allowed_pg"] = a["shots_against"] / a["gp"]
    a["goal_diff_pg"] = (a["goals"] - a["goals_against"]) / a["gp"]
    return a

tm_agg = team_agg(tb)

# ---------------------------------------------------------------- correlation engine
def pair_frame(agg, idcol, stat, target, gate=None):
    """gate: function(row24, row25) -> bool, applied on top of qualification."""
    a24 = agg[agg.season_year == S24].set_index(idcol)
    a25 = agg[agg.season_year == S25].set_index(idcol)
    ids = a24.index.intersection(a25.index)
    rows = []
    for i in ids:
        r24, r25 = a24.loc[i], a25.loc[i]
        if gate is not None and not gate(r24, r25):
            continue
        x, y, z = r24[stat], r25[target], r25[stat]
        if pd.notna(x) and pd.notna(y) and pd.notna(z):
            rows.append((x, y, z))
    if len(rows) < 3:
        return {"predicts": None, "repeats": None, "n": len(rows), "target": target}
    arr = np.array(rows, dtype=float)
    return {
        "predicts": float(np.corrcoef(arr[:, 0], arr[:, 1])[0, 1]),
        "repeats": float(np.corrcoef(arr[:, 0], arr[:, 2])[0, 1]),
        "n": int(len(rows)),
        "target": target,
    }

results = {"skaters": {}, "goalies": {}, "teams": {}}

# skaters: qualification 40+ GP both seasons
sk_q = sk_agg.copy()
sk_base_gate = lambda r24, r25: r24["gp"] >= SKATER_MIN_GP and r25["gp"] >= SKATER_MIN_GP
sk_paired = sk_q  # gate applied inside pair_frame via base gate composition

def sk_gate(extra=None):
    def g(r24, r25):
        if not sk_base_gate(r24, r25):
            return False
        return True if extra is None else extra(r24, r25)
    return g

results["skaters"]["attempts_pg"] = pair_frame(sk_paired, "player_id", "attempts_pg", "sog_pg", sk_gate())
results["skaters"]["sog_pg"] = pair_frame(sk_paired, "player_id", "sog_pg", "goals_pg", sk_gate())
results["skaters"]["close_pg"] = pair_frame(sk_paired, "player_id", "close_pg", "goals_pg", sk_gate())
results["skaters"]["shoot_pct"] = pair_frame(
    sk_paired, "player_id", "shoot_pct", "goals_pg",
    sk_gate(lambda a, b: a["sog"] >= SHOOTING_MIN_SOG and b["sog"] >= SHOOTING_MIN_SOG))
results["skaters"]["toi_pg"] = pair_frame(sk_paired, "player_id", "toi_pg", "pts_pg", sk_gate())
results["skaters"]["ppp_pg"] = pair_frame(sk_paired, "player_id", "ppp_pg", "pts_pg", sk_gate())
results["skaters"]["pts_pg"] = pair_frame(sk_paired, "player_id", "pts_pg", "pts_pg", sk_gate())
results["skaters"]["hits_pg"] = pair_frame(sk_paired, "player_id", "hits_pg", "pts_pg", sk_gate())
results["skaters"]["fo_pct"] = pair_frame(
    sk_paired, "player_id", "fo_pct", "pts_pg",
    sk_gate(lambda a, b: a["fo_active_games"] >= FO_GATE_ACTIVE_GAMES and b["fo_active_games"] >= FO_GATE_ACTIVE_GAMES))
results["skaters"]["pm_pg"] = pair_frame(sk_paired, "player_id", "pm_pg", "pts_pg", sk_gate())
results["skaters"]["home_road_split"] = pair_frame(sk_paired, "player_id", "home_road_split", "pts_pg", sk_gate())
results["skaters"]["pts_last5_pg"] = pair_frame(sk_paired, "player_id", "pts_last5_pg", "pts_pg", sk_gate())

n_skater_qualified = int(((sk_agg[sk_agg.season_year == S24].set_index("player_id")["gp"] >= SKATER_MIN_GP)
                          & (sk_agg[sk_agg.season_year == S25].set_index("player_id")["gp"] >= SKATER_MIN_GP)).sum())

# goalies: qualification 25+ starts both seasons
go_gate = lambda a, b: a["starts"] >= GOALIE_MIN_STARTS and b["starts"] >= GOALIE_MIN_STARTS
results["goalies"]["saves_per_start"] = pair_frame(go_agg, "player_id", "saves_per_start", "saves_per_start", go_gate)
results["goalies"]["save_pct"] = pair_frame(go_agg, "player_id", "save_pct", "ga_per_start", go_gate)
results["goalies"]["ga_per_start"] = pair_frame(go_agg, "player_id", "ga_per_start", "ga_per_start", go_gate)
g24 = go_agg[go_agg.season_year == S24].set_index("player_id")
g25 = go_agg[go_agg.season_year == S25].set_index("player_id")
n_goalie_qualified = int(((g24["starts"] >= GOALIE_MIN_STARTS) & (g25["starts"] >= GOALIE_MIN_STARTS)).sum())

# teams: paired by abbreviation (stable across both seasons for all 32 franchises;
# Utah carried team_id 59 in 2024-25 and 68 in 2025-26, so team_id pairing would drop it)
results["teams"]["shots_allowed_pg"] = pair_frame(tm_agg, "team_abbr", "shots_allowed_pg", "goal_diff_pg")
results["teams"]["goal_diff_pg"] = pair_frame(tm_agg, "team_abbr", "goal_diff_pg", "goal_diff_pg")
n_teams = int(len(set(tm_agg[tm_agg.season_year == S24].team_abbr.unique())
                  & set(tm_agg[tm_agg.season_year == S25].team_abbr.unique())))

meta = {
    "qualified": {"skaters_40gp_both": n_skater_qualified,
                  "goalies_25starts_both": n_goalie_qualified,
                  "teams_both_seasons": n_teams},
    "sanity": {"shotbank_vs_box_sog_corr": float(sog_agree),
               "shotbank_vs_box_sog_mae": sog_mae},
}
with open(f"{OUT}/values.json", "w") as f:
    json.dump({"meta": meta, "targets": results}, f, indent=2)

# ---------------------------------------------------------------- aggregates CSV
sk_out = sk_agg.copy(); sk_out["kind"] = "skater"
go_out = go_agg.copy(); go_out["kind"] = "goalie"
tm_out = tm_agg.copy(); tm_out["kind"] = "team"
agg_out = pd.concat([sk_out, go_out, tm_out], ignore_index=True, sort=False)
agg_out.to_csv(f"{OUT}/player_season_aggregates.csv", index=False)

print(json.dumps(meta, indent=2))
for fam, stats in results.items():
    print(f"== {fam}")
    for s, v in stats.items():
        p = "NA" if v["predicts"] is None else f"{v['predicts']:.4f}"
        r = "NA" if v["repeats"] is None else f"{v['repeats']:.4f}"
        print(f"  {s:18s} predicts {p}  repeats {r}  n={v['n']}")
