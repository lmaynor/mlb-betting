"""OPS-92 measurements that do not need shift data.

- PBP vs boxscore goal reconciliation
- first-goal timing distribution; first scorer vs rate share (descriptive)
- last-goal structure: categories, timing, EN scorer profile
"""
import glob
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BEEZY = os.path.expanduser("~/workspace/beezy")

ev = pd.read_csv(os.path.join(HERE, "goal_events.csv"))
gm = pd.read_csv(os.path.join(HERE, "game_first_last.csv"))
pg = pd.read_csv(os.path.join(BEEZY, "goals-vnext-v1-2026-12-07", "player_games.csv"))
feats = pd.read_csv(os.path.join(BEEZY, "goals-vnext-v1-2026-12-07", "features.csv"))

out = {}

# ---- reconciliation: PBP goals vs boxscore goals per game
bs = pg.groupby("game_id")["goals"].sum().rename("bs_goals")
pbp = ev.groupby("game_id").size().rename("pbp_goals")
rec = pd.concat([bs, pbp], axis=1).fillna(0)
diff = rec[rec["bs_goals"] != rec["pbp_goals"]]
out["reconciliation"] = {
    "pbp_goals": int(rec["pbp_goals"].sum()), "boxscore_goals": int(rec["bs_goals"].sum()),
    "games_differing": int(len(diff)),
    "detail": {int(k): [int(v.bs_goals), int(v.pbp_goals)] for k, v in diff.iterrows()},
}
# who are the differing scorers?
for gid in diff.index:
    sc = ev[ev["game_id"] == gid]["scorer_id"].value_counts()
    b = pg[pg["game_id"] == gid].set_index("player_id")["goals"]
    for pid, cnt in sc.items():
        if int(b.get(pid, 0)) != int(cnt):
            nm = pg[(pg["game_id"] == gid) & (pg["player_id"] == pid)]["player_name"]
            out["reconciliation"].setdefault("scorer_diffs", []).append(
                {"game": int(gid), "player_id": int(pid),
                 "name": nm.iloc[0] if len(nm) else "NOT IN BOXSCORE",
                 "pbp": int(cnt), "boxscore": int(b.get(pid, 0))})

# ---- first goal: timing
first = ev[ev["is_first"]].copy()
first["game_sec"] = (first["period"] - 1) * 1200 + first["sec_in_period"]
out["first_goal"] = {
    "n": int(len(first)),
    "by_period": first["period"].value_counts().sort_index().to_dict(),
    "median_game_sec": float(first["game_sec"].median()),
    "share_first_5min": float((first["game_sec"] <= 300).mean()),
    "share_first_period": float((first["period"] == 1).mean()),
    "share_pp": float(((first["situation"].str[1].astype(int) + first["situation"].str[2].astype(int)) > 10).mean()) if False else None,
}
# first scorer vs team rate share: scorer's within-team base-rate share
f = feats.set_index(["game_id", "player_id"])["base"]
first["base"] = [f.get((g, p), np.nan) for g, p in zip(first["game_id"], first["scorer_id"])]
team_base = feats.groupby(["game_id", "team"])["base"].sum().rename("team_base")
first["team_base"] = [team_base.get((g, t), np.nan)
                      for g, t in zip(first["game_id"], first["scorer_team"])]
first["rate_share_in_team"] = first["base"] / first["team_base"]
out["first_goal"]["scorer_mean_team_rate_share"] = float(first["rate_share_in_team"].mean())
out["first_goal"]["scorer_median_team_rate_share"] = float(first["rate_share_in_team"].median())
out["first_goal"]["uniform_share_ref"] = float(1 / 18)

# ---- last goal structure
last = gm[gm["n_goals"] > 0].copy()
# shootout-bound games: detect from PBP (periodType SO plays or outcome)
so_games = set()
for path in glob.glob(os.path.join(BEEZY, "goals-vnext-v11-2026-12-07", "cache", "pbp_*.json")):
    d = json.load(open(path))
    if d.get("gameOutcome", {}).get("lastPeriodType") == "SO":
        so_games.add(d["id"])
last["shootout_bound"] = last["game_id"].isin(so_games)

def categorize(r):
    if r["last_is_ot"]:
        return "OT winner"
    if r["last_empty_net"]:
        return "empty-net"
    if r["shootout_bound"]:
        return "shootout-bound (last reg goal)"
    if r["last_goahead"]:
        return "go-ahead (from tie)"
    if r["last_insurance"]:
        return "insurance (lead 1 -> 2)"
    return "other (extend lead 2+ / consolation)"

last["category"] = last.apply(categorize, axis=1)
out["last_goal"] = {
    "n": int(len(last)),
    "categories": last["category"].value_counts().to_dict(),
    "empty_net_share": float(last["last_empty_net"].mean()),
    "ot_share": float(last["last_is_ot"].mean()),
    "median_sec_remaining_reg": float(last[last["last_period"] == 3]["last_sec_remaining"].median()),
    "share_last_3min_reg": float(((last["last_period"] == 3) & (last["last_sec_remaining"] <= 180)).mean()),
    "share_last_goal_tied_before": float(last["last_tied_before"].mean()),
}
# EN goals overall: timing + scorer profile
en = ev[ev["empty_net"]].copy()
out["empty_net"] = {
    "n": int(len(en)),
    "share_of_all_goals": float(len(en) / len(ev)),
    "share_in_p3": float((en["period"] == 3).mean()),
    "median_sec_remaining": float(en[en["period"] == 3]["sec_remaining_period"].median()),
}
en["base"] = [f.get((g, p), np.nan) for g, p in zip(en["game_id"], en["scorer_id"])]
en["team_base"] = [team_base.get((g, t), np.nan) for g, t in zip(en["game_id"], en["scorer_team"])]
en["rate_share_in_team"] = en["base"] / en["team_base"]
out["empty_net"]["scorer_mean_team_rate_share"] = float(en["rate_share_in_team"].mean())
allg = ev.copy()
allg["base"] = [f.get((g, p), np.nan) for g, p in zip(allg["game_id"], allg["scorer_id"])]
allg["team_base"] = [team_base.get((g, t), np.nan) for g, t in zip(allg["game_id"], allg["scorer_team"])]
out["all_goals_scorer_mean_team_rate_share"] = float((allg["base"] / allg["team_base"]).mean())
out["shootout_games"] = int(len(so_games))

with open(os.path.join(HERE, "measurements_noshift.json"), "w") as fh:
    json.dump(out, fh, indent=2, default=str)
print(json.dumps(out, indent=2, default=str))
