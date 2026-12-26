"""
Independent, account-aware TTL cancellation watchdog for the live quoting arms:
OPS-223 (frozen control), OPS-225 (S1), and OPS-226 (S2).

Kalshi enforces NO quote TTL on RFQ quotes: a resting quote lives until its maker deletes
it, it executes, or its RFQ closes. An in-process sweep inside a hung arm cannot enforce
expiry, so this standalone process periodically reads the arms' journals
READ-ONLY, queries open venue quotes, and deletes ONLY quotes proven to belong to one
of those arms (present in that arm's journal, in a reserved state, with a venue quote
ID) whose age exceeds `ttl_seconds + grace_seconds`.

Quotes not present in any watched journal (for example the account owner's own
manually managed flow sharing the same account) are untouchable by construction.

Installed 2026-12-26 under Luc's S2 launch decision ("Install the watchdog and launch
S2 under its halts, evidence build after"); supervised by the ttl-watchdog systemd
unit with a guard cron restoring the unit after VM replacements.
"""

from __future__ import annotations

import argparse
import dataclasses
from datetime import datetime, timezone
import json
import os
import sqlite3
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Sequence

_PKG_DIR = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(os.path.dirname(_PKG_DIR))
if _PKG_DIR not in sys.path:
    sys.path.insert(0, _PKG_DIR)
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)

from journal import Q_CANCEL_PENDING, QUOTE_RESERVED_STATES  # noqa: E402

DEFAULT_CONTROL_JOURNAL = os.path.expanduser("~/workspace/beezy/mak02-participation/journal.sqlite3")
DEFAULT_S1_JOURNAL = os.path.expanduser("~/workspace/beezy/mak02-participation-s1/journal.sqlite3")
DEFAULT_S2_JOURNAL = os.path.expanduser("~/workspace/beezy/mak02-participation-s2/journal.sqlite3")
DEFAULT_STATE_DIR = os.path.expanduser("~/workspace/beezy/ttl-watchdog")
DEFAULT_TTL_SECONDS = 10.0
DEFAULT_GRACE_SECONDS = 2.0
DEFAULT_INTERVAL_SECONDS = 2.0

_OWNED_STATES: tuple[str, ...] = tuple(dict.fromkeys((*QUOTE_RESERVED_STATES, Q_CANCEL_PENDING)))


@dataclasses.dataclass(frozen=True)
class ArmSpec:
    """Ownership and TTL threshold configuration for one successor arm."""

    name: str
    journal_path: str
    ttl_seconds: float
    grace_seconds: float = DEFAULT_GRACE_SECONDS
    ttl_fallback_reason: str | None = None

    @property
    def threshold_seconds(self) -> float:
        return float(self.ttl_seconds) + float(self.grace_seconds)


def _load_control_ttl() -> tuple[float, str | None]:
    try:
        import candidate

        return float(candidate.CandidateConfig().quote_lifetime_sec), None
    except Exception as exc:  # noqa: BLE001
        return DEFAULT_TTL_SECONDS, f"{type(exc).__name__}: {exc}"


def _load_s1_ttl() -> tuple[float, str | None]:
    try:
        import s1_config

        return float(s1_config.s1_candidate_config().quote_lifetime_sec), None
    except Exception as exc:  # noqa: BLE001
        return DEFAULT_TTL_SECONDS, f"{type(exc).__name__}: {exc}"


def _load_s2_ttl() -> tuple[float, str | None]:
    try:
        import s2_config

        return float(s2_config.TTL_SECONDS), None
    except Exception as exc:  # noqa: BLE001
        return DEFAULT_TTL_SECONDS, f"{type(exc).__name__}: {exc}"


def default_arm_specs() -> list[ArmSpec]:
    """Build default ArmSpecs for OPS-223 control, OPS-225 S1 and OPS-226 S2
    from their frozen configs."""
    control_ttl, control_fallback = _load_control_ttl()
    s1_ttl, s1_fallback = _load_s1_ttl()
    s2_ttl, s2_fallback = _load_s2_ttl()
    return [
        ArmSpec(
            name="ops-223-control",
            journal_path=DEFAULT_CONTROL_JOURNAL,
            ttl_seconds=control_ttl,
            grace_seconds=DEFAULT_GRACE_SECONDS,
            ttl_fallback_reason=control_fallback,
        ),
        ArmSpec(
            name="ops-225-s1",
            journal_path=DEFAULT_S1_JOURNAL,
            ttl_seconds=s1_ttl,
            grace_seconds=DEFAULT_GRACE_SECONDS,
            ttl_fallback_reason=s1_fallback,
        ),
        ArmSpec(
            name="ops-226-s2",
            journal_path=DEFAULT_S2_JOURNAL,
            ttl_seconds=s2_ttl,
            grace_seconds=DEFAULT_GRACE_SECONDS,
            ttl_fallback_reason=s2_fallback,
        ),
    ]


def collect_owned_quotes(spec: ArmSpec) -> dict[str, dict[str, Any]]:
    """Open an arm journal READ-ONLY and return owned venue_quote_id -> metadata."""
    abs_path = os.path.abspath(os.path.expanduser(spec.journal_path))
    if not os.path.exists(abs_path):
        return {}

    uri = Path(abs_path).as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5.0)
    try:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only = ON")
        placeholders = ",".join("?" * len(_OWNED_STATES))
        rows = conn.execute(
            f"SELECT quote_id, rfq_id, venue_quote_id, state, sent_ts, created_ts "
            f"FROM quotes WHERE state IN ({placeholders}) "
            f"AND venue_quote_id IS NOT NULL AND TRIM(venue_quote_id) != ''",
            _OWNED_STATES,
        ).fetchall()
        owned: dict[str, dict[str, Any]] = {}
        for row in rows:
            venue_quote_id = str(row["venue_quote_id"]).strip()
            if not venue_quote_id:
                continue
            sent_ts = row["sent_ts"]
            created_ts = row["created_ts"]
            anchor_raw = sent_ts if sent_ts is not None else created_ts
            if anchor_raw is None:
                continue
            owned[venue_quote_id] = {
                "arm": spec.name,
                "quote_id": row["quote_id"],
                "rfq_id": row["rfq_id"],
                "state": row["state"],
                "anchor_ts": float(anchor_raw),
                "created_ts": float(created_ts) if created_ts is not None else float(anchor_raw),
            }
        return owned
    finally:
        conn.close()


def _extract_http_status(exc: BaseException) -> int | None:
    for attr in ("status", "status_code"):
        val = getattr(exc, attr, None)
        if isinstance(val, int):
            return val
    return None


def _atomic_write_json(path: str, payload: dict[str, Any]) -> None:
    abs_path = os.path.abspath(os.path.expanduser(path))
    parent = os.path.dirname(abs_path)
    os.makedirs(parent, exist_ok=True)
    fd, tmp_path = tempfile.mkstemp(prefix=".ttl_watchdog_", suffix=".tmp", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, sort_keys=True)
            fh.write("\n")
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_path, abs_path)
    except Exception:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def _persist_reconciliation(log_path: str | None, report: dict[str, Any]) -> None:
    if not log_path:
        return
    abs_log = os.path.abspath(os.path.expanduser(log_path))
    parent = os.path.dirname(abs_log)
    os.makedirs(parent, exist_ok=True)
    with open(abs_log, "a", encoding="utf-8") as fh:
        for rec in report["deleted"]:
            fh.write(json.dumps({"kind": "deletion", "ts": report["ts"], **rec}, sort_keys=True) + "\n")
        summary = {
            "kind": "sweep",
            "ts": report["ts"],
            "open_seen": report["open_seen"],
            "owned_open": report["owned_open"],
            "owned_terminal": report.get("owned_terminal", 0),
            "deleted_count": len(report["deleted"]),
            "kept_fresh": report["kept_fresh"],
            "foreign_observed": report["foreign_observed"],
            "delete_errors_count": len(report["delete_errors"]),
            "lookup_errors_count": len(report.get("lookup_errors", [])),
            "max_delete_latency_s": report.get("max_delete_latency_s"),
            "error": report["error"],
            "ttl_fallbacks": report.get("ttl_fallbacks", []),
        }
        fh.write(json.dumps(summary, sort_keys=True) + "\n")
        fh.flush()
        os.fsync(fh.fileno())
    _atomic_write_json(f"{abs_log}.last.json", report)


def _merge_owned(specs: Sequence[ArmSpec]) -> dict[str, dict[str, Any]]:
    owned: dict[str, dict[str, Any]] = {}
    for spec in specs:
        threshold = float(spec.ttl_seconds) + float(spec.grace_seconds)
        for venue_quote_id, info in collect_owned_quotes(spec).items():
            candidate = {
                **info,
                "threshold_seconds": threshold,
                "ownership_conflict": False,
            }
            existing = owned.get(venue_quote_id)
            if existing is None:
                owned[venue_quote_id] = candidate
            elif threshold < existing["threshold_seconds"]:
                candidate["ownership_conflict"] = True
                owned[venue_quote_id] = candidate
            else:
                existing["ownership_conflict"] = True
    return owned


def _parse_created_ts(item: dict[str, Any], fallback_created_ts: float) -> float:
    for key in ("created_ts", "created_time", "created_at"):
        raw = item.get(key)
        if raw is None:
            continue
        if isinstance(raw, (int, float)) and not isinstance(raw, bool):
            return float(raw)
        if isinstance(raw, str):
            s = raw.strip()
            if not s:
                continue
            try:
                return float(s)
            except ValueError:
                pass
            try:
                if s.endswith("Z"):
                    s = s[:-1] + "+00:00"
                dt = datetime.fromisoformat(s)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=timezone.utc)
                return dt.timestamp()
            except ValueError:
                continue
    return float(fallback_created_ts)


# Venue quote statuses (live-verified against the production API surface the
# arms already use): "open" is the only resting, deletable state. Terminal
# states are never deleted. Any other or missing status fails closed.
_OPEN_QUOTE_STATUSES = frozenset({"open"})
_TERMINAL_QUOTE_STATUSES = frozenset(
    {"executed", "cancelled", "canceled", "expired", "rejected", "filled"}
)


def _attempt_delete(
    client: Any,
    venue_id: str,
    meta: dict[str, Any],
    item: dict[str, Any],
    *,
    now: float | None,
    now_ts: float,
    deleted: list[dict[str, Any]],
    delete_errors: list[dict[str, Any]],
) -> None:
    age_s = now_ts - meta["anchor_ts"]
    delete_init_ts = time.time() if now is None else float(now)
    quote_created_ts = _parse_created_ts(item, meta["created_ts"])
    delete_latency_s = round(delete_init_ts - quote_created_ts, 6)

    try:
        client.delete_quote(venue_id)
    except Exception as exc:  # noqa: BLE001
        err_entry: dict[str, Any] = {
            "arm": meta["arm"],
            "quote_id": meta["quote_id"],
            "venue_quote_id": venue_id,
            "age_s": round(age_s, 6),
            "error": f"{type(exc).__name__}: {exc}",
        }
        status_code = _extract_http_status(exc)
        if status_code is not None:
            err_entry["status"] = status_code
        if meta["ownership_conflict"]:
            err_entry["ownership_conflict"] = True
        delete_errors.append(err_entry)
        return

    del_entry: dict[str, Any] = {
        "arm": meta["arm"],
        "quote_id": meta["quote_id"],
        "venue_quote_id": venue_id,
        "rfq_id": meta["rfq_id"],
        "state": meta["state"],
        "age_s": round(age_s, 6),
        "delete_latency_s": delete_latency_s,
    }
    if meta["ownership_conflict"]:
        del_entry["ownership_conflict"] = True
    deleted.append(del_entry)


def sweep(
    client: Any,
    specs: Sequence[ArmSpec],
    *,
    now: float | None = None,
    log_path: str | None = None,
) -> dict[str, Any]:
    """Perform one fail-safe TTL cancellation sweep across the given arm specs.

    Venue enumeration prefers per-owned-quote polling (`client.get_quote`)
    because the production list endpoint GET /communications/quotes rejects
    unfiltered queries (HTTP 403: a creator_user_id or rfq_creator_user_id
    filter is required, live-verified 2026-12-26). Per-quote polling only
    ever looks at quotes a watched journal owns, so foreign quotes are
    unobservable by construction in that mode. Clients without `get_quote`
    fall back to the open-list scan.
    """
    now_ts = time.time() if now is None else float(now)
    ttl_fallbacks = [
        {"arm": s.name, "ttl_seconds": float(s.ttl_seconds), "reason": s.ttl_fallback_reason}
        for s in specs
        if getattr(s, "ttl_fallback_reason", None)
    ]

    def _empty_report(**overrides: Any) -> dict[str, Any]:
        report: dict[str, Any] = {
            "ts": now_ts,
            "open_seen": 0,
            "owned_open": 0,
            "owned_terminal": 0,
            "deleted": [],
            "kept_fresh": 0,
            "foreign_observed": 0,
            "delete_errors": [],
            "lookup_errors": [],
            "max_delete_latency_s": None,
            "error": None,
            "ttl_fallbacks": ttl_fallbacks,
        }
        report.update(overrides)
        return report

    try:
        owned = _merge_owned(specs)
    except Exception as exc:  # noqa: BLE001
        report = _empty_report(
            error=f"journal_read_error: {type(exc).__name__}: {exc}",
        )
        _persist_reconciliation(log_path, report)
        return report

    open_seen = 0
    owned_open = 0
    owned_terminal = 0
    kept_fresh = 0
    foreign_observed = 0
    deleted: list[dict[str, Any]] = []
    delete_errors: list[dict[str, Any]] = []
    lookup_errors: list[dict[str, Any]] = []

    get_quote = getattr(client, "get_quote", None)
    if callable(get_quote):
        # Per-owned-quote polling mode.
        for venue_id, meta in owned.items():
            try:
                row = get_quote(venue_id)
            except Exception as exc:  # noqa: BLE001
                err_entry = {
                    "arm": meta["arm"],
                    "quote_id": meta["quote_id"],
                    "venue_quote_id": venue_id,
                    "error": f"{type(exc).__name__}: {exc}",
                }
                status_code = _extract_http_status(exc)
                if status_code is not None:
                    err_entry["status"] = status_code
                lookup_errors.append(err_entry)
                continue
            if not isinstance(row, dict):
                lookup_errors.append({
                    "arm": meta["arm"],
                    "quote_id": meta["quote_id"],
                    "venue_quote_id": venue_id,
                    "error": f"unexpected get_quote response type: {type(row).__name__}",
                })
                continue
            status = str(row.get("status") or "").strip().lower()
            if status in _TERMINAL_QUOTE_STATUSES:
                owned_terminal += 1
                continue
            if status not in _OPEN_QUOTE_STATUSES:
                # Unknown or missing status: fail closed, never delete.
                lookup_errors.append({
                    "arm": meta["arm"],
                    "quote_id": meta["quote_id"],
                    "venue_quote_id": venue_id,
                    "error": f"unrecognized quote status: {status!r}",
                })
                continue
            open_seen += 1
            owned_open += 1
            age_s = now_ts - meta["anchor_ts"]
            if age_s <= meta["threshold_seconds"]:
                kept_fresh += 1
                continue
            _attempt_delete(
                client, venue_id, meta, row,
                now=now, now_ts=now_ts,
                deleted=deleted, delete_errors=delete_errors,
            )
    else:
        # Open-list scan mode (fallback for clients without per-quote reads).
        try:
            open_quotes = client.get_quotes(status="open")
        except Exception as exc:  # noqa: BLE001
            report = _empty_report(error=f"{type(exc).__name__}: {exc}")
            status_code = _extract_http_status(exc)
            if status_code is not None:
                report["error_status"] = status_code
            _persist_reconciliation(log_path, report)
            return report

        if not isinstance(open_quotes, list):
            report = _empty_report(
                error=f"unexpected get_quotes response type: {type(open_quotes).__name__}",
            )
            _persist_reconciliation(log_path, report)
            return report

        open_seen = len(open_quotes)
        for item in open_quotes:
            if not isinstance(item, dict):
                foreign_observed += 1
                continue
            raw_id = item.get("id") or item.get("quote_id")
            venue_id = str(raw_id).strip() if raw_id is not None else ""
            if not venue_id or venue_id not in owned:
                foreign_observed += 1
                continue

            owned_open += 1
            meta = owned[venue_id]
            age_s = now_ts - meta["anchor_ts"]
            if age_s <= meta["threshold_seconds"]:
                kept_fresh += 1
                continue
            _attempt_delete(
                client, venue_id, meta, item,
                now=now, now_ts=now_ts,
                deleted=deleted, delete_errors=delete_errors,
            )

    max_delete_latency_s = (
        max(rec["delete_latency_s"] for rec in deleted) if deleted else None
    )
    report = _empty_report(
        open_seen=open_seen,
        owned_open=owned_open,
        owned_terminal=owned_terminal,
        deleted=deleted,
        kept_fresh=kept_fresh,
        foreign_observed=foreign_observed,
        delete_errors=delete_errors,
        lookup_errors=lookup_errors,
        max_delete_latency_s=max_delete_latency_s,
        error=None,
    )
    # A 429 anywhere in the sweep is a hard stop for the process (see main()).
    for err in (*delete_errors, *lookup_errors):
        if isinstance(err, dict) and err.get("status") == 429:
            report["error_status"] = 429
            break
    _persist_reconciliation(log_path, report)
    return report


def _report_has_429(client: Any, report: dict[str, Any]) -> bool:
    if getattr(client, "last_429", None) is not None:
        return True
    if report.get("error_status") == 429:
        return True
    for err in (*report.get("delete_errors", []), *report.get("lookup_errors", [])):
        if isinstance(err, dict) and err.get("status") == 429:
            return True
    return False


class _WatchdogClientAdapter:
    """Give the RFQ quote client the per-quote read the watchdog polls with.

    The production client's list endpoint rejects unfiltered queries, so the
    watchdog reads each owned quote directly:
    GET /communications/quotes/{venue_quote_id}. Everything else delegates.
    """

    def __init__(self, client: Any):
        self._client = client

    def __getattr__(self, name: str):
        return getattr(self._client, name)

    def get_quote(self, venue_quote_id: str) -> dict | None:
        client_get = getattr(self._client, "get_quote", None)
        if callable(client_get):
            return client_get(venue_quote_id)
        resp = self._client.request("GET", f"/communications/quotes/{venue_quote_id}")
        if isinstance(resp, dict) and isinstance(resp.get("quote"), dict):
            return resp["quote"]
        return resp if isinstance(resp, dict) else None


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Independent TTL cancellation watchdog")
    parser.add_argument(
        "--env",
        required=True,
        choices=("production", "demo"),
        help="Kalshi venue environment.",
    )
    parser.add_argument(
        "--state-dir",
        default=DEFAULT_STATE_DIR,
        help="Directory for durable reconciliation logs.",
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=DEFAULT_INTERVAL_SECONDS,
        help="Sweep interval in seconds (default: 5.0).",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run a single sweep and exit.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    state_dir = os.path.abspath(os.path.expanduser(args.state_dir))
    os.makedirs(state_dir, exist_ok=True)
    log_path = os.path.join(state_dir, "watchdog_actions.jsonl")

    import runner
    import secrets_loader
    from mlb.execution.kalshi.client import PROD_QUOTES_ARM_ENV

    key_id, pem_bytes = secrets_loader.load_kalshi_credentials(args.env)
    if args.env == "production":
        os.environ[PROD_QUOTES_ARM_ENV] = "1"
    raw_client, _ws_env = runner._build_client(args.env, True, key_id, pem_bytes)
    client = _WatchdogClientAdapter(raw_client)
    specs = default_arm_specs()

    try:
        while True:
            try:
                report = sweep(client, specs, now=time.time(), log_path=log_path)
            except Exception as exc:  # noqa: BLE001
                if _extract_http_status(exc) == 429 or getattr(client, "last_429", None) is not None:
                    return 1
                raise

            if _report_has_429(client, report):
                return 1
            if args.once:
                return 0
            time.sleep(max(0.0, float(args.interval)))
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
