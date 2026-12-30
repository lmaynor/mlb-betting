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

    async def _wrapped_credit(self, n=1, *, rfq_id=None):
        order.append(f"credit:{n}")
        return await orig_send_credit(self, n, rfq_id=rfq_id)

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
