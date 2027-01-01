"""Tests for OPS-226 S2 rust_uds live wiring, status surface, guard selection, and core launcher."""

from __future__ import annotations

import asyncio
import io
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

_PKG_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_REPO_ROOT = os.path.dirname(os.path.dirname(_PKG_DIR))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

import core_launch
import core_runtime
import health_check
import s2_service_guard as s2g
from engine import ENABLE_ENV_FLAG
from journal import Journal
from kalshi_transport import KalshiRFQTransport
from mlb.execution.kalshi.client import PROD_QUOTES_ARM_ENV
from s2_config import S2Config
from s2_engine import S2TransportGuard


class FakeKalshiClient:
    """In-memory fake Kalshi client implementing the transport & read surfaces without network."""

    def __init__(self, *, exchange_index: int = 1, cash: str = "100.00"):
        self.exchange_index = exchange_index
        self.cash = cash
        self.requests: list[tuple[str, str, dict | None, dict | None]] = []
        self.post_bodies: list[dict] = []
        self.deleted: list[str] = []
        self.confirmed: list[tuple[str, str]] = []
        self._quote_seq = 0

    def request(
        self,
        method: str,
        path: str,
        body: dict | None = None,
        params: dict | None = None,
        max_retries: int | None = None,
    ) -> dict:
        self.requests.append((method, path, body, params))
        if method == "GET" and path == "/portfolio/balance":
            return {
                "balance_dollars": self.cash,
                "portfolio_value_dollars": self.cash,
                "balance_breakdown": [
                    {"exchange_index": self.exchange_index, "balance": self.cash}
                ],
            }
        if method == "GET" and path == "/account/limits":
            return {"tier": "basic", "read_limit": 20, "write_limit": 10}
        if method == "GET" and path == "/communications/quotes":
            return {"quotes": [], "cursor": None}
        if method == "POST" and path == "/communications/quotes":
            self._quote_seq += 1
            if body is not None:
                self.post_bodies.append(dict(body))
            return {"id": f"vq-fake-{self._quote_seq}"}
        return {}

    def delete_quote(self, venue_quote_id: str) -> None:
        self.deleted.append(venue_quote_id)

    def confirm_quote(self, venue_quote_id: str, rfq_id: str) -> None:
        self.confirmed.append((venue_quote_id, rfq_id))


def _patch_live_deps(monkeypatch, client: FakeKalshiClient) -> None:
    monkeypatch.delenv(PROD_QUOTES_ARM_ENV, raising=False)
    monkeypatch.delenv(ENABLE_ENV_FLAG, raising=False)
    monkeypatch.setattr(
        core_runtime, "load_kalshi_credentials", lambda _env: ("fake-kid", b"fake-pem")
    )
    monkeypatch.setattr(
        core_runtime, "_build_client", lambda env, _arm, _k, _p: (client, env)
    )
    monkeypatch.setattr(core_runtime, "measure_server_clock_offset", lambda _c: 0.0)


def _make_tape(tmp_path: Path) -> Path:
    tape = tmp_path / "tape.jsonl"
    tape.write_text("", encoding="utf-8")
    return tape


def test_live_prep_builds_guarded_transport_and_arms(tmp_path, monkeypatch):
    state_dir = tmp_path / "state"
    tape_path = _make_tape(tmp_path)
    fake_client = FakeKalshiClient()
    _patch_live_deps(monkeypatch, fake_client)

    runtime = core_runtime.S2CoreRuntime(
        socket_dir=str(tmp_path / "socks"),
        state_dir=str(state_dir),
        tape_path=str(tape_path),
        shadow=False,
        env_name="production",
        arm=True,
        serial=True,
    )
    transport = runtime._live_startup_prep()
    assert isinstance(transport, KalshiRFQTransport)
    assert transport.client is fake_client
    assert runtime._live_recovery_done is True

    runtime._build_state()
    try:
        assert runtime.engine is not None
        assert runtime.engine.armed is True
        assert isinstance(runtime.engine.transport, S2TransportGuard)
        assert runtime.engine.transport._transport is runtime.transport
    finally:
        runtime._close_state()


def test_live_send_shape_matches_python_path(tmp_path, monkeypatch):
    state_dir = tmp_path / "state"
    tape_path = _make_tape(tmp_path)
    fake_client = FakeKalshiClient()
    _patch_live_deps(monkeypatch, fake_client)

    runtime = core_runtime.S2CoreRuntime(
        socket_dir=str(tmp_path / "socks"),
        state_dir=str(state_dir),
        tape_path=str(tape_path),
        shadow=False,
        env_name="production",
        arm=True,
        serial=True,
    )
    runtime._live_startup_prep()
    runtime._build_state()
    try:
        assert runtime.engine is not None
        rfq_id = "rfq-shape-1"
        now = time.time()
        runtime.engine.transport.send_quote(
            rfq_id, "0.40", "0.55", constituent_timestamps=[now]
        )

        ref_client = FakeKalshiClient()
        ref_transport = KalshiRFQTransport(ref_client)
        ref_transport.send_quote(rfq_id, "0.40", "0.55")

        assert len(fake_client.post_bodies) == 1
        assert fake_client.post_bodies[0] == ref_client.post_bodies[0]

        runtime._rfq_cache[rfq_id] = {"id": rfq_id, "allowed_leg_misses": 2}
        runtime.engine.transport.send_quote(
            rfq_id, "0.40", "0.55", constituent_timestamps=[now]
        )
        assert len(fake_client.post_bodies) == 2
        assert fake_client.post_bodies[1]["allowed_leg_misses"] == 2
    finally:
        runtime._close_state()


def test_broker_built_from_env(tmp_path, monkeypatch):
    tape_path = _make_tape(tmp_path)

    # With KALSHI_RATE_BROKER_SOCKET set -> broker is constructed.
    state_with = tmp_path / "with_broker"
    client_with = FakeKalshiClient()
    _patch_live_deps(monkeypatch, client_with)
    monkeypatch.setenv("KALSHI_RATE_BROKER_SOCKET", "/tmp/fake.sock")
    rt_with = core_runtime.S2CoreRuntime(
        socket_dir=str(tmp_path / "socks1"),
        state_dir=str(state_with),
        tape_path=str(tape_path),
        shadow=False,
        env_name="production",
        arm=True,
        serial=True,
    )
    rt_with._live_startup_prep()
    rt_with._build_state()
    try:
        assert rt_with.engine is not None
        assert rt_with.engine.broker is not None
    finally:
        rt_with._close_state()

    # Without KALSHI_RATE_BROKER_SOCKET -> broker is None.
    state_without = tmp_path / "without_broker"
    client_without = FakeKalshiClient()
    _patch_live_deps(monkeypatch, client_without)
    monkeypatch.delenv("KALSHI_RATE_BROKER_SOCKET", raising=False)
    rt_without = core_runtime.S2CoreRuntime(
        socket_dir=str(tmp_path / "socks2"),
        state_dir=str(state_without),
        tape_path=str(tape_path),
        shadow=False,
        env_name="production",
        arm=True,
        serial=True,
    )
    rt_without._live_startup_prep()
    rt_without._build_state()
    try:
        assert rt_without.engine is not None
        assert rt_without.engine.broker is None
    finally:
        rt_without._close_state()


def test_canary_marker_applies_five_dollar_cap(tmp_path, monkeypatch):
    tape_path = _make_tape(tmp_path)
    fake_client = FakeKalshiClient()
    _patch_live_deps(monkeypatch, fake_client)

    state_canary = tmp_path / "canary"
    state_canary.mkdir()
    (state_canary / "canary_5usd.active").write_text("1\n", encoding="utf-8")

    rt_canary = core_runtime.S2CoreRuntime(
        socket_dir=str(tmp_path / "socks1"),
        state_dir=str(state_canary),
        tape_path=str(tape_path),
        shadow=False,
        env_name="production",
        arm=True,
        serial=True,
    )
    assert rt_canary.s2_cfg.per_quote_cap == 5.00
    rt_canary._live_startup_prep()

    j = Journal(rt_canary.journal_path)
    try:
        evs = j._c.execute(
            "SELECT payload_json FROM events WHERE kind = 's2_canary_cap_applied'"
        ).fetchall()
        assert len(evs) == 1
        assert json.loads(evs[0]["payload_json"])["per_quote_cap"] == 5.00
    finally:
        j.close()

    state_plain = tmp_path / "plain"
    rt_plain = core_runtime.S2CoreRuntime(
        socket_dir=str(tmp_path / "socks2"),
        state_dir=str(state_plain),
        tape_path=str(tape_path),
        shadow=False,
        env_name="production",
        arm=True,
        serial=True,
    )
    assert rt_plain.s2_cfg.per_quote_cap == 25.00


def test_pause_marker_exits_before_client(tmp_path, monkeypatch):
    state_dir = tmp_path / "paused"
    state_dir.mkdir()
    (state_dir / "pause.active").write_text(
        json.dumps({"reason": "deliberate pause", "set_by": "test", "ts": 1.0}),
        encoding="utf-8",
    )
    tape_path = _make_tape(tmp_path)

    def _forbid_client(*_args, **_kwargs):
        raise AssertionError("_build_client must not be called when paused")

    monkeypatch.setattr(core_runtime, "_build_client", _forbid_client)
    monkeypatch.setattr(core_runtime, "load_kalshi_credentials", _forbid_client)

    runtime = core_runtime.S2CoreRuntime(
        socket_dir=str(tmp_path / "socks"),
        state_dir=str(state_dir),
        tape_path=str(tape_path),
        shadow=False,
        env_name="production",
        arm=True,
        serial=True,
    )
    summary = asyncio.run(runtime.run(install_signal_handlers=False))
    assert runtime.startup_exit_code == 0
    assert summary["startup_exit"] == 0

    st = json.loads((state_dir / "runner_status.json").read_text(encoding="utf-8"))
    assert st["mode"] == "paused"
    assert st["paused"] is True


def test_killed_journal_recovery_exit(tmp_path, monkeypatch):
    state_dir = tmp_path / "killed"
    state_dir.mkdir()
    j = Journal(str(state_dir / "journal.sqlite3"))
    j.trip_kill("prior_kill", ts=1000.0)
    j.close()

    tape_path = _make_tape(tmp_path)
    fake_client = FakeKalshiClient()
    _patch_live_deps(monkeypatch, fake_client)

    runtime = core_runtime.S2CoreRuntime(
        socket_dir=str(tmp_path / "socks"),
        state_dir=str(state_dir),
        tape_path=str(tape_path),
        shadow=False,
        env_name="production",
        arm=True,
        serial=True,
    )
    summary = asyncio.run(runtime.run(install_signal_handlers=False))
    assert runtime.startup_exit_code == 0
    assert summary["startup_exit"] == 0

    st = json.loads((state_dir / "runner_status.json").read_text(encoding="utf-8"))
    assert st["mode"] == "killed_recovery"
    assert st["killed"] is True


def test_probe_pending_refusal(tmp_path, monkeypatch):
    state_dir = tmp_path / "probe"
    tape_path = _make_tape(tmp_path)
    monkeypatch.setattr(core_runtime, "PROBE_PENDING", True)
    monkeypatch.setattr(
        core_runtime, "PROBE_PENDING_MARKERS", {"probe_gate": "unconfirmed"}
    )

    cfg = S2Config(require_probe_confirmation=True)
    runtime = core_runtime.S2CoreRuntime(
        socket_dir=str(tmp_path / "socks"),
        state_dir=str(state_dir),
        tape_path=str(tape_path),
        shadow=False,
        env_name="production",
        arm=True,
        s2_cfg=cfg,
        serial=True,
    )
    summary = asyncio.run(runtime.run(install_signal_handlers=False))
    assert runtime.startup_exit_code == 1
    assert summary["startup_exit"] == 1
    assert (state_dir / "s2_arm_refused_probe_pending.json").exists()


def test_envelope_halt_blocks_arm(tmp_path, monkeypatch):
    state_dir = tmp_path / "env_halt"
    state_dir.mkdir()
    j = Journal(str(state_dir / "journal.sqlite3"))
    j.meta_set("s2_envelope_halt", "test_envelope_breach")
    assert j.killed is False
    j.close()

    tape_path = _make_tape(tmp_path)
    fake_client = FakeKalshiClient()
    _patch_live_deps(monkeypatch, fake_client)

    runtime = core_runtime.S2CoreRuntime(
        socket_dir=str(tmp_path / "socks"),
        state_dir=str(state_dir),
        tape_path=str(tape_path),
        shadow=False,
        env_name="production",
        arm=True,
        serial=True,
    )
    with pytest.raises(core_runtime.LiveStartupExit) as exc_info:
        runtime._live_startup_prep()
    assert exc_info.value.code == 0

    st = json.loads((state_dir / "runner_status.json").read_text(encoding="utf-8"))
    assert st["mode"] == "halted_before_arm"
    assert st["envelope_halted"] is True
    assert st["armed"] is False


def test_status_surface_shadow_run(tmp_path, monkeypatch):
    state_dir = tmp_path / "shadow_status"
    tape_path = _make_tape(tmp_path)
    monkeypatch.setattr(core_runtime, "STATUS_INTERVAL_S", 0.05)

    runtime = core_runtime.S2CoreRuntime(
        socket_dir=str(tmp_path / "socks"),
        state_dir=str(state_dir),
        tape_path=str(tape_path),
        shadow=True,
        serial=True,
        start_tape_poller=False,
    )
    runtime._build_state()
    expected_keys = set(runtime.runner.status_payload(time.time()).keys())

    async def _run_status() -> None:
        task = asyncio.create_task(runtime._status_loop())
        await asyncio.sleep(0.2)
        runtime.request_stop()
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)

    try:
        asyncio.run(_run_status())
    finally:
        runtime._close_state()

    fresh, parsed = health_check.read_heartbeat(runtime.status_path, time.time())
    assert fresh is True
    assert isinstance(parsed, dict)
    assert expected_keys.issubset(set(parsed.keys()))
    assert parsed["ws_connects"] == 0

    age = s2g._status_ts_age_s(str(state_dir))
    assert age is not None
    assert 0.0 <= age < 5.0


# ---- Guard selection tests ----


_PYTHON_UNIT_BODY = "[Unit]\nDescription=python runner\n"
_CORE_UNIT_BODY = "[Unit]\nDescription=rust core runner\n"


def _guard_state(tmp_path: Path, *, intake_mode: str | None = None, paused: bool = False):
    state_dir = tmp_path / "s2state"
    state_dir.mkdir()
    (state_dir / s2g.UNIT_NAME).write_text(_PYTHON_UNIT_BODY, encoding="utf-8")
    (state_dir / s2g.CORE_UNIT_NAME).write_text(_CORE_UNIT_BODY, encoding="utf-8")
    jpath = state_dir / "journal.sqlite3"
    j = Journal(str(jpath))
    j.close()
    if intake_mode is not None:
        (state_dir / s2g.INTAKE_MODE_FILENAME).write_text(intake_mode, encoding="utf-8")
    if paused:
        (state_dir / "pause.active").write_text(
            json.dumps({"reason": "paused", "set_by": "test", "ts": 1.0}),
            encoding="utf-8",
        )
    etc_dir = tmp_path / "etc"
    etc_dir.mkdir()
    return state_dir, str(jpath), etc_dir


def test_guard_selection_default_no_intake_mode_file(tmp_path):
    state_dir, jpath, etc_dir = _guard_state(tmp_path)
    dest = etc_dir / s2g.UNIT_NAME
    dest.write_text(_PYTHON_UNIT_BODY, encoding="utf-8")
    calls: list[list[str]] = []

    def fake_run(cmd: list[str]) -> tuple[int, str]:
        calls.append(cmd)
        return 0, "active"

    stdout = io.StringIO()
    rc = s2g.ensure_service(
        state_dir=str(state_dir),
        journal_path=jpath,
        unit_dest=str(dest),
        run_fn=fake_run,
        stdout=stdout,
    )
    assert rc == 0
    assert stdout.getvalue() == ""
    assert calls == [["systemctl", "is-active", s2g.UNIT_NAME]]
    assert not any(s2g.CORE_UNIT_NAME in " ".join(c) for c in calls)


def test_guard_selection_rust_uds_installs_starts_and_stops_python_unit(tmp_path):
    state_dir, jpath, etc_dir = _guard_state(tmp_path, intake_mode="rust_uds\n")
    dest = etc_dir / s2g.CORE_UNIT_NAME
    calls: list[list[str]] = []

    def fake_run(cmd: list[str]) -> tuple[int, str]:
        calls.append(cmd)
        if cmd == ["systemctl", "is-active", s2g.CORE_UNIT_NAME]:
            return 3, "inactive"
        if cmd == ["systemctl", "is-active", s2g.UNIT_NAME]:
            return 0, "active"
        return 0, ""

    stdout = io.StringIO()
    rc = s2g.ensure_service(
        state_dir=str(state_dir),
        journal_path=jpath,
        unit_dest=str(dest),
        run_fn=fake_run,
        stdout=stdout,
    )
    assert rc == 0
    assert dest.read_text(encoding="utf-8") == _CORE_UNIT_BODY
    assert ["systemctl", "enable", s2g.CORE_UNIT_NAME] in calls
    assert ["systemctl", "stop", s2g.UNIT_NAME] in calls
    assert ["systemctl", "start", s2g.CORE_UNIT_NAME] in calls
    stop_idx = calls.index(["systemctl", "stop", s2g.UNIT_NAME])
    start_idx = calls.index(["systemctl", "start", s2g.CORE_UNIT_NAME])
    assert stop_idx < start_idx
    alert = json.loads(stdout.getvalue().strip())
    assert "python_unit_stopped" in alert["actions"]
    assert "unit_installed" in alert["actions"]
    assert "service_started" in alert["actions"]


def test_guard_selection_rust_uds_paused_no_start_commands(tmp_path):
    state_dir, jpath, etc_dir = _guard_state(tmp_path, intake_mode="rust_uds", paused=True)
    dest = etc_dir / s2g.CORE_UNIT_NAME
    dest.write_text(_CORE_UNIT_BODY, encoding="utf-8")
    calls: list[list[str]] = []

    def fake_run(cmd: list[str]) -> tuple[int, str]:
        calls.append(cmd)
        if cmd[:2] == ["systemctl", "is-active"]:
            return 3, "inactive"
        return 0, ""

    stdout = io.StringIO()
    rc = s2g.ensure_service(
        state_dir=str(state_dir),
        journal_path=jpath,
        unit_dest=str(dest),
        run_fn=fake_run,
        stdout=stdout,
    )
    assert rc == 0
    assert not any(c[:2] == ["systemctl", "start"] for c in calls)
    assert not any(c[:2] == ["systemctl", "restart"] for c in calls)
    assert stdout.getvalue() == ""


def test_guard_selection_garbage_intake_mode_fails_safe_to_python_direct(tmp_path):
    state_dir, jpath, etc_dir = _guard_state(tmp_path, intake_mode="garbage_mode\n")
    assert s2g.read_intake_mode(str(state_dir)) == s2g.MODE_PYTHON_DIRECT
    dest = etc_dir / s2g.UNIT_NAME
    calls: list[list[str]] = []

    def fake_run(cmd: list[str]) -> tuple[int, str]:
        calls.append(cmd)
        if cmd[:2] == ["systemctl", "is-active"]:
            return 3, "inactive"
        return 0, ""

    stdout = io.StringIO()
    rc = s2g.ensure_service(
        state_dir=str(state_dir),
        journal_path=jpath,
        unit_dest=str(dest),
        run_fn=fake_run,
        stdout=stdout,
    )
    assert rc == 0
    assert ["systemctl", "enable", s2g.UNIT_NAME] in calls
    assert ["systemctl", "start", s2g.UNIT_NAME] in calls
    assert not any(
        s2g.CORE_UNIT_NAME in c and c[1] in ("enable", "start", "restart")
        for c in calls
    )


def test_guard_selection_python_direct_stops_active_core_unit(tmp_path):
    state_dir, jpath, etc_dir = _guard_state(tmp_path, intake_mode="python_direct\n")
    dest = etc_dir / s2g.UNIT_NAME
    (etc_dir / s2g.CORE_UNIT_NAME).write_text(_CORE_UNIT_BODY, encoding="utf-8")
    calls: list[list[str]] = []

    def fake_run(cmd: list[str]) -> tuple[int, str]:
        calls.append(cmd)
        if cmd == ["systemctl", "is-active", s2g.UNIT_NAME]:
            return 3, "inactive"
        if cmd == ["systemctl", "is-active", s2g.CORE_UNIT_NAME]:
            return 0, "active"
        return 0, ""

    stdout = io.StringIO()
    rc = s2g.ensure_service(
        state_dir=str(state_dir),
        journal_path=jpath,
        unit_dest=str(dest),
        run_fn=fake_run,
        stdout=stdout,
    )
    assert rc == 0
    assert ["systemctl", "stop", s2g.CORE_UNIT_NAME] in calls
    assert ["systemctl", "start", s2g.UNIT_NAME] in calls
    stop_idx = calls.index(["systemctl", "stop", s2g.CORE_UNIT_NAME])
    start_idx = calls.index(["systemctl", "start", s2g.UNIT_NAME])
    assert stop_idx < start_idx
    alert = json.loads(stdout.getvalue().strip())
    assert "core_unit_stopped" in alert["actions"]


# ---- Live launcher tests ----


def test_live_launch_refuses_when_paused(tmp_path, monkeypatch, capsys):
    state_dir = tmp_path / "paused_launch"
    state_dir.mkdir()
    (state_dir / "pause.active").write_text(
        json.dumps({"reason": "maintenance window", "set_by": "test", "ts": 1.0}),
        encoding="utf-8",
    )

    def _forbid(*_args, **_kwargs):
        raise AssertionError("must not spawn or load credentials when paused")

    monkeypatch.setattr(subprocess, "Popen", _forbid)
    monkeypatch.setattr(core_launch.secrets_loader, "load_kalshi_credentials", _forbid)

    plan = core_launch.build_launch_plan(state_dir=state_dir)
    assert plan["paused"] is True
    assert "--arm" in plan["core_cmd"]
    assert "--shadow" not in plan["core_cmd"]
    assert "--mode" in plan["intake_cmd"] and "live" in plan["intake_cmd"]

    rc = core_launch.main(["--state-dir", str(state_dir)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "maintenance window" in out
