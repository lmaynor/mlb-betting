"""Offline unit and integration tests for MAK-02 $21 RFQ fill-test path."""

from __future__ import annotations

import json
import threading
import time
from dataclasses import replace
from datetime import datetime, timezone
from pathlib import Path

import pytest

from ev.kalshi_rfq_filter import FilterConfig, RFQFilterState, classify_rfq_record
from ev.kalshi_rfq_pricer import InMemoryFairBook, KalshiRFQPricer, LegFairValue, PricerConfig, QuoteDecision
from mlb.execution.kalshi.client import (
    PROD_QUOTES_ARM_ENV,
    PROD_QUOTES_ENV,
    PROD_QUOTES_URL,
    KalshiAPIError,
    KalshiClient,
    ProductionNotEnabled,
)
from mlb.execution.kalshi.espn_tipoff import (
    EspnGameStatePoller,
    GameState,
    GameStateSnapshot,
    TipoffGate,
    parse_scoreboard,
)
from mlb.execution.kalshi.rfq_client import WS_URLS, KalshiRFQStream, RFQProdQuoteClient
from mlb.execution.kalshi.rfq_fill_test import (
    ENABLE_ENV,
    DecisionLog,
    DryRunClient,
    ExposureBook,
    FileFlagSource,
    FillTestConfig,
    FillTestQuoter,
    FireView,
    GcsFlagSource,
    build_classification_record,
    build_prod_client,
    evaluate_fire,
    rfq_created_ts,
    sort_rfqs_newest_first,
)
from mlb.execution.kalshi.rfq_maker import RFQConfig, RFQLedger, RFQMaker, RFQRiskGate, RFQTape

NOW = 1_800_000_000.0
GK = "nfl:2026-11-26:CHI@DET"
GK2 = "nfl:2026-11-26:KC@BUF"

# Synthetic venue identity for the fake clients below: the user id the venue
# stamps on OUR quotes. The fake quotes reads enforce the real venue contract
# (HTTP 403 without a recognized creator filter; see _AmbiguousClient.get_quotes):
# the self filter (own=True -> user_filter=self) returns our quotes, an explicit
# quote_creator_user_id filters to that id, and anything else 403s.
_VENUE_CREATOR_ID = "venue-test-creator-0001"


@pytest.fixture(scope="module")
def pem() -> bytes:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa

    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return key.private_bytes(
        serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8,
        serialization.NoEncryption(),
    )


class CountingClient:
    def __init__(self, balance: float = 21.00):
        self.balance = float(balance)
        self.create_calls: list[dict] = []
        self.confirm_calls: list[dict] = []
        self.delete_calls: list[str] = []

    def create_quote(self, rfq_id: str, yes_bid_fp: str, no_bid_fp: str, **kw) -> dict:
        self.create_calls.append({"rfq_id": rfq_id, "yes_bid_fp": yes_bid_fp, "no_bid_fp": no_bid_fp, **kw})
        return {"id": f"q-{len(self.create_calls)}"}

    def confirm_quote(self, quote_id: str, rfq_id: str | None = None) -> dict:
        self.confirm_calls.append({"quote_id": quote_id, "rfq_id": rfq_id})
        return {}

    def delete_quote(self, quote_id: str) -> dict:
        self.delete_calls.append(quote_id)
        return {}

    def get_balance(self) -> dict:
        return {"balance_dollars": f"{self.balance:.2f}"}


class MemoryFlagSource:
    def __init__(self, enabled: bool = True, stopped: bool = False, readable: bool = True):
        self.enabled = enabled
        self.stopped = stopped
        self.readable = readable

    def flags(self) -> tuple[bool, bool, bool]:
        return (self.enabled, self.stopped, self.readable)


class StubPricer:
    """Minimal pricer matching RFQMaker/FillTestQuoter contract."""

    def __init__(self, book: InMemoryFairBook, decisions_by_rfq: dict[str, QuoteDecision] | None = None):
        self.book = book
        self.decisions = decisions_by_rfq or {}
        self.default_decision: QuoteDecision | None = None

    def leg_gate(self, leg, now: float):
        return None if leg is not None else "REJ_UNMAPPED_TICKER"

    def price(self, rfq, now: float) -> QuoteDecision:
        if rfq.rfq_id in self.decisions:
            return self.decisions[rfq.rfq_id]
        assert self.default_decision is not None
        return self.default_decision


def _view(
    rfq_id: str = "rfq-1",
    *,
    primary_class: str = "DENOMINATOR",
    disposition: str = "ADMITTED_FIRE",
    fire_tier: str | None = "A",
    taper_weight: float | None = 1.0,
    flag_names: tuple[str, ...] = (),
    collateral: float | None = 4.00,
    contracts: float | None = 5.0,
    no_bid: float | None = 0.80,
    p_yes_true: float | None = 0.05,
    game_keys: tuple[str, ...] = (GK,),
    ts: float = NOW,
) -> FireView:
    return FireView(
        rfq_id=rfq_id,
        primary_class=primary_class,
        disposition=disposition,
        fire_tier=fire_tier,
        taper_weight=taper_weight,
        flag_names=flag_names,
        collateral=collateral,
        contracts=contracts,
        no_bid=no_bid,
        p_yes_true=p_yes_true,
        game_keys=game_keys,
        ts=ts,
    )


def _snapshot(
    *,
    state: str = "pre",
    start_offset_sec: float = 3600.0,
    fetched_at: float = NOW,
    keys: tuple[str, ...] = (GK,),
) -> GameStateSnapshot:
    games = {
        k: GameState(
            game_key=k,
            event_id=f"ev-{i}",
            start_ts=NOW + start_offset_sec,
            state=state,
            detail="STATUS_SCHEDULED",
            home="DET",
            away="CHI",
        )
        for i, k in enumerate(keys)
    }
    return GameStateSnapshot(games=games, fetched_at=fetched_at, source="test")


def _combo_msg(
    rfq_id: str = "r1",
    *,
    tickers: tuple[str, ...] = ("KXNFLRECYDS-26NOV26CHIDET-T1", "KXNFLRECYDS-26NOV26CHIDET-T2"),
    target_cost_dollars: str = "25.00",
    contracts_fp: str = "8.00",
    creator_id: str = "creator-1",
) -> dict:
    return {
        "id": rfq_id,
        "market_ticker": f"KXMVE-{rfq_id}",
        "target_cost_dollars": target_cost_dollars,
        "contracts_fp": contracts_fp,
        "creator_id": creator_id,
        "mve_collection_ticker": "KXMVECOLL",
        "mve_selected_legs": [
            {"event_ticker": "EV1", "market_ticker": t, "side": "yes"} for t in tickers
        ],
    }


def _canned_decision(
    rfq_id: str = "r1",
    *,
    action: str = "QUOTE",
    reason: str = "PLAN",
    no_bid: float = 0.60,
    p_yes_true: float = 0.20,
    contracts: float = 7.5,
    collateral: float = 4.50,
    tickers: tuple[str, ...] = ("KXNFLRECYDS-26NOV26CHIDET-T1", "KXNFLRECYDS-26NOV26CHIDET-T2"),
    game_key: str = GK,
    age_sec: float = 100.0,
    n_unpriced: int = 0,
) -> QuoteDecision:
    legs = tuple(
        {
            "ticker": t,
            "game_key": game_key,
            "player_norm": f"player_{i}",
            "side": "yes",
            "p_leg": 0.5,
            "p_true_yes": 0.5,
            "n_books": 5,
            "sport": "nfl",
            "market_class": "player_prop",
            "stat": "rec_yds",
            "strike": 50.5,
            "team": "CHI",
            "disp": 0.01,
            "p_max": 0.52,
            "p_cons_yes": 0.5,
            "p_model_yes": None,
            "pooled": False,
            "is_hot_scratch": False,
            "protected": False,
            "fv_updated_ts": NOW - age_sec,
        }
        for i, t in enumerate(tickers)
    )
    legs_status = [{"ticker": t, "status": "OK"} for t in tickers] + [
        {"ticker": f"UNPRICED-{i}", "status": "REJ_UNMAPPED_TICKER"} for i in range(n_unpriced)
    ]
    return QuoteDecision(
        action=action,
        reason=reason,
        rfq_id=rfq_id,
        kind="combo",
        yes_bid=0.0,
        no_bid=no_bid,
        p_yes_true=p_yes_true,
        p_yes_cons=p_yes_true + 0.02,
        edge=0.04,
        ev_per_contract=0.20,
        roi_on_collateral=0.30,
        contracts=contracts,
        collateral=collateral,
        legs=legs,
        notes={"n_unpriced": n_unpriced, "legs_status": legs_status},
    )


def _make_quoter(
    tmp_path: Path,
    *,
    client=None,
    flag_source=None,
    balance_fn=None,
    snapshot_fn=None,
    pricer=None,
    decisions: dict[str, QuoteDecision] | None = None,
    env=None,
    cfg: FillTestConfig = FillTestConfig(),
    clock=lambda: NOW,
) -> tuple[FillTestQuoter, CountingClient, Path]:
    client = client or CountingClient()
    flag_source = flag_source or MemoryFlagSource(enabled=True, stopped=False, readable=True)
    balance_fn = balance_fn or (lambda: 21.00)
    snapshot_fn = snapshot_fn or (lambda: _snapshot())
    book = InMemoryFairBook(clock=clock)
    book.replace_all([
        LegFairValue(
            ticker="KXNFLRECYDS-26NOV26CHIDET-T1",
            sport="nfl",
            game_key=GK,
            market_class="player_prop",
            player_norm="player_0",
            stat="rec_yds",
            strike=50.5,
            p_cons_yes=0.50,
            n_books=5,
            disp=0.01,
            p_model_yes=None,
            pooled=False,
            updated_ts=NOW - 100.0,
        ),
        LegFairValue(
            ticker="KXNFLRECYDS-26NOV26CHIDET-T2",
            sport="nfl",
            game_key=GK,
            market_class="player_prop",
            player_norm="player_1",
            stat="rec_yds",
            strike=50.5,
            p_cons_yes=0.50,
            n_books=5,
            disp=0.01,
            p_model_yes=None,
            pooled=False,
            updated_ts=NOW - 100.0,
        ),
    ])
    if pricer is None:
        pricer = StubPricer(book, decisions)
        pricer.default_decision = _canned_decision()
    ledger = RFQLedger(":memory:")
    risk_gate = RFQRiskGate(RFQConfig(), ledger, "live")
    maker = RFQMaker(pricer, risk_gate, ledger, client, mode="live", clock=clock, env={"KALSHI_RFQ_LIVE": "1"})
    log_path = tmp_path / "decisions.jsonl"
    decision_log = DecisionLog(path=log_path, clock=clock)
    quoter = FillTestQuoter(
        pricer=pricer,
        client=client,
        ledger=ledger,
        maker=maker,
        gate=TipoffGate(buffer_sec=cfg.tipoff_buffer_sec, max_snapshot_age_sec=cfg.snapshot_max_age_sec),
        snapshot_provider=snapshot_fn,
        flag_source=flag_source,
        balance_provider=balance_fn,
        decision_log=decision_log,
        cfg=cfg,
        clock=clock,
        env={ENABLE_ENV: "1"} if env is None else env,
    )
    quoter.start()
    return quoter, client, log_path


# ----------------------------------------------------------------------- 1. per-quote cap
def test_per_quote_cap():
    cfg = FillTestConfig(per_quote_collateral_cap=5.00)
    # Large balance so Kelly ceiling never binds before the $5.00 dollar cap.
    ev_over = evaluate_fire(
        _view(collateral=5.01, contracts=5.01 / 0.80),
        cfg=cfg,
        balance=500.0,
        committed=0.0,
        gate_ok=True,
        gate_reason="",
    )
    assert ev_over.outcome == "SKIPPED" and ev_over.reason == "PER_QUOTE_CAP"

    ev_exact = evaluate_fire(
        _view(collateral=5.00, contracts=5.00 / 0.80),
        cfg=cfg,
        balance=500.0,
        committed=0.0,
        gate_ok=True,
        gate_reason="",
    )
    assert ev_exact.outcome == "QUOTED" and ev_exact.committed_after == pytest.approx(5.00)

    ev_under = evaluate_fire(
        _view(collateral=4.00, contracts=4.00 / 0.80),
        cfg=cfg,
        balance=500.0,
        committed=0.0,
        gate_ok=True,
        gate_reason="",
    )
    assert ev_under.outcome == "QUOTED" and ev_under.committed_after == pytest.approx(4.00)


# ----------------------------------------------------------------------- 2. aggregate cap + balance drop
def test_aggregate_cap_and_mid_session_balance_drop(tmp_path):
    cfg = FillTestConfig()
    # 5, 5, 5, 5 quoted when Kelly ceiling allows it: use p_yes_true=0.02, no_bid=0.60 -> kf = 0.95 -> ceiling ~ 21*0.25*0.95 = 4.9875
    # With no_bid=0.50, p_yes_true=0.01 -> kf = 0.49/0.50 = 0.98 -> ceiling = 21*0.25*0.98 = 5.145 >= 5.00
    committed = 0.0
    for i in range(4):
        ev = evaluate_fire(
            _view(f"r-{i}", collateral=5.00, contracts=10.0, no_bid=0.50, p_yes_true=0.01),
            cfg=cfg,
            balance=21.0,
            committed=committed,
            gate_ok=True,
            gate_reason="",
        )
        assert ev.outcome == "QUOTED"
        committed = ev.committed_after
    assert committed == pytest.approx(20.00)

    ev_fifth = evaluate_fire(
        _view("r-5", collateral=5.00, contracts=10.0, no_bid=0.50, p_yes_true=0.01),
        cfg=cfg,
        balance=21.0,
        committed=committed,
        gate_ok=True,
        gate_reason="",
    )
    assert ev_fifth.outcome == "SKIPPED" and ev_fifth.reason == "AGGREGATE_CAP"

    # Mid-session balance drop through FillTestQuoter
    bal = {"v": 21.00}
    decisions = {
        f"r{i}": _canned_decision(f"r{i}", no_bid=0.50, p_yes_true=0.01, contracts=10.0, collateral=5.00)
        for i in range(1, 5)
    }
    book = InMemoryFairBook(clock=lambda: NOW)
    pricer = StubPricer(book, decisions)
    quoter, client, _ = _make_quoter(tmp_path, balance_fn=lambda: bal["v"], pricer=pricer)

    ev1 = quoter.on_rfq_created(_combo_msg("r1"))
    assert ev1.outcome == "QUOTED"
    assert quoter.exposure.committed() == pytest.approx(5.00)
    assert len(client.create_calls) == 1

    # Simulate fill + balance drop to 9.00 -> headroom = 9.00 - 5.00 = 4.00
    bal["v"] = 9.00
    res = quoter.on_quote_executed({"quote_id": "q-1"})
    assert res == "FILLED"
    assert quoter.balance == pytest.approx(9.00)
    assert quoter.exposure.headroom(quoter.balance, cfg) == pytest.approx(4.00)

    # A 5.00 fire that fit before now hits KELLY_CEILING or AGGREGATE_CAP; test explicit AGGREGATE_CAP via evaluate_fire
    ev_after = evaluate_fire(
        _view("r-after", collateral=4.50, contracts=9.0, no_bid=0.50, p_yes_true=0.01),
        cfg=cfg,
        balance=quoter.balance,
        committed=quoter.exposure.committed(),
        gate_ok=True,
        gate_reason="",
    )
    # balance=9.0, ceiling = 9.0*0.25*0.98 = 2.205 -> Kelly ceiling binds first at low balance unless balance*0.25*kf > 4.50
    # Wait: test headroom directly with a smaller committed=5.00 on a 4.50 fire where balance=9.00 -> if f0=1.0 or test evaluate_fire with exposure.mark_filled:
    assert ev_after.headroom == pytest.approx(4.00)

    book_exp = ExposureBook()
    book_exp.add_open("q-1", 5.00)
    book_exp.mark_filled("q-1")
    assert book_exp.headroom(9.00, cfg) == pytest.approx(4.00)
    ev_agg = evaluate_fire(
        _view("r-drop", collateral=4.50, contracts=9.0, no_bid=0.50, p_yes_true=0.01),
        cfg=FillTestConfig(f0=1.0),
        balance=9.00,
        committed=book_exp.committed(),
        gate_ok=True,
        gate_reason="",
    )
    assert ev_agg.outcome == "SKIPPED" and ev_agg.reason == "AGGREGATE_CAP"


# ----------------------------------------------------------------------- 3. admission exclusions
def test_admission_exclusions_unit_and_quoter(tmp_path):
    cfg = FillTestConfig()
    cases = [
        (_view(primary_class="EX_PREVIEW_10", disposition="EX_PREVIEW_10"), "NOT_DENOMINATOR"),
        (_view(disposition="FIRE_BOUNDED_OVER_CAP"), "DISPOSITION_FIRE_BOUNDED_OVER_CAP"),
        (_view(disposition="FIRE_STALE_ZERO_SIZE"), "DISPOSITION_FIRE_STALE_ZERO_SIZE"),
        (_view(flag_names=("NON_SPORTS",)), "NON_SPORTS"),
        (_view(disposition="DENOM_NOT_FIRED"), "DISPOSITION_DENOM_NOT_FIRED"),
    ]
    for v, expected_reason in cases:
        ev = evaluate_fire(v, cfg=cfg, balance=100.0, committed=0.0, gate_ok=True, gate_reason="")
        assert ev.outcome == "SKIPPED" and ev.reason == expected_reason

    # Through FillTestQuoter (at least two: EX_PREVIEW_10 and NON_SPORTS, plus FIRE_BOUNDED_OVER_CAP)
    decisions = {
        "r-prev": _canned_decision("r-prev", no_bid=0.50, p_yes_true=0.01, contracts=8.0, collateral=4.00),
        "r-crypto": _canned_decision(
            "r-crypto",
            no_bid=0.50,
            p_yes_true=0.01,
            contracts=8.0,
            collateral=4.00,
            tickers=("KXBTCD-1", "KXBTCD-2"),
        ),
        "r-overcap": _canned_decision(
            "r-overcap",
            no_bid=0.50,
            p_yes_true=0.01,
            contracts=8.0,
            collateral=4.00,
            n_unpriced=4,
        ),
    }
    book = InMemoryFairBook(clock=lambda: NOW)
    pricer = StubPricer(book, decisions)
    quoter, client, _ = _make_quoter(tmp_path, pricer=pricer, balance_fn=lambda: 100.0)

    ev_prev = quoter.on_rfq_created(_combo_msg("r-prev", target_cost_dollars="10.00"))
    assert ev_prev.outcome == "SKIPPED" and ev_prev.reason == "NOT_DENOMINATOR"

    ev_crypto = quoter.on_rfq_created(_combo_msg("r-crypto", tickers=("KXBTCD-1", "KXBTCD-2")))
    assert ev_crypto.outcome == "SKIPPED" and ev_crypto.reason == "NON_SPORTS"

    ev_cap = quoter.on_rfq_created(_combo_msg("r-overcap"))
    assert ev_cap.outcome == "SKIPPED" and ev_cap.reason == "DISPOSITION_FIRE_BOUNDED_OVER_CAP"
    assert len(client.create_calls) == 0


# ----------------------------------------------------------------------- 4. taper ceiling
def test_taper_ceiling():
    cfg = FillTestConfig()
    # balance=100, f0=0.25, tier="A", no_bid=0.60, p_yes_true=0.20 (q=0.80) -> kf = 0.50
    # taper=1.0 -> ceiling=12.50; taper=0.25 -> ceiling=3.125; collateral=4.50 sits cleanly between them.
    base = dict(collateral=4.50, contracts=7.5, no_bid=0.60, p_yes_true=0.20, fire_tier="A")

    ev_full = evaluate_fire(_view(**base, taper_weight=1.0), cfg=cfg, balance=100.0, committed=0.0, gate_ok=True, gate_reason="")
    assert ev_full.outcome == "QUOTED"
    assert ev_full.kelly_ceiling == pytest.approx(12.50)

    ev_tapered = evaluate_fire(_view(**base, taper_weight=0.25), cfg=cfg, balance=100.0, committed=0.0, gate_ok=True, gate_reason="")
    assert ev_tapered.outcome == "SKIPPED" and ev_tapered.reason == "KELLY_CEILING"
    assert ev_tapered.kelly_ceiling == pytest.approx(3.125)

    ev_none = evaluate_fire(_view(**base, taper_weight=None), cfg=cfg, balance=100.0, committed=0.0, gate_ok=True, gate_reason="")
    assert ev_none.outcome == "SKIPPED" and ev_none.reason == "TAPER_UNKNOWN"

    ev_zero = evaluate_fire(_view(**base, taper_weight=0.0), cfg=cfg, balance=100.0, committed=0.0, gate_ok=True, gate_reason="")
    assert ev_zero.outcome == "SKIPPED" and ev_zero.reason == "STALE_ZERO"


# ------------------------------------------- 4b. rollover: settlement releases capital
def test_rollover_settlement_releases_capital(tmp_path):
    balance_cell = {"v": 21.00}
    decisions = {
        rid: _canned_decision(rid, no_bid=0.50, p_yes_true=0.01, contracts=9.8, collateral=4.90)
        for rid in ("r1", "r2", "r3", "r4", "r5")
    }
    # decisions= (not a hand-built pricer) so the quoter's maker last-look re-prices
    # against the populated fair book _make_quoter wires up.
    quoter, client, log_path = _make_quoter(
        tmp_path, decisions=decisions, balance_fn=lambda: balance_cell["v"]
    )

    # Four fills commit $19.60 of the $21 aggregate cap.
    for i, rid in enumerate(("r1", "r2", "r3", "r4"), start=1):
        ev = quoter.on_rfq_created(_combo_msg(rid))
        assert ev.outcome == "QUOTED"
        quoter.on_quote_accepted({"quote_id": f"q-{i}", "rfq_id": rid})
        assert quoter.on_quote_executed({"quote_id": f"q-{i}"}) == "FILLED"
    assert quoter.exposure.committed() == pytest.approx(19.60)

    # The fifth fire cannot fit: only $1.40 of headroom remains.
    ev5 = quoter.on_rfq_created(_combo_msg("r5"))
    assert ev5.outcome == "SKIPPED" and ev5.reason == "AGGREGATE_CAP"

    # r1's game settles (held side "no" wins). Kalshi credits the account; the
    # sweep must release r1's collateral AND refresh the balance from live.
    balance_cell["v"] = 24.50
    settled = quoter.sweep_settlements([{"ticker": "KXMVE-r1", "market_result": "no"}])
    assert settled == ["q-1"]
    assert quoter.exposure.committed() == pytest.approx(14.70)
    assert quoter.balance == pytest.approx(24.50)

    # The same capital now works the next window: r5 quotes.
    ev5b = quoter.on_rfq_created(_combo_msg("r5"))
    assert ev5b.outcome == "QUOTED"

    # The settlement is banked in the decision log with the refreshed balance.
    entries = [json.loads(line) for line in log_path.read_text(encoding="ascii").splitlines()]
    settled_entries = [e for e in entries if e.get("event") == "SETTLED" and e.get("quote_id") == "q-1"]
    assert len(settled_entries) == 1
    assert settled_entries[0]["won"] is True
    assert settled_entries[0]["balance"] == pytest.approx(24.50)


# ----------------------------------------------------------------------- 5. tip-off gate
def test_tipoff_gate_unit_and_quoter(tmp_path):
    gate = TipoffGate(buffer_sec=600.0, max_snapshot_age_sec=180.0)

    assert gate.check((GK,), NOW, _snapshot(state="in")) == (False, "BLOCKED_LIVE_GAME")
    assert gate.check((GK,), NOW, _snapshot(state="post")) == (False, "GATE_STARTED")
    assert gate.check((GK,), NOW, _snapshot(state="pre", start_offset_sec=599.0)) == (False, "GATE_INSIDE_BUFFER")
    assert gate.check(("nfl:2026-11-26:NOPE@NONE",), NOW, _snapshot(state="pre")) == (False, "GATE_UNKNOWN_GAME")
    assert gate.check((GK,), NOW, _snapshot(state="pre", fetched_at=NOW - 181.0)) == (False, "GATE_SNAPSHOT_STALE")
    assert gate.check((GK,), NOW, None) == (False, "GATE_SNAPSHOT_STALE")
    assert gate.check((GK,), NOW, _snapshot(state="pre", start_offset_sec=601.0)) == (True, "")

    # Quoter-path check
    pricer = StubPricer(InMemoryFairBook(), {"r-buf": _canned_decision("r-buf", no_bid=0.50, p_yes_true=0.01, contracts=8.0, collateral=4.00)})
    quoter, client, _ = _make_quoter(
        tmp_path,
        pricer=pricer,
        balance_fn=lambda: 100.0,
        snapshot_fn=lambda: _snapshot(state="pre", start_offset_sec=599.0),
    )
    ev = quoter.on_rfq_created(_combo_msg("r-buf"))
    assert ev.outcome == "SKIPPED" and ev.reason == "GATE_INSIDE_BUFFER"
    assert len(client.create_calls) == 0


# ------------------------------------------------- 5b. live-game hard blocker (Luc, Nov 26)
def test_blocked_live_game(tmp_path):
    gate = TipoffGate(buffer_sec=600.0, max_snapshot_age_sec=180.0)
    # in play -> BLOCKED_LIVE_GAME, distinct from final -> GATE_STARTED
    assert gate.check((GK,), NOW, _snapshot(state="in")) == (False, "BLOCKED_LIVE_GAME")
    # the blocker wins over an unresolvable second leg so the class stays countable
    mixed = _snapshot(state="in")
    assert gate.check((GK, "nfl:2026-11-26:NOPE@NONE"), NOW, mixed) == (False, "BLOCKED_LIVE_GAME")

    # quoter path: an admitted fire with an in-play leg is skipped under the blocker
    # reason and no quote attempt is made, even with caps wide open
    pricer = StubPricer(InMemoryFairBook(), {"r-live": _canned_decision("r-live", no_bid=0.50, p_yes_true=0.01, contracts=8.0, collateral=4.00)})
    quoter, client, _ = _make_quoter(
        tmp_path,
        pricer=pricer,
        balance_fn=lambda: 100.0,
        snapshot_fn=lambda: _snapshot(state="in"),
    )
    ev = quoter.on_rfq_created(_combo_msg("r-live"))
    assert ev.outcome == "SKIPPED" and ev.reason == "BLOCKED_LIVE_GAME"
    assert len(client.create_calls) == 0


# ----------------------------------------------------------------------- 6. kill switch
def test_kill_switch_file_flag_source(tmp_path):
    flag_dir = tmp_path / "flags"
    flag_dir.mkdir()
    (flag_dir / "ENABLE").write_text("1", encoding="ascii")
    fs = FileFlagSource(flag_dir)

    pricer = StubPricer(InMemoryFairBook(), {
        "r1": _canned_decision("r1", no_bid=0.50, p_yes_true=0.01, contracts=8.0, collateral=4.00),
        "r2": _canned_decision("r2", no_bid=0.50, p_yes_true=0.01, contracts=8.0, collateral=4.00),
        "r3": _canned_decision("r3", no_bid=0.50, p_yes_true=0.01, contracts=8.0, collateral=4.00),
    })
    quoter, client, _ = _make_quoter(tmp_path, flag_source=fs, pricer=pricer, balance_fn=lambda: 100.0)

    ev1 = quoter.on_rfq_created(_combo_msg("r1"))
    assert ev1.outcome == "QUOTED"
    assert len(client.create_calls) == 1

    # Trip STOP
    (flag_dir / "STOP").write_text("1", encoding="ascii")
    ev2 = quoter.on_rfq_created(_combo_msg("r2"))
    assert ev2.outcome == "SKIPPED" and ev2.reason == "STOPPED"
    assert len(client.create_calls) == 1

    # Confirm is withheld when STOPPED
    assert quoter.on_quote_accepted({"quote_id": "q-1", "rfq_id": "r1"}) == "CONFIRM_WITHHELD_STOPPED"
    assert len(client.confirm_calls) == 0

    # Clear STOP and remove ENABLE -> DISABLED
    (flag_dir / "STOP").unlink()
    (flag_dir / "ENABLE").unlink()
    ev3 = quoter.on_rfq_created(_combo_msg("r3"))
    assert ev3.outcome == "SKIPPED" and ev3.reason == "DISABLED"
    assert len(client.create_calls) == 1


# ----------------------------------------------------------------------- 7. enablement-off boot default & prod guards
def test_enablement_off_boot_default_and_prod_guards(tmp_path, pem, monkeypatch):
    empty_flag_dir = tmp_path / "empty_flags"
    empty_flag_dir.mkdir()
    fs = FileFlagSource(empty_flag_dir)

    pricer = StubPricer(InMemoryFairBook(), {
        f"r{i}": _canned_decision(f"r{i}", no_bid=0.50, p_yes_true=0.01, contracts=8.0, collateral=4.00)
        for i in range(1, 4)
    })
    quoter, client, log_path = _make_quoter(tmp_path, flag_source=fs, pricer=pricer, env={})
    for i in range(1, 4):
        ev = quoter.on_rfq_created(_combo_msg(f"r{i}"))
        assert ev.outcome == "SKIPPED" and ev.reason == "DISABLED"
    assert len(client.create_calls) == 0

    rows = [json.loads(line) for line in log_path.read_text(encoding="ascii").splitlines()]
    skipped = [r for r in rows if r.get("outcome") == "SKIPPED" and r.get("reason") == "DISABLED"]
    assert len(skipped) == 3

    # Production guards
    monkeypatch.delenv(ENABLE_ENV, raising=False)
    monkeypatch.delenv(PROD_QUOTES_ARM_ENV, raising=False)
    with pytest.raises(ProductionNotEnabled):
        build_prod_client("kid", pem, env={})
    with pytest.raises(ProductionNotEnabled, match=PROD_QUOTES_ARM_ENV):
        KalshiClient(PROD_QUOTES_ENV, "kid", pem)
    with pytest.raises(ProductionNotEnabled):
        RFQProdQuoteClient("kid", pem)

    # Armed env constructs production quotes client + stream cleanly (no network calls made)
    monkeypatch.setenv(PROD_QUOTES_ARM_ENV, "1")
    monkeypatch.setenv(ENABLE_ENV, "1")
    prod_client = build_prod_client("kid", pem)
    assert isinstance(prod_client, RFQProdQuoteClient)
    assert prod_client.env == PROD_QUOTES_ENV
    assert prod_client.base_url == PROD_QUOTES_URL
    assert WS_URLS[PROD_QUOTES_ENV].startswith("wss://external-api-ws.kalshi.com")
    stream = KalshiRFQStream(PROD_QUOTES_ENV, "kid", prod_client._key, lambda *a: None)
    assert stream.url == WS_URLS[PROD_QUOTES_ENV]

    # Missing flag directory fails closed as unreadable/stopped
    missing_fs = FileFlagSource(tmp_path / "does_not_exist")
    assert missing_fs.flags() == (False, True, False)
    gcs_err = GcsFlagSource(exists_fn=lambda k: (_ for _ in ()).throw(RuntimeError("boom")))
    assert gcs_err.flags() == (False, True, False)


# ----------------------------------------------------------------------- 8. ESPN parsing + poller
def test_espn_parsing_and_poller():
    payload = {
        "events": [
            {
                "id": "401",
                "date": "2026-11-26T18:00:00Z",
                "status": {"type": {"state": "pre", "name": "STATUS_SCHEDULED"}},
                "competitions": [
                    {
                        "competitors": [
                            {"homeAway": "home", "team": {"abbreviation": "DET"}},
                            {"homeAway": "away", "team": {"abbreviation": "CHI"}},
                        ]
                    }
                ],
            },
            {
                "id": "402",
                "date": "2026-11-27T01:20:00Z",  # 2026-11-26 20:20 EST -> ET date 2026-11-26
                "status": {"type": {"state": "pre", "name": "STATUS_SCHEDULED"}},
                "competitions": [
                    {
                        "competitors": [
                            {"homeAway": "home", "team": {"abbreviation": "BUF"}},
                            {"homeAway": "away", "team": {"abbreviation": "KC"}},
                        ]
                    }
                ],
            },
            {
                "id": "403",
                "date": "2026-11-26T21:30:00Z",
                "status": {"type": {"state": "in", "name": "STATUS_IN_PROGRESS"}},
                "competitions": [
                    {
                        "competitors": [
                            {"homeAway": "home", "team": {"abbreviation": "WSH"}},
                            {"homeAway": "away", "team": {"abbreviation": "DAL"}},
                        ]
                    }
                ],
            },
        ]
    }
    games = parse_scoreboard(payload, "nfl")
    assert "nfl:2026-11-26:CHI@DET" in games
    assert "nfl:2026-11-26:KC@BUF" in games
    assert "nfl:2026-11-27:KC@BUF" in games
    assert "nfl:2026-11-26:DAL@WSH" in games
    assert "nfl:2026-11-26:DAL@WAS" in games
    expected_ts = datetime(2026, 11, 27, 1, 20, 0, tzinfo=timezone.utc).timestamp()
    assert games["nfl:2026-11-26:KC@BUF"].start_ts == pytest.approx(expected_ts)
    assert games["nfl:2026-11-26:KC@BUF"].game_key == "nfl:2026-11-26:KC@BUF"

    # Poller keeps previous snapshot on failure
    calls = {"fail": False}

    def fake_fetcher(url: str) -> dict:
        if calls["fail"]:
            raise RuntimeError("espn down")
        return payload

    poller = EspnGameStatePoller(fetcher=fake_fetcher, leagues=("nfl",), clock=lambda: NOW)
    snap1 = poller.poll_once(NOW)
    assert snap1.fetched_at == NOW and "nfl:2026-11-26:CHI@DET" in snap1.games
    calls["fail"] = True
    snap2 = poller.poll_once(NOW + 60.0)
    assert snap2 is snap1

    # Fresh poller failure returns empty snapshot with fetched_at=0.0
    poller_bad = EspnGameStatePoller(fetcher=fake_fetcher, leagues=("nfl",), clock=lambda: NOW)
    snap_bad = poller_bad.poll_once(NOW)
    assert snap_bad.fetched_at == 0.0 and snap_bad.games == {}


# ----------------------------------------------------------------------- 9. decision log
def test_decision_log_jsonl_flow(tmp_path):
    decisions = {
        "r-q": _canned_decision("r-q", no_bid=0.50, p_yes_true=0.01, contracts=8.0, collateral=4.00),
        "r-skip": _canned_decision("r-skip", no_bid=0.50, p_yes_true=0.01, contracts=12.0, collateral=6.00),
    }
    quoter, _, log_path = _make_quoter(tmp_path, decisions=decisions, balance_fn=lambda: 100.0,
                                       cfg=FillTestConfig(per_quote_collateral_cap=5.00))

    ev_q = quoter.on_rfq_created(_combo_msg("r-q"))
    assert ev_q.outcome == "QUOTED"
    ev_s = quoter.on_rfq_created(_combo_msg("r-skip"))
    assert ev_s.outcome == "SKIPPED"
    assert quoter.on_quote_accepted({"quote_id": "q-1", "rfq_id": "r-q"}) == "CONFIRMED"
    assert quoter.on_quote_executed({"quote_id": "q-1", "rfq_id": "r-q"}) == "FILLED"
    quoter.settle("q-1", won=True)

    rows = [json.loads(line) for line in log_path.read_text(encoding="ascii").splitlines()]
    assert len(rows) >= 4
    for row in rows:
        assert row["kind"] == "fill_test_decision"
        assert "ts" in row
        assert "rfq_id" in row
        assert "outcome" in row
        assert "reason" in row

    outcomes = [r["outcome"] for r in rows]
    assert "QUOTED" in outcomes
    assert "SKIPPED" in outcomes
    assert "SETTLED" in outcomes

    # DryRunClient smoke check
    dry = DryRunClient()
    assert dry.create_quote("r1", "0", "0.5000") == {"id": "dryrun-1"}
    assert dry.get_balance() == {"balance_dollars": "21.00"}


# ----------------------------------------------------------------------- 10. classification parity
def test_classification_parity_against_rfq_tape(tmp_path):
    t1, t2 = "KXNFLRECYDS-26NOV26CHIDET-T1", "KXNFLRECYDS-26NOV26CHIDET-T2"
    book = InMemoryFairBook(clock=lambda: NOW)
    book.replace_all([
        LegFairValue(
            ticker=t1,
            sport="nfl",
            game_key=GK,
            market_class="player_prop",
            player_norm="player_a",
            stat="rec_yds",
            strike=50.5,
            p_cons_yes=0.25,
            n_books=5,
            disp=0.01,
            p_model_yes=None,
            pooled=False,
            updated_ts=NOW - 120.0,
            team="CHI",
        ),
        LegFairValue(
            ticker=t2,
            sport="nfl",
            game_key=GK,
            market_class="player_prop",
            player_norm="player_b",
            stat="receptions",
            strike=4.5,
            p_cons_yes=0.30,
            n_books=5,
            disp=0.01,
            p_model_yes=None,
            pooled=False,
            updated_ts=NOW - 1200.0,
            team="DET",
        ),
    ])
    pricer = KalshiRFQPricer(book, PricerConfig(allow_same_game_combos=True, max_unpriced_legs=3))

    msgs = [
        _combo_msg("r-tier-a", tickers=(t1, t2), target_cost_dollars="25.00"),
        _combo_msg("r-tier-b", tickers=(t1, t2, "KXNFLPASSYDS-26NOV26CHIDET-U1"), target_cost_dollars="25.00"),
        _combo_msg("r-preview", tickers=(t1, t2), target_cost_dollars="10.00"),
    ]

    tape = RFQTape(str(tmp_path / "tape"), clock=lambda: NOW)
    filter_state = RFQFilterState()
    filter_cfg = FilterConfig()

    for msg in msgs:
        decision = pricer.price(msg, NOW)
        tape.record_rfq(msg, decision)
        rec = build_classification_record(msg, decision, NOW)
        stamp = classify_rfq_record(rec, filter_state, filter_cfg)

        tape_lines = [json.loads(line) for line in Path(tape.path()).read_text(encoding="ascii").splitlines()]
        tape_rec = tape_lines[-1]
        for field in ("primary_class", "disposition", "fire_tier", "taper_weight"):
            assert stamp[field] == tape_rec[field], f"mismatch on {field} for {msg['id']}"


def test_runner_dry_run_and_live_refusal(tmp_path, monkeypatch):
    from scripts.kalshi_rfq_fill_test import main as runner_main

    tape_dir = tmp_path / "tape"
    tape_dir.mkdir()
    espn_path = tmp_path / "espn.json"
    out_path = tmp_path / "summary.json"

    start_future = "2026-11-26T22:00:00Z"
    start_ts_future = datetime(2026, 11, 26, 22, 0, 0, tzinfo=timezone.utc).timestamp()
    espn_path.write_text(json.dumps({
        "leagues": [{"slug": "nfl"}],
        "events": [{
            "id": "401",
            "date": start_future,
            "status": {"type": {"state": "pre", "name": "STATUS_SCHEDULED"}},
            "competitions": [{"competitors": [
                {"homeAway": "home", "team": {"abbreviation": "DET"}},
                {"homeAway": "away", "team": {"abbreviation": "CHI"}},
            ]}],
        }],
    }), encoding="utf-8")

    t0 = start_ts_future - 3600.0
    recs = [
        # Pre-segment record (ignored by --from-ts)
        {"kind": "rfq", "ts": t0 - 10.0, "rfq_id": "old", "primary_class": "DENOMINATOR", "disposition": "ADMITTED_FIRE"},
        # 4 admitted fires of $5.00 each + 1 of $1.00 = $21.00 cap reached
        *[
            {
                "kind": "rfq", "ts": t0 + i, "rfq_id": f"admit-{i}", "primary_class": "DENOMINATOR",
                "disposition": "ADMITTED_FIRE", "fire_tier": "A", "taper_weight": 1.0, "flag_names": [],
                "no_bid": 0.50, "p_yes_true": 0.01, "contracts_fp_num": 10.0,
                "legs": [{"game_key": GK}],
            }
            for i in range(4)
        ],
        {
            "kind": "rfq", "ts": t0 + 10, "rfq_id": "admit-cap", "primary_class": "DENOMINATOR",
            "disposition": "ADMITTED_FIRE", "fire_tier": "A", "taper_weight": 1.0, "flag_names": [],
            "no_bid": 0.50, "p_yes_true": 0.01, "contracts_fp_num": 2.0,
            "legs": [{"game_key": GK}],
        },
        # Next admitted fire hits AGGREGATE_CAP
        {
            "kind": "rfq", "ts": t0 + 11, "rfq_id": "admit-over", "primary_class": "DENOMINATOR",
            "disposition": "ADMITTED_FIRE", "fire_tier": "A", "taper_weight": 1.0, "flag_names": [],
            "no_bid": 0.50, "p_yes_true": 0.01, "contracts_fp_num": 6.0,
            "legs": [{"game_key": GK}],
        },
        # Non-denominator preview_10
        {
            "kind": "rfq", "ts": t0 + 12, "rfq_id": "prev-1", "primary_class": "EX_PREVIEW_10",
            "disposition": "EX_PREVIEW_10", "preview_10": True, "flag_names": ["PREVIEW_10"],
            "no_bid": 0.50, "p_yes_true": 0.01, "contracts_fp_num": 4.0,
            "legs": [{"game_key": GK}],
        },
        # Tipoff-gated admitted fire (after game start)
        {
            "kind": "rfq", "ts": start_ts_future + 60.0, "rfq_id": "late-1", "primary_class": "DENOMINATOR",
            "disposition": "ADMITTED_FIRE", "fire_tier": "A", "taper_weight": 1.0, "flag_names": [],
            "no_bid": 0.50, "p_yes_true": 0.01, "contracts_fp_num": 2.0,
            "legs": [{"game_key": GK}],
        },
    ]
    (tape_dir / "chunk_0001.jsonl").write_text("\n".join(json.dumps(r) for r in recs) + "\n", encoding="utf-8")

    rc = runner_main([
        "dry-run", "--tape-dir", str(tape_dir), "--from-ts", str(t0),
        "--balance", "21.00", "--espn-json", str(espn_path), "--out", str(out_path),
    ])
    assert rc == 0
    summary = json.loads(out_path.read_text(encoding="utf-8"))
    assert summary["quoted_count"] == 5
    assert summary["total_collateral_quoted"] == pytest.approx(21.00)
    assert summary["cap_reached_at"]["rfq_id"] == "admit-cap"
    assert summary["zero_quote_proofs"]["non_denominator_quoted"] == 0
    assert summary["zero_quote_proofs"]["preview_quoted"] == 0
    assert summary["zero_quote_proofs"]["tipoff_gated_admitted_fires"] == 1
    assert summary["zero_quote_proofs"]["tipoff_gated_quoted"] == 0

    # Live subcommand refuses loudly with exit code 2 when flags/env are absent
    monkeypatch.delenv(ENABLE_ENV, raising=False)
    monkeypatch.delenv("KALSHI_RFQ_LIVE", raising=False)
    assert runner_main(["live"]) == 2


def test_decision_log_storage_flush_retry(tmp_path):
    attempts = []

    def flaky_writer(data: bytes, key: str):
        attempts.append(key)
        if len(attempts) == 1:
            raise OSError("transient")

    dlog = DecisionLog(storage_prefix="Kalshi/fill_test", writer=flaky_writer, clock=lambda: NOW)
    dlog.record({"rfq_id": "r1", "outcome": "QUOTED", "reason": ""})
    assert dlog.flush() == 0
    assert dlog.flush() == 1
    assert len(attempts) == 2 and attempts[0].startswith("Kalshi/fill_test/")


# ----------------------------------------------------------------------- 11. RUL-20261126 caps-only & telemetry
def test_pricer_and_filter_min_max_legs_parity():
    assert PricerConfig().min_legs == FilterConfig().min_legs == 2
    assert PricerConfig().max_legs == 16


def test_caps_only_mode_quotes_past_kelly_ceiling():
    # Reuse test_taper_ceiling numbers: balance=100, collateral=4.50, taper=0.25, tier A, no_bid=0.60, p_yes_true=0.20
    kelly_cfg = FillTestConfig(sizing_mode="kelly")
    caps_cfg = FillTestConfig(sizing_mode="caps_only_test", per_quote_collateral_cap=5.00,
                              tier_a_per_quote_cap=5.00)
    view = _view(collateral=4.50, contracts=7.5, no_bid=0.60, p_yes_true=0.20, fire_tier="A", taper_weight=0.25)

    ev_k = evaluate_fire(view, cfg=kelly_cfg, balance=100.0, committed=0.0, gate_ok=True, gate_reason="")
    assert ev_k.outcome == "SKIPPED" and ev_k.reason == "KELLY_CEILING"

    ev_c = evaluate_fire(view, cfg=caps_cfg, balance=100.0, committed=0.0, gate_ok=True, gate_reason="")
    assert ev_c.outcome == "QUOTED"
    assert ev_c.sizing_mode == "caps_only_test"
    assert ev_c.would_pass_kelly is False
    assert ev_c.kelly_ceiling == pytest.approx(3.125)
    assert ev_c.caps_mode_limit == pytest.approx(5.0)
    assert ev_c.would_quote_other_mode is False


def test_caps_only_stale_book_45_hard_skip():
    caps_cfg = FillTestConfig(sizing_mode="caps_only_test")
    view = _view(collateral=4.50, contracts=7.5, no_bid=0.60, p_yes_true=0.20, fire_tier="A", taper_weight=0.0)
    ev = evaluate_fire(view, cfg=caps_cfg, balance=100.0, committed=0.0, gate_ok=True, gate_reason="")
    assert ev.outcome == "SKIPPED" and ev.reason == "STALE_BOOK_45"


def test_caps_only_tier_b_multiplier_not_applied():
    # balance=21, f0=0.25, taper=1.0, tier=B (0.75), no_bid=0.60, p_yes_true=0.20 (kf=0.50)
    # kelly_ceiling = 21 * 0.25 * 1.0 * 0.75 * 0.50 = 1.96875 < collateral=3.00 <= 5.00
    caps_cfg = FillTestConfig(sizing_mode="caps_only_test")
    view = _view(collateral=3.00, contracts=5.0, no_bid=0.60, p_yes_true=0.20, fire_tier="B", taper_weight=1.0)
    ev = evaluate_fire(view, cfg=caps_cfg, balance=21.0, committed=0.0, gate_ok=True, gate_reason="")
    assert ev.outcome == "QUOTED"
    assert ev.would_pass_kelly is False
    assert ev.kelly_ceiling == pytest.approx(21.0 * 0.25 * 0.75 * 0.50)


def test_caps_only_still_enforces_hard_caps():
    caps_cfg = FillTestConfig(sizing_mode="caps_only_test", per_quote_collateral_cap=5.00,
                              tier_a_per_quote_cap=5.00)
    ev_pq = evaluate_fire(
        _view(collateral=5.50, contracts=11.0, no_bid=0.50, p_yes_true=0.01),
        cfg=caps_cfg, balance=21.0, committed=0.0, gate_ok=True, gate_reason="",
    )
    assert ev_pq.outcome == "SKIPPED" and ev_pq.reason == "PER_QUOTE_CAP"

    ev_agg = evaluate_fire(
        _view(collateral=4.00, contracts=8.0, no_bid=0.50, p_yes_true=0.01),
        cfg=caps_cfg, balance=21.0, committed=18.0, gate_ok=True, gate_reason="",
    )
    assert ev_agg.outcome == "SKIPPED" and ev_agg.reason == "AGGREGATE_CAP"


def test_caps_only_tier_a_per_quote_cap_raised():
    # Luc, Nov 27, 2026 (RUL-20261127b): Tier A per-quote cap $40 in caps
    # mode; Tier B stays $10; Kelly mode keeps the flat $10 for both tiers.
    caps_cfg = FillTestConfig(sizing_mode="caps_only_test")
    # Tier A needing $25: admitted (was PER_QUOTE_CAP at the flat $10).
    ev_a25 = evaluate_fire(
        _view(collateral=25.00, contracts=50.0, no_bid=0.50, p_yes_true=0.01, fire_tier="A"),
        cfg=caps_cfg, balance=171.0, committed=0.0, gate_ok=True, gate_reason="",
    )
    assert ev_a25.outcome == "QUOTED" and ev_a25.per_quote_cap == pytest.approx(40.0)
    assert ev_a25.caps_mode_limit == pytest.approx(40.0)
    # Tier A at exactly $40 admitted; $40.01 rejected, cap named on the eval.
    ev_a40 = evaluate_fire(
        _view(collateral=40.00, contracts=80.0, no_bid=0.50, p_yes_true=0.01, fire_tier="A"),
        cfg=caps_cfg, balance=171.0, committed=0.0, gate_ok=True, gate_reason="",
    )
    assert ev_a40.outcome == "QUOTED"
    ev_a_over = evaluate_fire(
        _view(collateral=40.01, contracts=80.0, no_bid=0.50, p_yes_true=0.01, fire_tier="A"),
        cfg=caps_cfg, balance=171.0, committed=0.0, gate_ok=True, gate_reason="",
    )
    assert ev_a_over.outcome == "SKIPPED" and ev_a_over.reason == "PER_QUOTE_CAP"
    assert ev_a_over.per_quote_cap == pytest.approx(40.0)
    # Tier B needing $25: still rejected at the flat $10.
    ev_b25 = evaluate_fire(
        _view(collateral=25.00, contracts=50.0, no_bid=0.50, p_yes_true=0.01, fire_tier="B"),
        cfg=caps_cfg, balance=171.0, committed=0.0, gate_ok=True, gate_reason="",
    )
    assert ev_b25.outcome == "SKIPPED" and ev_b25.reason == "PER_QUOTE_CAP"
    assert ev_b25.per_quote_cap == pytest.approx(10.0)
    # Kelly mode: Tier A $25 still hits the flat cap (the raise is live-only).
    ev_k = evaluate_fire(
        _view(collateral=25.00, contracts=31.25, no_bid=0.80, p_yes_true=0.05, fire_tier="A"),
        cfg=FillTestConfig(sizing_mode="kelly"), balance=500.0, committed=0.0,
        gate_ok=True, gate_reason="",
    )
    assert ev_k.outcome == "SKIPPED" and ev_k.reason == "PER_QUOTE_CAP"
    assert ev_k.per_quote_cap == pytest.approx(10.0)
    # Aggregate accounting unchanged: the $100 committed ceiling binds a
    # third $40 Tier A quote regardless of the raised per-quote cap.
    ev_agg = evaluate_fire(
        _view(collateral=40.00, contracts=80.0, no_bid=0.50, p_yes_true=0.01, fire_tier="A"),
        cfg=caps_cfg, balance=171.0, committed=61.0, gate_ok=True, gate_reason="",
    )
    assert ev_agg.outcome == "SKIPPED" and ev_agg.reason == "AGGREGATE_CAP"


def test_open_quotes_count_against_aggregate_cap():
    book = ExposureBook()
    book.add_open("q1", 18.0)
    assert book.committed() == pytest.approx(18.0)
    ev = evaluate_fire(
        _view(collateral=4.00, contracts=8.0, no_bid=0.50, p_yes_true=0.01),
        cfg=FillTestConfig(), balance=21.0, committed=book.committed(), gate_ok=True, gate_reason="",
    )
    assert ev.outcome == "SKIPPED" and ev.reason == "AGGREGATE_CAP"
    book.mark_filled("q1")
    assert book.committed() == pytest.approx(18.0)
    book.settle("q1")
    assert book.committed() == pytest.approx(0.0)


def test_caps_only_startup_refusal(tmp_path):
    # The ceiling is CAPS_ONLY_TEST_MAX_BANKROLL ($272 since Nov 27, 2026,
    # when Luc set the aggregate to $271 against a $271.3163 balance).
    # Case 1: aggregate_cap_abs above the ceiling -> start() raises RuntimeError & logs SESSION_START_REFUSED
    dir1 = tmp_path / "c1"
    dir1.mkdir()
    with pytest.raises(RuntimeError):
        _make_quoter(dir1, cfg=FillTestConfig(sizing_mode="caps_only_test", aggregate_cap_abs=300.0), balance_fn=lambda: 21.0)
    rows1 = [json.loads(line) for line in (dir1 / "decisions.jsonl").read_text(encoding="ascii").splitlines()]
    assert any(r.get("event") == "SESSION_START_REFUSED" and r.get("reason") == "CAPS_ONLY_TEST_BANKROLL_LIMIT" for r in rows1)

    # Case 2: aggregate_cap_abs=21.0 but balance above the ceiling -> refuses
    dir2 = tmp_path / "c2"
    dir2.mkdir()
    with pytest.raises(RuntimeError):
        _make_quoter(dir2, cfg=FillTestConfig(sizing_mode="caps_only_test", aggregate_cap_abs=21.0), balance_fn=lambda: 300.0)
    rows2 = [json.loads(line) for line in (dir2 / "decisions.jsonl").read_text(encoding="ascii").splitlines()]
    assert any(r.get("event") == "SESSION_START_REFUSED" and r.get("reason") == "CAPS_ONLY_TEST_BANKROLL_LIMIT" for r in rows2)

    # Case 3: balance=21.0, cap=21.0 -> starts fine
    dir3 = tmp_path / "c3"
    dir3.mkdir()
    quoter, _, log3 = _make_quoter(dir3, cfg=FillTestConfig(sizing_mode="caps_only_test", aggregate_cap_abs=21.0), balance_fn=lambda: 21.0)
    rows3 = [json.loads(line) for line in log3.read_text(encoding="ascii").splitlines()]
    assert any(r.get("event") == "SESSION_START" and r.get("sizing_mode") == "caps_only_test" for r in rows3)
    assert quoter.balance == pytest.approx(21.0)


def test_sizing_mode_validation():
    with pytest.raises(ValueError):
        FillTestConfig(sizing_mode="bogus")


def test_decision_log_carries_size_fields(tmp_path):
    decisions = {
        "r-sf": _canned_decision("r-sf", no_bid=0.50, p_yes_true=0.01, contracts=10.0, collateral=5.00),
    }
    book = InMemoryFairBook(clock=lambda: NOW)
    pricer = StubPricer(book, decisions)
    quoter, _, log_path = _make_quoter(tmp_path, pricer=pricer, balance_fn=lambda: 100.0)
    msg = _combo_msg("r-sf", contracts_fp="0.00", target_cost_dollars="5.0000")
    quoter.on_rfq_created(msg)
    rows = [json.loads(line) for line in log_path.read_text(encoding="ascii").splitlines()]
    eval_rows = [r for r in rows if r.get("event") == "EVALUATION" and r.get("rfq_id") == "r-sf"]
    assert len(eval_rows) == 1
    assert eval_rows[0]["size_fields"] == {"contracts_fp": "0.00", "target_cost_dollars": "5.0000"}
    assert eval_rows[0]["sizing_mode"] == "kelly"


def test_shadow_fields_in_kelly_mode():
    cfg = FillTestConfig(per_quote_collateral_cap=5.00, tier_a_per_quote_cap=5.00)
    view = _view(collateral=4.50, contracts=7.5, no_bid=0.60, p_yes_true=0.20, fire_tier="A", taper_weight=1.0)
    ev = evaluate_fire(view, cfg=cfg, balance=100.0, committed=0.0, gate_ok=True, gate_reason="")
    assert ev.outcome == "QUOTED"
    assert ev.caps_mode_limit == pytest.approx(5.0)
    assert ev.would_quote_other_mode is True


def test_tape_view_cash_fallback_and_cli_sizing_mode(tmp_path):
    import math
    from scripts.kalshi_rfq_fill_test import _view_from_tape_record, build_parser

    view = _view_from_tape_record({
        "rfq_id": "r-cash",
        "primary_class": "DENOMINATOR",
        "disposition": "ADMITTED_FIRE",
        "no_bid": 0.60,
        "contracts_fp_num": 0.0,
        "target_cost_dollars_num": 5.0,
    })
    expected = float(math.floor(5.0 / (1.0 - 0.60)) + 1)
    assert view.contracts == pytest.approx(expected)
    assert view.collateral == pytest.approx(expected * 0.60)

    ap = build_parser()
    assert ap.parse_args(["dry-run", "--tape-dir", "t", "--espn-json", "e", "--sizing-mode", "caps_only_test"]).sizing_mode == "caps_only_test"
    assert ap.parse_args(["live", "--sizing-mode", "caps_only_test"]).sizing_mode == "caps_only_test"
    assert ap.parse_args(["live"]).sizing_mode == "kelly"


# ------------------------------------------------- latency fix: deleted-set pruning, age telemetry, newest-first

def _iso(epoch: float) -> str:
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat().replace("+00:00", "Z")


class _CountingPricer(StubPricer):
    def __init__(self, book, decisions=None):
        super().__init__(book, decisions)
        self.price_calls = 0

    def price(self, rfq, now):
        self.price_calls += 1
        return super().price(rfq, now)


class _DeletingPricer(StubPricer):
    """Pricer whose price() first delivers a deletion for the same RFQ (as if the
    rfq_deleted stream event landed while the copula pass was running)."""

    def __init__(self, book, decisions=None):
        super().__init__(book, decisions)
        self.on_price = None

    def price(self, rfq, now):
        if self.on_price is not None:
            self.on_price(rfq)
        return super().price(rfq, now)


def _rows(log_path: Path) -> list[dict]:
    return [json.loads(line) for line in log_path.read_text(encoding="ascii").splitlines()]


def test_deleted_rfq_skipped_before_pricing(tmp_path):
    book = InMemoryFairBook(clock=lambda: NOW)
    pricer = _CountingPricer(book, {
        "r-del": _canned_decision("r-del", no_bid=0.50, p_yes_true=0.01, contracts=10.0, collateral=5.00),
        "r-live": _canned_decision("r-live", no_bid=0.50, p_yes_true=0.01, contracts=10.0, collateral=5.00),
    })
    quoter, client, log_path = _make_quoter(tmp_path, pricer=pricer)
    quoter.on_event("rfq_deleted", {"id": "r-del"})

    ev = quoter.on_rfq_created(_combo_msg("r-del"))
    assert ev is not None and ev.outcome == "SKIPPED" and ev.reason == "REJ_RFQ_DELETED"
    assert pricer.price_calls == 0
    assert client.create_calls == []
    hits = [r for r in _rows(log_path) if r.get("rfq_id") == "r-del" and r.get("reason") == "REJ_RFQ_DELETED"]
    assert len(hits) == 1

    # Control: an RFQ Kalshi has not deleted still prices and quotes.
    ev2 = quoter.on_rfq_created(_combo_msg("r-live"))
    assert ev2 is not None and ev2.outcome == "QUOTED"
    assert pricer.price_calls == 1
    assert len(client.create_calls) == 1


def test_deletion_during_pricing_aborts_submit(tmp_path):
    book = InMemoryFairBook(clock=lambda: NOW)
    pricer = _DeletingPricer(book, {
        "r-mid": _canned_decision("r-mid", no_bid=0.50, p_yes_true=0.01, contracts=10.0, collateral=5.00),
    })
    quoter, client, log_path = _make_quoter(tmp_path, pricer=pricer)
    pricer.on_price = lambda rfq: quoter.on_event("rfq_deleted", {"id": rfq.rfq_id})

    msg = _combo_msg("r-mid")
    msg["created_ts"] = _iso(NOW - 30.0)
    ev = quoter.on_rfq_created(msg)
    assert ev is not None and ev.outcome == "SKIPPED" and ev.reason == "RFQ_DELETED_BEFORE_SUBMIT"
    assert client.create_calls == []
    assert quoter.exposure.committed() == pytest.approx(0.0)
    hits = [r for r in _rows(log_path) if r.get("rfq_id") == "r-mid" and r.get("reason") == "RFQ_DELETED_BEFORE_SUBMIT"]
    assert len(hits) == 1
    assert hits[0]["rfq_age_at_submit_sec"] == pytest.approx(30.0)


def test_quote_record_carries_rfq_age_at_submit(tmp_path):
    decisions = {
        "r-age": _canned_decision("r-age", no_bid=0.50, p_yes_true=0.01, contracts=10.0, collateral=5.00),
        "r-noage": _canned_decision("r-noage", no_bid=0.50, p_yes_true=0.01, contracts=10.0, collateral=5.00),
    }
    book = InMemoryFairBook(clock=lambda: NOW)
    pricer = StubPricer(book, decisions)
    # submit_max_age_sec pinned wide: this test measures the age STAMP on a 42s-old
    # RFQ; the 25s default ceiling (REJ_RFQ_STALE_SUBMIT) has its own test below.
    quoter, client, log_path = _make_quoter(
        tmp_path, pricer=pricer, cfg=FillTestConfig(submit_max_age_sec=120.0)
    )

    msg = _combo_msg("r-age")
    msg["created_ts"] = _iso(NOW - 42.0)
    ev = quoter.on_rfq_created(msg)
    assert ev is not None and ev.outcome == "QUOTED"

    ev2 = quoter.on_rfq_created(_combo_msg("r-noage"))
    assert ev2 is not None and ev2.outcome == "QUOTED"

    rows = _rows(log_path)
    q_age = [r for r in rows if r.get("event") == "QUOTED" and r.get("rfq_id") == "r-age"]
    assert len(q_age) == 1 and q_age[0]["rfq_age_at_submit_sec"] == pytest.approx(42.0)
    q_noage = [r for r in rows if r.get("event") == "QUOTED" and r.get("rfq_id") == "r-noage"]
    assert len(q_noage) == 1 and q_noage[0]["rfq_age_at_submit_sec"] is None


def test_rfq_created_ts_parsing():
    assert rfq_created_ts({"created_ts": _iso(NOW - 5.0)}) == pytest.approx(NOW - 5.0)
    assert rfq_created_ts({"created_ts": NOW - 5.0}) == pytest.approx(NOW - 5.0)
    assert rfq_created_ts({"created_ts": "not-a-timestamp"}) is None
    assert rfq_created_ts({"created_ts": ""}) is None
    assert rfq_created_ts({}) is None
    assert rfq_created_ts({"created_ts": None}) is None


def test_sort_rfqs_newest_first():
    msgs = [
        {"id": "old", "created_ts": _iso(NOW - 300.0)},
        {"id": "unknown-1"},
        {"id": "new", "created_ts": _iso(NOW - 10.0)},
        {"id": "mid", "created_ts": _iso(NOW - 100.0)},
        {"id": "unknown-2", "created_ts": "not-a-timestamp"},
        {"id": "epoch", "created_ts": NOW - 50.0},
    ]
    ordered = sort_rfqs_newest_first(msgs)
    assert [m["id"] for m in ordered] == ["new", "epoch", "mid", "old", "unknown-1", "unknown-2"]


def test_deleted_set_fifo_bound(tmp_path, monkeypatch):
    import mlb.execution.kalshi.rfq_fill_test as ft

    monkeypatch.setattr(ft, "DELETED_RFQ_SET_MAX", 3)
    quoter, client, _ = _make_quoter(tmp_path, balance_fn=lambda: 100.0)
    for i in range(5):
        quoter.on_event("rfq_deleted", {"id": f"d{i}"})
    assert len(quoter._deleted_rfqs) == 3

    # Newest deletion is still pruned; the evicted oldest is evaluated normally again
    # (fail-closed is per-RFQ state, and an evicted id simply returns to the 409 backstop).
    ev_new = quoter.on_rfq_created(_combo_msg("d4"))
    assert ev_new is not None and ev_new.reason == "REJ_RFQ_DELETED"
    ev_old = quoter.on_rfq_created(_combo_msg("d0"))
    assert ev_old is not None and ev_old.outcome == "QUOTED"



# ------------------------------------------------- speed package: parallel evaluation pool

class _SlowPricer(StubPricer):
    """StubPricer with a real per-call delay, forcing worker overlap in pool tests."""

    def __init__(self, book, decisions=None, delay: float = 0.05):
        super().__init__(book, decisions)
        self.delay = delay
        self.price_calls = 0
        self._count_lock = threading.Lock()

    def price(self, rfq, now):
        with self._count_lock:
            self.price_calls += 1
        if self.delay:
            time.sleep(self.delay)
        return super().price(rfq, now)


def _pool_quoter(tmp_path, *, cfg, pricer, balance: float = 100.0):
    quoter, client, log_path = _make_quoter(
        tmp_path, pricer=pricer, balance_fn=lambda: balance, cfg=cfg
    )
    quoter.start_eval_pool()
    return quoter, client, log_path


def _pool_msg(rfq_id: str, *, created_ago: float = 1.0) -> dict:
    msg = _combo_msg(rfq_id)
    msg["created_ts"] = _iso(NOW - created_ago)
    return msg


def test_exposure_book_reservations():
    book = ExposureBook()
    cfg = FillTestConfig(aggregate_cap_abs=20.0)
    book.reserve("r1", 7.50)
    assert book.committed() == pytest.approx(7.50)
    assert book.headroom(100.0, cfg) == pytest.approx(12.50)
    book.convert_reservation("r1", "q1")
    assert book.reservations == {}
    assert book.open_quotes == {"q1": 7.50}
    assert book.committed() == pytest.approx(7.50)
    book.reserve("r2", 5.00)
    book.release_reservation("r2")
    assert book.committed() == pytest.approx(7.50)


def test_pool_config_validation():
    with pytest.raises(ValueError):
        FillTestConfig(eval_workers=0)
    with pytest.raises(ValueError):
        FillTestConfig(queue_max_age_sec=0.0)
    with pytest.raises(ValueError):
        FillTestConfig(queue_max_age_sec=-5.0)


def test_pool_parallel_quotes_never_overspend_headroom(tmp_path):
    # 12 quotable fires at $4.50 collateral; aggregate headroom fits exactly 3.
    # However the 8 workers interleave, exactly 3 quotes may be booked: the
    # check-and-book critical section makes overspend impossible, and every
    # loser surfaces as AGGREGATE_CAP (from the snapshot pipeline or the re-check).
    cfg = FillTestConfig(
        sizing_mode="caps_only_test",
        per_quote_collateral_cap=10.0,
        aggregate_cap_abs=13.50,
        eval_workers=8,
    )
    book = InMemoryFairBook(clock=lambda: NOW)
    pricer = _SlowPricer(book, {}, delay=0.05)
    # Thin-consistent fixture: p_yes_cons = 0.48 (fair NO 0.52, LOW schedule
    # band), so the quoter's thin re-derivation submits
    # floor_to_tick(0.52 - 0.02) = 0.50 and books 9 x 0.50 = 4.50 -- the
    # arithmetic this test pins. The canned no_bid/collateral are the bar
    # derivation on the same fair (floor_to_tick(0.52 - 0.035) = 0.48;
    # 9 x 0.48 = 4.32).
    pricer.default_decision = _canned_decision(
        no_bid=0.48, p_yes_true=0.46, contracts=9.0, collateral=4.32
    )
    quoter, client, log_path = _pool_quoter(tmp_path, cfg=cfg, pricer=pricer)
    try:
        for i in range(12):
            assert quoter.submit_rfq_created(_pool_msg(f"p{i}")) is True
        assert quoter.wait_for_eval_idle(timeout=30.0)
    finally:
        quoter.stop_eval_pool()

    assert len(client.create_calls) == 3
    assert quoter.exposure.committed() == pytest.approx(13.50)
    assert quoter.exposure.reservations == {}
    rows = _rows(log_path)
    quoted = [r for r in rows if r.get("event") == "QUOTED"]
    assert len(quoted) == 3
    assert all(r["queue_wait_sec"] == pytest.approx(1.0) for r in quoted)
    evals = [r for r in rows if r.get("event") == "EVALUATION"]
    assert {r["rfq_id"] for r in evals} == {f"p{i}" for i in range(12)}
    # Each loser surfaces exactly one SKIPPED / AGGREGATE_CAP record: from the
    # pipeline itself when its snapshot already saw the spent headroom, else from
    # the check-and-book re-check (its pipeline record said QUOTED on a snapshot).
    skips = [r for r in evals if r.get("outcome") == "SKIPPED"]
    assert len(skips) == 9
    assert all(r.get("reason") == "AGGREGATE_CAP" for r in skips)


def test_pool_per_quote_cap_holds_under_parallel_load(tmp_path):
    cfg = FillTestConfig(
        sizing_mode="caps_only_test",
        per_quote_collateral_cap=10.0,
        # The Tier A cap is pinned to $10 here: this test's subject is pool
        # cap enforcement at a configured cap, not the production $40 default.
        tier_a_per_quote_cap=10.0,
        aggregate_cap_abs=13.50,
        eval_workers=8,
    )
    book = InMemoryFairBook(clock=lambda: NOW)
    decisions = {
        f"big{i}": _canned_decision(f"big{i}", no_bid=0.48, p_yes_true=0.46,
                                    contracts=21.0, collateral=10.08)
        for i in range(3)
    }
    pricer = _SlowPricer(book, decisions, delay=0.05)
    # Thin-consistent fixture: p_yes_cons = 0.48 (fair NO 0.52, LOW schedule
    # band), so the quoter's thin re-derivation submits
    # floor_to_tick(0.52 - 0.02) = 0.50 and books 9 x 0.50 = 4.50 -- the
    # arithmetic this test pins. The canned no_bid/collateral are the bar
    # derivation on the same fair (floor_to_tick(0.52 - 0.035) = 0.48;
    # 9 x 0.48 = 4.32).
    pricer.default_decision = _canned_decision(
        no_bid=0.48, p_yes_true=0.46, contracts=9.0, collateral=4.32
    )
    quoter, client, log_path = _pool_quoter(tmp_path, cfg=cfg, pricer=pricer)
    try:
        ids = ["ok0", "big0", "ok1", "big1", "ok2", "big2"]
        for rid in ids:
            assert quoter.submit_rfq_created(_pool_msg(rid)) is True
        assert quoter.wait_for_eval_idle(timeout=30.0)
    finally:
        quoter.stop_eval_pool()

    assert len(client.create_calls) == 3
    assert {c["rfq_id"] for c in client.create_calls} == {"ok0", "ok1", "ok2"}
    rows = _rows(log_path)
    pq = [r for r in rows if r.get("event") == "EVALUATION" and r.get("reason") == "PER_QUOTE_CAP"]
    assert len(pq) == 3
    assert quoter.exposure.committed() == pytest.approx(13.50)


def test_pool_duplicate_delivery_evaluated_once(tmp_path):
    cfg = FillTestConfig(sizing_mode="caps_only_test", eval_workers=4)
    book = InMemoryFairBook(clock=lambda: NOW)
    pricer = _SlowPricer(book, {}, delay=0.05)
    # Thin-consistent fixture: p_yes_cons = 0.48 (fair NO 0.52, LOW schedule
    # band), so the quoter's thin re-derivation submits
    # floor_to_tick(0.52 - 0.02) = 0.50 and books 9 x 0.50 = 4.50 -- the
    # arithmetic this test pins. The canned no_bid/collateral are the bar
    # derivation on the same fair (floor_to_tick(0.52 - 0.035) = 0.48;
    # 9 x 0.48 = 4.32).
    pricer.default_decision = _canned_decision(
        no_bid=0.48, p_yes_true=0.46, contracts=9.0, collateral=4.32
    )
    quoter, client, log_path = _pool_quoter(tmp_path, cfg=cfg, pricer=pricer)
    try:
        msg = _pool_msg("dup-1")
        barrier = threading.Barrier(2)
        results: list[bool] = []

        def _submit():
            barrier.wait(timeout=10.0)
            results.append(quoter.submit_rfq_created(msg))

        threads = [threading.Thread(target=_submit) for _ in range(2)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10.0)
        assert sorted(results) == [False, True]
        # A later re-delivery (the 5s poll) also loses the claim.
        assert quoter.submit_rfq_created(msg) is False
        assert quoter.wait_for_eval_idle(timeout=30.0)
    finally:
        quoter.stop_eval_pool()

    assert pricer.price_calls == 1
    assert len(client.create_calls) == 1
    evals = [r for r in _rows(log_path) if r.get("event") == "EVALUATION" and r.get("rfq_id") == "dup-1"]
    assert len(evals) == 1 and evals[0]["outcome"] == "QUOTED"


def test_pool_stale_queue_skip(tmp_path):
    cfg = FillTestConfig(sizing_mode="caps_only_test", eval_workers=2, queue_max_age_sec=60.0)
    book = InMemoryFairBook(clock=lambda: NOW)
    pricer = _SlowPricer(book, {}, delay=0.0)
    # Thin-consistent fixture: p_yes_cons = 0.48 (fair NO 0.52, LOW schedule
    # band), so the quoter's thin re-derivation submits
    # floor_to_tick(0.52 - 0.02) = 0.50 and books 9 x 0.50 = 4.50 -- the
    # arithmetic this test pins. The canned no_bid/collateral are the bar
    # derivation on the same fair (floor_to_tick(0.52 - 0.035) = 0.48;
    # 9 x 0.48 = 4.32).
    pricer.default_decision = _canned_decision(
        no_bid=0.48, p_yes_true=0.46, contracts=9.0, collateral=4.32
    )
    quoter, client, log_path = _pool_quoter(tmp_path, cfg=cfg, pricer=pricer)
    try:
        assert quoter.submit_rfq_created(_pool_msg("stale-1", created_ago=3600.0)) is True
        assert quoter.wait_for_eval_idle(timeout=30.0)
    finally:
        quoter.stop_eval_pool()

    assert pricer.price_calls == 0
    assert client.create_calls == []
    hits = [r for r in _rows(log_path) if r.get("reason") == "REJ_RFQ_STALE_QUEUE"]
    assert len(hits) == 1
    assert hits[0]["rfq_id"] == "stale-1"
    assert hits[0]["queue_wait_sec"] == pytest.approx(3600.0)


def test_pool_deleted_before_submit_aborts_inside_worker(tmp_path):
    # Age budgets pinned wide: the RFQ is 30s old by design (its stamps are
    # asserted), and this test's subject is the deletion abort, not staleness.
    cfg = FillTestConfig(sizing_mode="caps_only_test", eval_workers=2,
                         queue_max_age_sec=120.0, submit_max_age_sec=120.0)
    book = InMemoryFairBook(clock=lambda: NOW)
    pricer = _DeletingPricer(book, {
        "w-mid": _canned_decision("w-mid", no_bid=0.50, p_yes_true=0.01,
                                  contracts=10.0, collateral=5.00),
    })
    quoter, client, log_path = _pool_quoter(tmp_path, cfg=cfg, pricer=pricer)
    pricer.on_price = lambda rfq: quoter.on_event("rfq_deleted", {"id": rfq.rfq_id})
    try:
        assert quoter.submit_rfq_created(_pool_msg("w-mid", created_ago=30.0)) is True
        assert quoter.wait_for_eval_idle(timeout=30.0)
    finally:
        quoter.stop_eval_pool()

    assert client.create_calls == []
    assert quoter.exposure.committed() == pytest.approx(0.0)
    assert quoter.exposure.reservations == {}
    hits = [r for r in _rows(log_path) if r.get("reason") == "RFQ_DELETED_BEFORE_SUBMIT"]
    assert len(hits) == 1
    assert hits[0]["rfq_age_at_submit_sec"] == pytest.approx(30.0)
    assert hits[0]["queue_wait_sec"] == pytest.approx(30.0)


def test_pool_single_worker_quotes_and_stamps_queue_wait(tmp_path):
    cfg = FillTestConfig(sizing_mode="caps_only_test", eval_workers=1)
    book = InMemoryFairBook(clock=lambda: NOW)
    pricer = _SlowPricer(book, {}, delay=0.0)
    # Thin-consistent fixture: p_yes_cons = 0.48 (fair NO 0.52, LOW schedule
    # band), so the quoter's thin re-derivation submits
    # floor_to_tick(0.52 - 0.02) = 0.50 and books 9 x 0.50 = 4.50 -- the
    # arithmetic this test pins. The canned no_bid/collateral are the bar
    # derivation on the same fair (floor_to_tick(0.52 - 0.035) = 0.48;
    # 9 x 0.48 = 4.32).
    pricer.default_decision = _canned_decision(
        no_bid=0.48, p_yes_true=0.46, contracts=9.0, collateral=4.32
    )
    quoter, client, log_path = _pool_quoter(tmp_path, cfg=cfg, pricer=pricer)
    try:
        for i in range(3):
            assert quoter.submit_rfq_created(_pool_msg(f"s{i}", created_ago=2.0)) is True
        assert quoter.wait_for_eval_idle(timeout=30.0)
    finally:
        quoter.stop_eval_pool()

    assert len(client.create_calls) == 3
    quoted = [r for r in _rows(log_path) if r.get("event") == "QUOTED"]
    assert len(quoted) == 3
    assert all(r["queue_wait_sec"] == pytest.approx(2.0) for r in quoted)
    assert all(r["rfq_age_at_submit_sec"] == pytest.approx(2.0) for r in quoted)


def test_pool_intake_prunes_known_deleted_without_claiming(tmp_path):
    cfg = FillTestConfig(sizing_mode="caps_only_test", eval_workers=2)
    quoter, client, log_path = _pool_quoter(
        tmp_path, cfg=cfg, pricer=_SlowPricer(InMemoryFairBook(clock=lambda: NOW), {}, delay=0.0)
    )
    try:
        quoter.on_event("rfq_deleted", {"id": "gone-1"})
        assert quoter.submit_rfq_created(_pool_msg("gone-1")) is False
        # Not claimed: a second delivery prunes (and logs) again, as the serial path did.
        assert quoter.submit_rfq_created(_pool_msg("gone-1")) is False
        assert quoter.wait_for_eval_idle(timeout=30.0)
    finally:
        quoter.stop_eval_pool()

    hits = [r for r in _rows(log_path) if r.get("reason") == "REJ_RFQ_DELETED"]
    assert len(hits) == 2
    assert client.create_calls == []


# ------------------------------------- Neon pre-deploy fixes (RUL-20261127): P0/P1/P2
# P0a: ambiguous submit errors park in pending_reconcile instead of releasing.
# P0b: quote_accepted racing its own POST response is buffered and replayed.
# P1: startup hydration from the venue; settlement-sweep safety.
# P2: tightened defaults (4 workers / 20s queue budget / 25s submit ceiling).

_PROVEN_DECISION = dict(no_bid=0.50, p_yes_true=0.01, contracts=9.0, collateral=4.50)


class _AmbiguousClient(CountingClient):
    """create_quote fails in a switchable way (or succeeds); the venue side is
    faked through `venue_quotes`, which get_quotes reports as open quotes.

    get_quotes enforces the REAL venue contract (docs.kalshi.com OpenAPI,
    verified live 2026-11-27): GET /communications/quotes raises HTTP 403
    unless a RECOGNIZED creator filter is supplied -- user_filter=self (the
    client's own=True) or the deprecated quote_creator_user_id. A parameter
    named creator_user_id is not in the spec and the venue ignores it; the
    first hydration fix shipped exactly that name behind a permissive fake
    and failed the quoter's startup hydration closed on kalshi-quoter-1.
    This fake therefore accepts ONLY the real client's signature: any other
    kwarg is a TypeError, as a contract break should be."""

    creator_user_id = _VENUE_CREATOR_ID

    def __init__(self, failure: str = "ok", balance: float = 100.0):
        super().__init__(balance=balance)
        self.failure = failure
        self.venue_quotes: list[dict] = []
        self.quote_requests: list[dict] = []
        self.quotes_read_error: Exception | None = None

    def create_quote(self, rfq_id: str, yes_bid_fp: str, no_bid_fp: str, **kw) -> dict:
        self.create_calls.append({"rfq_id": rfq_id, "yes_bid_fp": yes_bid_fp, "no_bid_fp": no_bid_fp, **kw})
        if self.failure == "conn":
            raise ConnectionError("socket reset by peer")
        if self.failure == "http503":
            raise KalshiAPIError(503, "upstream unavailable", "POST", "/communications/quotes")
        if self.failure == "http409":
            raise KalshiAPIError(409, "rfq_closed", "POST", "/communications/quotes")
        if self.failure == "noid":
            return {}
        return {"id": f"q-{len(self.create_calls)}"}

    def get_quotes(self, status: str = "open", own: bool = False,
                   quote_creator_user_id=None) -> list[dict]:
        if self.quotes_read_error is not None:
            raise self.quotes_read_error
        self.quote_requests.append(
            {"status": status, "user_filter": "self" if own else None,
             "quote_creator_user_id": quote_creator_user_id}
        )
        if not own and not quote_creator_user_id:
            raise KalshiAPIError(
                403, "Either creator_user_id or rfq_creator_user_id must be filled.",
                "GET", "/communications/quotes",
            )
        if quote_creator_user_id and quote_creator_user_id != self.creator_user_id:
            return []
        return [dict(q) for q in self.venue_quotes]

    def get_settlements(self) -> list[dict]:
        return []


class _RaceClient(CountingClient):
    """Delivers quote_accepted from inside create_quote, before the POST
    response returns: the websocket racing the REST response (Neon P0b)."""

    def __init__(self, balance: float = 100.0):
        super().__init__(balance=balance)
        self.quoter = None
        self.acceptance_result = None

    def create_quote(self, rfq_id: str, yes_bid_fp: str, no_bid_fp: str, **kw) -> dict:
        self.create_calls.append({"rfq_id": rfq_id, "yes_bid_fp": yes_bid_fp, "no_bid_fp": no_bid_fp, **kw})
        quote_id = f"q-{len(self.create_calls)}"
        if self.quoter is not None:
            self.acceptance_result = self.quoter.on_quote_accepted(
                {"quote_id": quote_id, "rfq_id": rfq_id}, received_ts=NOW
            )
        return {"id": quote_id}


class _AmbiguousRaceClient(_AmbiguousClient):
    """The acceptance lands AND the POST response is lost: the quote exists at
    the venue, the submit outcome is ambiguous, the acceptance is buffered."""

    def __init__(self):
        super().__init__(failure="conn")
        self.quoter = None

    def create_quote(self, rfq_id: str, yes_bid_fp: str, no_bid_fp: str, **kw) -> dict:
        self.create_calls.append({"rfq_id": rfq_id, "yes_bid_fp": yes_bid_fp, "no_bid_fp": no_bid_fp, **kw})
        if self.quoter is not None:
            self.quoter.on_quote_accepted({"quote_id": "q-amb", "rfq_id": rfq_id}, received_ts=NOW)
        raise ConnectionError("socket reset after the venue accepted the quote")


class _VenueClient(CountingClient):
    """Venue-side state (open quotes, settlements, open RFQs) set by the test;
    used for startup-hydration scenarios. Like _AmbiguousClient, its quotes
    read enforces the venue's real creator-filter contract (403 without a
    recognized filter; see _AmbiguousClient), and get_quote serves the
    filter-free by-id read."""

    creator_user_id = _VENUE_CREATOR_ID

    def __init__(self, *, open_quotes=(), settlements=(), open_rfqs=(), fail_quotes=False,
                 balance: float = 100.0):
        super().__init__(balance=balance)
        self._open_quotes = [dict(q) for q in open_quotes]
        self._settlements = list(settlements)
        self._open_rfqs = [dict(r) for r in open_rfqs]
        self._fail_quotes = fail_quotes
        self.quote_requests: list[dict] = []

    def get_quotes(self, status: str = "open", own: bool = False,
                   quote_creator_user_id=None) -> list[dict]:
        if self._fail_quotes:
            raise ConnectionError("venue unreachable")
        self.quote_requests.append(
            {"status": status, "user_filter": "self" if own else None,
             "quote_creator_user_id": quote_creator_user_id}
        )
        if not own and not quote_creator_user_id:
            raise KalshiAPIError(
                403, "Either creator_user_id or rfq_creator_user_id must be filled.",
                "GET", "/communications/quotes",
            )
        if quote_creator_user_id and quote_creator_user_id != self.creator_user_id:
            return []
        return [dict(q) for q in self._open_quotes]

    def get_quote(self, quote_id: str) -> dict:
        for q in self._open_quotes:
            if str(q.get("id") or q.get("quote_id") or "") == quote_id:
                d = dict(q)
                d.setdefault("creator_user_id", self.creator_user_id)
                return d
        raise KalshiAPIError(404, "quote not found", "GET", f"/communications/quotes/{quote_id}")

    def get_settlements(self) -> list[dict]:
        return list(self._settlements)

    def get_rfqs(self, status: str = "open", ticker=None, limit: int = 100) -> list[dict]:
        return [dict(r) for r in self._open_rfqs]


def _manual_quoter(tmp_path, *, ledger, client, clock=lambda: NOW, balance: float = 100.0,
                   cfg: FillTestConfig = FillTestConfig()):
    """_make_quoter wiring but with a caller-supplied ledger and NO start() call,
    so restart/hydration tests control both the ledger's lifetime and start."""
    book = InMemoryFairBook(clock=clock)
    book.replace_all([
        LegFairValue(
            ticker="KXNFLRECYDS-26NOV26CHIDET-T1", sport="nfl", game_key=GK,
            market_class="player_prop", player_norm="player_0", stat="rec_yds",
            strike=50.5, p_cons_yes=0.50, n_books=5, disp=0.01, p_model_yes=None,
            pooled=False, updated_ts=NOW - 100.0,
        ),
        LegFairValue(
            ticker="KXNFLRECYDS-26NOV26CHIDET-T2", sport="nfl", game_key=GK,
            market_class="player_prop", player_norm="player_1", stat="rec_yds",
            strike=50.5, p_cons_yes=0.50, n_books=5, disp=0.01, p_model_yes=None,
            pooled=False, updated_ts=NOW - 100.0,
        ),
    ])
    pricer = StubPricer(book, {})
    pricer.default_decision = _canned_decision(**_PROVEN_DECISION)
    risk_gate = RFQRiskGate(RFQConfig(), ledger, "live")
    maker = RFQMaker(pricer, risk_gate, ledger, client, mode="live", clock=clock,
                     env={"KALSHI_RFQ_LIVE": "1"})
    log_path = tmp_path / "decisions.jsonl"
    quoter = FillTestQuoter(
        pricer=pricer,
        client=client,
        ledger=ledger,
        maker=maker,
        gate=TipoffGate(buffer_sec=cfg.tipoff_buffer_sec, max_snapshot_age_sec=cfg.snapshot_max_age_sec),
        snapshot_provider=lambda: _snapshot(),
        flag_source=MemoryFlagSource(enabled=True, stopped=False, readable=True),
        balance_provider=lambda: balance,
        decision_log=DecisionLog(path=log_path, clock=clock),
        cfg=cfg,
        clock=clock,
        env={ENABLE_ENV: "1"},
    )
    return quoter, log_path


def test_ambiguous_submit_holds_headroom_and_logs(tmp_path):
    decisions = {rid: _canned_decision(rid, **_PROVEN_DECISION) for rid in ("r-amb", "r-next")}
    client = _AmbiguousClient(failure="conn")
    quoter, client, log_path = _make_quoter(
        tmp_path, client=client, decisions=decisions, balance_fn=lambda: 100.0,
        cfg=FillTestConfig(aggregate_cap_abs=8.00),
    )
    ev = quoter.on_rfq_created(_combo_msg("r-amb"))
    assert ev.outcome == "SKIPPED" and ev.reason == "SUBMIT_AMBIGUOUS"
    # The headroom stays committed: the venue may hold a live quote for it.
    assert set(quoter.exposure.pending_reconcile) == {"r-amb"}
    assert quoter.exposure.pending_reconcile["r-amb"] == pytest.approx(4.50)
    assert quoter.exposure.reservations == {}
    assert quoter.exposure.committed() == pytest.approx(4.50)
    hits = [r for r in _rows(log_path) if r.get("event") == "SUBMIT_AMBIGUOUS"]
    assert len(hits) == 1 and hits[0]["rfq_id"] == "r-amb"
    # The next fire sees only $3.50 of headroom and never reaches the POST.
    client.failure = "ok"
    ev2 = quoter.on_rfq_created(_combo_msg("r-next"))
    assert ev2.outcome == "SKIPPED" and ev2.reason == "AGGREGATE_CAP"
    assert len(client.create_calls) == 1


def test_ambiguous_5xx_parks_and_definitive_4xx_releases(tmp_path):
    decisions = {rid: _canned_decision(rid, **_PROVEN_DECISION) for rid in ("r-503", "r-409")}
    client = _AmbiguousClient(failure="http503")
    quoter, client, log_path = _make_quoter(
        tmp_path, client=client, decisions=decisions, balance_fn=lambda: 100.0
    )
    ev = quoter.on_rfq_created(_combo_msg("r-503"))
    assert ev.outcome == "SKIPPED" and ev.reason == "SUBMIT_AMBIGUOUS"
    assert set(quoter.exposure.pending_reconcile) == {"r-503"}

    client.failure = "http409"
    ev2 = quoter.on_rfq_created(_combo_msg("r-409"))
    assert ev2.outcome == "SKIPPED" and ev2.reason == "SUBMIT_ERROR"
    # The definitive rejection released outright; the 5xx park is untouched.
    assert quoter.exposure.reservations == {}
    assert set(quoter.exposure.pending_reconcile) == {"r-503"}
    rows = _rows(log_path)
    assert any(r.get("event") == "SUBMIT_ERROR" and r.get("rfq_id") == "r-409" for r in rows)


def test_ambiguous_response_without_quote_id_parks(tmp_path):
    decisions = {"r-noid": _canned_decision("r-noid", **_PROVEN_DECISION)}
    client = _AmbiguousClient(failure="noid")
    quoter, client, log_path = _make_quoter(
        tmp_path, client=client, decisions=decisions, balance_fn=lambda: 100.0
    )
    ev = quoter.on_rfq_created(_combo_msg("r-noid"))
    assert ev.outcome == "SKIPPED" and ev.reason == "SUBMIT_AMBIGUOUS"
    assert set(quoter.exposure.pending_reconcile) == {"r-noid"}
    # No ledger row was fabricated for a quote whose id we never learned.
    assert quoter.ledger.quote_for_rfq("r-noid", "live") is None


def test_reconcile_found_books_the_quote(tmp_path):
    decisions = {"r-amb": _canned_decision("r-amb", **_PROVEN_DECISION)}
    client = _AmbiguousClient(failure="conn")
    quoter, client, log_path = _make_quoter(
        tmp_path, client=client, decisions=decisions, balance_fn=lambda: 100.0
    )
    ev = quoter.on_rfq_created(_combo_msg("r-amb"))
    assert ev.reason == "SUBMIT_AMBIGUOUS"

    client.venue_quotes = [{"id": "q-amb", "rfq_id": "r-amb"}]
    assert quoter.reconcile_pending_submits() == ["r-amb"]
    q = quoter.ledger.get_quote("q-amb")
    assert q is not None and q["state"] == "open"
    # The reconcile read satisfied the venue contract: the self filter was
    # on the wire for every quotes list call (an unfiltered call 403s here).
    assert client.quote_requests
    assert all(r["user_filter"] == "self" for r in client.quote_requests)
    assert q["collateral"] == pytest.approx(4.50)
    assert set(quoter.exposure.open_quotes) == {"q-amb"}
    assert quoter.exposure.pending_reconcile == {}
    assert quoter.exposure.committed() == pytest.approx(4.50)
    hits = [r for r in _rows(log_path) if r.get("event") == "SUBMIT_RECONCILED"]
    assert len(hits) == 1 and hits[0]["resolution"] == "FOUND" and hits[0]["quote_id"] == "q-amb"


def test_reconcile_not_found_releases_only_after_the_window(tmp_path):
    cell = {"t": NOW}
    decisions = {"r-amb": _canned_decision("r-amb", **_PROVEN_DECISION)}
    client = _AmbiguousClient(failure="conn")
    quoter, client, log_path = _make_quoter(
        tmp_path, client=client, decisions=decisions, balance_fn=lambda: 100.0,
        clock=lambda: cell["t"],
    )
    ev = quoter.on_rfq_created(_combo_msg("r-amb"))
    assert ev.reason == "SUBMIT_AMBIGUOUS"

    # Check 1: counted, but a single check never releases.
    assert quoter.reconcile_pending_submits() == []
    assert set(quoter.exposure.pending_reconcile) == {"r-amb"}
    # Check 2 only 30s after the first: the 60s span is not satisfied either.
    cell["t"] = NOW + 30.0
    assert quoter.reconcile_pending_submits() == []
    assert set(quoter.exposure.pending_reconcile) == {"r-amb"}
    # Check 3, 61s after the first check: window satisfied, headroom released.
    cell["t"] = NOW + 61.0
    assert quoter.reconcile_pending_submits() == ["r-amb"]
    assert quoter.exposure.pending_reconcile == {}
    assert quoter.exposure.committed() == pytest.approx(0.0)
    hits = [r for r in _rows(log_path) if r.get("event") == "SUBMIT_RECONCILED"]
    assert len(hits) == 1 and hits[0]["resolution"] == "NOT_FOUND_RELEASED"
    assert hits[0]["checks"] >= 2


def test_acceptance_racing_submit_is_buffered_and_confirmed_once(tmp_path):
    decisions = {"r1": _canned_decision("r1", **_PROVEN_DECISION)}
    client = _RaceClient()
    quoter, client, log_path = _make_quoter(
        tmp_path, client=client, decisions=decisions, balance_fn=lambda: 100.0
    )
    client.quoter = quoter
    ev = quoter.on_rfq_created(_combo_msg("r1"))
    assert ev.outcome == "QUOTED"
    # Inside the POST the acceptance found no ledger row: it was BUFFERED, and
    # pre-fix code returned IGNORED here and never confirmed at all.
    assert client.acceptance_result == "BUFFERED_EARLY_ACCEPTANCE"
    # After the POST returned and the row landed, the replay confirmed once.
    assert client.confirm_calls == [{"quote_id": "q-1", "rfq_id": "r1"}]
    assert quoter.ledger.get_quote("q-1")["state"] == "confirmed"
    assert set(quoter.exposure.open_quotes) == {"q-1"}
    assert quoter.exposure.committed() == pytest.approx(4.50)  # booked once, not twice
    early = [r for r in _rows(log_path) if r.get("event") == "QUOTE_ACCEPTED_EARLY"]
    assert len(early) == 1 and early[0]["outcome"] == "BUFFERED"
    # A duplicate acceptance delivery cannot confirm a second time.
    assert quoter.on_quote_accepted({"quote_id": "q-1", "rfq_id": "r1"}) == "IGNORED"
    assert len(client.confirm_calls) == 1


def test_acceptance_during_ambiguous_submit_confirms_after_reconcile(tmp_path):
    decisions = {"r1": _canned_decision("r1", **_PROVEN_DECISION)}
    client = _AmbiguousRaceClient()
    quoter, client, log_path = _make_quoter(
        tmp_path, client=client, decisions=decisions, balance_fn=lambda: 100.0
    )
    client.quoter = quoter
    ev = quoter.on_rfq_created(_combo_msg("r1"))
    assert ev.reason == "SUBMIT_AMBIGUOUS"
    assert client.confirm_calls == []  # no ledger row existed yet: nothing confirmed

    client.venue_quotes = [{"id": "q-amb", "rfq_id": "r1"}]
    assert quoter.reconcile_pending_submits() == ["r1"]
    # The reconcile wrote the row, converted the hold, and replayed the
    # buffered acceptance: exactly one confirm, exactly one booking.
    assert client.confirm_calls == [{"quote_id": "q-amb", "rfq_id": "r1"}]
    assert quoter.ledger.get_quote("q-amb")["state"] == "confirmed"
    assert set(quoter.exposure.open_quotes) == {"q-amb"}
    assert quoter.exposure.pending_reconcile == {}
    assert quoter.exposure.committed() == pytest.approx(4.50)


def test_hydration_restart_seeds_open_quote_and_claim(tmp_path):
    ledger = RFQLedger(":memory:")
    q1, _ = _manual_quoter(tmp_path, ledger=ledger, client=CountingClient(balance=100.0))
    q1.start()
    ev = q1.on_rfq_created(_combo_msg("r1"))
    assert ev.outcome == "QUOTED"  # q-1 at $4.50 in the shared ledger

    # Restart: a new quoter on the same ledger; the venue still lists q-1 open.
    client2 = _VenueClient(open_quotes=[
        {"id": "q-1", "rfq_id": "r1", "yes_bid": "0.0000", "no_bid": "0.5000"},
    ])
    q2, log2 = _manual_quoter(tmp_path, ledger=ledger, client=client2)
    q2.start()
    assert set(q2.exposure.open_quotes) == {"q-1"}
    assert q2.exposure.open_quotes["q-1"] == pytest.approx(4.50)
    assert q2.exposure.committed() == pytest.approx(4.50)
    # The claim set was seeded: the poll can never re-quote this RFQ.
    assert q2.submit_rfq_created(_combo_msg("r1")) is False
    rows = _rows(log2)
    assert any(r.get("event") == "HYDRATION" and r.get("open_quotes") == 1 for r in rows)
    # q1 and q2 share this log path (same tmp_path); q2's SESSION_START is last.
    start = [r for r in rows if r.get("event") == "SESSION_START"]
    assert start and start[-1]["hydration"]["open_quotes"] == 1


def test_hydration_fresh_ledger_reconstructs_and_releases_on_delete(tmp_path):
    # Host swap: fresh ledger, but the venue still holds our resting quote.
    ledger = RFQLedger(":memory:")
    client = _VenueClient(
        open_quotes=[{"id": "q-x", "rfq_id": "rfq-x", "yes_bid": "0.0000", "no_bid": "0.6000"}],
        open_rfqs=[{"id": "rfq-x", "contracts_fp": "7.50"}],
    )
    quoter, log_path = _manual_quoter(tmp_path, ledger=ledger, client=client)
    quoter.start()
    # Collateral reconstructed with the pricer's formula: 7.5 x max(0, 0.60).
    # It sits in hydrated_quotes, not open_quotes: _sync_open_exposure would
    # drop a ledger-less open quote at the first lifecycle event.
    assert set(quoter.exposure.hydrated_quotes) == {"q-x"}
    assert quoter.exposure.hydrated_quotes["q-x"] == pytest.approx(4.50)
    assert quoter.exposure.committed() == pytest.approx(4.50)
    assert quoter.submit_rfq_created(_combo_msg("rfq-x")) is False
    # rfq_deleted is the terminal venue event for a hydrated quote too.
    quoter.on_event("rfq_deleted", {"id": "rfq-x"})
    assert quoter.exposure.hydrated_quotes == {}
    assert quoter.exposure.committed() == pytest.approx(0.0)


def test_hydration_seeds_unsettled_fills_only(tmp_path):
    ledger = RFQLedger(":memory:")
    q1, _ = _manual_quoter(tmp_path, ledger=ledger, client=CountingClient(balance=100.0))
    q1.start()
    assert q1.on_rfq_created(_combo_msg("r1")).outcome == "QUOTED"
    assert q1.on_quote_accepted({"quote_id": "q-1", "rfq_id": "r1"}) == "CONFIRMED"
    assert q1.on_quote_executed({"quote_id": "q-1"}) == "FILLED"

    # Restart, market not yet settled at the venue: the fill's collateral seeds.
    q2, _ = _manual_quoter(tmp_path, ledger=ledger, client=_VenueClient())
    q2.start()
    assert set(q2.exposure.filled_unsettled) == {"q-1"}
    assert q2.exposure.committed() == pytest.approx(4.50)

    # Restart, market already settled: nothing seeds (the sweep owns it now).
    q3, _ = _manual_quoter(
        tmp_path, ledger=ledger,
        client=_VenueClient(settlements=[{"ticker": "KXMVE-r1", "market_result": "no"}]),
    )
    q3.start()
    assert q3.exposure.filled_unsettled == {}
    assert q3.exposure.committed() == pytest.approx(0.0)


def test_hydration_failure_refuses_start(tmp_path):
    ledger = RFQLedger(":memory:")
    quoter, log_path = _manual_quoter(
        tmp_path, ledger=ledger, client=_VenueClient(fail_quotes=True)
    )
    with pytest.raises(RuntimeError, match="hydration failed"):
        quoter.start()
    refused = [r for r in _rows(log_path) if r.get("event") == "SESSION_START_REFUSED"]
    assert len(refused) == 1 and refused[0]["reason"] == "HYDRATION_FAILED"


def test_hydration_reads_own_quotes_through_the_self_filter(tmp_path):
    # The venue's user_filter=self names the authenticated user server-side,
    # so hydration needs NO creator id from cfg, env, or a ledger bootstrap
    # (the machinery whose wrongly named creator_user_id parameter the venue
    # ignored, failing the Nov 27, 2026 host start closed). A ledger quote
    # the venue still lists open seeds at its recorded collateral, and every
    # list read carries the self filter.
    ledger = RFQLedger(":memory:")
    ledger.add_quote(
        quote_id="q-old", rfq_id="r-old", mode="live", kind="combo",
        market_ticker="KXMVE-r-old", held_side="no", yes_bid=0.0, no_bid=0.50,
        contracts=9.0, collateral=4.50, ev=0.10, p_yes_true=0.01, legs=(),
        ts_epoch=NOW,
    )
    client = _VenueClient(open_quotes=[
        {"id": "q-old", "rfq_id": "r-old", "yes_bid": "0.0000", "no_bid": "0.5000"},
    ])
    quoter, log_path = _manual_quoter(tmp_path, ledger=ledger, client=client)
    quoter.start()
    assert set(quoter.exposure.open_quotes) == {"q-old"}
    assert quoter.exposure.committed() == pytest.approx(4.50)
    assert client.quote_requests
    assert all(r["user_filter"] == "self" for r in client.quote_requests)


def test_reconcile_failed_venue_read_stays_parked(tmp_path):
    # Fail-closed twin of the hydration refusal: a venue read that FAILS
    # during reconcile leaves the ambiguous submit parked for the next sweep
    # (the reservation never releases on a guess), and the same sweep
    # resolves it once the read recovers.
    decisions = {"r-amb": _canned_decision("r-amb", **_PROVEN_DECISION)}
    client = _AmbiguousClient(failure="conn")
    quoter, client, log_path = _make_quoter(
        tmp_path, client=client, decisions=decisions, balance_fn=lambda: 100.0,
    )
    ev = quoter.on_rfq_created(_combo_msg("r-amb"))
    assert ev.reason == "SUBMIT_AMBIGUOUS"
    client.quotes_read_error = ConnectionError("venue unreachable")
    assert quoter.reconcile_pending_submits() == []
    assert set(quoter.exposure.pending_reconcile) == {"r-amb"}
    client.quotes_read_error = None
    client.venue_quotes = [{"id": "q-amb", "rfq_id": "r-amb"}]
    assert quoter.reconcile_pending_submits() == ["r-amb"]
    assert quoter.exposure.pending_reconcile == {}


def test_neon_defaults_and_config_validation():
    cfg = FillTestConfig()
    assert cfg.eval_workers == 4
    assert cfg.queue_max_age_sec == pytest.approx(20.0)
    assert cfg.submit_max_age_sec == pytest.approx(25.0)
    with pytest.raises(ValueError):
        FillTestConfig(submit_max_age_sec=0.0)
    with pytest.raises(ValueError):
        FillTestConfig(reconcile_min_checks=0)
    with pytest.raises(ValueError):
        FillTestConfig(reconcile_min_span_sec=-1.0)


def test_stale_at_submit_skip(tmp_path):
    decisions = {"r-old": _canned_decision("r-old", **_PROVEN_DECISION)}
    quoter, client, log_path = _make_quoter(
        tmp_path, decisions=decisions, balance_fn=lambda: 100.0
    )
    msg = _combo_msg("r-old")
    msg["created_ts"] = _iso(NOW - 30.0)  # past the 25s submit ceiling at the POST point
    ev = quoter.on_rfq_created(msg)
    assert ev.outcome == "SKIPPED" and ev.reason == "REJ_RFQ_STALE_SUBMIT"
    assert client.create_calls == []
    assert quoter.exposure.reservations == {}
    assert quoter.exposure.committed() == pytest.approx(0.0)
    hits = [r for r in _rows(log_path) if r.get("reason") == "REJ_RFQ_STALE_SUBMIT"]
    assert len(hits) == 1
    assert hits[0]["rfq_age_at_submit_sec"] == pytest.approx(30.0)
    assert hits[0]["queue_wait_sec"] == pytest.approx(0.0)


def test_runner_pins_blas_thread_env(monkeypatch):
    import importlib
    import os

    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        monkeypatch.delenv(var, raising=False)
    import scripts.kalshi_rfq_fill_test as runner

    importlib.reload(runner)
    for var in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
        assert os.environ[var] == "1"


def test_sweep_and_sync_never_touch_reservations_pending_or_open(tmp_path):
    decisions = {rid: _canned_decision(rid, **_PROVEN_DECISION)
                 for rid in ("r-fill", "r-open", "r-pend")}
    client = _AmbiguousClient(failure="ok")
    quoter, client, log_path = _make_quoter(
        tmp_path, client=client, decisions=decisions, balance_fn=lambda: 100.0
    )
    assert quoter.on_rfq_created(_combo_msg("r-fill")).outcome == "QUOTED"  # q-1
    assert quoter.on_quote_accepted({"quote_id": "q-1", "rfq_id": "r-fill"}) == "CONFIRMED"
    assert quoter.on_quote_executed({"quote_id": "q-1"}) == "FILLED"
    assert quoter.on_rfq_created(_combo_msg("r-open")).outcome == "QUOTED"  # q-2
    client.failure = "conn"
    ev = quoter.on_rfq_created(_combo_msg("r-pend"))
    assert ev.reason == "SUBMIT_AMBIGUOUS"
    client.failure = "ok"
    quoter.exposure.reserve("r-held", 3.25)

    # The exposure sync that runs on every acceptance keeps the fresh open quote.
    quoter._sync_open_exposure()
    assert set(quoter.exposure.open_quotes) == {"q-2"}

    settled = quoter.sweep_settlements([{"ticker": "KXMVE-r-fill", "market_result": "no"}])
    assert settled == ["q-1"]
    # ONLY the filled quote's collateral moved; every other bucket is untouched.
    assert quoter.exposure.filled_unsettled == {}
    assert set(quoter.exposure.open_quotes) == {"q-2"}
    assert set(quoter.exposure.pending_reconcile) == {"r-pend"}
    assert quoter.exposure.pending_reconcile["r-pend"] == pytest.approx(4.50)
    assert quoter.exposure.reservations == {"r-held": 3.25}
    assert quoter.exposure.committed() == pytest.approx(4.50 + 4.50 + 3.25)


# ------------------------------------- thin pricing (Luc, Nov 27, 2026)
# The live caps_only_test path re-derives the submitted NO price off the
# decision's conservative fair (1 - p_yes_cons) at the TAIL-AWARE shade
# schedule (RUL-20261127b), replacing ONLY the shared pricer's demanded edge.
# cfg.thin_shade_cents is the schedule's mid-band anchor (default 1.0): fair
# NO < 86c shades anchor+1, 86-92c shades the anchor, 93c+ shades anchor-1
# only when the copula joint beats the independent-legs product (else the
# anchor). The bar price is shadow-logged (bar_price_cents) and the applied
# shade + band ride every quote record (thin_shade_cents / thin_band) so
# fills grade thin-vs-bar. Kelly mode (the paper/evidence path) keeps the
# bar price byte-for-byte.
#
# Fixture arithmetic: the canned builder sets p_yes_cons = p_yes_true + 0.02.
# With p_yes_true = 0.10, fair_NO = 0.88 (MID band); the k=2 bar (3.5c
# demanded edge) is floor_to_tick(0.88 - 0.035) = 0.84 and the thin price is
# floor_to_tick(0.88 - 0.01) = 0.87.


def test_thin_pricing_tier_a_price_is_fair_minus_shade(tmp_path):
    decisions = {"r-thin": _canned_decision("r-thin", no_bid=0.84, p_yes_true=0.10,
                                            contracts=5.0, collateral=4.20)}
    quoter, client, log_path = _make_quoter(
        tmp_path, decisions=decisions, balance_fn=lambda: 100.0,
        cfg=FillTestConfig(sizing_mode="caps_only_test"),
    )
    ev = quoter.on_rfq_created(_combo_msg("r-thin"))
    assert ev.outcome == "QUOTED" and ev.tier == "A"
    # The POST carries the thin price, not the bar price.
    assert client.create_calls[0]["no_bid_fp"] == "0.8700"
    q = quoter.ledger.get_quote("q-1")
    assert q["no_bid"] == pytest.approx(0.87)
    assert q["collateral"] == pytest.approx(5.0 * 0.87)
    quoted = [r for r in _rows(log_path) if r.get("event") == "QUOTED"]
    assert len(quoted) == 1
    assert quoted[0]["price_cents"] == pytest.approx(87.0)
    assert quoted[0]["bar_price_cents"] == pytest.approx(84.0)
    assert quoted[0]["thin_shade_cents"] == pytest.approx(1.0)
    assert quoted[0]["thin_band"] == "mid"


def test_thin_pricing_tier_b_applies_on_bounded_fair(tmp_path):
    # Tier B (2 unpriced legs): the strict p-bar_u = 1.0 bound lives inside
    # p_yes_cons and is NOT loosened; the thin shade replaces the k=4 bar
    # (6c) on top of that same bounded fair: floor_to_tick(0.88 - 0.01) = 0.87.
    decisions = {"r-thinb": _canned_decision("r-thinb", no_bid=0.82, p_yes_true=0.10,
                                             contracts=5.0, collateral=4.10, n_unpriced=2)}
    quoter, client, log_path = _make_quoter(
        tmp_path, decisions=decisions, balance_fn=lambda: 100.0,
        cfg=FillTestConfig(sizing_mode="caps_only_test"),
    )
    ev = quoter.on_rfq_created(_combo_msg("r-thinb"))
    assert ev.outcome == "QUOTED" and ev.tier == "B"
    assert client.create_calls[0]["no_bid_fp"] == "0.8700"
    quoted = [r for r in _rows(log_path) if r.get("event") == "QUOTED"]
    assert len(quoted) == 1
    assert quoted[0]["price_cents"] == pytest.approx(87.0)
    assert quoted[0]["bar_price_cents"] == pytest.approx(82.0)
    assert quoted[0]["thin_shade_cents"] == pytest.approx(1.0)
    assert quoted[0]["thin_band"] == "mid"


def test_thin_pricing_custom_shade_and_tick_flooring(tmp_path):
    decisions = {"r-shade": _canned_decision("r-shade", no_bid=0.84, p_yes_true=0.10,
                                             contracts=5.0, collateral=4.20)}
    quoter, client, log_path = _make_quoter(
        tmp_path, decisions=decisions, balance_fn=lambda: 100.0,
        cfg=FillTestConfig(sizing_mode="caps_only_test", thin_shade_cents=2.5),
    )
    ev = quoter.on_rfq_created(_combo_msg("r-shade"))
    assert ev.outcome == "QUOTED"
    # floor_to_tick(0.88 - 0.025) = floor_to_tick(0.855) = 0.85: the shade is
    # exact, the tick flooring rounds DOWN (the safe direction), as the bar
    # derivation does.
    assert client.create_calls[0]["no_bid_fp"] == "0.8500"
    quoted = [r for r in _rows(log_path) if r.get("event") == "QUOTED"]
    assert quoted[0]["price_cents"] == pytest.approx(85.0)
    assert quoted[0]["thin_shade_cents"] == pytest.approx(2.5)
    assert quoted[0]["thin_band"] == "mid"


def test_thin_pricing_cash_denominated_recomputes_contracts(tmp_path):
    # Cash RFQ: the requester's $5 buys YES at (1 - no_bid); at the thinner
    # price that is MORE contracts, recomputed with the pricer's floor+1
    # formula at the SUBMITTED price. fair_NO = 1 - 0.42 = 0.58 (LOW band,
    # shade = anchor + 1 = 2c), thin 0.56, contracts = floor(5 / 0.44) + 1 =
    # 12 (bar: floor(5 / 0.46) + 1 = 11).
    decisions = {"r-cash": _canned_decision("r-cash", no_bid=0.54, p_yes_true=0.40,
                                            contracts=11.0, collateral=5.94)}
    quoter, client, log_path = _make_quoter(
        tmp_path, decisions=decisions, balance_fn=lambda: 100.0,
        cfg=FillTestConfig(sizing_mode="caps_only_test"),
    )
    msg = _combo_msg("r-cash", contracts_fp="0.00", target_cost_dollars="5.0000")
    ev = quoter.on_rfq_created(msg)
    assert ev.outcome == "QUOTED"
    assert client.create_calls[0]["no_bid_fp"] == "0.5600"
    q = quoter.ledger.get_quote("q-1")
    assert q["contracts"] == pytest.approx(12.0)
    assert q["collateral"] == pytest.approx(12.0 * 0.56)
    quoted = [r for r in _rows(log_path) if r.get("event") == "QUOTED"]
    assert quoted[0]["price_cents"] == pytest.approx(56.0)
    assert quoted[0]["bar_price_cents"] == pytest.approx(54.0)
    assert quoted[0]["thin_shade_cents"] == pytest.approx(2.0)
    assert quoted[0]["thin_band"] == "low"


def test_thin_pricing_kelly_mode_keeps_bar_price(tmp_path):
    decisions = {"r-kelly": _canned_decision("r-kelly", no_bid=0.84, p_yes_true=0.10,
                                             contracts=5.0, collateral=4.20)}
    quoter, client, log_path = _make_quoter(
        tmp_path, decisions=decisions, balance_fn=lambda: 100.0,
    )
    ev = quoter.on_rfq_created(_combo_msg("r-kelly"))
    assert ev.outcome == "QUOTED"
    assert client.create_calls[0]["no_bid_fp"] == "0.8400"
    quoted = [r for r in _rows(log_path) if r.get("event") == "QUOTED"]
    assert len(quoted) == 1
    assert quoted[0]["price_cents"] == pytest.approx(84.0)
    assert quoted[0]["bar_price_cents"] == pytest.approx(84.0)
    assert quoted[0]["thin_shade_cents"] is None
    assert quoted[0]["thin_band"] is None
    start = [r for r in _rows(log_path) if r.get("event") == "SESSION_START"]
    assert start and start[-1]["thin_shade_cents"] is None
    assert start[-1]["thin_schedule_cents"] is None


def test_thin_pricing_caps_enforced_at_thin_collateral(tmp_path):
    # Caps bind at the SUBMITTED (thin) price's collateral. Tier B: bar
    # collateral 11.7 x 0.82 = 9.59 fits the $10 Tier B cap; the thin
    # collateral 11.7 x 0.87 = 10.18 does not, so the fire skips
    # PER_QUOTE_CAP and the evaluation names the $10 cap it enforced.
    decisions = {"r-capb": _canned_decision("r-capb", no_bid=0.82, p_yes_true=0.10,
                                            contracts=11.7, collateral=9.59, n_unpriced=2)}
    quoter, client, log_path = _make_quoter(
        tmp_path, decisions=decisions, balance_fn=lambda: 100.0,
        cfg=FillTestConfig(sizing_mode="caps_only_test"),
    )
    ev = quoter.on_rfq_created(_combo_msg("r-capb"))
    assert ev.outcome == "SKIPPED" and ev.reason == "PER_QUOTE_CAP"
    assert ev.per_quote_cap == pytest.approx(10.0)
    assert client.create_calls == []
    # The same size as Tier A is admitted under the raised $40 Tier A cap:
    # thin collateral 11.7 x 0.87 = 10.18 posts at the thin price.
    decisions_a = {"r-capa": _canned_decision("r-capa", no_bid=0.84, p_yes_true=0.10,
                                              contracts=11.7, collateral=9.83)}
    da = tmp_path / "tiera"
    da.mkdir()
    quoter_a, client_a, _ = _make_quoter(
        da, decisions=decisions_a, balance_fn=lambda: 100.0,
        cfg=FillTestConfig(sizing_mode="caps_only_test"),
    )
    ev_a = quoter_a.on_rfq_created(_combo_msg("r-capa"))
    assert ev_a.outcome == "QUOTED" and ev_a.per_quote_cap == pytest.approx(40.0)
    assert client_a.create_calls[0]["no_bid_fp"] == "0.8700"


def test_thin_pricing_aggregate_cap_at_thin_collateral(tmp_path):
    decisions = {rid: _canned_decision(rid, no_bid=0.84, p_yes_true=0.10,
                                       contracts=5.0, collateral=4.20)
                 for rid in ("r-a1", "r-a2")}
    quoter, client, log_path = _make_quoter(
        tmp_path, decisions=decisions, balance_fn=lambda: 100.0,
        cfg=FillTestConfig(sizing_mode="caps_only_test", aggregate_cap_abs=5.00),
    )
    # Each fire books 5 x 0.87 = 4.35 of thin collateral: one fits the $5
    # aggregate, the second sees $0.65 of headroom.
    assert quoter.on_rfq_created(_combo_msg("r-a1")).outcome == "QUOTED"
    ev2 = quoter.on_rfq_created(_combo_msg("r-a2"))
    assert ev2.outcome == "SKIPPED" and ev2.reason == "AGGREGATE_CAP"
    assert len(client.create_calls) == 1
    assert quoter.exposure.committed() == pytest.approx(4.35)


def test_thin_pricing_submit_error_carries_shadow_fields(tmp_path):
    decisions = {"r-err": _canned_decision("r-err", no_bid=0.84, p_yes_true=0.10,
                                           contracts=5.0, collateral=4.20)}
    client = _AmbiguousClient(failure="http409")
    quoter, client, log_path = _make_quoter(
        tmp_path, client=client, decisions=decisions, balance_fn=lambda: 100.0,
        cfg=FillTestConfig(sizing_mode="caps_only_test"),
    )
    ev = quoter.on_rfq_created(_combo_msg("r-err"))
    assert ev.outcome == "SKIPPED" and ev.reason == "SUBMIT_ERROR"
    # The attempted POST itself carried the thin price.
    assert client.create_calls[0]["no_bid_fp"] == "0.8700"
    hits = [r for r in _rows(log_path) if r.get("event") == "SUBMIT_ERROR"]
    assert len(hits) == 1
    assert hits[0]["price_cents"] == pytest.approx(87.0)
    assert hits[0]["bar_price_cents"] == pytest.approx(84.0)
    assert hits[0]["thin_shade_cents"] == pytest.approx(1.0)
    assert hits[0]["thin_band"] == "mid"


def test_thin_shade_startup_refusal_and_session_log(tmp_path):
    # Every schedule value must sit in [0, 5]: anchor 0 puts the tail-corr
    # band at -1 (paying through fair), anchor 5 puts the low band at 6 (not
    # thin), negative and 6 are worse. All refused at live startup,
    # fail-closed, like the caps refusal -- a SESSION_START_REFUSED record,
    # then the raise.
    for i, bad in enumerate((0.0, -1.0, 5.0, 6.0)):
        d = tmp_path / f"bad{i}"
        d.mkdir()
        with pytest.raises(RuntimeError):
            _make_quoter(d, cfg=FillTestConfig(sizing_mode="caps_only_test",
                                               thin_shade_cents=bad))
        rows = [json.loads(line) for line in (d / "decisions.jsonl").read_text(encoding="ascii").splitlines()]
        assert any(
            r.get("event") == "SESSION_START_REFUSED" and r.get("reason") == "THIN_SHADE_INVALID"
            for r in rows
        )
    # The upper boundary anchor 4.0 is allowed (its low band is exactly 5c),
    # and the anchor + full schedule land on SESSION_START.
    d4 = tmp_path / "ok4"
    d4.mkdir()
    _, _, log4 = _make_quoter(d4, cfg=FillTestConfig(sizing_mode="caps_only_test",
                                                    thin_shade_cents=4.0))
    start4 = [r for r in _rows(log4) if r.get("event") == "SESSION_START"]
    assert start4 and start4[-1]["thin_shade_cents"] == pytest.approx(4.0)
    assert start4[-1]["thin_schedule_cents"] == {
        "low": 5.0, "mid": 4.0, "tail_corr": 3.0, "tail": 4.0}
    # Default anchor 1.0: schedule is the ratified 2 / 1 / 0 / 1.
    dd = tmp_path / "okd"
    dd.mkdir()
    _, _, logd = _make_quoter(dd, cfg=FillTestConfig(sizing_mode="caps_only_test"))
    startd = [r for r in _rows(logd) if r.get("event") == "SESSION_START"]
    assert startd and startd[-1]["thin_shade_cents"] == pytest.approx(1.0)
    assert startd[-1]["thin_schedule_cents"] == {
        "low": 2.0, "mid": 1.0, "tail_corr": 0.0, "tail": 1.0}
    assert startd[-1]["quote_ttl_sec"] == pytest.approx(300.0)


def test_runner_thin_shade_flag():
    from scripts.kalshi_rfq_fill_test import build_parser

    ap = build_parser()
    assert ap.parse_args(["live"]).thin_shade_cents == pytest.approx(1.0)
    assert ap.parse_args(["live", "--thin-shade-cents", "2.5"]).thin_shade_cents == pytest.approx(2.5)
    assert ap.parse_args(["live"]).quote_ttl_sec == pytest.approx(300.0)
    assert ap.parse_args(["live", "--quote-ttl-sec", "45"]).quote_ttl_sec == pytest.approx(45.0)
    assert ap.parse_args(["live"]).tier_a_per_quote_cap == pytest.approx(40.0)
    assert ap.parse_args(["live", "--tier-a-per-quote-cap", "25"]).tier_a_per_quote_cap == pytest.approx(25.0)
    assert ap.parse_args(["live"]).aggregate_cap == pytest.approx(100.0)
    assert ap.parse_args(["live", "--aggregate-cap", "271"]).aggregate_cap == pytest.approx(271.0)


def test_thin_schedule_bands(tmp_path):
    # The schedule (RUL-20261127b) at the default anchor 1.0, keyed on the
    # fair NO price in cents (p_yes_cons = p_yes_true + 0.02 in the canned
    # builder). Bar prices are the k=2 derivation on the same fair
    # (floor_to_tick(fair - 0.035)); each case pins the submitted price, the
    # applied shade, and the band on the QUOTED record.
    #   rid, p_yes_true, leg_p, bar, expected_fp, shade, band
    cases = [
        ("r-low", 0.30, None, 0.64, "0.6600", 2.0, "low"),          # fair 68c
        ("r-low85", 0.13, None, 0.81, "0.8300", 2.0, "low"),        # fair 85c: low-band edge
        ("r-mid86", 0.12, None, 0.82, "0.8500", 1.0, "mid"),        # fair 86c: mid-band edge
        ("r-tailcorr", 0.05, 0.2, 0.89, "0.9300", 0.0, "tail_corr"),  # fair 93c, joint .05 > .2*.2
        ("r-tailflat", 0.03, 0.2, 0.91, "0.9400", 1.0, "tail"),     # fair 95c, joint .03 < .2*.2
    ]
    for i, (rid, p_true, leg_p, bar, fp, shade, band) in enumerate(cases):
        d = tmp_path / f"band{i}"
        d.mkdir()
        decision = _canned_decision(rid, no_bid=bar, p_yes_true=p_true,
                                    contracts=5.0, collateral=5.0 * bar)
        if leg_p is not None:
            from dataclasses import replace as _repl

            decision = _repl(decision, legs=tuple({**leg, "p_leg": leg_p} for leg in decision.legs))
        quoter, client, log_path = _make_quoter(
            d, decisions={rid: decision}, balance_fn=lambda: 100.0,
            cfg=FillTestConfig(sizing_mode="caps_only_test"),
        )
        ev = quoter.on_rfq_created(_combo_msg(rid))
        assert ev.outcome == "QUOTED", (rid, ev)
        assert client.create_calls[0]["no_bid_fp"] == fp, rid
        quoted = [r for r in _rows(log_path) if r.get("event") == "QUOTED"]
        assert len(quoted) == 1
        assert quoted[0]["price_cents"] == pytest.approx(float(fp) * 100.0), rid
        assert quoted[0]["bar_price_cents"] == pytest.approx(bar * 100.0), rid
        assert quoted[0]["thin_shade_cents"] == pytest.approx(shade), rid
        assert quoted[0]["thin_band"] == band, rid


# --------------------------- resting-quote TTL (RUL-20261127b)
# An unaccepted quote is venue-cancelled at cfg.quote_ttl_sec so its
# collateral recycles; the exposure release happens ONLY on a confirmed
# delete_quote. Confirmed quotes (the 3s confirm path owns them) are never
# TTL-cancelled.


def test_quote_ttl_cancels_expired_and_recycles_collateral(tmp_path):
    decisions = {"r-ttl": _canned_decision("r-ttl", no_bid=0.84, p_yes_true=0.10,
                                           contracts=5.0, collateral=4.20)}
    t = [NOW]
    quoter, client, log_path = _make_quoter(
        tmp_path, decisions=decisions, balance_fn=lambda: 100.0,
        cfg=FillTestConfig(sizing_mode="caps_only_test", quote_ttl_sec=60.0), clock=lambda: t[0],
    )
    ev = quoter.on_rfq_created(_combo_msg("r-ttl"))
    assert ev.outcome == "QUOTED"
    assert quoter.exposure.committed() == pytest.approx(4.35)
    # Inside the TTL: nothing is cancelled.
    t[0] += 30.0
    assert quoter.cancel_expired_quotes() == 0
    assert client.delete_calls == []
    # Past the TTL (age 61s): venue cancel, ledger state, exposure release,
    # and the QUOTE_TTL_CANCELLED record.
    t[0] += 31.0
    assert quoter.cancel_expired_quotes() == 1
    assert client.delete_calls == ["q-1"]
    assert quoter.ledger.get_quote("q-1")["state"] == "cancelled"
    assert quoter.exposure.committed() == pytest.approx(0.0)
    hits = [r for r in _rows(log_path) if r.get("event") == "QUOTE_TTL_CANCELLED"]
    assert len(hits) == 1 and hits[0]["quote_id"] == "q-1"
    assert hits[0]["age_sec"] == pytest.approx(61.0)
    assert hits[0]["collateral"] == pytest.approx(4.35)
    # Idempotent: a second sweep finds nothing open.
    assert quoter.cancel_expired_quotes() == 0


def test_quote_ttl_failed_delete_keeps_hold(tmp_path):
    class _DeleteFailClient(CountingClient):
        def delete_quote(self, quote_id: str) -> dict:
            raise RuntimeError("venue unreachable")

    decisions = {"r-ttlf": _canned_decision("r-ttlf", no_bid=0.84, p_yes_true=0.10,
                                            contracts=5.0, collateral=4.20)}
    t = [NOW]
    quoter, client, log_path = _make_quoter(
        tmp_path, client=_DeleteFailClient(), decisions=decisions, balance_fn=lambda: 100.0,
        cfg=FillTestConfig(sizing_mode="caps_only_test"), clock=lambda: t[0],
    )
    assert quoter.on_rfq_created(_combo_msg("r-ttlf")).outcome == "QUOTED"
    t[0] += 3600.0
    # Not venue-confirmed: the quote and its hold stay exactly as they were.
    assert quoter.cancel_expired_quotes() == 0
    assert quoter.ledger.get_quote("q-1")["state"] == "open"
    assert quoter.exposure.committed() == pytest.approx(4.35)
    assert [r for r in _rows(log_path) if r.get("event") == "QUOTE_TTL_CANCELLED"] == []


def test_quote_ttl_never_cancels_confirmed_quotes(tmp_path):
    decisions = {"r-ttlc": _canned_decision("r-ttlc", no_bid=0.84, p_yes_true=0.10,
                                            contracts=5.0, collateral=4.20)}
    t = [NOW]
    quoter, client, log_path = _make_quoter(
        tmp_path, decisions=decisions, balance_fn=lambda: 100.0,
        cfg=FillTestConfig(sizing_mode="caps_only_test"), clock=lambda: t[0],
    )
    assert quoter.on_rfq_created(_combo_msg("r-ttlc")).outcome == "QUOTED"
    quoter.ledger.set_state("q-1", "confirmed")
    t[0] += 3600.0
    assert quoter.cancel_expired_quotes() == 0
    assert client.delete_calls == []
    assert quoter.ledger.get_quote("q-1")["state"] == "confirmed"


# --------------------------- wedge fix (Nov 27, 2026 root-cause memo)
# Kalshi purges a quote when its RFQ dies, so the TTL sweep's DELETE against
# a purged quote answers the venue's not_found error. Before the fix that
# 404 was swallowed like any failure: 15 of 17 landed quotes wedged "open"
# forever and pinned $99.96 of the $100 aggregate cap. A not_found IS venue
# confirmation the quote is gone (expire + release + log); every other
# delete failure still fails closed, now logged. The reconcile sweep is the
# backstop: a ledger-open quote absent from the venue's own open-quotes
# list on two consecutive checks is released the same way.

_NOT_FOUND_BODY = '{"error": {"code": "not_found", "message": "quote not found"}}'


class _DeleteNotFoundClient(CountingClient):
    """The venue purged our quote with its RFQ: DELETE answers 404 not_found."""

    def delete_quote(self, quote_id: str) -> dict:
        self.delete_calls.append(quote_id)
        raise KalshiAPIError(404, _NOT_FOUND_BODY, "DELETE", f"/communications/quotes/{quote_id}")


class _Delete500Client(CountingClient):
    def delete_quote(self, quote_id: str) -> dict:
        self.delete_calls.append(quote_id)
        raise KalshiAPIError(500, '{"error": {"code": "internal_error", "message": "boom"}}',
                             "DELETE", f"/communications/quotes/{quote_id}")


def test_quote_ttl_delete_not_found_releases_hold(tmp_path):
    # The wedge reproduction: quote lands, its RFQ dies, the venue purges
    # the quote, and the TTL sweep's delete answers 404 not_found.
    decisions = {"r-wedge": _canned_decision("r-wedge", no_bid=0.84, p_yes_true=0.10,
                                             contracts=5.0, collateral=4.20)}
    t = [NOW]
    quoter, client, log_path = _make_quoter(
        tmp_path, client=_DeleteNotFoundClient(), decisions=decisions, balance_fn=lambda: 100.0,
        cfg=FillTestConfig(sizing_mode="caps_only_test"), clock=lambda: t[0],
    )
    assert quoter.on_rfq_created(_combo_msg("r-wedge")).outcome == "QUOTED"
    assert quoter.exposure.committed() == pytest.approx(4.35)
    t[0] += 3600.0
    # Venue-confirmed gone: the row expires, the aggregate book returns to
    # zero, and the release is on the decision log.
    assert quoter.cancel_expired_quotes() == 1
    assert client.delete_calls == ["q-1"]
    assert quoter.ledger.get_quote("q-1")["state"] == "expired"
    assert quoter.exposure.committed() == pytest.approx(0.0)
    hits = [r for r in _rows(log_path) if r.get("event") == "QUOTE_EXPIRED_VENUE_GONE"]
    assert len(hits) == 1 and hits[0]["quote_id"] == "q-1"
    assert hits[0]["reason"] == "DELETE_NOT_FOUND"
    assert hits[0]["collateral"] == pytest.approx(4.35)
    assert hits[0]["committed_after"] == pytest.approx(0.0)
    # Idempotent: the expired row is never swept again.
    assert quoter.cancel_expired_quotes() == 0
    assert client.delete_calls == ["q-1"]


def test_quote_ttl_delete_500_keeps_hold_and_logs(tmp_path):
    decisions = {"r-ttl500": _canned_decision("r-ttl500", no_bid=0.84, p_yes_true=0.10,
                                              contracts=5.0, collateral=4.20)}
    t = [NOW]
    quoter, client, log_path = _make_quoter(
        tmp_path, client=_Delete500Client(), decisions=decisions, balance_fn=lambda: 100.0,
        cfg=FillTestConfig(sizing_mode="caps_only_test"), clock=lambda: t[0],
    )
    assert quoter.on_rfq_created(_combo_msg("r-ttl500")).outcome == "QUOTED"
    t[0] += 3600.0
    # A 5xx says nothing about the quote's existence: hold NOT released,
    # state untouched -- but the failure is logged, never silent.
    assert quoter.cancel_expired_quotes() == 0
    assert quoter.ledger.get_quote("q-1")["state"] == "open"
    assert quoter.exposure.committed() == pytest.approx(4.35)
    hits = [r for r in _rows(log_path) if r.get("event") == "QUOTE_TTL_DELETE_FAILED"]
    assert len(hits) == 1 and hits[0]["quote_id"] == "q-1"
    assert "500" in hits[0]["error"]
    assert [r for r in _rows(log_path) if r.get("event") == "QUOTE_EXPIRED_VENUE_GONE"] == []


def test_reconcile_open_quotes_absent_twice_releases(tmp_path):
    # The venue's open-quotes list never contains our landed quote (its RFQ
    # died and the quote was purged before the TTL ever came due).
    decisions = {"r-rec": _canned_decision("r-rec", no_bid=0.84, p_yes_true=0.10,
                                           contracts=5.0, collateral=4.20)}
    quoter, client, log_path = _make_quoter(
        tmp_path, client=_VenueClient(open_quotes=[]), decisions=decisions,
        balance_fn=lambda: 100.0, cfg=FillTestConfig(sizing_mode="caps_only_test"),
    )
    assert quoter.on_rfq_created(_combo_msg("r-rec")).outcome == "QUOTED"
    assert quoter.exposure.committed() == pytest.approx(4.35)
    # Absent once: still held, still open.
    assert quoter.reconcile_open_quotes() == []
    assert quoter.ledger.get_quote("q-1")["state"] == "open"
    assert quoter.exposure.committed() == pytest.approx(4.35)
    # Absent twice in a row: expired, released, logged.
    assert quoter.reconcile_open_quotes() == ["q-1"]
    assert quoter.ledger.get_quote("q-1")["state"] == "expired"
    assert quoter.exposure.committed() == pytest.approx(0.0)
    hits = [r for r in _rows(log_path) if r.get("event") == "QUOTE_EXPIRED_VENUE_GONE"]
    assert len(hits) == 1 and hits[0]["quote_id"] == "q-1"
    assert hits[0]["reason"] == "RECONCILE_ABSENT" and hits[0]["checks"] == 2
    assert hits[0]["committed_after"] == pytest.approx(0.0)


def test_reconcile_open_quotes_present_or_unreadable_never_releases(tmp_path):
    decisions = {"r-recp": _canned_decision("r-recp", no_bid=0.84, p_yes_true=0.10,
                                            contracts=5.0, collateral=4.20)}
    client = _VenueClient(open_quotes=[])
    quoter, client, log_path = _make_quoter(
        tmp_path, client=client, decisions=decisions,
        balance_fn=lambda: 100.0, cfg=FillTestConfig(sizing_mode="caps_only_test"),
    )
    assert quoter.on_rfq_created(_combo_msg("r-recp")).outcome == "QUOTED"
    # One absence, then the venue lists the quote again: the consecutive
    # count resets, so a later single absence still cannot release it.
    assert quoter.reconcile_open_quotes() == []
    client._open_quotes = [{"id": "q-1", "rfq_id": "r-recp"}]
    assert quoter.reconcile_open_quotes() == []
    client._open_quotes = []
    assert quoter.reconcile_open_quotes() == []
    assert quoter.ledger.get_quote("q-1")["state"] == "open"
    assert quoter.exposure.committed() == pytest.approx(4.35)
    # A failed venue read is no evidence: it neither releases nor advances
    # the count, so the next successful absence is only the second one.
    client._fail_quotes = True
    assert quoter.reconcile_open_quotes() == []
    assert quoter.ledger.get_quote("q-1")["state"] == "open"
    client._fail_quotes = False
    assert quoter.reconcile_open_quotes() == ["q-1"]
    assert quoter.ledger.get_quote("q-1")["state"] == "expired"
    assert quoter.exposure.committed() == pytest.approx(0.0)


# ------------------------------------------------- Nov 28, 2026 wedge fix: flag cache, liveness

def test_gcs_flag_source_caches_reads():
    clock = [1000.0]
    probes = []
    state = {"stop": False}

    def exists_fn(key):
        probes.append(key)
        return (not state["stop"]) if key.endswith("/ENABLE") else state["stop"]

    src = GcsFlagSource(exists_fn=exists_fn, clock=lambda: clock[0])
    assert src.flags() == (True, False, True)
    assert len(probes) == 2
    # Within the TTL the cached read is served: no new probes, even across callers.
    clock[0] += 10.0
    assert src.flags() == (True, False, True)
    assert len(probes) == 2
    # Past the TTL a refresh sees the STOP object appear.
    state["stop"] = True
    clock[0] += 15.0
    assert src.flags() == (False, True, True)
    assert len(probes) == 4


def test_gcs_flag_source_error_fails_closed_and_caches_briefly():
    clock = [2000.0]
    calls = [0]

    def boom(key):
        calls[0] += 1
        raise RuntimeError("gcs down")

    src = GcsFlagSource(exists_fn=boom, clock=lambda: clock[0])
    assert src.flags() == (False, True, False)
    assert calls[0] == 1  # the ENABLE probe raises; the STOP probe never runs
    # The failure is cached for the short error TTL: no per-evaluation retry storm.
    clock[0] += 2.0
    assert src.flags() == (False, True, False)
    assert calls[0] == 1
    # Past the error TTL the source probes again (and still fails closed).
    clock[0] += 10.0
    assert src.flags() == (False, True, False)
    assert calls[0] == 2


def test_decision_log_liveness_counters(tmp_path):
    log = DecisionLog(path=tmp_path / "d.jsonl")
    assert log.records_written == 0 and log.last_record_ts is None
    log.record({"event": "EVALUATION", "ts": 111.0})
    log.record({"event": "HEARTBEAT", "ts": 222.0})
    assert log.records_written == 2
    assert log.last_record_ts == 222.0


def test_pool_liveness_stats_advance(tmp_path):
    cfg = FillTestConfig(sizing_mode="caps_only_test", eval_workers=2)
    book = InMemoryFairBook(clock=lambda: NOW)
    pricer = StubPricer(book, {})
    pricer.default_decision = _canned_decision(
        no_bid=0.48, p_yes_true=0.46, contracts=9.0, collateral=4.32
    )
    quoter, client, _ = _pool_quoter(tmp_path, cfg=cfg, pricer=pricer)
    try:
        before = quoter.liveness_stats()
        assert before["pending_evals"] == 0 and before["evaluations_completed"] == 0
        assert before["last_evaluation_ts"] is None
        assert quoter.submit_rfq_created(_pool_msg("live-1")) is True
        assert quoter.wait_for_eval_idle(timeout=30.0)
        after = quoter.liveness_stats()
        assert after["pending_evals"] == 0
        assert after["evaluations_completed"] >= 1
        assert after["last_evaluation_ts"] is not None
    finally:
        quoter.stop_eval_pool()


def test_liveness_watchdog_fires_only_on_pending_and_stale():
    from scripts.kalshi_rfq_fill_test import LivenessWatchdog

    class _FakeQuoter:
        def __init__(self, pending, last):
            self._stats = {"pending_evals": pending, "evaluations_completed": 0,
                           "last_evaluation_ts": last, "eval_queue_depth": pending}

        def liveness_stats(self):
            return dict(self._stats)

    exits = []
    # Pending work, last completion 1000s ago, stale bound 600s: wedged.
    wd = LivenessWatchdog(_FakeQuoter(3, 500.0), stale_sec=600.0,
                          exit_fn=exits.append, clock=lambda: 2000.0)
    wd.start()
    try:
        assert wd.check_once(now=2000.0) is True
    finally:
        wd.disarm()
    # Nothing pending: a quiet market is legitimate silence, never a wedge.
    wd2 = LivenessWatchdog(_FakeQuoter(0, 500.0), stale_sec=600.0,
                           exit_fn=exits.append, clock=lambda: 2000.0)
    wd2.start()
    try:
        assert wd2.check_once(now=2000.0) is False
    finally:
        wd2.disarm()
    # Pending but recently completed: healthy.
    wd3 = LivenessWatchdog(_FakeQuoter(3, 1900.0), stale_sec=600.0,
                           exit_fn=exits.append, clock=lambda: 2000.0)
    wd3.start()
    try:
        assert wd3.check_once(now=2000.0) is False
    finally:
        wd3.disarm()
    # Disarmed (shutdown drain): never fires.
    wd4 = LivenessWatchdog(_FakeQuoter(3, 500.0), stale_sec=600.0,
                           exit_fn=exits.append, clock=lambda: 2000.0)
    assert wd4.check_once(now=2000.0) is False
    assert exits == []
