"""OPS-223 service-level QUOTES_STOP rehearsal (gate 44).

Drives the full service stack exactly as `runner.main()` assembles it via fresh
subprocesses running `tests/stop_rehearsal_driver.py` (no network, no credentials,
no venue contact; all state lives under pytest tmp dirs).
"""

from __future__ import annotations

import ast
import json
import os
import re
import subprocess
import sys
from pathlib import Path

from journal import Q_ACKED, Q_SEND_UNCERTAIN, Q_SENT
from runner import QUOTES_STOP_TS

_PKG_DIR = Path(__file__).resolve().parent.parent
_DRIVER = _PKG_DIR / "tests" / "stop_rehearsal_driver.py"
STOP = QUOTES_STOP_TS


def _run_driver(state_dir: Path, now: float, prefix: str, *extra: str) -> dict:
    result_path = state_dir / f"result_{prefix}.json"
    cmd = [
        sys.executable,
        str(_DRIVER),
        "--state-dir", str(state_dir),
        "--now", str(now),
        "--rfq-prefix", prefix,
        "--result", str(result_path),
        *extra,
    ]
    proc = subprocess.run(cmd, cwd=str(_PKG_DIR), capture_output=True, text=True)
    assert proc.returncode == 0, (
        f"driver failed (rc={proc.returncode}) for prefix={prefix!r}:\n"
        f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}"
    )
    return json.loads(result_path.read_text(encoding="utf-8"))


def _venue(state_dir: Path) -> tuple[list[dict], list[dict]]:
    log_path = state_dir / "venue_log.jsonl"
    if not log_path.exists():
        return [], []
    sends: list[dict] = []
    deletes: list[dict] = []
    for line in log_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rec = json.loads(line)
        if rec.get("op") == "send_quote":
            sends.append(rec)
        elif rec.get("op") == "delete_quote":
            deletes.append(rec)
    return sends, deletes


def test_service_transmits_just_before_stop(tmp_path: Path):
    res = _run_driver(tmp_path, STOP - 1.0, "rh-pre")
    sends, _deletes = _venue(tmp_path)
    assert res["action"] == "QUOTE"
    assert res["quote_state"] in (Q_SENT, Q_ACKED)
    assert res["venue_sends"] == 1
    assert len(sends) == 1


def test_campaign_restart_sequence(tmp_path: Path):
    # A1: pre-stop start transmits once.
    a1 = _run_driver(tmp_path, STOP - 120.0, "rh-a1")
    sends, _deletes = _venue(tmp_path)
    assert a1["action"] == "QUOTE"
    assert a1["quote_state"] in (Q_SENT, Q_ACKED)
    assert len(sends) == 1

    # A2: fresh process at exact stop; freshly constructed guard refuses.
    a2 = _run_driver(tmp_path, STOP, "rh-a2")
    sends, _deletes = _venue(tmp_path)
    assert a2["action"] == "QUOTE"
    assert a2["quote_state"] == Q_SEND_UNCERTAIN
    assert a2["sends_paused"] is True
    assert len(sends) == 1

    # A3: fresh process post-stop with carried durable state still does not transmit.
    a3 = _run_driver(tmp_path, STOP + 3600.0, "rh-a3")
    sends, _deletes = _venue(tmp_path)
    assert a3["venue_sends"] == 1
    assert len(sends) == 1

    # A4: fresh process post-stop cancels A1's pre-stop resting quote through the guard.
    a4 = _run_driver(tmp_path, STOP + 7200.0, "rh-a4", "--cancel-resting")
    sends, deletes = _venue(tmp_path)
    assert len(sends) == 1
    delete_ids = [d["args"][0] for d in deletes]
    assert f"vq-{a1['rfq_id']}" in delete_ids
    assert f"vq-{a1['rfq_id']}" in a4["venue_deletes"]
    assert a4["cancelled"] >= 1


def test_poststop_fresh_journal_guard_fires(tmp_path: Path):
    res = _run_driver(tmp_path, STOP + 3600.0, "rh-fresh-post")
    sends, _deletes = _venue(tmp_path)
    assert res["action"] == "QUOTE"
    assert res["quote_state"] == Q_SEND_UNCERTAIN
    assert res["sends_paused"] is True
    assert res["venue_sends"] == 0
    assert len(sends) == 0


def test_running_service_crossing_the_stop(tmp_path: Path):
    res = _run_driver(
        tmp_path,
        STOP - 120.0,
        "rh-cross",
        "--transition-to", str(STOP + 60.0),
    )
    sends, _deletes = _venue(tmp_path)
    step1 = res["step1"]
    step2 = res["step2"]
    assert step1["action"] == "QUOTE"
    assert step1["quote_state"] in (Q_SENT, Q_ACKED)
    assert step1["venue_sends_after_step1"] == 1
    assert step2["action"] == "QUOTE"
    assert step2["quote_state"] == Q_SEND_UNCERTAIN
    assert step2["sends_paused"] is True
    assert step2["venue_sends"] == 1
    assert len(sends) == 1


def test_send_path_enumeration():
    # 1. Verify runner.main() installs QuotesStopTransportGuard around transport.
    runner_src = (_PKG_DIR / "runner.py").read_text(encoding="utf-8")
    tree = ast.parse(runner_src, filename="runner.py")
    main_nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "main"]
    assert len(main_nodes) == 1
    main_node = main_nodes[0]
    lines = runner_src.splitlines()
    main_body_src = "\n".join(lines[main_node.lineno - 1:main_node.end_lineno])
    assert "transport=QuotesStopTransportGuard(transport)" in main_body_src

    # 2. Scan control-service modules for `.send_quote(` calls and direct venue POSTs.
    modules = [
        "runner.py", "engine.py", "kalshi_transport.py", "ttl_watchdog.py",
        "venue_reconcile.py", "fee_reconcile.py", "settlement.py", "final_read.py",
        "health_check.py", "service_guard.py", "journal.py", "candidate.py", "risk.py",
        "manifest.py", "funnel.py", "consensus_tape.py",
    ]
    call_hits: set[str] = set()
    post_hits: set[str] = set()
    def_hits: set[str] = set()
    for mod in modules:
        src = (_PKG_DIR / mod).read_text(encoding="utf-8")
        if re.search(r"\.send_quote\(", src):
            call_hits.add(mod)
        if re.search(r"def\s+send_quote\(", src):
            def_hits.add(mod)
        if re.search(r'"POST"\s*,\s*"/communications/quotes"', src):
            post_hits.add(mod)

    # Note: kalshi_transport.py defines send_quote() and issues POST /communications/quotes
    # rather than calling `.send_quote(`. Together these three files are the complete path:
    # engine's transport call, the guard's pass-through, and the transport's own venue POST.
    assert call_hits == {"engine.py", "runner.py"}
    assert post_hits == {"kalshi_transport.py"}
    assert def_hits == {"engine.py", "runner.py", "kalshi_transport.py"}
    assert (call_hits | post_hits) == {"engine.py", "runner.py", "kalshi_transport.py"}

    # 3. ttl_watchdog.py contains no reference to send_quote at all.
    watchdog_src = (_PKG_DIR / "ttl_watchdog.py").read_text(encoding="utf-8")
    assert "send_quote" not in watchdog_src
