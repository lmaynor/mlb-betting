"""Stage A: game-script labels for every RES-07 pred goalie-game (starters).

Labels (exclusive, priority hook > shootout > ot > pulled > clean):
  hook   : backup_toi >= 120s AND starter toi_sec <= 3540 (a teammate goalie
           actually played >= 2 min while the starter left >= 1 min early;
           EN yo-yo never gives the backup ice time, so this is a true hook)
  shootout / ot : from games_master went_so / went_ot
  pulled : opponent took >= 1 empty-net shot in period 3 (PBP shot_features)
  clean  : none of the above

Actuals and TOI from the PINNED Nov 25-vintage box master
(modeling-build1-cache/NHL/). Also computes raw trailing counts (team last-40
games, goalie last-30 starts) used later for pregame component probabilities.
Trailing counts for a game use only games strictly before it (same-game rows
share one history snapshot).
"""
import json
import pandas as pd
import numpy as np

B = "/home/hatch/workspace/beezy"
pred = pd.read_parquet(f"{B}/res07-work/out/nhl_trained/pred_saves_noxg.parquet")
box = pd.read_csv(f"{B}/modeling-build1-cache/NHL/goalie_boxscores_master.csv")
games = pd.read_csv(f"{B}/modeling-build1-cache/NHL/games_master.csv")

pj = pred.merge(
    box[["game_id", "player_id", "saves", "toi_sec", "starter", "team_abbr", "is_home"]],
    on=["game_id", "player_id"], how="left")
assert pj.saves.notna().all() and (pj.starter == True).all()

boxp = box[box.played == True].copy()
boxp["team_toi_sum"] = boxp.groupby(["game_id", "team_abbr"])["toi_sec"].transform("sum")
pj = pj.merge(boxp[["game_id", "player_id", "team_toi_sum"]],
              on=["game_id", "player_id"], how="left")
pj["backup_toi"] = pj.team_toi_sum - pj.toi_sec

pj = pj.merge(games[["game_id", "went_ot", "went_so", "game_type"]],
              on="game_id", how="left")

# --- pulls from PBP empty-net shots (period 3 only) ---
sf = pd.read_parquet(f"{B}/nhl-danger/out/shot_features.parquet",
                     columns=["game_id", "period", "empty_net", "is_home"])
en = sf[(sf.empty_net == True) & (sf.period == 3)]
# an EN shot by the home team means the AWAY goalie was out, and vice versa
en_games = set(zip(en.game_id, ~en.is_home))  # (game_id, goalie_is_home) pulled
pj["pulled_flag"] = [ (g, h) in en_games for g, h in zip(pj.game_id, pj.is_home) ]

pj["hook_flag"] = (pj.backup_toi >= 120) & (pj.toi_sec <= 3540)
pj["label"] = np.select(
    [pj.hook_flag, pj.went_so == True, pj.went_ot == True, pj.pulled_flag],
    ["hook", "shootout", "ot", "pulled"],
    default="clean")

pj["date"] = pd.to_datetime(pj.date)
pj = pj.sort_values(["date", "game_id", "player_id"]).reset_index(drop=True)

# --- trailing raw counts (history strictly before the game) ---
# team-game grain events
tg = pj.groupby(["game_id", "team_abbr"]).agg(
    date=("date", "first"),
    pull_ev=("pulled_flag", "max"),
    hook_ev=("hook_flag", "max"),
    ot_ev=("went_ot", "max"),
    so_ev=("went_so", "max")).reset_index().sort_values(["date", "game_id"])

def trailing_counts(df_keys, hist, key_cols, ev_cols, window):
    """For each row of df_keys (sorted by date, game_id), counts of events in
    the last `window` hist rows with the same key, using only hist games
    strictly before the row's game."""
    out = {c: [] for c in ev_cols}
    ns = []
    hist = hist.sort_values(["date", "game_id"]).reset_index(drop=True)
    by_key = {k: g for k, g in hist.groupby(key_cols)}
    for _, row in df_keys.iterrows():
        key = tuple(row[c] for c in key_cols) if len(key_cols) > 1 else row[key_cols[0]]
        g = by_key.get(key)
        if g is None:
            ns.append(0)
            for c in ev_cols: out[c].append(0)
            continue
        prior = g[(g.date < row.date) |
                  ((g.date == row.date) & (g.game_id < row.game_id))].tail(window)
        ns.append(len(prior))
        for c in ev_cols:
            out[c].append(int(prior[c].sum()))
    return ns, out

# team trailing (40 team-games)
keys = pj[["game_id", "team_abbr", "date"]].drop_duplicates()
ns, ev = trailing_counts(keys, tg.rename(columns={"pull_ev": "pull_ev", "hook_ev": "hook_ev",
                                                  "ot_ev": "ot_ev", "so_ev": "so_ev"}),
                         ["team_abbr"], ["pull_ev", "hook_ev", "ot_ev", "so_ev"], 40)
keys = keys.assign(n_team40=ns, k_pull40=ev["pull_ev"], k_hook40=ev["hook_ev"],
                   k_ot40=ev["ot_ev"], k_so40=ev["so_ev"])
pj = pj.merge(keys[["game_id", "team_abbr", "n_team40", "k_pull40", "k_hook40", "k_ot40", "k_so40"]],
              on=["game_id", "team_abbr"], how="left")

# goalie trailing (30 starts) — hook events only
gk = pj.groupby(["game_id", "player_id"]).agg(date=("date", "first"),
                                              hook_ev=("hook_flag", "max")).reset_index()
ns_g, ev_g = trailing_counts(pj[["game_id", "player_id", "date"]].drop_duplicates(),
                             gk, ["player_id"], ["hook_ev"], 30)
gk_keys = pj[["game_id", "player_id"]].drop_duplicates().assign(
    n_goalie30=ns_g, k_ghook30=ev_g["hook_ev"])
pj = pj.merge(gk_keys, on=["game_id", "player_id"], how="left")

pj.to_parquet(f"{B}/nhl-saves-v11/out/goalie_game_labels.parquet", index=False)

summary = {
    "rows": int(len(pj)),
    "label_mix_all_starts": pj.label.value_counts(normalize=True).round(4).to_dict(),
    "label_counts": pj.label.value_counts().to_dict(),
    "pbp_pull_rows": int(pj.pulled_flag.sum()),
    "hook_rows": int(pj.hook_flag.sum()),
    "date_range": [str(pj.date.min().date()), str(pj.date.max().date())],
}
with open(f"{B}/nhl-saves-v11/out/label_summary.json", "w") as f:
    json.dump(summary, f, indent=2)
print(json.dumps(summary, indent=2))
