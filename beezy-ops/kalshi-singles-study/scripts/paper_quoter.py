#!/usr/bin/env python3
"""Paper Quoting Simulator (Brief 3b + Neon Amendments N2, N3, N5, N6).

Reads banked forward capture (books_*.jsonl, trades_*.jsonl, sharp_*.jsonl) and
simulates TWO SEPARATE BOOKS in the pregame window (T-4h to T-15m, spreads >= 5c):
  - Book A (edge_only): post 1c inside the touch ONLY on the side where fair value
    beats the posted quote by >= 0.5c net of fees.
  - Book B (two_sided): post 1c inside the touch on BOTH sides (bid+1c, ask-1c).

Exclusions (N3):
  - Questionable / Doubtful / Out players and teammates on Q/D/NOT_SUBMITTED teams
    are excluded from quoting (`injury_excluded == True`).

Dual Fill Rules (N2):
  - Rule 1 (trade_through): trade print at or through our posted price during
    (t_post, t_next_poll].
  - Rule 2 (pessimistic_touch): trade-through OR opposing Kalshi quote crosses
    our price at next poll OR sharp sportsbook fair crosses our price.

Markouts (N2):
  - Sharp sportsbook de-vigged fair at +5m, +15m, +60m, and pre-tip close,
    plus Kalshi actual settlement when settled, net of:
      * 0c actual maker fee (`quadratic` series)
      * 0.44c stress maker fee (`0.0175 * P * (1-P)` per N5)
  - States poll_interval_sec explicitly on every fill grade (N6).
"""
from __future__ import annotations

import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, "/home/hatch/workspace/beezy/kalshi-singles-study/scripts")
import retrospective_live_bbo as rlb

DATA_DIR = Path("/home/hatch/workspace/beezy/kalshi-singles-study/data/forward_capture")
OUT_DIR = Path("/home/hatch/workspace/beezy/kalshi-singles-study/outputs")
OUT_DIR.mkdir(parents=True, exist_ok=True)
USER_AGENT = "Beezy Research (beezy.fyi; research@beezy.fyi)"
API_BASE = "https://api.elections.kalshi.com/trade-api/v2"


def load_jsonl_glob(pattern: str) -> pd.DataFrame:
    rows = []
    for p in sorted(DATA_DIR.glob(pattern)):
        for line in p.read_text().splitlines():
            if line.strip():
                rows.append(json.loads(line))
    return pd.DataFrame(rows)


def fetch_settled_outcomes(tickers: list[str]) -> dict[str, float]:
    """Read-only lookup of settlement results for any already-settled tickers."""
    if not tickers:
        return {}
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT})
    out = {}
    for tk in tickers:
        try:
            r = s.get(f"{API_BASE}/markets/{tk}", timeout=10)
            if r.status_code != 200:
                continue
            m = r.json().get("market") or {}
            if m.get("status") in ("settled", "finalized"):
                res = m.get("result")
                if res == "yes":
                    out[tk] = 1.0
                elif res == "no":
                    out[tk] = 0.0
                elif m.get("settlement_value_dollars") is not None:
                    out[tk] = float(m["settlement_value_dollars"])
        except Exception:
            continue
    return out


def grade_paper_books() -> dict:
    books = load_jsonl_glob("books_*.jsonl")
    trades = load_jsonl_glob("trades_*.jsonl")
    if len(books) == 0:
        return {"status": "no_forward_data"}

    books["ts_dt"] = pd.to_datetime(books["ts_utc"], utc=True)
    books = books.sort_values(["ticker", "ts_dt"]).reset_index(drop=True)
    if len(trades):
        trades["tr_dt"] = pd.to_datetime(trades["created_time"], utc=True, errors="coerce")
        trades = trades[trades["tr_dt"].notna()].sort_values(["ticker", "tr_dt"])
        trades_by_tk = {tk: g for tk, g in trades.groupby("ticker")}
    else:
        trades_by_tk = {}

    # Build lookup of future sharp & kalshi mid per ticker for +5m, +15m, +60m, pre-tip close markout
    books_by_tk = {tk: g.reset_index(drop=True) for tk, g in books.groupby("ticker")}

    quote_events = []  # one row per simulated posted quote (book_type, ticker, side, ts_dt)
    for tk, g in books_by_tk.items():
        tr_g = trades_by_tk.get(tk)
        for i in range(len(g) - 1):
            cur = g.iloc[i]
            nxt = g.iloc[i + 1]
            # Strict pregame window T-4h..T-15m, non-injury-excluded, two-sided, spread >= 5c
            if not (15.0 <= float(cur["mins_to_tip"]) <= 240.0):
                continue
            if bool(cur.get("injury_excluded")):
                continue
            if not bool(cur.get("two_sided")):
                continue
            spr = cur.get("spread")
            if spr is None or float(spr) < 0.0499:
                continue
            bid = float(cur["best_bid"])
            ask = float(cur["best_ask"])
            q_bid = round(bid + 0.01, 2)
            q_ask = round(ask - 0.01, 2)
            if q_bid >= q_ask:
                continue

            fair = cur.get("sharp_p_strike")
            if fair is None or not np.isfinite(float(fair)):
                continue
            fair = float(fair)

            t0, t1 = cur["ts_dt"], nxt["ts_dt"]
            # Find trades strictly in (t0, t1]
            t_slice = tr_g[(tr_g["tr_dt"] > t0) & (tr_g["tr_dt"] <= t1)] if tr_g is not None else pd.DataFrame()
            min_tr_y = float(t_slice["yes_price"].min()) if len(t_slice) and t_slice["yes_price"].notna().any() else None
            max_tr_y = float(t_slice["yes_price"].max()) if len(t_slice) and t_slice["yes_price"].notna().any() else None

            nxt_bid = float(nxt["best_bid"]) if pd.notna(nxt["best_bid"]) else None
            nxt_ask = float(nxt["best_ask"]) if pd.notna(nxt["best_ask"]) else None
            nxt_sharp = float(nxt["sharp_p_strike"]) if pd.notna(nxt.get("sharp_p_strike")) else None

            # Markout helper: sharp fair at +5m, +15m, +60m, and last pre-tip snapshot
            fut = g.iloc[i + 1 :]
            def markout_sharp(mins_ahead: float | None) -> float | None:
                if mins_ahead is None:
                    sub = fut[fut["sharp_p_strike"].notna()]
                    return float(sub["sharp_p_strike"].iloc[-1]) if len(sub) else None
                tgt = t0 + pd.Timedelta(minutes=mins_ahead)
                sub = fut[(fut["ts_dt"] >= tgt) & fut["sharp_p_strike"].notna()]
                return float(sub["sharp_p_strike"].iloc[0]) if len(sub) else None

            m5 = markout_sharp(5.0)
            m15 = markout_sharp(15.0)
            m60 = markout_sharp(60.0)
            mclose = markout_sharp(None)

            def check_side(side: str, quote_yes_px: float, book_type: str):
                if side == "YES":
                    tt_fill = min_tr_y is not None and min_tr_y <= quote_yes_px + 1e-6
                    opp_cross = nxt_ask is not None and nxt_ask <= quote_yes_px + 1e-6
                    sh_cross = nxt_sharp is not None and nxt_sharp <= quote_yes_px - 1e-6
                    px_contract = quote_yes_px
                    mk5 = (m5 - px_contract) if m5 is not None else None
                    mk15 = (m15 - px_contract) if m15 is not None else None
                    mk60 = (m60 - px_contract) if m60 is not None else None
                    mkcl = (mclose - px_contract) if mclose is not None else None
                else:
                    # Selling YES at q_ask == buying NO at (1 - q_ask)
                    tt_fill = max_tr_y is not None and max_tr_y >= quote_yes_px - 1e-6
                    opp_cross = nxt_bid is not None and nxt_bid >= quote_yes_px - 1e-6
                    sh_cross = nxt_sharp is not None and nxt_sharp >= quote_yes_px + 1e-6
                    px_contract = round(1.0 - quote_yes_px, 4)
                    mk5 = ((1.0 - m5) - px_contract) if m5 is not None else None
                    mk15 = ((1.0 - m15) - px_contract) if m15 is not None else None
                    mk60 = ((1.0 - m60) - px_contract) if m60 is not None else None
                    mkcl = ((1.0 - mclose) - px_contract) if mclose is not None else None
                pess_fill = tt_fill or opp_cross or sh_cross
                quote_events.append({
                    "book_type": book_type,
                    "series": cur["series"],
                    "sport": cur["sport"],
                    "stat": cur["stat"],
                    "ticker": tk,
                    "ts_utc": cur["ts_utc"],
                    "poll_interval_sec": float(cur.get("poll_interval_sec", 90.0)),
                    "side": side,
                    "quote_yes_px": quote_yes_px,
                    "contract_px": px_contract,
                    "fair_yes": fair,
                    "is_exact_strike": bool(cur.get("is_exact_strike")),
                    "trade_through_fill": bool(tt_fill),
                    "pessimistic_fill": bool(pess_fill),
                    "maker_fee_actual_c": 0.0,  # all prop series are fee_type=quadratic
                    "maker_fee_100lot_c": round(0.0175 * px_contract * (1.0 - px_contract) * 100.0, 3),  # max 0.438c/contract
                    "maker_fee_1lot_c": round(rlb.maker_fee(px_contract) * 100.0, 3),  # 1c minimum ceil-to-cent on 1-lot
                    "markout_5m_c": round(mk5 * 100.0, 3) if mk5 is not None else None,
                    "markout_15m_c": round(mk15 * 100.0, 3) if mk15 is not None else None,
                    "markout_60m_c": round(mk60 * 100.0, 3) if mk60 is not None else None,
                    "markout_close_c": round(mkcl * 100.0, 3) if mkcl is not None else None,
                })

            # Book A: Edge-Only Resting (post only side with >= 0.5c edge vs sharp fair)
            edge_y = fair - q_bid
            edge_n = (1.0 - fair) - (1.0 - q_ask)
            if edge_y >= edge_n and edge_y >= 0.005:
                check_side("YES", q_bid, "edge_only")
            elif edge_n > edge_y and edge_n >= 0.005:
                check_side("NO", q_ask, "edge_only")

            # Book B: Two-Sided Spread Capture
            check_side("YES", q_bid, "two_sided")
            check_side("NO", q_ask, "two_sided")

    qdf = pd.DataFrame(quote_events)
    if len(qdf) == 0:
        return {
            "status": "ok_no_wide_quotes_yet",
            "n_book_snaps": int(len(books)),
            "n_trades": int(len(trades)),
            "poll_interval_sec_limitation": float(books["poll_interval_sec"].median()),
        }

    # Check settlements for any settled tickers
    settled_map = fetch_settled_outcomes(sorted(qdf["ticker"].unique()))
    qdf["settlement_yes"] = qdf["ticker"].map(settled_map)
    qdf["realized_0c_c"] = np.where(
        qdf["settlement_yes"].notna(),
        np.where(qdf["side"] == "YES", qdf["settlement_yes"] - qdf["contract_px"], (1.0 - qdf["settlement_yes"]) - qdf["contract_px"]) * 100.0,
        np.nan,
    )

    summary = {
        "status": "ok",
        "n_book_snaps": int(len(books)),
        "n_trades": int(len(trades)),
        "poll_interval_sec_limitation": float(books["poll_interval_sec"].median()),
        "books": {},
    }
    for (btype, ser), grp in qdf.groupby(["book_type", "series"]):
        key = f"{btype}:{ser}"
        d = {
            "n_quotes": int(len(grp)),
            "n_tickers": int(grp["ticker"].nunique()),
            "tt_fills": int(grp["trade_through_fill"].sum()),
            "tt_fill_rate_pct": round(100.0 * float(grp["trade_through_fill"].mean()), 2),
            "pess_fills": int(grp["pessimistic_fill"].sum()),
            "pess_fill_rate_pct": round(100.0 * float(grp["pessimistic_fill"].mean()), 2),
        }
        for rule_name, mask_col in [("trade_through", "trade_through_fill"), ("pessimistic_touch", "pessimistic_fill")]:
            f = grp[grp[mask_col]]
            if len(f):
                d[rule_name] = {
                    "n_fills": int(len(f)),
                    "mean_markout_5m_0c": round(float(f["markout_5m_c"].dropna().mean()), 3) if f["markout_5m_c"].notna().any() else None,
                    "mean_markout_15m_0c": round(float(f["markout_15m_c"].dropna().mean()), 3) if f["markout_15m_c"].notna().any() else None,
                    "mean_markout_60m_0c": round(float(f["markout_60m_c"].dropna().mean()), 3) if f["markout_60m_c"].notna().any() else None,
                    "mean_markout_close_0c": round(float(f["markout_close_c"].dropna().mean()), 3) if f["markout_close_c"].notna().any() else None,
                    "mean_markout_close_stress_044c": round(float((f["markout_close_c"] - f["maker_fee_100lot_c"]).dropna().mean()), 3) if f["markout_close_c"].notna().any() else None,
                    "mean_markout_close_stress_1lot_c": round(float((f["markout_close_c"] - f["maker_fee_1lot_c"]).dropna().mean()), 3) if f["markout_close_c"].notna().any() else None,
                    "mean_realized_0c": round(float(f["realized_0c_c"].dropna().mean()), 3) if f["realized_0c_c"].notna().any() else None,
                }
        summary["books"][key] = d

    (OUT_DIR / "paper_quoting_summary.json").write_text(json.dumps(summary, indent=2))
    qdf.to_parquet(OUT_DIR / "paper_quotes_ledger.parquet", index=False)
    return summary


if __name__ == "__main__":
    res = grade_paper_books()
    print(json.dumps(res, indent=2))
