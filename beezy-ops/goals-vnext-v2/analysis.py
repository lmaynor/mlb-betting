"""OPS-92 post-grading analysis:
1. Matched covered-subset scores (starter variant context).
2. Calibration on the top of the distribution + top-k hit rates.
3. Market baseline for first goal on tape-covered graded games (OPS-90
   snapshots: Nov 30, Dec 2-6), with matched model / rate-share scores.
"""
import glob
import json
import os
import unicodedata

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BEEZY = os.path.expanduser("~/workspace/beezy")
EPS = 1e-9
out = {}

graded = pd.read_csv(os.path.join(HERE, "graded_v2.csv"))
games = pd.read_csv(os.path.join(HERE, "game_first_last.csv"))
pg = pd.read_csv(os.path.join(BEEZY, "goals-vnext-v1-2026-12-07", "player_games.csv"))
events = pd.read_csv(os.path.join(HERE, "goal_events.csv"))
in_box = set(zip(pg["game_id"], pg["player_id"]))
official = {}
for gid, g in events.sort_values(["game_id", "sort_order"]).groupby("game_id"):
    ok = [r for _, r in g.iterrows() if (gid, r["scorer_id"]) in in_box]
    if ok:
        official[gid] = (ok[0]["scorer_id"], ok[-1]["scorer_id"])
dep = pd.read_csv(os.path.join(HERE, "deployment.csv"))
covered = set(dep["game_id"])


def ll_of(frame, col, scorer_idx):
    lls = []
    for gid, g in frame.groupby("game_id"):
        s = official[gid][scorer_idx]
        j = g[g["player_id"] == s]
        if len(j):
            lls.append(-np.log(max(j[col].iloc[0], EPS)))
    return float(np.mean(lls)), len(lls)


# ---- 1. matched covered subset (first goal)
gf = graded[graded["market"] == "first"]
cov = gf[gf["game_id"].isin(covered)]
out["covered_subset_first"] = {
    "model_ll": ll_of(cov, "p", 0), "rate_share_ll": ll_of(cov, "p_rate_share", 0),
    "note": "starter variant pooled LL on the same covered games was 3.4906 (c*=0 in all folds)",
}

# ---- 2. calibration / top-k
for mkt, idx in (("first", 0), ("last", 1)):
    d = graded[graded["market"] == mkt].copy()
    d["y"] = [1.0 if official[g][idx] == p else 0.0
              for g, p in zip(d["game_id"], d["player_id"])]
    bins = [0, 0.01, 0.02, 0.03, 0.05, 0.08, 0.12, 1.0]
    d["bin"] = pd.cut(d["p"], bins)
    cal = d.groupby("bin", observed=True).apply(
        lambda x: {"n": int(len(x)), "mean_p_model": float(x["p"].mean()),
                   "mean_p_base": float(x["p_rate_share"].mean()),
                   "realized": float(x["y"].mean())}).to_dict()
    topk = {}
    for k in (1, 3, 5):
        hits_m = hits_b = cov_m = cov_b = 0
        for gid, g in d.groupby("game_id"):
            s = official[gid][idx]
            gm_ = g.nlargest(k, "p")
            gb_ = g.nlargest(k, "p_rate_share")
            hits_m += s in set(gm_["player_id"])
            hits_b += s in set(gb_["player_id"])
            cov_m += gm_["p"].sum()
            cov_b += gb_["p_rate_share"].sum()
        n = d["game_id"].nunique()
        topk[f"top{k}"] = {"model_hit": hits_m / n, "base_hit": hits_b / n,
                           "model_mean_mass": cov_m / n, "base_mean_mass": cov_b / n}
    out[f"calibration_{mkt}"] = {"bins": {str(k): v for k, v in cal.items()}, "topk": topk}

# ---- 3. market baseline, first goal, tape-covered graded games
def norm_name(s):
    s = unicodedata.normalize("NFKD", str(s))
    return "".join(c for c in s if not unicodedata.combining(c)).lower().strip()

roster = {}
for path in glob.glob(os.path.join(BEEZY, "goals-vnext-v11-2026-12-07", "cache", "pbp_*.json")):
    d = json.load(open(path))
    roster[d["id"]] = {norm_name(f"{sp['firstName']['default']} {sp['lastName']['default']}"): sp["playerId"]
                       for sp in d.get("rosterSpots", [])}
gdate_teams = pg.drop_duplicates("game_id").set_index("game_id")
game_by_key = {}
for gid, r in pg.drop_duplicates("game_id").iterrows():
    pass
pairs = pg.groupby("game_id").apply(lambda x: (x["game_date"].iloc[0],
                                                tuple(sorted(x["team"].unique()))))
game_by_key = {v: k for k, v in pairs.items()}

snap_dir = os.path.join(BEEZY, "goals-vnext-forward-test-2026-12-07")
mkt_probs = {}
for path in sorted(glob.glob(os.path.join(snap_dir, "tape_snapshot_*.jsonl"))):
    for line in open(path):
        r = json.loads(line)
        if r["market"] != "player_first_goal" or r["side"] != "yes":
            continue
        ev_id = r["bb_event"]  # nhl:DATE-AAA-BBB
        parts = ev_id.split(":")[1].split("-")
        date = "-".join(parts[:3])
        teams = tuple(sorted(parts[3:]))
        gid = game_by_key.get((date, teams))
        if gid is None:
            continue
        pid = roster.get(gid, {}).get(norm_name(r["player"]))
        if pid is None:
            continue
        mkt_probs.setdefault(gid, {}).setdefault(pid, []).append(r["prob"])

graded_ids = set(gf["game_id"])
rows = []
for gid, pmap in mkt_probs.items():
    if gid not in graded_ids or gid not in official:
        continue
    g = gf[gf["game_id"] == gid]
    med = {pid: float(np.median(v)) for pid, v in pmap.items()}
    floor = 0.25 * min(med.values())
    vec = np.array([med.get(pid, floor) for pid in g["player_id"]])
    vec = vec / vec.sum()
    j = int(np.where(g["player_id"].to_numpy() == official[gid][0])[0][0])
    rows.append({"game_id": gid, "ll_market": -np.log(max(vec[j], EPS)),
                 "ll_model": -np.log(max(g["p"].iloc[j], EPS)),
                 "ll_base": -np.log(max(g["p_rate_share"].iloc[j], EPS)),
                 "market_mass_on_scorer": vec[j],
                 "n_priced": len(med), "n_candidates": len(g)})
mr = pd.DataFrame(rows)
out["market_baseline_first"] = {
    "n_games": int(len(mr)),
    "ll_market": float(mr["ll_market"].mean()),
    "ll_model_matched": float(mr["ll_model"].mean()),
    "ll_rate_share_matched": float(mr["ll_base"].mean()),
    "mean_priced_players_per_game": float(mr["n_priced"].mean()),
    "mean_candidates_per_game": float(mr["n_candidates"].mean()),
}
mr.to_csv(os.path.join(HERE, "market_baseline_rows.csv"), index=False)
with open(os.path.join(HERE, "analysis.json"), "w") as f:
    json.dump(out, f, indent=2, default=str)
print(json.dumps(out, indent=2, default=str))
