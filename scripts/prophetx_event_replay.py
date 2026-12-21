#!/usr/bin/env python3
"""scripts/prophetx_event_replay.py -- MAK-04 Phase 2 offline replay / capability gate runner.

Pure offline evaluation over a normalized ProphetX tape produced by `prophetx_event_recorder.py`.
- Zero network calls (does NOT import `ProphetXClient` or any HTTP client).
- Reads `--paper-clock-log` strictly read-only.
- Writes ONLY `replay_summary.json` inside `<tape-root>/ProphetX/tape_norm/date=<date>/`.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import pyarrow.parquet as pq

from mlb.execution.prophetx.paper_matcher import run_matcher
from mlb.execution.prophetx.venue_events import VenueSourceManifest

DEFAULT_TAPE_ROOT = Path.home() / "workspace" / "beezy" / "prophetx-tape"
DEFAULT_PAPER_CLOCK_ROOT = Path.home() / "workspace" / "beezy" / "prophetx-paper-clock"
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _scan_paper_clock_log(log_path: Path) -> tuple[int, dict[str, int]]:
    """Read-only scan of paper-clock `decisions.jsonl` for kind counts and joinable episodes."""
    if not log_path.is_file():
        return 0, {}

    kind_counts: Counter[str] = Counter()
    joinable_episodes = 0

    with log_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            stripped = line.strip()
            if not stripped:
                continue
            row = json.loads(stripped)
            if not isinstance(row, dict):
                kind_counts["<non_object>"] += 1
                continue
            raw_kind = row.get("kind")
            kind = str(raw_kind) if raw_kind is not None and str(raw_kind) != "" else "<missing>"
            kind_counts[kind] += 1

            kind_lower = kind.lower()
            outcome = str(row.get("outcome") or "").upper()
            if "episode" in kind_lower or "resting" in kind_lower or outcome == "ADMITTED":
                joinable_episodes += 1

    return joinable_episodes, dict(sorted(kind_counts.items()))


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Offline replay and capability gate evaluation for ProphetX tape (MAK-04 Phase 2).",
    )
    parser.add_argument(
        "--tape-root",
        type=Path,
        default=DEFAULT_TAPE_ROOT,
        help="Root directory containing ProphetX/tape_norm/date=<date>/ (default: ~/workspace/beezy/prophetx-tape).",
    )
    parser.add_argument(
        "--date",
        type=str,
        required=True,
        help="Tape date in YYYY-MM-DD format (required).",
    )
    parser.add_argument(
        "--paper-clock-log",
        type=Path,
        default=None,
        help=(
            "Optional path to paper-clock decisions.jsonl (read-only). "
            "Defaults to ~/workspace/beezy/prophetx-paper-clock/logs/<date>/decisions.jsonl."
        ),
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)

    try:
        date_str = args.date.strip()
        if not _DATE_RE.match(date_str):
            raise ValueError(f"--date must match YYYY-MM-DD, got {date_str!r}")

        tape_root = args.tape_root.expanduser().resolve()
        date_dir = tape_root / "ProphetX" / "tape_norm" / f"date={date_str}"
        manifest_path = date_dir / "manifest.json"
        books_path = date_dir / "books.parquet"
        summary_path = date_dir / "replay_summary.json"

        paper_clock_log = (
            args.paper_clock_log.expanduser().resolve()
            if args.paper_clock_log is not None
            else (DEFAULT_PAPER_CLOCK_ROOT / "logs" / date_str / "decisions.jsonl")
        )

        if not manifest_path.is_file():
            raise FileNotFoundError(f"Manifest not found: {manifest_path}")
        if not books_path.is_file():
            raise FileNotFoundError(f"books.parquet not found: {books_path}")

        manifest_data: dict[str, Any] = json.loads(manifest_path.read_text(encoding="utf-8"))
        caps = manifest_data.get("stream_capabilities") or {}

        venue_manifest = VenueSourceManifest(
            source_id="prophetx-mm-rest",
            has_trade_stream=caps.get("has_trade_stream"),
            has_contra_book_cross=caps.get("has_contra_book_cross"),
            has_l1_depth=caps.get("has_l1_depth"),
            has_exchange_seq=caps.get("has_exchange_seq"),
            median_poll_gap_s=caps.get("median_poll_gap_s"),
            max_poll_gap_s=caps.get("max_poll_gap_s"),
        )

        matcher_result = run_matcher(venue_manifest, [])
        book_rows = int(pq.read_metadata(books_path).num_rows)
        joinable_episodes, paper_clock_kind_counts = _scan_paper_clock_log(paper_clock_log)

        summary: dict[str, Any] = {
            "date": date_str,
            "capability_gate_status": matcher_result["capability_gate_status"],
            "mode": matcher_result["mode"],
            "inferred_fills": int(matcher_result["inferred_fills"]),
            "fill_model": "venue_event_stress_v1",
            "evidence_class": "PAPER STRESS-SCENARIO",
            "execution_evidence": False,
            "book_rows": book_rows,
            "trade_rows": 0,
            "joinable_episodes_from_paper_clock": joinable_episodes,
            "paper_clock_kind_counts": paper_clock_kind_counts,
            "gate_reasons": list(matcher_result["capability_reasons"]),
        }

        rendered = json.dumps(summary, indent=2) + "\n"
        summary_path.write_text(rendered, encoding="utf-8")
        sys.stdout.write(rendered)
        return 0
    except Exception as exc:  # noqa: BLE001
        print(f"ERROR: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
