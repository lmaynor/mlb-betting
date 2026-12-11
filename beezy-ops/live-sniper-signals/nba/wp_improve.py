#!/usr/bin/env python3
"""WP improvement pass (2026-11-29). WP ONLY -- no market prices.

Protocol (Rebounds improvement-build discipline):
  - The published 2025-26 read is SPENT. Candidates are developed and
    selected on 2024-25 as the inner out-of-sample: base configuration
    refit on 2022-23 + 2023-24 only, graded on 2024-25.
  - Only candidates that win on the inner window are kept. The single
    winning configuration is then refit on the full 2022-23 -> 2024-25
    window exactly as the v1 artifact was fit, and 2025-26 is read
    ONCE.
  - If no candidate wins inner, stand pat: v1 stands, no v2 artifact.

Candidates, in priority order:
  1. Rich on-floor lineup-strength features (beyond v1's rapm_diff).
  2. Per-player foul state derived from the events table.
  3. Mid-band home-bias recalibration: (a) recency-weighted isotonic,
     (b) Platt + home terms, (c) home interaction features.
  4. Endgame head (final 3:00 Q4/OT, |margin| <= 10), blended.

Run detached:  nohup ~/.build1-venv/bin/python wp_improve.py > wp_improve.log 2>&1 &
Results land incrementally in WP-IMPROVEMENTS.json.
"""
import glob
import json
import os
import time

import joblib
import numpy as np
import pandas as pd

import wp_model
from wp_model import FEATURES as BASE_FEATURES, PregameAnchor, build_states
from wp_eval import JUMP_END_REASONS, brier, grade_jumps, logloss
from wp_model_v2 import (FOUL_FEATURES, HOMEINT_FEATURES, LINEUP_FEATURES,
                         CALIBRATORS, IsoCalibrator, WPModelV2, blend_weight,
                         derive_ix, endgame_mask)

HERE = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = wp_model.DATA_DIR
RESULTS_PATH = os.path.join(HERE, "WP-IMPROVEMENTS.json")
CACHE_PATH = os.path.join(HERE, "wp_states_ext.parquet")
V2_PATH = os.path.join(HERE, "wp_model_artifact_v2.joblib")

V1_PUBLISHED = {"overall_ll": 0.4671, "band_ll": 0.6258,
                "q3q4_ll": 0.3509, "jumps_union_ll": 0.5791}

PERSONAL_FOUL_KINDS = {
    "shooting", "personal", "offensive", "loose_ball", "charge",
    "take", "flagrant_1", "flagrant_2", "clear_path", "away_from_play",
    "double_personal", "inbound",
}  # excludes technical + defense_3sec (team technicals; not personal)
# foul_kind == "other" is a mix: its "Transition Take" subtype rows are
# genuine personal (take) fouls, but its Flopping / Hanging Technical /
# Too Many Players / Bench rows are technicals that do NOT increment
# the feed's own (Pn) counter in the description. Verified 2026-11-29:
# clean-kind rows increment the (Pn) counter 99.97% of the time; the
# naive all-kinds count produced impossible 7- and 8-foul player-games.
OTHER_PERSONAL_SUBTYPES = {"Transition Take"}

RESULTS = {"protocol": {}, "inner": {}, "final": None}


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def save_results():
    with open(RESULTS_PATH, "w") as f:
        json.dump(RESULTS, f, indent=1, default=str)


# ================================================================ features

def _prior_dicts():
    priors = pd.read_parquet(
        os.path.join(DATA_DIR, "player_impact_priors.parquet"),
        columns=["player_id", "adj_rapm", "bpm", "o_rapm", "d_rapm",
                 "season", "applies_to_season_type"])
    dicts = {}
    for (season, stype), grp in priors.groupby(["season", "applies_to_season_type"]):
        dicts[(season, stype)] = {
            pid: (a, b, o, d) for pid, a, b, o, d in zip(
                grp["player_id"], grp["adj_rapm"], grp["bpm"],
                grp["o_rapm"], grp["d_rapm"])}
    return dicts


def _five_stats(players, d):
    """(mean adj, sum adj, max adj, min adj, mean bpm, mean o, mean d)
    over rated players in the five; NaNs when nobody is rated."""
    vals = [d[p] for p in players if p in d]
    if not vals:
        return (np.nan,) * 7
    arr = np.array(vals, dtype=float)
    return (float(arr[:, 0].mean()), float(arr[:, 0].sum()),
            float(arr[:, 0].max()), float(arr[:, 0].min()),
            float(arr[:, 1].mean()), float(arr[:, 2].mean()),
            float(arr[:, 3].mean()))


def add_lineup_features(states):
    poss = wp_model._load_possessions(DATA_DIR)[
        ["game_id", "poss_seq", "home_on_court", "away_on_court",
         "lineup_resolved"]]
    df = states.merge(poss, on=["game_id", "poss_seq"], how="left",
                      validate="one_to_one")
    dicts = _prior_dicts()
    cache = {}
    out = {c: np.full(len(df), np.nan) for c in LINEUP_FEATURES}
    seasons = df["season"].to_numpy()
    stypes = df["season_type"].to_numpy()
    off_home = df["offense_is_home"].to_numpy()
    home_arr = df["home_on_court"].to_numpy()
    away_arr = df["away_on_court"].to_numpy()
    for i in range(len(df)):
        h = tuple(int(x) for x in (home_arr[i] if home_arr[i] is not None else []))
        a = tuple(int(x) for x in (away_arr[i] if away_arr[i] is not None else []))
        key = (seasons[i], stypes[i], h, a)
        v = cache.get(key)
        if v is None:
            d = dicts.get((seasons[i], stypes[i]), {})
            hs = _five_stats(h, d)
            as_ = _five_stats(a, d)
            off = hs if off_home[i] == 1 else as_
            deff = as_ if off_home[i] == 1 else hs
            v = (hs[0], as_[0], hs[1] - as_[1], hs[4] - as_[4],
                 hs[5] - as_[5], hs[6] - as_[6], hs[2] - as_[2],
                 hs[3] - as_[3], off[0], deff[0])
            cache[key] = v
        for j, c in enumerate(LINEUP_FEATURES[:-1]):
            out[c][i] = v[j]
    out["lu_resolved"] = df["lineup_resolved"].fillna(False).astype(float).to_numpy()
    for c in LINEUP_FEATURES:
        df[c] = out[c]
    return df.drop(columns=["home_on_court", "away_on_court", "lineup_resolved"])


def add_foul_features(states):
    files = sorted(glob.glob(os.path.join(
        DATA_DIR, "events", "season=*", "season_type=*", "data.parquet")))
    cols = ["game_id", "event_seq", "event_type", "foul_kind",
            "event_subtype", "person_id", "possession_id"]
    ev = pd.concat([pd.read_parquet(f, columns=cols) for f in files],
                   ignore_index=True)
    # possession start thresholds: min event_seq among tagged events.
    # Fouls (incl. null-possession ones) count toward a state iff their
    # event_seq precedes the possession's first tagged event.
    tagged = ev[ev["possession_id"].notna()].copy()
    tagged["poss_seq_e"] = (tagged["possession_id"].astype("int64")
                            - tagged["game_id"].astype("int64") * 1000)
    thr = (tagged.groupby(["game_id", "poss_seq_e"])["event_seq"].min()
           .rename("thr").reset_index()
           .rename(columns={"poss_seq_e": "poss_seq"}))
    poss = wp_model._load_possessions(DATA_DIR)[
        ["game_id", "poss_seq", "home_on_court", "away_on_court"]]
    df = (states.merge(thr, on=["game_id", "poss_seq"], how="left")
          .merge(poss, on=["game_id", "poss_seq"], how="left",
                 validate="one_to_one"))

    fouls = ev[(ev["event_type"] == "FOUL")
               & (ev["person_id"] > 0)
               & (ev["foul_kind"].isin(PERSONAL_FOUL_KINDS)
                  | ((ev["foul_kind"] == "other")
                     & (ev["event_subtype"].isin(OTHER_PERSONAL_SUBTYPES))))]
    foul_seqs = {}
    for (gid, pid), grp in fouls.groupby(["game_id", "person_id"]):
        foul_seqs.setdefault(int(gid), {})[int(pid)] = np.sort(
            grp["event_seq"].to_numpy())
    max_per_player = fouls.groupby(["game_id", "person_id"]).size()
    log(f"foul derivation: {len(fouls)} personal fouls; "
        f"max fouls by one player in a game = {int(max_per_player.max())} "
        f"(>6 would signal a derivation error)")

    # stars: highest prior adj_rapm among each team's starters
    # (first possession's five) per game.
    dicts = _prior_dicts()
    first = (df.sort_values(["game_id", "poss_seq"])
             .groupby("game_id").head(1))
    stars = {}
    for _, r in first.iterrows():
        d = dicts.get((r["season"], r["season_type"]), {})

        def star(five):
            five = five if five is not None else []
            rated = [(d[int(p)][0], int(p)) for p in five
                     if int(p) in d]
            return max(rated)[1] if rated else None

        stars[int(r["game_id"])] = (star(r["home_on_court"]),
                                    star(r["away_on_court"]))

    out = {c: np.zeros(len(df)) for c in FOUL_FEATURES}
    df = df.reset_index(drop=True)
    empty = np.array([])
    for gid, grp in df.groupby("game_id", sort=False):
        grp = grp.sort_values("poss_seq")
        idx = grp.index.to_numpy()
        thrs = grp["thr"].to_numpy(dtype=float)
        finite = np.where(np.isfinite(thrs), thrs, np.nan)
        for i in range(len(finite) - 2, -1, -1):
            if np.isnan(finite[i]):
                finite[i] = finite[i + 1]
        gmax = np.nanmax(finite) if np.isfinite(finite).any() else 0.0
        finite = np.where(np.isfinite(finite), finite, gmax + 1e6)
        fseq = foul_seqs.get(int(gid), {})
        star_h, star_a = stars.get(int(gid), (None, None))
        home_arr = grp["home_on_court"].to_numpy()
        away_arr = grp["away_on_court"].to_numpy()
        for k, gi in enumerate(idx):
            home5 = [int(x) for x in (home_arr[k] if home_arr[k] is not None else [])]
            away5 = [int(x) for x in (away_arr[k] if away_arr[k] is not None else [])]
            t = finite[k]
            ch = np.array([np.searchsorted(fseq.get(p, empty), t, side="left")
                           for p in home5], dtype=float)
            ca = np.array([np.searchsorted(fseq.get(p, empty), t, side="left")
                           for p in away5], dtype=float)
            vals = {
                "foul_max_home": ch.max() if len(ch) else 0.0,
                "foul_max_away": ca.max() if len(ca) else 0.0,
                "foul_n4_home": float((ch >= 4).sum()),
                "foul_n4_away": float((ca >= 4).sum()),
                "foul_n5_home": float((ch >= 5).sum()),
                "foul_n5_away": float((ca >= 5).sum()),
                "foul_sum_home": ch.sum(),
                "foul_sum_away": ca.sum(),
                "star_fouls_home": float(np.searchsorted(
                    fseq.get(star_h, empty), t, side="left")) if star_h else 0.0,
                "star_fouls_away": float(np.searchsorted(
                    fseq.get(star_a, empty), t, side="left")) if star_a else 0.0,
                "star_on_home": float(star_h is not None and star_h in home5),
                "star_on_away": float(star_a is not None and star_a in away5),
            }
            vals["foul_max_diff"] = vals["foul_max_home"] - vals["foul_max_away"]
            vals["foul_n4_diff"] = vals["foul_n4_home"] - vals["foul_n4_away"]
            for c, v in vals.items():
                out[c][gi] = v
    for c in FOUL_FEATURES:
        df[c] = out[c]
    return df.drop(columns=["thr", "home_on_court", "away_on_court"])


def build_extended_states():
    if os.path.exists(CACHE_PATH):
        log("loading cached extended states")
        return pd.read_parquet(CACHE_PATH)
    t0 = time.time()
    states = build_states()
    log(f"base states built: {len(states)} rows in {time.time() - t0:.0f}s")
    states = add_lineup_features(states)
    log(f"lineup features added ({time.time() - t0:.0f}s)")
    states = add_foul_features(states)
    log(f"foul features added ({time.time() - t0:.0f}s)")
    states.to_parquet(CACHE_PATH)
    return states


# ================================================================ fitting

LGB_PARAMS = dict(objective="binary", learning_rate=0.03, num_leaves=63,
                  min_data_in_leaf=200, feature_fraction=0.9,
                  bagging_fraction=0.9, bagging_freq=5, verbose=-1,
                  seed=20261129)


def _fit_booster(train, es, feats):
    import lightgbm as lgb
    dtrain = lgb.Dataset(train[feats], label=train["y"])
    des = lgb.Dataset(es[feats], label=es["y"], reference=dtrain)
    booster = lgb.train(LGB_PARAMS, dtrain, num_boost_round=1500,
                        valid_sets=[des],
                        callbacks=[lgb.early_stopping(100, verbose=False)])
    return booster, booster.best_iteration


def fit_config(states, feats, pool_mask, calib_mask, calib_kind="isotonic",
               endgame=False):
    """Mirror of v1's LearnedWP.fit split discipline, parameterized:
    calib slice carved out of the pool; early stop on the latest 12%
    of the remaining pool games by date; booster on the rest."""
    pool = states[pool_mask]
    calib = pool[calib_mask.loc[pool.index]]
    rest = pool.drop(index=calib.index)
    game_dates = (rest.drop_duplicates("game_id")
                  [["game_id", "game_date"]].sort_values("game_date"))
    n_es = max(1, int(round(0.12 * len(game_dates))))
    es_games = set(game_dates["game_id"].iloc[-n_es:])
    train = rest[~rest["game_id"].isin(es_games)]
    es = rest[rest["game_id"].isin(es_games)]

    model = WPModelV2(feats, calibrator_kind=calib_kind)
    model.booster_, model.best_iter_ = _fit_booster(train, es, feats)
    raw_cal = model.booster_.predict(calib[feats],
                                     num_iteration=model.best_iter_)
    model.calibrator_ = CALIBRATORS[calib_kind]().fit(
        raw_cal, calib["y"].to_numpy(), states=calib)
    counts = {"train": int(len(train)), "es": int(len(es)),
              "calib": int(len(calib)), "best_iter": int(model.best_iter_)}

    if endgame:
        tr_m = endgame_mask(train)
        es_m = endgame_mask(es)
        cal_m = endgame_mask(calib)
        model.head_booster_, model.head_best_iter_ = _fit_booster(
            train[tr_m], es[es_m], feats)
        raw_h = model.head_booster_.predict(
            calib[cal_m][feats], num_iteration=model.head_best_iter_)
        model.head_calibrator_ = IsoCalibrator().fit(
            raw_h, calib[cal_m]["y"].to_numpy(), states=calib[cal_m])
        counts.update({"head_train": int(tr_m.sum()),
                       "head_calib": int(cal_m.sum()),
                       "head_best_iter": int(model.head_best_iter_)})
    model.fit_counts_ = counts
    return model


# ================================================================ grading

def midband_bias(y, p):
    """Signed gap (realized - predicted) in predicted-WP bins
    0.4-0.5 / 0.5-0.6 / 0.6-0.7 plus the n-weighted mean over
    [0.4, 0.7]. Positive = model under-rates the home team."""
    y = np.asarray(y, dtype=float)
    p = np.asarray(p, dtype=float)
    res = {}
    tot_n, tot_gap = 0, 0.0
    for lo, hi, name in [(0.4, 0.5, "b04_05"), (0.5, 0.6, "b05_06"),
                         (0.6, 0.7, "b06_07")]:
        m = (p >= lo) & (p < hi)
        n = int(m.sum())
        gap = float(y[m].mean() - p[m].mean()) if n else None
        res[name] = {"n": n, "signed_gap": round(gap, 4) if gap is not None else None}
        if n:
            tot_n += n
            tot_gap += n * gap
    res["weighted_0407"] = round(tot_gap / tot_n, 4) if tot_n else None
    return res


def build_jumps_v2(oos, model):
    """wp_eval.build_jumps with the candidate feature set: the pre
    frame carries the candidate features of the resolving possession
    (as-of its start) with clock/stern overridden to the end clock."""
    from wp_model import stern_wp
    o = oos.sort_values(["game_id", "poss_seq"]).reset_index(drop=True)
    nxt = o.shift(-1)
    same_game = nxt["game_id"] == o["game_id"]
    valid = (same_game
             & o["end_reason"].isin(JUMP_END_REASONS)
             & o["end_period"].isin([3, 4])
             & (o["period"] == o["end_period"])
             & (nxt["period"] == o["end_period"]))
    idx = np.where(valid.to_numpy())[0]
    if len(idx) == 0:
        return pd.DataFrame()
    cur = o.iloc[idx]
    fol = o.iloc[idx + 1]
    end_t = np.where(cur["end_period"].to_numpy() <= 4,
                     (4 - cur["end_period"].to_numpy()) * 720.0
                     + cur["end_clock_sec"].to_numpy(),
                     cur["end_clock_sec"].to_numpy())
    stern_pre = stern_wp(cur["margin"], end_t, cur["p_home"])
    stern_post = stern_wp(fol["margin"], end_t, fol["p_home"])
    pre = cur.copy()
    pre["clock_sec"] = cur["end_clock_sec"].to_numpy()
    pre["sec_rem_reg"] = np.where(
        cur["end_period"].to_numpy() <= 4,
        (4 - cur["end_period"].to_numpy()) * 720.0
        + cur["end_clock_sec"].to_numpy(), 0.0)
    pre["start_abs"] = (cur["start_abs"] + cur["duration_seconds"]).to_numpy()
    pre["stern_wp"] = stern_pre
    if any(c in model.features for c in HOMEINT_FEATURES):
        pre = derive_ix(pre)
    learned_pre = model.predict(pre)
    learned_post = model.predict(fol)
    return pd.DataFrame({
        "game_id": cur["game_id"].to_numpy(),
        "period": cur["end_period"].to_numpy(),
        "y": fol["y"].to_numpy(),
        "stern_dwp": stern_post - stern_pre,
        "learned_dwp": learned_post - learned_pre,
        "stern_post": stern_post,
        "learned_post": learned_post,
    })


def grade_config(test, model):
    y = test["y"].to_numpy()
    p = model.predict(test)
    stern = test["stern_wp"].to_numpy()
    out = {"n": int(len(test))}
    out["overall"] = {"ll": round(logloss(y, p), 4),
                      "brier": round(brier(y, p), 4)}
    band = (stern >= 0.15) & (stern <= 0.85)
    out["band_common"] = {"ll": round(logloss(y[band], p[band]), 4),
                          "brier": round(brier(y[band], p[band]), 4)}
    q34 = test["period"].isin([3, 4]).to_numpy()
    out["q3q4"] = {"ll": round(logloss(y[q34], p[q34]), 4),
                   "brier": round(brier(y[q34], p[q34]), 4)}
    cl = ((test["period"] == 4) & (test["margin"].abs() <= 5)).to_numpy()
    out["close_late"] = {"ll": round(logloss(y[cl], p[cl]), 4),
                         "brier": round(brier(y[cl], p[cl]), 4),
                         "n": int(cl.sum())}
    eg = endgame_mask(test)
    out["endgame"] = {"ll": round(logloss(y[eg], p[eg]), 4),
                      "brier": round(brier(y[eg], p[eg]), 4),
                      "n": int(eg.sum())}
    out["midband_bias"] = midband_bias(y, p)
    jumps = build_jumps_v2(test, model)
    jg = grade_jumps(jumps) if len(jumps) else {}
    out["jumps"] = {
        "union_post_ll": jg.get("union", {}).get("learned", {}).get("post_logloss"),
        "sternq_post_ll": jg.get("stern_qualifying", {}).get("learned", {}).get("post_logloss"),
        "n_events": int(len(jumps)),
    }
    return out


def stern_reference(test):
    y = test["y"].to_numpy()
    p = test["stern_wp"].to_numpy()
    band = (p >= 0.15) & (p <= 0.85)
    cl = ((test["period"] == 4) & (test["margin"].abs() <= 5)).to_numpy()
    return {"overall_ll": round(logloss(y, p), 4),
            "band_ll": round(logloss(y[band], p[band]), 4),
            "close_late_ll": round(logloss(y[cl], p[cl]), 4),
            "close_late_brier": round(brier(y[cl], p[cl]), 4),
            "midband_bias": midband_bias(y, p)}


def attach_anchor(states, pool_mask):
    """Fit the pregame anchor on pool games only; attach anchor_wp
    for every game. Mirrors wp_eval's anchor handling."""
    tmp = states.copy()
    tmp["split"] = np.where(pool_mask, "train", "hold")
    anchor = PregameAnchor().fit(tmp)
    game_frame = states.drop_duplicates("game_id")[
        ["game_id"] + PregameAnchor.GAME_FEATURES]
    by_game = pd.Series(anchor.predict_games(game_frame),
                        index=game_frame["game_id"].to_numpy())
    states = states.copy()
    states["anchor_wp"] = states["game_id"].map(by_game)
    return states, anchor


# ================================================================ main

def main():
    t_start = time.time()
    states = build_extended_states()
    dates = pd.to_datetime(states["game_date"])
    states["_date"] = dates

    # ---------------- inner development: fit 22-23+23-24, grade 24-25
    inner_pool = states["season"].isin(["2022-23", "2023-24"])
    inner_calib = inner_pool & (states["season"] == "2023-24") & (dates >= "2024-01-01")
    inner_test_mask = states["season"] == "2024-25"
    states, anchor_inner = attach_anchor(states, inner_pool)
    states = derive_ix(states)
    test_in = states[inner_test_mask]
    RESULTS["protocol"] = {
        "inner_pool_seasons": ["2022-23", "2023-24"],
        "inner_calib": "2023-24 games on/after 2024-01-01",
        "inner_test": "2024-25 (all)",
        "final_pool": "2022-23 + 2023-24 + 2024-25 (split=train)",
        "final_calib": "2024-25 games on/after 2025-01-01 (v1 rule)",
        "final_test": "2025-26 read once",
        "v1_published": V1_PUBLISHED,
    }
    RESULTS["inner"]["stern_reference"] = stern_reference(test_in)
    log(f"inner stern reference: {RESULTS['inner']['stern_reference']}")

    def run_inner(name, feats, calib_kind="isotonic", endgame=False):
        t0 = time.time()
        model = fit_config(states, feats, inner_pool, inner_calib,
                           calib_kind=calib_kind, endgame=endgame)
        g = grade_config(test_in, model)
        g["fit_counts"] = model.fit_counts_
        g["calib_kind"] = calib_kind
        g["features"] = feats
        RESULTS["inner"][name] = g
        save_results()
        log(f"inner {name}: overall LL {g['overall']['ll']} "
            f"band {g['band_common']['ll']} q3q4 {g['q3q4']['ll']} "
            f"closeLL {g['close_late']['ll']} closeBrier {g['close_late']['brier']} "
            f"bias0506 {g['midband_bias']['b05_06']['signed_gap']} "
            f"jumps {g['jumps']['union_post_ll']} ({time.time() - t0:.0f}s)")
        return g

    base = run_inner("base", BASE_FEATURES)
    g_lineup = run_inner("cand1_lineup", BASE_FEATURES + LINEUP_FEATURES)
    g_foul = run_inner("cand2_foul", BASE_FEATURES + FOUL_FEATURES)
    g_3a = run_inner("cand3a_recency_isotonic", BASE_FEATURES,
                     calib_kind="isotonic_recency")
    g_3b = run_inner("cand3b_platt_terms", BASE_FEATURES,
                     calib_kind="platt_terms")
    g_3c = run_inner("cand3c_home_interactions",
                     BASE_FEATURES + HOMEINT_FEATURES)
    g_eg = run_inner("cand4_endgame", BASE_FEATURES, endgame=True)

    # ---------------- selection (criteria fixed in the memo)
    b = base
    keep_lineup = (g_lineup["overall"]["ll"] <= b["overall"]["ll"] - 0.0005
                   and g_lineup["band_common"]["ll"] <= b["band_common"]["ll"] + 0.0005)
    keep_foul = ((g_foul["close_late"]["ll"] <= b["close_late"]["ll"] - 0.0005
                  or g_foul["close_late"]["brier"] <= b["close_late"]["brier"] - 0.0005)
                 and g_foul["overall"]["ll"] <= b["overall"]["ll"] + 0.0005)
    cand3 = {}
    for name, g in [("3a", g_3a), ("3b", g_3b), ("3c", g_3c)]:
        bias = abs(g["midband_bias"]["b05_06"]["signed_gap"])
        qualifies = (bias < 0.02
                     and g["overall"]["ll"] <= b["overall"]["ll"] + 0.0005
                     and g["band_common"]["ll"] <= b["band_common"]["ll"] + 0.0005)
        cand3[name] = (qualifies, bias, g["overall"]["ll"])
    qualifying3 = [n for n, (q, _, _) in cand3.items() if q]
    keep_3 = (min(qualifying3, key=lambda n: (cand3[n][1], cand3[n][2]))
              if qualifying3 else None)
    keep_endgame = (g_eg["endgame"]["ll"] <= b["endgame"]["ll"] - 0.002
                    and g_eg["overall"]["ll"] <= b["overall"]["ll"] + 0.0005)
    selection = {"keep_lineup": bool(keep_lineup), "keep_foul": bool(keep_foul),
                 "keep_3": keep_3, "cand3_detail": {k: {"qualifies": v[0],
                 "abs_bias_0506": v[1], "overall_ll": v[2]} for k, v in cand3.items()},
                 "keep_endgame": bool(keep_endgame)}
    RESULTS["selection"] = selection
    save_results()
    log(f"selection: {selection}")

    winners = []
    if keep_lineup:
        winners.append("lineup")
    if keep_foul:
        winners.append("foul")
    if keep_3:
        winners.append(f"home_bias_{keep_3}")
    if keep_endgame:
        winners.append("endgame")
    if not winners:
        RESULTS["verdict"] = "stand_pat_no_inner_winners"
        save_results()
        log("NO inner winners -> stand pat, v1 stands, no final read.")
        return

    def combined_spec(drop=()):
        feats = list(BASE_FEATURES)
        if keep_lineup and "lineup" not in drop:
            feats += LINEUP_FEATURES
        if keep_foul and "foul" not in drop:
            feats += FOUL_FEATURES
        if keep_3 == "3c" and "homeint" not in drop:
            feats += HOMEINT_FEATURES
        calib = "isotonic"
        if keep_3 == "3a":
            calib = "isotonic_recency"
        elif keep_3 == "3b":
            calib = "platt_terms"
        eg = keep_endgame and "endgame" not in drop
        return feats, calib, eg

    feats_c, calib_c, eg_c = combined_spec()
    g_comb = run_inner("combined", feats_c, calib_kind=calib_c, endgame=eg_c)
    if g_comb["overall"]["ll"] > b["overall"]["ll"]:
        # greedy fallback: drop winners in reverse priority order
        log("combined worse than inner base; greedy fallback")
        drop_order = ["endgame", "foul", "lineup", "homeint"]
        dropped = []
        for d in drop_order:
            if (d == "endgame" and not keep_endgame) or \
               (d == "foul" and not keep_foul) or \
               (d == "lineup" and not keep_lineup) or \
               (d == "homeint" and keep_3 != "3c"):
                continue
            dropped.append(d)
            feats_c, calib_c, eg_c = combined_spec(drop=tuple(dropped))
            if keep_3 in ("3a", "3b"):
                pass  # calib winners are not droppable features
            g_try = run_inner(f"combined_drop_{'_'.join(dropped)}",
                              feats_c, calib_kind=calib_c, endgame=eg_c)
            if g_try["overall"]["ll"] <= b["overall"]["ll"]:
                g_comb = g_try
                break
        else:
            # last resort: the single best individual winner config
            indiv = {"lineup": g_lineup, "foul": g_foul,
                     "3a": g_3a, "3b": g_3b, "3c": g_3c, "endgame": g_eg}
            cands = {}
            if keep_lineup:
                cands["lineup"] = (BASE_FEATURES + LINEUP_FEATURES, "isotonic", False)
            if keep_foul:
                cands["foul"] = (BASE_FEATURES + FOUL_FEATURES, "isotonic", False)
            if keep_3 == "3a":
                cands["3a"] = (BASE_FEATURES, "isotonic_recency", False)
            if keep_3 == "3b":
                cands["3b"] = (BASE_FEATURES, "platt_terms", False)
            if keep_3 == "3c":
                cands["3c"] = (BASE_FEATURES + HOMEINT_FEATURES, "isotonic", False)
            if keep_endgame:
                cands["endgame"] = (BASE_FEATURES, "isotonic", True)
            best_name = min(cands, key=lambda n: indiv[
                {"lineup": "lineup", "foul": "foul", "3a": "3a", "3b": "3b",
                 "3c": "3c", "endgame": "endgame"}[n]]["overall"]["ll"])
            feats_c, calib_c, eg_c = cands[best_name]
            g_comb = indiv[{"lineup": "lineup", "foul": "foul", "3a": "3a",
                            "3b": "3b", "3c": "3c",
                            "endgame": "endgame"}[best_name]]
            RESULTS["selection"]["fallback_single_winner"] = best_name
            log(f"fallback to single best winner: {best_name}")
    if g_comb["overall"]["ll"] > b["overall"]["ll"]:
        RESULTS["selection"]["final_config"] = None
        RESULTS["verdict"] = "stand_pat_combined_not_better_than_inner_base"
        save_results()
        log("combined config does not beat the inner base -> stand pat, "
            "v1 stands, no final read.")
        return
    RESULTS["selection"]["final_config"] = {
        "features": feats_c, "calib_kind": calib_c, "endgame": eg_c,
        "inner_overall_ll": g_comb["overall"]["ll"]}
    save_results()

    # ---------------- final: refit full window, read 2025-26 ONCE
    full_pool = states["split"] == "train"
    full_calib = full_pool & (states["season"] == "2024-25") & (dates >= "2025-01-01")
    states, anchor_full = attach_anchor(states, full_pool)
    states = derive_ix(states)
    test_out = states[states["split"] == "oos"]
    model_f = fit_config(states, feats_c, full_pool, full_calib,
                         calib_kind=calib_c, endgame=eg_c)
    g_fin = grade_config(test_out, model_f)
    g_fin["fit_counts"] = model_f.fit_counts_
    win = (g_fin["overall"]["ll"] < V1_PUBLISHED["overall_ll"]
           and g_fin["band_common"]["ll"] <= V1_PUBLISHED["band_ll"] + 0.001)
    RESULTS["final"] = {"grade": g_fin, "beats_v1": bool(win),
                        "v1_published": V1_PUBLISHED}
    save_results()
    log(f"FINAL 2025-26 read: overall LL {g_fin['overall']['ll']} "
        f"(v1 0.4671), band {g_fin['band_common']['ll']} (v1 0.6258), "
        f"q3q4 {g_fin['q3q4']['ll']} (v1 0.3509), "
        f"jumps {g_fin['jumps']['union_post_ll']} (v1 0.5791), win={win}")
    if win:
        meta = {"lane": "wp improvement pass 2026-11-29",
                "config": RESULTS["selection"]["final_config"],
                "fit_counts": model_f.fit_counts_,
                "final_grade": g_fin, "v1_published": V1_PUBLISHED,
                "note": "v2 supersedes v1 as the Dec 2-4 engine core. "
                        "Load via wp_model_v2.load_v2(); predict with "
                        "learned.predict(states) on frames carrying the "
                        "v2 feature columns (wp_improve.build_extended_states "
                        "+ anchor_wp from the stored anchor)."}
        wp_model.save_artifact(V2_PATH, anchor_full, model_f, meta)
        RESULTS["verdict"] = "v2_shipped"
        log(f"v2 artifact saved to {V2_PATH}")
    else:
        RESULTS["verdict"] = "final_read_did_not_beat_v1_stand_pat"
        log("final read did not beat v1 -> stand pat, no v2 artifact")
    save_results()
    log(f"done in {time.time() - t_start:.0f}s")


if __name__ == "__main__":
    main()
