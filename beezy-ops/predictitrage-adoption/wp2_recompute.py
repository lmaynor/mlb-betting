"""W-P2 recompute tool for MAK-01 settlement records.

Verifies maker/taker fee assumptions per row under the Novig fee schedule and
re-values UNRECONCILED did-not-play (DNP) rows using caller-supplied Fair Value
Settlement (FVS) prices (or worst/best [0, 1] settlement bounds when unpriced).

Usage:
    python3 wp2_recompute.py settlements.json [--fvs OID=PRICE ...] [--out out.json]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
from typing import Any, Mapping, Sequence

from venue_fees import novig_fee

SETTLED_STATUSES: frozenset[str] = frozenset(
    {"SETTLED_WIN", "SETTLED_LOSS", "VOID_PUSH"}
)

REQUIRED_RECORD_KEYS: frozenset[str] = frozenset(
    {
        "order_id",
        "family",
        "side",
        "window_type",
        "fill_price",
        "filled_contracts",
        "settlement_status",
        "net_realized_pnl_usd",
        "unreconciled_reason",
    }
)


def _round_usd(value: float) -> float:
    return round(float(value), 6)


def parse_fvs_args(items: Sequence[str] | None) -> dict[str, float]:
    """Parse ``OID=PRICE`` CLI arguments into a validated mapping."""
    parsed: dict[str, float] = {}
    for item in items or ():
        if "=" not in item:
            raise ValueError(f"Invalid --fvs entry {item!r}; expected OID=PRICE")
        order_id, price_raw = item.split("=", 1)
        order_id = order_id.strip()
        if not order_id:
            raise ValueError(f"Invalid --fvs entry {item!r}; empty order_id")
        if order_id in parsed:
            raise ValueError(f"Duplicate --fvs entry for order_id {order_id!r}")
        try:
            price = float(price_raw.strip())
        except ValueError as exc:
            raise ValueError(
                f"Invalid --fvs price for {order_id!r}: {price_raw!r}"
            ) from exc
        if not (0.0 <= price <= 1.0):
            raise ValueError(
                f"--fvs price for {order_id!r} must be in [0.0, 1.0], got {price}"
            )
        parsed[order_id] = price
    return parsed


def _is_dnp_unreconciled(record: Mapping[str, Any]) -> bool:
    if record["settlement_status"] != "UNRECONCILED":
        return False
    reason = record["unreconciled_reason"]
    if not isinstance(reason, str):
        return False
    return "did not play" in reason.lower()


def _settlement_price_for_side(side: str, fvs_price: float) -> float:
    norm = side.strip().lower()
    if norm == "yes":
        return fvs_price
    if norm == "no":
        return 1.0 - fvs_price
    raise ValueError(f"Unsupported side {side!r}; expected 'yes' or 'no'")


def recompute_settlements(
    records: Sequence[Mapping[str, Any]],
    fvs_prices: Mapping[str, float] | None = None,
) -> dict[str, Any]:
    """Recompute MAK-01 P&L applying Novig taker-fee checks and FVS/DNP bounds."""
    fvs_map = dict(fvs_prices or {})
    for oid, price in fvs_map.items():
        if not (0.0 <= price <= 1.0):
            raise ValueError(f"FVS price for {oid!r} must be in [0.0, 1.0], got {price}")

    legacy_total = 0.0
    fee_delta_total = 0.0
    fvs_pnl_total = 0.0
    unpriced_low_total = 0.0
    unpriced_high_total = 0.0
    n_dnp_priced = 0
    n_dnp_bounded = 0
    n_taker_rows = 0
    details: list[dict[str, Any]] = []

    for idx, rec in enumerate(records):
        if not isinstance(rec, Mapping):
            raise ValueError(f"records[{idx}] must be a JSON object")
        missing = sorted(REQUIRED_RECORD_KEYS - set(rec.keys()))
        if missing:
            raise ValueError(f"records[{idx}] missing required keys: {missing}")

        order_id = str(rec["order_id"])
        side = str(rec["side"])
        window_type = str(rec["window_type"])
        fill_price = float(rec["fill_price"])
        contracts = float(rec["filled_contracts"])
        status = str(rec["settlement_status"])
        net_pnl = rec["net_realized_pnl_usd"]
        fill_role = str(rec.get("fill_role") or "maker").strip().lower()

        if status in SETTLED_STATUSES:
            legacy_pnl = float(net_pnl) if net_pnl is not None else 0.0
            legacy_total += legacy_pnl
        else:
            legacy_pnl = None

        row_fee_delta = 0.0
        if fill_role == "taker":
            n_taker_rows += 1
            taker_fee = novig_fee(
                fill_price, contracts, maker=False, window=window_type
            )
            row_fee_delta = -taker_fee
            fee_delta_total += row_fee_delta

        dnp_disposition = "none"
        fvs_price: float | None = None
        settlement_price: float | None = None
        pnl_contribution: float | None = legacy_pnl
        pnl_bounds: list[float] | None = None
        note = "maker fill verified; no Novig taker fee" if fill_role != "taker" else (
            f"taker fill role: deducted Novig {window_type} taker fee ({-row_fee_delta:.5f} USD)"
        )

        if _is_dnp_unreconciled(rec):
            if order_id in fvs_map:
                fvs_price = fvs_map[order_id]
                settlement_price = _settlement_price_for_side(side, fvs_price)
                fvs_pnl = (settlement_price - fill_price) * contracts
                fvs_pnl_total += fvs_pnl
                n_dnp_priced += 1
                dnp_disposition = "priced_fvs"
                pnl_contribution = _round_usd(fvs_pnl)
                note = (
                    f"{note}; DNP settled via FVS={fvs_price} "
                    f"(settlement_price={settlement_price})"
                )
            else:
                low_pnl = (0.0 - fill_price) * contracts
                high_pnl = (1.0 - fill_price) * contracts
                unpriced_low_total += low_pnl
                unpriced_high_total += high_pnl
                n_dnp_bounded += 1
                dnp_disposition = "bounded_unpriced"
                pnl_contribution = None
                pnl_bounds = [_round_usd(low_pnl), _round_usd(high_pnl)]
                note = f"{note}; DNP unpriced, bounded at settlement_price in [0, 1]"

        details.append(
            {
                "order_id": order_id,
                "family": rec["family"],
                "side": side,
                "window_type": window_type,
                "settlement_status": status,
                "fill_role": fill_role,
                "fee_delta_usd": _round_usd(row_fee_delta),
                "dnp_disposition": dnp_disposition,
                "fvs_price": fvs_price,
                "settlement_price": settlement_price,
                "pnl_contribution_usd": (
                    None if pnl_contribution is None else _round_usd(pnl_contribution)
                ),
                "pnl_bounds_usd": pnl_bounds,
                "note": note,
            }
        )

    corrected = legacy_total + fee_delta_total + fvs_pnl_total
    return {
        "legacy_total_pnl_usd": _round_usd(legacy_total),
        "fee_delta_usd": _round_usd(fee_delta_total),
        "fvs_settlement_pnl_usd": _round_usd(fvs_pnl_total),
        "corrected_total_pnl_usd": _round_usd(corrected),
        "bounded_range_usd": [
            _round_usd(corrected + unpriced_low_total),
            _round_usd(corrected + unpriced_high_total),
        ],
        "n_dnp_priced": n_dnp_priced,
        "n_dnp_bounded": n_dnp_bounded,
        "n_taker_rows": n_taker_rows,
        "details": details,
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Recompute MAK-01 settlement P&L with Novig taker-fee checks and FVS/DNP bounds."
    )
    parser.add_argument("settlements", help="Path to JSON list of settlement records")
    parser.add_argument(
        "--fvs",
        action="append",
        default=[],
        metavar="OID=PRICE",
        help="Fair Value Price for an UNRECONCILED DNP order_id (repeatable)",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="Optional output path to write the summary JSON",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    input_path = Path(args.settlements)
    try:
        records = json.loads(input_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error loading {input_path}: {exc}", file=sys.stderr)
        return 1

    if not isinstance(records, list):
        print(f"error: expected JSON array in {input_path}", file=sys.stderr)
        return 1

    try:
        fvs_map = parse_fvs_args(args.fvs)
        summary = recompute_settlements(records, fvs_prices=fvs_map)
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    rendered = json.dumps(summary, indent=2) + "\n"
    if args.out:
        Path(args.out).write_text(rendered, encoding="utf-8")
    sys.stdout.write(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
