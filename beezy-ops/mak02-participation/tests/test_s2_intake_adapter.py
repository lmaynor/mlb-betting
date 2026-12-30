"""Tests for OPS-226 S2 pure-speed Step 3 (`intake_client.py` and `core_runtime.py`)."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import os
import shutil
import socket
import sqlite3
import struct
import subprocess
import sys
import tempfile
import threading
import time

import pytest

_PKG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(os.path.dirname(_PKG_DIR))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import core_runtime
import intake_client
from intake_client import (
    FrameError,
    MAX_FRAME_BYTES,
    RustIntakeClient,
    adapt_drop_record,
    build_admission_dict,
    decode_frame_from_bytes,
    encode_frame,
    encode_json_frame,
    read_frame_sync,
    read_json_frame_sync,
    write_json_frame_sync,
)

S2_INTAKE_BIN = os.path.join(_PKG_DIR, "s2-intake", "target", "release", "s2-intake")
NOW = 1798600000.0


def _iso_z(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _write_test_tape(path: str, source_ts: float) -> None:
    rows = []
    for tk, p, ev in (
        ("LEG1", 0.70, "nba:2026-12-30-CHI-MIA"),
        ("LEG2", 0.50, "nba:2026-12-30-POR-BOS"),
    ):
        for book in ("dk", "fd", "mgm"):
            rows.append({
                "tk": tk, "book": book, "side": "yes", "prob": p, "t": source_ts,
                "bb_event": ev, "period": "full", "removed": False,
                "is_placeholder_cap": False, "player": None,
            })
            rows.append({
                "tk": tk, "book": book, "side": "no", "prob": 1.0 - p, "t": source_ts,
                "bb_event": ev, "period": "full", "removed": False,
                "is_placeholder_cap": False, "player": None,
            })
    with open(path, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r) + "\n")


def _write_espn_games(path: str, tip_ts: float) -> None:
    payload = {
        "games": {
            "nba:2026-12-30:CHI@MIA": {
                "game_key": "nba:2026-12-30:CHI@MIA",
                "event_id": "evt-1",
                "start_ts": tip_ts,
                "state": "pre",
                "detail": "STATUS_SCHEDULED",
                "home_abbr": "MIA",
                "away_abbr": "CHI",
            },
            "nba:2026-12-30:POR@BOS": {
                "game_key": "nba:2026-12-30:POR@BOS",
                "event_id": "evt-2",
                "start_ts": tip_ts,
                "state": "pre",
                "detail": "STATUS_SCHEDULED",
                "home_abbr": "BOS",
                "away_abbr": "POR",
            },
        }
    }
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(payload, fh)


def _nba_legs() -> list[dict]:
    return [
        {"event_ticker": "KXNBAGAME-26DEC30CHIMIA", "market_ticker": "LEG1", "side": "yes"},
        {"event_ticker": "KXNBAGAME-26DEC30PORBOS", "market_ticker": "LEG2", "side": "yes"},
    ]


def test_framing_matches_rust_wire_format():
    # Matches s2-intake/src/framing.rs: 4-byte BE length + compact JSON + '\n'
    obj = {"type": "credit", "n": 3, "rfq_id": "r-1"}
    raw = encode_json_frame(obj)
    expected_body = b'{"type":"credit","n":3,"rfq_id":"r-1"}\n'
    assert raw[:4] == struct.pack(">I", len(expected_body))
    assert raw[4:] == expected_body

    payload, rem = decode_frame_from_bytes(raw)
    assert payload == expected_body
    assert rem == b""
    assert json.loads(payload.decode("utf-8")) == obj

    # Multiple concatenated frames
    f2 = encode_json_frame({"type": "ack", "ok": True})
    p1, rest = decode_frame_from_bytes(raw + f2)
    p2, rest2 = decode_frame_from_bytes(rest)
    assert json.loads(p1) == obj
    assert json.loads(p2) == {"type": "ack", "ok": True}
    assert rest2 == b""


def test_framing_errors_and_clean_eof():
    # Oversized encode
    with pytest.raises(FrameError):
        encode_frame(b"x" * (MAX_FRAME_BYTES + 1))

    # Oversized decode
    with pytest.raises(FrameError):
        decode_frame_from_bytes(struct.pack(">I", MAX_FRAME_BYTES + 1))

    # Truncated header/body
    with pytest.raises(FrameError):
        decode_frame_from_bytes(b"\x00\x00")
    with pytest.raises(FrameError):
        decode_frame_from_bytes(struct.pack(">I", 10) + b"abc")

    # Sync socketpair round-trip + clean EOF
    a, b = socket.socketpair()
    try:
        write_json_frame_sync(a, {"type": "credit", "n": 1})
        a.shutdown(socket.SHUT_WR)
        assert read_json_frame_sync(b) == {"type": "credit", "n": 1}
        assert read_frame_sync(b) is None
    finally:
        a.close()
        b.close()

    # Mid-header EOF raises FrameError
    a, b = socket.socketpair()
    try:
        a.sendall(b"\x00\x01")
        a.close()
        with pytest.raises(FrameError):
            read_frame_sync(b)
    finally:
        b.close()


def test_get_intake_mode_defaults_to_python_direct():
    assert core_runtime.get_intake_mode({}) == "python_direct"
    assert core_runtime.get_intake_mode({"S2_INTAKE_MODE": ""}) == "python_direct"
    assert core_runtime.get_intake_mode({"S2_INTAKE_MODE": "python_direct"}) == "python_direct"
    assert core_runtime.get_intake_mode({"S2_INTAKE_MODE": "rust_uds"}) == "rust_uds"
    assert core_runtime.get_intake_mode({"S2_INTAKE_MODE": "RUST_UDS"}) == "rust_uds"


def test_adapt_drop_record_and_admission_dict():
    rust_drop = {
        "rfq_id": "rfq-stale",
        "receipt_ts": 100.0,
        "created_ts": 70.0,
        "reason": "STALE_AT_INTAKE",
        "venue_age_s": 30.0,
        "queue_wait_s": 0.25,
        "drop_stage": "intake",
        "basis": "venue_created_ts",
    }
    py_drop = adapt_drop_record(rust_drop)
    assert py_drop["rfq_id"] == "rfq-stale"
    assert py_drop["age_s"] == 30.0
    assert py_drop["venue_age_s"] == 30.0
    assert py_drop["shed_ts"] == pytest.approx(100.25)
    assert py_drop["sampled"] is False
    assert py_drop["drop_stage"] == "intake"
    assert py_drop["basis"] == "venue_created_ts"

    adm = build_admission_dict({
        "receipt_ts": 100.0,
        "created_ts": 99.0,
        "recv_mono_ns": 5_000_000_000,
        "is_connect_snapshot": True,
    })
    assert adm["receipt_mono"] == pytest.approx(5.0)
    assert adm["venue_created_ts"] == 99.0
    assert adm["is_connect_snapshot"] is True
    assert adm["sampled"] is False


@pytest.mark.skipif(not os.path.exists(S2_INTAKE_BIN), reason="s2-intake release binary not built")
def test_real_s2_intake_replay_contract_and_core_runtime_shadow(tmp_path):
    """Contract test: real `s2-intake --mode replay --external-consumer` -> `S2CoreRuntime --shadow`."""
    sock_dir = tmp_path / "socks"
    state_dir = tmp_path / "state"
    tape_path = tmp_path / "tape.jsonl"
    replay_path = tmp_path / "replay.ndjson"
    metrics_out = tmp_path / "intake_metrics.json"
    sock_dir.mkdir()
    state_dir.mkdir()

    now_wall = time.time()
    _write_test_tape(str(tape_path), now_wall - 2.0)

    # Mix: 2 fresh valid, 1 stale snapshot, 1 duplicate, 1 non-NBA, 1 quote_accepted, 1 quote_executed
    frames = [
        {
            "at_ms": 0.0,
            "frame": json.dumps({
                "type": "rfq_created",
                "msg": {
                    "id": "fresh-1",
                    "market_ticker": "KXMVECROSS-TEST",
                    "mve_selected_legs": _nba_legs(),
                    "target_cost_dollars": "10.00",
                    "created_ts": _iso_z(now_wall - 1.0),
                },
            }),
        },
        {
            "at_ms": 10.0,
            "frame": json.dumps({
                "type": "rfq_created",
                "msg": {
                    "id": "fresh-1",  # duplicate!
                    "market_ticker": "KXMVECROSS-TEST",
                    "mve_selected_legs": _nba_legs(),
                    "target_cost_dollars": "10.00",
                    "created_ts": _iso_z(now_wall - 1.0),
                },
            }),
        },
        {
            "at_ms": 20.0,
            "frame": json.dumps({
                "type": "rfq_created",
                "msg": {
                    "id": "stale-1",
                    "market_ticker": "KXMVECROSS-TEST",
                    "mve_selected_legs": _nba_legs(),
                    "target_cost_dollars": "10.00",
                    "created_ts": _iso_z(now_wall - 120.0),
                },
            }),
        },
        {
            "at_ms": 30.0,
            "frame": json.dumps({
                "type": "rfq_created",
                "msg": {
                    "id": "non-nba-1",
                    "market_ticker": "KXMVECROSS-TEST",
                    "mve_selected_legs": [{"event_ticker": "KXNFLGAME-1", "market_ticker": "X", "side": "yes"}],
                    "target_cost_dollars": "10.00",
                    "created_ts": _iso_z(now_wall - 1.0),
                },
            }),
        },
        {
            "at_ms": 40.0,
            "frame": json.dumps({
                "type": "rfq_created",
                "msg": {
                    "id": "fresh-2",
                    "market_ticker": "KXMVECROSS-TEST",
                    "mve_selected_legs": _nba_legs(),
                    "target_cost_dollars": "10.00",
                    "created_ts": _iso_z(now_wall - 1.0),
                },
            }),
        },
        {
            "at_ms": 50.0,
            "frame": json.dumps({
                "type": "quote_accepted",
                "msg": {"quote_id": "vq-none", "accepted_side": "no"},
            }),
        },
        {
            "at_ms": 60.0,
            "frame": json.dumps({
                "type": "quote_executed",
                "msg": {"quote_id": "vq-none", "no_contracts_fp": "1.00"},
            }),
        },
    ]
    with open(replay_path, "w", encoding="utf-8") as fh:
        for rec in frames:
            fh.write(json.dumps(rec) + "\n")

    proc = subprocess.Popen(
        [
            S2_INTAKE_BIN,
            "--mode", "replay",
            "--replay-file", str(replay_path),
            "--metrics-out", str(metrics_out),
            "--socket-dir", str(sock_dir),
            "--external-consumer",
            "--drain-timeout-s", "20",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
        tip = now_wall + 7200.0
        snap = GameStateSnapshot(
            games={
                "nba:2026-12-30:CHI@MIA": GameState("nba:2026-12-30:CHI@MIA", "e1", tip, "pre", "STATUS_SCHEDULED", "MIA", "CHI"),
                "nba:2026-12-30:POR@BOS": GameState("nba:2026-12-30:POR@BOS", "e2", tip, "pre", "STATUS_SCHEDULED", "BOS", "POR"),
            },
            fetched_at=now_wall,
        )
        runtime = core_runtime.S2CoreRuntime(
            socket_dir=str(sock_dir),
            state_dir=str(state_dir),
            tape_path=str(tape_path),
            shadow=True,
            pool_size=2,
            espn_state=lambda: snap,
            clock=lambda: now_wall,
            connect_timeout_s=10.0,
            start_tape_poller=False,
            reconnect=False,
        )
        summary = asyncio.run(runtime.run(install_signal_handlers=False))
        stdout, stderr = proc.communicate(timeout=15)
        assert proc.returncode == 0, f"s2-intake failed: {stderr}\n{stdout}"
    finally:
        if proc.poll() is None:
            proc.terminate()
            proc.wait(timeout=5)

    assert summary["dispatches_received"] == 2
    assert summary["lifecycle_received"] == 2
    assert summary["drops_received"] == 3  # duplicate + stale + non-nba
    assert summary["stats"]["committed"] == 2
    assert summary["stats"]["drops_funnel"] == 1
    assert summary["stats"]["drops_log_only"] == 1
    assert summary["stats"]["drops_non_nba"] == 1
    # Initial pool_size (2) + 2 completed dispatches = 4 credits sent.
    assert summary["credits_sent"] == 4

    # Verify funnel has fresh-1, fresh-2, and stale-1 (NOT duplicate or non-nba).
    f_con = sqlite3.connect(str(state_dir / "funnel.sqlite3"))
    try:
        rows = {
            r[0]: (r[1], r[2])
            for r in f_con.execute(
                "SELECT rfq_id, decision_action, decision_reason FROM funnel_rfqs"
            ).fetchall()
        }
    finally:
        f_con.close()
    assert "fresh-1" in rows
    assert "fresh-2" in rows
    assert rows["stale-1"] == ("ABSTAIN", "STALE_AT_INTAKE")
    assert "non-nba-1" not in rows

    # Verify journal has s2_intake_drop for duplicate (and NOT a funnel row).
    j_con = sqlite3.connect(str(state_dir / "journal.sqlite3"))
    try:
        ev = j_con.execute(
            "SELECT ref, payload_json FROM events WHERE kind = 's2_intake_drop'"
        ).fetchall()
    finally:
        j_con.close()
    assert len(ev) == 1
    assert ev[0][0] == "fresh-1"
    payload = json.loads(ev[0][1])
    assert payload["reason"] == "DUPLICATE_AT_INTAKE"
    assert "venue_age_s" in payload

    # Verify stage metrics JSONL.
    m_lines = [
        json.loads(line)
        for line in (state_dir / "core_stage_metrics.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(m_lines) == 2
    for m in m_lines:
        for k in (
            "t_dispatched",
            "t_recv",
            "t_eval_start",
            "t_eval_done",
            "t_committed",
            "t_journal_enqueued",
        ):
            assert isinstance(m[k], int) and m[k] > 0


def test_core_runtime_recovery_runs_before_first_credit_and_drops_routing(tmp_path):
    """Phase C invariant: recovery_protocol runs strictly before client connects/credits."""
    sock_dir = tmp_path / "socks"
    state_dir = tmp_path / "state"
    tape_path = tmp_path / "tape.jsonl"
    sock_dir.mkdir()
    state_dir.mkdir()
    _write_test_tape(str(tape_path), NOW - 1.0)

    order: list[str] = []
    orig_connect = RustIntakeClient.connect
    orig_send_credit = RustIntakeClient.send_credit
    orig_recovery = core_runtime.S2Engine.recovery_protocol

    def _wrapped_recovery(self, now=None):
        order.append("recovery")
        return orig_recovery(self, now)

    async def _wrapped_connect(self, **kwargs):
        order.append("connect")
        return await orig_connect(self, **kwargs)

    async def _wrapped_credit(self, n=1, *, rfq_id=None, gen=None):
        order.append(f"credit:{n}")
        return await orig_send_credit(self, n, rfq_id=rfq_id, gen=gen)

    async def _fake_server():
        servers = []
        async def _accept_and_close(reader, writer):
            if writer.get_extra_info("sockname").endswith("drops.sock"):
                env = {
                    "type": "drops",
                    "drops": [
                        {
                            "rfq_id": "dup-1",
                            "receipt_ts": NOW,
                            "created_ts": NOW - 1.0,
                            "reason": "DUPLICATE_AT_INTAKE",
                            "venue_age_s": 1.0,
                            "queue_wait_s": 0.0,
                            "drop_stage": "intake",
                            "basis": "venue_created_ts",
                        },
                        {
                            "rfq_id": "unp-1",
                            "receipt_ts": NOW,
                            "created_ts": None,
                            "reason": "UNPARSED_AT_INTAKE",
                            "venue_age_s": 0.0,
                            "queue_wait_s": 0.0,
                            "drop_stage": "intake",
                            "basis": "receipt_fallback",
                        },
                        {
                            "rfq_id": "del-1",
                            "receipt_ts": NOW,
                            "created_ts": NOW - 2.0,
                            "reason": "RFQ_DELETED_EVICTED",
                            "venue_age_s": 2.0,
                            "queue_wait_s": 0.3,
                            "drop_stage": "queue",
                            "basis": "venue_created_ts",
                        },
                    ],
                }
                writer.write(encode_json_frame(env))
                await writer.drain()
            elif writer.get_extra_info("sockname").endswith("work.sock"):
                # Wait briefly to receive initial credit before closing cleanly.
                await asyncio.sleep(0.05)
            writer.close()
            await writer.wait_closed()

        for name in ("lifecycle.sock", "work.sock", "drops.sock"):
            srv = await asyncio.start_unix_server(_accept_and_close, path=str(sock_dir / name))
            servers.append(srv)
        try:
            runtime = core_runtime.S2CoreRuntime(
                socket_dir=str(sock_dir),
                state_dir=str(state_dir),
                tape_path=str(tape_path),
                shadow=True,
                serial=True,
                clock=lambda: NOW,
                start_tape_poller=False,
                reconnect=False,
            )
            return await runtime.run(install_signal_handlers=False)
        finally:
            for srv in servers:
                srv.close()
                await srv.wait_closed()

    core_runtime.S2Engine.recovery_protocol = _wrapped_recovery
    RustIntakeClient.connect = _wrapped_connect
    RustIntakeClient.send_credit = _wrapped_credit
    try:
        summary = asyncio.run(_fake_server())
    finally:
        core_runtime.S2Engine.recovery_protocol = orig_recovery
        RustIntakeClient.connect = orig_connect
        RustIntakeClient.send_credit = orig_send_credit

    assert order[:3] == ["recovery", "connect", "credit:1"]
    assert summary["eval_mode"] == "serial"
    assert summary["stats"]["drops_funnel"] == 1
    assert summary["stats"]["drops_log_only"] == 2

    # Check journal log-only events (dup-1, unp-1) and funnel row (del-1 only).
    j_con = sqlite3.connect(str(state_dir / "journal.sqlite3"))
    try:
        evs = sorted(j_con.execute(
            "SELECT ref, payload_json FROM events WHERE kind = 's2_intake_drop'"
        ).fetchall())
    finally:
        j_con.close()
    assert [r[0] for r in evs] == ["dup-1", "unp-1"]
    reasons = {r[0]: json.loads(r[1])["reason"] for r in evs}
    assert reasons == {"dup-1": "DUPLICATE_AT_INTAKE", "unp-1": "UNPARSED_AT_INTAKE"}

    f_con = sqlite3.connect(str(state_dir / "funnel.sqlite3"))
    try:
        f_rows = {
            r[0]: r[1]
            for r in f_con.execute("SELECT rfq_id, decision_reason FROM funnel_rfqs").fetchall()
        }
    finally:
        f_con.close()
    assert f_rows == {"del-1": "RFQ_DELETED_EVICTED"}


def test_core_runtime_lifecycle_quote_accepted_passes_receipt_mono(tmp_path):
    """lifecycle.sock quote_accepted forwards receipt_mono = recv_mono_ns / 1e9 to engine."""
    sock_dir = tmp_path / "socks"
    state_dir = tmp_path / "state"
    tape_path = tmp_path / "tape.jsonl"
    sock_dir.mkdir()
    state_dir.mkdir()
    _write_test_tape(str(tape_path), NOW - 1.0)

    seen_calls: list[dict] = []

    async def _run():
        runtime = core_runtime.S2CoreRuntime(
            socket_dir=str(sock_dir),
            state_dir=str(state_dir),
            tape_path=str(tape_path),
            shadow=True,
            serial=True,
            clock=lambda: NOW,
            start_tape_poller=False,
            run_recovery=False,
        )
        runtime._build_state()
        assert runtime.runner is not None
        orig_qa = runtime.runner.on_quote_accepted

        def _spy_qa(msg, received_ts=None, receipt_mono=None):
            seen_calls.append({
                "msg": msg,
                "received_ts": received_ts,
                "receipt_mono": receipt_mono,
            })
            return "IGNORED"

        runtime.runner.on_quote_accepted = _spy_qa
        try:
            runtime._handle_lifecycle({
                "type": "quote_accepted",
                "rfq_id": "rfq-1",
                "receipt_ts": NOW + 0.5,
                "recv_mono_ns": 12_345_000_000,
                "msg": {"quote_id": "vq-1", "accepted_side": "no"},
            })
        finally:
            runtime._close_state()

    asyncio.run(_run())
    assert len(seen_calls) == 1
    assert seen_calls[0]["received_ts"] == pytest.approx(NOW + 0.5)
    assert seen_calls[0]["receipt_mono"] == pytest.approx(12.345)
    assert seen_calls[0]["msg"]["quote_id"] == "vq-1"


def test_connect_unix_with_backoff_doubles_to_cap(tmp_path, monkeypatch):
    """Reconnect backoff starts at 100 ms, doubles each retry, and caps at 2 s."""
    sleeps: list[float] = []
    missing_sock = str(tmp_path / "never_created.sock")

    async def _fake_sleep(delay: float) -> None:
        sleeps.append(delay)
        if len(sleeps) >= 7:
            raise RuntimeError("stop-after-cap")

    monkeypatch.setattr(asyncio, "sleep", _fake_sleep)

    async def _run():
        with pytest.raises(RuntimeError, match="stop-after-cap"):
            await intake_client.connect_unix_with_backoff(
                missing_sock,
                timeout_s=None,
                stop_event=None,
            )

    asyncio.run(_run())
    assert sleeps == pytest.approx([0.1, 0.2, 0.4, 0.8, 1.6, 2.0, 2.0])


def test_generation_guard_discards_old_eval_and_advances_frontier(tmp_path):
    """A fabricated old-gen eval result after reconnect is discarded, never committed, and advances frontier."""
    from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot

    sock_dir = tmp_path / "socks"
    state_dir = tmp_path / "state"
    tape_path = tmp_path / "tape.jsonl"
    sock_dir.mkdir()
    state_dir.mkdir()
    _write_test_tape(str(tape_path), NOW - 1.0)

    tip = NOW + 7200.0
    snap = GameStateSnapshot(
        games={
            "nba:2026-12-30:CHI@MIA": GameState("nba:2026-12-30:CHI@MIA", "e1", tip, "pre", "STATUS_SCHEDULED", "MIA", "CHI"),
            "nba:2026-12-30:POR@BOS": GameState("nba:2026-12-30:POR@BOS", "e2", tip, "pre", "STATUS_SCHEDULED", "BOS", "POR"),
        },
        fetched_at=NOW,
    )

    def _rfq_env(rid: str) -> dict:
        return {
            "type": "rfq",
            "rfq_id": rid,
            "receipt_ts": NOW,
            "created_ts": NOW - 0.5,
            "recv_mono_ns": 1_000_000_000,
            "is_connect_snapshot": False,
            "msg": {
                "id": rid,
                "market_ticker": "KXMVECROSS-TEST",
                "mve_selected_legs": _nba_legs(),
                "target_cost_dollars": "10.00",
                "created_ts": _iso_z(NOW - 0.5),
            },
        }

    commit_calls: list[str] = []

    async def _run():
        runtime = core_runtime.S2CoreRuntime(
            socket_dir=str(sock_dir),
            state_dir=str(state_dir),
            tape_path=str(tape_path),
            shadow=True,
            serial=True,
            espn_state=lambda: snap,
            clock=lambda: NOW,
            start_tape_poller=False,
        )
        runtime._build_state()
        assert runtime.engine is not None and runtime.journal is not None
        orig_commit = runtime.engine.commit_evaluation

        def _spy_commit(ev, now=None):
            commit_calls.append(ev.rfq_id)
            return orig_commit(ev, now=now)

        runtime.engine.commit_evaluation = _spy_commit
        try:
            # Start on generation 1 and assemble an RFQ that will become stale on reconnect.
            runtime._work_gen = 1
            asm_old = runtime._assemble_rfq(0, _rfq_env("old-gen-rfq"), 1_000_000_100, gen=1)
            assert asm_old is not None
            ev_old = runtime.engine.evaluate_rfq(
                asm_old.rfq_input,
                asm_old.snapshot_ts,
                now=asm_old.entry_ts,
                book_counts=asm_old.book_counts,
            )
            runtime._seq_counter = 1

            # Simulate work-lane reconnect to generation 2.
            runtime._abandon_work_generation(1)
            runtime._work_gen = 2

            # Direct _commit_one guard also rejects the old generation.
            assert runtime._commit_one(asm_old, ev_old) is False
            assert runtime.stats["abandoned_on_reconnect"] == 1
            assert commit_calls == []

            # Fabricate the old-gen evaluation landing right at the current commit frontier,
            # followed by a valid new-gen evaluation at frontier + 1.
            frontier = runtime._next_commit_seq
            asm_new = runtime._assemble_rfq(
                frontier + 1, _rfq_env("new-gen-rfq"), 2_000_000_100, gen=2
            )
            assert asm_new is not None
            ev_new = runtime.engine.evaluate_rfq(
                asm_new.rfq_input,
                asm_new.snapshot_ts,
                now=asm_new.entry_ts,
                book_counts=asm_new.book_counts,
            )
            runtime._pending_commits[frontier] = (asm_old, ev_old)
            runtime._pending_commits[frontier + 1] = (asm_new, ev_new)
            runtime._seq_counter = frontier + 2

            released = runtime._drain_ordered_commits()
            assert released == [("new-gen-rfq", 2)]
            assert runtime._next_commit_seq == frontier + 2
            assert runtime._pending_commits == {}
            assert runtime.stats["abandoned_on_reconnect"] == 2
            assert commit_calls == ["new-gen-rfq"]

            # Flush events and check journal decisions.
            runtime.journal.flush_events(timeout_s=10.0)
            assert runtime.journal.decision_for_rfq("old-gen-rfq") is None
            assert runtime.journal.decision_for_rfq("new-gen-rfq") is not None

            # Also verify client.send_credit drops stale-generation credits silently.
            client = RustIntakeClient(str(sock_dir))
            client._work_gen = 2
            client._wk_writer = object()  # type: ignore[assignment]
            sent_old = await client.send_credit(1, rfq_id="old-gen-rfq", gen=1)
            assert sent_old is False
            assert client.credits_sent == 0
            client._wk_writer = None
        finally:
            runtime._close_state()

    asyncio.run(_run())


def test_independent_lane_reconnect_and_shutdown_during_outage(tmp_path):
    """Lifecycle and drops lanes reconnect independently; SIGTERM wakes reconnect promptly."""
    sock_dir = tmp_path / "socks"
    sock_dir.mkdir()

    lc_seen: list[dict] = []
    dr_seen: list[list[dict]] = []
    lc_conns = 0
    dr_conns = 0
    wk_conns = 0
    lc_second = asyncio.Event()
    dr_second = asyncio.Event()
    wk_closed = asyncio.Event()
    wk_first_writer: list[asyncio.StreamWriter] = []

    async def _run():
        nonlocal lc_conns, dr_conns, wk_conns

        async def _handle_lc(reader, writer):
            nonlocal lc_conns
            lc_conns += 1
            writer.write(encode_json_frame({"type": "quote_accepted", "seq": lc_conns, "msg": {}}))
            await writer.drain()
            if lc_conns == 1:
                writer.close()
                await writer.wait_closed()
            else:
                lc_second.set()
                try:
                    await reader.read()
                except Exception:
                    pass
                writer.close()
                await writer.wait_closed()

        async def _handle_dr(reader, writer):
            nonlocal dr_conns
            dr_conns += 1
            writer.write(encode_json_frame({
                "type": "drops",
                "drops": [{
                    "rfq_id": f"drop-{dr_conns}",
                    "receipt_ts": NOW,
                    "created_ts": NOW - 5.0,
                    "reason": "DUPLICATE_AT_INTAKE",
                    "venue_age_s": 5.0,
                    "queue_wait_s": 0.0,
                    "drop_stage": "intake",
                    "basis": "venue_created_ts",
                }],
            }))
            await writer.drain()
            if dr_conns == 1:
                writer.close()
                await writer.wait_closed()
            else:
                dr_second.set()
                try:
                    await reader.read()
                except Exception:
                    pass
                writer.close()
                await writer.wait_closed()

        async def _handle_wk(reader, writer):
            nonlocal wk_conns
            wk_conns += 1
            wk_first_writer.append(writer)
            try:
                await reader.read()
            finally:
                wk_closed.set()
                writer.close()
                await writer.wait_closed()

        s_lc = await asyncio.start_unix_server(_handle_lc, path=str(sock_dir / "lifecycle.sock"))
        s_dr = await asyncio.start_unix_server(_handle_dr, path=str(sock_dir / "drops.sock"))
        s_wk = await asyncio.start_unix_server(_handle_wk, path=str(sock_dir / "work.sock"))

        client = RustIntakeClient(
            str(sock_dir),
            initial_backoff_s=0.02,
            max_backoff_s=0.08,
            connect_timeout_s=5.0,
        )
        stop_evt = asyncio.Event()
        try:
            await client.connect(stop_event=stop_evt)
            assert client.work_gen == 1
            lc_task = asyncio.create_task(
                client.run_lifecycle_loop(lambda env: lc_seen.append(env), reconnect=True, stop_event=stop_evt)
            )
            dr_task = asyncio.create_task(
                client.run_drops_loop(lambda recs: dr_seen.append(recs), reconnect=True, stop_event=stop_evt)
            )
            await asyncio.wait_for(lc_second.wait(), timeout=5.0)
            await asyncio.wait_for(dr_second.wait(), timeout=5.0)
            deadline = time.monotonic() + 5.0
            while (len(lc_seen) < 2 or len(dr_seen) < 2) and time.monotonic() < deadline:
                await asyncio.sleep(0.01)

            assert lc_conns == 2
            assert dr_conns == 2
            assert wk_conns == 1  # work lane stayed up undisturbed
            assert not wk_closed.is_set()
            assert client.lifecycle_reconnects == 1
            assert client.drops_reconnects == 1
            assert [e["seq"] for e in lc_seen] == [1, 2]
            assert [b[0]["rfq_id"] for b in dr_seen] == ["drop-1", "drop-2"]

            # Clean shutdown during outage: close active client first, then stop servers
            # and confirm prompt exit well under the 2 s backoff cap.
            stop_evt.set()
            await client.close()
            await asyncio.wait_for(asyncio.gather(lc_task, dr_task, return_exceptions=True), timeout=2.0)

            s_lc.close()
            await s_lc.wait_closed()
            s_dr.close()
            await s_dr.wait_closed()
            for name in ("lifecycle.sock", "drops.sock"):
                p = sock_dir / name
                if p.exists():
                    p.unlink()

            outage_client = RustIntakeClient(
                str(sock_dir),
                initial_backoff_s=2.0,
                max_backoff_s=2.0,
                connect_timeout_s=5.0,
            )
            outage_client._lc_reader = None
            outage_client._lc_writer = None
            outage_stop = asyncio.Event()
            t0 = time.monotonic()
            outage_task = asyncio.create_task(
                outage_client.run_lifecycle_loop(lambda _e: None, reconnect=True, stop_event=outage_stop)
            )
            await asyncio.sleep(0.05)
            outage_stop.set()
            await asyncio.wait_for(outage_task, timeout=0.5)
            assert (time.monotonic() - t0) < 0.5
        finally:
            stop_evt.set()
            await client.close()
            s_wk.close()
            await s_wk.wait_closed()

    asyncio.run(_run())


def _extract_journal_outcomes(journal_path: str) -> dict[str, dict]:
    """Extract parity-comparable decision/quote fields keyed by rfq_id."""
    con = sqlite3.connect(journal_path)
    con.row_factory = sqlite3.Row
    try:
        dec_rows = {
            r["rfq_id"]: dict(r)
            for r in con.execute("SELECT * FROM decisions").fetchall()
        }
        q_rows = {
            r["rfq_id"]: dict(r)
            for r in con.execute("SELECT * FROM quotes").fetchall()
        }
    finally:
        con.close()
    out: dict[str, dict] = {}
    for rid, d in dec_rows.items():
        q = q_rows.get(rid)
        out[rid] = {
            "rfq_id": rid,
            "action": d.get("action"),
            "reason": d.get("reason"),
            "fair_no": d.get("fair_no"),
            "quote_price": d.get("quote_price"),
            "quote_state": q.get("state") if q else None,
        }
    return out


@pytest.mark.skipif(not os.path.exists(S2_INTAKE_BIN), reason="s2-intake release binary not built")
def test_real_s2_intake_sigkill_restart_core_survives_and_matches_reference(tmp_path):
    """Integration: SIGKILL real s2-intake mid-run, relaunch on same socket dir, assert core reconnects & parity."""
    from mlb.execution.kalshi.espn_tipoff import GameState, GameStateSnapshot
    import parity_replay

    now_wall = time.time()
    tape_path = tmp_path / "tape.jsonl"
    _write_test_tape(str(tape_path), now_wall - 1.0)
    tip = now_wall + 7200.0
    snap = GameStateSnapshot(
        games={
            "nba:2026-12-30:CHI@MIA": GameState("nba:2026-12-30:CHI@MIA", "e1", tip, "pre", "STATUS_SCHEDULED", "MIA", "CHI"),
            "nba:2026-12-30:POR@BOS": GameState("nba:2026-12-30:POR@BOS", "e2", tip, "pre", "STATUS_SCHEDULED", "BOS", "POR"),
        },
        fetched_at=now_wall,
    )

    def _rfq_rec(at_ms: float, rid: str, target_cost: str = "10.00") -> dict:
        return {
            "at_ms": at_ms,
            "frame": json.dumps({
                "type": "rfq_created",
                "msg": {
                    "id": rid,
                    "market_ticker": "KXMVECROSS-TEST",
                    "mve_selected_legs": _nba_legs(),
                    "target_cost_dollars": target_cost,
                    "created_ts": _iso_z(now_wall - 0.5),
                },
            }),
        }

    def _write_replay(path, recs):
        with open(path, "w", encoding="utf-8") as fh:
            for r in recs:
                fh.write(json.dumps(r) + "\n")

    # Corpus 1: pre-1 commits, inflight-1 gets held in worker pool while s2-intake #1 is SIGKILLed.
    corpus1 = [
        _rfq_rec(0.0, "pre-1", "10.00"),
        _rfq_rec(40.0, "inflight-1", "12.00"),
        _rfq_rec(8000.0, "never-sent-1", "10.00"),
    ]
    # Corpus 2: remaining RFQs + stale drop + lifecycle event after s2-intake restarts.
    corpus2 = [
        _rfq_rec(0.0, "post-1", "10.00"),
        _rfq_rec(25.0, "post-2", "11.00"),
        _rfq_rec(50.0, "post-3", "12.00"),
        {
            "at_ms": 60.0,
            "frame": json.dumps({
                "type": "rfq_created",
                "msg": {
                    "id": "post-stale",
                    "market_ticker": "KXMVECROSS-TEST",
                    "mve_selected_legs": _nba_legs(),
                    "target_cost_dollars": "10.00",
                    "created_ts": _iso_z(now_wall - 120.0),
                },
            }),
        },
        {
            "at_ms": 70.0,
            "frame": json.dumps({
                "type": "quote_accepted",
                "msg": {"quote_id": "vq-post-none", "accepted_side": "no"},
            }),
        },
    ]

    # Reference uninterrupted run on pre-1 + post-1..3 (same RFQs both runs decide).
    ref_sock = tmp_path / "ref_socks"
    ref_state = tmp_path / "ref_state"
    ref_replay = tmp_path / "ref.ndjson"
    ref_metrics = tmp_path / "ref_intake.json"
    ref_sock.mkdir()
    ref_state.mkdir()
    _write_replay(ref_replay, [
        _rfq_rec(0.0, "pre-1", "10.00"),
        _rfq_rec(10.0, "post-1", "10.00"),
        _rfq_rec(20.0, "post-2", "11.00"),
        _rfq_rec(30.0, "post-3", "12.00"),
    ])

    ref_proc = subprocess.Popen(
        [
            S2_INTAKE_BIN,
            "--mode", "replay",
            "--replay-file", str(ref_replay),
            "--metrics-out", str(ref_metrics),
            "--socket-dir", str(ref_sock),
            "--external-consumer",
            "--drain-timeout-s", "20",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        ref_rt = core_runtime.S2CoreRuntime(
            socket_dir=str(ref_sock),
            state_dir=str(ref_state),
            tape_path=str(tape_path),
            shadow=True,
            pool_size=2,
            espn_state=lambda: snap,
            clock=lambda: now_wall,
            connect_timeout_s=10.0,
            start_tape_poller=False,
            reconnect=False,
        )
        asyncio.run(ref_rt.run(install_signal_handlers=False))
        ref_proc.communicate(timeout=15)
        assert ref_proc.returncode == 0
    finally:
        if ref_proc.poll() is None:
            ref_proc.kill()
            ref_proc.wait(timeout=5)

    # Restart run: real s2-intake #1 -> SIGKILL -> relaunch real s2-intake #2 on same socket_dir.
    sock_dir = tmp_path / "socks"
    state_dir = tmp_path / "state"
    r1_path = tmp_path / "replay1.ndjson"
    r2_path = tmp_path / "replay2.ndjson"
    m1_path = tmp_path / "intake1.json"
    m2_path = tmp_path / "intake2.json"
    sock_dir.mkdir()
    state_dir.mkdir()
    _write_replay(r1_path, corpus1)
    _write_replay(r2_path, corpus2)

    inflight_entered = threading.Event()
    release_inflight = threading.Event()
    credit_log: list[tuple[int, int, str | None]] = []
    orig_send_credit = RustIntakeClient.send_credit

    async def _spy_send_credit(self, n=1, *, rfq_id=None, gen=None):
        credit_log.append((int(gen if gen is not None else self.work_gen), int(n), rfq_id))
        return await orig_send_credit(self, n, rfq_id=rfq_id, gen=gen)

    def _spawn_intake(replay_file, metrics_file):
        return subprocess.Popen(
            [
                S2_INTAKE_BIN,
                "--mode", "replay",
                "--replay-file", str(replay_file),
                "--metrics-out", str(metrics_file),
                "--socket-dir", str(sock_dir),
                "--external-consumer",
                "--drain-timeout-s", "20",
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )

    async def _run_restart_scenario():
        runtime = core_runtime.S2CoreRuntime(
            socket_dir=str(sock_dir),
            state_dir=str(state_dir),
            tape_path=str(tape_path),
            shadow=True,
            pool_size=2,
            espn_state=lambda: snap,
            clock=lambda: now_wall,
            connect_timeout_s=10.0,
            start_tape_poller=False,
            reconnect=True,
            reconnect_initial_backoff_s=0.05,
            reconnect_max_backoff_s=0.2,
        )

        orig_pool_eval = runtime._pool_eval_sync

        def _gated_pool_eval(slot_idx, asm):
            if asm.rfq_id == "inflight-1":
                inflight_entered.set()
                release_inflight.wait(timeout=15.0)
            return orig_pool_eval(slot_idx, asm)

        runtime._pool_eval_sync = _gated_pool_eval  # type: ignore[method-assign]

        proc1 = _spawn_intake(r1_path, m1_path)
        proc2 = None
        run_task = asyncio.create_task(runtime.run(install_signal_handlers=False))
        try:
            # Wait for inflight-1 to be genuinely executing inside the worker pool on gen 1.
            deadline = time.monotonic() + 15.0
            while not inflight_entered.is_set() and time.monotonic() < deadline:
                await asyncio.sleep(0.01)
            assert inflight_entered.is_set(), "inflight-1 never entered worker pool"
            assert not run_task.done(), "core_runtime exited before kill"

            # Wait briefly for pre-1 to commit on gen 1.
            deadline = time.monotonic() + 10.0
            while runtime.stats["committed"] < 1 and time.monotonic() < deadline:
                await asyncio.sleep(0.01)
            assert runtime.stats["committed"] == 1

            # SIGKILL s2-intake #1 while inflight-1 is still held in the worker pool.
            proc1.kill()
            proc1.wait(timeout=5)

            # Wait for core_runtime to detect EOF and abandon generation 1 while staying alive.
            deadline = time.monotonic() + 10.0
            while runtime._abandoned_through_gen < 1 and time.monotonic() < deadline:
                await asyncio.sleep(0.01)
            assert runtime._abandoned_through_gen >= 1
            assert not run_task.done(), "core_runtime exited on s2-intake SIGKILL!"

            # Relaunch real s2-intake #2 against the SAME socket_dir with remaining corpus.
            proc2 = _spawn_intake(r2_path, m2_path)

            # Wait for all 3 lanes to reconnect and post-1..post-3 to commit on gen 2.
            deadline = time.monotonic() + 20.0
            while (
                runtime.stats["committed"] < 4
                or runtime.client is None
                or runtime.client.work_reconnects < 1
                or runtime.client.lifecycle_reconnects < 1
                or runtime.client.drops_reconnects < 1
                or runtime.stats["drops_funnel"] < 1
                or runtime.stats["lifecycle"] < 1
            ) and time.monotonic() < deadline:
                await asyncio.sleep(0.02)

            assert not run_task.done(), "core_runtime died during/after reconnect"
            assert runtime.client is not None
            assert runtime.client.work_gen == 2
            assert runtime.client.work_reconnects == 1
            assert runtime.client.lifecycle_reconnects == 1
            assert runtime.client.drops_reconnects == 1

            # Release the abandoned gen-1 worker evaluation AFTER reconnect and gen-2 commits.
            release_inflight.set()

            deadline = time.monotonic() + 10.0
            while runtime.stats["abandoned_on_reconnect"] < 1 and time.monotonic() < deadline:
                await asyncio.sleep(0.02)

            # Request clean shutdown now that replay #2 has drained.
            runtime.request_stop()
            summary = await asyncio.wait_for(run_task, timeout=10.0)
            proc2.communicate(timeout=15)
            assert proc2.returncode == 0
            return summary
        finally:
            release_inflight.set()
            if proc1.poll() is None:
                proc1.kill()
                proc1.wait(timeout=5)
            if proc2 is not None and proc2.poll() is None:
                proc2.kill()
                proc2.wait(timeout=5)
            if not run_task.done():
                runtime.request_stop()
                await asyncio.wait_for(run_task, timeout=10.0)

    RustIntakeClient.send_credit = _spy_send_credit
    try:
        summary = asyncio.run(_run_restart_scenario())
    finally:
        RustIntakeClient.send_credit = orig_send_credit

    assert summary["work_gen"] == 2
    assert summary["stats"]["work_reconnects"] == 1
    assert summary["stats"]["lifecycle_reconnects"] == 1
    assert summary["stats"]["drops_reconnects"] == 1
    assert summary["stats"]["committed"] == 4  # pre-1 + post-1, post-2, post-3
    assert summary["stats"]["abandoned_on_reconnect"] == 1
    assert summary["stats"]["drops_funnel"] == 1
    assert summary["stats"]["lifecycle"] == 1

    # Initial credit window (n = pool_size = 2) issued exactly once for gen 2;
    # no gen-1 credits issued after gen-2 began.
    first_gen2_idx = next(i for i, (g, _n, _rid) in enumerate(credit_log) if g == 2)
    assert credit_log[first_gen2_idx] == (2, 2, None)
    assert all(g == 2 for g, _n, _rid in credit_log[first_gen2_idx:])

    # Abandoned eval must NEVER appear in journal decisions; pre-1 + post-1..3 must match ref.
    ref_outcomes = _extract_journal_outcomes(str(ref_state / "journal.sqlite3"))
    cand_outcomes = _extract_journal_outcomes(str(state_dir / "journal.sqlite3"))
    assert "inflight-1" not in cand_outcomes
    common_ids = sorted(set(ref_outcomes) & set(cand_outcomes))
    assert common_ids == ["post-1", "post-2", "post-3", "pre-1"]

    diff = parity_replay._diff_reports(
        {"code_dir": "ref", "n_rfqs": len(common_ids), "outcomes": [ref_outcomes[k] for k in common_ids]},
        {"code_dir": "cand", "n_rfqs": len(common_ids), "outcomes": [cand_outcomes[k] for k in common_ids]},
    )
    assert diff["outcome_diff_count"] == 0, f"parity diff after restart: {diff}"
