"""Tests for the consensus-only price-shopping control card
(run_card.build_control_card / render_control_card), built Dec 19,
2026 under Astra's profit-hunt ruling: the model card's edge has
never been separated from price shopping, so a frozen control selects
rows from the same evaluated universe on consensus alone.

The fixture's expected rows for BOTH arms are computed by hand in the
comments; the model arm here is the exact selection expression
main() applies (non-Novig rows clearing the blend floor, deduped),
so the fixture also pins the model card's selection on this slate.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import run_card  # noqa: E402

EK = "BUF@TOR"
TS = "2026-12-19T14:30:00+00:00"


def _offer(player, line, side, book, decimal, american, consensus,
           p_ours, *, excluded_novig=False):
    """One evaluated offer row in ev_df's shape. The blend columns are
    filled with the values main()'s evaluation would compute, so the
    fixture's model-arm expectation is honest."""
    blend_over = run_card.BLEND_W * p_ours \
        + (1 - run_card.BLEND_W) * consensus
    pb = blend_over if side == "Over" else 1.0 - blend_over
    q = 1.0 / decimal
    gap = pb - q
    ev = pb * decimal - 1.0
    return {
        "player": player, "team": "TOR", "opp": "BUF", "line": line,
        "event_key": EK, "side": side, "book": book,
        "american": american, "decimal": decimal, "p_ours": p_ours,
        "consensus": consensus, "p_blend": pb, "gap_pp": gap * 100,
        "ev_pct": ev * 100, "stake_units": 1.0,
        "excluded_novig": excluded_novig,
        "clears_floor": bool(gap >= run_card.FLOOR_PP and ev > 0),
        "print_ts": TS, "print_age_min": 5.0,
    }


def _fixture() -> pd.DataFrame:
    return pd.DataFrame([
        # A Over 2.5, consensus 0.50. dk at 2.30 (implied 0.4348):
        # consensus gap 0.0652 clears the floor, consensus EV +15.0%.
        # Model: p_ours 0.20 -> blend 0.44, gap 0.0052, does NOT
        # clear. CONTROL-ONLY row.
        _offer("Player A", 2.5, "Over", "dk", 2.30, 130, 0.50, 0.20),
        # A Over 2.5 at fd 2.10 (implied 0.4762): consensus gap
        # 0.0238 < 0.025, fails the control floor; dedupe never sees
        # it.
        _offer("Player A", 2.5, "Over", "fd", 2.10, 110, 0.50, 0.20),
        # A Under 2.5, consensus-under fair 1 - 0.50 = 0.50. mgm at
        # 2.30: consensus gap 0.0652, EV +15.0%. CONTROL row (the
        # other side of the same rung). The model arm takes it too:
        # blend-under = 1 - 0.44 = 0.56, gap 0.1252 clears — the one
        # row the two arms share on this fixture.
        _offer("Player A", 2.5, "Under", "mgm", 2.30, 130, 0.50, 0.20),
        # B Over 3.5, consensus 0.52, dk at 1.95 (implied 0.5128):
        # consensus gap 0.0072 fails the control floor. Model:
        # p_ours 0.95 -> blend 0.606, gap 0.0932 clears. MODEL-ONLY
        # row.
        _offer("Player B", 3.5, "Over", "dk", 1.95, -105, 0.52, 0.95),
        # C Over 1.5 at Novig 3.00, consensus 0.50: consensus gap
        # 0.1667 would clear, but Novig is excluded from the shared
        # universe outright (RES-46). NEITHER arm.
        _offer("Player C", 1.5, "Over", "novig", 3.00, 200, 0.50, 0.50,
               excluded_novig=True),
        # D Over 4.5, consensus 0.90, dk at 4.00: consensus gap 0.65
        # qualifies, but consensus EV = 0.90 * 4.00 - 1 = +260%
        # exceeds the +200% corruption bound. Dropped as corrupt.
        _offer("Player D", 4.5, "Over", "dk", 4.00, 300, 0.90, 0.90),
    ])


def _model_selection(ev_df: pd.DataFrame) -> pd.DataFrame:
    """The model card's selection exactly as main() writes it:
    non-Novig rows clearing the blend floor, deduped to best odds."""
    card_rows = ev_df[(~ev_df.excluded_novig) & (ev_df.clears_floor)] \
        .sort_values(["ev_pct", "gap_pp"], ascending=False)
    if not len(card_rows):
        return pd.DataFrame()
    return run_card.dedupe_card_rows(card_rows)


def test_control_selection_fixture():
    ev_df = _fixture()
    disp, info = run_card.build_control_card(ev_df)
    assert info["rule"] == "consensus-shopping-v1"
    assert info["offers_evaluated"] == 6
    # dk Over A, mgm Under A, dk Over D qualify on consensus alone
    assert info["offers_qualified"] == 3
    assert info["dropped_corrupt"] == 1
    assert info["trimmed_to_cap"] == 0
    assert info["rows"] == 2
    got = {(r.player, r.line, r.side, r.book, r.decimal)
           for r in disp.itertuples()}
    assert got == {
        ("Player A", 2.5, "Over", "dk", 2.30),
        ("Player A", 2.5, "Under", "mgm", 2.30),
    }
    for r in disp.itertuples():
        assert r.cons_fair == pytest.approx(0.50)
        assert r.ev_pct == pytest.approx(15.0)
        assert r.gap_pp == pytest.approx((0.50 - 1 / 2.30) * 100)


def test_control_and_model_arms_on_fixture():
    ev_df = _fixture()
    control, _ = run_card.build_control_card(ev_df)
    model = _model_selection(ev_df)
    model_keys = {(r.player, r.line, r.side) for r in model.itertuples()}
    # hand-computed model arm (pre emit gate): Player B clears the
    # blend floor on its model probability; Player A's Under clears
    # it on the blend; and Player D clears it too — D's +260% blend
    # EV is exactly what the model card's emit gate withholds the
    # card over, while the control drops the row itself as corrupt.
    assert model_keys == {("Player A", 2.5, "Under"),
                          ("Player B", 3.5, "Over"),
                          ("Player D", 4.5, "Over")}
    control_keys = {(r.player, r.line, r.side)
                    for r in control.itertuples()}
    assert control_keys == {("Player A", 2.5, "Over"),
                            ("Player A", 2.5, "Under")}
    # the arms overlap only where both rules genuinely fire (A's
    # Under); each arm also holds rows the other does not
    assert model_keys & control_keys == {("Player A", 2.5, "Under")}
    assert model_keys - control_keys == {("Player B", 3.5, "Over"),
                                          ("Player D", 4.5, "Over")}
    assert control_keys - model_keys == {("Player A", 2.5, "Over")}


def test_control_does_not_mutate_the_shared_universe():
    ev_df = _fixture()
    before = ev_df.copy(deep=True)
    run_card.build_control_card(ev_df)
    pd.testing.assert_frame_equal(ev_df, before)


def test_control_cap_trims_to_top_100_by_consensus_ev():
    rows = []
    for i in range(105):
        dec = 2.15 + i * 0.01  # consensus EV rises with the price
        rows.append(_offer(f"Shopper {i:03d}", 2.5, "Over", "dk",
                           round(dec, 2), 100, 0.50, 0.50))
    disp, info = run_card.build_control_card(pd.DataFrame(rows))
    assert info["offers_qualified"] == 105
    assert info["rows"] == 100
    assert info["trimmed_to_cap"] == 5
    kept = {r.player for r in disp.itertuples()}
    # the five thinnest prices (lowest consensus EV) are trimmed
    assert "Shopper 000" not in kept
    assert "Shopper 004" not in kept
    assert "Shopper 005" in kept
    assert "Shopper 104" in kept


def test_control_empty_universe():
    disp, info = run_card.build_control_card(pd.DataFrame())
    assert len(disp) == 0
    assert info["rows"] == 0
    disp, info = run_card.build_control_card(None)
    assert len(disp) == 0
    assert info["rows"] == 0


def test_control_card_render_is_labelled_evidence_only():
    disp, info = run_card.build_control_card(_fixture())
    text = run_card.render_control_card("2026-12-19", disp, info)
    assert "CONTROL card" in text
    assert "EVIDENCE ONLY, DO NOT PLACE" in text
    assert "Landed-config" not in text
    assert "- Player A 2.5 Over, DraftKings +130 — $25" in text
    assert "- Player A 2.5 Under, BetMGM +130 — $25" in text
    assert "Player B" not in text
