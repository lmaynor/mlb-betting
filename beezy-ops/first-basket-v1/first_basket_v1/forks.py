"""OPS-102 Step 1: fork tests + feature ablation on the dev window only.

Firewall: burn-in hoopR 2020-2021 seeds state (feature table) but is never a
test row; dev/tuning = hoopR seasons 2022-2025 (2021-22..2024-25); season 2026
(2025-26) is NOT read here. Folds: monthly cutoffs inside the dev window;
train = rows strictly before the cutoff, test = that month's games.
"""
import json
import math
import re

import numpy as np
import pandas as pd

import stages as S

DEV_SEASONS = [2022, 2023, 2024, 2025]
SUF = {"jr", "sr", "ii", "iii", "iv", "v"}


def norm(name):
    toks = re.sub(r"[^a-z0-9 ]", " ", str(name).lower()).split()
    return " ".join(t for t in toks if t not in SUF)


def ll(p, eps=1e-4):
    return -math.log(max(float(p), eps))


def cluster_ci(diffs, dates):
    df = pd.DataFrame({"d": list(diffs), "date": list(dates)})
    n = len(df)
    if n == 0:
        return {"mean": None, "ci_lo": None, "ci_hi": None, "n": 0}
    mean = float(df.d.mean())
    per = df.groupby("date")["d"].agg(["sum", "count"])
    k = len(per)
    if k < 2:
        return {"mean": mean, "ci_lo": None, "ci_hi": None, "n": int(n)}
    resid = per["sum"] - per["count"] * mean
    var_mean = (k / (k - 1)) * float((resid ** 2).sum()) / (n ** 2)
    se = math.sqrt(max(var_mean, 0.0))
    return {"mean": mean, "ci_lo": mean - 1.96 * se, "ci_hi": mean + 1.96 * se,
            "n": int(n)}


def next_month(cut):
    y, m = int(cut[:4]), int(cut[5:7])
    m += 1
    if m > 12:
        y, m = y + 1, 1
    return f"{y:04d}-{m:02d}-01"


def load():
    gf = pd.read_parquet("data/game_features.parquet")
    pf = pd.read_parquet("data/player_features.parquet")
    tips = pd.read_parquet("data/tips.parquet")
    games = pd.read_parquet("data/games.parquet")
    heights = pd.read_csv("data/bref_player_heights.csv")
    hmap = {norm(r.name): float(r.height_in) for r in heights.itertuples()}
    return gf, pf, tips, games, hmap


def stage2_frame(gf, tip_preds):
    df = gf.copy()
    df["p_tip"] = [tip_preds.get(gid, 0.5) for gid in df.game_id]
    df["p_tip"] = df.p_tip.clip(1e-4, 1 - 1e-4)
    df["tip_logit"] = np.log(df.p_tip / (1 - df.p_tip))
    df["s_h_pt"], df["s_a_pt"] = df.home_s_pt, df.away_s_pt
    df["s_h_fg"], df["s_a_fg"] = df.home_s_fg, df.away_s_fg
    df["open_diff"] = df.home_first_poss_pt - df.away_first_poss_pt
    df["eff_ts_diff"] = df.home_eff_ts - df.away_eff_ts
    df["eff_tov_diff"] = df.home_eff_tov - df.away_eff_tov
    df["ftr_diff"] = df.home_team_ftr - df.away_team_ftr
    df["team_first_pt"] = df.label_team_first_pt
    df["team_first_fg"] = df.label_team_first_fg
    return df


def game_ll_rows(gf, p_team_map, scorer_preds, variant):
    """Per-game composed LL. p_team_map {gid: P(home first)}; scorer_preds from
    ScorerStage.predict_sets. Bench scorer -> his team's bench_other mass."""
    rows = []
    lab_g = f"label_game_first_{variant}"
    lab_t = f"label_team_first_{variant}"
    for g in gf.itertuples():
        lab = getattr(g, lab_g)
        side = getattr(g, lab_t)
        if lab is None or side is None or (isinstance(lab, float) and np.isnan(lab)):
            continue
        p_home = p_team_map.get(g.game_id, 0.5)
        team = g.home_team if side == "home" else g.away_team
        side_p = p_home if side == "home" else 1 - p_home
        players, q = scorer_preds.get((g.game_id, team), (None, None))
        if players is None:
            continue
        pmap = dict(zip(players, q))
        p = pmap.get(lab)
        if p is None:
            p = pmap.get("bench_other", 1e-4)
        rows.append({"game_id": g.game_id, "date": g.game_date,
                     "ll": ll(side_p * p)})
    return rows


def paired(a_rows, b_rows):
    """Paired per-game LL diff (a - b) on common games with day-clustered CI."""
    a = {r["game_id"]: r for r in a_rows}
    b = {r["game_id"]: r for r in b_rows}
    common = sorted(set(a) & set(b))
    diffs = [a[g]["ll"] - b[g]["ll"] for g in common]
    dates = [a[g]["date"] for g in common]
    return cluster_ci(diffs, dates), float(np.mean([a[g]["ll"] for g in common])), \
        float(np.mean([b[g]["ll"] for g in common]))


def main():
    gf, pf, tips, games, heights = load()
    pf = S.add_top_ft(pf)
    gm = games.set_index("game_id")
    tfr = tips.copy()
    tfr["game_date"] = tfr.game_id.map(gm.game_date)
    tfr["season"] = tfr.game_id.map(gm.season)
    tfr["season_type"] = tfr.game_id.map(gm.season_type)
    tfr = tfr[tfr.season_type == 2]
    h_of = {(r.game_id, r.player): (r.height_in, r.jumps_career)
            for r in pf.itertuples()}
    dev = gf[gf.season.isin(DEV_SEASONS)].sort_values("game_date")
    months = sorted(dev.game_date.str[:7].unique())
    cutoffs = [f"{m}-01" for m in months[1:]]
    results = {"folds": len(cutoffs)}

    # ---------- Fork A: tip model (base / no_h2h / height) ----------
    tip_forms = {"base": dict(use_height=False, h2h=True),
                 "no_h2h": dict(use_height=False, h2h=False),
                 "height": dict(use_height=True, h2h=True)}
    tip_rows = {k: [] for k in tip_forms}
    tip_preds = {}
    for cut in cutoffs:
        # firewall: burn-in seasons (game_date < 2021-10-19) are feature-history
        # seed only, never training rows -- for every stage, tips included.
        train_tips = tfr[(tfr.game_date < cut) & (tfr.game_date >= "2021-10-19")]
        test = dev[(dev.game_date >= cut) & (dev.game_date < next_month(cut))]
        if test.empty:
            continue
        for name, kw in tip_forms.items():
            model = S.fit_tip(train_tips, heights, use_height=kw["use_height"])
            model.use_h2h = kw["h2h"]
            for g in test.itertuples():
                hh, ch = h_of.get((g.game_id, g.rule_home_jumper), (np.nan, 0))
                ha, ca = h_of.get((g.game_id, g.rule_away_jumper), (np.nan, 0))
                p = model.predict(g.rule_home_jumper, g.rule_away_jumper,
                                  h_home=hh, h_away=ha, career_home=ch, career_away=ca)
                if name == "base":
                    tip_preds[g.game_id] = p
                if g.tip_winner_side in ("home", "away"):
                    y = 1.0 if g.tip_winner_side == "home" else 0.0
                    tip_rows[name].append({"game_id": g.game_id, "date": g.game_date,
                                           "ll": -(y * math.log(max(p, 1e-4))
                                                   + (1 - y) * math.log(max(1 - p, 1e-4)))})
    results["tip_fork"] = {}
    for name in tip_forms:
        results["tip_fork"][name] = float(np.mean([r["ll"] for r in tip_rows[name]]))
    for other in ("no_h2h", "height"):
        ci, la, lb = paired(tip_rows[other], tip_rows["base"])
        results["tip_fork"][f"{other}_vs_base"] = {"diff": ci, "ll_other": la, "ll_base": lb}
    print("TIP FORK:", json.dumps(results["tip_fork"], indent=1), flush=True)

    # ---------- Fork B: Stage 2 (A logit vs B mechanistic) ----------
    s2 = stage2_frame(gf, tip_preds)
    s2_dev = s2[s2.season.isin(DEV_SEASONS)]
    rowsA, rowsB = [], []
    for cut in cutoffs:
        train = s2_dev[s2_dev.game_date < cut]
        test = s2_dev[(s2_dev.game_date >= cut) & (s2_dev.game_date < next_month(cut))]
        test = test[test.label_team_first_fg.notna()]
        if test.empty or len(train) < 200:
            continue
        mA = S.TeamStageA().fit(train)
        mB = S.TeamStageB().fit(train)
        for v in ("pt", "fg"):
            lab = test[f"label_team_first_{v}"]
            for model, store in ((mA, rowsA), (mB, rowsB)):
                p = model.predict(test, v)
                for (_, r), pi, li in zip(test.iterrows(), p, lab):
                    if li not in ("home", "away"):
                        continue
                    y = 1.0 if li == "home" else 0.0
                    store.append({"game_id": r.game_id, "date": r.game_date,
                                  "ll": -(y * math.log(max(pi, 1e-4))
                                          + (1 - y) * math.log(max(1 - pi, 1e-4)))})
    ci, la, lb = paired(rowsA, rowsB)
    results["stage2_fork"] = {"ll_A_logit": la, "ll_B_mech": lb, "A_minus_B": ci}
    print("STAGE2 FORK:", json.dumps(results["stage2_fork"], indent=1), flush=True)
    json.dump(results, open("data/fork_results.json", "w"), indent=1)


if __name__ == "__main__":
    main()
