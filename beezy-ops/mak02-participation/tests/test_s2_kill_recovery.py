"""Tests for S2 kill-recovery coordinator and killed-startup sweep."""

from __future__ import annotations

import json
import pytest

import s2_runner
from engine import ENABLE_ENV_FLAG
from journal import Journal, Q_CANCELLED, Q_CANCEL_PENDING, Q_SEND_UNCERTAIN, Q_SENT, Q_UNSENT
from s2_config import S2Config
from s2_decide import S2LegInput, S2RFQInput
from s2_engine import S2Engine

NOW = 1798300000.0


class _RecoveryTransport:
    def __init__(self):
        self.fail_delete_ids: set[str] = set()
        self.fail_send_ids: set[str] = set()
        self.venue_quotes: dict[str, dict] = {}  # vid -> row
        self.deleted_calls: list[str] = []
        self.last_429 = None

    def send_quote(self, rfq_id: str, yes_bid: str, no_bid: str):
        if rfq_id in self.fail_send_ids:
            # Ambiguous send: venue actually received it, or didn't (controlled by venue_quotes)
            raise TimeoutError("ambiguous send timeout")
        vid = f"vq-{rfq_id}"
        self.venue_quotes[vid] = {
            "id": vid, "rfq_id": rfq_id, "status": "open", "no_contracts_fp": "15.00"
        }
        return vid, 5.0

    def get_quote(self, venue_quote_id: str):
        return self.venue_quotes.get(venue_quote_id)

    def get_quotes(self, status: str = "open"):
        return [dict(r) for r in self.venue_quotes.values() if r.get("status") == status]

    def delete_quote(self, venue_quote_id: str):
        self.deleted_calls.append(venue_quote_id)
        if venue_quote_id in self.fail_delete_ids:
            raise RuntimeError("delete network error")
        if venue_quote_id in self.venue_quotes:
            self.venue_quotes[venue_quote_id]["status"] = "cancelled"

    def confirm_quote(self, venue_quote_id: str, rfq_id: str):
        pass


def _rfq(rfq_id: str) -> S2RFQInput:
    return S2RFQInput(
        rfq_id=rfq_id,
        market_ticker="KXMVECROSS-S2",
        legs=(
            S2LegInput("L1", "yes", "nba", "nba:2026-12-26:CHI@MIA", 0.70, NOW, NOW + 3600, "pregame", n_books=3),
            S2LegInput("L2", "yes", "nba", "nba:2026-12-26:POR@BOS", 0.50, NOW, NOW + 3600, "pregame", n_books=3),
        ),
        # $10 budget: venue-derived bound at 0.65 is 15.01, so the fake
        # venue's 15.00 readback verifies (Amendment 1).
        target_cost_dollars=10.0,
    )


def test_failed_delete_and_send_uncertain_retried_to_terminal_and_escalated(tmp_path):
    j = Journal(str(tmp_path / "j.sqlite3"))
    t = _RecoveryTransport()
    cfg = S2Config(require_probe_confirmation=False)
    eng = S2Engine(
        j, cfg=cfg, transport=t, armed=True, env={ENABLE_ENV_FLAG: "1"},
        clock=lambda: NOW, state_dir=str(tmp_path), escalation_max_retries=2,
    )

    # Quote 1: sent cleanly, then delete fails on kill -> Q_CANCEL_PENDING
    eng.process_rfq(_rfq("r-fail-del"), snapshot_ts=NOW, now=NOW)
    t.fail_delete_ids.add("vq-r-fail-del")

    # Quote 2: ambiguous send where venue DID receive and leave it open
    t.fail_send_ids.add("r-unc-open")
    t.venue_quotes["vq-r-unc-open"] = {
        "id": "vq-r-unc-open", "rfq_id": "r-unc-open", "status": "open", "no_contracts_fp": "15.00"
    }
    eng.process_rfq(_rfq("r-unc-open"), snapshot_ts=NOW, now=NOW)

    # Quote 3: ambiguous send where venue NEVER received it (clear sends_paused to simulate 2nd ambiguous send)
    j.meta_del("sends_paused")
    t.fail_send_ids.add("r-unc-absent")
    eng.process_rfq(_rfq("r-unc-absent"), snapshot_ts=NOW, now=NOW)

    assert j.get_quote("q:r-unc-open")["state"] == Q_SEND_UNCERTAIN
    assert j.get_quote("q:r-unc-absent")["state"] == Q_SEND_UNCERTAIN

    # Kill runs initial sweep:
    # - q:r-fail-del fails delete -> Q_CANCEL_PENDING
    # - q:r-unc-open found open -> cancelled -> Q_CANCELLED
    # - q:r-unc-absent: 1st absent round keeps Q_SEND_UNCERTAIN (needs >=2 rounds & >=120s)
    eng.kill("test_kill", now=NOW + 1.0)
    assert j.get_quote("q:r-fail-del")["state"] == Q_CANCEL_PENDING
    assert j.get_quote("q:r-unc-open")["state"] == Q_CANCELLED
    assert j.get_quote("q:r-unc-absent")["state"] == Q_SEND_UNCERTAIN

    status_file = tmp_path / "kill_recovery_status.json"
    assert status_file.exists()
    st1 = json.loads(status_file.read_text())
    assert st1["unresolved_count"] == 2
    assert st1["unresolved_exposure"] > 0.0
    assert st1["all_terminal"] is False

    # Retry while delete still fails -> hits escalation at retry 2; still < 120s for r-unc-absent
    eng.recovery_sweep(now=NOW + 2.0)
    st2 = eng.recovery_sweep(now=NOW + 3.0)
    assert "q:r-fail-del" in st2["escalated"]
    assert (tmp_path / "s2_kill_escalation_alert.json").exists()

    # Now venue delete succeeds & >= 120s elapsed -> both reach terminal and exposure drops to 0
    t.fail_delete_ids.clear()
    st3 = eng.recovery_sweep(now=NOW + 125.0)
    assert j.get_quote("q:r-fail-del")["state"] == Q_CANCELLED
    assert j.get_quote("q:r-unc-absent")["state"] == Q_UNSENT
    assert st3["unresolved_count"] == 0
    assert st3["unresolved_exposure"] == 0.0
    assert st3["all_terminal"] is True
    assert eng.ledger.snapshot(NOW + 125.0)["concurrent_wc"] == 0.0

    eng.ledger.close()
    j.close()


def test_killed_startup_runs_recovery_sweep_and_writes_status_before_exit(tmp_path):
    j_path = tmp_path / "journal.sqlite3"
    j = Journal(str(j_path))
    eng = S2Engine(j, cfg=S2Config(require_probe_confirmation=False), clock=lambda: NOW, state_dir=str(tmp_path))
    eng.process_rfq(_rfq("r-killed-startup"), snapshot_ts=NOW, now=NOW)
    j.set_quote_state("q:r-killed-startup", Q_SENT, NOW, venue_quote_id="vq-ks")
    j.trip_kill("prior_kill", NOW + 1.0)
    eng.ledger.close()
    j.close()

    # Invoke s2_runner.main on the killed journal (observation mode; never arms)
    rc = s2_runner.main(
        ["--env", "demo", "--journal", str(j_path)],
        cfg=S2Config(require_probe_confirmation=False),
    )
    assert rc == 0

    status_path = tmp_path / "runner_status.json"
    rec_path = tmp_path / "kill_recovery_status.json"
    assert status_path.exists()
    assert rec_path.exists()
    st = json.loads(status_path.read_text())
    assert st["mode"] == "killed_recovery"
    assert st["killed"] is True
    assert st["kill_recovery"]["unresolved_count"] == 1
