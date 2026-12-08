"""OPS-102 frozen holdout (hoopR 2026 / 2025-26), run ONCE with the locked config,
plus the BettingPros price test on the holdout and across the dev folds.

Usage: holdout.py <stage2_form> <variant_form> <feat1,feat2,...>
Training rows: seasons 2022-2025 only (burn-in = feature seed, never trained on).
"""
import json
import math
import sys

import numpy as np
import pandas as pd

import bp_prices as BP
import stages as S
from forks import cluster_ci, game_ll_rows, load, stage2_frame

STAGE2_FORM = sys.argv[1]
VARIANT_FORM = sys.argv[2]
FEATS = sys.argv[3].split(",")
HOLDOUT_START = "2025-10-21"
DEV_START = "2021-10-19"


def base_rate_dists(gf_season, variant, starters_map):
    """DEC-09-style base rates over the model's own 12-alternative set:
    season-to-date scored-first counts (add-0.5) per starter + per-team bench
    bucket (scorer was a non-starter). Returns {game_id: {key: prob}} where keys
    are player keys and 'bench_other:<TEAM>'."""
    counts = {}
    bench_counts = {}
    games_played = {}
    out = {}
    lab_g = f"label_game_first_{variant}"
    lab_t = f"label_team_first_{variant}"
    for g in gf_season.sort_values("game_date").itertuples():
        keys = (list(starters_map.get((g.game_id, g.home_team), []))
                + list(starters_map.get((g.game_id, g.away_team), [])))
        w = {}
        for k in keys:
            w[k] = counts.get(k, 0) + 0.5
        for team in (g.home_team, g.away_team):
            w[f"bench_other:{team}"] = bench_counts.get(team, 0) + 0.5
        tot = sum(w.values())
        out[g.game_id] = {k: v / tot for k, v in w.items()}
        lab = getattr(g, lab_g)
        side = getattr(g, lab_t)
        if lab is not None and side is not None and not (isinstance(lab, float) and np.isnan(lab)):
            team = g.home_team if side == "home" else g.away_team
            starters = starters_map.get((g.game_id, team), [])
            if lab in starters:
                counts[lab] = counts.get(lab, 0) + 1
            else:
                bench_counts[team] = bench_counts.get(team, 0) + 1
            games_played[team] = games_played.get(team, 0) + 1
    return out


def main():
    gf, pf, tips, games, heights = load()
    pf = S.add_top_ft(pf)
    gm = games.set_index("game_id")
    tfr = tips.copy()
    tfr["game_date"] = tfr.game_id.map(gm.game_date)
    tfr["season_type"] = tfr.game_id.map(gm.season_type)
    tfr = tfr[tfr.season_type == 2]

    train_g = gf[(gf.game_date >= DEV_START) & (gf.game_date < HOLDOUT_START)]
    test_g = gf[gf.game_date >= HOLDOUT_START]
    train_tips = tfr[(tfr.game_date >= DEV_START) & (tfr.game_date < HOLDOUT_START)]
    tip_model = S.fit_tip(train_tips, heights, use_height=False)
    tip_model.use_h2h = True
    tip_preds = {}
    for g in pd.concat([train_g, test_g]).itertuples():
        tip_preds[g.game_id] = tip_model.predict(g.rule_home_jumper, g.rule_away_jumper)
    s2tr = stage2_frame(train_g, tip_preds)
    s2te = stage2_frame(test_g, tip_preds)
    tm = S.TeamStageB().fit(s2tr) if STAGE2_FORM == "B" else S.TeamStageA().fit(s2tr)
    train_pf = pf[pf.game_id.isin(set(train_g.game_id))]
    test_pf = pf[pf.game_id.isin(set(test_g.game_id))]
    scorer = S.ScorerStage(VARIANT_FORM, FEATS).fit(train_pf)

    pgame = pd.read_parquet("data/pgame.parquet")
    team_of_by_game = {}
    for gid, grp in pgame.groupby("game_id"):
        team_of_by_game[gid] = {S.norm(r.player): r.team for r in grp.itertuples()}

    results = {"config": {"stage2": STAGE2_FORM, "variant": VARIANT_FORM, "feats": FEATS}}
    model_dists = {}
    for v in ("pt", "fg"):
        pmap = {r.game_id: float(p) for r, p in zip(s2te.itertuples(), tm.predict(s2te, v))}
        preds = scorer.predict_sets(test_pf, v)
        rows = game_ll_rows(test_g, pmap, preds, v)
        results[f"holdout_ll_model_{v}"] = float(np.mean([r["ll"] for r in rows]))
        results[f"holdout_n_{v}"] = len(rows)
        # bank composed distributions for the BP test
        for g in test_g.itertuples():
            dist = {}
            for team, side_p in ((g.home_team, pmap[g.game_id]),
                                 (g.away_team, 1 - pmap[g.game_id])):
                players, q = preds.get((g.game_id, team), (None, None))
                if players is None:
                    continue
                for pl, pq in zip(players, q):
                    if pl == "bench_other":
                        dist[f"bench_other:{team}"] = side_p * pq
                    else:
                        dist[pl] = side_p * pq
            model_dists.setdefault(g.game_id, {})[v] = dist
            model_dists[g.game_id].setdefault("meta", {
                "date": g.game_date, "home": g.home_team, "away": g.away_team})
        # base rates
        starters_map = {}
        for (gid, team), grp in test_pf[test_pf.is_bench == 0].groupby(["game_id", "team"]):
            starters_map[(gid, team)] = list(grp.player)
        base = base_rate_dists(test_g, v, starters_map)
        brow = []
        lab_g = f"label_game_first_{v}"
        lab_t = f"label_team_first_{v}"
        for g in test_g.itertuples():
            lab = getattr(g, lab_g)
            side = getattr(g, lab_t)
            if lab is None or side is None or (isinstance(lab, float) and np.isnan(lab)):
                continue
            team = g.home_team if side == "home" else g.away_team
            starters = starters_map.get((g.game_id, team), [])
            key = lab if lab in starters else f"bench_other:{team}"
            brow.append({"game_id": g.game_id, "date": g.game_date,
                         "ll": -math.log(max(base[g.game_id].get(key, 1e-4), 1e-4))})
        results[f"holdout_ll_base_{v}"] = float(np.mean([r["ll"] for r in brow]))
        mrows = {r["game_id"]: r for r in rows}
        common = sorted(set(mrows) & {r["game_id"] for r in brow})
        bmap = {r["game_id"]: r for r in brow}
        c = cluster_ci([bmap[g]["ll"] - mrows[g]["ll"] for g in common],
                       [bmap[g]["date"] for g in common])
        results[f"holdout_base_minus_model_{v}"] = c

    # ---------- BettingPros price test on the holdout ----------
    outcomes_by_game = {}
    for g in test_g.itertuples():
        outcomes_by_game[g.game_id] = {
            "date": g.game_date, "home": g.home_team, "away": g.away_team,
            "pt": g.label_game_first_pt, "fg": g.label_game_first_fg,
            "team_of": team_of_by_game.get(g.game_id, {})}
    dates = sorted(test_g.game_date.unique())
    bp = BP.load_bp(dates)
    detail = BP.grade_bp(bp, model_dists, outcomes_by_game)
    if len(detail):
        detail.to_parquet("data/bp_holdout_detail.parquet", index=False)
        summ = BP.summarize(detail)
        results["bp_holdout"] = summ.to_dict("records")
    json.dump(results, open("data/holdout_results.json", "w"), indent=1, default=str)
    print(json.dumps(results, indent=1, default=str))


if __name__ == "__main__":
    main()
