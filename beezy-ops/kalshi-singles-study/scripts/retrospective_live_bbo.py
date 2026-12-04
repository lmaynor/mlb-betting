#!/usr/bin/env python3
"""Amendment N1 Primary Retrospective Join: Synchronized Live Top-of-Book BBO.

Joins banked live orderbook snapshots:
  - Kalshi/probe/ (Nov 22-23, 2026: KXNBAREB, KXNBAPTS, KXNBA3PT, KXNBAGAME, KXNBASPREAD, KXNBATOTAL)
  - Kalshi/probe_saves/ (Nov 25, 2026: KXNHLSAVE)
against:
  - Strictly as-of-open Build 1 close predictors (frozen fit <= 2025-07-31)
  - Served MOD-02 outcome blend (Autopilot shadow_ledger + OpenAsofOutcomeEngine)
  - OPS-20 Lane 2 NHL saves bank (~/workspace/ops20-wf-bank)
  - Concurrent sportsbook lines (BettingPros Nov 22-25) & sharp closes
Grades executable Take EV (net of 0.07*P*(1-P)), Make EV (0c actual / 0.44c stress),
BBO vs sharp lead/lag, and descriptive lag ratio (explicitly demoted per N1).
"""
from __future__ import annotations

import json
import math
import re
import sys
import unicodedata
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd
from scipy import stats
from scipy.optimize import minimize_scalar

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")
from mlb_core.odds.utils import american_to_implied_prob, devig_two_way
from modeling.build1.consensus_open import OPEN_CONSENSUS_FEATURES
from modeling.build1.datasets import CLIP
from modeling.build1.library_io import DEFAULT_CACHE_DIR
from modeling.build1.line_move_pairs import build_line_move_train_mask
from modeling.build1.models import (
    NBA_OUTSIDE_FEATURES,
    SHARED_OPEN_FEATURES,
    DesignPreprocessor,
    WeightedOffsetGLM,
    _add_open_kind_flags,
    attach_close_target,
    compute_sample_weights,
    fit_line_shift_scale,
)
from modeling.build1.nba_dataset_builder import select_open_consensus_window
from modeling.build1.rebounds_hardening import apply_side_aware_rule

DATA_DIR = Path("/home/hatch/workspace/beezy/kalshi-singles-study/data")
OUT_DIR = Path("/home/hatch/workspace/beezy/kalshi-singles-study/outputs")
OUT_DIR.mkdir(parents=True, exist_ok=True)
_ND = NormalDist()

# Calibrated conversion parameters from Step 3 (audit_settlement_and_conversion.py)
CONV_PARAMS = {
    "rebounds": {"kind": "count", "r": 16.0, "cv": None},
    "threes": {"kind": "count", "r": 12.0, "cv": None},
    "assists": {"kind": "count", "r": 25.0, "cv": None},
    "blocks": {"kind": "count", "r": 10.0, "cv": None},
    "steals": {"kind": "count", "r": 1e6, "cv": None},
    "points": {"kind": "normal", "r": None, "cv": 0.33},
    "points-assists-rebounds": {"kind": "normal", "r": None, "cv": 0.28},
}


def norm_name(s: str) -> str:
    raw = unicodedata.normalize("NFKD", str(s or ""))
    no_marks = "".join(c for c in raw if not unicodedata.combining(c))
    # Collapse single-letter initials like P.J. -> PJ
    no_marks = re.sub(r"\b([A-Za-z])\.([A-Za-z])\.", r"\1\2", no_marks)
    s_clean = re.sub(r"[^a-z0-9 ]+", " ", no_marks.lower()).strip()
    parts = s_clean.split()
    if parts and parts[-1] in {"jr", "sr", "ii", "iii", "iv"}:
        parts = parts[:-1]
    return " ".join(parts)


def taker_fee(p: float, mult: float = 1.0) -> float:
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return math.ceil(mult * 0.07 * p * (1.0 - p) * 10000.0 - 1e-9) / 10000.0


def maker_fee(p: float, mult: float = 1.0) -> float:
    if p <= 0.0 or p >= 1.0:
        return 0.0
    return math.ceil(mult * 0.0175 * p * (1.0 - p) * 100.0 - 1e-9) / 100.0


def nb_sf(n: int, m: float, r: float) -> float:
    if n <= 0:
        return 1.0
    if r >= 1e5:
        return float(stats.poisson.sf(n - 1, m))
    return float(stats.nbinom.sf(n - 1, r, r / (r + m)))


_CONV_CACHE: dict[tuple, float] = {}


def reprice_prob(x0: float, p0: float, xt: float, stat: str) -> float:
    if abs(x0 - xt) < 1e-6:
        return float(np.clip(p0, 0.01, 0.99))
    cfg = CONV_PARAMS[stat]
    if cfg["kind"] == "normal":
        sd = cfg["cv"] * max(x0, 1.0)
        mu = x0 + sd * _ND.inv_cdf(float(np.clip(p0, 0.01, 0.99)))
        return float(np.clip(1.0 - _ND.cdf((xt - mu) / sd), 0.01, 0.99))
    key = (stat, round(x0, 2), round(p0, 4), round(xt, 2))
    if key in _CONV_CACHE:
        return _CONV_CACHE[key]
    r = cfg["r"]
    n0 = int(math.floor(x0)) + 1
    p0c = float(np.clip(p0, 0.01, 0.99))
    lo, hi = 0.05, max(5.0, n0 * 4.0)
    while nb_sf(n0, hi, r) < p0c and hi < 500.0:
        hi *= 2.0
    m = float(minimize_scalar(lambda mv: (nb_sf(n0, mv, r) - p0c) ** 2, bounds=(lo, hi), method="bounded").x)
    nt = int(math.floor(xt)) + 1
    res = float(np.clip(nb_sf(nt, m, r), 0.01, 0.99))
    _CONV_CACHE[key] = res
    return res


def fit_score_nba_family(stat: str, variant: str, imp_json: dict) -> pd.DataFrame:
    """Train frozen Build 1 GLM on <= 2025-07-31 and score >= 2026-11-01."""
    ser = f"nba/props/{stat}"
    slug = f"nba_props_{stat}"
    df = pd.read_parquet(DEFAULT_CACHE_DIR / f"joined_imp_{slug}.parquet")
    f2_cfg = imp_json["fold2_results"][ser][variant]
    hp = f2_cfg["hp"]
    train_scope = f2_cfg["train_scope"]
    min_n = int(f2_cfg["min_n_close_at_open"])

    if variant in ("PLUS_A", "STACK"):
        df = select_open_consensus_window(df, 15)
        feats = SHARED_OPEN_FEATURES + NBA_OUTSIDE_FEATURES + OPEN_CONSENSUS_FEATURES
    else:
        feats = SHARED_OPEN_FEATURES + NBA_OUTSIDE_FEATURES

    d = _add_open_kind_flags(df)
    dates = d["date"].astype(str).str[:10]
    tr = d[(dates <= "2025-07-31") & d["passes_train_depth"]].copy()
    tr = tr.loc[build_line_move_train_mask(tr, train_scope)].copy()
    ev = d[dates >= "2026-11-01"].copy()

    beta = fit_line_shift_scale(tr)
    y_tr = attach_close_target(tr, beta, min_n_close_at_open=min_n).to_numpy(float)
    prep = DesignPreprocessor.fit(tr, feats)
    X_tr, is_bk = prep.transform_glm(tr)
    X_ev, _ = prep.transform_glm(ev)
    w_tr = compute_sample_weights(tr, str(tr["date"].max()), float(hp["half_life"]))
    pen = np.where(is_bk, float(hp["lam_book"]), float(hp["lam_main"]))
    mdl = WeightedOffsetGLM(pen).fit(X_tr, y_tr, tr["z_open"].to_numpy(float), w_tr)
    ev["p_model"] = mdl.predict(X_ev, ev["z_open"].to_numpy(float))

    if stat == "rebounds" and variant == "STACK":
        fire, bet_over = apply_side_aware_rule(ev, "p_model", over_thr=0.0075, under_thr=0.020, max_edge=0.08)
        ev["fires_stack_e"] = fire
        ev["fire_side"] = np.where(bet_over, "OVER", "UNDER")
    else:
        edge = ev["p_model"] - ev["p_open"]
        ev["fires_stack_e"] = edge.abs() >= 0.01
        ev["fire_side"] = np.where(edge >= 0, "OVER", "UNDER")
    return ev


def build_bp_sharp_panel(stat: str, dates: list[str]) -> pd.DataFrame:
    """Load Nov 22-23 BettingPros quotes for sharp books (Novig, ProphetX, DraftKings, FanDuel, Caesars, Kalshi)."""
    dfs = []
    for dt in dates:
        p = DATA_DIR / f"bp_nba_{stat}_{dt}.parquet"
        if p.exists():
            dfs.append(pd.read_parquet(p))
    if not dfs:
        return pd.DataFrame()
    raw = pd.concat(dfs, ignore_index=True)
    raw = raw[raw["book"].isin(["Novig", "ProphetX", "DraftKings", "FanDuel", "Caesars", "Kalshi"])].copy()
    raw["player_norm"] = raw["player"].map(norm_name)
    raw["side_n"] = raw["side"].astype(str).str.lower().str.strip()
    raw["odds"] = pd.to_numeric(raw["odds"], errors="coerce")
    raw["line"] = pd.to_numeric(raw["line"], errors="coerce")
    raw["upd_utc"] = pd.to_datetime(raw["updated"], utc=True, errors="coerce", format="mixed")
    raw = raw[raw["odds"].notna() & raw["line"].notna() & (raw["odds"].abs() >= 100)].copy()
    # Pivot over/under per (date, player_norm, book, line)
    ov = raw[raw["side_n"] == "over"].drop_duplicates(["date", "player_norm", "book", "line"], keep="last")
    un = raw[raw["side_n"] == "under"].drop_duplicates(["date", "player_norm", "book", "line"], keep="last")
    m = ov.merge(
        un[["date", "player_norm", "book", "line", "odds", "upd_utc"]],
        on=["date", "player_norm", "book", "line"],
        suffixes=("_o", "_u"),
    )
    fairs = []
    for oo, ou in zip(m["odds_o"], m["odds_u"]):
        po, pu = american_to_implied_prob(oo), american_to_implied_prob(ou)
        fa, _ = devig_two_way(po, pu, method="shin")
        fairs.append(fa)
    m["p_book_fair"] = fairs
    m["book_upd_utc"] = m[["upd_utc_o", "upd_utc_u"]].max(axis=1)
    return m[["date", "player_norm", "book", "line", "p_book_fair", "book_upd_utc"]].copy()


def summarize_bbo_ev(df: pd.DataFrame, fair_col: str, close_col: str, label: str, has_maker_fee: bool = False) -> dict:
    if len(df) == 0:
        return {"label": label, "n_snaps": 0}
    # Take YES when fair > ask + taker_fee(ask), Take NO when (1-fair) > (1-bid) + taker_fee(1-bid)
    ask = df["best_ask"].to_numpy(float)
    bid = df["best_bid"].to_numpy(float)
    fair = df[fair_col].to_numpy(float)
    close = df[close_col].to_numpy(float)
    y_act = df["y_actual"].to_numpy(float) if "y_actual" in df.columns else None
    ask_sz = df["ask_size_contracts"].fillna(0.0).to_numpy(float)
    bid_sz = df["bid_size_contracts"].fillna(0.0).to_numpy(float)

    yes_ok = np.isfinite(ask) & (ask > 0.01) & (ask < 0.99) & (ask_sz >= 1.0)
    no_ok = np.isfinite(bid) & (bid > 0.01) & (bid < 0.99) & (bid_sz >= 1.0)

    tf_yes = np.array([taker_fee(p) if np.isfinite(p) else np.nan for p in ask])
    tf_no = np.array([taker_fee(1.0 - p) if np.isfinite(p) else np.nan for p in bid])

    edge_yes = np.where(yes_ok, fair - ask - tf_yes, -999.0)
    edge_no = np.where(no_ok, (1.0 - fair) - (1.0 - bid) - tf_no, -999.0)

    take_yes = edge_yes >= np.maximum(edge_no, 0.005)  # >= 0.5c net edge threshold
    take_no = (~take_yes) & (edge_no >= 0.005)
    take_any = take_yes | take_no

    # Evaluate at 0.5c, 1.0c, 2.0c net edge thresholds
    res = {"label": label, "n_snaps": int(len(df)), "n_contracts": int(df["ticker"].nunique())}
    for thr_c in (0.5, 1.0, 2.0):
        thr = thr_c / 100.0
        ty = yes_ok & (edge_yes >= edge_no) & (edge_yes >= thr)
        tn = no_ok & (edge_no > edge_yes) & (edge_no >= thr)
        ta = ty | tn
        if not ta.any():
            res[f"take_{thr_c}c"] = {"n_snaps": 0, "n_tickers": 0}
            continue
        cost = np.where(ty[ta], ask[ta], 1.0 - bid[ta])
        fee = np.where(ty[ta], tf_yes[ta], tf_no[ta])
        clv_vs_close = np.where(ty[ta], close[ta] - ask[ta] - tf_yes[ta], (1.0 - close[ta]) - (1.0 - bid[ta]) - tf_no[ta])
        sz = np.where(ty[ta], ask_sz[ta], bid_sz[ta])
        # Size-weighted (cap at 25 contracts per snapshot so huge outlier doesn't dominate)
        w = np.minimum(sz, 25.0)
        d = {
            "n_snaps": int(ta.sum()),
            "n_tickers": int(df.loc[ta, "ticker"].nunique()),
            "mean_pred_edge_c": round(float(np.mean(np.where(ty[ta], edge_yes[ta], edge_no[ta])) * 100.0), 3),
            "ev_vs_close_ew_c": round(float(np.mean(clv_vs_close) * 100.0), 3),
            "ev_vs_close_sw_c": round(float(np.average(clv_vs_close, weights=w) * 100.0), 3),
            "median_touch_contracts": round(float(np.median(sz)), 1),
        }
        if y_act is not None:
            real_pnl = np.where(ty[ta], y_act[ta] - ask[ta] - tf_yes[ta], (1.0 - y_act[ta]) - (1.0 - bid[ta]) - tf_no[ta])
            d["realized_ew_c"] = round(float(np.mean(real_pnl) * 100.0), 3)
            d["realized_sw_c"] = round(float(np.average(real_pnl, weights=w) * 100.0), 3)
        res[f"take_{thr_c}c"] = d

    # Also evaluate wide-spread (>=5c) edge-only resting quote price vs sharp close
    both_ok = yes_ok & no_ok & ((ask - bid) >= 0.0499)
    if both_ok.any():
        quote_bid = np.round(bid[both_ok] + 0.01, 2)
        quote_ask = np.round(ask[both_ok] - 0.01, 2)
        f_b = fair[both_ok]
        c_b = close[both_ok]
        # Post on whichever side has net positive EV vs model fair
        ev_post_yes = f_b - quote_bid
        ev_post_no = (1.0 - f_b) - (1.0 - quote_ask)
        post_yes = (ev_post_yes >= ev_post_no) & (ev_post_yes >= 0.005)
        post_no = (~post_yes) & (ev_post_no >= 0.005)
        post_any = post_yes | post_no
        if post_any.any():
            px = np.where(post_yes[post_any], quote_bid[post_any], 1.0 - quote_ask[post_any])
            c_side = np.where(post_yes[post_any], c_b[post_any], 1.0 - c_b[post_any])
            mk_stress = np.array([maker_fee(p) for p in px])
            mk_actual = mk_stress if has_maker_fee else np.zeros_like(mk_stress)
            res["wide_5c_post"] = {
                "n_wide_snaps": int(both_ok.sum()),
                "n_edge_quote_snaps": int(post_any.sum()),
                "n_tickers": int(df.loc[both_ok].loc[post_any, "ticker"].nunique()),
                "theo_clv_vs_close_actual_fee_c": round(float(np.mean(c_side - px - mk_actual) * 100.0), 3),
                "theo_clv_vs_close_stress_044c": round(float(np.mean(c_side - px - mk_stress) * 100.0), 3),
            }
    return res


def run_nba_probe(imp_json: dict) -> dict:
    probe = pd.read_parquet(DATA_DIR / "kalshi_probe_nov22_23.parquet")
    probe = probe[probe["in_window"] == True].copy()
    xw = pd.read_csv("/home/hatch/workspace/mlb-betting-modeling/docs/analysis/modeling_build1/crosswalk_nba.csv")
    xw["player_norm"] = xw["bp_name"].map(norm_name)
    sl = pd.read_parquet(DATA_DIR / "autopilot_shadow_ledger_nov.parquet")

    # Parse probe date, player, strike
    dt_s = probe["event_ticker"].str.extract(r"-(\d{2}[A-Z]{3}\d{2})")[0]
    probe["date"] = pd.to_datetime(dt_s, format="%y%b%d").dt.strftime("%Y-%m-%d")
    probe["ts_utc"] = pd.to_datetime(probe["sample_ts_utc"], utc=True)

    out = {}
    ser_map = {
        "KXNBAREB": ("rebounds", "STACK", r"^(.+?):\s*(\d+)\+\s*rebounds$"),
        "KXNBAPTS": ("points", "BASE", r"^(.+?):\s*(\d+)\+\s*points$"),
        "KXNBA3PT": ("threes", "PLUS_B", r"^(.+?):\s*(\d+)\+\s*three"),
    }
    for kser, (stat, var, pat) in ser_map.items():
        sub = probe[probe["series"] == kser].copy()
        ex = sub["market_title"].str.extract(pat)
        sub["player_raw"] = ex[0]
        sub["n_line"] = pd.to_numeric(ex[1], errors="coerce")
        sub = sub[sub["player_raw"].notna() & sub["n_line"].notna()].copy()
        sub["floor_strike"] = sub["n_line"] - 0.5
        sub["player_norm"] = sub["player_raw"].map(norm_name)

        # Score frozen close predictor
        ev = fit_score_nba_family(stat, var, imp_json)
        ev = ev[ev["date"].isin(["2026-11-22", "2026-11-23"])].merge(
            xw[["bp_player_id", "player_norm"]].drop_duplicates("bp_player_id"),
            on="bp_player_id",
            how="inner",
        )
        ev["open_upd_dt"] = pd.to_datetime(ev["open_upd_utc"], utc=True)

        joined = sub.merge(
            ev[["date", "player_norm", "open_line", "close_modal_line", "p_open", "p_close_modal", "p_model", "open_upd_dt", "sched_utc", "actual", "is_dnp", "fires_stack_e", "fire_side"]],
            on=["date", "player_norm"],
            how="inner",
        )
        # Strict open-as-of AND strict TRUE PREGAME filter (using BettingPros sched_utc, NOT Kalshi occurrence_datetime which is tipoff+3h/5h!)
        joined["sched_dt"] = pd.to_datetime(joined["sched_utc"], utc=True)
        joined = joined[
            (joined["ts_utc"] >= joined["open_upd_dt"])
            & (joined["ts_utc"] <= joined["sched_dt"] - pd.Timedelta(minutes=15))
            & (joined["ts_utc"] >= joined["sched_dt"] - pd.Timedelta(hours=6))
        ].copy()
        joined["diff_from_open"] = (joined["floor_strike"] - joined["open_line"]).round(2)
        joined["is_exact_strike"] = joined["diff_from_open"].abs() < 0.1
        # Keep contracts within 1 step of open_line (rebounds <=2, points <=5, threes <=1)
        max_step = 2.1 if stat == "rebounds" else (5.1 if stat == "points" else 1.1)
        joined = joined[joined["diff_from_open"].abs() <= max_step].copy()

        joined["p_open_k"] = [reprice_prob(x0, p0, xt, stat) for x0, p0, xt in zip(joined["open_line"], joined["p_open"], joined["floor_strike"])]
        joined["p_model_k"] = [reprice_prob(x0, pm, xt, stat) for x0, pm, xt in zip(joined["open_line"], joined["p_model"], joined["floor_strike"])]
        joined["p_close_k"] = [reprice_prob(xc, pc, xt, stat) for xc, pc, xt in zip(joined["close_modal_line"], joined["p_close_modal"], joined["floor_strike"])]
        joined["y_actual"] = (joined["actual"] > joined["floor_strike"]).astype(float)

        # Attach concurrent sharp sportsbook quote from BettingPros Nov 22-23
        bp_sharp = build_bp_sharp_panel(stat, ["2026-11-22", "2026-11-23"])
        if len(bp_sharp):
            # Prefer Novig/ProphetX, else DraftKings/FanDuel
            sharp_pref = bp_sharp[bp_sharp["book"].isin(["Novig", "ProphetX", "DraftKings", "FanDuel"])].copy()
            # Aggregate median fair per (date, player_norm, line)
            sharp_agg = sharp_pref.groupby(["date", "player_norm", "line"], as_index=False).agg(
                p_sharp=("p_book_fair", "median"),
                sharp_upd_utc=("book_upd_utc", "max"),
            )
            # Match closest line
            joined = joined.merge(sharp_agg, left_on=["date", "player_norm", "open_line"], right_on=["date", "player_norm", "line"], how="left")
            joined["p_sharp_k"] = [
                reprice_prob(x0, ps, xt, stat) if np.isfinite(ps) else np.nan
                for x0, ps, xt in zip(joined["open_line"], joined["p_sharp"], joined["floor_strike"])
            ]
        else:
            joined["p_sharp_k"] = np.nan

        # Descriptive Lag Ratio (only when |p_close_k - p_open_k| >= 0.02 and two-sided)
        two_s = joined["best_bid"].notna() & joined["best_ask"].notna() & (joined["best_bid"] > 0.01) & (joined["best_ask"] < 0.99)
        move = joined["p_close_k"] - joined["p_open_k"]
        lag_df = joined[two_s & (move.abs() >= 0.02)].copy()
        mid = 0.5 * (lag_df["best_bid"] + lag_df["best_ask"])
        lag_ratio = ((mid - lag_df["p_open_k"]) / (lag_df["p_close_k"] - lag_df["p_open_k"])).clip(-2.0, 3.0)

        # BBO vs sharp lead/lag: compare Kalshi mid vs p_sharp_k and p_close_k vs p_open_k
        bbo_vs_close_mae_c = float(np.mean(np.abs(0.5 * (joined.loc[two_s, "best_bid"] + joined.loc[two_s, "best_ask"]) - joined.loc[two_s, "p_close_k"])) * 100.0) if two_s.any() else None
        bbo_vs_open_mae_c = float(np.mean(np.abs(0.5 * (joined.loc[two_s, "best_bid"] + joined.loc[two_s, "best_ask"]) - joined.loc[two_s, "p_open_k"])) * 100.0) if two_s.any() else None

        # Also check MOD-02 served shadow_ledger overlap on Nov 22-23 (strict pregame via joined sched_dt)
        mod02_res = None
        if stat in ("rebounds", "threes"):
            sl_stat = "rebounds" if stat == "rebounds" else "threes"
            sl_sub = sl[(sl["league"] == "nba") & (sl["stat"] == sl_stat) & (sl["game_day"].isin(["2026-11-22", "2026-11-23"]))].copy()
            if len(sl_sub):
                sl_sub["player_norm"] = sl_sub["player"].map(norm_name)
                sl_sub = sl_sub.drop_duplicates(["game_day", "player_norm", "line"], keep="last")
                sl_j = joined.merge(
                    sl_sub[["game_day", "player_norm", "line", "closing_fair_prob", "novig_close_prob", "signal_price"]],
                    left_on=["date", "player_norm", "floor_strike"],
                    right_on=["game_day", "player_norm", "line"],
                    how="inner",
                )
                if len(sl_j):
                    sl_j["p_close_sl"] = sl_j["novig_close_prob"].fillna(sl_j["closing_fair_prob"])
                    sl_j["p_mod02"] = sl_j["closing_fair_prob"]
                    mod02_res = summarize_bbo_ev(sl_j, "p_mod02", "p_close_sl", f"mod02_{stat}_nov22_23")

        # BBO vs Concurrent Sharp Sportsbooks (where sharp quote was updated <= sample_ts_utc)
        sharp_sync = None
        if "sharp_upd_utc" in joined.columns:
            sh = joined[joined["p_sharp_k"].notna() & two_s & (joined["sharp_upd_utc"] <= joined["ts_utc"])].copy()
            if len(sh):
                k_mid_sh = 0.5 * (sh["best_bid"] + sh["best_ask"])
                sharp_sync = {
                    "n_sync_snaps": int(len(sh)),
                    "n_tickers": int(sh["ticker"].nunique()),
                    "kalshi_mid_vs_sharp_mae_c": round(float(np.mean(np.abs(k_mid_sh - sh["p_sharp_k"])) * 100.0), 2),
                    "kalshi_mid_vs_sharp_corr": round(float(np.corrcoef(k_mid_sh, sh["p_sharp_k"])[0, 1]), 4) if len(sh) > 2 else None,
                    "sharp_take_ev_vs_close": summarize_bbo_ev(sh, "p_sharp_k", "p_close_k", f"{kser}_sharp_sync"),
                }

        # Separate exact-strike (0c conversion) vs all-near-rungs vs model-fired subset
        exact_j = joined[joined["is_exact_strike"]].copy()
        fired_j = joined[joined["fires_stack_e"]].copy()

        out[kser] = {
            "stat": stat,
            "variant": var,
            "n_joined_snaps": int(len(joined)),
            "n_tickers": int(joined["ticker"].nunique()),
            "n_players_days": int(joined[["date", "player_norm"]].drop_duplicates().shape[0]),
            "descriptive_lag_ratio": {
                "n_moved_snaps": int(len(lag_df)),
                "median": round(float(lag_ratio.median()), 3) if len(lag_ratio) else None,
                "mean": round(float(lag_ratio.mean()), 3) if len(lag_ratio) else None,
                "bbo_mid_vs_close_mae_c": round(bbo_vs_close_mae_c, 2) if bbo_vs_close_mae_c is not None else None,
                "bbo_mid_vs_open_mae_c": round(bbo_vs_open_mae_c, 2) if bbo_vs_open_mae_c is not None else None,
            },
            "all_near_rungs": summarize_bbo_ev(joined, "p_model_k", "p_close_k", f"{kser}_all"),
            "exact_strike_d0": summarize_bbo_ev(exact_j, "p_model_k", "p_close_k", f"{kser}_exact"),
            "model_fired_subset": summarize_bbo_ev(fired_j, "p_model_k", "p_close_k", f"{kser}_fired"),
            "mod02_shadow_overlap": mod02_res,
            "sharp_sync": sharp_sync,
        }
        print(f"\n[LIVE BBO {kser} ({var})] snaps={len(joined)}, tickers={joined['ticker'].nunique()}, exact_snaps={len(exact_j)}, fired_snaps={len(fired_j)}")
        print("  desc_lag_ratio:", out[kser]["descriptive_lag_ratio"])
        print("  all_near_rungs:", out[kser]["all_near_rungs"])
        print("  exact_strike_d0:", out[kser]["exact_strike_d0"])
        if len(fired_j):
            print("  model_fired:", out[kser]["model_fired_subset"])
        if mod02_res:
            print("  mod02_overlap:", mod02_res)
    return out


def run_nhl_saves_probe() -> dict:
    saves_probe = pd.read_parquet(DATA_DIR / "kalshi_probe_saves_nov24_25.parquet")
    bank_dir = Path("/home/hatch/workspace/ops20-wf-bank/family=nhl_saves/code=8ecfb2284179d69775887f7b4215664f38d03551/schema=02c961306061330a")
    bank = pd.read_parquet(bank_dir / "data.parquet")
    side = pd.read_parquet(bank_dir / "sidecar.parquet")
    wf = bank.merge(side, on="prediction_id", how="left")

    # Parse player, N, date from KXNHLSAVE
    ex = saves_probe["market_title"].str.extract(r"^(.+?):\s*(\d+)\+\s*saves$")
    saves_probe["player_raw"] = ex[0]
    saves_probe["n_line"] = pd.to_numeric(ex[1], errors="coerce")
    saves_probe["floor_strike"] = saves_probe["n_line"] - 0.5
    saves_probe["player_norm"] = saves_probe["player_raw"].map(norm_name)
    dt_s = saves_probe["event_ticker"].str.extract(r"-(\d{2}[A-Z]{3}\d{2})")[0]
    saves_probe["game_date"] = pd.to_datetime(dt_s, format="%y%b%d").dt.strftime("%Y-%m-%d")

    wf["player_norm_clean"] = wf["player"].map(norm_name)
    # Use exact match on (game_date, player_norm_clean) and true event_start_ts pregame window
    joined = saves_probe.merge(
        wf[["game_date", "player_norm_clean", "line", "p_model", "p_market", "first_p_mkt", "mu_last", "alpha_last", "outcome_actual", "won_over", "graded", "series", "event_start_ts", "feature_cutoff_ts"]],
        left_on=["game_date", "player_norm"],
        right_on=["game_date", "player_norm_clean"],
        how="inner",
    )
    joined["ask_size_contracts"] = joined["ask_size_touch_contracts"]
    joined["bid_size_contracts"] = joined["bid_size_touch_contracts"]
    joined["ts_utc"] = pd.to_datetime(joined["sample_ts_utc"], utc=True)
    joined["start_dt"] = pd.to_datetime(joined["event_start_ts"], utc=True)
    joined["cutoff_dt"] = pd.to_datetime(joined["feature_cutoff_ts"], utc=True)
    # Strict TRUE PREGAME (ts <= puck drop - 15m) & post-feature-cutoff
    joined = joined[
        (joined["ts_utc"] <= joined["start_dt"] - pd.Timedelta(minutes=15))
        & (joined["ts_utc"] >= joined["cutoff_dt"])
    ].copy()
    # Exact line vs 1-save diff
    joined["line_diff"] = (joined["floor_strike"] - joined["line"]).round(2)
    exact = joined[joined["line_diff"].abs() < 0.1].copy()
    exact["y_actual"] = exact["won_over"].astype(float)

    two_s = exact["best_bid"].notna() & exact["best_ask"].notna()
    mid = 0.5 * (exact.loc[two_s, "best_bid"] + exact.loc[two_s, "best_ask"])
    res = {
        "n_joined_snaps": int(len(joined)),
        "n_exact_line_snaps": int(len(exact)),
        "n_tickers_exact": int(exact["ticker"].nunique()),
        "n_goalies_exact": int(exact["player_norm"].nunique()),
        "mean_abs_model_minus_mid_c": round(float(np.mean(np.abs(exact.loc[two_s, "p_model"] - mid)) * 100.0), 2) if two_s.any() else None,
        "mean_abs_mkt_minus_mid_c": round(float(np.mean(np.abs(exact.loc[two_s, "p_market"] - mid)) * 100.0), 2) if two_s.any() else None,
        "exact_line_eval": summarize_bbo_ev(exact, "p_model", "p_market", "KXNHLSAVE_exact_nov25"),
    }
    print("\n[LIVE BBO KXNHLSAVE Nov 25]", res)
    return res


def main():
    imp_json = json.loads(Path("/home/hatch/workspace/mlb-betting-modeling/docs/analysis/modeling_build1/improvement_results.json").read_text())
    nba_res = run_nba_probe(imp_json)
    nhl_res = run_nhl_saves_probe()
    out = {"nba_live_bbo_nov22_23": nba_res, "nhl_saves_live_bbo_nov25": nhl_res}
    out_path = OUT_DIR / "retrospective_live_bbo_join.json"
    out_path.write_text(json.dumps(out, indent=2))
    print(f"\nSaved {out_path}")


if __name__ == "__main__":
    main()
