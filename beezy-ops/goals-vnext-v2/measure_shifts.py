"""OPS-92 measurements that need shift data (317 covered games).

First goal: starter share of first scorers, first-shift goals, P1 TOI profile.
Last goal / EN: scorer's late-deployment profile vs the skater population.
Descriptive allocations on the covered sample (rate share vs P1 share).
"""
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BEEZY = os.path.expanduser("~/workspace/beezy")
EPS = 1e-9


def sec(t):
    m, s = t.split(":")
    return int(m) * 60 + int(s)


def main():
    dep = pd.read_csv(os.path.join(HERE, "deployment.csv"))
    ev = pd.read_csv(os.path.join(HERE, "goal_events.csv"))
    feats = pd.read_csv(os.path.join(BEEZY, "goals-vnext-v1-2026-12-07", "features.csv"))
    covered = set(dep["game_id"])
    out = {"covered_games": len(covered)}

    dep["p1_share"] = dep["p1_toi_sec"] / dep["toi_sec"]
    f = feats.set_index(["game_id", "player_id"])
    dep["base"] = [f["base"].get((g, p), np.nan) for g, p in zip(dep["game_id"], dep["player_id"])]

    # ---------------- first goal
    first = ev[ev["is_first"] & ev["game_id"].isin(covered)].copy()
    d_idx = dep.set_index(["game_id", "player_id"])
    rows = []
    for _, r in first.iterrows():
        key = (r["game_id"], r["scorer_id"])
        if key not in d_idx.index:
            continue
        d = d_idx.loc[key]
        # which shift was the scorer on when he scored?
        sh = json.load(open(os.path.join(HERE, "cache_shifts", f"shift_{r['game_id']}.json")))["data"]
        mine = [s for s in sh if s["playerId"] == r["scorer_id"] and s["period"] == r["period"]
                and s.get("duration") not in (None, "00:00")]  # skip event-marker pseudo-shifts
        shift_no, on_first = None, False
        for s in mine:
            if sec(s["startTime"]) <= r["sec_in_period"] <= sec(s["endTime"]):
                shift_no = s["shiftNumber"]
                on_first = shift_no == 1
                break
        rows.append({"game_id": r["game_id"], "scorer_id": r["scorer_id"],
                     "starter": d["starter"], "p1_share": d["p1_share"],
                     "base": d["base"], "shift_no": shift_no, "on_first_shift": on_first,
                     "period": r["period"], "sec": r["sec_in_period"]})
    fd = pd.DataFrame(rows)
    out["first_goal"] = {
        "n": int(len(fd)),
        "starter_share_of_scorers": float(fd["starter"].mean()),
        "starter_share_of_skaters": float(dep["starter"].mean()),
        "share_scored_on_first_shift": float(fd["on_first_shift"].mean()),
        "median_shift_number": float(fd["shift_no"].median()),
        "scorer_mean_p1_share": float(fd["p1_share"].mean()),
        "all_skaters_mean_p1_share": float(dep["p1_share"].mean()),
        "scorer_mean_p1_toi_sec": float(d_idx.loc[(fd['game_id'].iloc[0], fd['scorer_id'].iloc[0])]['p1_toi_sec']) if False else None,
    }
    # descriptive allocation LL on covered games: rate share vs P1-TOI share
    lls = {"rate_share": [], "p1_toi_share": [], "p1_share_frac": []}
    for gid, g in dep.groupby("game_id"):
        fg = first[first["game_id"] == gid]
        if not len(fg):
            continue
        s = fg["scorer_id"].iloc[0]
        j = int(np.where(g["player_id"].to_numpy() == s)[0][0])
        lam = g["base"].to_numpy(float)
        lls["rate_share"].append(-np.log(max(lam[j] / lam.sum(), EPS)))
        p1 = g["p1_toi_sec"].to_numpy(float)
        lls["p1_toi_share"].append(-np.log(max(p1[j] / p1.sum(), EPS)))
        ps = g["p1_share"].to_numpy(float)
        lls["p1_share_frac"].append(-np.log(max(ps[j] / ps.sum(), EPS)))
    out["first_goal"]["descriptive_LL_covered"] = {k: float(np.mean(v)) for k, v in lls.items()}
    out["first_goal"]["descriptive_n"] = len(lls["rate_share"])

    # ---------------- last goal / EN deployment profile
    dep["late_frac_game"] = dep["late_toi_sec"] / dep.groupby(["game_id", "team"])["late_toi_sec"].transform("sum")
    dep["late_frac_game"] = dep["late_frac_game"].fillna(0)
    last = ev[ev["is_last"] & ev["game_id"].isin(covered)].copy()
    ld = last.merge(dep[["game_id", "player_id", "late_frac_game", "starter", "base"]],
                    left_on=["game_id", "scorer_id"], right_on=["game_id", "player_id"],
                    how="left", suffixes=("", "_d"))
    out["last_goal"] = {
        "n": int(len(ld)),
        "scorer_mean_late_frac": float(ld["late_frac_game"].mean()),
        "all_skaters_mean_late_frac": float(dep["late_frac_game"].mean()),
    }
    en = ld[ld["empty_net"]]
    out["last_goal"]["en_n"] = int(len(en))
    out["last_goal"]["en_scorer_mean_late_frac"] = float(en["late_frac_game"].mean())
    # EN scorers: how many were among their team's top-6 by late TOI in that game?
    top6, ranked = 0, 0
    for _, r in en.iterrows():
        t = dep[(dep["game_id"] == r["game_id"]) & (dep["team"] == r["scorer_team"])]
        mine = t[t["player_id"] == r["scorer_id"]]
        if not len(mine):
            continue
        ranked += 1
        rank = (t["late_toi_sec"] > mine["late_toi_sec"].iloc[0]).sum()
        top6 += rank < 6
    out["last_goal"]["en_scorer_in_team_top6_late_toi_share"] = float(top6 / max(ranked, 1))
    out["last_goal"]["en_scorer_ranked_n"] = int(ranked)
    ot = ld[ld["period_type"] == "OT"]
    dep["ot_frac_game"] = dep["ot_toi_sec"] / dep.groupby(["game_id", "team"])["ot_toi_sec"].transform("sum")
    dep["ot_frac_game"] = dep["ot_frac_game"].fillna(0)
    if len(ot):
        od = ot.merge(dep[["game_id", "player_id", "ot_frac_game"]],
                      on=["game_id", "player_id"], how="left", suffixes=("", "_o"))
        out["last_goal"]["ot_n"] = int(len(ot))
        out["last_goal"]["ot_scorer_mean_ot_frac"] = float(od["ot_frac_game"].mean())
    with open(os.path.join(HERE, "measurements_shifts.json"), "w") as fh:
        json.dump(out, fh, indent=2, default=str)
    print(json.dumps(out, indent=2, default=str))


if __name__ == "__main__":
    main()
