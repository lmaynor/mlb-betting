"""Tests for the consensus-confirmation floor (hillclimb R1-09,
dose set by R2-08/R3-01): the card layer now requires, on top of
the blended gap clearing FLOOR_PP at positive blend EV, that the
side's consensus-only gap also clears CONSENSUS_CONFIRM_FLOOR_PP
(5.0 points). A row the market itself does not confirm is
model-only noise.

The clears_floor tests replicate the exact expression shape main()
applies (blend gap >= FLOOR_PP and blend EV > 0 and consensus gap
>= CONSENSUS_CONFIRM_FLOOR_PP), fed with gaps computed the way
main() computes them; a source-shape test pins that main() itself
wires the helper into clears_floor and records cons_gap_pp.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import run_card  # noqa: E402


def _clears_floor(*, consensus, p_ours, tape_side, decimal):
    """main()'s evaluation for one offer, in its exact shape: the
    blend fair for the side, its gap and EV against the offer, the
    consensus-only gap from side_cons_gap, and the clears_floor
    expression main() writes on the row."""
    blend_over = run_card.BLEND_W * p_ours \
        + (1 - run_card.BLEND_W) * consensus
    pb = blend_over if tape_side == "yes" else 1.0 - blend_over
    gap = pb - 1.0 / decimal
    ev = pb * decimal - 1.0
    cons_gap = run_card.side_cons_gap(consensus, tape_side, decimal)
    clears = bool(gap >= run_card.FLOOR_PP and ev > 0
                  and cons_gap >= run_card.CONSENSUS_CONFIRM_FLOOR_PP)
    return clears, gap, ev, cons_gap


def test_blend_clears_but_consensus_does_not_confirm_does_not_clear():
    # Over, consensus 0.50, decimal 2.10 (implied 0.4762):
    # consensus-only gap 0.0238 < 0.025. A strong model probability
    # (0.95) lifts the blend to 0.59, so the blend gap (0.1138) and
    # blend EV (+23.9%) clear the old floor on their own.
    clears, gap, ev, cons_gap = _clears_floor(
        consensus=0.50, p_ours=0.95, tape_side="yes", decimal=2.10)
    assert gap >= run_card.FLOOR_PP
    assert ev > 0
    assert cons_gap == pytest.approx(0.50 - 1 / 2.10)
    assert cons_gap < run_card.FLOOR_PP
    assert clears is False


def test_offer_clearing_both_gaps_clears_the_floor():
    # Over, consensus 0.50, decimal 2.30 (implied 0.4348):
    # consensus-only gap 0.0652 clears, and with p_ours 0.50 the
    # blend is 0.50, so the blend gap clears at positive EV too.
    clears, gap, ev, cons_gap = _clears_floor(
        consensus=0.50, p_ours=0.50, tape_side="yes", decimal=2.30)
    assert gap >= run_card.FLOOR_PP
    assert ev > 0
    assert cons_gap >= run_card.CONSENSUS_CONFIRM_FLOOR_PP
    assert clears is True


def test_under_side_uses_one_minus_consensus():
    # consensus is the over fair (0.60); the Under's consensus fair
    # is 1 - 0.60 = 0.40, so against decimal 2.30 (implied 0.4348)
    # the Under's consensus gap is negative, not +0.1652.
    expected = (1 - 0.60) - 1 / 2.30
    assert run_card.side_cons_gap(0.60, "no", 2.30) \
        == pytest.approx(expected)
    assert run_card.side_cons_gap(0.60, "Under", 2.30) \
        == pytest.approx(expected)
    assert expected < 0
    # And an Under the market does confirm: over consensus 0.40
    # makes the under fair 0.60, which clears at decimal 2.00.
    clears, gap, ev, cons_gap = _clears_floor(
        consensus=0.40, p_ours=0.40, tape_side="no", decimal=2.00)
    assert cons_gap == pytest.approx(0.60 - 0.50)
    assert clears is True


def test_main_wires_consensus_confirmation_into_clears_floor():
    src = (HERE / "run_card.py").read_text()
    assert "cons_gap >= CONSENSUS_CONFIRM_FLOOR_PP" in src
    assert '"cons_gap_pp": cons_gap * 100' in src
    assert run_card.CONSENSUS_CONFIRM_FLOOR_PP == 0.05
