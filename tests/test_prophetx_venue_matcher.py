"""Tests for MAK-04 Phase 1 ProphetX venue event normalization and paper matcher.

Fixture: tests/fixtures/prophetx_synthetic_tape.json

Hand-computed scenario expectations:
- S1 (ep_s1_join_fill): JOIN leg0 @ 0.55, 100 contracts, queue=550/0.55=1000.
  Contra (outcome 1) best q=0.46 (> 0.45 strict), size=$460 (1000 contracts) -> leg0 fills 100.
  leg1 @ 0.37 sees no cross -> EXPIRED. Winner=0 -> receipts=100, notional=55,
  fee=fee_usd_rounded(0.55, 100, "maker")[0]=0.25, contribution=44.75.
- S2 (ep_s2_touch_no_fill): Same activation as S1; contra best q=0.45 (exact touch).
  Strict-through required for JOIN -> no fill, both legs EXPIRED, contribution=0.0.
- S3 (ep_s3_adverse_precedence): fair_prob0=0.584 on a filling cross snapshot.
  leg0 fair_act=0.60 -> adverse=0.016 (>=0.015) AND drift=0.016 (>=0.010).
  Guards run first -> CANCELLED_ADVERSE, reentry_eligible=False, no fill, fair_act stays 0.60.
  leg1 fair_act=0.40, fair_now=0.416 -> drift=0.016 -> CANCELLED_DRIFT, reentry_eligible=True.
- S4 (ep_s4_fee_guard_skip): leg0 fair=0.554, price=0.55, contracts=100.
  edge = 0.004 - 0.25/100 = 0.0015 < 0.005 -> SKIP_FEE_NET_EDGE.
- S5 (ep_s5_quorum_fail): activation snapshots 45s apart (>30s) -> SKIPPED_QUORUM.
- S6a (ep_s6_improve): activation best 0.54, leg0 price 0.55 -> IMPROVE, queue=0.
  First trade inside latency buffer (T0+0.5s < T0+1.2s) -> denied.
  Contra touch q=0.45 -> IMPROVE fills at-or-through, 100 contracts.
- S6b (ep_s6_join_queue): JOIN leg0 @ 0.55, queue=1000.
  First trade SELL 2000 inside latency buffer -> denied (queue stays 1000).
  Second trade SELL 600 -> queue 400, no fill.
  Third trade SELL 500 -> depletes 400, 100 left -> fills min(100, 100)=100 (TRADE_PRINT).
- S7 (ep_s7_d1_a, ep_s7_d1_b on 2026-12-21; ep_s7_d2_a on 2026-12-22):
  c1 = 100 - 55 - fee(0.55, 100) = 44.75 (winner 0)
  c2 = 0 - 55 - fee(0.55, 100) = -55.25 (winner 1)
  c3 = 100 - 55 - fee(0.55, 100) = 44.75 (winner 0)
  day1 = c1 + c2 = -10.50, day2 = c3 = 44.75, mean = 17.125,
  cluster_se = sample_sd / sqrt(2) = 27.625, lb95 = 17.125 - 1.645 * 27.625 = -28.318125.
"""

from __future__ import annotations

import ast
import json
import math
from pathlib import Path

import pytest

from mlb.execution.prophetx.fees import fee_usd_rounded
from mlb.execution.prophetx.paper_matcher import (
    EVIDENCE_CLASS,
    FILL_MODEL,
    EpisodeMatcher,
    _snapshot_from_dict,
    _spec_from_dict,
    _trade_from_dict,
    admit_episode,
    run_matcher,
    summarize_day_clusters,
)
from mlb.execution.prophetx.venue_events import (
    TradePrint,
    VenueSourceManifest,
    capability_gate_status,
    normalize_markets_payload,
    validate_source_capabilities,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
FIXTURE_PATH = REPO_ROOT / "tests" / "fixtures" / "prophetx_synthetic_tape.json"


def _load_fixture() -> dict:
    with FIXTURE_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _episode_by_scenario(fixture: dict, scenario: str) -> dict:
    for ep in fixture["episodes"]:
        if ep.get("scenario") == scenario:
            return ep
    raise KeyError(f"Scenario not found in fixture: {scenario}")


def _hydrate_episode(ep: dict):
    spec = _spec_from_dict(ep["spec"])
    snaps = {int(k): _snapshot_from_dict(v) for k, v in ep["activation_snapshots"].items()}
    return spec, snaps, ep["stream"], ep.get("winning_outcome_index")


def test_capability_gate_fail_closed():
    fixture = _load_fixture()
    bad_manifest = VenueSourceManifest(
        source_id="prophetx_missing_caps",
        has_trade_stream=False,
        has_contra_book_cross=False,
        has_l1_depth=None,
        has_exchange_seq=False,
        median_poll_gap_s=5.0,
        max_poll_gap_s=10.0,
    )
    decision = validate_source_capabilities(bad_manifest)
    assert decision.eligible is False
    assert decision.mode == "OBSERVATION"
    assert "missing:has_contra_book_cross" in decision.reasons
    assert "missing:has_l1_depth" in decision.reasons
    assert capability_gate_status(decision).startswith("FAIL:")

    summary = run_matcher(bad_manifest, fixture["episodes"])
    assert summary["fill_model"] == FILL_MODEL
    assert summary["evidence_class"] == EVIDENCE_CLASS
    assert summary["execution_evidence"] is False
    assert summary["mode"] == "OBSERVATION"
    assert summary["capability_gate_status"].startswith("FAIL:")
    assert summary["inferred_fills"] == 0
    assert summary["episodes"] == []

    # Poll gap exceeding threshold must also fail closed.
    slow_manifest = VenueSourceManifest(
        source_id="prophetx_slow",
        has_trade_stream=False,
        has_contra_book_cross=True,
        has_l1_depth=True,
        has_exchange_seq=False,
        median_poll_gap_s=60.0,
        max_poll_gap_s=150.0,
    )
    slow_decision = validate_source_capabilities(slow_manifest, max_poll_gap_threshold_s=120.0)
    assert slow_decision.eligible is False
    assert slow_decision.mode == "OBSERVATION"
    assert "poll_gap_exceeded" in slow_decision.reasons

    # Missing max_poll_gap_s fails closed even with has_trade_stream=True.
    null_gap = VenueSourceManifest(
        source_id="prophetx_null_gap",
        has_trade_stream=True,
        has_contra_book_cross=True,
        has_l1_depth=True,
        has_exchange_seq=True,
        median_poll_gap_s=1.0,
        max_poll_gap_s=None,
    )
    null_decision = validate_source_capabilities(null_gap)
    assert null_decision.eligible is False
    assert "missing:max_poll_gap_s" in null_decision.reasons


def test_queue_ahead_and_tie_break():
    fixture = _load_fixture()

    # S2: JOIN leg at 0.55 with contra best exactly 0.45 (touch) -> NO fill.
    ep_s2 = _episode_by_scenario(fixture, "S2_touch_no_fill")
    spec2, snaps2, stream2, win2 = _hydrate_episode(ep_s2)
    adm2 = admit_episode(spec2, snaps2)
    assert adm2.admitted is True
    assert adm2.legs_state[0].join is True
    assert adm2.legs_state[0].queue_ahead_contracts == pytest.approx(1000.0)
    m2 = EpisodeMatcher(spec2, adm2.legs_state)
    for ev in stream2:
        m2.process_snapshot(_snapshot_from_dict(ev), fair_prob0=ev.get("fair_prob0"))
    res2 = m2.finalize(win2)
    assert res2.fills == ()
    assert res2.leg_status[0] == "EXPIRED"
    assert res2.leg_status[1] == "EXPIRED"
    assert res2.contribution_usd == pytest.approx(0.0)

    # S6a: IMPROVE leg (best 0.54, our price 0.55 -> queue 0), buffer-denied trade first,
    # then exact contra touch 0.45 fills at-or-through.
    ep_s6a = _episode_by_scenario(fixture, "S6_improve_and_buffer")
    spec6a, snaps6a, stream6a, win6a = _hydrate_episode(ep_s6a)
    adm6a = admit_episode(spec6a, snaps6a)
    assert adm6a.admitted is True
    assert adm6a.legs_state[0].join is False
    assert adm6a.legs_state[0].queue_ahead_contracts == 0.0
    m6a = EpisodeMatcher(spec6a, adm6a.legs_state)
    first_fills = m6a.process_trade(_trade_from_dict(stream6a[0]))
    assert first_fills == []
    assert m6a.legs_state[0].status == "ACTIVE"
    second_fills = m6a.process_snapshot(
        _snapshot_from_dict(stream6a[1]),
        fair_prob0=stream6a[1].get("fair_prob0"),
    )
    assert len(second_fills) == 1
    assert second_fills[0].contracts == pytest.approx(100.0)
    assert second_fills[0].source == "CONTRA_CROSS"
    res6a = m6a.finalize(win6a)
    assert res6a.leg_status[0] == "FILLED"

    # S6b: JOIN leg queue 1000; buffer-denied SELL 2000 ignored; SELL 600 -> queue 400;
    # SELL 500 -> depletes 400 and fills 100 (single-fill cap).
    ep_s6b = _episode_by_scenario(fixture, "S6_join_queue_and_buffer")
    spec6b, snaps6b, stream6b, win6b = _hydrate_episode(ep_s6b)
    adm6b = admit_episode(spec6b, snaps6b)
    assert adm6b.admitted is True
    assert adm6b.legs_state[0].join is True
    assert adm6b.legs_state[0].queue_ahead_contracts == pytest.approx(1000.0)
    m6b = EpisodeMatcher(spec6b, adm6b.legs_state)

    # Buffer-denied trade (first in stream): must neither deplete nor fill.
    assert m6b.process_trade(_trade_from_dict(stream6b[0])) == []
    assert m6b.legs_state[0].queue_ahead_contracts == pytest.approx(1000.0)
    assert m6b.legs_state[0].status == "ACTIVE"

    # Eligible SELL 600: depletes queue to 400, no fill.
    assert m6b.process_trade(_trade_from_dict(stream6b[1])) == []
    assert m6b.legs_state[0].queue_ahead_contracts == pytest.approx(400.0)
    assert m6b.legs_state[0].status == "ACTIVE"

    # Eligible SELL 500: depletes remaining 400, fills 100.
    fills6b = m6b.process_trade(_trade_from_dict(stream6b[2]))
    assert len(fills6b) == 1
    assert fills6b[0].contracts == pytest.approx(100.0)
    assert fills6b[0].source == "TRADE_PRINT"
    expected_fee, _ = fee_usd_rounded(0.55, 100.0, "maker", carry_in=0.0)
    assert fills6b[0].fee_charged_usd == pytest.approx(expected_fee)
    assert m6b.legs_state[0].queue_ahead_contracts == pytest.approx(0.0)
    assert m6b.legs_state[0].status == "FILLED"

    res6b = m6b.finalize(win6b)
    assert res6b.leg_status[0] == "FILLED"
    assert res6b.contribution_usd == pytest.approx(100.0 - 55.0 - expected_fee)

    # BUY / UNKNOWN aggressor trades deplete queue only, never fill.
    m_buy = EpisodeMatcher(spec6b, admit_episode(spec6b, snaps6b).legs_state)
    buy_trade = TradePrint(
        event_id=spec6b.event_id,
        market_id=spec6b.market_id,
        outcome_index=0,
        price_prob=0.55,
        contracts=1500.0,
        aggressor="BUY",
        exchange_ts_ns=spec6b.activated_ts_ns + 5_000_000_000,
        recv_ts_ns=spec6b.activated_ts_ns + 5_000_000_000,
        ordering_ambiguous=False,
    )
    assert m_buy.process_trade(buy_trade) == []
    assert m_buy.legs_state[0].queue_ahead_contracts == pytest.approx(0.0)
    assert m_buy.legs_state[0].status == "ACTIVE"


def test_fee_net_entry_guard():
    fixture = _load_fixture()

    # S4: leg0 fair 0.554, price 0.55, contracts 100 -> edge < 0.005 -> SKIP_FEE_NET_EDGE.
    ep_s4 = _episode_by_scenario(fixture, "S4_fee_guard_skip")
    spec4, snaps4, _, _ = _hydrate_episode(ep_s4)
    fee4, _ = fee_usd_rounded(0.55, 100.0, "maker", carry_in=0.0)
    assert (0.554 - 0.55 - fee4 / 100.0) < 0.005
    adm4 = admit_episode(spec4, snaps4)
    assert adm4.admitted is False
    assert adm4.reason == "SKIP_FEE_NET_EDGE"

    # Passing control: S1 admitted and fills cleanly with expected contribution.
    ep_s1 = _episode_by_scenario(fixture, "S1_join_strict_through_fill")
    spec1, snaps1, stream1, win1 = _hydrate_episode(ep_s1)
    adm1 = admit_episode(spec1, snaps1)
    assert adm1.admitted is True
    m1 = EpisodeMatcher(spec1, adm1.legs_state)
    for ev in stream1:
        m1.process_snapshot(_snapshot_from_dict(ev), fair_prob0=ev.get("fair_prob0"))
    res1 = m1.finalize(win1)
    assert res1.leg_status[0] == "FILLED"
    assert res1.leg_status[1] == "EXPIRED"
    assert len(res1.fills) == 1
    assert res1.fills[0].contracts == pytest.approx(100.0)
    expected_fee, _ = fee_usd_rounded(0.55, 100.0, "maker", carry_in=0.0)
    assert res1.contribution_usd == pytest.approx(100.0 - 55.0 - expected_fee)


def test_adverse_cancel_vs_drift_reprice():
    fixture = _load_fixture()
    ep_s3 = _episode_by_scenario(fixture, "S3_adverse_precedence")
    spec3, snaps3, stream3, win3 = _hydrate_episode(ep_s3)
    adm3 = admit_episode(spec3, snaps3)
    assert adm3.admitted is True

    m3 = EpisodeMatcher(spec3, adm3.legs_state)
    emitted = m3.process_snapshot(
        _snapshot_from_dict(stream3[0]),
        fair_prob0=stream3[0].get("fair_prob0"),
    )
    assert emitted == []
    res3 = m3.finalize(win3)
    assert res3.fills == ()
    assert res3.leg_status[0] == "CANCELLED_ADVERSE"
    assert res3.reentry_eligible[0] is False
    # Frozen fair_at_activation never mutates.
    assert res3.fair_at_activation[0] == pytest.approx(0.60)
    # Leg 1 moved favorably by +0.016 (drift >= 0.010, adverse < 0.015) -> CANCELLED_DRIFT.
    assert res3.leg_status[1] == "CANCELLED_DRIFT"
    assert res3.reentry_eligible[1] is True
    assert res3.fair_at_activation[1] == pytest.approx(0.40)


def test_two_leg_quorum_and_day_cluster():
    fixture = _load_fixture()

    # S5: activation snapshots 45s apart (>30s) -> SKIPPED_QUORUM.
    ep_s5 = _episode_by_scenario(fixture, "S5_quorum_fail")
    spec5, snaps5, _, _ = _hydrate_episode(ep_s5)
    adm5 = admit_episode(spec5, snaps5)
    assert adm5.admitted is False
    assert adm5.reason == "SKIPPED_QUORUM"

    # S7: run three graded episodes across two days via run_matcher.
    s7_episodes = [
        _episode_by_scenario(fixture, "S7_day_cluster_d1_a"),
        _episode_by_scenario(fixture, "S7_day_cluster_d1_b"),
        _episode_by_scenario(fixture, "S7_day_cluster_d2_a"),
    ]
    summary = run_matcher(fixture["manifest"], s7_episodes)
    assert summary["mode"] == "MATCHING"
    assert summary["capability_gate_status"] == "PASS"
    assert summary["inferred_fills"] == 3
    assert summary["execution_evidence"] is False

    # Independent hand calculation using fee_usd_rounded (not the matcher).
    fee = fee_usd_rounded(0.55, 100.0, "maker", carry_in=0.0)[0]
    c1 = 100.0 - 55.0 - fee  # 44.75
    c2 = 0.0 - 55.0 - fee    # -55.25
    c3 = 100.0 - 55.0 - fee  # 44.75
    day1 = c1 + c2
    day2 = c3
    expected_mean = (day1 + day2) / 2.0
    expected_var = ((day1 - expected_mean) ** 2 + (day2 - expected_mean) ** 2) / 1.0
    expected_se = math.sqrt(expected_var) / math.sqrt(2.0)
    expected_lb95 = expected_mean - 1.645 * expected_se

    clusters = summary["day_clusters"]
    assert clusters["n_days"] == 2
    assert clusters["days"]["2026-12-21"]["episodes"] == 2
    assert clusters["days"]["2026-12-21"]["contribution"] == pytest.approx(day1)
    assert clusters["days"]["2026-12-22"]["episodes"] == 1
    assert clusters["days"]["2026-12-22"]["contribution"] == pytest.approx(day2)
    assert clusters["mean_daily_contribution"] == pytest.approx(expected_mean)
    assert clusters["cluster_se"] == pytest.approx(expected_se)
    assert clusters["lb95_one_sided"] == pytest.approx(expected_lb95)

    # Single-day cluster SE must be 0.0.
    single_day = summarize_day_clusters([summary["episodes"][0]])
    assert single_day["n_days"] == 1
    assert single_day["cluster_se"] == 0.0
    assert single_day["lb95_one_sided"] == pytest.approx(single_day["mean_daily_contribution"])


def _imported_module_roots(source: str) -> set[str]:
    tree = ast.parse(source)
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                roots.add(alias.name.split(".")[0])
                roots.add(alias.name)
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".")[0])
            roots.add(node.module)
    return roots


def test_paper_clock_untouched():
    forbidden_network = {"requests", "urllib", "socket", "http", "http.client"}
    matcher_files = [
        REPO_ROOT / "mlb" / "execution" / "prophetx" / "venue_events.py",
        REPO_ROOT / "mlb" / "execution" / "prophetx" / "paper_matcher.py",
    ]
    optional_scripts = [
        REPO_ROOT / "scripts" / "prophetx_event_recorder.py",
        REPO_ROOT / "scripts" / "prophetx_event_replay.py",
    ]

    for path in matcher_files:
        src = path.read_text(encoding="utf-8")
        imports = _imported_module_roots(src)
        assert not (imports & forbidden_network), f"{path.name} imports network module: {imports & forbidden_network}"
        assert "prophetx_paper_clock" not in imports, f"{path.name} imports prophetx_paper_clock"
        assert "prophetx-paper-clock" not in src, f"{path.name} references prophetx-paper-clock path"

    # The recorder/replay may REFERENCE the paper-clock path (the replay's
    # quote-cycle join reads its decisions log read-only, per the Neon spec);
    # what is forbidden is importing the clock module or opening that path
    # for writing. (Refined 2026-12-21: the original blanket string ban also
    # flagged docstring mentions and the replay's read-only default path.)
    import re

    write_open_re = re.compile(
        r"open\([^)]*prophetx[-_]paper[-_]clock[^)]*,\s*[\"'][wax]"
    )
    for path in optional_scripts:
        if not path.exists():
            continue
        src = path.read_text(encoding="utf-8")
        imports = _imported_module_roots(src)
        assert "prophetx_paper_clock" not in imports, f"{path.name} imports prophetx_paper_clock"
        assert not write_open_re.search(src), f"{path.name} opens the paper-clock path for writing"


def test_normalize_markets_payload_shapes():
    envelope = {
        "data": {
            "event_id": "evt_100",
            "markets": [
                {
                    "id": "m_ml",
                    "name": "Moneyline",
                    "status": "OPEN",
                    "selections": [
                        [
                            {"price": -110, "quantity": 100.0, "updated_at": 1000, "strike_id": "a1"},
                            {"price": -150, "quantity": 200.0, "updated_at": 2000, "strike_id": "a1"},
                        ],
                        [
                            {"price": 120, "quantity": 150.0, "updated_at": 1500, "strike_id": "b1"},
                        ],
                    ],
                },
                {
                    "id": "m_spread",
                    "name": "Spread",
                    "market_strikes": [
                        {
                            "name": "-3.5",
                            "selections": [
                                [{"price": -105, "quantity": 50.0, "updated_at": 3000, "strike_id": "sp_a"}],
                                [{"price": -115, "quantity": 60.0, "updated_at": 3100, "strike_id": "sp_b"}],
                            ],
                        }
                    ],
                },
            ],
        }
    }
    snaps = normalize_markets_payload(envelope, recv_ts_ns=5000, local_seq_start=10)
    assert len(snaps) == 4
    assert [s.local_seq for s in snaps] == [10, 11, 12, 13]
    # Sorted descending by price_prob: -150 (0.6) before -110 (0.5238).
    assert snaps[0].market_id == "m_ml"
    assert snaps[0].outcome_index == 0
    assert snaps[0].levels[0].price_american == -150
    assert snaps[0].levels[0].price_prob == pytest.approx(150.0 / 250.0)
    assert snaps[0].exchange_ts_ns == 2000
    assert snaps[1].levels[0].price_prob == pytest.approx(100.0 / 220.0)
    # market_strikes market_id and display name.
    assert snaps[2].market_id == "m_spread:sp_a"
    assert snaps[3].market_id == "m_spread:sp_a"
    assert "-3.5" in snaps[2].market_name

    # Inner dict form works identically.
    inner_snaps = normalize_markets_payload(envelope["data"], recv_ts_ns=5000)
    assert len(inner_snaps) == 4
    assert inner_snaps[0].local_seq == 0

    with pytest.raises(ValueError):
        normalize_markets_payload({"unexpected": []}, recv_ts_ns=0)
