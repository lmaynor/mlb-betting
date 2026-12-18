"""Offline unit and integration tests for the ProphetX live quoting package."""

from __future__ import annotations

import json
import os
from dataclasses import replace
from pathlib import Path

import pytest

from mlb.execution.prophetx import (
    ENABLE_ENV,
    ORDERS_ARMED_ENV,
    USER_AGENT,
    BookMidFairProvider,
    BookView,
    DecisionLog,
    DryRunClient,
    ExposureBook,
    FileFairProvider,
    FileFlagSource,
    GcsFlagSource,
    OutcomeView,
    ProductionNotEnabled,
    ProphetXAPIError,
    ProphetXClient,
    PX_MAKER_FEE_COEF,
    PX_TAKER_FEE_COEF,
    ProphetXQuoter,
    ProphetXQuoterConfig,
    american_to_prob,
    build_orders_client,
    evaluate_market,
    expected_fee_drag,
    paper_clock_config,
    prob_to_american_conservative,
    resolved_fee_coef,
    views_from_markets,
    views_from_probe_rows,
)
from mlb.execution.prophetx.freshness import BookTick, FairObservation
from scripts.prophetx_live_quotes import check_live_preconditions, main as cli_main, run_dry_run


NOW = 1_800_000_000.0


def _make_view(
    *,
    event_id: str = "ev-1",
    market_id: str = "mkt-1",
    line=None,
    mins_to_start: float | None = 90.0,
    sample_ts: float = NOW,
    p0: float = 0.52,
    p1: float = 0.51,
    qty0: float = 50.0,
    qty1: float = 50.0,
    outcomes_override: tuple[OutcomeView, ...] | None = None,
) -> BookView:
    outcomes = (
        OutcomeView(strike_id="str-0", name="Team A", best_prob=p0, best_price=-108.0, touch_qty=qty0),
        OutcomeView(strike_id="str-1", name="Team B", best_prob=p1, best_price=-104.0, touch_qty=qty1),
    )
    if outcomes_override is not None:
        outcomes = outcomes_override  # type: ignore[assignment]
    spread = (outcomes[0].best_prob + outcomes[1].best_prob - 1.0) if len(outcomes) == 2 else 0.0
    return BookView(
        event_id=event_id,
        event_name="Team A @ Team B",
        tournament="NFL",
        tournament_id=31,
        market_id=market_id,
        market_name="Moneyline",
        market_type="moneyline",
        category="Game Lines",
        line=line,
        scheduled_ts=(sample_ts + mins_to_start * 60.0) if mins_to_start is not None else None,
        mins_to_start=mins_to_start,
        outcomes=outcomes,
        spread=spread,
        sample_ts=sample_ts,
    )


class _FakeResp:
    def __init__(self, status_code: int, payload=None, text: str = ""):
        self.status_code = status_code
        self._payload = payload
        self.text = text or (json.dumps(payload) if payload is not None else "")
        self.content = b"" if payload is None and not text else self.text.encode("utf-8")

    def json(self):
        return self._payload


class _FakeSession:
    def __init__(self, handler):
        self.handler = handler
        self.headers: dict[str, str] = {}
        self.calls: list[dict] = []

    def request(self, method: str, url: str, params=None, json=None, headers=None, timeout=None):
        call = {
            "method": method,
            "url": url,
            "params": params,
            "json": json,
            "headers": dict(headers or {}),
            "timeout": timeout,
        }
        self.calls.append(call)
        return self.handler(call)


# --------------------------------------------------------------------------- #
# Odds math & fee drag
# --------------------------------------------------------------------------- #


def test_prob_to_american_conservative_grid_and_spot_values():
    for step in range(5, 96, 5):
        target = step / 100.0
        price = prob_to_american_conservative(target)
        assert price <= -100 or price >= 100
        imp = american_to_prob(price)
        assert imp is not None
        assert imp <= target + 1e-12
        assert imp > target - 0.02

    # Spot regions: -110 (~0.5238) and +150 (0.40)
    assert prob_to_american_conservative(110.0 / 210.0) == -110
    assert prob_to_american_conservative(0.5230) == -109
    assert american_to_prob(-109) <= 0.5230

    assert prob_to_american_conservative(0.40) == 150
    assert prob_to_american_conservative(0.3999) == 151
    assert american_to_prob(151) <= 0.3999

    # Out-of-range inputs are clamped into [0.001, 0.999]
    low = prob_to_american_conservative(-0.5)
    high = prob_to_american_conservative(1.5)
    assert american_to_prob(low) <= 0.001 + 1e-12
    assert american_to_prob(high) <= 0.999 + 1e-12


def test_expected_fee_drag_and_evaluate_market_impact():
    # Published fee (Dec 11, 2026): probability-space per-contract drag = coef * P * (1 - P).
    assert expected_fee_drag(0.55, 0.0) == 0.0
    d1 = expected_fee_drag(0.60, PX_MAKER_FEE_COEF)
    d2 = expected_fee_drag(0.60, 2 * PX_MAKER_FEE_COEF)
    assert d1 == pytest.approx(0.01 * 0.60 * 0.40)
    assert d2 == pytest.approx(2.0 * d1)
    assert expected_fee_drag(0.60, PX_TAKER_FEE_COEF) == pytest.approx(0.025 * 0.60 * 0.40)

    # Default config resolves to the published maker coefficient; an explicit
    # override is a sensitivity knob only.
    assert resolved_fee_coef(ProphetXQuoterConfig()) == PX_MAKER_FEE_COEF
    assert resolved_fee_coef(ProphetXQuoterConfig(fee_coef=0.0)) == 0.0

    view = _make_view()
    cfg0 = ProphetXQuoterConfig(fee_coef=0.0)
    cfg_pub = ProphetXQuoterConfig()
    ev0 = evaluate_market(view, 0.55, cfg=cfg0, balance=200.0, committed=0.0, net_inventory_usd=0.0, now=NOW)
    ev_pub = evaluate_market(view, 0.55, cfg=cfg_pub, balance=200.0, committed=0.0, net_inventory_usd=0.0, now=NOW)
    assert ev0.outcome == "QUOTED" and ev_pub.outcome == "QUOTED"
    assert ev0.sides[0].target_prob - ev_pub.sides[0].target_prob == pytest.approx(expected_fee_drag(0.54, PX_MAKER_FEE_COEF))
    assert ev0.sides[1].target_prob - ev_pub.sides[1].target_prob == pytest.approx(expected_fee_drag(0.44, PX_MAKER_FEE_COEF))


# --------------------------------------------------------------------------- #
# Pure market evaluator: happy path, gates, inventory, caps
# --------------------------------------------------------------------------- #


def test_evaluate_market_happy_path():
    cfg = ProphetXQuoterConfig()
    view = _make_view()
    fair0 = 0.50
    ev = evaluate_market(view, fair0, cfg=cfg, balance=200.0, committed=0.0, net_inventory_usd=0.0, now=NOW)
    assert ev.outcome == "QUOTED"
    assert ev.reason == ""
    assert len(ev.sides) == 2
    assert ev.committed_after == pytest.approx(2 * cfg.base_quote_usd)

    for idx, side in enumerate(ev.sides):
        fair = fair0 if idx == 0 else (1.0 - fair0)
        imp = american_to_prob(side.american_price)
        assert imp is not None
        assert imp <= fair - cfg.quote_offset + 1e-12
        assert side.stake_usd == pytest.approx(cfg.base_quote_usd)


@pytest.mark.parametrize(
    ("kwargs", "fair", "now_offset", "expected_reason"),
    [
        ({"mins_to_start": None}, 0.5, 0.0, "WINDOW_UNKNOWN"),
        ({"mins_to_start": 241.0}, 0.5, 0.0, "TOO_EARLY"),
        ({"mins_to_start": 14.9}, 0.5, 0.0, "INSIDE_CLOSE_BUFFER"),
        ({}, 0.5, 241.0, "STALE_SNAPSHOT"),
        ({"p0": 0.505, "p1": 0.505}, 0.5, 0.0, "SPREAD_TOO_TIGHT"),
        ({"qty0": 24.0}, 0.5, 0.0, "TOUCH_TOO_THIN"),
        ({"qty1": 10.0}, 0.5, 0.0, "TOUCH_TOO_THIN"),
        ({}, None, 0.0, "FAIR_MISSING"),
        ({}, 0.0, 0.0, "FAIR_MISSING"),
        ({}, 1.0, 0.0, "FAIR_MISSING"),
    ],
)
def test_evaluate_market_gates(kwargs, fair, now_offset, expected_reason):
    cfg = ProphetXQuoterConfig()
    view = _make_view(**kwargs)
    ev = evaluate_market(
        view,
        fair,
        cfg=cfg,
        balance=200.0,
        committed=0.0,
        net_inventory_usd=0.0,
        now=NOW + now_offset,
    )
    assert ev.outcome == "SKIPPED"
    assert ev.reason == expected_reason
    assert ev.sides == ()


def test_evaluate_market_inventory_caps_and_skew():
    cfg = ProphetXQuoterConfig()  # cap = 2.0 * 5.00 = 10.00
    view = _make_view()

    ev_neutral = evaluate_market(view, 0.50, cfg=cfg, balance=200.0, committed=0.0, net_inventory_usd=0.0, now=NOW)
    ev_long0 = evaluate_market(view, 0.50, cfg=cfg, balance=200.0, committed=0.0, net_inventory_usd=5.0, now=NOW)
    assert len(ev_long0.sides) == 2
    assert ev_long0.sides[0].target_prob < ev_neutral.sides[0].target_prob
    assert ev_long0.sides[1].target_prob > ev_neutral.sides[1].target_prob

    ev_cap_long = evaluate_market(view, 0.50, cfg=cfg, balance=200.0, committed=0.0, net_inventory_usd=10.0, now=NOW)
    assert ev_cap_long.outcome == "QUOTED"
    assert [s.outcome_index for s in ev_cap_long.sides] == [1]

    ev_cap_short = evaluate_market(view, 0.50, cfg=cfg, balance=200.0, committed=0.0, net_inventory_usd=-10.0, now=NOW)
    assert ev_cap_short.outcome == "QUOTED"
    assert [s.outcome_index for s in ev_cap_short.sides] == [0]


def test_evaluate_market_caps_and_headroom():
    view = _make_view()

    cfg_per = ProphetXQuoterConfig(base_quote_usd=8.0, per_quote_cap_usd=3.0, aggregate_cap_usd=50.0)
    ev_per = evaluate_market(view, 0.50, cfg=cfg_per, balance=200.0, committed=0.0, net_inventory_usd=0.0, now=NOW)
    assert [s.stake_usd for s in ev_per.sides] == [3.0, 3.0]

    # Headroom = 7.0 -> side 0 gets 5.0, side 1 gets remaining 2.0
    cfg_agg = ProphetXQuoterConfig(base_quote_usd=5.0, per_quote_cap_usd=10.0, aggregate_cap_usd=10.0)
    ev_agg = evaluate_market(view, 0.50, cfg=cfg_agg, balance=200.0, committed=3.0, net_inventory_usd=0.0, now=NOW)
    assert [s.stake_usd for s in ev_agg.sides] == [5.0, 2.0]
    assert ev_agg.committed_after == pytest.approx(10.0)

    # Balance < aggregate_cap uses balance as ceiling (6.5 total -> 5.0 + 1.5)
    ev_bal = evaluate_market(view, 0.50, cfg=ProphetXQuoterConfig(), balance=6.5, committed=0.0, net_inventory_usd=0.0, now=NOW)
    assert [s.stake_usd for s in ev_bal.sides] == [5.0, 1.5]

    # Headroom < min_stake drops both -> AGGREGATE_CAP
    ev_full = evaluate_market(view, 0.50, cfg=cfg_agg, balance=200.0, committed=9.5, net_inventory_usd=0.0, now=NOW)
    assert ev_full.outcome == "SKIPPED"
    assert ev_full.reason == "AGGREGATE_CAP"

    # Config stake < min_stake -> MIN_STAKE
    cfg_small = ProphetXQuoterConfig(base_quote_usd=0.5, min_stake_usd=1.0)
    ev_small = evaluate_market(view, 0.50, cfg=cfg_small, balance=200.0, committed=0.0, net_inventory_usd=0.0, now=NOW)
    assert ev_small.outcome == "SKIPPED"
    assert ev_small.reason == "MIN_STAKE"


# --------------------------------------------------------------------------- #
# Client safety gates and HTTP behavior
# --------------------------------------------------------------------------- #


def test_client_safety_gates_and_fake_session_calls(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda _s: None)

    def handler(call):
        url = call["url"]
        if url.endswith("/auth/login"):
            return _FakeResp(200, {"data": {"access_token": "tok-123"}})
        if url.endswith("/v4/mm/get_balance"):
            return _FakeResp(
                200,
                {"data": {"balance": "123.45", "matched_order_balance": "10.0", "unmatched_order_balance": "5.0"}},
            )
        if url.endswith("/mm/get_sport_events"):
            return _FakeResp(404, {"error": "empty"})
        if url.endswith("/v4/mm/submit_order"):
            return _FakeResp(200, {"data": {"order_id": "ord-99"}})
        return _FakeResp(200, {})

    ro_sess = _FakeSession(handler)
    ro = ProphetXClient("k", "s", environment="production-readonly", session=ro_sess, pace_s=0.0, env={})
    with pytest.raises(ProductionNotEnabled):
        ro.submit_order("str-0", -110, 5.0, "ext-1")
    with pytest.raises(ProductionNotEnabled):
        ro.cancel_order(external_id="ext-1")
    with pytest.raises(ProductionNotEnabled):
        ro.cancel_all_orders()
    assert ro_sess.calls == []

    assert ro.available_balance() == pytest.approx(123.45)
    assert ro.get_sport_events(31) == []
    assert all(c["headers"]["User-Agent"] == USER_AGENT for c in ro_sess.calls)

    with pytest.raises(ProductionNotEnabled):
        ProphetXClient("k", "s", environment="production-orders", session=_FakeSession(handler), env={})

    ord_sess = _FakeSession(handler)
    armed = ProphetXClient(
        "k",
        "s",
        environment="production-orders",
        session=ord_sess,
        pace_s=0.0,
        env={ORDERS_ARMED_ENV: "1"},
    )
    resp = armed.submit_order("str-0", -110, 5.0, "ext-abc")
    assert resp["data"]["order_id"] == "ord-99"
    sub_call = [c for c in ord_sess.calls if c["url"].endswith("/v4/mm/submit_order")][0]
    assert sub_call["json"]["order_strategy"] == "ALO"
    assert sub_call["json"]["external_id"] == "ext-abc"
    assert sub_call["headers"]["Authorization"] == "Bearer tok-123"


def test_client_retries_429_and_401_relogin_once(monkeypatch):
    sleeps: list[float] = []
    monkeypatch.setattr("time.sleep", lambda s: sleeps.append(s))

    state = {"login_count": 0, "bal_calls": 0}

    def handler(call):
        url = call["url"]
        if url.endswith("/auth/login"):
            state["login_count"] += 1
            return _FakeResp(200, {"data": {"access_token": f"tok-{state['login_count']}"}})
        if url.endswith("/v4/mm/get_balance"):
            state["bal_calls"] += 1
            if state["bal_calls"] == 1:
                return _FakeResp(401, text="expired")
            if state["bal_calls"] == 2:
                return _FakeResp(429, text="rate limit")
            return _FakeResp(200, {"data": {"balance": "77.0"}})
        return _FakeResp(500, text="unexpected")

    client = ProphetXClient("k", "s", environment="sandbox", session=_FakeSession(handler), pace_s=0.0, env={})
    assert client.available_balance() == pytest.approx(77.0)
    assert state["login_count"] == 2
    assert sleeps == [5.0 * (2 ** 1)]

    def always_401(call):
        if call["url"].endswith("/auth/login"):
            return _FakeResp(200, {"data": {"access_token": "tok"}})
        return _FakeResp(401, text="unauthorized")

    client2 = ProphetXClient("k", "s", environment="sandbox", session=_FakeSession(always_401), pace_s=0.0, env={})
    with pytest.raises(ProphetXAPIError) as exc_info:
        client2.get_balance()
    assert exc_info.value.status_code == 401


# --------------------------------------------------------------------------- #
# Flags & Quoter lifecycle
# --------------------------------------------------------------------------- #


def test_file_and_gcs_flag_sources(tmp_path: Path):
    missing = FileFlagSource(tmp_path / "does_not_exist")
    assert missing.flags() == (False, True, False)

    flag_dir = tmp_path / "flags"
    flag_dir.mkdir()
    fs = FileFlagSource(flag_dir)
    assert fs.flags() == (False, False, True)

    (flag_dir / "ENABLE").write_text("1", encoding="utf-8")
    assert fs.flags() == (True, False, True)

    (flag_dir / "STOP").write_text("1", encoding="utf-8")
    assert fs.flags() == (True, True, True)

    def broken(_key: str) -> bool:
        raise RuntimeError("gcs down")

    assert GcsFlagSource(exists_fn=broken).flags() == (False, True, False)


def test_quoter_lifecycle_fills_settle_reconcile_stop(tmp_path: Path):
    flag_dir = tmp_path / "flags"
    flag_dir.mkdir()
    fs = FileFlagSource(flag_dir)
    log_path = tmp_path / "decisions.jsonl"
    dlog = DecisionLog(path=log_path)
    client = DryRunClient(balance=200.0)
    view = _make_view(market_id="mkt-1")
    fair_provider = BookMidFairProvider()

    # Disabled when ENABLE flag / env missing
    quoter_off = ProphetXQuoter(client, fair_provider, fs, dlog, clock=lambda: NOW, env={})
    quoter_off.start()
    assert quoter_off.quote_cycle([view]) == []
    assert client.attempts == []
    records = [json.loads(line) for line in log_path.read_text().splitlines()]
    assert any(r["reason"] == "DISABLED" for r in records)

    # Enable both FileFlagSource and env
    (flag_dir / "ENABLE").write_text("1", encoding="utf-8")
    quoter = ProphetXQuoter(client, fair_provider, fs, dlog, clock=lambda: NOW, env={ENABLE_ENV: "1"})
    quoter.start()
    evals = quoter.quote_cycle([view])
    assert len(evals) == 1
    assert evals[0].outcome == "QUOTED"
    assert len(client.attempts) == 2
    assert quoter.exposure.committed() == pytest.approx(10.0)

    ext0 = client.attempts[0]["external_id"]
    ext1 = client.attempts[1]["external_id"]

    # Fill side 0 -> +5.0 net inventory, refresh balance
    client.balance = 195.0
    quoter.on_order_update(ext0, "filled")
    assert quoter.exposure.net_inventory("mkt-1") == pytest.approx(5.0)
    assert quoter.balance == pytest.approx(195.0)

    # Reconcile out ext1 -> released
    quoter.reconcile(set())
    assert ext1 not in quoter.exposure.open_quotes
    assert quoter.exposure.committed() == pytest.approx(5.0)

    # Settle ext0 -> releases filled exposure & net inventory, refreshes balance
    client.balance = 204.5
    quoter.settle(ext0, won=True)
    assert quoter.exposure.committed() == pytest.approx(0.0)
    assert quoter.exposure.net_inventory("mkt-1") == pytest.approx(0.0)
    assert quoter.balance == pytest.approx(204.5)

    # New quote cycle -> open quotes exist; then STOP triggers cancel_all_open
    quoter.quote_cycle([view])
    assert len(quoter.exposure.open_quotes) == 2
    (flag_dir / "STOP").write_text("1", encoding="utf-8")
    assert quoter.quote_cycle([view]) == []
    assert len(client.cancels) == 2
    assert quoter.exposure.committed() == pytest.approx(0.0)


def test_quoter_sweep_settlements_and_build_orders_client(tmp_path: Path):
    flag_dir = tmp_path / "flags"
    flag_dir.mkdir()
    (flag_dir / "ENABLE").write_text("1", encoding="utf-8")
    quoter = ProphetXQuoter(
        DryRunClient(balance=100.0),
        BookMidFairProvider(),
        FileFlagSource(flag_dir),
        DecisionLog(path=tmp_path / "d.jsonl"),
        clock=lambda: NOW,
        env={ENABLE_ENV: "1"},
    )
    quoter.start()
    quoter.quote_cycle([_make_view(market_id="mkt-1")])
    ext0, ext1 = quoter.client.attempts[0]["external_id"], quoter.client.attempts[1]["external_id"]
    quoter.on_order_update(ext0, "filled")
    quoter.on_order_update(ext1, "filled")
    assert quoter.exposure.net_inventory("mkt-1") == pytest.approx(0.0)

    settled = quoter.sweep_settlements(
        [
            {"external_id": ext0, "settled": True, "won": True},
            {"external_id": ext1, "settled": False, "won": None},
        ]
    )
    assert settled == [ext0]
    assert ext0 not in quoter.exposure.filled_unsettled
    assert ext1 in quoter.exposure.filled_unsettled

    with pytest.raises(ProductionNotEnabled):
        build_orders_client("k", "s", env={})
    with pytest.raises(ProductionNotEnabled):
        build_orders_client("k", "s", env={ENABLE_ENV: "1"})
    c = build_orders_client("k", "s", env={ENABLE_ENV: "1", ORDERS_ARMED_ENV: "1"})
    assert c.environment == "production-orders"


# --------------------------------------------------------------------------- #
# Raw markets adapter & FileFairProvider
# --------------------------------------------------------------------------- #


def test_views_from_markets_and_file_fair_provider(tmp_path: Path):
    event = {
        "id": "ev-raw-1",
        "name": "Bills @ Chiefs",
        "tournament_id": 31,
        "scheduled": "2026-11-26T21:00:00Z",
    }
    now = 1795723200.0  # 2026-11-26T20:00:00Z (60m before scheduled)
    markets = [
        {
            "id": "mkt-ml",
            "name": "Moneyline",
            "type": "moneyline",
            "category_name": "Game Lines",
            "selections": [
                [
                    {"price": -115, "quantity": 20.0, "strike_id": "s-ml-0-worse", "name": "Bills"},
                    {"price": -108, "quantity": 45.0, "strike_id": "s-ml-0-best", "name": "Bills"},
                ],
                [
                    {"price": -104, "quantity": 60.0, "strike_id": "s-ml-1-best", "name": "Chiefs"},
                ],
            ],
        },
        {
            "id": "mkt-sp",
            "name": "Spread",
            "type": "spread",
            "category_name": "Game Lines",
            "market_strikes": [
                {
                    "name": "-10.5",
                    "selections": [
                        [{"price": 220, "quantity": 30.0, "strike": -10.5, "strike_id": "s-alt-0", "name": "Bills -10.5"}],
                        [{"price": -280, "quantity": 30.0, "strike": 10.5, "strike_id": "s-alt-1", "name": "Chiefs +10.5"}],
                    ],
                },
                {
                    "name": "-2.5",
                    "selections": [
                        [{"price": -105, "quantity": 40.0, "strike": -2.5, "strike_id": "s-main-0", "name": "Bills -2.5"}],
                        [{"price": -105, "quantity": 40.0, "strike": 2.5, "strike_id": "s-main-1", "name": "Chiefs +2.5"}],
                    ],
                },
            ],
        },
        {
            "id": "mkt-1h",
            "name": "1H Moneyline",
            "type": "moneyline",
            "category_name": "First Half",
            "selections": [
                [{"price": -105, "quantity": 40.0, "strike_id": "s-1h-0", "name": "Bills"}],
                [{"price": -105, "quantity": 40.0, "strike_id": "s-1h-1", "name": "Chiefs"}],
            ],
        },
    ]

    views = views_from_markets(event, markets, now=now)
    assert len(views) == 2
    by_mkt = {v.market_id: v for v in views}
    assert by_mkt["mkt-ml"].outcomes[0].strike_id == "s-ml-0-best"
    assert by_mkt["mkt-ml"].outcomes[0].touch_qty == pytest.approx(45.0)
    assert by_mkt["mkt-ml"].mins_to_start == pytest.approx(60.0)
    assert by_mkt["mkt-sp"].line == -2.5
    assert by_mkt["mkt-sp"].outcomes[0].strike_id == "s-main-0"

    fairs_path = tmp_path / "fairs.json"
    fairs_path.write_text(
        json.dumps({"ev-raw-1:mkt-ml:None": 0.49, "ev-raw-1:mkt-sp:-2.5": 0.51}),
        encoding="utf-8",
    )
    fp = FileFairProvider(fairs_path)
    assert fp.fair_prob0(by_mkt["mkt-ml"]) == pytest.approx(0.49)
    assert fp.fair_prob0(by_mkt["mkt-sp"]) == pytest.approx(0.51)


# --------------------------------------------------------------------------- #
# Dry-run script & live refusal
# --------------------------------------------------------------------------- #


def test_dry_run_fixture_replay(tmp_path: Path):
    probe_dir = tmp_path / "probe"
    probe_dir.mkdir()
    sample_utc = "2026-11-26T18:00:00Z"
    scheduled_utc = "2026-11-26T19:30:00Z"  # 90m ahead of sample_utc

    rows = [
        # 1. NFL moneyline Game Lines (wide spread: 0.52 + 0.51 - 1 = 0.03)
        {
            "tournament": "NFL",
            "tournament_id": 31,
            "event_id": "ev-nfl-1",
            "event": "Lions @ Bears",
            "event_status": "not_started",
            "scheduled_utc": scheduled_utc,
            "sample_ts_utc": sample_utc,
            "market_id": "mkt-ml",
            "market_name": "Moneyline",
            "category": "Game Lines",
            "type": "moneyline",
            "line": None,
            "outcomes": [
                {"name": "Lions", "outcome_id": "o1", "best_price": -108, "best_prob": 0.52, "touch_qty": 100.0},
                {"name": "Bears", "outcome_id": "o2", "best_price": -104, "best_prob": 0.51, "touch_qty": 80.0},
            ],
        },
        # 2a. Spread alt rung (away from 0.5)
        {
            "tournament": "NFL",
            "tournament_id": 31,
            "event_id": "ev-nfl-1",
            "event": "Lions @ Bears",
            "event_status": "not_started",
            "scheduled_utc": scheduled_utc,
            "sample_ts_utc": sample_utc,
            "market_id": "mkt-sp",
            "market_name": "Spread",
            "category": "Game Lines",
            "type": "spread",
            "line": -10.5,
            "outcomes": [
                {"name": "Lions -10.5", "outcome_id": "o3", "best_price": 220, "best_prob": 0.31, "touch_qty": 60.0},
                {"name": "Bears +10.5", "outcome_id": "o4", "best_price": -260, "best_prob": 0.72, "touch_qty": 60.0},
            ],
        },
        # 2b. Spread main rung (closest to 0.5)
        {
            "tournament": "NFL",
            "tournament_id": 31,
            "event_id": "ev-nfl-1",
            "event": "Lions @ Bears",
            "event_status": "not_started",
            "scheduled_utc": scheduled_utc,
            "sample_ts_utc": sample_utc,
            "market_id": "mkt-sp",
            "market_name": "Spread",
            "category": "Game Lines",
            "type": "spread",
            "line": -3.5,
            "outcomes": [
                {"name": "Lions -3.5", "outcome_id": "o5", "best_price": -106, "best_prob": 0.515, "touch_qty": 60.0},
                {"name": "Bears +3.5", "outcome_id": "o6", "best_price": -104, "best_prob": 0.510, "touch_qty": 60.0},
            ],
        },
        # 3. First Half category (filtered out)
        {
            "tournament": "NFL",
            "tournament_id": 31,
            "event_id": "ev-nfl-1",
            "event": "Lions @ Bears",
            "event_status": "not_started",
            "scheduled_utc": scheduled_utc,
            "sample_ts_utc": sample_utc,
            "market_id": "mkt-1h",
            "market_name": "1H Moneyline",
            "category": "First Half",
            "type": "moneyline",
            "line": None,
            "outcomes": [
                {"name": "Lions", "outcome_id": "o7", "best_price": -105, "best_prob": 0.51, "touch_qty": 60.0},
                {"name": "Bears", "outcome_id": "o8", "best_price": -105, "best_prob": 0.51, "touch_qty": 60.0},
            ],
        },
    ]

    probe_file = probe_dir / "sample.jsonl"
    probe_file.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")

    views, stats = views_from_probe_rows(rows)
    assert stats["filtered_category"] == 1
    assert stats["non_main_rungs"] == 1
    assert stats["kept_books"] == 2
    assert len(views) == 2

    out_log = tmp_path / "dryrun_decisions.jsonl"
    summary = run_dry_run(str(probe_dir), balance=200.0, out_path=str(out_log), cfg=ProphetXQuoterConfig())
    assert summary["views"] == 2
    assert summary["quoted_markets"] >= 2
    assert summary["quoted_sides"] == 4
    assert summary["committed_usd"] > 0.0
    assert summary["balance_assumption"] == 200.0
    assert out_log.is_file()


def test_live_preconditions_and_cli_refusal(monkeypatch, capsys, tmp_path: Path):
    assert check_live_preconditions({}, None) == ENABLE_ENV

    fairs = tmp_path / "fairs.json"
    fairs.write_text("{}", encoding="utf-8")

    env1 = {ENABLE_ENV: "1"}
    assert check_live_preconditions(env1, None) == ORDERS_ARMED_ENV

    env2 = {ENABLE_ENV: "1", ORDERS_ARMED_ENV: "1"}
    assert check_live_preconditions(env2, None) == "PROPHETX_ACCESS_KEY/PROPHETX_SECRET_KEY"

    env3 = {**env2, "PROPHETX_ACCESS_KEY": "ak", "PROPHETX_SECRET_KEY": "sk"}
    assert check_live_preconditions(env3, None) == "--fairs-file"

    assert check_live_preconditions(env3, str(fairs), exists_fn=lambda _k: False) == "gcs_enable_flag"
    assert (
        check_live_preconditions(env3, str(fairs), exists_fn=lambda k: k.endswith("/STOP") or k.endswith("/ENABLE"))
        == "gcs_stop_flag"
    )

    monkeypatch.setattr(os, "environ", {})
    rc = cli_main(["live"])
    captured = capsys.readouterr()
    assert rc == 2
    assert "missing precondition:" in captured.err


def test_quoter_does_not_stack_duplicate_quotes_on_open_market(tmp_path: Path):
    flag_dir = tmp_path / "flags"
    flag_dir.mkdir()
    (flag_dir / "ENABLE").write_text("1", encoding="utf-8")
    fs = FileFlagSource(flag_dir)
    dlog = DecisionLog(path=tmp_path / "decisions.jsonl")
    client = DryRunClient(balance=200.0)
    view = _make_view(market_id="mkt-dup")
    quoter = ProphetXQuoter(
        client, BookMidFairProvider(), fs, dlog, clock=lambda: NOW, env={ENABLE_ENV: "1"}
    )
    quoter.start()
    first = quoter.quote_cycle([view])
    assert first[0].outcome == "QUOTED"
    assert len(client.attempts) == 2
    # Second cycle on the same market: resting quotes still open -> no stacking.
    second = quoter.quote_cycle([view])
    assert second[0].outcome == "SKIPPED"
    assert second[0].reason == "ALREADY_OPEN"
    assert len(client.attempts) == 2
    assert quoter.exposure.committed() == pytest.approx(10.0)


def test_quoter_ttl_expiry_cancels_stale_quotes(tmp_path: Path):
    flag_dir = tmp_path / "flags"
    flag_dir.mkdir()
    (flag_dir / "ENABLE").write_text("1", encoding="utf-8")
    fs = FileFlagSource(flag_dir)
    log_path = tmp_path / "decisions.jsonl"
    dlog = DecisionLog(path=log_path)
    client = DryRunClient(balance=200.0)
    view = _make_view(market_id="mkt-ttl")
    clock = {"t": NOW}
    quoter = ProphetXQuoter(
        client,
        BookMidFairProvider(),
        fs,
        dlog,
        clock=lambda: clock["t"],
        env={ENABLE_ENV: "1"},
    )
    quoter.start()
    assert quoter.quote_cycle([view])[0].outcome == "QUOTED"
    assert len(quoter.exposure.open_quotes) == 2
    # Advance past the 60-minute TTL; the next cycle cancels the stale pair
    # (ORDER_CLOSED / ttl_expired) and is then free to re-quote the market.
    clock["t"] = NOW + 3601.0
    fresh_view = _make_view(market_id="mkt-ttl", sample_ts=NOW + 3601.0)
    evals = quoter.quote_cycle([fresh_view])
    assert len(client.cancels) == 2
    assert evals[0].outcome == "QUOTED"
    records = [json.loads(line) for line in log_path.read_text().splitlines()]
    assert any(r.get("reason") == "ttl_expired" for r in records)


def test_deterministic_external_ids(tmp_path: Path):
    flag_dir = tmp_path / "flags"
    flag_dir.mkdir()
    (flag_dir / "ENABLE").write_text("1", encoding="utf-8")
    fs = FileFlagSource(flag_dir)
    view = _make_view(market_id="mkt-det")

    c1 = DryRunClient(balance=200.0)
    q1 = ProphetXQuoter(
        c1, BookMidFairProvider(), fs, DecisionLog(path=tmp_path / "d1.jsonl"), clock=lambda: NOW, env={ENABLE_ENV: "1"}
    )
    q1.start()
    q1.quote_cycle([view])

    c2 = DryRunClient(balance=200.0)
    q2 = ProphetXQuoter(
        c2, BookMidFairProvider(), fs, DecisionLog(path=tmp_path / "d2.jsonl"), clock=lambda: NOW, env={ENABLE_ENV: "1"}
    )
    q2.start()
    q2.quote_cycle([view])

    ids1 = [a["external_id"] for a in c1.attempts]
    ids2 = [a["external_id"] for a in c2.attempts]
    assert len(ids1) == 2
    assert ids1 == ids2

    c3 = DryRunClient(balance=200.0)
    q3 = ProphetXQuoter(
        c3, BookMidFairProvider(), fs, DecisionLog(path=tmp_path / "d3.jsonl"), clock=lambda: NOW, env={ENABLE_ENV: "1"}
    )
    q3.start()
    q3.quote_cycle([_make_view(market_id="mkt-det", p0=0.60, p1=0.45)])
    ids3 = [a["external_id"] for a in c3.attempts]
    assert ids3 != ids1


def test_quoter_start_hydration(tmp_path: Path):
    flag_dir = tmp_path / "flags"
    flag_dir.mkdir()
    (flag_dir / "ENABLE").write_text("1", encoding="utf-8")
    fs = FileFlagSource(flag_dir)

    # (1) Valid open_state_provider hydrates open_orders and filled_unsettled
    log1 = tmp_path / "d1.jsonl"
    q1 = ProphetXQuoter(
        DryRunClient(balance=200.0),
        BookMidFairProvider(),
        fs,
        DecisionLog(path=log1),
        clock=lambda: NOW,
        env={ENABLE_ENV: "1"},
        open_state_provider=lambda: {
            "open_orders": [
                {"external_id": "ext-open", "market_id": "mkt-1", "outcome_index": 0, "stake_usd": 5.0, "ts": NOW}
            ],
            "filled_unsettled": [
                {"external_id": "ext-filled", "market_id": "mkt-1", "outcome_index": 1, "stake_usd": 5.0}
            ],
        },
    )
    q1.start()
    assert q1.exposure.committed() == pytest.approx(10.0)
    assert q1.exposure.net_inventory("mkt-1") == pytest.approx(-5.0)
    recs1 = [json.loads(line) for line in log1.read_text().splitlines()]
    start1 = [r for r in recs1 if r["event"] == "SESSION_START"][0]
    assert start1["hydration"] == {"mode": "provider", "open_orders": 1, "filled_unsettled": 1}

    # (2) Failing provider raises RuntimeError and logs HYDRATION_FAILED
    log2 = tmp_path / "d2.jsonl"

    def _boom():
        raise RuntimeError("venue unreachable")

    q2 = ProphetXQuoter(
        DryRunClient(balance=200.0),
        BookMidFairProvider(),
        fs,
        DecisionLog(path=log2),
        clock=lambda: NOW,
        env={ENABLE_ENV: "1"},
        open_state_provider=_boom,
    )
    with pytest.raises(RuntimeError):
        q2.start()
    recs2 = [json.loads(line) for line in log2.read_text().splitlines()]
    assert any(r["event"] == "HYDRATION_FAILED" for r in recs2)

    # (3) No provider logs mode == "not_configured"
    log3 = tmp_path / "d3.jsonl"
    q3 = ProphetXQuoter(
        DryRunClient(balance=200.0),
        BookMidFairProvider(),
        fs,
        DecisionLog(path=log3),
        clock=lambda: NOW,
        env={ENABLE_ENV: "1"},
    )
    q3.start()
    recs3 = [json.loads(line) for line in log3.read_text().splitlines()]
    start3 = [r for r in recs3 if r["event"] == "SESSION_START"][0]
    assert start3["hydration"]["mode"] == "not_configured"


def test_quoter_records_decision_tick(tmp_path: Path):
    flag_dir = tmp_path / "flags"
    flag_dir.mkdir()
    (flag_dir / "ENABLE").write_text("1", encoding="utf-8")
    fs = FileFlagSource(flag_dir)
    log_path = tmp_path / "decisions.jsonl"

    class _TickProvider:
        def fair_prob0(self, _view: BookView) -> float:
            return 0.55

        def fair_observation(self, view: BookView, now: float) -> FairObservation:
            return FairObservation(
                fair_prob0=0.55,
                eval_ts=now,
                snapshot_ts=now - 10.0,
                latest_book_tick_ts=now - 5.0,
                books=(
                    BookTick(book="fd", prob=0.55, tick_ts=now - 5.0, tier=1, weight=1.0),
                    BookTick(book="pin", prob=0.55, tick_ts=now - 30.0, tier=1, weight=1.0),
                    BookTick(book="mgm", prob=0.55, tick_ts=now - 60.0, tier=2, weight=0.5),
                ),
                n_fresh_books=3,
                dispersion_c=1.0,
                stream_last_ts=now,
                bank_last_write_ts=now,
                mins_to_start=view.mins_to_start,
                started=False,
                direct_stream=True,
            )

    quoter = ProphetXQuoter(
        DryRunClient(balance=200.0),
        _TickProvider(),
        fs,
        DecisionLog(path=log_path),
        clock=lambda: NOW,
        env={ENABLE_ENV: "1"},
    )
    quoter.start()
    evals = quoter.quote_cycle([_make_view(mins_to_start=90.0)])
    assert evals[0].outcome == "QUOTED"

    records = [json.loads(line) for line in log_path.read_text().splitlines()]
    ticks = [r for r in records if r["event"] == "DECISION_TICK"]
    assert len(ticks) == 1
    tick = ticks[0]
    assert tick["leader_book"] == "fd"
    assert tick["leader_age_s"] == pytest.approx(5.0)
    assert {b["age_s"] for b in tick["books"]} == {5.0, 30.0, 60.0}


def test_quoter_ttl_cancel_ack_latency(tmp_path: Path):
    flag_dir = tmp_path / "flags"
    flag_dir.mkdir()
    (flag_dir / "ENABLE").write_text("1", encoding="utf-8")
    fs = FileFlagSource(flag_dir)
    log_path = tmp_path / "decisions.jsonl"
    clock = [NOW]
    quoter = ProphetXQuoter(
        DryRunClient(balance=200.0),
        BookMidFairProvider(),
        fs,
        DecisionLog(path=log_path),
        clock=lambda: clock[0],
        env={ENABLE_ENV: "1"},
    )
    quoter.start()
    view0 = _make_view(market_id="mkt-ack", sample_ts=clock[0])
    assert quoter.quote_cycle([view0])[0].outcome == "QUOTED"

    clock[0] = NOW + 3601.0
    view1 = _make_view(market_id="mkt-ack", sample_ts=clock[0])
    quoter.quote_cycle([view1])

    records = [json.loads(line) for line in log_path.read_text().splitlines()]
    ttl_closed = [r for r in records if r["event"] == "ORDER_CLOSED" and r["reason"] == "ttl_expired"]
    assert len(ttl_closed) == 2
    assert all("cancel_ack_latency_s" in r and r["cancel_ack_latency_s"] >= 0.0 for r in ttl_closed)


def test_paper_clock_config_values():
    c60 = paper_clock_config(60.0)
    assert c60.window_open_min == 60.0
    assert c60.window_close_min == 15.0
    assert c60.freshness.protect_window_min == 60.0
    assert c60.freshness.pregame_snapshot_max_age_sec == 120.0
    assert paper_clock_config(120.0).freshness.pregame_snapshot_max_age_sec == 180.0
    assert paper_clock_config(900.0).freshness.pregame_snapshot_max_age_sec == 180.0
    assert ProphetXQuoterConfig().freshness.protect_window_min is None


def test_quoter_protection_pull_in_window(tmp_path: Path):
    flag_dir = tmp_path / "flags"
    flag_dir.mkdir()
    (flag_dir / "ENABLE").write_text("1", encoding="utf-8")
    fs = FileFlagSource(flag_dir)
    log_path = tmp_path / "decisions.jsonl"
    clock = [NOW]

    class _JumpingProvider:
        def __init__(self) -> None:
            self.fair = 0.55
            self.eval_ts = NOW

        def fair_prob0(self, _view: BookView) -> float:
            return self.fair

        def fair_observation(self, _view: BookView, _now: float) -> FairObservation:
            t = self.eval_ts
            return FairObservation(
                fair_prob0=self.fair,
                eval_ts=t,
                snapshot_ts=t - 10.0,
                latest_book_tick_ts=t - 5.0,
                books=(
                    BookTick(book="fd", prob=0.55, tick_ts=NOW - 5.0, tier=1, weight=1.0),
                    BookTick(book="pin", prob=0.55, tick_ts=NOW - 30.0, tier=1, weight=1.0),
                    BookTick(book="mgm", prob=0.55, tick_ts=NOW - 60.0, tier=2, weight=0.5),
                ),
                n_fresh_books=3,
                dispersion_c=1.0,
                stream_last_ts=t,
                bank_last_write_ts=t,
                mins_to_start=45.0,
                started=False,
                direct_stream=True,
            )

    provider = _JumpingProvider()
    quoter = ProphetXQuoter(
        DryRunClient(balance=200.0),
        provider,
        fs,
        DecisionLog(path=log_path),
        cfg=paper_clock_config(60.0),
        clock=lambda: clock[0],
        env={ENABLE_ENV: "1"},
    )
    quoter.start()
    e1 = quoter.quote_cycle([_make_view(market_id="mkt-prot", mins_to_start=45.0, sample_ts=NOW)])
    assert e1[0].outcome == "QUOTED"

    clock[0] = NOW + 30.0
    provider.fair = 0.57
    provider.eval_ts = NOW + 30.0
    e2 = quoter.quote_cycle([_make_view(market_id="mkt-prot", mins_to_start=45.0, sample_ts=NOW + 30.0)])
    assert e2[0].outcome == "SKIPPED"
    assert e2[0].reason == "FAIR_JUMP_PROTECTION"

    records = [json.loads(line) for line in log_path.read_text().splitlines()]
    pulls = [r for r in records if r["event"] == "RESTING_PULL"]
    assert len(pulls) == 2
    assert all(r["reason"] == "FAIR_JUMP_PROTECTION" for r in pulls)
    assert all(r["trigger"]["delta_fair_c"] == pytest.approx(2.0) for r in pulls)
    assert all("cancel_ack_latency_s" in r for r in pulls)
