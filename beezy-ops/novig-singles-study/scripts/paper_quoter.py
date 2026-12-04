#!/usr/bin/env python3
"""Work items 2+3 (grading half) — Synchronized edge grading + paper quoting (N1/N2/N5/N6).

Reads the banked forward capture (books_*.jsonl, trades_*.jsonl, sharp_*.jsonl) and:

TAKE GRADES (N1): for every pregame snapshot (T-4h..T-15m) with a sharp fair at the
market's strike, the executable take EV on both sides vs Novig's live ask, net of
(a) the taker fee as actually charged pregame (WHEN_LIVE -> 0c) and (b) a stress
fee at the market's full coefficient. No midpoint or last-trade grading.

PAPER BOOKS (N2), graded separately, window T-4h..T-15m, spreads >= 5c, 1c inside
the touch (snapped to Novig's price grid):
  - Book A (edge_only): post only the side where sharp fair beats the quote by
    >= 0.5c. Maker fee 0c; pregame maker credit 0 (no taker fee is collected
    pregame on WHEN_LIVE markets, so there is nothing to share).
  - Book B (two_sided): post both sides.
Exclusions (N3): injury_excluded players are never quoted.
Fill rules (N2): trade_through = a Novig trade print at/through our price in
(t_post, t_next_poll]; pessimistic_touch = trade-through OR next-poll opposing
touch crosses our price OR sharp fair crosses our price.
Markouts (N2): vs sharp de-vigged fair at +5m, +15m, +60m, and pre-tip close.
Realized: attempted via direct public GET of the market (outcome status WIN /
LOSS / bare-decimal FMV price); the public catalog mostly serves OPEN markets,
so realized coverage is reported, never assumed.
Every grade carries poll_interval_sec (N6).
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import requests

sys.path.insert(0, "/home/hatch/workspace/beezy/novig-singles-study/scripts")
import common as cm
from ev.novig.client import snap_price

DATA_DIR = cm.DATA_DIR
OUT_DIR = cm.OUT_DIR
OUT_DIR.mkdir(parents=True, exist_ok=True)
PUBLIC_BASE = "https://api.novig.com"


def load_jsonl_glob(pattern: str) -> pd.DataFrame:
    rows = []
    for p in sorted(DATA_DIR.glob(pattern)):
        for line in p.read_text().splitlines():
            if line.strip():
                rows.append(json.loads(line))
    return pd.DataFrame(rows)


def fetch_settled_outcomes(market_ids: list[str]) -> dict[str, float]:
    """Best-effort realized outcomes: GET each market; if SETTLED, map the Over
    outcome's status (WIN -> 1.0, LOSS -> 0.0, bare decimal -> FMV price)."""
    s = requests.Session()
    s.headers["User-Agent"] = cm.USER_AGENT
    out = {}
    for mid in market_ids:
        try:
            r = s.get(f"{PUBLIC_BASE}/v3/public/catalog/markets/{mid}", timeout=10)
            if r.status_code != 200:
                continue
            m = r.json()
            if m.get("status") != "SETTLED":
                continue
            for o in m.get("outcomes") or []:
                if str(o.get("name", "")).lower().startswith("over"):
                    st = str(o.get("status"))
                    if st == "WIN":
                        out[mid] = 1.0
                    elif st == "LOSS":
                        out[mid] = 0.0
                    elif st == "PUSH":
                        out[mid] = np.nan
                    else:
                        try:
                            out[mid] = float(st)  # FMV price
                        except ValueError:
                            pass
        except Exception:
            continue
    return out


def grade() -> dict:
    books = load_jsonl_glob("books_*.jsonl")
    trades = load_jsonl_glob("trades_*.jsonl")
    if len(books) == 0:
        return {"status": "no_forward_data"}

    books["ts_dt"] = pd.to_datetime(books["ts_utc"], utc=True)
    books = books.sort_values(["market_id", "ts_dt"]).reset_index(drop=True)
    if len(trades):
        trades["tr_dt"] = pd.to_datetime(trades["ts_utc"], utc=True, errors="coerce")
        trades = trades[trades["tr_dt"].notna()].sort_values(["market_id", "tr_dt"])
        trades_by_mkt = {k: g for k, g in trades.groupby("market_id")}
    else:
        trades_by_mkt = {}

    poll_iv = float(books["poll_interval_sec"].median())

    # ---------------- N1 take grades over the whole capture ----------------
    take_rows = []
    win = books[(books["mins_to_start"] >= 15.0) & (books["mins_to_start"] <= 240.0)
                & books["two_sided"] & books["sharp_p_strike"].notna()]
    for _, r in win.iterrows():
        fair = float(r["sharp_p_strike"])
        coef = float(r["fee_coefficient"] or 0.06)
        ev_o = (fair - float(r["best_ask_over"])) * 100.0
        ev_u = ((1.0 - fair) - float(r["best_ask_under"])) * 100.0
        take_rows.append({
            "system": r["system"],
            "best_ev_fee_as_charged_c": max(ev_o, ev_u),
            "best_ev_stress_c": max(ev_o - cm.taker_fee_c(coef, float(r["best_ask_over"])),
                                    ev_u - cm.taker_fee_c(coef, float(r["best_ask_under"]))),
            "exact": bool(r["is_exact_strike"]),
        })
    take_summary = {}
    if take_rows:
        tdf = pd.DataFrame(take_rows)
        for sysid, g in tdf.groupby("system"):
            take_summary[sysid] = {
                "n_snaps": int(len(g)),
                "mean_best_take_ev_fee_as_charged_c": round(float(g["best_ev_fee_as_charged_c"].mean()), 3),
                "median_best_take_ev_fee_as_charged_c": round(float(g["best_ev_fee_as_charged_c"].median()), 3),
                "share_ge_0p5c_fee_as_charged_pct": round(100.0 * float((g["best_ev_fee_as_charged_c"] >= 0.5).mean()), 1),
                "mean_best_take_ev_stress_c": round(float(g["best_ev_stress_c"].mean()), 3),
                "share_ge_0p5c_stress_pct": round(100.0 * float((g["best_ev_stress_c"] >= 0.5).mean()), 1),
            }

    # ---------------- N2 paper books ----------------
    books_by_mkt = {k: g.reset_index(drop=True) for k, g in books.groupby("market_id")}
    events = []
    for mid, g in books_by_mkt.items():
        tr_g = trades_by_mkt.get(mid)
        for i in range(len(g) - 1):
            cur, nxt = g.iloc[i], g.iloc[i + 1]
            if not (15.0 <= float(cur["mins_to_start"]) <= 240.0):
                continue
            if bool(cur.get("injury_excluded")):
                continue
            if not bool(cur.get("two_sided")):
                continue
            spr = cur.get("spread")
            if spr is None or float(spr) < 0.0499:
                continue
            fair = cur.get("sharp_p_strike")
            if fair is None or not np.isfinite(float(fair)):
                continue
            fair = float(fair)
            bid, ask = float(cur["best_bid_over"]), float(cur["best_ask_over"])
            q_bid = float(snap_price(bid + 0.01, "down"))
            q_ask = float(snap_price(ask - 0.01, "up"))
            if q_bid >= q_ask:
                continue

            t0, t1 = cur["ts_dt"], nxt["ts_dt"]
            if tr_g is not None:
                sl = tr_g[(tr_g["tr_dt"] > t0) & (tr_g["tr_dt"] <= t1)]
                sl = sl[sl["implied_over_price"].notna()]
            else:
                sl = pd.DataFrame()
            min_imp = float(sl["implied_over_price"].min()) if len(sl) else None
            max_imp = float(sl["implied_over_price"].max()) if len(sl) else None
            nxt_bid = float(nxt["best_bid_over"]) if pd.notna(nxt["best_bid_over"]) else None
            nxt_ask = float(nxt["best_ask_over"]) if pd.notna(nxt["best_ask_over"]) else None
            nxt_sharp = float(nxt["sharp_p_strike"]) if pd.notna(nxt.get("sharp_p_strike")) else None

            fut = g.iloc[i + 1:]

            def markout_fair(mins_ahead):
                if mins_ahead is None:
                    sub = fut[fut["sharp_p_strike"].notna()]
                    return float(sub["sharp_p_strike"].iloc[-1]) if len(sub) else None
                tgt = t0 + pd.Timedelta(minutes=mins_ahead)
                sub = fut[(fut["ts_dt"] >= tgt) & fut["sharp_p_strike"].notna()]
                return float(sub["sharp_p_strike"].iloc[0]) if len(sub) else None

            m5, m15, m60, mclose = markout_fair(5.0), markout_fair(15.0), markout_fair(60.0), markout_fair(None)

            def check_side(side: str, q_over_px: float, book_type: str):
                if side == "OVER_BID":  # we buy Over at q_bid
                    tt = min_imp is not None and min_imp <= q_over_px + 1e-6
                    opp = nxt_ask is not None and nxt_ask <= q_over_px + 1e-6
                    shx = nxt_sharp is not None and nxt_sharp <= q_over_px - 1e-6
                    mk = lambda f: (f - q_over_px) * 100.0 if f is not None else None
                    contract_px = q_over_px
                else:  # OVER_ASK: we sell Over at q_ask == buy Under at 1-q_ask
                    tt = max_imp is not None and max_imp >= q_over_px - 1e-6
                    opp = nxt_bid is not None and nxt_bid >= q_over_px - 1e-6
                    shx = nxt_sharp is not None and nxt_sharp >= q_over_px + 1e-6
                    mk = lambda f: (q_over_px - f) * 100.0 if f is not None else None
                    contract_px = round(1.0 - q_over_px, 4)
                events.append({
                    "book_type": book_type, "system": cur["system"], "stat": cur["stat"],
                    "market_id": mid, "ts_utc": cur["ts_utc"], "poll_interval_sec": poll_iv,
                    "side": side, "quote_over_px": q_over_px, "contract_px": contract_px,
                    "fair_over": fair, "is_exact_strike": bool(cur.get("is_exact_strike")),
                    "trade_through_fill": bool(tt), "pessimistic_fill": bool(tt or opp or shx),
                    "maker_fee_c": 0.0, "maker_credit_pregame_c": 0.0,
                    "markout_5m_c": mk(m5), "markout_15m_c": mk(m15),
                    "markout_60m_c": mk(m60), "markout_close_c": mk(mclose),
                })

            # Book A: edge-only (post the better side if its edge >= 0.5c)
            edge_bid = fair - q_bid
            edge_ask = q_ask - fair
            if edge_bid >= edge_ask and edge_bid >= 0.005:
                check_side("OVER_BID", q_bid, "edge_only")
            elif edge_ask > edge_bid and edge_ask >= 0.005:
                check_side("OVER_ASK", q_ask, "edge_only")
            # Book B: two-sided
            check_side("OVER_BID", q_bid, "two_sided")
            check_side("OVER_ASK", q_ask, "two_sided")

    summary = {
        "status": "ok",
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "n_book_snaps": int(len(books)), "n_trades": int(len(trades)),
        "poll_interval_sec_limitation": poll_iv,
        "take_grades_n1": take_summary,
        "books": {},
    }
    qdf = pd.DataFrame(events)
    if len(qdf) == 0:
        summary["status"] = "ok_no_wide_quotes_yet"
        (OUT_DIR / "paper_quoting_summary.json").write_text(json.dumps(summary, indent=2))
        return summary

    settled = fetch_settled_outcomes(sorted(qdf["market_id"].unique()))
    qdf["settlement_over"] = qdf["market_id"].map(settled)
    qdf["realized_c"] = np.where(
        qdf["settlement_over"].notna(),
        np.where(qdf["side"] == "OVER_BID",
                 qdf["settlement_over"] - qdf["contract_px"],
                 (1.0 - qdf["settlement_over"]) - qdf["contract_px"]) * 100.0,
        np.nan,
    )
    summary["settled_markets_found"] = len(settled)
    for (btype, sysid), grp in qdf.groupby(["book_type", "system"]):
        d = {"n_quotes": int(len(grp)), "n_markets": int(grp["market_id"].nunique()),
             "tt_fills": int(grp["trade_through_fill"].sum()),
             "tt_fill_rate_pct": round(100.0 * float(grp["trade_through_fill"].mean()), 2),
             "pess_fills": int(grp["pessimistic_fill"].sum()),
             "pess_fill_rate_pct": round(100.0 * float(grp["pessimistic_fill"].mean()), 2)}
        for rule, col in (("trade_through", "trade_through_fill"), ("pessimistic_touch", "pessimistic_fill")):
            f = grp[grp[col]]
            if len(f):
                d[rule] = {
                    "n_fills": int(len(f)),
                    "mean_markout_5m_c": round(float(f["markout_5m_c"].mean()), 3) if f["markout_5m_c"].notna().any() else None,
                    "mean_markout_15m_c": round(float(f["markout_15m_c"].mean()), 3) if f["markout_15m_c"].notna().any() else None,
                    "mean_markout_60m_c": round(float(f["markout_60m_c"].mean()), 3) if f["markout_60m_c"].notna().any() else None,
                    "mean_markout_close_c": round(float(f["markout_close_c"].mean()), 3) if f["markout_close_c"].notna().any() else None,
                    "mean_realized_c": round(float(f["realized_c"].mean()), 3) if f["realized_c"].notna().any() else None,
                }
        summary["books"][f"{btype}:{sysid}"] = d

    qdf.to_parquet(OUT_DIR / "paper_quotes_ledger.parquet", index=False)
    (OUT_DIR / "paper_quoting_summary.json").write_text(json.dumps(summary, indent=2))
    return summary


if __name__ == "__main__":
    print(json.dumps(grade(), indent=2))
