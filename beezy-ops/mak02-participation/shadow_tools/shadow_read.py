#!/usr/bin/env python3
"""OPS-226 S2 pure-speed Step 4: post-run shadow journal reader check.

Copies the shadow SQLite stores into a temporary directory via SQLite backup
(so the shadow DBs are never modified), runs `s2_read.build_read(...)` (the
same entry point `parity_replay.py` invokes) and `final_read`'s read-only
funnel/integrity checks, captures any Python warnings or exceptions as schema
warnings/errors, and reports summary counts of shadow decisions by
`(action, reason)` plus funnel intake drops.
"""

from __future__ import annotations

import argparse
from dataclasses import replace
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
from typing import Any
import urllib.parse
import warnings

_THIS_DIR = Path(__file__).resolve().parent
_PKG_DIR = _THIS_DIR.parent
_REPO_ROOT = _PKG_DIR.parent.parent
if str(_PKG_DIR) not in sys.path:
    sys.path.insert(0, str(_PKG_DIR))
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

DEFAULT_SHADOW_DIR = "~/workspace/beezy/mak02-participation-s2-shadow"


def _open_ro(path: Path) -> sqlite3.Connection:
    quoted = urllib.parse.quote(str(path.resolve()), safe="/")
    conn = sqlite3.connect(f"file:{quoted}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _backup_ro(src: Path, dst: Path) -> None:
    src_conn = _open_ro(src)
    dst_conn = sqlite3.connect(str(dst))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()


def _summarize_decisions(journal_path: Path) -> dict[str, Any]:
    conn = _open_ro(journal_path)
    try:
        rows = conn.execute(
            """
            SELECT COALESCE(action, 'NONE') AS action,
                   COALESCE(reason, 'NONE') AS reason,
                   COUNT(*) AS n
            FROM decisions
            GROUP BY action, reason
            ORDER BY n DESC, action ASC, reason ASC
            """
        ).fetchall()
        total = sum(int(r["n"]) for r in rows)
        by_action: dict[str, int] = {}
        breakdown: list[dict[str, Any]] = []
        for r in rows:
            act = str(r["action"])
            rsn = str(r["reason"])
            n = int(r["n"])
            by_action[act] = by_action.get(act, 0) + n
            breakdown.append({"action": act, "reason": rsn, "count": n})
        return {"total": total, "by_action": by_action, "by_action_reason": breakdown}
    finally:
        conn.close()


def _summarize_funnel_drops(funnel_path: Path) -> dict[str, int]:
    if not funnel_path.exists():
        return {}
    conn = _open_ro(funnel_path)
    try:
        rows = conn.execute(
            """
            SELECT decision_reason, COUNT(*) AS n
            FROM funnel_rfqs
            WHERE decision_reason IN ('STALE_AT_INTAKE', 'RFQ_DELETED_EVICTED')
            GROUP BY decision_reason
            """
        ).fetchall()
        return {str(r["decision_reason"]): int(r["n"]) for r in rows}
    finally:
        conn.close()


def check_shadow_journal(
    shadow_dir: str | Path = DEFAULT_SHADOW_DIR,
    *,
    now: float | None = None,
) -> dict[str, Any]:
    """Run S2 (`s2_read.build_read`) and `final_read` schema checks on a shadow dir."""
    import final_read
    from funnel import FunnelStore
    from journal import Journal
    from s2_clv import S2ClvStore
    from s2_config import default_s2_config
    from s2_engine import S2Engine
    import s2_read

    sdir = Path(shadow_dir).expanduser().resolve()
    j_src = sdir / "journal.sqlite3"
    f_src = sdir / "funnel.sqlite3"
    c_src = sdir / "s2_clv.sqlite3"

    if not j_src.exists():
        raise FileNotFoundError(f"shadow journal not found: {j_src}")

    reader_now = time.time() if now is None else float(now)
    schema_warnings: list[str] = []
    schema_errors: list[str] = []
    s2_read_summary: dict[str, Any] | None = None
    final_read_checks: dict[str, Any] = {}

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")

        with tempfile.TemporaryDirectory(prefix="s2-shadow-read-") as tmp:
            tmp_dir = Path(tmp)
            j_copy = tmp_dir / "journal.sqlite3"
            _backup_ro(j_src, j_copy)

            f_copy: Path | None = None
            if f_src.exists():
                f_copy = tmp_dir / "funnel.sqlite3"
                _backup_ro(f_src, f_copy)

            c_copy: Path | None = None
            if c_src.exists():
                c_copy = tmp_dir / "s2_clv.sqlite3"
                _backup_ro(c_src, c_copy)

            # 1) s2_read.build_read (same entry point as parity_replay.py).
            if c_copy is not None:
                journal = Journal(str(j_copy))
                clv_store = S2ClvStore(str(c_copy))
                cfg = replace(default_s2_config(), state_dir=str(tmp_dir), require_probe_confirmation=False)
                engine = S2Engine(
                    journal,
                    cfg=cfg,
                    transport=None,
                    armed=False,
                    clock=lambda: reader_now,
                    state_dir=str(tmp_dir),
                    broker=None,
                )
                read_store = FunnelStore(str(f_copy)) if f_copy is not None else None
                try:
                    rollup = s2_read.build_read(
                        clv_store,
                        journal,
                        now=reader_now,
                        risk_ledger=engine.ledger,
                        funnel_store=read_store,
                    )
                    s2_read_summary = {
                        "ok": True,
                        "sections": sorted(rollup.keys()),
                        "verdicts": {
                            k: v.get("verdict")
                            for k, v in rollup.items()
                            if isinstance(v, dict) and "verdict" in v
                        },
                    }
                except Exception as exc:  # noqa: BLE001
                    schema_errors.append(f"s2_read.build_read: {exc!r}")
                finally:
                    if read_store is not None:
                        read_store.close()
                    engine.ledger.close()
                    clv_store.close()
                    journal.close()
            else:
                schema_warnings.append("s2_clv.sqlite3 missing; skipped s2_read.build_read")

            # 2) final_read.py read-only integrity & funnel checks.
            j_ro = _open_ro(j_copy)
            tmp_journal = Journal(str(j_copy))
            try:
                integ = final_read.compute_integrity(j_ro, tmp_journal)
                final_read_checks["integrity_ok"] = True
                final_read_checks["integrity_keys"] = sorted(integ.keys())
            except Exception as exc:  # noqa: BLE001
                schema_errors.append(f"final_read.compute_integrity: {exc!r}")
            try:
                fn_out = final_read.compute_funnel(j_ro, str(f_copy) if f_copy is not None else None)
                final_read_checks["funnel_ok"] = True
                final_read_checks["funnel_keys"] = sorted(fn_out.keys())
            except Exception as exc:  # noqa: BLE001
                schema_errors.append(f"final_read.compute_funnel: {exc!r}")
            finally:
                tmp_journal.close()
                j_ro.close()

        for w in caught:
            schema_warnings.append(f"{w.category.__name__}: {w.message}")

    decisions = _summarize_decisions(j_src)
    drops = _summarize_funnel_drops(f_src)

    return {
        "shadow_dir": str(sdir),
        "reader_now": reader_now,
        "schema_warnings": schema_warnings,
        "schema_errors": schema_errors,
        "s2_read": s2_read_summary,
        "final_read": final_read_checks,
        "decisions": decisions,
        "funnel_drops": drops,
        "ok": len(schema_errors) == 0,
    }


def format_report(report: dict[str, Any]) -> str:
    lines = [
        f"Shadow reader check: {report['shadow_dir']}",
        f"Status: {'OK' if report['ok'] else 'ERROR'} | "
        f"warnings={len(report['schema_warnings'])} errors={len(report['schema_errors'])}",
    ]
    for w in report["schema_warnings"]:
        lines.append(f"  WARN: {w}")
    for e in report["schema_errors"]:
        lines.append(f"  ERR:  {e}")
    dec = report["decisions"]
    lines.append(f"Decisions total: {dec['total']} | by_action={dec['by_action']}")
    for row in dec["by_action_reason"]:
        lines.append(f"  {row['action']:<12} {row['reason']:<36} {row['count']:>6}")
    if report["funnel_drops"]:
        lines.append(f"Funnel intake drops: {report['funnel_drops']}")
    return "\n".join(lines)


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="OPS-226 S2 shadow journal reader check")
    p.add_argument("--shadow-dir", default=DEFAULT_SHADOW_DIR)
    p.add_argument("--now", type=float, default=None)
    p.add_argument("--out", default=None, help="Optional JSON output path")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    report = check_shadow_journal(args.shadow_dir, now=args.now)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(format_report(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
