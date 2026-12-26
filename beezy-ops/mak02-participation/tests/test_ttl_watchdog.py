"""Tests for the independent TTL cancellation watchdog (`ttl_watchdog.py`)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

import ttl_watchdog
from journal import Journal, Q_CANCELLED, Q_CANCEL_PENDING, Q_SENT
from ttl_watchdog import ArmSpec, collect_owned_quotes, default_arm_specs, sweep

NOW = 1798300000.0


class _FakeClient:
    def __init__(self, open_quotes=None, *, get_error=None, delete_errors=None):
        self._open_quotes = open_quotes if open_quotes is not None else []
        self._get_error = get_error
        self._delete_errors = dict(delete_errors or {})
        self.deleted: list[str] = []
        self.last_429 = None

    def get_quotes(self, status: str = "open"):
        assert status == "open"
        if self._get_error is not None:
            raise self._get_error
        return self._open_quotes

    def delete_quote(self, venue_quote_id: str):
        if venue_quote_id in self._delete_errors:
            raise self._delete_errors[venue_quote_id]
        self.deleted.append(venue_quote_id)
        return {"id": venue_quote_id, "status": "cancelled"}


def _seed_quote(
    journal: Journal,
    *,
    quote_id: str,
    rfq_id: str,
    venue_quote_id: str | None,
    state: str,
    created_ts: float,
    sent_ts: float | None = None,
) -> None:
    journal.persist_intent(
        quote_id=quote_id,
        decision_id=f"dec:{rfq_id}",
        rfq_id=rfq_id,
        price=0.70,
        quantity=1.0,
        reserved_fee=0.02,
        reserved_exposure=0.72,
        band="primary",
        component_id="comp-1",
        event_date="2026-12-26",
        fair_at_submission=0.75,
        ts=created_ts,
    )
    if sent_ts is not None and venue_quote_id is not None:
        journal.mark_sent(quote_id, venue_quote_id, sent_ts)
    if state != Q_SENT or sent_ts is None:
        journal.set_quote_state(quote_id, state, sent_ts if sent_ts is not None else created_ts, venue_quote_id=venue_quote_id)


def _make_arm(tmp_path: Path, name: str, ttl: float = 10.0, grace: float = 2.0) -> tuple[ArmSpec, Journal]:
    jpath = str(tmp_path / f"{name}.sqlite3")
    j = Journal(jpath)
    return ArmSpec(name=name, journal_path=jpath, ttl_seconds=ttl, grace_seconds=grace), j


def test_r1fix_watchdog_deletes_stale_owned_quote(tmp_path: Path):
    s1_spec, s1_j = _make_arm(tmp_path, "ops-225-s1", ttl=10.0, grace=2.0)
    try:
        _seed_quote(
            s1_j,
            quote_id="q-s1-stale",
            rfq_id="rfq-s1-1",
            venue_quote_id="vq-s1-stale",
            state=Q_SENT,
            created_ts=NOW - 20.0,
            sent_ts=NOW - 15.0,
        )
        client = _FakeClient([{"id": "vq-s1-stale"}])
        log_path = str(tmp_path / "watchdog_actions.jsonl")
        report = sweep(client, [s1_spec], now=NOW, log_path=log_path)

        assert report["error"] is None
        assert report["open_seen"] == 1
        assert report["owned_open"] == 1
        assert report["kept_fresh"] == 0
        assert report["foreign_observed"] == 0
        assert client.deleted == ["vq-s1-stale"]
        assert len(report["deleted"]) == 1
        assert report["deleted"][0]["arm"] == "ops-225-s1"
        assert report["deleted"][0]["quote_id"] == "q-s1-stale"
        assert report["deleted"][0]["venue_quote_id"] == "vq-s1-stale"
        assert report["deleted"][0]["age_s"] == pytest.approx(15.0)
    finally:
        s1_j.close()


def test_launch_watchdog_covers_control_journal(tmp_path: Path):
    """Launch scope (Luc, Dec 26, 2026): the watchdog watches the frozen
    control arm's journal too, deleting its stale quotes while never
    touching quotes no watched journal owns."""
    control_spec, control_j = _make_arm(tmp_path, "ops-223-control", ttl=10.0, grace=2.0)
    try:
        _seed_quote(
            control_j,
            quote_id="q-control-stale",
            rfq_id="rfq-control-1",
            venue_quote_id="vq-control-stale",
            state=Q_SENT,
            created_ts=NOW - 30.0,
            sent_ts=NOW - 25.0,
        )
        client = _FakeClient([
            {"id": "vq-control-stale"},
            {"id": "vq-foreign-ancient", "created_time": "2020-01-01T00:00:00Z"},
        ])
        report = sweep(client, [control_spec], now=NOW)

        assert report["error"] is None
        assert report["open_seen"] == 2
        assert report["owned_open"] == 1
        assert report["foreign_observed"] == 1
        assert client.deleted == ["vq-control-stale"]
        assert report["deleted"][0]["arm"] == "ops-223-control"
    finally:
        control_j.close()


class _FakePerQuoteClient:
    """Client exposing get_quote (per-quote polling mode) but no list scan."""

    def __init__(self, quotes_by_id=None, *, get_errors=None):
        self._quotes = dict(quotes_by_id or {})
        self._get_errors = dict(get_errors or {})
        self.deleted: list[str] = []
        self.last_429 = None

    def get_quote(self, venue_quote_id: str):
        if venue_quote_id in self._get_errors:
            raise self._get_errors[venue_quote_id]
        return self._quotes.get(venue_quote_id)

    def delete_quote(self, venue_quote_id: str):
        self.deleted.append(venue_quote_id)
        return {"id": venue_quote_id, "status": "cancelled"}


def test_launch_watchdog_per_quote_polling_deletes_stale_open(tmp_path: Path):
    s2_spec, s2_j = _make_arm(tmp_path, "ops-226-s2", ttl=10.0, grace=2.0)
    try:
        _seed_quote(
            s2_j,
            quote_id="q-s2-stale",
            rfq_id="rfq-s2-1",
            venue_quote_id="vq-s2-stale",
            state=Q_SENT,
            created_ts=NOW - 20.0,
            sent_ts=NOW - 15.0,
        )
        client = _FakePerQuoteClient({"vq-s2-stale": {"id": "vq-s2-stale", "status": "open"}})
        report = sweep(client, [s2_spec], now=NOW)
        assert report["error"] is None
        assert report["owned_open"] == 1
        assert report["kept_fresh"] == 0
        assert client.deleted == ["vq-s2-stale"]
        assert report["deleted"][0]["arm"] == "ops-226-s2"
    finally:
        s2_j.close()


def test_launch_watchdog_per_quote_polling_keeps_fresh_and_terminal(tmp_path: Path):
    s2_spec, s2_j = _make_arm(tmp_path, "ops-226-s2", ttl=10.0, grace=2.0)
    try:
        _seed_quote(
            s2_j, quote_id="q-fresh", rfq_id="rfq-fresh",
            venue_quote_id="vq-fresh", state=Q_SENT,
            created_ts=NOW - 11.0, sent_ts=NOW - 10.5,
        )
        _seed_quote(
            s2_j, quote_id="q-done", rfq_id="rfq-done",
            venue_quote_id="vq-done", state=Q_SENT,
            created_ts=NOW - 900.0, sent_ts=NOW - 900.0,
        )
        client = _FakePerQuoteClient({
            "vq-fresh": {"id": "vq-fresh", "status": "open"},
            "vq-done": {"id": "vq-done", "status": "executed"},
        })
        report = sweep(client, [s2_spec], now=NOW)
        assert report["error"] is None
        assert report["kept_fresh"] == 1
        assert report["owned_terminal"] == 1
        assert client.deleted == []
    finally:
        s2_j.close()


def test_launch_watchdog_per_quote_fetch_failure_deletes_nothing(tmp_path: Path):
    s2_spec, s2_j = _make_arm(tmp_path, "ops-226-s2", ttl=10.0, grace=2.0)
    try:
        _seed_quote(
            s2_j, quote_id="q-err", rfq_id="rfq-err",
            venue_quote_id="vq-err", state=Q_SENT,
            created_ts=NOW - 900.0, sent_ts=NOW - 900.0,
        )
        _seed_quote(
            s2_j, quote_id="q-nostatus", rfq_id="rfq-nostatus",
            venue_quote_id="vq-nostatus", state=Q_SENT,
            created_ts=NOW - 900.0, sent_ts=NOW - 900.0,
        )
        client = _FakePerQuoteClient(
            {"vq-nostatus": {"id": "vq-nostatus"}},
            get_errors={"vq-err": RuntimeError("boom")},
        )
        report = sweep(client, [s2_spec], now=NOW)
        assert report["error"] is None
        assert client.deleted == []
        assert len(report["lookup_errors"]) == 2
    finally:
        s2_j.close()


def test_r1fix_watchdog_keeps_fresh_owned_quote(tmp_path: Path):
    s1_spec, s1_j = _make_arm(tmp_path, "ops-225-s1", ttl=10.0, grace=2.0)
    try:
        _seed_quote(
            s1_j,
            quote_id="q-s1-fresh",
            rfq_id="rfq-s1-fresh",
            venue_quote_id="vq-s1-fresh",
            state=Q_SENT,
            created_ts=NOW - 12.0,
            sent_ts=NOW - 11.5,
        )
        client = _FakeClient([{"quote_id": "vq-s1-fresh"}])
        report = sweep(client, [s1_spec], now=NOW)

        assert report["error"] is None
        assert report["owned_open"] == 1
        assert report["kept_fresh"] == 1
        assert report["deleted"] == []
        assert client.deleted == []
    finally:
        s1_j.close()


def test_r1fix_watchdog_never_touches_unowned_quote(tmp_path: Path):
    s1_spec, s1_j = _make_arm(tmp_path, "ops-225-s1")
    s2_spec, s2_j = _make_arm(tmp_path, "ops-226-s2")
    try:
        _seed_quote(
            s1_j,
            quote_id="q-s1-other",
            rfq_id="rfq-s1-other",
            venue_quote_id="vq-s1-other",
            state=Q_CANCELLED,
            created_ts=NOW - 500.0,
            sent_ts=NOW - 500.0,
        )
        client = _FakeClient([
            {"id": "vq-control-arm-ancient", "created_time": "2020-01-01T00:00:00Z"},
            {"quote_id": "vq-s1-other"},
        ])
        report = sweep(client, [s1_spec, s2_spec], now=NOW)

        assert report["error"] is None
        assert report["open_seen"] == 2
        assert report["owned_open"] == 0
        assert report["foreign_observed"] == 2
        assert report["deleted"] == []
        assert client.deleted == []
    finally:
        s1_j.close()
        s2_j.close()


def test_r1fix_watchdog_venue_fetch_failure_deletes_nothing(tmp_path: Path):
    s1_spec, s1_j = _make_arm(tmp_path, "ops-225-s1")
    try:
        _seed_quote(
            s1_j,
            quote_id="q-s1-stale",
            rfq_id="rfq-s1-1",
            venue_quote_id="vq-s1-stale",
            state=Q_SENT,
            created_ts=NOW - 60.0,
            sent_ts=NOW - 60.0,
        )
        client = _FakeClient(get_error=RuntimeError("venue unavailable"))
        report = sweep(client, [s1_spec], now=NOW)

        assert report["error"] is not None
        assert "venue unavailable" in report["error"]
        assert report["deleted"] == []
        assert client.deleted == []
    finally:
        s1_j.close()


def test_r1fix_watchdog_delete_error_does_not_block_others(tmp_path: Path):
    s1_spec, s1_j = _make_arm(tmp_path, "ops-225-s1")
    s2_spec, s2_j = _make_arm(tmp_path, "ops-226-s2")
    try:
        _seed_quote(
            s1_j,
            quote_id="q-s1-fail",
            rfq_id="rfq-s1-fail",
            venue_quote_id="vq-s1-fail",
            state=Q_SENT,
            created_ts=NOW - 30.0,
            sent_ts=NOW - 30.0,
        )
        _seed_quote(
            s2_j,
            quote_id="q-s2-ok",
            rfq_id="rfq-s2-ok",
            venue_quote_id="vq-s2-ok",
            state=Q_SENT,
            created_ts=NOW - 25.0,
            sent_ts=NOW - 25.0,
        )
        client = _FakeClient(
            [{"id": "vq-s1-fail"}, {"id": "vq-s2-ok"}],
            delete_errors={"vq-s1-fail": RuntimeError("500 internal error")},
        )
        report = sweep(client, [s1_spec, s2_spec], now=NOW)

        assert report["error"] is None
        assert client.deleted == ["vq-s2-ok"]
        assert len(report["deleted"]) == 1
        assert report["deleted"][0]["venue_quote_id"] == "vq-s2-ok"
        assert len(report["delete_errors"]) == 1
        assert report["delete_errors"][0]["venue_quote_id"] == "vq-s1-fail"
    finally:
        s1_j.close()
        s2_j.close()


def test_r1fix_watchdog_cancel_pending_owned_quote_is_eligible(tmp_path: Path):
    s2_spec, s2_j = _make_arm(tmp_path, "ops-226-s2", ttl=10.0, grace=2.0)
    try:
        _seed_quote(
            s2_j,
            quote_id="q-s2-cp",
            rfq_id="rfq-s2-cp",
            venue_quote_id="vq-s2-cp",
            state=Q_CANCEL_PENDING,
            created_ts=NOW - 20.0,
            sent_ts=NOW - 18.0,
        )
        client = _FakeClient([{"id": "vq-s2-cp"}])
        report = sweep(client, [s2_spec], now=NOW)

        assert report["error"] is None
        assert client.deleted == ["vq-s2-cp"]
        assert len(report["deleted"]) == 1
        assert report["deleted"][0]["state"] == Q_CANCEL_PENDING
    finally:
        s2_j.close()


def test_r1fix_watchdog_durable_log_written(tmp_path: Path):
    s1_spec, s1_j = _make_arm(tmp_path, "ops-225-s1", ttl=10.0, grace=2.0)
    try:
        _seed_quote(
            s1_j,
            quote_id="q-s1-log",
            rfq_id="rfq-s1-log",
            venue_quote_id="vq-s1-log",
            state=Q_SENT,
            created_ts=NOW - 30.0,
            sent_ts=NOW - 25.0,
        )
        client = _FakeClient([{"id": "vq-s1-log"}])
        log_path = tmp_path / "state" / "watchdog_actions.jsonl"
        report = sweep(client, [s1_spec], now=NOW, log_path=str(log_path))

        assert log_path.exists()
        last_json = Path(f"{log_path}.last.json")
        assert last_json.exists()

        lines = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        assert len(lines) == 2
        assert lines[0]["kind"] == "deletion"
        assert lines[0]["venue_quote_id"] == "vq-s1-log"
        assert lines[1]["kind"] == "sweep"
        assert lines[1]["deleted_count"] == 1

        parsed_last = json.loads(last_json.read_text(encoding="utf-8"))
        assert parsed_last == report
    finally:
        s1_j.close()


def test_r1fix_watchdog_non_list_get_quotes_deletes_nothing(tmp_path: Path):
    s1_spec, s1_j = _make_arm(tmp_path, "ops-225-s1")
    try:
        _seed_quote(
            s1_j,
            quote_id="q-s1-stale",
            rfq_id="rfq-s1-1",
            venue_quote_id="vq-s1-stale",
            state=Q_SENT,
            created_ts=NOW - 60.0,
            sent_ts=NOW - 60.0,
        )
        client = _FakeClient({"quotes": [{"id": "vq-s1-stale"}]})
        report = sweep(client, [s1_spec], now=NOW)

        assert report["error"] is not None
        assert report["deleted"] == []
        assert client.deleted == []
    finally:
        s1_j.close()


def test_r1fix_watchdog_ownership_conflict_prefers_smaller_threshold(tmp_path: Path):
    s1_spec, s1_j = _make_arm(tmp_path, "ops-225-s1", ttl=12.0, grace=2.0)
    s2_spec, s2_j = _make_arm(tmp_path, "ops-226-s2", ttl=8.0, grace=1.0)
    try:
        _seed_quote(
            s1_j,
            quote_id="q-s1-dup",
            rfq_id="rfq-dup",
            venue_quote_id="vq-dup",
            state=Q_SENT,
            created_ts=NOW - 11.0,
            sent_ts=NOW - 11.0,
        )
        _seed_quote(
            s2_j,
            quote_id="q-s2-dup",
            rfq_id="rfq-dup",
            venue_quote_id="vq-dup",
            state=Q_SENT,
            created_ts=NOW - 11.0,
            sent_ts=NOW - 11.0,
        )
        client = _FakeClient([{"id": "vq-dup"}])
        report = sweep(client, [s1_spec, s2_spec], now=NOW)

        assert client.deleted == ["vq-dup"]
        assert len(report["deleted"]) == 1
        rec = report["deleted"][0]
        assert rec["arm"] == "ops-226-s2"
        assert rec["quote_id"] == "q-s2-dup"
        assert rec["ownership_conflict"] is True
    finally:
        s1_j.close()
        s2_j.close()


def test_r1fix_watchdog_read_only_missing_journal_and_created_ts_anchor(tmp_path: Path):
    missing_spec = ArmSpec(name="missing-arm", journal_path=str(tmp_path / "does_not_exist.sqlite3"), ttl_seconds=10.0)
    assert collect_owned_quotes(missing_spec) == {}
    assert not (tmp_path / "does_not_exist.sqlite3").exists()

    s1_spec, s1_j = _make_arm(tmp_path, "ops-225-s1", ttl=10.0, grace=2.0)
    try:
        _seed_quote(
            s1_j,
            quote_id="q-s1-nosent",
            rfq_id="rfq-s1-nosent",
            venue_quote_id="vq-s1-nosent",
            state=Q_CANCEL_PENDING,
            created_ts=NOW - 15.0,
            sent_ts=None,
        )
        owned = collect_owned_quotes(s1_spec)
        assert owned["vq-s1-nosent"]["anchor_ts"] == pytest.approx(NOW - 15.0)
    finally:
        s1_j.close()


def test_r1fix_watchdog_default_arm_specs_and_import_fallback(monkeypatch, tmp_path: Path):
    specs = default_arm_specs()
    assert [s.name for s in specs] == ["ops-223-control", "ops-225-s1", "ops-226-s2"]
    assert all(s.ttl_seconds == 10.0 for s in specs)
    assert all(s.ttl_fallback_reason is None for s in specs)

    monkeypatch.setitem(sys.modules, "s2_config", None)
    fallback_specs = default_arm_specs()
    s2 = next(s for s in fallback_specs if s.name == "ops-226-s2")
    assert s2.ttl_seconds == 10.0
    assert s2.ttl_fallback_reason is not None

    # Re-point journal paths to empty tmp files and verify fallback is recorded in sweep report
    patched_specs = [
        ArmSpec(
            name=s.name,
            journal_path=str(tmp_path / f"{s.name}.sqlite3"),
            ttl_seconds=s.ttl_seconds,
            grace_seconds=s.grace_seconds,
            ttl_fallback_reason=s.ttl_fallback_reason,
        )
        for s in fallback_specs
    ]
    report = sweep(_FakeClient([]), patched_specs, now=NOW)
    assert len(report["ttl_fallbacks"]) == 1
    assert report["ttl_fallbacks"][0]["arm"] == "ops-226-s2"


def test_r1fix_watchdog_service_file_and_not_installed_header():
    svc_path = Path(ttl_watchdog.__file__).resolve().parent / "ttl-watchdog.service"
    text = svc_path.read_text(encoding="utf-8")
    # Installed 2026-12-26 under Luc's S2 launch decision; the header records it.
    assert "INSTALLED 2026-12-26" in text
    assert "ttl_watchdog.py --env production" in text
    assert "--interval 2" in text
    assert "Restart=on-failure" in text


def test_r2fix_watchdog_report_records_delete_latency(tmp_path: Path):
    s1_spec, s1_j = _make_arm(tmp_path, "ops-225-s1", ttl=10.0, grace=2.0)
    s2_spec, s2_j = _make_arm(tmp_path, "ops-226-s2", ttl=10.0, grace=2.0)
    try:
        # Quote 1: journal created_ts = NOW - 16.0 (no created_time on venue item -> falls back to journal created_ts)
        _seed_quote(
            s1_j,
            quote_id="q-s1-lat",
            rfq_id="rfq-s1-lat",
            venue_quote_id="vq-s1-lat",
            state=Q_SENT,
            created_ts=NOW - 16.0,
            sent_ts=NOW - 15.0,
        )
        # Quote 2: venue item carries created_ts = NOW - 22.5
        _seed_quote(
            s2_j,
            quote_id="q-s2-lat",
            rfq_id="rfq-s2-lat",
            venue_quote_id="vq-s2-lat",
            state=Q_SENT,
            created_ts=NOW - 24.0,
            sent_ts=NOW - 20.0,
        )
        client = _FakeClient([
            {"id": "vq-s1-lat"},
            {"id": "vq-s2-lat", "created_ts": NOW - 22.5},
        ])
        log_path = tmp_path / "state" / "watchdog_actions.jsonl"
        report = sweep(client, [s1_spec, s2_spec], now=NOW, log_path=str(log_path))

        assert report["error"] is None
        by_vqid = {rec["venue_quote_id"]: rec for rec in report["deleted"]}
        assert by_vqid["vq-s1-lat"]["delete_latency_s"] == pytest.approx(16.0)
        assert by_vqid["vq-s2-lat"]["delete_latency_s"] == pytest.approx(22.5)
        assert report["max_delete_latency_s"] == pytest.approx(22.5)

        last_json = json.loads(Path(f"{log_path}.last.json").read_text(encoding="utf-8"))
        assert last_json["max_delete_latency_s"] == pytest.approx(22.5)
        assert {rec["venue_quote_id"]: rec["delete_latency_s"] for rec in last_json["deleted"]} == {
            "vq-s1-lat": pytest.approx(16.0),
            "vq-s2-lat": pytest.approx(22.5),
        }

        lines = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
        sweep_line = next(line for line in lines if line["kind"] == "sweep")
        assert sweep_line["max_delete_latency_s"] == pytest.approx(22.5)

        # Empty sweep carries max_delete_latency_s = None
        empty_report = sweep(_FakeClient([]), [s1_spec, s2_spec], now=NOW)
        assert empty_report["max_delete_latency_s"] is None
    finally:
        s1_j.close()
        s2_j.close()
