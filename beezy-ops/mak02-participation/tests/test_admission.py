"""Tests for admission.py: audit sampling, schedule cache, classify_admission, DeadlineEventQueue."""

from __future__ import annotations

import queue
import pytest

import admission as adm
import candidate as cand


NOW = 1798066800.0


def _leg(ev: str, tk: str) -> dict:
    return {"event_ticker": ev, "market_ticker": tk}


def test_classify_in_window_fully_resolved():
    cfg = cand.CandidateConfig()
    cache = adm.GameScheduleCache({
        "L1": ("nba:2026-12-23:CHI@MIA", NOW + 1800.0),
        "L2": ("nba:2026-12-23:POR@BOS", NOW + 2400.0),
    })
    v = adm.classify_admission([_leg("EV1", "L1"), _leg("EV2", "L2")], cache, NOW, cfg)
    assert v.action == "admit"
    assert v.exclude_reason is None
    assert v.klass == 0
    assert v.resolved is True
    assert v.earliest_start == pytest.approx(NOW + 1800.0)
    assert v.deadline == pytest.approx(NOW + 1800.0 - 600.0)
    assert v.sort_key == pytest.approx(v.deadline)


def test_classify_too_early_admitted_class1():
    cfg = cand.CandidateConfig()
    cache = adm.GameScheduleCache({
        "L1": ("g1", NOW + 7200.0),
        "L2": ("g2", NOW + 9000.0),
    })
    v = adm.classify_admission([_leg("EV1", "L1"), _leg("EV2", "L2")], cache, NOW, cfg)
    assert v.action == "admit"
    assert v.exclude_reason is None
    assert v.klass == 1
    assert v.resolved is True
    assert v.earliest_start == pytest.approx(NOW + 7200.0)
    assert v.deadline == pytest.approx(NOW + 7200.0 - 600.0)
    assert v.sort_key == pytest.approx(NOW + 7200.0 - 3600.0)


def test_classify_timing_dead_excluded():
    cfg = cand.CandidateConfig()
    cache = adm.GameScheduleCache({
        "L1": ("g1", NOW + 300.0),
        "L2": ("g2", NOW + 1800.0),
    })
    v = adm.classify_admission([_leg("EV1", "L1"), _leg("EV2", "L2")], cache, NOW, cfg)
    assert v.action == "exclude"
    assert v.exclude_reason == "timing_dead"
    assert v.resolved is True


def test_classify_timing_boundaries():
    cfg = cand.CandidateConfig()
    cache = adm.GameScheduleCache({
        "E3600": ("g1", NOW + 3600.0),
        "E599": ("g2", NOW + 599.0),
        "E601": ("g3", NOW + 601.0),
    })
    v_3600 = adm.classify_admission([_leg("EV1", "E3600")], cache, NOW, cfg)
    assert v_3600.action == "admit"
    assert v_3600.klass == 0

    v_599 = adm.classify_admission([_leg("EV2", "E599")], cache, NOW, cfg)
    assert v_599.action == "exclude"
    assert v_599.exclude_reason == "timing_dead"

    v_601 = adm.classify_admission([_leg("EV3", "E601")], cache, NOW, cfg)
    assert v_601.action == "admit"
    assert v_601.klass == 0


def test_classify_duplicate_event_ticker_even_without_cache():
    cfg = cand.CandidateConfig()
    v = adm.classify_admission([_leg("SAME_EV", "L1"), _leg("SAME_EV", "L2")], None, NOW, cfg)
    assert v.action == "exclude"
    assert v.exclude_reason == "same_game"


def test_classify_duplicate_game_key_with_distinct_event_tickers():
    cfg = cand.CandidateConfig()
    cache = adm.GameScheduleCache({
        "L1": ("nba:2026-12-23:CHI@MIA", NOW + 1800.0),
        "L2": ("nba:2026-12-23:CHI@MIA", NOW + 1800.0),
    })
    v = adm.classify_admission([_leg("EV1", "L1"), _leg("EV2", "L2")], cache, NOW, cfg)
    assert v.action == "exclude"
    assert v.exclude_reason == "same_game"


def test_classify_one_leg_unresolved_admits_unknown():
    cfg = cand.CandidateConfig()
    cache = adm.GameScheduleCache({
        "L1": ("g1", NOW + 1800.0),
    })
    v = adm.classify_admission([_leg("EV1", "L1"), _leg("EV2", "MISSING")], cache, NOW, cfg)
    assert v.action == "admit"
    assert v.klass == 0
    assert v.resolved is False
    assert v.deadline is None
    assert v.sort_key == pytest.approx(NOW)


def test_classify_duplicate_in_resolved_subset_with_unresolved_leg():
    cfg = cand.CandidateConfig()
    cache = adm.GameScheduleCache({
        "L1": ("g1", NOW + 1800.0),
        "L2": ("g1", NOW + 1800.0),
    })
    v = adm.classify_admission(
        [_leg("EV1", "L1"), _leg("EV2", "L2"), _leg("EV3", "MISSING")],
        cache, NOW, cfg,
    )
    assert v.action == "exclude"
    assert v.exclude_reason == "same_game"


def test_classify_cache_none_admits_unknown():
    cfg = cand.CandidateConfig()
    v = adm.classify_admission([_leg("EV1", "L1"), _leg("EV2", "L2")], None, NOW, cfg)
    assert v.action == "admit"
    assert v.klass == 0
    assert v.resolved is False
    assert v.deadline is None
    assert v.sort_key == pytest.approx(NOW)


def test_classify_earliest_start_uses_minimum_across_legs():
    cfg = cand.CandidateConfig()
    cache = adm.GameScheduleCache({
        "L1": ("g1", NOW + 1800.0),      # +30 min
        "L2": ("g2", NOW + 18000.0),     # +300 min
    })
    v = adm.classify_admission([_leg("EV1", "L1"), _leg("EV2", "L2")], cache, NOW, cfg)
    assert v.action == "admit"
    assert v.klass == 0
    assert v.earliest_start == pytest.approx(NOW + 1800.0)
    assert v.deadline == pytest.approx(NOW + 1200.0)


def test_deadline_queue_ordering_across_and_within_classes():
    clock = [NOW]
    dq = adm.DeadlineEventQueue(maxsize=10, clock=lambda: clock[0])

    # class1 inserted first, class0 second -> class0 comes out first
    assert dq.put_rfq(
        ("rfq_created", {"id": "c1"}, NOW),
        klass=1, sort_key=NOW + 100.0, deadline=NOW + 3100.0, sampled=False,
        earliest_start=NOW + 3700.0,
    )
    assert dq.put_rfq(
        ("rfq_created", {"id": "c0-late"}, NOW),
        klass=0, sort_key=NOW + 900.0, deadline=NOW + 900.0, sampled=False,
        earliest_start=NOW + 1500.0,
    )
    assert dq.put_rfq(
        ("rfq_created", {"id": "c0-early"}, NOW),
        klass=0, sort_key=NOW + 500.0, deadline=NOW + 500.0, sampled=False,
        earliest_start=NOW + 1100.0,
    )
    # tie-break via seq when sort_key equals
    assert dq.put_rfq(
        ("rfq_created", {"id": "c0-tie1"}, NOW),
        klass=0, sort_key=NOW + 700.0, deadline=NOW + 700.0, sampled=False,
    )
    assert dq.put_rfq(
        ("rfq_created", {"id": "c0-tie2"}, NOW),
        klass=0, sort_key=NOW + 700.0, deadline=NOW + 700.0, sampled=False,
    )
    # unknown item sorted by receipt_ts (smaller than NOW + 500)
    assert dq.put_rfq(
        ("rfq_created", {"id": "unk"}, NOW),
        klass=0, sort_key=NOW, deadline=None, sampled=False,
    )

    order = [dq.get(timeout=0)[1]["id"] for _ in range(6)]
    assert order == ["unk", "c0-early", "c0-tie1", "c0-tie2", "c0-late", "c1"]


def test_deadline_queue_expiry_shedding_and_sampled_retention():
    clock = [NOW]
    dq = adm.DeadlineEventQueue(maxsize=10, clock=lambda: clock[0])

    assert dq.put_rfq(
        ("rfq_created", {"id": "exp-drop"}, NOW),
        klass=0, sort_key=NOW + 10.0, deadline=NOW + 10.0, sampled=False,
        earliest_start=NOW + 610.0,
    )
    assert dq.put_rfq(
        ("rfq_created", {"id": "exp-sampled"}, NOW),
        klass=0, sort_key=NOW + 20.0, deadline=NOW + 20.0, sampled=True,
        would_exclude="timing_dead", earliest_start=NOW + 620.0,
    )
    assert dq.put_rfq(
        ("rfq_created", {"id": "live"}, NOW),
        klass=0, sort_key=NOW + 100.0, deadline=NOW + 100.0, sampled=False,
        earliest_start=NOW + 700.0,
    )

    clock[0] = NOW + 50.0
    typ, msg, _ts, meta = dq.get(timeout=0)
    assert typ == "rfq_created" and msg["id"] == "exp-sampled"
    assert meta["sampled"] is True
    assert meta["would_exclude"] == "timing_dead"
    assert meta["earliest_start"] == pytest.approx(NOW + 620.0)
    assert dq.expired_shed == 1

    typ2, msg2, _ts2, meta2 = dq.get(timeout=0)
    assert typ2 == "rfq_created" and msg2["id"] == "live"
    assert meta2["sampled"] is False


def test_deadline_queue_lifecycle_priority_overflow_and_timeout():
    dq = adm.DeadlineEventQueue(maxsize=2, clock=lambda: NOW)
    assert dq.put_rfq(
        ("rfq_created", {"id": "r1"}, NOW),
        klass=0, sort_key=NOW, deadline=None, sampled=False,
    )
    assert dq.put_lifecycle(("quote_accepted", {"quote_id": "q1"}, NOW))
    assert dq.qsize() == 2

    # Overflow returns False at maxsize
    assert dq.put_rfq(
        ("rfq_created", {"id": "r2"}, NOW),
        klass=0, sort_key=NOW, deadline=None, sampled=False,
    ) is False

    # Lifecycle always beats queued RFQ
    typ, msg, _ts, meta = dq.get(timeout=0)
    assert typ == "quote_accepted" and msg["quote_id"] == "q1" and meta == {}

    typ2, msg2, _ts2, _meta2 = dq.get(timeout=0)
    assert typ2 == "rfq_created" and msg2["id"] == "r1"

    with pytest.raises(queue.Empty):
        dq.get(timeout=0.02)


def test_audit_sample_selected_deterministic_and_rate():
    first = adm.audit_sample_selected("rfq-fixed-123", rate=0.01)
    for _ in range(10):
        assert adm.audit_sample_selected("rfq-fixed-123", rate=0.01) is first

    hits = sum(1 for i in range(20_000) if adm.audit_sample_selected(f"rfq-{i}", rate=0.01))
    rate = hits / 20_000.0
    assert 0.005 < rate < 0.015


def test_deadline_queue_freshness_shed_and_drain():
    clock = [NOW]
    dq = adm.DeadlineEventQueue(maxsize=10, clock=lambda: clock[0], freshness_bound_s=30.0)

    assert dq.put_rfq(
        ("rfq_created", {"id": "stale-1"}, NOW),
        klass=0, sort_key=NOW, deadline=None, sampled=False,
    )
    assert dq.put_rfq(
        ("rfq_created", {"id": "fresh-1"}, NOW + 25.0),
        klass=0, sort_key=NOW + 25.0, deadline=None, sampled=False,
    )

    clock[0] = NOW + 35.0
    typ, msg, ts, meta = dq.get(timeout=0)
    assert typ == "rfq_created"
    assert msg["id"] == "fresh-1"
    assert ts == pytest.approx(NOW + 25.0)
    assert meta["sampled"] is False
    assert dq.stale_shed == 1

    records = dq.drain_stale_records()
    assert len(records) == 1
    assert records[0] == {
        "rfq_id": "stale-1",
        "receipt_ts": NOW,
        "shed_ts": NOW + 35.0,
        "age_s": pytest.approx(35.0),
        "sampled": False,
    }
    assert dq.drain_stale_records() == []
    assert dq.stale_shed == 1


def test_deadline_queue_freshness_shed_applies_to_sampled_items():
    clock = [NOW]
    dq = adm.DeadlineEventQueue(maxsize=10, clock=lambda: clock[0], freshness_bound_s=30.0)

    assert dq.put_rfq(
        ("rfq_created", {"id": "stale-sampled"}, NOW),
        klass=0, sort_key=NOW, deadline=NOW + 10.0, sampled=True,
        would_exclude="timing_dead",
    )
    assert dq.put_rfq(
        ("rfq_created", {"id": "fresh-2"}, NOW + 20.0),
        klass=0, sort_key=NOW + 20.0, deadline=None, sampled=False,
    )

    clock[0] = NOW + 31.0
    typ, msg, _ts, _meta = dq.get(timeout=0)
    assert typ == "rfq_created" and msg["id"] == "fresh-2"
    assert dq.stale_shed == 1
    assert dq.expired_shed == 0

    records = dq.drain_stale_records()
    assert len(records) == 1
    assert records[0]["rfq_id"] == "stale-sampled"
    assert records[0]["sampled"] is True
    assert records[0]["age_s"] == pytest.approx(31.0)


def test_deadline_queue_freshness_shed_skips_klass1():
    clock = [NOW]
    dq = adm.DeadlineEventQueue(maxsize=10, clock=lambda: clock[0], freshness_bound_s=30.0)

    assert dq.put_rfq(
        ("rfq_created", {"id": "deferred-k1"}, NOW),
        klass=1, sort_key=NOW + 100.0, deadline=None, sampled=False,
    )

    clock[0] = NOW + 300.0
    typ, msg, _ts, _meta = dq.get(timeout=0)
    assert typ == "rfq_created" and msg["id"] == "deferred-k1"
    assert dq.stale_shed == 0
    assert dq.drain_stale_records() == []


def test_deadline_queue_freshness_bound_none_preserves_legacy_behavior():
    clock = [NOW]
    dq = adm.DeadlineEventQueue(maxsize=10, clock=lambda: clock[0])

    assert dq.put_rfq(
        ("rfq_created", {"id": "old-legacy"}, NOW),
        klass=0, sort_key=NOW, deadline=None, sampled=False,
    )

    clock[0] = NOW + 10_000.0
    typ, msg, _ts, _meta = dq.get(timeout=0)
    assert typ == "rfq_created" and msg["id"] == "old-legacy"
    assert dq.stale_shed == 0
    assert dq.drain_stale_records() == []


def test_deadline_queue_freshness_shed_lifecycle_still_first():
    clock = [NOW]
    dq = adm.DeadlineEventQueue(maxsize=10, clock=lambda: clock[0], freshness_bound_s=30.0)

    assert dq.put_rfq(
        ("rfq_created", {"id": "stale-behind"}, NOW),
        klass=0, sort_key=NOW, deadline=None, sampled=False,
    )
    assert dq.put_rfq(
        ("rfq_created", {"id": "fresh-behind"}, NOW + 50.0),
        klass=0, sort_key=NOW + 50.0, deadline=None, sampled=False,
    )
    assert dq.put_lifecycle(("quote_accepted", {"quote_id": "q1"}, NOW))

    clock[0] = NOW + 60.0
    typ1, msg1, _ts1, meta1 = dq.get(timeout=0)
    assert typ1 == "quote_accepted" and msg1["quote_id"] == "q1" and meta1 == {}
    # Lifecycle popped before examining heap -> stale RFQ not shed yet.
    assert dq.stale_shed == 0

    typ2, msg2, _ts2, _meta2 = dq.get(timeout=0)
    assert typ2 == "rfq_created" and msg2["id"] == "fresh-behind"
    assert dq.stale_shed == 1
    assert [r["rfq_id"] for r in dq.drain_stale_records()] == ["stale-behind"]


def test_deadline_queue_freshness_shed_burst_100_stale_then_fresh():
    clock = [NOW]
    dq = adm.DeadlineEventQueue(maxsize=200, clock=lambda: clock[0], freshness_bound_s=30.0)

    for i in range(100):
        assert dq.put_rfq(
            ("rfq_created", {"id": f"stale-{i}"}, NOW),
            klass=0, sort_key=NOW + i * 0.001, deadline=None, sampled=(i % 10 == 0),
        )
    assert dq.put_rfq(
        ("rfq_created", {"id": "fresh-winner"}, NOW + 40.0),
        klass=0, sort_key=NOW + 40.0, deadline=None, sampled=False,
    )

    clock[0] = NOW + 50.0
    typ, msg, _ts, _meta = dq.get(timeout=0)
    assert typ == "rfq_created" and msg["id"] == "fresh-winner"
    assert dq.stale_shed == 100
    records = dq.drain_stale_records()
    assert len(records) == 100
    assert sum(1 for r in records if r["sampled"]) == 10
