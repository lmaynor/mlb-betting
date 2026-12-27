"""Named tests for the 2026-12-26 live diagnosis fixes (S2 runner):

1. ESPN team-code alias join defect: the BestBook tape's bb_event codes
   (NOP, UTA) disagree with the ESPN scoreboard's game keys (NO, UTAH), so
   every leg on a Pelicans or Jazz game found no ESPN state (NO_ESPN_STATE)
   and killed its basket even pregame. The runner's ESPN lookup now falls
   back to alias-substituted keys; the leg's game_key stays tape-canonical.
   Fail-closed is preserved: no alias variant resolving means the basket
   still abstains.

2. Send-boundary snapshot timestamp wiring: snapshot_ts was the RFQ's
   receipt time, so with the decision queue ~55 min behind the firehose the
   250ms snapshot-to-transmission guard aborted every quote that passed the
   gates (3 of 3 sends on 2026-12-26). snapshot_ts is now the pricing
   snapshot assembly time at handler entry. Constituent leg age is still
   enforced independently at send (max_leg_staleness_s).
"""

from __future__ import annotations

import json

import s2_runner  # noqa: F401 -- ensures repo root is on sys.path
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from journal import Journal
from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
from s2_config import S2Config
from s2_decide import S2_ABSTAIN, S2_LEG_BUILD_FAILED, S2_QUOTE
from s2_engine import S2Engine
from s2_runner import S2Runner

NOW = 1798300000.0
TIP = NOW + 3600.0


class _FakeTransport:
    def __init__(self):
        self.sent: list[tuple[str, str, str]] = []
        self.deleted: list[str] = []
        self.confirmed: list[tuple[str, str]] = []
        self.venue_quotes: dict[str, dict] = {}
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        self.sent.append((rfq_id, yes_bid, no_bid))
        vid = f"vq-{rfq_id}"
        self.venue_quotes[vid] = {
            "id": vid, "rfq_id": rfq_id, "status": "open",
            "no_contracts_fp": "15.00",
        }
        return vid, 5.0

    def get_quote(self, venue_quote_id: str):
        return self.venue_quotes.get(venue_quote_id)

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)

    def confirm_quote(self, venue_quote_id: str, rfq_id: str, *, deadline_mono=None):
        self.confirmed.append((venue_quote_id, rfq_id))

    def get_market(self, ticker: str):
        return {"ticker": ticker, "status": "active"}


def _write_tape(path, games):
    rows = []
    for tk, p, ev in games:
        for book in ("dk", "fd", "mgm"):
            rows.append({"tk": tk, "book": book, "side": "yes", "prob": p, "t": NOW, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
            rows.append({"tk": tk, "book": book, "side": "no", "prob": 1.0 - p, "t": NOW, "bb_event": ev, "period": "full", "removed": False, "is_placeholder_cap": False, "player": None})
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")


def _setup(tmp_path, *, tape_games, snap_games):
    tape_path = tmp_path / "tape.jsonl"
    _write_tape(tape_path, tape_games)
    tape = TapeConsensus(str(tape_path))
    j = Journal(str(tmp_path / "journal.sqlite3"))
    t = _FakeTransport()
    cfg = S2Config(require_probe_confirmation=False)
    eng = S2Engine(
        j, cfg=cfg, transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW, mono_clock=lambda: 100.0, state_dir=str(tmp_path),
    )
    snap = GameStateSnapshot(games=snap_games, fetched_at=NOW)
    runner = S2Runner(
        engine=eng, journal=j, tape=tape, espn_state=lambda: snap,
        client=t, transport=t, s2_cfg=cfg,
        clock=lambda: NOW, mono_clock=lambda: 100.0,
    )
    return j, t, eng, runner


def _rfq(rfq_id, legs):
    return {
        "id": rfq_id,
        "market_ticker": "KXMVECROSS-S2",
        "mve_selected_legs": [
            {"event_ticker": ev, "market_ticker": tk, "side": "yes"} for ev, tk in legs
        ],
        # $10 budget: venue-derived bound at 0.65 is 15.01, so the fake
        # venue's 15.00 readback verifies (Amendment 1).
        "target_cost_dollars": "10.00",
    }


def test_alias_nop_uta_legs_quote_with_espn_canonical_keys(tmp_path):
    # Tape events use NOP / UTA; ESPN keys use NO / UTAH. Both legs pregame.
    j, t, eng, runner = _setup(
        tmp_path,
        tape_games=(
            ("L1", 0.70, "nba:2026-12-26-NOP-BKN"),
            ("L2", 0.50, "nba:2026-12-26-IND-UTA"),
        ),
        snap_games={
            "nba:2026-12-26:NO@BKN": GameState("nba:2026-12-26:NO@BKN", "e1", TIP, "pre", "STATUS_SCHEDULED", "BKN", "NO"),
            "nba:2026-12-26:IND@UTAH": GameState("nba:2026-12-26:IND@UTAH", "e2", TIP, "pre", "STATUS_SCHEDULED", "UTAH", "IND"),
        },
    )
    d = runner.on_rfq_created(
        _rfq("r-alias", [("KXNBAGAME-26DEC26NOPBKN", "L1"), ("KXNBAGAME-26DEC26INDUTA", "L2")]),
        received_ts=NOW,
    )
    assert d.action == S2_QUOTE
    assert [s[0] for s in t.sent] == ["r-alias"]
    eng.ledger.close()
    j.close()


def test_alias_missing_espn_game_still_fails_closed(tmp_path):
    # ESPN has no record of the Pelicans game under any code: fail closed.
    j, t, eng, runner = _setup(
        tmp_path,
        tape_games=(
            ("L1", 0.70, "nba:2026-12-26-NOP-BKN"),
            ("L2", 0.50, "nba:2026-12-26-POR-BOS"),
        ),
        snap_games={
            "nba:2026-12-26:POR@BOS": GameState("nba:2026-12-26:POR@BOS", "e2", TIP, "pre", "STATUS_SCHEDULED", "BOS", "POR"),
        },
    )
    d = runner.on_rfq_created(
        _rfq("r-nogame", [("KXNBAGAME-26DEC26NOPBKN", "L1"), ("KXNBAGAME-26DEC26PORBOS", "L2")]),
        received_ts=NOW,
    )
    assert d.action == S2_ABSTAIN
    assert d.reason == S2_LEG_BUILD_FAILED
    assert t.sent == []
    eng.ledger.close()
    j.close()


def test_alias_gsw_nyk_sas_legs_quote_with_espn_canonical_keys(tmp_path):
    # Gate-integrity audit, Dec 26, 2026: the alias table from the first
    # fix covered only NOP/UTA. ESPN's scoreboard also shortens the
    # Warriors (GS), Knicks (NY), and Spurs (SA) against the tape's
    # GSW / NYK / SAS, so every basket touching those teams died at leg
    # build the same way. Tape events use GSW / NYK / SAS below; the ESPN
    # snapshot is keyed GS / NY / SA (verified against ESPN's actual
    # Dec 26-27 scoreboard abbreviations in the audit).
    j, t, eng, runner = _setup(
        tmp_path,
        tape_games=(
            ("L1", 0.70, "nba:2026-12-26-GSW-LAL"),
            ("L2", 0.50, "nba:2026-12-26-NYK-SAS"),
        ),
        snap_games={
            "nba:2026-12-26:GS@LAL": GameState("nba:2026-12-26:GS@LAL", "e1", TIP, "pre", "STATUS_SCHEDULED", "LAL", "GS"),
            "nba:2026-12-26:NY@SA": GameState("nba:2026-12-26:NY@SA", "e2", TIP, "pre", "STATUS_SCHEDULED", "SA", "NY"),
        },
    )
    d = runner.on_rfq_created(
        _rfq("r-alias2", [("KXNBAGAME-26DEC26GSWLAL", "L1"), ("KXNBAGAME-26DEC26NYKSAS", "L2")]),
        received_ts=NOW,
    )
    assert d.action == S2_QUOTE
    assert [s[0] for s in t.sent] == ["r-alias2"]
    eng.ledger.close()
    j.close()


def test_queue_lagged_rfq_still_transmits_quote(tmp_path):
    # RFQ received 55 min before the (fixed) decision clock: the old wiring
    # (snapshot_ts = received_ts) aborted this send on snapshot latency.
    j, t, eng, runner = _setup(
        tmp_path,
        tape_games=(
            ("L1", 0.70, "nba:2026-12-26-CHI-MIA"),
            ("L2", 0.50, "nba:2026-12-26-POR-BOS"),
        ),
        snap_games={
            "nba:2026-12-26:CHI@MIA": GameState("nba:2026-12-26:CHI@MIA", "e1", TIP, "pre", "STATUS_SCHEDULED", "MIA", "CHI"),
            "nba:2026-12-26:POR@BOS": GameState("nba:2026-12-26:POR@BOS", "e2", TIP, "pre", "STATUS_SCHEDULED", "BOS", "POR"),
        },
    )
    d = runner.on_rfq_created(
        _rfq("r-lagged", [("KXNBAGAME-26DEC26CHIMIA", "L1"), ("KXNBAGAME-26DEC26PORBOS", "L2")]),
        received_ts=NOW - 3300.0,
    )
    assert d.action == S2_QUOTE
    assert [s[0] for s in t.sent] == ["r-lagged"]
    eng.ledger.close()
    j.close()
