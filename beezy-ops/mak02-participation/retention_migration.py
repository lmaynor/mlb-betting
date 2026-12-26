"""
mak02-participation/retention_migration.py -- compact a legacy funnel DB into retained format.

Streams `funnel_rfqs` from an existing read-only funnel database without loading it into
memory:
  * Rows passing `funnel.retention_protected(row)` are copied verbatim (with
    `audit_sample=0` if absent in the source DB) into the new database.
  * All other rows are folded into `funnel_class_counts`.
  * `funnel_minutes` is copied wholesale.
  * Stage aggregates computed on the old DB are verified against the new DB's combined
    (stored rows + class count totals) aggregates.
"""

from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import urllib.parse
from collections import defaultdict

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import funnel                                                    # noqa: E402

_BATCH_SIZE = 5000
_EXTRA_COLUMNS = ("fair_t1", "fair_t5", "fair_t10", "samples_done", "deleted_ts")
_ALL_COLUMNS = funnel._RECORD_COLUMNS + _EXTRA_COLUMNS


def _open_ro(path: str) -> sqlite3.Connection:
    abs_path = os.path.abspath(os.path.expanduser(path))
    quoted = urllib.parse.quote(abs_path, safe="/")
    conn = sqlite3.connect(f"file:{quoted}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _bump_stage_agg(agg: dict[str, int], row: dict) -> None:
    agg["total"] += 1
    if row.get("cross_game") == 1:
        agg["cross"] += 1
        qcls = funnel.quantity_class(row.get("resolved_quantity"))
        agg[f"qty_{qcls}"] += 1
        if qcls == "one" and row.get("consensus_coverage") == 1:
            agg["cov_within_q_one"] += 1
            band = row.get("band_hypothetical")
            if band == "primary":
                agg["band_primary_within"] += 1
            elif band == "secondary":
                agg["band_secondary_within"] += 1


def _empty_agg() -> dict[str, int]:
    return {
        "total": 0,
        "cross": 0,
        "qty_one": 0,
        "qty_larger": 0,
        "qty_unknown": 0,
        "qty_other": 0,
        "cov_within_q_one": 0,
        "band_primary_within": 0,
        "band_secondary_within": 0,
    }


def build_retained_db(old_path: str, new_path: str) -> dict:
    """Build a compacted retained funnel DB at `new_path` from read-only `old_path`."""
    new_abs = os.path.abspath(os.path.expanduser(new_path))
    if os.path.exists(new_abs):
        raise FileExistsError(f"destination already exists: {new_abs}")
    parent = os.path.dirname(new_abs)
    if parent:
        os.makedirs(parent, exist_ok=True)

    old_conn = _open_ro(old_path)
    new_conn = sqlite3.connect(new_abs)
    new_conn.row_factory = sqlite3.Row
    try:
        new_conn.execute("PRAGMA journal_mode=WAL")
        new_conn.executescript(funnel._SCHEMA)
        new_conn.commit()

        cols_sql = ",".join(_ALL_COLUMNS)
        placeholders = ",".join("?" for _ in _ALL_COLUMNS)
        insert_sql = f"INSERT OR IGNORE INTO funnel_rfqs ({cols_sql}) VALUES ({placeholders})"

        old_agg = _empty_agg()
        counters: dict[tuple[int, int, str, int, str, int, int], int] = defaultdict(int)
        batch: list[tuple] = []
        total_rows = 0
        protected_rows = 0
        counted_rows = 0

        cur = old_conn.execute("SELECT * FROM funnel_rfqs")
        while True:
            rows = cur.fetchmany(_BATCH_SIZE)
            if not rows:
                break
            for raw_row in rows:
                row = dict(raw_row)
                total_rows += 1
                _bump_stage_agg(old_agg, row)
                if funnel.retention_protected(row):
                    protected_rows += 1
                    values = tuple(
                        (0 if row.get(col) is None else int(bool(row.get(col))))
                        if col == "audit_sample"
                        else (0 if col == "samples_done" and row.get(col) is None else row.get(col))
                        for col in _ALL_COLUMNS
                    )
                    batch.append(values)
                else:
                    counted_rows += 1
                    minute_ts = int(float(row["first_seen_ts"]) // 60) * 60
                    cross = int(row["cross_game"]) if row.get("cross_game") is not None else -1
                    qcls = funnel.quantity_class(row.get("resolved_quantity"))
                    cov = int(row["consensus_coverage"]) if row.get("consensus_coverage") is not None else 0
                    band = row.get("band_hypothetical") or "none"
                    has_tc = 1 if row.get("target_cost_dollars") is not None else 0
                    raw_excl = row.get("target_cost_excludes_fees")
                    excl = -1 if raw_excl is None else int(raw_excl)
                    counters[(minute_ts, cross, qcls, cov, band, has_tc, excl)] += 1

            if len(batch) >= _BATCH_SIZE:
                new_conn.executemany(insert_sql, batch)
                new_conn.commit()
                batch.clear()

        if batch:
            new_conn.executemany(insert_sql, batch)
            new_conn.commit()
            batch.clear()

        # Copy funnel_minutes wholesale (if present in source DB).
        minute_rows = 0
        try:
            m_cur = old_conn.execute(
                "SELECT minute_ts, non_nba_count, unparsed_count FROM funnel_minutes"
            )
            m_batch: list[tuple] = []
            while True:
                rows = m_cur.fetchmany(_BATCH_SIZE)
                if not rows:
                    break
                for r in rows:
                    m_batch.append((int(r[0]), int(r[1]), int(r[2])))
                    minute_rows += 1
                if len(m_batch) >= _BATCH_SIZE:
                    new_conn.executemany(
                        "INSERT OR REPLACE INTO funnel_minutes "
                        "(minute_ts, non_nba_count, unparsed_count) VALUES (?, ?, ?)",
                        m_batch,
                    )
                    new_conn.commit()
                    m_batch.clear()
            if m_batch:
                new_conn.executemany(
                    "INSERT OR REPLACE INTO funnel_minutes "
                    "(minute_ts, non_nba_count, unparsed_count) VALUES (?, ?, ?)",
                    m_batch,
                )
                new_conn.commit()
        except sqlite3.OperationalError:
            pass

        # Write accumulated class counters.
        if counters:
            cc_rows = [
                (m_ts, cross, qcls, cov, band, has_tc, excl, n)
                for (m_ts, cross, qcls, cov, band, has_tc, excl), n in sorted(counters.items())
            ]
            new_conn.executemany(
                """
                INSERT INTO funnel_class_counts (
                    minute_ts, cross_game, quantity_class, coverage, band_class,
                    has_target_cost, target_cost_excludes_fees, n
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(
                    minute_ts, cross_game, quantity_class, coverage, band_class,
                    has_target_cost, target_cost_excludes_fees
                )
                DO UPDATE SET n = n + excluded.n
                """,
                cc_rows,
            )
            new_conn.commit()

        # Verify stage aggregates: old == new (stored rows + class_count_totals).
        new_agg = _empty_agg()
        n_cur = new_conn.execute(
            "SELECT cross_game, resolved_quantity, consensus_coverage, band_hypothetical "
            "FROM funnel_rfqs"
        )
        while True:
            rows = n_cur.fetchmany(_BATCH_SIZE)
            if not rows:
                break
            for r in rows:
                _bump_stage_agg(new_agg, dict(r))

        for r in new_conn.execute(
            "SELECT cross_game, quantity_class, coverage, band_class, SUM(n) AS n "
            "FROM funnel_class_counts GROUP BY 1, 2, 3, 4"
        ).fetchall():
            n = int(r["n"])
            new_agg["total"] += n
            if int(r["cross_game"]) == 1:
                new_agg["cross"] += n
                qcls = r["quantity_class"]
                new_agg[f"qty_{qcls}"] += n
                if qcls == "one" and int(r["coverage"]) == 1:
                    new_agg["cov_within_q_one"] += n
                    band = r["band_class"]
                    if band == "primary":
                        new_agg["band_primary_within"] += n
                    elif band == "secondary":
                        new_agg["band_secondary_within"] += n

        verified = (old_agg == new_agg)
        return {
            "total_rows": total_rows,
            "protected_rows": protected_rows,
            "counted_rows": counted_rows,
            "minute_rows": minute_rows,
            "verified": verified,
        }
    finally:
        old_conn.close()
        new_conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Migrate a legacy funnel SQLite DB into the compacted retained format."
    )
    parser.add_argument("old", help="Path to existing legacy funnel SQLite DB (read-only)")
    parser.add_argument("new", help="Path to new retained funnel SQLite DB (must not exist)")
    args = parser.parse_args(argv)
    stats = build_retained_db(args.old, args.new)
    print(json.dumps(stats, sort_keys=True))
    return 0 if stats["verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
