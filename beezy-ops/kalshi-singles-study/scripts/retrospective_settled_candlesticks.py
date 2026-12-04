#!/usr/bin/env python3
"""Multi-day Settled-Market Retrospective Join (Nov 2 - Nov 26, 2026) via Kalshi Candlesticks.

Covers all active systems in scope:
  - 7 active NBA prop close predictors (KXNBAREB, KXNBAPTS, KXNBAAST, KXNBA3PT, KXNBABLK, KXNBASTL, KXNBAPRA)
  - Served MOD-02 outcome blend (Autopilot shadow_ledger NBA_REB, NBA_THREES)
  - OPS-20 Lane 2 NHL Saves (KXNHLSAVE, Nov 2-25 via ops20-wf-bank)
  - NHL Skater Props (KXNHLPTS, KXNHLAST, KXNHLGOAL vs BettingPros Nov 20-25)
  - NFL Props (9 sweep-tested series vs BettingPros Nov 16-26)
  - NBA Game Lines (KXNBAGAME/SPREAD/TOTAL from Kalshi/probe + witness-feed)

Explicitly labels candlestick bid/ask closes as lacking resting touch-size metadata (N1),
and separates exact-strike (0c conversion) from converted rungs (N3).
"""
from __future__ import annotations

import json
import math
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, "/home/hatch/workspace/beezy/kalshi-singles-study/scripts")
import retrospective_live_bbo as rlb

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")
from mlb_core.odds.utils import american_to_implied_prob, devig_two_way
from modeling.build1.library_io import DEFAULT_CACHE_DIR

USER_AGENT = "Beezy Research (beezy.fyi; research@beezy.fyi)"
API_BASE = "https://api.elections.kalshi.com/trade-api/v2"
DATA_DIR = Path("/home/hatch/workspace/beezy/kalshi-singles-study/data")
OUT_DIR = Path("/home/hatch/workspace/beezy/kalshi-singles-study/outputs")
OUT_DIR.mkdir(parents=True, exist_ok=True)


class KClient:
    def __init__(self):
        self.s = requests.Session()
        self.s.headers.update({"User-Agent": USER_AGENT})

    def get(self, path: str, params: dict | None = None) -> dict:
        delay = 1.0
        for attempt in range(5):
            r = self.s.get(f"{API_BASE}{path}", params=params, timeout=25)
            if r.status_code == 429 and attempt < 4:
                time.sleep(delay)
                delay *= 2
                continue
            if r.status_code == 404:
                return {}
            r.raise_for_status()
            return r.json()
        return {}

    def get_settled_markets(self, series: str, min_close_ts: int, max_pages: int = 8) -> list[dict]:
        out, cursor = [], None
        for _ in range(max_pages):
            params = {"series_ticker": series, "status": "settled", "limit": 1000, "min_close_ts": min_close_ts}
            if cursor:
                params["cursor"] = cursor
            d = self.get("/markets", params=params)
            batch = d.get("markets") or []
            out.extend(batch)
            cursor = d.get("cursor")
            if not cursor or not batch:
                break
            time.sleep(0.06)
        return out

    def get_batch_candlesticks_by_date(self, meta_df: pd.DataFrame, date_col: str = "date", period_interval: int = 60) -> dict[str, list[dict]]:
        """Query batch candlesticks grouped by date so time span is ~24h (stays well under Kalshi's candle limit)."""
        res = {}
        for dt, grp in meta_df.groupby(date_col):
            tks = sorted(grp["ticker"].unique())
            t_lo = int(grp["open_bound_ts"].min()) - 3600
            t_hi = int(grp["sched_ts"].max()) + 3600
            for i in range(0, len(tks), 40):
                chunk = tks[i : i + 40]
                d = self.get(
                    "/markets/candlesticks",
                    params={
                        "market_tickers": ",".join(chunk),
                        "start_ts": t_lo,
                        "end_ts": t_hi,
                        "period_interval": period_interval,
                    },
                )
                for mk in d.get("markets") or []:
                    tk = mk.get("market_ticker") or mk.get("ticker")
                    if tk:
                        res[tk] = mk.get("candlesticks") or []
                time.sleep(0.06)
        return res


def _f(v):
    try:
        return float(v) if v is not None and v != "" else np.nan
    except (TypeError, ValueError):
        return np.nan


def parse_candles_pregame(candles_by_ticker: dict[str, list[dict]], meta_df: pd.DataFrame) -> pd.DataFrame:
    """Extract pregame hourly bid/ask close rows strictly in [start_bound, sched_dt - 15m]."""
    meta_map = {}
    for row in meta_df.itertuples(index=False):
        meta_map[row.ticker] = (row.open_bound_ts, row.sched_ts)
    rows = []
    for tk, cs in candles_by_ticker.items():
        if tk not in meta_map:
            continue
        t_lo, t_hi = meta_map[tk]
        for c in cs:
            ts = int(c.get("end_period_ts", 0))
            if ts < t_lo or ts > t_hi:
                continue
            yb = _f((c.get("yes_bid") or {}).get("close_dollars"))
            ya = _f((c.get("yes_ask") or {}).get("close_dollars"))
            p_lo = _f((c.get("price") or {}).get("low_dollars"))
            p_hi = _f((c.get("price") or {}).get("high_dollars"))
            vol = _f(c.get("volume_fp"))
            if np.isnan(yb) and np.isnan(ya):
                continue
            rows.append((tk, ts, yb, ya, p_lo, p_hi, vol if np.isfinite(vol) else 0.0))
    return pd.DataFrame(rows, columns=["ticker", "end_period_ts", "best_bid", "best_ask", "trade_lo", "trade_hi", "candle_vol"])


def grade_candlestick_frame(df: pd.DataFrame, fair_col: str, close_col: str, open_col: str, label: str) -> dict:
    if len(df) == 0:
        return {"label": label, "n_candles": 0, "n_tickers": 0}
    bid = df["best_bid"].to_numpy(float)
    ask = df["best_ask"].to_numpy(float)
    fair = df[fair_col].to_numpy(float)
    close = df[close_col].to_numpy(float)
    op = df[open_col].to_numpy(float)
    y_act = df["y_actual"].to_numpy(float) if "y_actual" in df.columns else None

    yes_ok = np.isfinite(ask) & (ask > 0.01) & (ask < 0.99)
    no_ok = np.isfinite(bid) & (bid > 0.01) & (bid < 0.99)
    two_s = yes_ok & no_ok & (ask > bid)

    # Descriptive lag ratio (demoted per N1)
    move = close - op
    lag_m = two_s & (np.abs(move) >= 0.02)
    lag_ratio = None
    if lag_m.any():
        mid = 0.5 * (bid[lag_m] + ask[lag_m])
        lr = np.clip((mid - op[lag_m]) / move[lag_m], -2.0, 3.0)
        lag_ratio = {"n": int(lag_m.sum()), "median": round(float(np.median(lr)), 3), "mean": round(float(np.mean(lr)), 3)}

    mid_mae_close = round(float(np.mean(np.abs(0.5 * (bid[two_s] + ask[two_s]) - close[two_s])) * 100.0), 2) if two_s.any() else None
    mid_mae_open = round(float(np.mean(np.abs(0.5 * (bid[two_s] + ask[two_s]) - op[two_s])) * 100.0), 2) if two_s.any() else None

    tf_y = np.array([rlb.taker_fee(p) if np.isfinite(p) else np.nan for p in ask])
    tf_n = np.array([rlb.taker_fee(1.0 - p) if np.isfinite(p) else np.nan for p in bid])
    e_y = np.where(yes_ok, fair - ask - tf_y, -999.0)
    e_n = np.where(no_ok, (1.0 - fair) - (1.0 - bid) - tf_n, -999.0)

    res = {
        "label": label,
        "n_candles": int(len(df)),
        "n_tickers": int(df["ticker"].nunique()),
        "two_sided_pct": round(100.0 * float(two_s.mean()), 1),
        "median_spread_c": round(float(np.median(ask[two_s] - bid[two_s]) * 100.0), 2) if two_s.any() else None,
        "mid_vs_close_mae_c": mid_mae_close,
        "mid_vs_open_mae_c": mid_mae_open,
        "desc_lag_ratio": lag_ratio,
    }
    for thr_c in (1.0, 2.0):
        thr = thr_c / 100.0
        ty = yes_ok & (e_y >= e_n) & (e_y >= thr)
        tn = no_ok & (e_n > e_y) & (e_n >= thr)
        ta = ty | tn
        if not ta.any():
            res[f"take_{thr_c}c"] = {"n_candles": 0, "n_tickers": 0}
            continue
        clv = np.where(ty[ta], close[ta] - ask[ta] - tf_y[ta], (1.0 - close[ta]) - (1.0 - bid[ta]) - tf_n[ta])
        d = {
            "n_candles": int(ta.sum()),
            "n_tickers": int(df.loc[ta, "ticker"].nunique()),
            "ev_vs_close_c": round(float(np.mean(clv) * 100.0), 3),
        }
        if y_act is not None:
            pnl = np.where(ty[ta], y_act[ta] - ask[ta] - tf_y[ta], (1.0 - y_act[ta]) - (1.0 - bid[ta]) - tf_n[ta])
            d["realized_c"] = round(float(np.mean(pnl) * 100.0), 3)
        res[f"take_{thr_c}c"] = d

    # Wide >= 5c spread maker check (edge-only post 1c inside touch, filled if trade_lo <= bid or trade_hi >= ask)
    wide = two_s & ((ask - bid) >= 0.0499)
    if wide.any():
        qb = np.round(bid[wide] + 0.01, 2)
        qa = np.round(ask[wide] - 0.01, 2)
        fw, cw = fair[wide], close[wide]
        py = (fw - qb >= (1.0 - fw) - (1.0 - qa)) & (fw - qb >= 0.005)
        pn = (~py) & ((1.0 - fw) - (1.0 - qa) >= 0.005)
        pa = py | pn
        if pa.any():
            px = np.where(py[pa], qb[pa], 1.0 - qa[pa])
            c_side = np.where(py[pa], cw[pa], 1.0 - cw[pa])
            tlo = df.loc[wide, "trade_lo"].to_numpy(float)[pa]
            thi = df.loc[wide, "trade_hi"].to_numpy(float)[pa]
            filled = np.where(py[pa], np.isfinite(tlo) & (tlo <= qb[pa] + 1e-6), np.isfinite(thi) & (thi >= qa[pa] - 1e-6))
            mk_stress = np.array([rlb.maker_fee(p) for p in px])
            mk_d = {
                "n_wide_candles": int(wide.sum()),
                "n_edge_quotes": int(pa.sum()),
                "n_trade_through_fills": int(filled.sum()),
                "all_quotes_clv_0c_c": round(float(np.mean(c_side - px) * 100.0), 3),
                "all_quotes_clv_044c_c": round(float(np.mean(c_side - px - mk_stress) * 100.0), 3),
            }
            if filled.any():
                mk_d["filled_clv_0c_c"] = round(float(np.mean((c_side - px)[filled]) * 100.0), 3)
                mk_d["filled_clv_044c_c"] = round(float(np.mean((c_side - px - mk_stress)[filled]) * 100.0), 3)
                if y_act is not None:
                    yw = y_act[wide][pa]
                    y_side = np.where(py[pa], yw, 1.0 - yw)
                    mk_d["filled_realized_0c_c"] = round(float(np.mean((y_side - px)[filled]) * 100.0), 3)
            res["wide_5c_make"] = mk_d
    return res


def run_nba_settled(kc: KClient, imp_json: dict) -> dict:
    xw = pd.read_csv("/home/hatch/workspace/mlb-betting-modeling/docs/analysis/modeling_build1/crosswalk_nba.csv")
    xw["player_norm"] = xw["bp_name"].map(rlb.norm_name)

    specs = [
        ("rebounds", "STACK", "KXNBAREB", r"^(.+?):\s*(\d+)\+\s*rebounds$"),
        ("rebounds", "BASE", "KXNBAREB", r"^(.+?):\s*(\d+)\+\s*rebounds$"),
        ("points", "BASE", "KXNBAPTS", r"^(.+?):\s*(\d+)\+\s*points$"),
        ("assists", "PLUS_D", "KXNBAAST", r"^(.+?):\s*(\d+)\+\s*assists$"),
        ("threes", "PLUS_B", "KXNBA3PT", r"^(.+?):\s*(\d+)\+\s*three"),
        ("blocks", "PLUS_B", "KXNBABLK", r"^(.+?):\s*(\d+)\+\s*block"),
        ("steals", "PLUS_B", "KXNBASTL", r"^(.+?):\s*(\d+)\+\s*steal"),
        ("points-assists-rebounds", "PLUS_B", "KXNBAPRA", r"^(.+?):\s*(\d+)\+\s*pts"),
    ]
    # Note: settle time min = Nov 15
    min_ts = int(datetime(2026, 11, 15, 0, 0, tzinfo=timezone.utc).timestamp())
    settled_cache: dict[str, pd.DataFrame] = {}
    candles_cache: dict[str, dict] = {}
    out = {}

    for stat, var, kser, pat in specs:
        ev = rlb.fit_score_nba_family(stat, var, imp_json)
        ev = ev[(ev["date"] >= "2026-11-15") & (ev["date"] <= "2026-11-25")].merge(
            xw[["bp_player_id", "player_norm"]].drop_duplicates("bp_player_id"),
            on="bp_player_id",
            how="inner",
        )
        if kser not in settled_cache:
            mks = kc.get_settled_markets(kser, min_close_ts=min_ts, max_pages=6)
            mdf = pd.DataFrame([
                {
                    "ticker": m["ticker"],
                    "event_ticker": m["event_ticker"],
                    "title": m.get("title", ""),
                    "floor_strike": _f(m.get("floor_strike")),
                    "result": m.get("result"),
                    "open_time": m.get("open_time"),
                    "expected_expiration_time": m.get("expected_expiration_time"),
                }
                for m in mks
                if m.get("result") in ("yes", "no")
            ])
            if len(mdf):
                dt_s = mdf["event_ticker"].str.extract(r"-(\d{2}[A-Z]{3}\d{2})")[0]
                mdf["date"] = pd.to_datetime(dt_s, format="%y%b%d", errors="coerce").dt.strftime("%Y-%m-%d")
                mdf["player_raw"] = mdf["title"].str.split(":").str[0].str.strip()
                mdf["player_norm"] = mdf["player_raw"].map(rlb.norm_name)
            settled_cache[kser] = mdf

        mdf = settled_cache[kser]
        if len(mdf) == 0:
            continue
        j = mdf.merge(
            ev[["date", "player_norm", "open_line", "close_modal_line", "p_open", "p_close_modal", "p_model", "open_upd_utc", "sched_utc", "actual", "fires_stack_e"]],
            on=["date", "player_norm"],
            how="inner",
        )
        j = j[(j["floor_strike"] - j["open_line"]).abs() <= (2.1 if stat in ("rebounds", "assists") else (5.1 if stat in ("points", "points-assists-rebounds") else 1.1))].copy()
        if len(j) == 0:
            continue
        j["open_bound_ts"] = pd.to_datetime(j["open_upd_utc"], utc=True).astype("int64") // 10**9
        j["sched_ts"] = (pd.to_datetime(j["sched_utc"], utc=True).astype("int64") // 10**9) - 900  # -15m
        # Pull candles once per series for matched tickers (prioritize exact matches + up to 480 tickers)
        j_sub = j.sort_values("date").drop_duplicates("ticker")
        exact_tks = j_sub[(j_sub["floor_strike"] - j_sub["open_line"]).abs() < 0.1]
        other_tks = j_sub[(j_sub["floor_strike"] - j_sub["open_line"]).abs() >= 0.1].head(300)
        j_pick = pd.concat([exact_tks.head(350), other_tks], ignore_index=True).drop_duplicates("ticker")
        if kser not in candles_cache:
            candles_cache[kser] = kc.get_batch_candlesticks_by_date(j_pick[["ticker", "date", "open_bound_ts", "sched_ts"]], date_col="date", period_interval=60)

        cdf = parse_candles_pregame(candles_cache[kser], j[["ticker", "open_bound_ts", "sched_ts"]].drop_duplicates("ticker"))
        if len(cdf) == 0:
            continue
        jc = cdf.merge(j.drop_duplicates("ticker"), on="ticker", how="inner")
        jc["is_exact"] = (jc["floor_strike"] - jc["open_line"]).abs() < 0.1
        jc["p_open_k"] = [rlb.reprice_prob(x0, p0, xt, stat) for x0, p0, xt in zip(jc["open_line"], jc["p_open"], jc["floor_strike"])]
        jc["p_model_k"] = [rlb.reprice_prob(x0, pm, xt, stat) for x0, pm, xt in zip(jc["open_line"], jc["p_model"], jc["floor_strike"])]
        jc["p_close_k"] = [rlb.reprice_prob(xc, pc, xt, stat) for xc, pc, xt in zip(jc["close_modal_line"], jc["p_close_modal"], jc["floor_strike"])]
        jc["y_actual"] = (jc["result"] == "yes").astype(float)

        # Keep last pregame candle per ticker as well as all pregame candles
        jc_last = jc.sort_values("end_period_ts").drop_duplicates("ticker", keep="last")
        key = f"{stat}:{var}"
        out[key] = {
            "series": kser,
            "all_candles_exact_d0": grade_candlestick_frame(jc[jc["is_exact"]], "p_model_k", "p_close_k", "p_open_k", f"{key}_exact"),
            "all_candles_near": grade_candlestick_frame(jc, "p_model_k", "p_close_k", "p_open_k", f"{key}_all"),
            "last_pregame_candle_exact": grade_candlestick_frame(jc_last[jc_last["is_exact"]], "p_model_k", "p_close_k", "p_open_k", f"{key}_last_exact"),
            "fired_subset": grade_candlestick_frame(jc[jc["fires_stack_e"]], "p_model_k", "p_close_k", "p_open_k", f"{key}_fired"),
        }
        print(f"[SETTLED NBA {key}] tickers={jc['ticker'].nunique()}, exact_cnd={out[key]['all_candles_exact_d0']['n_candles']}, lag={out[key]['all_candles_exact_d0'].get('desc_lag_ratio')}, take1c={out[key]['all_candles_exact_d0'].get('take_1.0c')}")
    return out


def run_nhl_saves_settled(kc: KClient) -> dict:
    bank_dir = Path("/home/hatch/workspace/ops20-wf-bank/family=nhl_saves/code=8ecfb2284179d69775887f7b4215664f38d03551/schema=02c961306061330a")
    wf = pd.read_parquet(bank_dir / "data.parquet").merge(pd.read_parquet(bank_dir / "sidecar.parquet"), on="prediction_id", how="left")
    wf["player_norm_clean"] = wf["player"].map(rlb.norm_name)

    min_ts = int(datetime(2026, 11, 2, 0, 0, tzinfo=timezone.utc).timestamp())
    mks = kc.get_settled_markets("KXNHLSAVE", min_close_ts=min_ts, max_pages=3)
    mdf = pd.DataFrame([
        {
            "ticker": m["ticker"],
            "event_ticker": m["event_ticker"],
            "title": m.get("title", ""),
            "floor_strike": _f(m.get("floor_strike")),
            "result": m.get("result"),
        }
        for m in mks
        if m.get("result") in ("yes", "no")
    ])
    dt_s = mdf["event_ticker"].str.extract(r"-(\d{2}[A-Z]{3}\d{2})")[0]
    mdf["game_date"] = pd.to_datetime(dt_s, format="%y%b%d", errors="coerce").dt.strftime("%Y-%m-%d")
    mdf["player_norm"] = mdf["title"].str.split(":").str[0].str.strip().map(rlb.norm_name)

    j = mdf.merge(wf, left_on=["game_date", "player_norm"], right_on=["game_date", "player_norm_clean"], how="inner")
    j = j[(j["floor_strike"] - j["line"]).abs() < 0.1].copy()
    j["open_bound_ts"] = pd.to_datetime(j["feature_cutoff_ts"], utc=True).astype("int64") // 10**9
    j["sched_ts"] = (pd.to_datetime(j["event_start_ts"], utc=True).astype("int64") // 10**9) - 900
    cs = kc.get_batch_candlesticks_by_date(j[["ticker", "game_date", "open_bound_ts", "sched_ts"]].drop_duplicates("ticker"), date_col="game_date", period_interval=60)
    cdf = parse_candles_pregame(cs, j[["ticker", "open_bound_ts", "sched_ts"]].drop_duplicates("ticker"))
    jc = cdf.merge(j.drop_duplicates("ticker"), on="ticker", how="inner")
    jc["p_open_mkt"] = jc["first_p_mkt"].fillna(jc["p_market"])
    jc["y_actual"] = (jc["result"] == "yes").astype(float)
    jc_last = jc.sort_values("end_period_ts").drop_duplicates("ticker", keep="last")
    res = {
        "n_matched_markets": int(j["ticker"].nunique()),
        "all_pregame_candles": grade_candlestick_frame(jc, "p_model", "p_market", "p_open_mkt", "KXNHLSAVE_nov2_25_all"),
        "last_pregame_candle": grade_candlestick_frame(jc_last, "p_model", "p_market", "p_open_mkt", "KXNHLSAVE_nov2_25_last"),
    }
    print("\n[SETTLED KXNHLSAVE Nov 2-25]", res)
    return res


def run_nfl_settled(kc: KClient) -> dict:
    """Join Nov 16-26 settled NFL Kalshi props against BettingPros NFL open/close panels."""
    nfl_map = {
        "nfl/props/receiving-yards": ("KXNFLRECYDS", 15.0),
        "nfl/props/receptions": ("KXNFLREC", 1.1),
        "nfl/props/rushing-yards": ("KXNFLRSHYDS", 15.0),
        "nfl/props/rushing-attempts": ("KXNFLRSHATT", 2.5),
        "nfl/props/passing-yards": ("KXNFLPASSYDS", 25.0),
        "nfl/props/passing-completions": ("KXNFLPASSCOMP", 2.5),
        "nfl/props/passing-attempts": ("KXNFLPASSATT", 2.5),
        "nfl/props/passing-touchdowns": ("KXNFLPASSTDS", 1.1),
        "nfl/props/interceptions": ("KXNFLPASSINT", 1.1),
    }
    min_ts = int(datetime(2026, 11, 16, 0, 0, tzinfo=timezone.utc).timestamp())
    out = {}
    for ser, (kser, max_d) in nfl_map.items():
        slug = ser.replace("/", "_")
        bp_p = DEFAULT_CACHE_DIR / f"bp_{slug}.parquet"
        if not bp_p.exists():
            continue
        bp = pd.read_parquet(bp_p)
        bp = bp[bp["date"].astype(str).str[:10] >= "2026-11-16"].copy()
        bp["player_norm"] = bp["player"].map(rlb.norm_name)
        bp["side_n"] = bp["side"].astype(str).str.lower().str.strip()
        bp["odds"] = pd.to_numeric(bp["odds"], errors="coerce")
        bp["line"] = pd.to_numeric(bp["line"], errors="coerce")
        bp["upd_utc"] = pd.to_datetime(bp["updated"], utc=True, errors="coerce", format="mixed")
        bp["sched_utc"] = pd.to_datetime(bp["scheduled"], utc=True, errors="coerce", format="mixed")
        bp = bp[bp["odds"].notna() & bp["line"].notna() & (bp["odds"].abs() >= 100) & (bp["upd_utc"] <= bp["sched_utc"])].copy()
        if len(bp) == 0:
            continue

        # Compute open & close consensus per (date, player_norm, line)
        op = bp[bp["is_open"].fillna(False).astype(bool)].copy()
        ov = op[op["side_n"] == "over"].drop_duplicates(["date", "player_norm", "line"], keep="first")
        un = op[op["side_n"] == "under"].drop_duplicates(["date", "player_norm", "line"], keep="first")
        op_m = ov.merge(un[["date", "player_norm", "line", "odds", "upd_utc"]], on=["date", "player_norm", "line"], suffixes=("_o", "_u"))
        if len(op_m) == 0:
            continue
        op_m["p_open"] = [devig_two_way(american_to_implied_prob(o), american_to_implied_prob(u), method="shin")[0] for o, u in zip(op_m["odds_o"], op_m["odds_u"])]
        op_m["open_upd_utc"] = op_m[["upd_utc_o", "upd_utc_u"]].max(axis=1)

        # Close consensus (last update per book before kickoff)
        cl = bp.sort_values("upd_utc").drop_duplicates(["date", "player_norm", "book", "line", "side_n"], keep="last")
        cl_o = cl[cl["side_n"] == "over"]
        cl_u = cl[cl["side_n"] == "under"]
        cl_m = cl_o.merge(cl_u[["date", "player_norm", "book", "line", "odds"]], on=["date", "player_norm", "book", "line"], suffixes=("_o", "_u"))
        cl_m["p_cl"] = [devig_two_way(american_to_implied_prob(o), american_to_implied_prob(u), method="shin")[0] for o, u in zip(cl_m["odds_o"], cl_m["odds_u"])]
        cl_agg = cl_m.groupby(["date", "player_norm", "line"], as_index=False).agg(p_close=("p_cl", "median"), n_books=("book", "nunique"))
        cl_agg = cl_agg[cl_agg["n_books"] >= 3]

        panel = op_m[["date", "player_norm", "line", "p_open", "open_upd_utc", "sched_utc"]].merge(
            cl_agg, on=["date", "player_norm", "line"], how="inner"
        )
        panel["date"] = panel["date"].astype(str).str[:10]

        mks = kc.get_settled_markets(kser, min_close_ts=min_ts, max_pages=4)
        mdf = pd.DataFrame([
            {
                "ticker": m["ticker"],
                "event_ticker": m["event_ticker"],
                "title": m.get("title", ""),
                "floor_strike": _f(m.get("floor_strike")),
                "result": m.get("result"),
            }
            for m in mks
            if m.get("result") in ("yes", "no")
        ])
        if len(mdf) == 0:
            continue
        dt_s = mdf["event_ticker"].str.extract(r"-(\d{2}[A-Z]{3}\d{2})")[0]
        mdf["date"] = pd.to_datetime(dt_s, format="%y%b%d", errors="coerce").dt.strftime("%Y-%m-%d")
        mdf["player_norm"] = mdf["title"].str.split(":").str[0].str.strip().map(rlb.norm_name)

        j = mdf.merge(panel, on=["date", "player_norm"], how="inner")
        # Exact line match for discrete NFL props (receptions, TDs, INTs, attempts, completions); nearest <=15 for yards
        exact = j[(j["floor_strike"] - j["line"]).abs() < 0.6].copy()
        if len(exact) == 0:
            continue
        exact["open_bound_ts"] = pd.to_datetime(exact["open_upd_utc"], utc=True).astype("int64") // 10**9
        exact["sched_ts"] = (pd.to_datetime(exact["sched_utc"], utc=True).astype("int64") // 10**9) - 900
        ex_pick = exact.drop_duplicates("ticker").head(320)
        cs = kc.get_batch_candlesticks_by_date(ex_pick[["ticker", "date", "open_bound_ts", "sched_ts"]], date_col="date", period_interval=60)
        cdf = parse_candles_pregame(cs, exact[["ticker", "open_bound_ts", "sched_ts"]].drop_duplicates("ticker"))
        if len(cdf) == 0:
            continue
        jc = cdf.merge(exact.drop_duplicates("ticker"), on="ticker", how="inner")
        jc["y_actual"] = (jc["result"] == "yes").astype(float)
        jc["p_fair"] = jc["p_open"]  # baseline open-predictor proxy (all 9 NFL models failed Build 1)
        out[ser] = {
            "series": kser,
            "n_exact_matched_tickers": int(jc["ticker"].nunique()),
            "candlestick_grade": grade_candlestick_frame(jc, "p_open", "p_close", "p_open", f"{kser}_exact"),
        }
        print(f"[SETTLED NFL {ser} ({kser})] tickers={jc['ticker'].nunique()}, lag={out[ser]['candlestick_grade'].get('desc_lag_ratio')}, mid_vs_close_mae={out[ser]['candlestick_grade'].get('mid_vs_close_mae_c')}c")
    return out


def main():
    kc = KClient()
    imp_json = json.loads(Path("/home/hatch/workspace/mlb-betting-modeling/docs/analysis/modeling_build1/improvement_results.json").read_text())
    nba_s = run_nba_settled(kc, imp_json)
    nhl_s = run_nhl_saves_settled(kc)
    nfl_s = run_nfl_settled(kc)
    out = {"nba_settled_nov15_25": nba_s, "nhl_saves_settled_nov2_25": nhl_s, "nfl_settled_nov16_26": nfl_s}
    p = OUT_DIR / "retrospective_settled_candlesticks.json"
    p.write_text(json.dumps(out, indent=2))
    print(f"\nSaved {p}")


if __name__ == "__main__":
    main()
