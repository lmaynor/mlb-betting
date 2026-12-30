"""Tests for OPS-226 S2 probe resolution, known-unknown status reporting, and fee bound grid."""

from __future__ import annotations

import math

import pytest

import s2_risk
from consensus_tape import TapeConsensus
from engine import ENABLE_ENV_FLAG
from journal import Journal
from s2_config import S2Config, s2_candidate_config
from s2_engine import (
    KNOWN_UNKNOWN_MARKERS,
    PROBE_CONFIRMED_MARKERS,
    PROBE_PENDING,
    PROBE_PENDING_MARKERS,
    S2Engine,
)
from s2_runner import S2Runner

NOW = 1798300000.0


class _FakeReadbackTransport:
    def __init__(self, readback_fn):
        self.readback_fn = readback_fn
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        return f"vq-{rfq_id}", 5.0

    def get_quote(self, venue_quote_id: str):
        return self.readback_fn(venue_quote_id)

    def delete_quote(self, venue_quote_id: str):
        pass

    def confirm_quote(self, venue_quote_id: str, rfq_id: str):
        pass


def test_arming_not_refused_on_probe_grounds_with_known_unknown_reported(tmp_path):
    cfg = S2Config()
    assert cfg.require_probe_confirmation is True
    assert PROBE_PENDING is False
    assert PROBE_PENDING_MARKERS == {}
    assert set(PROBE_CONFIRMED_MARKERS.keys()) == {
        "get_quote_readback_no_contracts_fp",
        "target_cost_count_rounding",
    }
    assert list(KNOWN_UNKNOWN_MARKERS.keys()) == ["maker_fee_schedule"]

    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _FakeReadbackTransport(lambda vid: {"id": vid, "no_contracts_fp": "10.00"})
    eng = S2Engine(j, cfg=cfg, transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"}, clock=lambda: NOW)
    assert eng.armed is True

    tape_path = tmp_path / "empty_tape.jsonl"
    tape_path.write_text("", encoding="utf-8")
    runner = S2Runner(
        engine=eng,
        journal=j,
        tape=TapeConsensus(str(tape_path)),
        espn_state=lambda: None,
        transport=t,
        s2_cfg=cfg,
        clock=lambda: NOW,
    )
    payload = runner.status_payload(NOW)
    assert payload["armed"] is True
    assert payload["probe_pending"] is False
    assert payload["probe_pending_markers"] == []
    assert payload["known_unknowns"] == ["maker_fee_schedule"]
    assert payload["probe_confirmed_markers"] == [
        "get_quote_readback_no_contracts_fp",
        "target_cost_count_rounding",
    ]

    eng.ledger.close()
    j.close()


def test_fee_bound_equals_verified_maker_expression_grid():
    # Verified KXMVECROSSCATEGORY combo maker coefficient (W-P3, Dec 29, 2026);
    # unified across pricing, bound, and reserve (Astra, Dec 30, 2026). The Dec 26
    # demo probe record itself is unchanged history for the requester seat.
    assert S2Config().fee_rate == 0.035
    assert s2_candidate_config().fee_rate == 0.035

    prices = [0.10, 0.22, 0.35, 0.44, 0.45, 0.55, 0.64, 0.65, 0.78, 0.90]
    counts = [1, 2, 5, 10, 21.39, 25, 28, 29, 55.55]

    for p in prices:
        for c in counts:
            if c <= 0:
                continue
            expected = round(math.ceil((0.035 * c * p * (1.0 - p)) / 0.0001 - 1e-9) * 0.0001, 4) + 0.0
            assert s2_risk.fee_bound(c, p) == pytest.approx(expected, abs=1e-12)
