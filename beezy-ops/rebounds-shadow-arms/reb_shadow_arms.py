#!/usr/bin/env python3
"""Parallel read-only shadow arms for bottom-up NBA rebounds (MOD-REB-v2, RUL-20261202-C Q3)."""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

EPS = 1e-12
SLICE_LO, SLICE_HI = 0.40, 0.48
BAND_LO, BAND_HI = 0.20, 0.80
DEFAULT_BANKROLL = 302.47
DEFAULT_EV_FLOOR = 0.025
DEFAULT_MAX_SPREAD = 0.04
DEFAULT_MIN_DEPTH_USD = 10.0
DEFAULT_MAX_BOOK_AGE_S = 30.0
KELLY_FRACTION = 0.25


@dataclass(frozen=True)
class ArmConfig:
    name: str
    w_model: float
    wall: float


ARMS: tuple[ArmConfig, ...] = (
    ArmConfig("Challenger_B1", 0.23, 0.48),
    ArmConfig("Challenger_B2", 0.23, 0.40),
    ArmConfig("Sensitivity_B3", 0.35, 0.48),
)


def _as_float(val: Any) -> float | None:
    if val is None or isinstance(val, bool):
        return None
    try:
        f = float(val)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def _as_prob(val: Any) -> float | None:
    f = _as_float(val)
    return f if f is not None and 0.0 <= f <= 1.0 else None


def _norm_str(val: Any) -> str:
    return "" if val is None or (isinstance(val, float) and math.isnan(val)) else str(val).strip()


def _strike_key(val: Any) -> float | None:
    f = _as_float(val)
    return round(f, 4) if f is not None else None


def _sanitize_json(obj: Any) -> Any:
    if isinstance(obj, dict):
        return {k: _sanitize_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_sanitize_json(v) for v in obj]
    if isinstance(obj, (np.integer,)):
        return int(obj)
    if isinstance(obj, (np.floating, float)):
        f = float(obj)
        return f if math.isfinite(f) else None
    if isinstance(obj, (np.bool_,)):
        return bool(obj)
    try:
        if pd.isna(obj):
            return None
    except (TypeError, ValueError):
        pass
    return obj


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            s = line.strip()
            if s:
                rows.append(json.loads(s))
    return rows


def _write_jsonl(path: Path, rows: list[dict[str, Any]], protected: set[Path]) -> None:
    rp = path.resolve()
    if rp in protected:
        raise ValueError(f"Refusing to overwrite read-only input path: {rp}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(_sanitize_json(r), allow_nan=False) + "\n")


def _write_json(path: Path, payload: dict[str, Any], protected: set[Path]) -> None:
    rp = path.resolve()
    if rp in protected:
        raise ValueError(f"Refusing to overwrite read-only input path: {rp}")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as fh:
        json.dump(_sanitize_json(payload), fh, indent=2, allow_nan=False)
        fh.write("\n")


def _load_reb_index(
    path: Path,
) -> tuple[dict[tuple[str, str], dict[str, Any]], dict[tuple[str, str, str, float | None], dict[str, Any]]]:
    if path.suffix.lower() in {".parquet", ".pq"}:
        records = pd.read_parquet(path).to_dict(orient="records")
    else:
        records = _read_jsonl(path)
    by_ticker: dict[tuple[str, str], dict[str, Any]] = {}
    by_composite: dict[tuple[str, str, str, float | None], dict[str, Any]] = {}
    for rec in records:
        d = _norm_str(rec.get("date"))
        tk = _norm_str(rec.get("ticker"))
        if d and tk:
            by_ticker[(d, tk)] = rec
        comp = (d, _norm_str(rec.get("game")).lower(), _norm_str(rec.get("player")).lower(), _strike_key(rec.get("strike")))
        if d and comp[2]:
            by_composite[comp] = rec
    return by_ticker, by_composite


def _lookup_reb_row(
    desk_row: dict[str, Any],
    by_ticker: dict[tuple[str, str], dict[str, Any]],
    by_composite: dict[tuple[str, str, str, float | None], dict[str, Any]],
) -> tuple[float | None, str | None]:
    d = _norm_str(desk_row.get("date"))
    tk = _norm_str(desk_row.get("ticker"))
    match = by_ticker.get((d, tk))
    if match is None:
        comp = (
            d,
            _norm_str(desk_row.get("game")).lower(),
            _norm_str(desk_row.get("player")).lower(),
            _strike_key(desk_row.get("strike")),
        )
        match = by_composite.get(comp)
    if match is None:
        return None, "NO_REB_ROW"
    # Strictly consume p_reb_cal only; p_reb_raw is never read.
    p_cal = _as_prob(match.get("p_reb_cal"))
    if p_cal is None:
        return None, "MISSING_CALIBRATED_PROB"
    return p_cal, None


def _resolve_consensus(row: dict[str, Any]) -> tuple[float | None, str | None]:
    for field in ("p_panel_over", "p_panel"):
        val = _as_prob(row.get(field))
        if val is not None:
            return val, f"desk.{field}"
    prob_source = _norm_str(row.get("prob_source")).lower()
    if any(tok in prob_source for tok in ("panel", "bestbook", "consensus")):
        val = _as_prob(row.get("p_model_over"))
        if val is not None:
            return val, "desk.p_model_over"
    witness = row.get("witness")
    if isinstance(witness, dict):
        val = _as_prob(witness.get("p_mkt_over_median"))
        if val is not None:
            return val, "witness.p_mkt_over_median"
    return None, None


def _price_verdict(
    row: dict[str, Any],
    max_spread: float,
    min_depth_usd: float,
    max_book_age_s: float,
) -> str:
    ask_side = _as_prob(row.get("ask_side"))
    if ask_side is None or ask_side <= 0.0 or ask_side >= 1.0:
        return "FAIL_ASK_MISSING"
    yes_bid = _as_prob(row.get("kalshi_yes_bid"))
    yes_ask = _as_prob(row.get("kalshi_yes_ask"))
    if yes_bid is None or yes_ask is None:
        return "FAIL_SPREAD_UNAVAILABLE"
    spread = yes_ask - yes_bid
    if spread < -EPS or spread > max_spread + EPS:
        return "FAIL_SPREAD_WIDE"
    depth = _as_float(row.get("depth_side"))
    if depth is None or depth < min_depth_usd - EPS:
        return "FAIL_DEPTH_THIN"
    age = _as_float(row.get("book_age_s"))
    if age is None or age < -EPS or age > max_book_age_s + EPS:
        return "FAIL_BOOK_STALE"
    if _as_float(row.get("fee_per_contract")) is None:
        return "FAIL_FEE_MISSING"
    return "PRICE_PASS"


def _quarter_kelly_size(p_side: float, ask_side: float, fee: float, bankroll: float) -> tuple[int, float]:
    cost = ask_side + fee
    if cost <= 0.0 or cost >= 1.0 or p_side <= cost:
        return 0, 0.0
    f_q = KELLY_FRACTION * (p_side - cost) / (1.0 - cost)
    usd_target = bankroll * f_q
    contracts = int(math.floor(usd_target / cost))
    return contracts, round(contracts * cost, 4)


def score_slate(
    decisions_path: Path,
    reb_path: Path,
    out_dir: Path,
    *,
    max_book_age_s: float = DEFAULT_MAX_BOOK_AGE_S,
    bankroll: float = DEFAULT_BANKROLL,
    ev_floor: float = DEFAULT_EV_FLOOR,
    max_spread: float = DEFAULT_MAX_SPREAD,
    min_depth_usd: float = DEFAULT_MIN_DEPTH_USD,
) -> dict[str, Any]:
    protected = {decisions_path.resolve(), reb_path.resolve()}
    desk_rows = _read_jsonl(decisions_path)
    by_ticker, by_composite = _load_reb_index(reb_path)

    all_summaries: dict[str, Any] = {}
    for arm in ARMS:
        out_rows: list[dict[str, Any]] = []
        fire_rows: list[dict[str, Any]] = []
        unpriced_counts: Counter[str] = Counter()
        pv_fail_counts: Counter[str] = Counter()
        rows_priced = 0
        fires = 0
        slice_would_be_pre_wall = 0
        slice_fires = 0

        for row in desk_rows:
            pv = _price_verdict(row, max_spread, min_depth_usd, max_book_age_s)
            if pv != "PRICE_PASS":
                pv_fail_counts[pv] += 1

            p_reb_cal, reb_err = _lookup_reb_row(row, by_ticker, by_composite)
            p_consensus, consensus_src = _resolve_consensus(row)
            if reb_err is not None:
                unpriced_reason: str | None = reb_err
            elif p_consensus is None:
                unpriced_reason = "NO_CONSENSUS"
            else:
                unpriced_reason = None

            side = _norm_str(row.get("side")).lower()
            is_over = side == "yes"
            ask_side = _as_prob(row.get("ask_side"))
            fee = _as_float(row.get("fee_per_contract"))

            p_blend: float | None = None
            p_blend_side: float | None = None
            net_edge: float | None = None
            in_slice_40_48 = False
            would_be_slice_fire = False

            if unpriced_reason is None:
                rows_priced += 1
                assert p_reb_cal is not None and p_consensus is not None
                p_blend = arm.w_model * p_reb_cal + (1.0 - arm.w_model) * p_consensus
                p_blend_side = p_blend if is_over else (1.0 - p_blend)
                in_slice_40_48 = is_over and (SLICE_LO - EPS <= p_blend < SLICE_HI - EPS)
                if ask_side is not None and fee is not None:
                    net_edge = p_blend_side - ask_side - fee
            else:
                unpriced_counts[unpriced_reason] += 1

            # Gating order: 1. Price verdict -> 2. Priced check & EV floor -> 3. Wall / band -> 4. FIRE
            size_contracts = 0
            size_usd = 0.0
            if pv != "PRICE_PASS":
                reason = pv
            elif unpriced_reason is not None:
                reason = unpriced_reason
            elif side not in {"yes", "no"}:
                reason = "INVALID_SIDE"
            elif net_edge is None or net_edge < ev_floor - EPS:
                reason = "NO_EDGE"
            else:
                if in_slice_40_48:
                    would_be_slice_fire = True
                    slice_would_be_pre_wall += 1
                assert p_blend is not None and p_blend_side is not None and ask_side is not None and fee is not None
                if is_over:
                    if p_blend < arm.wall - EPS:
                        reason = "WALL_BLOCK_OVER"
                    elif p_blend > BAND_HI + EPS:
                        reason = "BAND_BLOCK_OVER_HIGH"
                    else:
                        reason = "FIRE"
                else:
                    if not (BAND_LO - EPS <= p_blend_side <= BAND_HI + EPS):
                        reason = "BAND_BLOCK_UNDER"
                    else:
                        reason = "FIRE"

                if reason == "FIRE":
                    size_contracts, size_usd = _quarter_kelly_size(p_blend_side, ask_side, fee, bankroll)
                    fires += 1
                    if in_slice_40_48:
                        slice_fires += 1

            rec = dict(row)
            rec["incumbent_p_model_over"] = _as_prob(row.get("p_model_over"))
            rec["incumbent_p_model_side"] = _as_prob(row.get("p_model_side"))
            rec["incumbent_reason"] = row.get("reason")
            # Desk-schema fields recomputed for the shadow arm
            rec["mode"] = "shadow"
            rec["prob_source"] = f"shadow:{arm.name}"
            rec["p_model_over"] = round(p_blend, 6) if p_blend is not None else None
            rec["p_model_side"] = round(p_blend_side, 6) if p_blend_side is not None else None
            rec["net_edge_model_pp"] = round(100.0 * net_edge, 6) if net_edge is not None else None
            rec["reason"] = reason
            rec["size_contracts"] = size_contracts
            rec["size_usd"] = size_usd
            rec["stack_e_fired"] = reason == "FIRE"
            # Shadow-arm extension fields
            rec["arm"] = arm.name
            rec["w_model"] = arm.w_model
            rec["wall"] = arm.wall
            rec["p_reb_cal"] = round(p_reb_cal, 6) if p_reb_cal is not None else None
            rec["p_consensus"] = round(p_consensus, 6) if p_consensus is not None else None
            rec["consensus_source"] = consensus_src
            rec["p_blend"] = round(p_blend, 6) if p_blend is not None else None
            rec["p_blend_side"] = round(p_blend_side, 6) if p_blend_side is not None else None
            rec["price_verdict"] = pv
            rec["unpriced_reason"] = unpriced_reason
            rec["in_slice_40_48"] = in_slice_40_48
            rec["would_be_slice_40_48_fire_pre_wall"] = would_be_slice_fire
            rec["outcome_join_key"] = f"{_norm_str(row.get('ticker'))}|{_norm_str(row.get('date'))}"

            out_rows.append(rec)
            if reason == "FIRE":
                fire_rows.append(rec)

        rows_in = len(desk_rows)
        hydration_pct = (rows_priced / rows_in) if rows_in > 0 else None
        summary = {
            "arm": arm.name,
            "w_model": arm.w_model,
            "wall": arm.wall,
            "config": {
                "bankroll": bankroll,
                "kelly_fraction": KELLY_FRACTION,
                "ev_floor": ev_floor,
                "max_spread": max_spread,
                "min_depth_usd": min_depth_usd,
                "max_book_age_s": max_book_age_s,
            },
            "rows_in": rows_in,
            "rows_priced": rows_priced,
            "hydration_pct": round(hydration_pct, 6) if hydration_pct is not None else None,
            "unpriced_by_reason": dict(sorted(unpriced_counts.items())),
            "price_verdict_failures_by_type": dict(sorted(pv_fail_counts.items())),
            "fires": fires,
            "slice_40_48": {
                "would_be_fires_pre_wall": slice_would_be_pre_wall,
                "admitted_fires": slice_fires,
            },
        }
        all_summaries[arm.name] = summary
        _write_jsonl(out_dir / f"{arm.name}_decisions.jsonl", out_rows, protected)
        _write_jsonl(out_dir / f"{arm.name}_fires.jsonl", fire_rows, protected)
        _write_json(out_dir / f"{arm.name}_summary.json", summary, protected)

    _write_json(out_dir / "slate_summary.json", all_summaries, protected)
    return all_summaries


def _extract_closing_mid(snap: dict[str, Any]) -> float | None:
    for mid_key in ("closing_yes_mid", "yes_mid", "mid_yes", "mid"):
        v = _as_prob(snap.get(mid_key))
        if v is not None:
            return v
    bid = next((_as_prob(snap.get(k)) for k in ("kalshi_yes_bid", "yes_bid", "bid") if snap.get(k) is not None), None)
    ask = next((_as_prob(snap.get(k)) for k in ("kalshi_yes_ask", "yes_ask", "ask") if snap.get(k) is not None), None)
    return 0.5 * (bid + ask) if (bid is not None and ask is not None) else None


def _extract_outcome_over(row: dict[str, Any], strike: float | None = None) -> int | None:
    for key in ("y_over", "outcome_over", "settled_yes", "result_yes", "outcome"):
        v = row.get(key)
        if v is None:
            continue
        if isinstance(v, bool):
            return int(v)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v)):
            if float(v) in (0.0, 1.0):
                return int(v)
        if isinstance(v, str):
            s = v.strip().lower()
            if s in {"yes", "over", "1", "true", "win"}:
                return 1
            if s in {"no", "under", "0", "false", "loss"}:
                return 0
    actual = _as_float(row.get("actual_rebounds") if "actual_rebounds" in row else row.get("actual"))
    if actual is not None and strike is not None:
        return int(actual > strike)
    return None


def _load_closing_index(
    path: Path,
) -> tuple[dict[tuple[str, str], dict[str, Any]], dict[str, dict[str, Any]]]:
    files = sorted(path.rglob("*.jsonl")) if path.is_dir() else [path]
    prio = {"CLOSING": 3, "STALE_INPLAY": 2, "NO_TOUCH": 1}
    by_dt: dict[tuple[str, str], dict[str, Any]] = {}
    by_tk: dict[str, dict[str, Any]] = {}
    for fp in files:
        for row in _read_jsonl(fp):
            tk = _norm_str(row.get("ticker"))
            if not tk:
                continue
            d = _norm_str(row.get("date"))
            flag = _norm_str(row.get("flag") or row.get("status") or row.get("closing_flag")).upper()
            row_norm = dict(row)
            row_norm["_flag"] = flag
            if d:
                prev = by_dt.get((d, tk))
                if prev is None or prio.get(flag, 0) >= prio.get(prev["_flag"], 0):
                    by_dt[(d, tk)] = row_norm
            prev_tk = by_tk.get(tk)
            if prev_tk is None or prio.get(flag, 0) >= prio.get(prev_tk["_flag"], 0):
                by_tk[tk] = row_norm
    return by_dt, by_tk


def _load_outcomes_index(path: Path | None) -> dict[tuple[str, str], dict[str, Any]]:
    if path is None:
        return {}
    if path.suffix.lower() in {".parquet", ".pq"}:
        rows = pd.read_parquet(path).to_dict(orient="records")
    elif path.suffix.lower() == ".csv":
        rows = pd.read_csv(path).to_dict(orient="records")
    else:
        rows = _read_jsonl(path)
    idx: dict[tuple[str, str], dict[str, Any]] = {}
    for r in rows:
        tk, d = _norm_str(r.get("ticker")), _norm_str(r.get("date"))
        if tk and d:
            idx[(d, tk)] = r
    return idx


def _paired_log_loss_stats(rows: list[dict[str, Any]], outcomes_map: dict[tuple[str, str], int]) -> dict[str, Any]:
    arm_lls: list[float] = []
    inc_lls: list[float] = []
    for r in rows:
        if r.get("unpriced_reason") is not None:
            continue
        p_arm = _as_prob(r.get("p_blend"))
        p_inc = _as_prob(r.get("incumbent_p_model_over"))
        y = outcomes_map.get((_norm_str(r.get("date")), _norm_str(r.get("ticker"))))
        if p_arm is None or p_inc is None or y is None:
            continue
        pa = float(np.clip(p_arm, 1e-6, 1.0 - 1e-6))
        pi = float(np.clip(p_inc, 1e-6, 1.0 - 1e-6))
        arm_lls.append(-(y * math.log(pa) + (1 - y) * math.log(1.0 - pa)))
        inc_lls.append(-(y * math.log(pi) + (1 - y) * math.log(1.0 - pi)))
    n = len(arm_lls)
    if n == 0:
        return {"n_paired_rows": 0, "arm_log_loss": None, "incumbent_log_loss": None, "paired_gain": None, "paired_se": None}
    diffs = np.asarray(inc_lls, dtype=float) - np.asarray(arm_lls, dtype=float)
    return {
        "n_paired_rows": n,
        "arm_log_loss": round(float(np.mean(arm_lls)), 6),
        "incumbent_log_loss": round(float(np.mean(inc_lls)), 6),
        "paired_gain": round(float(np.mean(diffs)), 6),
        "paired_se": round(float(np.std(diffs, ddof=1) / math.sqrt(n)), 6) if n > 1 else None,
    }


def grade_arms(
    fires_dir: Path,
    closing_path: Path,
    *,
    out_dir: Path | None = None,
    outcomes_path: Path | None = None,
) -> dict[str, Any]:
    target_dir = out_dir or fires_dir
    protected = {closing_path.resolve()}
    if outcomes_path is not None:
        protected.add(outcomes_path.resolve())
    by_dt, by_tk = _load_closing_index(closing_path)
    ext_outcomes = _load_outcomes_index(outcomes_path)

    grade_summary: dict[str, Any] = {}
    for arm in ARMS:
        dec_files = sorted(fires_dir.rglob(f"{arm.name}_decisions.jsonl"))
        fire_files = sorted(fires_dir.rglob(f"{arm.name}_fires.jsonl"))
        decisions: list[dict[str, Any]] = [r for fp in dec_files for r in _read_jsonl(fp)]
        fires: list[dict[str, Any]] = (
            [r for r in decisions if r.get("reason") == "FIRE"]
            if decisions
            else [r for fp in fire_files for r in _read_jsonl(fp)]
        )

        # Build realized outcome lookup from --outcomes or optional settled fields on closing rows
        outcome_map: dict[tuple[str, str], int] = {}
        for r in decisions or fires:
            d, tk = _norm_str(r.get("date")), _norm_str(r.get("ticker"))
            strike = _as_float(r.get("strike"))
            src = ext_outcomes.get((d, tk)) or by_dt.get((d, tk)) or by_tk.get(tk)
            if src is not None:
                y = _extract_outcome_over(src, strike)
                if y is not None:
                    outcome_map[(d, tk)] = y

        graded_rows: list[dict[str, Any]] = []
        clvs: list[float] = []
        slice_clvs: list[float] = []
        ungradeable_counts: Counter[str] = Counter()
        slice_fires_n = 0
        slice_over_bias_diffs: list[float] = []

        for frow in fires:
            d, tk = _norm_str(frow.get("date")), _norm_str(frow.get("ticker"))
            side = _norm_str(frow.get("side")).lower()
            ask_side = _as_prob(frow.get("ask_side"))
            fee = _as_float(frow.get("fee_per_contract"))
            p_blend = _as_prob(frow.get("p_blend"))
            in_slice = bool(frow.get("in_slice_40_48")) if "in_slice_40_48" in frow else (
                side == "yes" and p_blend is not None and (SLICE_LO - EPS <= p_blend < SLICE_HI - EPS)
            )
            if in_slice:
                slice_fires_n += 1

            snap = by_dt.get((d, tk)) or by_tk.get(tk)
            flag = snap["_flag"] if snap is not None else "MISSING_CLOSING_ROW"
            closing_yes_mid = _extract_closing_mid(snap) if (snap is not None and flag == "CLOSING") else None

            gradeable = False
            ungradeable_reason: str | None = None
            closing_side_mid: float | None = None
            clv: float | None = None
            clv_net_fee: float | None = None

            if flag != "CLOSING":
                ungradeable_reason = flag or "UNKNOWN_CLOSING_FLAG"
                ungradeable_counts[ungradeable_reason] += 1
            elif closing_yes_mid is None or ask_side is None or side not in {"yes", "no"}:
                ungradeable_reason = "CLOSING_MISSING_PRICES"
                ungradeable_counts[ungradeable_reason] += 1
            else:
                gradeable = True
                closing_side_mid = closing_yes_mid if side == "yes" else (1.0 - closing_yes_mid)
                clv = closing_side_mid - ask_side
                clv_net_fee = (clv - fee) if fee is not None else None
                clvs.append(clv)
                if in_slice:
                    slice_clvs.append(clv)

            y_over = outcome_map.get((d, tk))
            if in_slice and y_over is not None and p_blend is not None:
                slice_over_bias_diffs.append(p_blend - float(y_over))

            graded_rows.append(
                {
                    "arm": arm.name,
                    "ticker": tk,
                    "date": d,
                    "outcome_join_key": f"{tk}|{d}",
                    "game": frow.get("game"),
                    "player": frow.get("player"),
                    "strike": frow.get("strike"),
                    "side": side,
                    "t": frow.get("t"),
                    "ts": frow.get("ts"),
                    "p_reb_cal": frow.get("p_reb_cal"),
                    "p_consensus": frow.get("p_consensus"),
                    "consensus_source": frow.get("consensus_source"),
                    "p_blend": p_blend,
                    "p_blend_side": frow.get("p_blend_side"),
                    "incumbent_p_model_over": frow.get("incumbent_p_model_over"),
                    "ask_side": ask_side,
                    "fee_per_contract": fee,
                    "net_edge_model_pp": frow.get("net_edge_model_pp"),
                    "size_contracts": frow.get("size_contracts"),
                    "size_usd": frow.get("size_usd"),
                    "in_slice_40_48": in_slice,
                    "closing_flag": flag,
                    "gradeable": gradeable,
                    "ungradeable_reason": ungradeable_reason,
                    "closing_yes_mid": round(closing_yes_mid, 6) if closing_yes_mid is not None else None,
                    "closing_side_mid": round(closing_side_mid, 6) if closing_side_mid is not None else None,
                    "clv": round(clv, 6) if clv is not None else None,
                    "clv_cents": round(100.0 * clv, 4) if clv is not None else None,
                    "clv_net_fee": round(clv_net_fee, 6) if clv_net_fee is not None else None,
                    "y_over": y_over,
                }
            )

        rows_in = len(decisions)
        rows_priced = sum(1 for r in decisions if r.get("unpriced_reason") is None)
        unpriced_agg = Counter(str(r["unpriced_reason"]) for r in decisions if r.get("unpriced_reason") is not None)
        would_be_slice = sum(1 for r in decisions if r.get("would_be_slice_40_48_fire_pre_wall"))
        slice_priced_bias_diffs = [
            float(r["p_blend"]) - float(outcome_map[(_norm_str(r.get("date")), _norm_str(r.get("ticker")))])
            for r in decisions
            if r.get("in_slice_40_48")
            and r.get("unpriced_reason") is None
            and (_norm_str(r.get("date")), _norm_str(r.get("ticker"))) in outcome_map
        ]

        mean_clv = float(np.mean(clvs)) if clvs else None
        slice_mean_clv = float(np.mean(slice_clvs)) if slice_clvs else None
        grade_summary[arm.name] = {
            "arm": arm.name,
            "w_model": arm.w_model,
            "wall": arm.wall,
            "outcome_join_key_fields": ["ticker", "date"],
            "rows_in": rows_in,
            "rows_priced": rows_priced,
            "hydration_pct": round(rows_priced / rows_in, 6) if rows_in > 0 else None,
            "unpriced_by_reason": dict(sorted(unpriced_agg.items())),
            "n_fires": len(fires),
            "n_gradeable": len(clvs),
            "n_ungradeable": len(fires) - len(clvs),
            "ungradeable_by_flag": dict(sorted(ungradeable_counts.items())),
            "mean_clv": round(mean_clv, 6) if mean_clv is not None else None,
            "mean_clv_cents": round(100.0 * mean_clv, 4) if mean_clv is not None else None,
            "slice_40_48": {
                "would_be_fires_pre_wall": would_be_slice,
                "n_fires": slice_fires_n,
                "n_gradeable": len(slice_clvs),
                "mean_clv": round(slice_mean_clv, 6) if slice_mean_clv is not None else None,
                "mean_clv_cents": round(100.0 * slice_mean_clv, 4) if slice_mean_clv is not None else None,
                "n_outcome_graded_fires": len(slice_over_bias_diffs),
                "realized_over_bias_pp_fires": (
                    round(100.0 * float(np.mean(slice_over_bias_diffs)), 4) if slice_over_bias_diffs else None
                ),
                "n_outcome_graded_priced": len(slice_priced_bias_diffs),
                "realized_over_bias_pp_priced": (
                    round(100.0 * float(np.mean(slice_priced_bias_diffs)), 4) if slice_priced_bias_diffs else None
                ),
            },
            "paired_shadow_log_loss_all_priced": _paired_log_loss_stats(decisions, outcome_map),
            "paired_shadow_log_loss_fires": _paired_log_loss_stats(fires, outcome_map),
        }
        _write_jsonl(target_dir / f"{arm.name}_graded_fires.jsonl", graded_rows, protected)

    _write_json(target_dir / "grade_summary.json", grade_summary, protected)
    return grade_summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="MOD-REB-v2 parallel read-only shadow arms scorer and grader.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_score = sub.add_parser("score", help="Score desk decision rows across shadow arms.")
    p_score.add_argument("--decisions", type=Path, required=True)
    p_score.add_argument("--reb", type=Path, required=True)
    p_score.add_argument("--out", type=Path, required=True)
    p_score.add_argument("--max-book-age-s", type=float, default=DEFAULT_MAX_BOOK_AGE_S)
    p_score.add_argument("--bankroll", type=float, default=DEFAULT_BANKROLL)
    p_score.add_argument("--ev-floor", type=float, default=DEFAULT_EV_FLOOR)
    p_score.add_argument("--max-spread", type=float, default=DEFAULT_MAX_SPREAD)
    p_score.add_argument("--min-depth-usd", type=float, default=DEFAULT_MIN_DEPTH_USD)

    p_grade = sub.add_parser("grade", help="Grade shadow arm fires against closing snapshots (and optional outcomes).")
    p_grade.add_argument("--fires", type=Path, required=True)
    p_grade.add_argument("--closing", type=Path, required=True)
    p_grade.add_argument("--out", type=Path, default=None)
    p_grade.add_argument("--outcomes", type=Path, default=None)

    args = parser.parse_args(argv)
    if args.cmd == "score":
        score_slate(
            args.decisions,
            args.reb,
            args.out,
            max_book_age_s=args.max_book_age_s,
            bankroll=args.bankroll,
            ev_floor=args.ev_floor,
            max_spread=args.max_spread,
            min_depth_usd=args.min_depth_usd,
        )
    else:
        grade_arms(args.fires, args.closing, out_dir=args.out, outcomes_path=args.outcomes)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())