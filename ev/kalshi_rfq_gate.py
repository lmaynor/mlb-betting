"""ev.kalshi_rfq_gate -- offline shadow-gate scorer for the Dec 20-23 Kalshi RFQ shadow run.

Pure offline analysis over local tape JSONL and settlements JSONL files (no network, no GCS SDK).

Inputs:
  Tape JSONL        Recorder schema v2 JSONL records. `kind == "rfq"` records carry disposition, plan, no_bid,
                    ev_per_contract, p_yes_true, contracts_fp_num, target_cost_dollars_num, legs (each with
                    age_sec, sport, ticker), rfq_id, market_ticker (top-level or nested in `rfq`), and ts.
                    `kind == "followup"` records carry rfq_id, market_ticker, and trades (each with
                    no_price_dollars and created_time).
  Settlements JSONL Lines of `{"ticker": <combo market ticker>, "result": "yes" | "no" | null}`.
                    `null` (None) means the venue was queried with no outcome (an unrecovered settlement gap);
                    a market ticker absent from the file is treated as pending.

Gate bars (each returns {"status": "PASS" | "FAIL" | "INCOMPLETE", "n": int, "value": float | None}):
  1. settlement_parity  Population: would_fill fires. Matched = settlement in ("yes", "no"); gaps = settlement
                        present with result None; pending = ticker absent from settlements. PASS iff gaps == 0,
                        pending == 0, and matched >= 1; FAIL iff gaps > 0; else INCOMPLETE. Value is
                        matched / (matched + gaps) when matched + gaps > 0 else None; n is fill count.
  2. admitted_flow      PASS iff nfl_admitted >= 25 or total_admitted >= 40, else FAIL. n is total_admitted,
                        value is float(nfl_admitted).
  3. edge_pooled_c      Mean net_edge_c over admitted + quoted fires, where net_edge_c =
                        (ev_per_contract - taker_fee(no_bid, 100, 0.5) / 100.0) * 100.0 (pre-fee tape EV minus
                        maker fee reserve at PricerConfig.maker_fee_mult = 0.5, in cents). PASS iff >= 4.0;
                        FAIL iff < 4.0; INCOMPLETE iff n == 0.
  4. edge_nfl_c         Same net_edge_c mean restricted to NFL admitted + quoted fires (any leg ticker starting
                        with "KXNFL" or leg sport == "nfl"). PASS iff >= 6.0; FAIL iff < 6.0; INCOMPLETE iff n == 0.
  5. competitiveness    Over admitted fires with a non-None clearing_no_price (earliest followup trade by
                        created_time, matched by rfq_id first then market_ticker): share with
                        quoted and no_bid >= clearing_no_price - 1e-9. PASS iff share >= 0.25; FAIL iff < 0.25;
                        INCOMPLETE iff denominator == 0.
  6. stale_leg          Neon Question 6 split bar (replaces the original < 5% of legs > 180s bar, which the
                        600-900s consensus feed cadence made undecidable: 108 of 108 Dec 2 legs exceeded 180s).
                        Per admitted fire, max_leg_age_sec = max age_sec over the fire's legs that carry a
                        non-None age_sec (the same age_sec the pricer's max_staleness_sec gate enforces:
                        rfq arrival ts minus the leg's consensus-snapshot ts). FAIL iff any admitted fire has
                        max_leg_age_sec > 1500 (a leak past the pricer's own ceiling), or the share of admitted
                        fires with max_leg_age_sec > 1200 is >= 0.05 (missed-poll / feed-stall cap); PASS
                        otherwise; INCOMPLETE iff no admitted fire carries an aged leg. n is the number of
                        admitted fires with at least one aged leg; value is the share over 1200. A non-gating
                        exhibit (result["exhibits"]["stale_leg_age"]) reports p50 / p90 / p95 / max of
                        max_leg_age_sec plus the percent of fires over 900s and over 180s.
  7. z_cal              Over would_fill fires with a settled result ("yes" | "no") and non-None p_yes_true.
                        Conventions: our shadow quote lays NO, so our side wins (settlement_price = 1.0) when the
                        combo result is "no" and loses (0.0) when "yes"; our predicted win probability is
                        consensus_close = 1.0 - p_yes_true. Scored via ev.maker_settlement.z_cal. PASS iff
                        z is not None and z >= -2.0; FAIL iff z < -2.0; INCOMPLETE iff z is None.

Overall verdict: PASS iff every bar is PASS; FAIL iff any bar is FAIL; else INCOMPLETE.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Iterable, Mapping, Sequence

from ev.maker_settlement import z_cal as _house_z_cal
from mlb.execution.kalshi.fees import taker_fee

MAKER_FEE_MULT = 0.5
# Neon Question 6 split stale-leg bar (per admitted fire, on max_leg_age_sec).
STALE_HARD_CAP_SEC = 1500.0   # pricer's own max_staleness_sec ceiling: any fire over it is a leak -> FAIL
STALE_STALL_CAP_SEC = 1200.0  # missed-poll / feed-stall cap: >= 5% of fires over it -> FAIL
STALE_STALL_SHARE = 0.05
PRICE_EPS = 1e-9


@dataclass(frozen=True)
class Fire:
    rfq_id: str
    market_ticker: str
    ts: float | None
    disposition: str | None
    plan: str | None
    no_bid: float | None
    ev_per_contract: float | None
    p_yes_true: float | None
    contracts_fp_num: float | None
    target_cost_dollars_num: float | None
    legs: tuple[dict[str, Any], ...]
    admitted: bool
    quoted: bool
    is_nfl: bool
    clearing_no_price: float | None
    competitive: bool
    would_fill: bool
    net_edge_c: float | None
    contracts: float | None


def _opt_float(val: Any) -> float | None:
    if val is None or val == "":
        return None
    return float(val)


def _trade_sort_key(trade: Mapping[str, Any]) -> tuple[int, float, str]:
    ct = trade.get("created_time")
    if isinstance(ct, (int, float)):
        return (0, float(ct), "")
    if isinstance(ct, str) and ct:
        try:
            return (0, datetime.fromisoformat(ct.replace("Z", "+00:00")).timestamp(), ct)
        except ValueError:
            return (1, 0.0, ct)
    return (2, 0.0, "")


def _clearing_price(
    rfq_id: str,
    market_ticker: str,
    by_rfq_id: Mapping[str, Sequence[Mapping[str, Any]]],
    by_market: Mapping[str, Sequence[Mapping[str, Any]]],
) -> float | None:
    if rfq_id and rfq_id in by_rfq_id:
        trades = by_rfq_id[rfq_id]
    elif market_ticker and market_ticker in by_market:
        trades = by_market[market_ticker]
    else:
        return None
    valid = [t for t in trades if isinstance(t, Mapping) and t.get("no_price_dollars") is not None]
    if not valid:
        return None
    earliest = min(valid, key=_trade_sort_key)
    return float(earliest["no_price_dollars"])


def _derive_fire(
    rec: Mapping[str, Any],
    by_rfq_id: Mapping[str, Sequence[Mapping[str, Any]]],
    by_market: Mapping[str, Sequence[Mapping[str, Any]]],
) -> Fire:
    rfq_id = str(rec.get("rfq_id") or "")
    nested_rfq = rec.get("rfq") if isinstance(rec.get("rfq"), Mapping) else {}
    market_ticker = str(rec.get("market_ticker") or nested_rfq.get("market_ticker") or "")
    ts = _opt_float(rec.get("ts"))
    disposition = rec.get("disposition")
    plan = rec.get("plan")
    no_bid = _opt_float(rec.get("no_bid"))
    ev_per_contract = _opt_float(rec.get("ev_per_contract"))
    p_yes_true = _opt_float(rec.get("p_yes_true"))
    contracts_fp_num = _opt_float(rec.get("contracts_fp_num"))
    target_cost_dollars_num = _opt_float(rec.get("target_cost_dollars_num"))
    raw_legs = rec.get("legs") or ()
    legs = tuple(dict(leg) for leg in raw_legs if isinstance(leg, Mapping))

    admitted = disposition == "ADMITTED_FIRE"
    quoted = plan == "QUOTE" and no_bid is not None
    is_nfl = any(
        str(leg.get("ticker") or "").startswith("KXNFL") or leg.get("sport") == "nfl"
        for leg in legs
    )
    clearing_no_price = _clearing_price(rfq_id, market_ticker, by_rfq_id, by_market)
    competitive = quoted and clearing_no_price is not None and no_bid >= clearing_no_price - PRICE_EPS
    would_fill = admitted and competitive

    if quoted and ev_per_contract is not None:
        fee_per_contract = taker_fee(no_bid, 100, MAKER_FEE_MULT) / 100.0
        net_edge_c: float | None = (ev_per_contract - fee_per_contract) * 100.0
    else:
        net_edge_c = None

    if contracts_fp_num is not None and contracts_fp_num > 0:
        contracts: float | None = contracts_fp_num
    elif target_cost_dollars_num and no_bid is not None and 0.0 < no_bid < 1.0:
        contracts = target_cost_dollars_num / (1.0 - no_bid)
    elif target_cost_dollars_num and no_bid == 0.0:
        contracts = None
    else:
        contracts = None

    return Fire(
        rfq_id=rfq_id,
        market_ticker=market_ticker,
        ts=ts,
        disposition=disposition,
        plan=plan,
        no_bid=no_bid,
        ev_per_contract=ev_per_contract,
        p_yes_true=p_yes_true,
        contracts_fp_num=contracts_fp_num,
        target_cost_dollars_num=target_cost_dollars_num,
        legs=legs,
        admitted=admitted,
        quoted=quoted,
        is_nfl=is_nfl,
        clearing_no_price=clearing_no_price,
        competitive=competitive,
        would_fill=would_fill,
        net_edge_c=net_edge_c,
        contracts=contracts,
    )


def load_fires(paths: Iterable[str | os.PathLike[str]]) -> list[Fire]:
    """Read tape JSONL files, join followup trades onto RFQ records, and derive Fire rows."""
    rfq_records: list[dict[str, Any]] = []
    by_rfq_id: dict[str, list[dict[str, Any]]] = {}
    by_market: dict[str, list[dict[str, Any]]] = {}

    for path in paths:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                kind = rec.get("kind")
                if kind == "rfq":
                    rfq_records.append(rec)
                elif kind == "followup":
                    trades = [t for t in (rec.get("trades") or ()) if isinstance(t, dict)]
                    rid = str(rec.get("rfq_id") or "")
                    mtk = str(rec.get("market_ticker") or "")
                    if rid:
                        by_rfq_id.setdefault(rid, []).extend(trades)
                    if mtk:
                        by_market.setdefault(mtk, []).extend(trades)

    return [_derive_fire(rec, by_rfq_id, by_market) for rec in rfq_records]


def load_settlements(path: str | os.PathLike[str]) -> dict[str, str | None]:
    """Read a settlements JSONL file mapping combo market ticker -> 'yes' | 'no' | None."""
    out: dict[str, str | None] = {}
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            ticker = str(rec.get("ticker") or "")
            if ticker:
                out[ticker] = rec.get("result")
    return out


def _bar(status: str, n: int, value: float | None) -> dict[str, Any]:
    return {"status": status, "n": n, "value": value}


def _percentile(sorted_vals: Sequence[float], q: float) -> float:
    """Linear-interpolation percentile of an ascending-sorted, non-empty sequence."""
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    pos = q * (len(sorted_vals) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = pos - lo
    return float(sorted_vals[lo]) * (1.0 - frac) + float(sorted_vals[hi]) * frac


def _score_edge_bar(edges: Sequence[float], threshold_c: float) -> dict[str, Any]:
    if not edges:
        return _bar("INCOMPLETE", 0, None)
    mean_c = sum(edges) / len(edges)
    return _bar("PASS" if mean_c >= threshold_c else "FAIL", len(edges), mean_c)


def score(fires: Sequence[Fire], settlements: Mapping[str, str | None]) -> dict[str, Any]:
    """Score derived Fire records and settlements against the 7 shadow-gate bars."""
    admitted_fires = [f for f in fires if f.admitted]
    nfl_admitted_fires = [f for f in admitted_fires if f.is_nfl]
    quoted_fires = [f for f in fires if f.quoted]
    fills = [f for f in fires if f.would_fill]

    # 1. settlement_parity
    matched = gaps = pending = 0
    for f in fills:
        if f.market_ticker not in settlements:
            pending += 1
        elif settlements[f.market_ticker] in ("yes", "no"):
            matched += 1
        else:
            gaps += 1
    if gaps > 0:
        parity_status = "FAIL"
    elif pending == 0 and matched >= 1:
        parity_status = "PASS"
    else:
        parity_status = "INCOMPLETE"
    parity_value = (matched / max(matched + gaps, 1)) if (matched + gaps) > 0 else None
    settlement_parity_bar = _bar(parity_status, len(fills), parity_value)

    # 2. admitted_flow
    total_admitted = len(admitted_fires)
    nfl_admitted = len(nfl_admitted_fires)
    flow_status = "PASS" if (nfl_admitted >= 25 or total_admitted >= 40) else "FAIL"
    admitted_flow_bar = _bar(flow_status, total_admitted, float(nfl_admitted))

    # 3 & 4. edge_pooled_c, edge_nfl_c
    pooled_edges = [f.net_edge_c for f in admitted_fires if f.quoted and f.net_edge_c is not None]
    nfl_edges = [f.net_edge_c for f in nfl_admitted_fires if f.quoted and f.net_edge_c is not None]
    edge_pooled_bar = _score_edge_bar(pooled_edges, 4.0)
    edge_nfl_bar = _score_edge_bar(nfl_edges, 6.0)

    # 5. competitiveness
    with_clear = [f for f in admitted_fires if f.clearing_no_price is not None]
    if not with_clear:
        comp_bar = _bar("INCOMPLETE", 0, None)
    else:
        comp_share = sum(1 for f in with_clear if f.competitive) / len(with_clear)
        comp_bar = _bar("PASS" if comp_share >= 0.25 else "FAIL", len(with_clear), comp_share)

    # 6. stale_leg (Neon Question 6 split bar, per admitted fire on max_leg_age_sec)
    fire_max_ages = [
        max(float(leg["age_sec"]) for leg in f.legs if leg.get("age_sec") is not None)
        for f in admitted_fires
        if any(leg.get("age_sec") is not None for leg in f.legs)
    ]
    if not fire_max_ages:
        stale_bar = _bar("INCOMPLETE", 0, None)
        stale_exhibit: dict[str, Any] = {
            "n_fires": 0, "p50_sec": None, "p90_sec": None, "p95_sec": None, "max_sec": None,
            "pct_over_900": None, "pct_over_180": None,
        }
    else:
        n_fires = len(fire_max_ages)
        over_stall = sum(1 for age in fire_max_ages if age > STALE_STALL_CAP_SEC)
        stall_share = over_stall / n_fires
        any_leak = any(age > STALE_HARD_CAP_SEC for age in fire_max_ages)
        stale_status = "FAIL" if (any_leak or stall_share >= STALE_STALL_SHARE) else "PASS"
        stale_bar = _bar(stale_status, n_fires, stall_share)
        ordered = sorted(fire_max_ages)
        stale_exhibit = {
            "n_fires": n_fires,
            "p50_sec": _percentile(ordered, 0.50),
            "p90_sec": _percentile(ordered, 0.90),
            "p95_sec": _percentile(ordered, 0.95),
            "max_sec": float(ordered[-1]),
            "pct_over_900": 100.0 * sum(1 for age in fire_max_ages if age > 900.0) / n_fires,
            "pct_over_180": 100.0 * sum(1 for age in fire_max_ages if age > 180.0) / n_fires,
        }

    # 7. z_cal
    z_records = []
    for f in fills:
        res = settlements.get(f.market_ticker)
        if res in ("yes", "no") and f.p_yes_true is not None:
            z_records.append({
                "settlement_status": "SETTLED",
                "settlement_price": 1.0 if res == "no" else 0.0,
                "consensus_close": 1.0 - f.p_yes_true,
            })
    z_val, z_n = _house_z_cal(z_records)
    if z_val is None:
        z_status = "INCOMPLETE"
    elif z_val >= -2.0:
        z_status = "PASS"
    else:
        z_status = "FAIL"
    z_cal_bar = _bar(z_status, z_n, z_val)

    bars = {
        "settlement_parity": settlement_parity_bar,
        "admitted_flow": admitted_flow_bar,
        "edge_pooled_c": edge_pooled_bar,
        "edge_nfl_c": edge_nfl_bar,
        "competitiveness": comp_bar,
        "stale_leg": stale_bar,
        "z_cal": z_cal_bar,
    }

    statuses = [b["status"] for b in bars.values()]
    if all(s == "PASS" for s in statuses):
        verdict = "PASS"
    elif any(s == "FAIL" for s in statuses):
        verdict = "FAIL"
    else:
        verdict = "INCOMPLETE"

    return {
        "verdict": verdict,
        "bars": bars,
        "exhibits": {"stale_leg_age": stale_exhibit},
        "counts": {
            "fires": len(fires),
            "admitted": total_admitted,
            "nfl_admitted": nfl_admitted,
            "quoted": len(quoted_fires),
            "would_fill": len(fills),
        },
    }
