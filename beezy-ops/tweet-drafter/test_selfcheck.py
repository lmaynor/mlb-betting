"""Self-check regression tests for the unsourced-number rule.

Covers the Dec 27, 2026 fix: the checker must accept the numbers the
renderer legitimately prints (a negative American price's magnitude;
the fixed blend sentence's "Dec 2" date and "v2" model-version
numerals) while still rejecting a number that appears nowhere in the
evidence record.

The evidence recomputation is stubbed to a fixed Evidence object that
matches the fabricated trace, so verify() runs deterministically
without the box master or the tape.
"""

import evidence as ev_mod
import selfcheck
from drafter import Draft, Pick

EV = ev_mod.Evidence(
    season_stat=4.2, season_min=24.0, last5_min=27.0,
    per36_season=6.3, per36_last5=6.1,
    usage_season=20.0, usage_last5=22.4,
    hit_last10=(6, 10), hit_last8=None,
    max_stat_last10=5.0, median_stat_last10=4.0,
    mean_stat_last10_exmax=3.8, miss_minutes=[],
    absence={}, n_games=30,
)


class _FakeLog:
    n_games = 30


def _stub_evidence(monkeypatch):
    monkeypatch.setattr(
        ev_mod, "load_game_log_full",
        lambda player, date, watch=(): _FakeLog())
    monkeypatch.setattr(
        ev_mod, "assemble_evidence",
        lambda log, market, line, side, absentees=(): EV)


def _make(price_american, season_stat_print="4.2", extra_line=None,
          market="assists", lane="MOD-AST-v2", weight=0.21):
    implied = ev_mod.american_to_implied(price_american)
    model_p, panel_p, w = 0.55, 0.50, weight
    prob = w * model_p + (1 - w) * panel_p
    stat_label = "Assists" if market == "assists" else "Threes"
    pick = Pick(
        player="Test Player", market=market, line=3.5, side="over",
        probability=prob, projection=None, lane=lane,
        game_date="2026-12-27", team_abbr="TST",
        panel_prob=panel_p, model_probability=model_p, blend_weight=w,
    )
    price_str = f"+{price_american}" if price_american > 0 else f"{price_american}"
    lines = [
        f"Test Player OVER 3.5 {stat_label} ({price_str})",
        "",
        "Our model makes this meaningfully more likely than the price does.",
        "",
        f"- Averaging {season_stat_print} {market} per game this season",
        "- Minutes at 27.0 per game over his last 5, against 24.0 on the season",
        "- Over this line in 6 of his last 10 games",
        f"- The cross-book panel prices this over at 50%, above the "
        f"{implied * 100:.1f}% implied by the price",
        "",
        f"Model Probability: {prob * 100:.0f}%",
        f"Implied Probability: {implied * 100:.1f}%",
        f"Edge: {prob * 100 - implied * 100:+.1f} percentage points",
        "",
        f"Our number is a blend: {w * 100:.0f}% from the {lane} model "
        f"and {(1 - w) * 100:.0f}% from the cross-book consensus, the "
        "weight this family earned in its Dec 2 refit.",
    ]
    if extra_line:
        lines.append(extra_line)
    trace = {
        "price": {"american": price_american, "implied": implied,
                  "book": "testbook", "ts": "t", "source": "test"},
        "probability": {"value": prob, "lane": lane},
        "evidence": {
            "season_stat": 4.2, "season_min": 24.0, "last5_min": 27.0,
            "per36_season": 6.3, "per36_last5": 6.1,
            "usage_season": 20.0, "usage_last5": 22.4,
            "hit_last10": [6, 10], "panel_prob": panel_p,
        },
        "thesis_type": "model_disagreement",
        "thesis_evidence": {"edge_pp": (prob - implied) * 100},
        "blend": {"weight": w, "model_probability": model_p,
                  "panel_prob": panel_p},
        "bullets": ["a", "b", "c"],
        "projection": None,
        "block": {"model_pct": prob * 100, "implied_pct": implied * 100,
                  "edge_pp": prob * 100 - implied * 100},
    }
    return pick, Draft(text="\n".join(lines), trace=trace, caveats=[])


def test_negative_price_is_sourced(monkeypatch):
    _stub_evidence(monkeypatch)
    pick, draft = _make(-150)
    ok, failures = selfcheck.verify(pick, draft)
    assert ok, failures


def test_positive_price_is_sourced(monkeypatch):
    _stub_evidence(monkeypatch)
    pick, draft = _make(150)
    ok, failures = selfcheck.verify(pick, draft)
    assert ok, failures


def test_threes_model_name_numerals_are_sourced(monkeypatch):
    # The threes blend sentence prints "MOD-3PM-v2": the 3 and the 2
    # are identifier numerals, and a negative price's magnitude must
    # also source. Mirrors the captured Keyonte George threes draft
    # that the pre-fix checker killed on 8991.0, 3.0, and 2.0.
    _stub_evidence(monkeypatch)
    pick, draft = _make(-8991, market="threes", lane="MOD-3PM-v2",
                        weight=0.25)
    ok, failures = selfcheck.verify(pick, draft)
    assert ok, failures


def test_fabricated_stat_still_fails(monkeypatch):
    _stub_evidence(monkeypatch)
    pick, draft = _make(150, season_stat_print="9.9")
    ok, failures = selfcheck.verify(pick, draft)
    assert not ok
    assert any("unsourced number in draft: 9.9" in f for f in failures)


def test_fabricated_count_still_fails(monkeypatch):
    _stub_evidence(monkeypatch)
    pick, draft = _make(
        150, extra_line="- He has cleared this line in 7 straight games")
    ok, failures = selfcheck.verify(pick, draft)
    assert not ok
    assert any("unsourced number in draft: 7.0" in f for f in failures)
