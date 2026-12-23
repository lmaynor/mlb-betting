"""Offline tests for ev.kalshi_rfq_gate and scripts.rfq_shadow_gate."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ev.kalshi_rfq_gate import load_fires, load_settlements, score
from scripts.rfq_shadow_gate import main as cli_main


def _make_rfq(
    idx: int,
    *,
    disposition: str = "ADMITTED_FIRE",
    plan: str = "QUOTE",
    no_bid: float | None = 0.80,
    ev_per_contract: float | None = 0.12,
    p_yes_true: float | None = 0.15,
    contracts_fp_num: float | None = 0.0,
    target_cost_dollars_num: float | None = 10.0,
    sport: str = "nfl",
    ticker_prefix: str = "KXNFLRECYDS",
    age_sec: float | None = 30.0,
    rfq_id: str | None = None,
    market_ticker: str | None = None,
) -> dict:
    rid = rfq_id or f"rfq-{idx}"
    mtk = market_ticker or f"KXMVE-{idx}"
    return {
        "kind": "rfq",
        "ts": 1_800_000_000.0 + idx,
        "rfq_id": rid,
        "market_ticker": mtk,
        "disposition": disposition,
        "plan": plan,
        "no_bid": no_bid,
        "ev_per_contract": ev_per_contract,
        "p_yes_true": p_yes_true,
        "contracts_fp_num": contracts_fp_num,
        "target_cost_dollars_num": target_cost_dollars_num,
        "legs": [
            {"ticker": f"{ticker_prefix}-A-{idx}", "sport": sport, "age_sec": age_sec},
            {"ticker": f"{ticker_prefix}-B-{idx}", "sport": sport, "age_sec": age_sec},
        ],
    }


def _make_followup(
    idx: int,
    *,
    no_price_dollars: str = "0.75",
    created_time: str = "2026-12-20T18:00:05Z",
    rfq_id: str | None = None,
    market_ticker: str | None = None,
    extra_trades: list[dict] | None = None,
) -> dict:
    trades = [{"no_price_dollars": no_price_dollars, "created_time": created_time}]
    if extra_trades:
        trades.extend(extra_trades)
    return {
        "kind": "followup",
        "rfq_id": f"rfq-{idx}" if rfq_id is None else rfq_id,
        "market_ticker": f"KXMVE-{idx}" if market_ticker is None else market_ticker,
        "trades": trades,
    }


def _make_settlement(idx: int, result: str | None = "no", market_ticker: str | None = None) -> dict:
    return {"ticker": market_ticker or f"KXMVE-{idx}", "result": result}


def _write_jsonl(path: Path, rows: list[dict]) -> Path:
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def _mint_passing_dataset(tmp_path: Path, n: int = 25) -> tuple[Path, Path]:
    tape_rows: list[dict] = []
    settlement_rows: list[dict] = []
    for i in range(n):
        tape_rows.append(_make_rfq(i))
        tape_rows.append(_make_followup(i, no_price_dollars="0.75"))
        # p_yes_true=0.15 => lay NO win prob 0.85; mostly "no" keeps z_cal well above -2.0
        settlement_rows.append(_make_settlement(i, "no" if i % 7 != 0 else "yes"))
    return _write_jsonl(tmp_path / "tape.jsonl", tape_rows), _write_jsonl(tmp_path / "settle.jsonl", settlement_rows)


def test_all_pass_scenario(tmp_path):
    tape, settle = _mint_passing_dataset(tmp_path, n=25)
    res = score(load_fires([tape]), load_settlements(settle))
    assert res["verdict"] == "PASS"
    assert res["counts"] == {"fires": 25, "admitted": 25, "nfl_admitted": 25, "quoted": 25, "would_fill": 25}
    for name, bar in res["bars"].items():
        assert bar["status"] == "PASS", (name, bar)


def test_admitted_flow_fail(tmp_path):
    tape, settle = _mint_passing_dataset(tmp_path, n=10)
    res = score(load_fires([tape]), load_settlements(settle))
    assert res["bars"]["admitted_flow"]["status"] == "FAIL"
    assert res["bars"]["admitted_flow"]["n"] == 10
    assert res["verdict"] == "FAIL"


def test_edge_pooled_fail(tmp_path):
    tape_rows, settle_rows = [], []
    for i in range(25):
        tape_rows.append(_make_rfq(i, ev_per_contract=0.01))
        tape_rows.append(_make_followup(i))
        settle_rows.append(_make_settlement(i, "no"))
    tape = _write_jsonl(tmp_path / "tape.jsonl", tape_rows)
    settle = _write_jsonl(tmp_path / "settle.jsonl", settle_rows)
    res = score(load_fires([tape]), load_settlements(settle))
    assert res["bars"]["edge_pooled_c"]["status"] == "FAIL"
    assert res["bars"]["edge_nfl_c"]["status"] == "FAIL"
    assert res["verdict"] == "FAIL"


def test_competitiveness_fail(tmp_path):
    tape_rows, settle_rows = [], []
    for i in range(25):
        # 20 non-competitive (no_bid 0.70 < clearing 0.75), 5 competitive => 20% < 25%
        no_bid = 0.78 if i < 5 else 0.70
        tape_rows.append(_make_rfq(i, no_bid=no_bid))
        tape_rows.append(_make_followup(i, no_price_dollars="0.75"))
        if i < 5:
            settle_rows.append(_make_settlement(i, "no"))
    tape = _write_jsonl(tmp_path / "tape.jsonl", tape_rows)
    settle = _write_jsonl(tmp_path / "settle.jsonl", settle_rows)
    res = score(load_fires([tape]), load_settlements(settle))
    assert res["bars"]["competitiveness"]["status"] == "FAIL"
    assert res["bars"]["competitiveness"]["value"] == pytest.approx(5 / 25)
    assert res["verdict"] == "FAIL"


def _stale_dataset(tmp_path: Path, ages: list[float]) -> dict:
    tape_rows, settle_rows = [], []
    for i, age in enumerate(ages):
        tape_rows.append(_make_rfq(i, age_sec=age))
        tape_rows.append(_make_followup(i))
        settle_rows.append(_make_settlement(i, "no"))
    tape = _write_jsonl(tmp_path / "tape.jsonl", tape_rows)
    settle = _write_jsonl(tmp_path / "settle.jsonl", settle_rows)
    return score(load_fires([tape]), load_settlements(settle))


def test_stale_leg_leak_over_1500_fails(tmp_path):
    # One fire's worst leg at 1600s leaks past the pricer's 1500s ceiling: hard FAIL
    # even though the over-1200 share (1/25 = 4%) is under the 5% stall cap.
    res = _stale_dataset(tmp_path, [700.0] * 24 + [1600.0])
    bar = res["bars"]["stale_leg"]
    assert bar["status"] == "FAIL"
    assert bar["n"] == 25
    assert bar["value"] == pytest.approx(1 / 25)
    assert res["verdict"] == "FAIL"


def test_stale_leg_share_over_1200_fails(tmp_path):
    # 2 of 25 fires (8% >= 5%) with worst leg at 1300s (under the 1500s ceiling): FAIL on the stall cap.
    res = _stale_dataset(tmp_path, [700.0] * 23 + [1300.0, 1300.0])
    bar = res["bars"]["stale_leg"]
    assert bar["status"] == "FAIL"
    assert bar["value"] == pytest.approx(2 / 25)
    assert res["verdict"] == "FAIL"


def test_stale_leg_clean_pass(tmp_path):
    # Normal 600-900s feed cadence: every fire is over the old 180s line, none over 1200s: PASS.
    res = _stale_dataset(tmp_path, [600.0 + 10.0 * i for i in range(25)])
    bar = res["bars"]["stale_leg"]
    assert bar["status"] == "PASS"
    assert bar["value"] == 0.0
    ex = res["exhibits"]["stale_leg_age"]
    assert ex["n_fires"] == 25
    assert ex["max_sec"] == pytest.approx(840.0)
    assert ex["pct_over_900"] == 0.0
    assert ex["pct_over_180"] == 100.0


def test_settlement_gap_fail(tmp_path):
    tape_rows, settle_rows = [], []
    for i in range(25):
        tape_rows.append(_make_rfq(i))
        tape_rows.append(_make_followup(i))
        settle_rows.append(_make_settlement(i, None if i == 0 else "no"))
    tape = _write_jsonl(tmp_path / "tape.jsonl", tape_rows)
    settle = _write_jsonl(tmp_path / "settle.jsonl", settle_rows)
    res = score(load_fires([tape]), load_settlements(settle))
    assert res["bars"]["settlement_parity"]["status"] == "FAIL"
    assert res["bars"]["settlement_parity"]["value"] == pytest.approx(24 / 25)
    assert res["verdict"] == "FAIL"


def test_settlement_pending_incomplete(tmp_path):
    tape_rows, settle_rows = [], []
    for i in range(25):
        tape_rows.append(_make_rfq(i))
        tape_rows.append(_make_followup(i))
        if i > 0:
            settle_rows.append(_make_settlement(i, "no"))
    tape = _write_jsonl(tmp_path / "tape.jsonl", tape_rows)
    settle = _write_jsonl(tmp_path / "settle.jsonl", settle_rows)
    res = score(load_fires([tape]), load_settlements(settle))
    assert res["bars"]["settlement_parity"]["status"] == "INCOMPLETE"
    assert res["verdict"] == "INCOMPLETE"


def test_z_cal_fail(tmp_path):
    tape_rows, settle_rows = [], []
    for i in range(25):
        tape_rows.append(_make_rfq(i, p_yes_true=0.10))
        tape_rows.append(_make_followup(i))
        # Our NO lay loses ("yes") almost every time despite predicting 90% NO win rate
        settle_rows.append(_make_settlement(i, "yes" if i < 20 else "no"))
    tape = _write_jsonl(tmp_path / "tape.jsonl", tape_rows)
    settle = _write_jsonl(tmp_path / "settle.jsonl", settle_rows)
    res = score(load_fires([tape]), load_settlements(settle))
    assert res["bars"]["z_cal"]["status"] == "FAIL"
    assert res["bars"]["z_cal"]["value"] < -2.0
    assert res["verdict"] == "FAIL"


def test_followup_matching_and_cli(tmp_path, capsys):
    tape_dir = tmp_path / "tape_dir"
    tape_dir.mkdir()
    tape_rows: list[dict] = []
    settle_rows: list[dict] = []
    for i in range(25):
        # Nested rfq.market_ticker (as written by RFQRecorder.record_rfq)
        r = _make_rfq(i)
        mtk = r.pop("market_ticker")
        r["rfq"] = {"market_ticker": mtk}
        tape_rows.append(r)
        if i == 0:
            # Earliest trade by created_time is 0.72, later trade is 0.90; matched by market_ticker fallback
            tape_rows.append(_make_followup(
                i,
                rfq_id="",
                market_ticker=mtk,
                no_price_dollars="0.90",
                created_time="2026-12-20T18:05:00Z",
                extra_trades=[{"no_price_dollars": "0.72", "created_time": "2026-12-20T18:00:01Z"}],
            ))
        else:
            tape_rows.append(_make_followup(i))
        settle_rows.append(_make_settlement(i, "no"))

    _write_jsonl(tape_dir / "part_01.jsonl", tape_rows)
    settle = _write_jsonl(tmp_path / "settle.jsonl", settle_rows)
    out_json = tmp_path / "out" / "score.json"

    rc = cli_main(["--tape", str(tape_dir), "--settlements", str(settle), "--json-out", str(out_json)])
    captured = capsys.readouterr().out
    assert rc == 0
    assert "VERDICT: PASS" in captured
    saved = json.loads(out_json.read_text(encoding="utf-8"))
    assert saved["verdict"] == "PASS"
    assert load_fires([tape_dir / "part_01.jsonl"])[0].clearing_no_price == pytest.approx(0.72)
