#!/usr/bin/env python3
"""Replication of the rocketgt NHL totals opener hypothesis on beezy banks.

Mechanism (from RES-34 dig, concepts only; no rocketgt code or data used):
- Causal EWMA team goals-for / goals-against states, carry 0.995, updated only
  after each day's games settle. Fair total = (home GF + away GA + away GF + home GA)/2.
- gap = fair total - opening total.
- Movement model: OLS of (close - open) on standardized features, fit walk-forward
  on prior seasons only. Pick over if predicted move >= +0.25 goals, under if <= -0.25.
- Variant B (ours, labeled): the bare gap rule, pick if |gap| >= 0.25 on the side of gap.
- Sensitivity (ours, labeled): EWMA carry 0.95 instead of 0.995 under both rules.

Grading (theirs): CLV from the de-vigged closing consensus, normal-shift with
sigma 2.34 goals. Placebos: random side (fixed seed), opposite side.
CIs: day-clustered bootstrap, 2000 reps, percentile 95%.
ROI at open and at close is secondary.
Extension (ours): split pick CLV by causal primary/backup starter status.
"""
import json

import numpy as np
import pandas as pd
from scipy.stats import norm

BASE = "/home/hatch/workspace/beezy/rocketgt-replication"
SIGMA = 2.34
THRESH = 0.25
SEED = 20261202
rng = np.random.default_rng(SEED)


def american_to_prob(o):
    o = np.asarray(o, dtype=float)
    return np.where(o < 0, -o / (-o + 100.0), 100.0 / (o + 100.0))


def american_profit(o):
    """Profit on a 1-unit stake at American odds o."""
    o = np.asarray(o, dtype=float)
    return np.where(o < 0, 100.0 / -o, o / 100.0)


def compute_fairs(g, carry):
    """Day-blocked causal EWMA fairs. Returns fair total per game (np array)."""
    off, dfn = {}, {}
    fair = np.full(len(g), np.nan)
    dates = g["date"].values
    i = 0
    n = len(g)
    while i < n:
        j = i
        while j < n and dates[j] == dates[i]:
            j += 1
        block = range(i, j)
        for k in block:
            h, a = g.home_api[k], g.away_api[k]
            fair[k] = (off.get(h, 3.0) + dfn.get(a, 3.0) + off.get(a, 3.0) + dfn.get(h, 3.0)) / 2.0
        for k in block:  # states update only after the whole day settles
            h, a = g.home_api[k], g.away_api[k]
            hg, ag = g.home_score[k], g.away_score[k]
            off[h] = carry * off.get(h, 3.0) + (1 - carry) * hg
            dfn[h] = carry * dfn.get(h, 3.0) + (1 - carry) * ag
            off[a] = carry * off.get(a, 3.0) + (1 - carry) * ag
            dfn[a] = carry * dfn.get(a, 3.0) + (1 - carry) * hg
        i = j
    return fair


def add_schedule_features(g):
    g = g.copy()
    last = {}
    rest_h = np.full(len(g), 7.0)
    rest_a = np.full(len(g), 7.0)
    dts = pd.to_datetime(g["date"])
    for k in range(len(g)):
        for team, arr in ((g.home_api[k], rest_h), (g.away_api[k], rest_a)):
            if team in last:
                gap_days = (dts[k] - last[team]).days
                arr[k] = min(gap_days - 1, 10)
            last[team] = dts[k]
    g["rest_h"], g["rest_a"] = rest_h, rest_a
    g["b2b_h"] = (rest_h == 0).astype(float)
    g["b2b_a"] = (rest_a == 0).astype(float)
    g["month"] = dts.dt.month.astype(float)
    p_oc = american_to_prob(g.close_over_odds.values)
    p_uc = american_to_prob(g.close_under_odds.values)
    g["hold"] = p_oc + p_uc - 1.0
    return g


FEATS_BASE = ["open_line", "rest_h", "rest_a", "b2b_h", "b2b_a", "month", "hold", "disp", "n_books"]
FEATS = ["gap"] + FEATS_BASE


def fit_predict(train, test):
    Xtr = train[FEATS].values.astype(float)
    ytr = (train.close_line - train.open_line).values
    mu, sd = Xtr.mean(0), Xtr.std(0)
    sd[sd == 0] = 1.0
    Ztr = np.column_stack([np.ones(len(train)), (Xtr - mu) / sd])
    coef, *_ = np.linalg.lstsq(Ztr, ytr, rcond=None)
    Zte = np.column_stack([np.ones(len(test)), (test[FEATS].values.astype(float) - mu) / sd])
    return Zte @ coef, coef


def grade_picks(g, idx, sides):
    """CLV and ROI for a set of picks. sides: array of +1 (over) / -1 (under)."""
    sub = g.iloc[idx]
    p_oc = american_to_prob(sub.close_over_odds.values)
    p_uc = american_to_prob(sub.close_under_odds.values)
    q_over = p_oc / (p_oc + p_uc)  # de-vigged close P(over at close line)
    mu_close = sub.close_line.values + SIGMA * norm.ppf(q_over)
    L_o, L_c = sub.open_line.values, sub.close_line.values
    tot = sub.total_goals.values.astype(float)
    p_oo = american_to_prob(sub.open_over_odds.values)
    p_uo = american_to_prob(sub.open_under_odds.values)
    q_open_over = p_oo / (p_oo + p_uo)  # de-vigged open prob (same single book, both sides)
    out = []
    for i, (s, lo, lc, m, t) in enumerate(zip(sides, L_o, L_c, mu_close, tot)):
        if s > 0:
            p_open = p_oo[i]
            q_open = q_open_over[i]
            odds_open = sub.open_over_odds.values[i]
            odds_close = sub.close_over_odds.values[i]
            p_fair = norm.cdf((m - lo) / SIGMA)
            clv_goals = lc - lo
            win_o = 1.0 if t > lo else (-1.0 if t < lo else 0.0)
            win_c = 1.0 if t > lc else (-1.0 if t < lc else 0.0)
        else:
            p_open = p_uo[i]
            q_open = 1.0 - q_open_over[i]
            odds_open = sub.open_under_odds.values[i]
            odds_close = sub.close_under_odds.values[i]
            p_fair = norm.cdf((lo - m) / SIGMA)
            clv_goals = lo - lc
            win_o = 1.0 if t < lo else (-1.0 if t > lo else 0.0)
            win_c = 1.0 if t < lc else (-1.0 if t > lc else 0.0)
        roi_o = win_o * american_profit([odds_open])[0] if win_o > 0 else win_o
        roi_c = win_c * american_profit([odds_close])[0] if win_c > 0 else win_c
        out.append({"clv_pct": p_fair / p_open - 1.0,
                    "clv_pct_devig_open": p_fair / q_open - 1.0,
                    "clv_goals": clv_goals,
                    "roi_open": float(roi_o), "roi_close": float(roi_c),
                    "push_open": bool(win_o == 0), "push_close": bool(win_c == 0)})
    return pd.DataFrame(out)


def boot_ci(days, vals, reps=2000):
    """Day-clustered bootstrap CI for the mean."""
    days = np.asarray(days)
    vals = np.asarray(vals, dtype=float)
    uniq = np.unique(days)
    by_day = {d: vals[days == d] for d in uniq}
    means = np.empty(reps)
    for r in range(reps):
        pick = rng.choice(uniq, size=len(uniq), replace=True)
        sample = np.concatenate([by_day[d] for d in pick])
        means[r] = sample.mean()
    return float(np.percentile(means, 2.5)), float(np.percentile(means, 97.5))


def summarize(g, idx, sides, label):
    if len(idx) == 0:
        return {"label": label, "n": 0}, pd.DataFrame()
    gr = grade_picks(g, idx, sides)
    sub = g.iloc[idx]
    lo, hi = boot_ci(sub.date.values, gr.clv_pct.values)
    lo2, hi2 = boot_ci(sub.date.values, gr.clv_pct_devig_open.values)
    res = {
        "label": label, "n": int(len(idx)),
        "clv_pct_mean": float(gr.clv_pct.mean()), "clv_pct_ci": [lo, hi],
        "clv_pct_devig_open_mean": float(gr.clv_pct_devig_open.mean()),
        "clv_pct_devig_open_ci": [lo2, hi2],
        "clv_goals_mean": float(gr.clv_goals.mean()),
        "roi_open_mean": float(gr.roi_open.mean()),
        "roi_close_mean": float(gr.roi_close.mean()),
        "push_open": int(gr.push_open.sum()), "push_close": int(gr.push_close.sum()),
        "per_season": {},
    }
    # per-season means
    tmp = pd.DataFrame({"season": sub.season.values, "clv": gr.clv_pct.values,
                        "clvg": gr.clv_goals.values, "roi_o": gr.roi_open.values})
    for s, t in tmp.groupby("season"):
        res["per_season"][s] = {"n": int(len(t)), "clv_pct": float(t.clv.mean()),
                                "clv_goals": float(t.clvg.mean()), "roi_open": float(t.roi_o.mean())}
    gr_out = gr.copy()
    gr_out["event_id"] = sub.event_id.values
    gr_out["season"] = sub.season.values
    gr_out["date"] = sub.date.values
    gr_out["side"] = np.where(np.asarray(sides) > 0, "over", "under")
    return res, gr_out


def goalie_classes(g):
    """Causal primary/backup starter class per game from the goalie box bank."""
    gb = pd.read_csv("/home/hatch/workspace/beezy/modeling-build1-cache/NHL/goalie_boxscores_master.csv")
    gb = gb[(gb.game_type == 2) & (gb.starter) & (gb.played)]
    starters = gb.groupby("game_id").apply(
        lambda x: {row.team_abbr: row.player_id for row in x.itertuples()}, include_groups=False)
    starts_so_far = {}  # (season, team) -> {player_id: starts}
    classes = {}
    for row in g.itertuples():
        st = starters.get(row.game_id, {})
        cell = []
        ok = True
        for team, is_home in ((row.home_api, True), (row.away_api, False)):
            pid = st.get(team)
            if pid is None:
                ok = False
                break
            hist = starts_so_far.get((row.season, team), {})
            primary = max(hist, key=hist.get) if hist else None
            cell.append("primary" if (primary is None or pid == primary) else "backup")
            hist[pid] = hist.get(pid, 0) + 1
            starts_so_far[(row.season, team)] = hist
        if not ok:
            classes[row.event_id] = "unknown"
        elif cell == ["primary", "primary"]:
            classes[row.event_id] = "both_primary"
        elif cell == ["backup", "backup"]:
            classes[row.event_id] = "both_backup"
        else:
            classes[row.event_id] = "one_backup"
    return classes


def main():
    g = pd.read_parquet(f"{BASE}/games.parquet")
    alias = {"SJ": "SJS", "TB": "TBL", "LA": "LAK", "NJ": "NJD", "CLB": "CBJ",
             "MON": "MTL", "WAS": "WSH", "UTAH": "UTA", "ARZ": "ARI", "CLM": "CBJ"}
    g["home_api"] = g.home.map(lambda a: alias.get(a, a))
    g["away_api"] = g.away.map(lambda a: alias.get(a, a))
    g = g.reset_index(drop=True)
    g = add_schedule_features(g)
    n_pre = len(g)
    g = g.dropna(subset=FEATS_BASE + ["open_line", "close_line"]).reset_index(drop=True)
    print(f"dropped {n_pre - len(g)} games with missing panel features; {len(g)} remain")

    seasons_sorted = sorted(g.season.unique())
    graded_seasons = seasons_sorted[2:]  # first two seasons are training-only
    results = {}

    for carry, tag in ((0.995, "carry995"), (0.95, "carry95_sens")):
        g["fair"] = compute_fairs(g, carry)
        g["gap"] = g.fair - g.open_line
        # --- Rule A: walk-forward movement OLS ---
        pick_idx, pick_side = [], []
        coefs = {}
        for s in graded_seasons:
            train = g[g.season < s]
            test = g[g.season == s]
            pred, coef = fit_predict(train, test)
            coefs[s] = {f: float(c) for f, c in zip(["intercept"] + FEATS, coef)}
            sel = np.abs(pred) >= THRESH
            for k, p in zip(test.index[sel], pred[sel]):
                pick_idx.append(k)
                pick_side.append(1 if p > 0 else -1)
        resA, picksA = summarize(g, np.array(pick_idx), np.array(pick_side), f"OLS rule {tag}")
        results[f"ruleA_{tag}"] = resA
        # placebos for rule A
        sides = np.array(pick_side)
        resOpp, _ = summarize(g, np.array(pick_idx), -sides, f"OLS opposite {tag}")
        rand_sides = rng.choice([-1, 1], size=len(sides))
        resRand, _ = summarize(g, np.array(pick_idx), rand_sides, f"OLS random {tag}")
        results[f"ruleA_{tag}_placebo_opposite"] = resOpp
        results[f"ruleA_{tag}_placebo_random"] = resRand
        # --- Rule B: bare gap rule on the same graded seasons ---
        test_all = g[g.season.isin(graded_seasons)]
        sel = test_all[np.abs(test_all.gap) >= THRESH]
        resB, picksB = summarize(g, sel.index.values, np.sign(sel.gap.values), f"gap rule {tag}")
        results[f"ruleB_{tag}"] = resB
        if tag == "carry995":
            picksA.to_parquet(f"{BASE}/picks_ruleA.parquet")
            picksB.to_parquet(f"{BASE}/picks_ruleB.parquet")
            results["ols_coefs"] = coefs
            g.to_parquet(f"{BASE}/games_with_fairs.parquet")

    # --- goalie extension on the primary (carry 0.995) pick sets ---
    classes = goalie_classes(g)
    ext = {}
    for name, pf in (("ruleA", f"{BASE}/picks_ruleA.parquet"), ("ruleB", f"{BASE}/picks_ruleB.parquet")):
        p = pd.read_parquet(pf)
        p["goalie_class"] = p.event_id.map(classes)
        ext[name] = {c: {"n": int(len(t)), "clv_pct": float(t.clv_pct.mean()),
                         "clv_goals": float(t.clv_goals.mean())}
                     for c, t in p.groupby("goalie_class")}
    results["goalie_extension"] = ext

    with open(f"{BASE}/replication_results.json", "w") as f:
        json.dump(results, f, indent=1)
    print(json.dumps(results, indent=1))


if __name__ == "__main__":
    main()
