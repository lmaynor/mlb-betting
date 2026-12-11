"""Interface, sizing-config, witness, and cannot-submit tests."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
CANARY = HERE.parent
DESK = CANARY.parent / "props_taker_desk"
ORDER_PATH = DESK / "order_path"
sys.path.insert(0, str(CANARY))
sys.path.insert(0, str(DESK))
sys.path.insert(0, str(ORDER_PATH))
sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")

import desk_core  # noqa: E402
import witness_grader  # noqa: E402
import canary_sizing_config as CSC  # noqa: E402
import canary_sizing as CS  # noqa: E402
import config as op_config  # noqa: E402


# ---------------------------------------------------------------------------
# desk_core strike_probs branch
# ---------------------------------------------------------------------------
def test_strike_probs_returned_verbatim():
    row = {"open_line": 5.5, "p_glm": 0.5,
           "strike_probs": {"4.5": 0.61, "5.5": 0.5, "6.5": 0.39}}
    assert desk_core.p_over_at_strike(row, 4.5, {}) == 0.61
    assert desk_core.p_over_at_strike(row, 6.5, {}) == 0.39


def test_no_strike_probs_falls_back_to_reprice():
    from modeling.build1 import rebounds_shadow as RS
    row = {"open_line": 5.5, "p_glm": 0.5}
    phi = RS.load_frozen_model_artifact(
        "/home/hatch/workspace/mlb-betting-modeling/docs/analysis/"
        "modeling_build1/rebounds_shadow_model_20261128.json")["phi_table"]
    want = RS.reprice_rebounds_nbinom(5.5, 0.5, 6.5, phi)
    assert desk_core.p_over_at_strike(row, 6.5, phi) == pytest.approx(want)


# ---------------------------------------------------------------------------
# Sizing: config drives behavior; caps refuse only; group rule
# ---------------------------------------------------------------------------
def test_config_values_are_the_shipped_ones():
    cfg = CSC.load_config()
    assert cfg["kelly_fraction"] == 0.25
    assert cfg["market_cap_usd"] == 10.0
    CSC.apply_config(cfg)
    assert CS.KELLY_FRACTION == 0.25
    assert CS.MARKET_CAP_USD == 10.0


def test_config_change_changes_behavior():
    cfg = CSC.load_config()
    cfg2 = dict(cfg, market_cap_usd=3.0)
    CSC.apply_config(cfg2)
    assert CS.MARKET_CAP_USD == 3.0
    # A strong edge at a mid price wants far more than $3 of stake.
    sized = CS.kelly_size(0.65, 0.50, 500.0, 302.47)
    assert sized["refusal"] == "REFUSED_CAP_10"
    CSC.apply_config(cfg)  # restore


def test_cap_refuses_and_never_trims():
    CSC.apply_config()
    sized = CS.kelly_size(0.65, 0.50, 500.0, 302.47)
    # The refusal is the blocking signal: the raw Kelly size (66
    # contracts, $33) is reported for diagnosis but a refused size
    # must never be submitted, and it is never trimmed down to fit.
    assert sized["refusal"] == "REFUSED_CAP_10"
    assert sized["cost_usd"] > CS.MARKET_CAP_USD


def test_group_combined_cap():
    rows = [
        {"reason": "FIRE", "date": "2026-12-03", "game": "AAABBB",
         "player": "Test Player", "side": "yes", "p_blend_side": 0.58,
         "ask_side": 0.52, "depth_side": 577.0},
        {"reason": "FIRE", "date": "2026-12-03", "game": "AAABBB",
         "player": "Test Player", "side": "yes", "p_blend_side": 0.58,
         "ask_side": 0.52, "depth_side": 577.0},
        {"reason": "FIRE", "date": "2026-12-03", "game": "AAABBB",
         "player": "Other Player", "side": "yes", "p_blend_side": 0.58,
         "ask_side": 0.52, "depth_side": 577.0},
    ]
    out = CSC.annotate_decisions(rows, bankroll=302.47)
    sized = [r for r in out if r.get("canary_contracts")]
    refused = [r for r in out if r.get("canary_refusal")]
    # Each single fire sizes under the $10 cap; the second fire on
    # the same player-game would push the group over $10 combined.
    assert len(sized) == 2  # first Test Player fire + Other Player
    assert any(r["canary_refusal"] == "GROUP_COMBINED_CAP"
               for r in refused)


# ---------------------------------------------------------------------------
# Witness grader: join + delta math on synthetic rows
# ---------------------------------------------------------------------------
def test_witness_grader_math(tmp_path):
    live = [{"kalshi_event": "KXNBAREB-26DEC03AAABBB", "player": "A B",
             "strike_probs": {"5.5": 0.60, "6.5": 0.45}}]
    panel = [{"kalshi_event": "KXNBAREB-26DEC03AAABBB", "player": "A B",
              "open_line": 5.5, "p_glm": 0.55,
              "strike_probs": {"5.5": 0.55, "6.5": 0.40}}]
    # Panel rows never carry strike_probs in production; here it makes
    # the expected deltas exact and independent of the phi table.
    lp = tmp_path / "live.jsonl"
    pp = tmp_path / "panel.jsonl"
    lp.write_text("\n".join(json.dumps(r) for r in live))
    pp.write_text("\n".join(json.dumps(r) for r in panel))
    res = witness_grader.grade("2026-12-03", lp, pp)
    assert res["matched_player_games"] == 1
    assert res["strike_points_compared"] == 2
    assert res["mean_abs_dp"] == pytest.approx(0.05)
    assert res["max_abs_dp"] == pytest.approx(0.05)


# ---------------------------------------------------------------------------
# Cannot-submit: the shipped order path state
# ---------------------------------------------------------------------------
def test_live_lock_present_and_disarmed_by_default():
    assert (ORDER_PATH / "LIVE.LOCK").exists()
    assert op_config.live_armed(env={}) is False
    assert op_config.live_armed(env={"PROP_EXEC_LIVE": "1"}) is False
    assert op_config.live_armed(
        env={"PROP_EXEC_LIVE": "1",
             "KALSHI_PROD_QUOTES_ARMED": "1"}) is False  # lock still on


def test_cli_refuses_live_mode(tmp_path):
    plan = tmp_path / "plan.jsonl"
    plan.write_text(json.dumps({
        "ticker": "KXNBAREB-26DEC03AAABBB-5", "side": "yes", "count": 4,
        "limit_price_cents": 50, "est_cost_usd": 2.0,
        "decision_id": "t1"}) + "\n")
    orders = tmp_path / "orders.jsonl"
    r = subprocess.run(
        [sys.executable, str(ORDER_PATH / "prop_order_cli.py"),
         "--mode", "live", "--plan", str(plan),
         "--orders-log", str(orders), "--audit-log", str(tmp_path / "a.jsonl"),
         "--confirm-live"],
        capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"})
    assert r.returncode == 2
    assert not orders.exists() or orders.read_text() == ""


def test_canary_modules_never_submit():
    for name in ("pregame_generator.py", "witness_grader.py",
                 "canary_sizing_config.py"):
        src = (CANARY / name).read_text()
        assert "create_order" not in src
        assert "submit_plan" not in src
