"""
tests/test_sizing.py -- ev.sizing shared paper-bet sizing: the repo blend doctrine
(MOD-02 blend_p_over with its BLEND_C doctrine constants), the price gate (a bet
exists only when the best price beats the blend), the $0 floor, the 5%-of-bankroll
cap, quarter-Kelly stake math, gate_stamp vocabulary, pick annotation, and P&L.
"""
import pytest

from ev.daily_projections import blend_c, blend_p_over
from ev.sizing import (
    KELLY_FRACTION,
    MAX_STAKE_FRACTION,
    PAPER_BANKROLL_USD,
    annotate_pick,
    blended_probability,
    gate_stamp,
    kelly_stake_usd,
    pnl_usd,
    size_side,
)
from mlb_core.odds.utils import kelly_pct


class TestBlendDoctrine:
    def test_blend_is_the_repo_doctrine_not_a_flat_average(self):
        # The sizing blend must be exactly ev.daily_projections.blend_p_over with the
        # sport/stat doctrine constant (NBA rebounds c = 0.14), not 0.75/0.25 linear.
        got = blended_probability(0.60, 0.50, sport="nba", stat="rebounds")
        assert got == pytest.approx(blend_p_over(0.60, 0.50, sport="nba", stat="rebounds"))
        assert blend_c("nba", "rebounds") == pytest.approx(0.14)
        flat = 0.75 * 0.50 + 0.25 * 0.60
        assert got != pytest.approx(flat)

    def test_blend_none_without_both_probabilities(self):
        assert blended_probability(None, 0.50, sport="nba", stat="rebounds") is None
        assert blended_probability(0.60, None, sport="nba", stat="rebounds") is None

    def test_blend_stays_between_market_and_model(self):
        got = blended_probability(0.60, 0.50, sport="nba", stat="rebounds")
        assert 0.50 < got < 0.60


class TestKellyStake:
    def test_quarter_kelly_math(self):
        # p_blend 0.55 at -110: full Kelly via the repo kelly_pct, quartered, on $1,000.
        expected = kelly_pct(0.55, -110, fraction=1.0) * KELLY_FRACTION * PAPER_BANKROLL_USD
        assert kelly_stake_usd(0.55, -110) == pytest.approx(round(expected, 2))
        assert KELLY_FRACTION == 0.25
        assert PAPER_BANKROLL_USD == 1000.0

    def test_price_gate_no_bet_when_price_does_not_beat_blend(self):
        # Blend 0.50 at -110 (breakeven ~0.5238): the price does not beat the blend.
        assert kelly_stake_usd(0.50, -110) == 0.0
        # Blend exactly at breakeven: still no bet.
        assert kelly_stake_usd(110 / 210, -110) == 0.0

    def test_floor_at_zero(self):
        assert kelly_stake_usd(0.40, -110) == 0.0
        assert kelly_stake_usd(0.10, 300) == 0.0
        assert kelly_stake_usd(None, -110) == 0.0
        assert kelly_stake_usd(0.55, None) == 0.0

    def test_cap_at_five_percent_of_bankroll(self):
        # A huge edge at a long price would size far past the cap unclamped.
        assert MAX_STAKE_FRACTION == 0.05
        assert kelly_stake_usd(0.90, 500) == pytest.approx(0.05 * PAPER_BANKROLL_USD)
        assert kelly_stake_usd(0.99, -110) == pytest.approx(50.0)

    def test_positive_price_stake(self):
        stake = kelly_stake_usd(0.45, 150)  # breakeven 0.40 -> real edge
        assert 0.0 < stake <= 50.0


class TestSizeSide:
    def test_over_side_fields(self):
        out = size_side(0.60, 0.50, "over", -110, sport="nba", stat="rebounds")
        assert out["fair_probability"] == pytest.approx(0.60)
        assert out["best_price"] == -110
        assert out["blended_probability"] == pytest.approx(
            blend_p_over(0.60, 0.50, sport="nba", stat="rebounds"))
        assert out["kelly_stake_usd"] == kelly_stake_usd(out["blended_probability"], -110)

    def test_under_side_is_the_complement(self):
        over = size_side(0.60, 0.50, "over", -110, sport="nba", stat="rebounds")
        under = size_side(0.60, 0.50, "under", -110, sport="nba", stat="rebounds")
        assert under["fair_probability"] == pytest.approx(0.40)
        assert under["blended_probability"] == pytest.approx(1.0 - over["blended_probability"])

    def test_missing_inputs_size_to_zero(self):
        out = size_side(None, 0.50, "over", -110, sport="nba", stat="rebounds")
        assert out["fair_probability"] is None
        assert out["blended_probability"] is None
        assert out["kelly_stake_usd"] == 0.0


class TestGateStamp:
    def test_no_model_check(self):
        assert gate_stamp(None, -110) == "no_model_check"

    def test_fail_price(self):
        assert gate_stamp(0.50, -110) == "fail_price"
        assert gate_stamp(0.60, None) == "fail_price"

    def test_fail_witness(self):
        assert gate_stamp(0.60, -110, sharp_agrees=False) == "fail_witness"

    def test_fail_cell(self):
        assert gate_stamp(0.60, -110, sharp_agrees=True, cell_ok=False) == "fail_cell"

    def test_pass_and_precedence(self):
        assert gate_stamp(0.60, -110, sharp_agrees=True, cell_ok=True) == "pass"
        # Missing witness / unknown cell never fail a pick on their own.
        assert gate_stamp(0.60, -110) == "pass"
        # Price outranks witness, witness outranks cell.
        assert gate_stamp(0.50, -110, sharp_agrees=False, cell_ok=False) == "fail_price"
        assert gate_stamp(0.60, -110, sharp_agrees=False, cell_ok=False) == "fail_witness"


class TestAnnotatePick:
    def _row(self, **over):
        row = {
            "sport": "nba", "stat": "rebounds", "side": "over",
            "p_model_side": 0.60, "p_mkt_side": 0.50, "p_blend_side": 0.52,
            "best_over_odds": -110, "best_under_odds": -110,
            "sharp_agrees": True,
        }
        row.update(over)
        return row

    def test_uses_board_blend_and_best_price(self):
        out = annotate_pick(self._row(), cell_ok=True)
        assert out["fair_probability"] == pytest.approx(0.60)
        assert out["best_price"] == -110
        assert out["blended_probability"] == pytest.approx(0.52)
        # 0.52 < breakeven at -110 (~0.5238): price gate -> $0 and fail_price.
        assert out["kelly_stake_usd"] == 0.0
        assert out["gate_stamp"] == "fail_price"

    def test_pass_stamp_and_stake(self):
        out = annotate_pick(self._row(p_blend_side=0.56), cell_ok=True)
        assert out["gate_stamp"] == "pass"
        assert out["kelly_stake_usd"] == kelly_stake_usd(0.56, -110)
        assert out["kelly_stake_usd"] > 0.0

    def test_recomputes_blend_from_over_probabilities(self):
        row = self._row()
        for k in ("p_model_side", "p_mkt_side", "p_blend_side"):
            row.pop(k)
        row["p_over_model"] = 0.60
        row["p_over_market"] = 0.50
        out = annotate_pick(row, cell_ok=True)
        assert out["fair_probability"] == pytest.approx(0.60)
        assert out["blended_probability"] == pytest.approx(
            blend_p_over(0.60, 0.50, sport="nba", stat="rebounds"))

    def test_no_model_fields_is_no_model_check(self):
        out = annotate_pick({"sport": "mlb", "system": "HR", "side": None})
        assert out["fair_probability"] is None
        assert out["blended_probability"] is None
        assert out["kelly_stake_usd"] == 0.0
        assert out["gate_stamp"] == "no_model_check"


class TestPnl:
    def test_win_loss_push(self):
        assert pnl_usd(20.0, 2.0, True) == pytest.approx(20.0)
        assert pnl_usd(20.0, 1.909, False) == pytest.approx(-20.0)
        assert pnl_usd(20.0, 1.909, True, is_push=True) == 0.0

    def test_ungraded_and_zero_stake(self):
        assert pnl_usd(20.0, 2.0, None) is None
        assert pnl_usd(0.0, 2.0, True) == 0.0
        assert pnl_usd(0.0, 2.0, False) == 0.0
