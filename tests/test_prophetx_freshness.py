"""Unit and integration tests for ProphetX hybrid two-layer freshness policy."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from mlb.execution.prophetx import (
    ENABLE_ENV,
    BookView,
    DecisionLog,
    DryRunClient,
    FileFlagSource,
    OutcomeView,
    ProphetXQuoter,
    ProphetXQuoterConfig,
    evaluate_market,
)
from mlb.execution.prophetx.fees import fee_per_payout
from mlb.execution.prophetx.freshness import (
    REGIME_CLOSE_BUFFER,
    REGIME_INPLAY,
    REGIME_PREGAME,
    BookMove,
    BookTick,
    FairObservation,
    FreshnessConfig,
    FreshnessPolicy,
    RestingQuote,
    designated_leader,
)
from mlb.execution.prophetx.panel_fairs import BestBookPanelFairProvider

NOW = 1_800_000_000.0


def _obs(
    *,
    fair_prob0: float | None = 0.55,
    eval_ts: float = NOW,
    snapshot_ts: float = NOW - 10.0,
    latest_book_tick_ts: float | None = NOW - 20.0,
    books: tuple[BookTick, ...] | None = None,
    n_fresh_books: int = 4,
    dispersion_c: float | None = 1.5,
    stream_last_ts: float | None = NOW - 2.0,
    bank_last_write_ts: float | None = NOW - 10.0,
    mins_to_start: float | None = 90.0,
    started: bool = False,
    clock_stopped: bool = False,
    direct_stream: bool = False,
    recent_moves: tuple[BookMove, ...] = (),
) -> FairObservation:
    if books is None:
        books = (
            BookTick(book="pin", prob=0.55, tick_ts=NOW - 20.0, tier=1, weight=1.0),
            BookTick(book="fd", prob=0.55, tick_ts=NOW - 25.0, tier=1, weight=1.0),
            BookTick(book="dk", prob=0.55, tick_ts=NOW - 30.0, tier=2, weight=0.5),
            BookTick(book="mgm", prob=0.55, tick_ts=NOW - 35.0, tier=2, weight=0.5),
        )
    return FairObservation(
        fair_prob0=fair_prob0,
        eval_ts=eval_ts,
        snapshot_ts=snapshot_ts,
        latest_book_tick_ts=latest_book_tick_ts,
        books=books,
        n_fresh_books=n_fresh_books,
        dispersion_c=dispersion_c,
        stream_last_ts=stream_last_ts,
        bank_last_write_ts=bank_last_write_ts,
        mins_to_start=mins_to_start,
        started=started,
        clock_stopped=clock_stopped,
        direct_stream=direct_stream,
        recent_moves=recent_moves,
    )


def _resting_quote(
    *,
    fair: float = 0.55,
    quoted_ts: float = NOW - 10.0,
    regime: str = REGIME_PREGAME,
    offset: float = 0.01,
) -> RestingQuote:
    t0 = fair - offset - fee_per_payout(fair, "maker")
    t1 = (1.0 - fair) - offset - fee_per_payout(1.0 - fair, "maker")
    return RestingQuote(
        market_id="mkt-1",
        event_id="ev-1",
        fair_prob0_at_quote=fair,
        target_prob0=t0,
        target_prob1=t1,
        quoted_ts=quoted_ts,
        regime=regime,
    )


def _make_view(
    *,
    event_id: str = "ev-1",
    market_id: str = "mkt-1",
    mins_to_start: float | None = 90.0,
    sample_ts: float = NOW,
    p0: float = 0.56,
    p1: float = 0.47,
    qty0: float = 50.0,
    qty1: float = 50.0,
) -> BookView:
    outcomes = (
        OutcomeView(strike_id="str-0", name="Team A", best_prob=p0, best_price=-127.0, touch_qty=qty0),
        OutcomeView(strike_id="str-1", name="Team B", best_prob=p1, best_price=112.0, touch_qty=qty1),
    )
    return BookView(
        event_id=event_id,
        event_name="Team A @ Team B",
        tournament="NFL",
        tournament_id=31,
        market_id=market_id,
        market_name="Moneyline",
        market_type="moneyline",
        category="Game Lines",
        line=None,
        scheduled_ts=(sample_ts + mins_to_start * 60.0) if mins_to_start is not None else None,
        mins_to_start=mins_to_start,
        outcomes=outcomes,
        spread=p0 + p1 - 1.0,
        sample_ts=sample_ts,
    )


class _StubFreshProvider:
    """Test provider exposing both fair_prob0 and fair_observation."""

    def __init__(self, obs_fn):
        self._obs_fn = obs_fn

    def fair_prob0(self, view: BookView) -> float | None:
        return self._obs_fn(view, view.sample_ts).fair_prob0

    def fair_observation(self, view: BookView, now: float) -> FairObservation:
        return self._obs_fn(view, now)


# --------------------------------------------------------------------------- #
# Policy unit tests: entry gating
# --------------------------------------------------------------------------- #


def test_policy_entry_allows_fresh_pregame_and_inplay():
    policy = FreshnessPolicy(FreshnessConfig())

    dec_pre = policy.evaluate_entry(_obs())
    assert dec_pre.allowed is True
    assert dec_pre.reason == ""
    assert dec_pre.regime == REGIME_PREGAME

    dec_live = policy.evaluate_entry(
        _obs(
            started=True,
            mins_to_start=-5.0,
            direct_stream=True,
            stream_last_ts=NOW - 2.0,
            snapshot_ts=NOW - 5.0,
            dispersion_c=5.0,
        )
    )
    assert dec_live.allowed is True
    assert dec_live.reason == ""
    assert dec_live.regime == REGIME_INPLAY


@pytest.mark.parametrize(
    ("obs_kwargs", "expected_reason", "expected_regime"),
    [
        ({"fair_prob0": None}, "FAIR_MISSING", REGIME_PREGAME),
        ({"fair_prob0": 0.0}, "FAIR_MISSING", REGIME_PREGAME),
        ({"fair_prob0": 1.0}, "FAIR_MISSING", REGIME_PREGAME),
        ({"mins_to_start": 14.9}, "INSIDE_CLOSE_BUFFER", REGIME_CLOSE_BUFFER),
        ({"mins_to_start": 0.0}, "INSIDE_CLOSE_BUFFER", REGIME_CLOSE_BUFFER),
        ({"started": True, "mins_to_start": -1.0, "direct_stream": False}, "INPLAY_NEEDS_DIRECT_STREAM", REGIME_INPLAY),
        ({"direct_stream": True, "stream_last_ts": None}, "HEARTBEAT_DEAD", REGIME_PREGAME),
        ({"direct_stream": True, "stream_last_ts": NOW - 16.0}, "HEARTBEAT_DEAD", REGIME_PREGAME),
        ({"started": True, "direct_stream": True, "stream_last_ts": NOW - 6.0}, "HEARTBEAT_DEAD", REGIME_INPLAY),
        ({"direct_stream": False, "bank_last_write_ts": None}, "BANK_HEARTBEAT_DEAD", REGIME_PREGAME),
        ({"direct_stream": False, "bank_last_write_ts": NOW - 961.0}, "BANK_HEARTBEAT_DEAD", REGIME_PREGAME),
        ({"snapshot_ts": NOW - 961.0}, "STALE_SNAPSHOT", REGIME_PREGAME),
        ({"started": True, "direct_stream": True, "snapshot_ts": NOW - 16.0}, "STALE_SNAPSHOT", REGIME_INPLAY),
        ({"latest_book_tick_ts": None}, "FAIR_AGE_UNKNOWN", REGIME_PREGAME),
        ({"latest_book_tick_ts": NOW - 181.0}, "STALE_FAIR", REGIME_PREGAME),
        ({"n_fresh_books": 2}, "QUORUM_LOST", REGIME_PREGAME),
        ({"dispersion_c": 4.1}, "DISPERSION_WIDE", REGIME_PREGAME),
        ({"started": True, "direct_stream": True, "snapshot_ts": NOW - 5.0, "dispersion_c": 6.1}, "DISPERSION_WIDE", REGIME_INPLAY),
    ],
)
def test_policy_entry_deny_reasons(obs_kwargs, expected_reason, expected_regime):
    policy = FreshnessPolicy(FreshnessConfig())
    dec = policy.evaluate_entry(_obs(**obs_kwargs))
    assert dec.allowed is False
    assert dec.reason == expected_reason
    assert dec.regime == expected_regime


def test_evaluate_market_uses_observation_when_provided():
    cfg = ProphetXQuoterConfig()
    policy = FreshnessPolicy(cfg.freshness)
    view = _make_view(sample_ts=NOW - 300.0)  # > 240s legacy gate, < 960s pregame snapshot gate

    # Legacy check (no observation) rejects STALE_SNAPSHOT at 240s.
    ev_legacy = evaluate_market(
        view, 0.55, cfg=cfg, balance=200.0, committed=0.0, net_inventory_usd=0.0, now=NOW
    )
    assert ev_legacy.outcome == "SKIPPED"
    assert ev_legacy.reason == "STALE_SNAPSHOT"

    # With observation + policy, fresh book ticks allow entry under hybrid policy.
    ev_hybrid = evaluate_market(
        view,
        0.55,
        cfg=cfg,
        balance=200.0,
        committed=0.0,
        net_inventory_usd=0.0,
        now=NOW,
        observation=_obs(snapshot_ts=NOW - 300.0, latest_book_tick_ts=NOW - 30.0),
        policy=policy,
    )
    assert ev_hybrid.outcome == "QUOTED"

    # Observation rejection overrides STALE_SNAPSHOT with specific policy reason.
    ev_quorum = evaluate_market(
        view,
        0.55,
        cfg=cfg,
        balance=200.0,
        committed=0.0,
        net_inventory_usd=0.0,
        now=NOW,
        observation=_obs(n_fresh_books=2),
        policy=policy,
    )
    assert ev_quorum.outcome == "SKIPPED"
    assert ev_quorum.reason == "QUORUM_LOST"


# --------------------------------------------------------------------------- #
# Policy unit tests: resting quotes & sweep_due
# --------------------------------------------------------------------------- #


def test_policy_resting_hold_reprice_and_pulls():
    policy = FreshnessPolicy(FreshnessConfig())
    quoted_obs = _obs()
    rq = _resting_quote(fair=0.55)

    # Unchanged observation -> HOLD
    hold = policy.evaluate_resting(rq, quoted_obs, _obs(eval_ts=NOW + 5.0, bank_last_write_ts=NOW))
    assert hold.action == "HOLD"
    assert hold.reason == ""

    # Fair drifted >= 0.010 -> REPRICE FAIR_DRIFT
    reprice = policy.evaluate_resting(rq, quoted_obs, _obs(fair_prob0=0.56))
    assert reprice.action == "REPRICE"
    assert reprice.reason == "FAIR_DRIFT"

    # Edge buffer eroded below floor without hitting drift >= 0.010 -> PULL EDGE_BUFFER.
    # Tightly placed quote (0.006 above floor=0.005): small adverse fair move of 0.005 leaves
    # drift < 0.010 while eroding buffer below 0.005.
    tight_rq = _resting_quote(fair=0.55, offset=0.005)
    edge_pull = policy.evaluate_resting(tight_rq, quoted_obs, _obs(fair_prob0=0.545))
    assert edge_pull.action == "PULL"
    assert edge_pull.reason == "EDGE_BUFFER"

    # Leader book single tick move >= 0.025 with newer tick_ts -> PULL LEADER_VELOCITY
    leader_books = (
        BookTick(book="pin", prob=0.576, tick_ts=NOW - 5.0, tier=1, weight=1.0),
        BookTick(book="fd", prob=0.55, tick_ts=NOW - 25.0, tier=1, weight=1.0),
    )
    leader_pull = policy.evaluate_resting(rq, quoted_obs, _obs(books=leader_books))
    assert leader_pull.action == "PULL"
    assert leader_pull.reason == "LEADER_VELOCITY"

    # Non-leader tier-2 book moving 0.03 does NOT trigger LEADER_VELOCITY
    tier2_books = (
        BookTick(book="pin", prob=0.55, tick_ts=NOW - 20.0, tier=1, weight=1.0),
        BookTick(book="dk", prob=0.58, tick_ts=NOW - 5.0, tier=2, weight=0.5),
    )
    assert policy.evaluate_resting(rq, quoted_obs, _obs(books=tier2_books)).action == "HOLD"

    # Multi-book simultaneous move >= 0.015 across >= 2 books within 3.0s -> LEADER_VELOCITY_MULTI
    multi_moves = (
        BookMove(book="pin", delta=0.016, ts=NOW - 2.0),
        BookMove(book="fd", delta=-0.015, ts=NOW - 0.5),
    )
    multi_pull = policy.evaluate_resting(rq, quoted_obs, _obs(recent_moves=multi_moves))
    assert multi_pull.action == "PULL"
    assert multi_pull.reason == "LEADER_VELOCITY_MULTI"

    # Quorum lost -> PULL QUORUM_LOST
    quorum_pull = policy.evaluate_resting(rq, quoted_obs, _obs(n_fresh_books=2))
    assert quorum_pull.action == "PULL"
    assert quorum_pull.reason == "QUORUM_LOST"

    # Close buffer -> PULL T15_SWEEP
    t15_pull = policy.evaluate_resting(rq, quoted_obs, _obs(mins_to_start=12.0))
    assert t15_pull.action == "PULL"
    assert t15_pull.reason == "T15_SWEEP"

    # Regime change pregame -> inplay -> PULL REGIME_CHANGE
    regime_pull = policy.evaluate_resting(
        rq,
        quoted_obs,
        _obs(started=True, mins_to_start=-1.0, direct_stream=True, stream_last_ts=NOW - 1.0),
    )
    assert regime_pull.action == "PULL"
    assert regime_pull.reason == "REGIME_CHANGE"

    # sweep_due helper
    assert policy.sweep_due(_obs(mins_to_start=60.0, started=False)) is False
    assert policy.sweep_due(_obs(mins_to_start=14.0, started=False)) is True
    assert policy.sweep_due(_obs(mins_to_start=-1.0, started=True)) is True


def test_policy_resting_pull_details_populated():
    policy = FreshnessPolicy(FreshnessConfig())
    quoted_obs = _obs()
    rq = _resting_quote(fair=0.55)

    hold = policy.evaluate_resting(rq, quoted_obs, _obs(eval_ts=NOW + 5.0, bank_last_write_ts=NOW))
    assert hold.action == "HOLD"
    assert hold.details == {}

    fair_missing = policy.evaluate_resting(rq, quoted_obs, _obs(fair_prob0=None))
    assert fair_missing.action == "PULL"
    assert fair_missing.reason == "FAIR_MISSING"
    assert isinstance(fair_missing.details, dict) and fair_missing.details
    assert fair_missing.details == {"fair_prob0": None}

    hb_stream = policy.evaluate_resting(
        rq, quoted_obs, _obs(direct_stream=True, stream_last_ts=NOW - 16.0)
    )
    assert hb_stream.action == "PULL"
    assert hb_stream.reason == "HEARTBEAT_DEAD"
    assert isinstance(hb_stream.details, dict) and hb_stream.details
    assert set(hb_stream.details) == {"stream_age_s", "limit_s"}
    assert hb_stream.details["stream_age_s"] == pytest.approx(16.0)
    assert hb_stream.details["limit_s"] == pytest.approx(15.0)

    hb_bank = policy.evaluate_resting(
        rq, quoted_obs, _obs(direct_stream=False, bank_last_write_ts=NOW - 961.0)
    )
    assert hb_bank.action == "PULL"
    assert hb_bank.reason == "BANK_HEARTBEAT_DEAD"
    assert isinstance(hb_bank.details, dict) and hb_bank.details
    assert set(hb_bank.details) == {"bank_age_s", "limit_s"}
    assert hb_bank.details["bank_age_s"] == pytest.approx(961.0)
    assert hb_bank.details["limit_s"] == pytest.approx(960.0)

    regime_change = policy.evaluate_resting(
        rq,
        quoted_obs,
        _obs(started=True, mins_to_start=-1.0, direct_stream=True, stream_last_ts=NOW - 1.0),
    )
    assert regime_change.action == "PULL"
    assert regime_change.reason == "REGIME_CHANGE"
    assert isinstance(regime_change.details, dict) and regime_change.details
    assert regime_change.details == {"from_regime": REGIME_PREGAME, "to_regime": REGIME_INPLAY}

    t15_sweep = policy.evaluate_resting(rq, quoted_obs, _obs(mins_to_start=12.0))
    assert t15_sweep.action == "PULL"
    assert t15_sweep.reason == "T15_SWEEP"
    assert isinstance(t15_sweep.details, dict) and t15_sweep.details
    assert t15_sweep.details == {
        "regime": REGIME_CLOSE_BUFFER,
        "mins_to_start": 12.0,
        "close_buffer_min": 15.0,
    }

    quorum_lost = policy.evaluate_resting(rq, quoted_obs, _obs(n_fresh_books=2))
    assert quorum_lost.action == "PULL"
    assert quorum_lost.reason == "QUORUM_LOST"
    assert isinstance(quorum_lost.details, dict) and quorum_lost.details
    assert quorum_lost.details == {"n_fresh_books": 2, "quorum_min_books": 3}

    dispersion_wide = policy.evaluate_resting(rq, quoted_obs, _obs(dispersion_c=4.1))
    assert dispersion_wide.action == "PULL"
    assert dispersion_wide.reason == "DISPERSION_WIDE"
    assert isinstance(dispersion_wide.details, dict) and dispersion_wide.details
    assert set(dispersion_wide.details) == {"dispersion_c", "cap_c"}
    assert dispersion_wide.details["dispersion_c"] == pytest.approx(4.1)
    assert dispersion_wide.details["cap_c"] == pytest.approx(4.0)


# --------------------------------------------------------------------------- #
# Quoter integration tests
# --------------------------------------------------------------------------- #


def test_quoter_reprices_resting_quotes_on_fair_drift(tmp_path: Path):
    flag_dir = tmp_path / "flags"
    flag_dir.mkdir()
    (flag_dir / "ENABLE").write_text("1", encoding="utf-8")
    fs = FileFlagSource(flag_dir)
    log_path = tmp_path / "decisions.jsonl"
    dlog = DecisionLog(path=log_path)
    client = DryRunClient(balance=200.0)

    state = {"t": NOW, "fair": 0.55}

    def obs_fn(_view: BookView, eval_ts: float) -> FairObservation:
        return _obs(
            fair_prob0=state["fair"],
            eval_ts=eval_ts,
            snapshot_ts=eval_ts - 5.0,
            latest_book_tick_ts=eval_ts - 10.0,
            bank_last_write_ts=eval_ts - 5.0,
        )

    quoter = ProphetXQuoter(
        client,
        _StubFreshProvider(obs_fn),
        fs,
        dlog,
        clock=lambda: state["t"],
        env={ENABLE_ENV: "1"},
    )
    quoter.start()

    # Cycle 1: places 2 resting quotes anchored to fair=0.55
    v1 = _make_view(sample_ts=NOW)
    e1 = quoter.quote_cycle([v1])
    assert len(e1) == 1
    assert e1[0].outcome == "QUOTED"
    assert len(client.attempts) == 2
    assert len(quoter._resting) == 2

    # Cycle 2: fair drifts +0.02 -> REPRICE pulls old 2 quotes and re-quotes in same cycle
    state["t"] = NOW + 30.0
    state["fair"] = 0.57
    v2 = _make_view(sample_ts=state["t"])
    e2 = quoter.quote_cycle([v2])
    assert len(client.cancels) == 2
    assert len(e2) == 1
    assert e2[0].outcome == "QUOTED"
    assert len(client.attempts) == 4
    assert len(quoter._resting) == 2
    assert quoter.exposure.committed() == pytest.approx(10.0)

    records = [json.loads(line) for line in log_path.read_text().splitlines()]
    pull_events = [r for r in records if r["event"] == "RESTING_PULL"]
    assert len(pull_events) == 2
    assert all(r["reason"] == "FAIR_DRIFT" for r in pull_events)


def test_quoter_t15_sweep_cancels_and_skips_close_buffer(tmp_path: Path):
    flag_dir = tmp_path / "flags"
    flag_dir.mkdir()
    (flag_dir / "ENABLE").write_text("1", encoding="utf-8")
    fs = FileFlagSource(flag_dir)
    log_path = tmp_path / "decisions.jsonl"
    dlog = DecisionLog(path=log_path)
    client = DryRunClient(balance=200.0)

    state = {"t": NOW}

    def obs_fn(view: BookView, eval_ts: float) -> FairObservation:
        return _obs(
            fair_prob0=0.55,
            eval_ts=eval_ts,
            snapshot_ts=eval_ts - 5.0,
            latest_book_tick_ts=eval_ts - 10.0,
            bank_last_write_ts=eval_ts - 5.0,
            mins_to_start=view.mins_to_start,
        )

    quoter = ProphetXQuoter(
        client,
        _StubFreshProvider(obs_fn),
        fs,
        dlog,
        clock=lambda: state["t"],
        env={ENABLE_ENV: "1"},
    )
    quoter.start()

    assert quoter.quote_cycle([_make_view(mins_to_start=30.0, sample_ts=NOW)])[0].outcome == "QUOTED"
    assert len(quoter.exposure.open_quotes) == 2

    # Later view inside T-15 close buffer sweeps open quotes and skips INSIDE_CLOSE_BUFFER
    state["t"] = NOW + 60.0
    evals = quoter.quote_cycle([_make_view(mins_to_start=14.0, sample_ts=state["t"])])
    assert len(client.cancels) == 2
    assert len(quoter.exposure.open_quotes) == 0
    assert len(quoter._resting) == 0
    assert len(evals) == 1
    assert evals[0].outcome == "SKIPPED"
    assert evals[0].reason == "INSIDE_CLOSE_BUFFER"

    records = [json.loads(line) for line in log_path.read_text().splitlines()]
    sweeps = [r for r in records if r["event"] == "CANCEL_SWEEP"]
    assert len(sweeps) == 2
    assert all(r["reason"] == "T15_SWEEP" for r in sweeps)


def test_quoter_pull_does_not_requote_same_cycle(tmp_path: Path):
    flag_dir = tmp_path / "flags"
    flag_dir.mkdir()
    (flag_dir / "ENABLE").write_text("1", encoding="utf-8")
    fs = FileFlagSource(flag_dir)
    dlog = DecisionLog(path=tmp_path / "decisions.jsonl")
    client = DryRunClient(balance=200.0)

    state = {"t": NOW, "n_books": 4}

    def obs_fn(_view: BookView, eval_ts: float) -> FairObservation:
        return _obs(
            fair_prob0=0.55,
            eval_ts=eval_ts,
            snapshot_ts=eval_ts - 5.0,
            latest_book_tick_ts=eval_ts - 10.0,
            bank_last_write_ts=eval_ts - 5.0,
            n_fresh_books=state["n_books"],
        )

    quoter = ProphetXQuoter(
        client,
        _StubFreshProvider(obs_fn),
        fs,
        dlog,
        clock=lambda: state["t"],
        env={ENABLE_ENV: "1"},
    )
    quoter.start()
    assert quoter.quote_cycle([_make_view(sample_ts=NOW)])[0].outcome == "QUOTED"

    state["t"] = NOW + 20.0
    state["n_books"] = 2
    evals = quoter.quote_cycle([_make_view(sample_ts=state["t"])])
    assert len(client.cancels) == 2
    assert len(client.attempts) == 2
    assert len(quoter._resting) == 0
    assert evals[0].outcome == "SKIPPED"
    assert evals[0].reason == "QUORUM_LOST"


def test_disabled_quoter_performs_no_cancels_or_sweeps(tmp_path: Path):
    flag_dir = tmp_path / "flags"
    flag_dir.mkdir()
    fs = FileFlagSource(flag_dir)  # ENABLE missing
    log_path = tmp_path / "decisions.jsonl"
    dlog = DecisionLog(path=log_path)
    client = DryRunClient(balance=200.0)

    def obs_fn(view: BookView, eval_ts: float) -> FairObservation:
        return _obs(fair_prob0=0.55, eval_ts=eval_ts, mins_to_start=view.mins_to_start)

    quoter = ProphetXQuoter(
        client,
        _StubFreshProvider(obs_fn),
        fs,
        dlog,
        clock=lambda: NOW,
        env={},  # ENABLE_ENV missing
    )
    quoter.start()
    res = quoter.quote_cycle([_make_view(mins_to_start=5.0, sample_ts=NOW)])
    assert res == []
    assert client.attempts == []
    assert client.cancels == []
    records = [json.loads(line) for line in log_path.read_text().splitlines()]
    assert any(r["reason"] == "DISABLED" for r in records)


def test_panel_fairs_fair_observation_adapter(monkeypatch):
    class _FakeState:
        last_msg_t = NOW - 3.0

    class _FakeService:
        def __init__(self, line_filter=None):
            self.state = _FakeState()

        def fair(self, venue, event, market, as_of=None):
            return {
                "valid": True,
                "prob": 0.54,
                "n_fresh_books": 3,
                "dispersion_c": 1.2,
                "books_used": [
                    {"book": "pin", "prob": 0.54, "age_s": 12.0, "tier": 1, "weight": 1.0},
                    {"book": "fd", "prob": 0.545, "age_s": 25.0, "tier": 1, "weight": 1.0},
                    {"book": "dk", "prob": 0.535, "age_s": 18.0, "tier": 2, "weight": 0.5},
                ],
            }

    class _FakePF:
        FairService = _FakeService

    monkeypatch.setattr("mlb.execution.prophetx.panel_fairs._load_panel_fair", lambda: _FakePF)
    provider = BestBookPanelFairProvider()
    view = _make_view(mins_to_start=45.0, sample_ts=NOW - 10.0)
    obs = provider.fair_observation(view, NOW)
    assert obs.fair_prob0 == pytest.approx(0.54)
    assert obs.snapshot_age_sec == pytest.approx(10.0)
    assert obs.latest_book_tick_ts == pytest.approx((NOW - 10.0) - 12.0)
    assert obs.fair_age_sec == pytest.approx(22.0)
    assert obs.n_fresh_books == 3
    assert obs.dispersion_c == pytest.approx(1.2)
    assert obs.stream_last_ts == pytest.approx(NOW - 3.0)
    assert obs.bank_last_write_ts == pytest.approx(NOW - 10.0)
    assert obs.started is False
    assert obs.direct_stream is False
    assert len(obs.books) == 3


def test_designated_leader():
    obs = _obs(
        books=(
            BookTick(book="pin", prob=0.55, tick_ts=NOW - 20.0, tier=1, weight=1.0),
            BookTick(book="fd", prob=0.55, tick_ts=NOW - 5.0, tier=1, weight=1.0),
            BookTick(book="mgm", prob=0.55, tick_ts=NOW - 30.0, tier=2, weight=0.5),
        )
    )
    leader = designated_leader(obs)
    assert leader is not None
    assert leader.book == "fd"

    # px excluded even with the freshest tick
    obs_px = _obs(
        books=(
            BookTick(book="px", prob=0.56, tick_ts=NOW - 1.0, tier=1, weight=1.0),
            BookTick(book="pin", prob=0.55, tick_ts=NOW - 10.0, tier=1, weight=1.0),
            BookTick(book="mgm", prob=0.55, tick_ts=NOW - 20.0, tier=2, weight=0.5),
        )
    )
    leader_px = designated_leader(obs_px)
    assert leader_px is not None
    assert leader_px.book == "pin"

    # Tie on tick_ts breaks to lower tier number
    obs_tie = _obs(
        books=(
            BookTick(book="mgm", prob=0.55, tick_ts=NOW - 10.0, tier=2, weight=1.0),
            BookTick(book="pin", prob=0.55, tick_ts=NOW - 10.0, tier=1, weight=0.5),
        )
    )
    leader_tie = designated_leader(obs_tie)
    assert leader_tie is not None
    assert leader_tie.book == "pin"

    # Empty books returns None
    assert designated_leader(_obs(books=())) is None


def test_policy_in_window_protection():
    cfg_protect = FreshnessConfig(protect_window_min=60.0)
    policy_protect = FreshnessPolicy(cfg_protect)
    quoted_obs = _obs(fair_prob0=0.55, eval_ts=NOW, mins_to_start=45.0)
    rq = _resting_quote(fair=0.55, quoted_ts=NOW)

    # (1) Fair jump +0.02 within 30s inside T-60m -> PULL FAIR_JUMP_PROTECTION
    dec_jump = policy_protect.evaluate_resting(
        rq,
        quoted_obs,
        _obs(
            fair_prob0=0.57,
            eval_ts=NOW + 30.0,
            snapshot_ts=NOW + 20.0,
            bank_last_write_ts=NOW + 20.0,
            mins_to_start=45.0,
        ),
    )
    assert dec_jump.action == "PULL"
    assert dec_jump.reason == "FAIR_JUMP_PROTECTION"
    assert dec_jump.details["delta_fair_c"] == pytest.approx(2.0)

    # (2) Same fair jump outside protect window (mins_to_start=90) -> REPRICE FAIR_DRIFT
    dec_outside = policy_protect.evaluate_resting(
        rq,
        _obs(fair_prob0=0.55, eval_ts=NOW, mins_to_start=90.0),
        _obs(
            fair_prob0=0.57,
            eval_ts=NOW + 30.0,
            snapshot_ts=NOW + 20.0,
            bank_last_write_ts=NOW + 20.0,
            mins_to_start=90.0,
        ),
    )
    assert dec_outside.action == "REPRICE"
    assert dec_outside.reason == "FAIR_DRIFT"

    # (3) Freshest book sits 0.03 from unmoved fair inside T-60m -> PULL LEADER_AHEAD_PROTECTION
    ahead_books = (
        BookTick(book="fd", prob=0.58, tick_ts=NOW + 25.0, tier=1, weight=1.0),
        BookTick(book="pin", prob=0.55, tick_ts=NOW - 20.0, tier=1, weight=1.0),
        BookTick(book="dk", prob=0.55, tick_ts=NOW - 30.0, tier=2, weight=0.5),
    )
    dec_ahead = policy_protect.evaluate_resting(
        rq,
        quoted_obs,
        _obs(
            fair_prob0=0.55,
            eval_ts=NOW + 30.0,
            snapshot_ts=NOW + 20.0,
            bank_last_write_ts=NOW + 20.0,
            mins_to_start=45.0,
            books=ahead_books,
        ),
    )
    assert dec_ahead.action == "PULL"
    assert dec_ahead.reason == "LEADER_AHEAD_PROTECTION"

    # (4) Default FreshnessConfig() (protect_window_min is None) -> REPRICE FAIR_DRIFT
    policy_default = FreshnessPolicy(FreshnessConfig())
    assert policy_default.cfg.protect_window_min is None
    dec_default = policy_default.evaluate_resting(
        rq,
        quoted_obs,
        _obs(
            fair_prob0=0.57,
            eval_ts=NOW + 30.0,
            snapshot_ts=NOW + 20.0,
            bank_last_write_ts=NOW + 20.0,
            mins_to_start=45.0,
        ),
    )
    assert dec_default.action == "REPRICE"
    assert dec_default.reason == "FAIR_DRIFT"
