"""Offline unit and integration tests for MAK-02 $21 RFQ fill-test path."""

from __future__ import annotations

import json
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

import pytest

from ev.kalshi_rfq_filter import FilterConfig, RFQFilterState, classify_rfq_record
from ev.kalshi_rfq_pricer import InMemoryFairBook, KalshiRFQPricer, LegFairValue, PricerConfig, QuoteDecision
from mlb.execution.kalshi.client import (
    PROD_QUOTES_ARM_ENV,
    PROD_QUOTES_ENV,
    PROD_QUOTES_URL,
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
    caps_cfg = FillTestConfig(sizing_mode="caps_only_test", per_quote_collateral_cap=5.00)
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
    caps_cfg = FillTestConfig(sizing_mode="caps_only_test", per_quote_collateral_cap=5.00)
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
    # Case 1: aggregate_cap_abs > 200 -> start() raises RuntimeError & logs SESSION_START_REFUSED
    dir1 = tmp_path / "c1"
    dir1.mkdir()
    with pytest.raises(RuntimeError):
        _make_quoter(dir1, cfg=FillTestConfig(sizing_mode="caps_only_test", aggregate_cap_abs=250.0), balance_fn=lambda: 21.0)
    rows1 = [json.loads(line) for line in (dir1 / "decisions.jsonl").read_text(encoding="ascii").splitlines()]
    assert any(r.get("event") == "SESSION_START_REFUSED" and r.get("reason") == "CAPS_ONLY_TEST_BANKROLL_LIMIT" for r in rows1)

    # Case 2: aggregate_cap_abs=21.0 but balance=250.0 -> refuses
    dir2 = tmp_path / "c2"
    dir2.mkdir()
    with pytest.raises(RuntimeError):
        _make_quoter(dir2, cfg=FillTestConfig(sizing_mode="caps_only_test", aggregate_cap_abs=21.0), balance_fn=lambda: 250.0)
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
    cfg = FillTestConfig(per_quote_collateral_cap=5.00)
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
    quoter, client, log_path = _make_quoter(tmp_path, pricer=pricer)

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
    pricer.default_decision = _canned_decision(
        no_bid=0.50, p_yes_true=0.01, contracts=9.0, collateral=4.50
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
        aggregate_cap_abs=13.50,
        eval_workers=8,
    )
    book = InMemoryFairBook(clock=lambda: NOW)
    decisions = {
        f"big{i}": _canned_decision(f"big{i}", no_bid=0.50, p_yes_true=0.01,
                                    contracts=21.0, collateral=10.50)
        for i in range(3)
    }
    pricer = _SlowPricer(book, decisions, delay=0.05)
    pricer.default_decision = _canned_decision(
        no_bid=0.50, p_yes_true=0.01, contracts=9.0, collateral=4.50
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
    pricer.default_decision = _canned_decision(
        no_bid=0.50, p_yes_true=0.01, contracts=9.0, collateral=4.50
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
    pricer.default_decision = _canned_decision(
        no_bid=0.50, p_yes_true=0.01, contracts=9.0, collateral=4.50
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
    cfg = FillTestConfig(sizing_mode="caps_only_test", eval_workers=2)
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
    pricer.default_decision = _canned_decision(
        no_bid=0.50, p_yes_true=0.01, contracts=9.0, collateral=4.50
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
