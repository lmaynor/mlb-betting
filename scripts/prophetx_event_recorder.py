#!/usr/bin/env python3
"""scripts/prophetx_event_recorder.py -- MAK-04 Phase 2 read-only ProphetX event recorder.

Polls ProphetX `/v4/mm/get_markets` read-only via `ProphetXClient(environment="production-readonly")`,
appends raw compressed JSONL records, normalizes ladders via `mlb.execution.prophetx.venue_events`,
and writes `books.parquet`, an empty schema-typed `trades.parquet`, and `manifest.json`.

Safety invariants:
- Calls ONLY `ProphetXClient.login()` plus GET reads (`/mm/get_tournaments`,
  `/mm/get_sport_events`, `/v4/mm/get_markets`). NEVER invokes order endpoints.
- NEVER prints, logs, or writes credentials, bearer tokens, access keys, or secret keys.
- Never touches `~/workspace/beezy/prophetx-paper-clock/`.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import statistics
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, IO

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import pyarrow as pa
import pyarrow.parquet as pq

from mlb.execution.prophetx.books import TOURNAMENTS, parse_ts
from mlb.execution.prophetx.client import (
    USER_AGENT,
    ProphetXClient,
    _extract,
)
from mlb.execution.prophetx.venue_events import normalize_markets_payload

try:
    import zstandard as _zstd  # type: ignore[import-not-found]
except ImportError:
    _zstd = None

COMPRESSION_NAME = "zstandard" if _zstd is not None else "gzip"
RAW_EXT = ".jsonl.zst" if _zstd is not None else ".jsonl.gz"

DEFAULT_OUT_ROOT = Path.home() / "workspace" / "beezy" / "prophetx-tape"
ALLOWED_EVENT_STATUSES = frozenset({"not_started", "live"})
START_WINDOW_PAST_S = 30 * 60
START_WINDOW_FUTURE_S = 8 * 3600

BOOKS_SCHEMA = pa.schema(
    [
        ("venue", pa.string()),
        ("event_id", pa.string()),
        ("market_id", pa.string()),
        ("market_name", pa.string()),
        ("outcome_index", pa.int64()),
        ("level_rank", pa.int64()),
        ("price_prob", pa.float64()),
        ("price_american", pa.int64()),
        ("size_usd", pa.float64()),
        ("updated_at_ns", pa.int64()),
        ("supply_id", pa.string()),
        ("exchange_ts_ns", pa.int64()),
        ("recv_ts_ns", pa.int64()),
        ("local_seq", pa.int64()),
        ("market_status", pa.string()),
    ]
)

TRADES_SCHEMA = pa.schema(
    [
        ("event_id", pa.string()),
        ("market_id", pa.string()),
        ("outcome_index", pa.int64()),
        ("price_prob", pa.float64()),
        ("contracts", pa.float64()),
        ("aggressor", pa.string()),
        ("exchange_ts_ns", pa.int64()),
        ("recv_ts_ns", pa.int64()),
    ]
)

_BEARER_RE = re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)
_FALLBACK_TOURNAMENTS: dict[str, int] = {name.upper(): tid for tid, name in TOURNAMENTS.items()}


def _sanitize_error(text: str, secrets: tuple[str, ...] = ()) -> str:
    """Redact bearer tokens and any known credential strings before printing."""
    out = _BEARER_RE.sub("Bearer [REDACTED]", str(text))
    for secret in secrets:
        if secret and len(secret) >= 4:
            out = out.replace(secret, "[REDACTED]")
    return out


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


class _CompressedLineWriter:
    """Streaming line writer using zstandard when available, else stdlib gzip."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._raw_fh: IO[bytes] | None = None
        self._stream: Any = None
        if _zstd is not None:
            # Append a new frame if file already exists so prior recordings stay intact.
            self._raw_fh = path.open("ab")
            self._stream = _zstd.ZstdCompressor().stream_writer(self._raw_fh, closefd=False)
        else:
            self._stream = gzip.open(path, mode="ab")

    def write_record(self, record: dict[str, Any]) -> None:
        line = json.dumps(record, separators=(",", ":"), ensure_ascii=False) + "\n"
        self._stream.write(line.encode("utf-8"))

    def close(self) -> None:
        if self._stream is not None:
            try:
                self._stream.close()
            finally:
                self._stream = None
        if self._raw_fh is not None:
            try:
                self._raw_fh.close()
            finally:
                self._raw_fh = None


def _iter_compressed_jsonl(path: Path):
    """Yield decoded JSON dicts from a `.jsonl.zst` or `.jsonl.gz` file."""
    if path.suffix == ".zst":
        if _zstd is None:
            raise RuntimeError(f"zstandard is required to read {path}")
        with path.open("rb") as fh:
            reader = _zstd.ZstdDecompressor().stream_reader(fh)
            buf = b""
            while True:
                chunk = reader.read(65536)
                if not chunk:
                    break
                buf += chunk
                while b"\n" in buf:
                    raw_line, buf = buf.split(b"\n", 1)
                    if raw_line.strip():
                        yield json.loads(raw_line.decode("utf-8"))
            if buf.strip():
                yield json.loads(buf.decode("utf-8"))
    else:
        with gzip.open(path, mode="rt", encoding="utf-8") as fh:
            for line in fh:
                if line.strip():
                    yield json.loads(line)


def _parse_start_ts(event: dict[str, Any]) -> float | None:
    """Extract scheduled start epoch seconds from a ProphetX sport event dict."""
    for key in ("scheduled", "scheduled_utc", "start_time", "start_date", "commence_time"):
        raw = event.get(key)
        if raw is None or isinstance(raw, bool):
            continue
        if isinstance(raw, (int, float)):
            val = float(raw)
            mag = abs(val)
            if mag >= 1e17:
                return val / 1e9
            if mag >= 1e14:
                return val / 1e6
            if mag >= 1e11:
                return val / 1e3
            return val
        if isinstance(raw, str):
            stripped = raw.strip()
            if not stripped:
                continue
            if re.fullmatch(r"-?\d+(\.\d+)?", stripped):
                val = float(stripped)
                mag = abs(val)
                if mag >= 1e17:
                    return val / 1e9
                if mag >= 1e14:
                    return val / 1e6
                if mag >= 1e11:
                    return val / 1e3
                return val
            dt = parse_ts(stripped)
            if dt is not None:
                return dt.timestamp()
    return None


def _match_tournaments(
    tournaments: list[dict[str, Any]],
    sports: list[str],
) -> dict[str, int]:
    """Select requested sports' tournament IDs by name, falling back to repo TOURNAMENTS map."""
    found: dict[str, int] = {}
    for raw_sport in sports:
        sport = raw_sport.strip().upper()
        if not sport:
            continue
        exact_id: int | None = None
        word_id: int | None = None
        pattern = re.compile(rf"\b{re.escape(sport)}\b", re.IGNORECASE)
        for item in tournaments:
            if not isinstance(item, dict):
                continue
            tid_raw = item.get("id") if item.get("id") is not None else item.get("tournament_id")
            if tid_raw is None:
                continue
            try:
                tid = int(tid_raw)
            except (TypeError, ValueError):
                continue
            name = str(
                item.get("name")
                or item.get("display_name")
                or item.get("tournament_name")
                or ""
            ).strip()
            if name.upper() == sport:
                exact_id = tid
                break
            if word_id is None and pattern.search(name):
                word_id = tid
        if exact_id is not None:
            found[sport] = exact_id
        elif word_id is not None:
            found[sport] = word_id
        elif sport in _FALLBACK_TOURNAMENTS:
            found[sport] = _FALLBACK_TOURNAMENTS[sport]
    return found


def _choose_events(
    events_with_sport: list[tuple[str, dict[str, Any]]],
    now_ts: float,
    max_events: int,
) -> list[dict[str, Any]]:
    """Filter to not_started/live events starting in [now-30min, now+8h], sorted by start time."""
    min_start = now_ts - START_WINDOW_PAST_S
    max_start = now_ts + START_WINDOW_FUTURE_S
    seen: set[str] = set()
    chosen: list[dict[str, Any]] = []

    for sport, ev in events_with_sport:
        if not isinstance(ev, dict):
            continue
        event_id = str(ev.get("event_id") or ev.get("id") or "").strip()
        if not event_id or event_id in seen:
            continue
        status = str(ev.get("status") or ev.get("event_status") or "").strip().lower()
        if status not in ALLOWED_EVENT_STATUSES:
            continue
        start_ts = _parse_start_ts(ev)
        if start_ts is None or not (min_start <= start_ts <= max_start):
            continue
        seen.add(event_id)
        name = str(ev.get("name") or ev.get("event_name") or ev.get("display_name") or "").strip()
        chosen.append(
            {
                "event_id": event_id,
                "name": name,
                "sport": sport,
                "status": status,
                "start_ts": start_ts,
                "start_utc": datetime.fromtimestamp(start_ts, tz=timezone.utc).isoformat(),
            }
        )

    chosen.sort(key=lambda item: (item["start_ts"], item["event_id"]))
    return chosen[: max(0, int(max_events))]


def _compute_poll_gaps(poll_ts_by_event: dict[str, list[int]]) -> tuple[float | None, float | None]:
    """Compute (median_poll_gap_s, max_poll_gap_s) from successive same-event receipts."""
    gaps_s: list[float] = []
    for timestamps in poll_ts_by_event.values():
        if len(timestamps) < 2:
            continue
        ordered = sorted(timestamps)
        for idx in range(1, len(ordered)):
            gaps_s.append((ordered[idx] - ordered[idx - 1]) / 1e9)
    if not gaps_s:
        return None, None
    return float(statistics.median(gaps_s)), float(max(gaps_s))


def _prepare_payload_for_normalize(raw_payload: Any, event_id: str) -> dict[str, Any]:
    """Ensure raw payload conforms to `normalize_markets_payload` input shape."""
    if isinstance(raw_payload, list):
        return {"event_id": event_id, "markets": raw_payload}
    if isinstance(raw_payload, dict):
        if "event_id" not in raw_payload:
            data = raw_payload.get("data")
            if isinstance(data, dict) and "event_id" not in data:
                wrapped = dict(raw_payload)
                wrapped["event_id"] = event_id
                return wrapped
            if "markets" in raw_payload:
                wrapped = dict(raw_payload)
                wrapped["event_id"] = event_id
                return wrapped
        return raw_payload
    raise ValueError(f"Unsupported raw payload type for event_id={event_id}: {type(raw_payload).__name__}")


def _write_books_parquet(rows: list[dict[str, Any]], path: Path) -> None:
    """Sort and write normalized book level rows to parquet with explicit schema."""
    rows.sort(
        key=lambda r: (
            r["event_id"],
            r["market_id"],
            r["outcome_index"],
            r["recv_ts_ns"],
            r["local_seq"],
            r["level_rank"],
        )
    )
    if rows:
        table = pa.Table.from_pylist(rows, schema=BOOKS_SCHEMA)
    else:
        table = BOOKS_SCHEMA.empty_table()
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, path)


def _write_empty_trades_parquet(path: Path) -> None:
    """Write an empty trades.parquet with explicit schema (no market-wide trade stream exists)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(TRADES_SCHEMA.empty_table(), path)


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Read-only ProphetX market ladder recorder (MAK-04 Phase 2).",
    )
    parser.add_argument(
        "--out-root",
        type=Path,
        default=DEFAULT_OUT_ROOT,
        help="Root output directory for ProphetX raw and normalized tape.",
    )
    parser.add_argument(
        "--duration-s",
        type=float,
        default=600.0,
        help="Polling duration in seconds (default: 600).",
    )
    parser.add_argument(
        "--sports",
        type=str,
        default="NBA,NHL",
        help="Comma-separated tournament sports to record (default: NBA,NHL).",
    )
    parser.add_argument(
        "--max-events",
        type=int,
        default=16,
        help="Maximum number of events to poll (default: 16).",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    access_key = os.environ.get("PROPHETX_ACCESS_KEY") or ""
    secret_key = os.environ.get("PROPHETX_SECRET_KEY") or ""
    secrets = (access_key, secret_key)

    try:
        if not (access_key and secret_key):
            raise RuntimeError("Missing PROPHETX_ACCESS_KEY or PROPHETX_SECRET_KEY in environment.")

        out_root = args.out_root.expanduser().resolve()
        prophetx_root = out_root / "ProphetX"
        raw_root = prophetx_root / "tape_raw"

        sports = [s.strip().upper() for s in args.sports.split(",") if s.strip()]
        if not sports:
            raise ValueError("--sports must contain at least one sport name.")

        client = ProphetXClient(
            access_key=access_key,
            secret_key=secret_key,
            environment="production-readonly",
        )

        # Authenticate read-only session and immediately discard the returned token.
        _ = client.login()
        del _

        tournaments_resp = client._get("/mm/get_tournaments")  # noqa: SLF001
        tournaments = _extract(tournaments_resp, "tournaments")
        target_tids = _match_tournaments(tournaments, sports)
        if not target_tids:
            raise RuntimeError(f"No matching tournaments found for sports={sports}")

        events_with_sport: list[tuple[str, dict[str, Any]]] = []
        for sport, tid in target_tids.items():
            evs = client.get_sport_events(tid)
            for ev in evs:
                events_with_sport.append((sport, ev))

        now_ts = time.time()
        chosen_events = _choose_events(events_with_sport, now_ts, args.max_events)
        print(
            f"Selected {len(chosen_events)} event(s) for sports={','.join(sports)} "
            f"(compression={COMPRESSION_NAME}):"
        )
        for ev in chosen_events:
            print(
                f"  - event_id={ev['event_id']} sport={ev['sport']} "
                f"status={ev['status']} start_utc={ev['start_utc']} name={ev['name']!r}"
            )

        start_dt = datetime.now(timezone.utc)
        run_date = start_dt.strftime("%Y-%m-%d")
        recorded_start_utc = start_dt.isoformat()
        deadline = time.monotonic() + max(0.0, float(args.duration_s))

        writers: dict[Path, _CompressedLineWriter] = {}
        written_raw_paths: list[Path] = []
        poll_ts_by_event: dict[str, list[int]] = {ev["event_id"]: [] for ev in chosen_events}
        raw_record_count = 0

        try:
            while chosen_events and time.monotonic() < deadline:
                for ev in chosen_events:
                    if time.monotonic() >= deadline:
                        break
                    event_id = ev["event_id"]
                    # Preserve the exact JSON response envelope from /v4/mm/get_markets.
                    payload = client._get(  # noqa: SLF001
                        "/v4/mm/get_markets",
                        params={"event_id": event_id},
                    )
                    recv_ts_ns = time.time_ns()
                    recv_dt = datetime.fromtimestamp(recv_ts_ns / 1e9, tz=timezone.utc)
                    recv_ts_utc = recv_dt.isoformat()
                    raw_path = raw_root / recv_dt.strftime("%Y-%m-%d") / f"{recv_dt.strftime('%H')}{RAW_EXT}"
                    writer = writers.get(raw_path)
                    if writer is None:
                        writer = _CompressedLineWriter(raw_path)
                        writers[raw_path] = writer
                        written_raw_paths.append(raw_path)

                    raw_record = {
                        "recv_ts_ns": recv_ts_ns,
                        "recv_ts_utc": recv_ts_utc,
                        "event_id": event_id,
                        "endpoint": "/v4/mm/get_markets",
                        "http_status": 200,
                        "declared_user_agent": USER_AGENT,
                        "payload": payload,
                    }
                    writer.write_record(raw_record)
                    poll_ts_by_event[event_id].append(recv_ts_ns)
                    raw_record_count += 1
        finally:
            for writer in writers.values():
                writer.close()

        recorded_end_utc = datetime.now(timezone.utc).isoformat()
        median_poll_gap_s, max_poll_gap_s = _compute_poll_gaps(poll_ts_by_event)

        # Normalize every recorded raw payload from the exact files written on disk.
        book_rows: list[dict[str, Any]] = []
        local_seq = 0
        for raw_path in sorted(set(written_raw_paths)):
            for rec in _iter_compressed_jsonl(raw_path):
                recv_ts_ns = int(rec["recv_ts_ns"])
                event_id = str(rec.get("event_id") or "")
                norm_payload = _prepare_payload_for_normalize(rec.get("payload"), event_id)
                snapshots = normalize_markets_payload(
                    norm_payload,
                    recv_ts_ns=recv_ts_ns,
                    local_seq_start=local_seq,
                )
                local_seq += len(snapshots)
                for snap in snapshots:
                    for rank, level in enumerate(snap.levels):
                        book_rows.append(
                            {
                                "venue": snap.venue,
                                "event_id": snap.event_id,
                                "market_id": snap.market_id,
                                "market_name": snap.market_name,
                                "outcome_index": int(snap.outcome_index),
                                "level_rank": int(rank),
                                "price_prob": float(level.price_prob),
                                "price_american": int(level.price_american),
                                "size_usd": float(level.size_usd),
                                "updated_at_ns": level.updated_at_ns,
                                "supply_id": level.supply_id,
                                "exchange_ts_ns": snap.exchange_ts_ns,
                                "recv_ts_ns": int(snap.recv_ts_ns),
                                "local_seq": int(snap.local_seq),
                                "market_status": snap.market_status,
                            }
                        )

        norm_dir = prophetx_root / "tape_norm" / f"date={run_date}"
        books_path = norm_dir / "books.parquet"
        trades_path = norm_dir / "trades.parquet"
        manifest_path = norm_dir / "manifest.json"

        _write_books_parquet(book_rows, books_path)
        _write_empty_trades_parquet(trades_path)

        files_sha256: dict[str, str] = {}
        for path in [books_path, trades_path, *sorted(set(written_raw_paths))]:
            rel = path.relative_to(prophetx_root).as_posix()
            files_sha256[rel] = _sha256_file(path)

        manifest: dict[str, Any] = {
            "date": run_date,
            "recorded_window_utc": [recorded_start_utc, recorded_end_utc],
            "events": [
                {
                    "event_id": ev["event_id"],
                    "name": ev["name"],
                    "sport": ev["sport"],
                    "n_polls": len(poll_ts_by_event[ev["event_id"]]),
                }
                for ev in chosen_events
            ],
            "stream_capabilities": {
                "has_trade_stream": False,
                "has_contra_book_cross": True,
                "has_l1_depth": True,
                "has_exchange_seq": False,
                "median_poll_gap_s": median_poll_gap_s,
                "max_poll_gap_s": max_poll_gap_s,
            },
            "row_counts": {
                "raw_records": raw_record_count,
                "book_rows": len(book_rows),
                "trade_rows": 0,
            },
            "compression": COMPRESSION_NAME,
            "files": files_sha256,
        }

        norm_dir.mkdir(parents=True, exist_ok=True)
        manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")

        print(
            f"OK raw_records={raw_record_count} book_rows={len(book_rows)} trade_rows=0 "
            f"events={len(chosen_events)} median_poll_gap_s={median_poll_gap_s} "
            f"max_poll_gap_s={max_poll_gap_s} compression={COMPRESSION_NAME} "
            f"manifest={manifest_path}"
        )
        return 0
    except Exception as exc:  # noqa: BLE001
        msg = _sanitize_error(f"{type(exc).__name__}: {exc}", secrets)
        print(f"ERROR: {msg}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
