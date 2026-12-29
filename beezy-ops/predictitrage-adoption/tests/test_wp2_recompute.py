"""Tests for W-P2 MAK-01 settlement recompute tool."""

import json
from pathlib import Path
import subprocess
import sys

import pytest

from wp2_recompute import parse_fvs_args, recompute_settlements

SCRIPT_PATH = Path(__file__).resolve().parent.parent / "wp2_recompute.py"


def _base_records() -> list[dict]:
    return [
        {
            "order_id": "ord-win-1",
            "family": "spread",
            "side": "yes",
            "window_type": "PREGAME",
            "fill_price": 0.45,
            "filled_contracts": 100,
            "settlement_status": "SETTLED_WIN",
            "net_realized_pnl_usd": 55.0,
            "unreconciled_reason": None,
        },
        {
            "order_id": "ord-loss-2",
            "family": "total",
            "side": "no",
            "window_type": "LIVE",
            "fill_price": 0.40,
            "filled_contracts": 50,
            "settlement_status": "SETTLED_LOSS",
            "net_realized_pnl_usd": -20.0,
            "unreconciled_reason": None,
        },
        {
            "order_id": "ord-dnp-priced",
            "family": "player_prop",
            "side": "yes",
            "window_type": "PREGAME",
            "fill_price": 0.52,
            "filled_contracts": 100,
            "settlement_status": "UNRECONCILED",
            "net_realized_pnl_usd": None,
            "unreconciled_reason": "Player did not play (scratched pre-game)",
        },
        {
            "order_id": "ord-dnp-unpriced",
            "family": "player_prop",
            "side": "yes",
            "window_type": "PREGAME",
            "fill_price": 0.30,
            "filled_contracts": 20,
            "settlement_status": "UNRECONCILED",
            "net_realized_pnl_usd": None,
            "unreconciled_reason": "Player did not play",
        },
        {
            "order_id": "ord-taker-5",
            "family": "game_winner",
            "side": "yes",
            "window_type": "PREGAME",
            "fill_price": 0.50,
            "filled_contracts": 100,
            "settlement_status": "SETTLED_WIN",
            "net_realized_pnl_usd": 50.0,
            "unreconciled_reason": None,
            "fill_role": "taker",
        },
    ]


def test_recompute_with_priced_and_unpriced_dnp_and_taker_fee():
    records = _base_records()
    result = recompute_settlements(records, fvs_prices={"ord-dnp-priced": 0.45})

    # Legacy = 55.0 + (-20.0) + 50.0 = 85.0
    assert result["legacy_total_pnl_usd"] == 85.0

    # Taker row: 100 @ 0.50 PREGAME -> 0.03 * 0.50 * 0.50 * 100 = 0.75 deducted
    assert result["n_taker_rows"] == 1
    assert result["fee_delta_usd"] == -0.75

    # Priced DNP YES: (0.45 - 0.52) * 100 = -7.0
    assert result["n_dnp_priced"] == 1
    assert result["fvs_settlement_pnl_usd"] == -7.0

    # Corrected = 85.0 - 0.75 - 7.0 = 77.25
    assert result["corrected_total_pnl_usd"] == 77.25

    # Unpriced DNP: 20 @ 0.30 -> low = -6.0, high = +14.0
    assert result["n_dnp_bounded"] == 1
    assert result["bounded_range_usd"] == [71.25, 91.25]


def test_priced_dnp_no_side_math():
    records = [
        {
            "order_id": "ord-dnp-no",
            "family": "player_prop",
            "side": "no",
            "window_type": "PREGAME",
            "fill_price": 0.48,
            "filled_contracts": 100,
            "settlement_status": "UNRECONCILED",
            "net_realized_pnl_usd": None,
            "unreconciled_reason": "Player did not play",
        }
    ]
    # Matches Novig FVS worked example: FVS=0.45 -> NO settles at 0.55 -> +$0.07 * 100 = +7.0
    result = recompute_settlements(records, fvs_prices={"ord-dnp-no": 0.45})
    assert result["fvs_settlement_pnl_usd"] == 7.0
    assert result["corrected_total_pnl_usd"] == 7.0
    assert result["details"][0]["settlement_price"] == pytest.approx(0.55)


def test_parse_fvs_args_validation():
    assert parse_fvs_args(["a=0.45", "b=0.6"]) == {"a": 0.45, "b": 0.6}
    with pytest.raises(ValueError):
        parse_fvs_args(["badformat"])
    with pytest.raises(ValueError):
        parse_fvs_args(["a=1.5"])
    with pytest.raises(ValueError):
        parse_fvs_args(["a=0.4", "a=0.5"])


def test_cli_end_to_end(tmp_path: Path):
    in_file = tmp_path / "settlements.json"
    out_file = tmp_path / "summary.json"
    in_file.write_text(json.dumps(_base_records()), encoding="utf-8")

    proc = subprocess.run(
        [
            sys.executable,
            str(SCRIPT_PATH),
            str(in_file),
            "--fvs",
            "ord-dnp-priced=0.45",
            "--out",
            str(out_file),
        ],
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0, proc.stderr
    stdout_data = json.loads(proc.stdout)
    file_data = json.loads(out_file.read_text(encoding="utf-8"))
    assert stdout_data == file_data
    assert file_data["corrected_total_pnl_usd"] == 77.25
    assert file_data["bounded_range_usd"] == [71.25, 91.25]
