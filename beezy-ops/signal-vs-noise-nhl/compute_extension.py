#!/usr/bin/env python3
"""Signal vs Noise, NHL edition: EXTENSION (RES-32).

Adds the PuckPredict graphic's extra rows to RES-31 and splits every skater
row by position group (forwards vs defensemen). Same design as RES-31:
2024-25 stats vs 2025-26 outcomes, regular season only, beezy banks only,
no prices.

Part 1 rows (single target = 2025-26 goals per game, PuckPredict's design):
  unblocked attempts per game, mid-danger attempts per game, high-danger
  attempts per game, high-danger attempt share, power-play goals per game,
  assists per game, shots per 60 minutes, goals per game over the final
  5 games, goals in the final game. Power-play and even-strength TOI per
  game are NOT COMPUTABLE: no bank carries strength-split TOI at season
  scale (box master has total toi_sec only; the shifts bank covers 163
  games in Nov 2026). They are recorded as not-computable, never proxied.

Danger bands (PuckPredict's cutoffs are unpublished; these are ours,
disclosed): high danger = recorded shot distance <= 10 ft; mid danger =
10 < distance <= 20 ft. RES-31's close-range row (<= 20 ft) is high + mid.

Position groups: forwards = listed position C, L, or R; defensemen = D.
A player's group is taken from his 2024-25 listing (the stat season).
The box master carries one position per player-season; there are no
hybrid listings in these two seasons (values are exactly C, L, R, D).

New per-player-season fields are computed from the raw banks and merged
onto RES-31's published aggregates, so every original number is inherited
unchanged and every new number is reproducible from this file alone.
"""
import json
import numpy as np
import pandas as pd

ROOT = "/home/hatch/workspace/beezy"
NHL = f"{ROOT}/res07-work/data/nhlroot/NHL"
OUT = f"{ROOT}/signal-vs-noise-nhl"
S24, S25 = 2024, 2025

SKATER_MIN_GP = 40
SHOOTING_MIN_SOG = 50
FO_GATE_ACTIVE_GAMES = 20
SMALL_CELL_N = 30  # split cells below this n are flagged, not hidden

# ---------------------------------------------------------------- box: new fields
sk = pd.read_csv(
    f"{NHL}/skater_boxscores_master.csv",
    usecols=["game_id", "season_year", "game_type", "date", "player_id",
             "played", "goals", "power_play_goals"],
)
sk = sk[(sk.game_type == 2) & (sk.season_year.isin([S24, S25])) & (sk.played == True)].copy()
sk["date"] = pd.to_datetime(sk["date"])
sk = sk.sort_values(["player_id", "season_year", "date", "game_id"])

# goals per game over the player's final 5 games of EACH season, and goals
# in his final game of EACH season (recency rows; repeats needs both seasons)
tail = sk.groupby(["player_id", "season_year"]).tail(5)
last5 = tail.groupby(["player_id", "season_year"])["goals"].mean().rename("goals_last5_pg")
final_game = (sk.groupby(["player_id", "season_year"]).tail(1)
              .set_index(["player_id", "season_year"])["goals"].rename("goals_final_game"))
pp_goals = sk.groupby(["player_id", "season_year"])["power_play_goals"].sum().rename("pp_goals")
box_new = pd.concat([last5, final_game, pp_goals], axis=1).reset_index()

# ---------------------------------------------------------------- shots: new fields
def load_shots_ext(yr):
    d = pd.read_csv(
        f"{NHL}/shots/shots_{yr}.csv",
        usecols=["game_id", "event", "shooter_id", "dist_ft"],
    )
    d = d[((d.game_id // 10000) % 100) == 2]  # regular season
    d["blocked"] = d.event == "block"
    d["hd"] = d.dist_ft <= 10.0
    d["md"] = (d.dist_ft > 10.0) & (d.dist_ft <= 20.0)
    g = d.groupby("shooter_id").agg(
        attempts_ext=("event", "count"), blocked_attempts=("blocked", "sum"),
        hd_attempts=("hd", "sum"), md_attempts=("md", "sum")).reset_index()
    g["season_year"] = yr
    return g.rename(columns={"shooter_id": "player_id"})

shots_new = pd.concat([load_shots_ext(S24), load_shots_ext(S25)], ignore_index=True)

# ---------------------------------------------------------------- merge onto RES-31 aggregates
agg = pd.read_csv(f"{OUT}/player_season_aggregates.csv")
agg = agg[agg.kind == "skater"].copy()
agg = agg.merge(box_new, on=["player_id", "season_year"], how="left")
agg = agg.merge(shots_new, on=["player_id", "season_year"], how="left")

# cross-check: independently rebuilt attempts must equal RES-31's banked attempts
chk = agg.dropna(subset=["attempts", "attempts_ext"])
attempts_mismatch = int((chk["attempts"] != chk["attempts_ext"]).sum())

agg["unblocked_attempts"] = agg["attempts_ext"] - agg["blocked_attempts"]
agg["unblocked_pg"] = agg["unblocked_attempts"] / agg["gp"]
agg["hd_pg"] = agg["hd_attempts"] / agg["gp"]
agg["md_pg"] = agg["md_attempts"] / agg["gp"]
agg["hd_share"] = np.where(agg["attempts_ext"] > 0,
                           agg["hd_attempts"] / agg["attempts_ext"], np.nan)
agg["pp_goals_pg"] = agg["pp_goals"] / agg["gp"]
agg["assists_pg"] = agg["assists"] / agg["gp"]
agg["shots_per60"] = np.where(agg["toi_min"] > 0, agg["sog"] / agg["toi_min"] * 60.0, np.nan)
agg["pos_group"] = np.where(agg["position"] == "D", "D", "F")

# a player's split group comes from his 2024-25 listing
grp24 = (agg[agg.season_year == S24].set_index("player_id")["pos_group"]
         .rename("pos_group_2425").reset_index())
agg = agg.merge(grp24, on="player_id", how="left")

agg.to_csv(f"{OUT}/player_season_aggregates_ext.csv", index=False)

# ---------------------------------------------------------------- correlation engine
def pair_frame(frame, stat, target, gate=None):
    a24 = frame[frame.season_year == S24].set_index("player_id")
    a25 = frame[frame.season_year == S25].set_index("player_id")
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
        return {"predicts": None, "repeats": None, "n": len(rows)}
    arr = np.array(rows, dtype=float)
    return {"predicts": float(np.corrcoef(arr[:, 0], arr[:, 1])[0, 1]),
            "repeats": float(np.corrcoef(arr[:, 0], arr[:, 2])[0, 1]),
            "n": int(len(rows))}

base_gate = lambda a, b: a["gp"] >= SKATER_MIN_GP and b["gp"] >= SKATER_MIN_GP

def with_gate(extra):
    def g(a, b):
        return base_gate(a, b) and (True if extra is None else extra(a, b))
    return g

# (stat, target, extra gate) — the full battery: RES-31 originals + Part 1 rows
BATTERY = [
    # RES-31 originals
    ("pts_pg", "pts_pg", None),
    ("attempts_pg", "sog_pg", None),
    ("ppp_pg", "pts_pg", None),
    ("close_pg", "goals_pg", None),
    ("sog_pg", "goals_pg", None),
    ("pts_last5_pg", "pts_pg", None),
    ("shoot_pct", "goals_pg",
     lambda a, b: a["sog"] >= SHOOTING_MIN_SOG and b["sog"] >= SHOOTING_MIN_SOG),
    ("toi_pg", "pts_pg", None),
    ("home_road_split", "pts_pg", None),
    ("pm_pg", "pts_pg", None),
    ("fo_pct", "pts_pg",
     lambda a, b: a["fo_active_games"] >= FO_GATE_ACTIVE_GAMES and b["fo_active_games"] >= FO_GATE_ACTIVE_GAMES),
    ("hits_pg", "pts_pg", None),
    # Part 1 (PuckPredict rows), target = goals per game
    ("unblocked_pg", "goals_pg", None),
    ("md_pg", "goals_pg", None),
    ("hd_pg", "goals_pg", None),
    ("hd_share", "goals_pg", None),
    ("pp_goals_pg", "goals_pg", None),
    ("assists_pg", "goals_pg", None),
    ("shots_per60", "goals_pg", None),
    ("goals_last5_pg", "goals_pg", None),
    ("goals_final_game", "goals_pg", None),
]

POPULATIONS = {
    "all_skaters": agg,
    "forwards": agg[agg.pos_group_2425 == "F"],
    "defensemen": agg[agg.pos_group_2425 == "D"],
}

results = {}
pop_meta = {}
for pop, frame in POPULATIONS.items():
    p24 = frame[frame.season_year == S24].set_index("player_id")
    p25 = frame[frame.season_year == S25].set_index("player_id")
    pop_meta[pop] = int(((p24["gp"] >= SKATER_MIN_GP) & (p25["gp"] >= SKATER_MIN_GP)).sum())
    results[pop] = {}
    for stat, target, extra in BATTERY:
        r = pair_frame(frame, stat, target, with_gate(extra))
        r["target"] = target
        r["population"] = pop
        r["small_cell"] = bool(r["n"] < SMALL_CELL_N)
        results[pop][stat] = r

out = {
    "meta": {
        "qualified_40gp_both": pop_meta,
        "attempts_rebuild_mismatches_vs_res31": attempts_mismatch,
        "danger_bands_ft": {"high": "<=10", "mid": "10-20", "close_res31": "<=20"},
        "position_mapping": {"F": ["C", "L", "R"], "D": ["D"],
                             "group_from": "2024-25 listed position"},
        "small_cell_flag_below_n": SMALL_CELL_N,
    },
    "populations": results,
    "not_computable": {
        "pp_toi_pg": {
            "target": "goals_pg",
            "reason": ("No bank carries strength-split time on ice at season scale. The box-score "
                       "master records total toi_sec only. The only shift-level bank "
                       "(beezy/nhl-shifts) covers 163 games, all in Nov 2026 (the OPS-20 saves "
                       "bank set), in the wrong seasons and at the wrong scale, and its rows carry "
                       "no strength state per shift."),
            "needed_source": ("Full-season shift data for 2024-25 and 2025-26: the NHL shiftcharts "
                              "JSON for all ~1,312 regular-season games per season merged with "
                              "penalty events to assign strength state, or the official NHL HTML "
                              "TOI reports (TV/TH per game), which print per-player EV/PP/SH time "
                              "directly."),
        },
        "ev_toi_pg": {
            "target": "goals_pg",
            "reason": ("Same gap as pp_toi_pg: no strength-split TOI banked at season scale; "
                       "total toi_sec cannot be decomposed after the fact."),
            "needed_source": ("Same as pp_toi_pg: full-season NHL shiftcharts JSON with a penalty "
                              "merge, or the official NHL HTML TOI reports for every game in both "
                              "seasons."),
        },
    },
}
with open(f"{OUT}/values_extension.json", "w") as f:
    json.dump(out, f, indent=2)

print(json.dumps(out["meta"], indent=2))
for pop, stats in results.items():
    print(f"== {pop}")
    for s, v in stats.items():
        p = "NA" if v["predicts"] is None else f"{v['predicts']:.4f}"
        r = "NA" if v["repeats"] is None else f"{v['repeats']:.4f}"
        print(f"  {s:18s} predicts {p}  repeats {r}  n={v['n']}")
