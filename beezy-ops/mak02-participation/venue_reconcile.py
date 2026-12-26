"""Identifier-level venue reconciliation for the quoting arms (OPS-226 evidence build).

Built to the consolidated Astra R2/R3 demand: the arms' reads must grade
against venue truth, not the arms' own records. This module pulls the
account's actual fills, settlements, positions, and balance from Kalshi's
paginated history and joins them to an arm journal BY VENUE IDENTIFIER:

* journal `executions.venue_execution_id` (the venue order/trade id captured
  at execution time) is matched against venue fills by `trade_id` and
  `order_id`; matched fills are field-checked (count and fee) per execution.
* settled journal positions are checked against the venue settlement row for
  their combo ticker (market result first; cash compared only when every
  venue fill on that ticker is arm-matched, so a shared account never makes
  an aggregate look attributable when it is not).
* venue fills on arm tickers that no journal execution claims are reported
  as venue-only fills for review. They are never silently dropped.

Absence is never proof of absence: every history section records how many
pages were fetched and whether its cursor chain terminated cleanly. A
section that errors or hits the page cap marks the whole run incomplete,
and consumers (the S2 read) must treat an incomplete run as inconclusive,
never as a clean bill.

The store is append-only sqlite: one row per run, one row per checked item,
so the Jan 20 read and any later audit can replay exactly what was seen.

CLI (read-only against the venue; production quoting is never armed here):

    python venue_reconcile.py --journal <arm journal.sqlite3> \
        --store <venue_reconcile.sqlite3> [--funnel <funnel.sqlite3>] \
        [--arm ops-226-s2]
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
import time
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from journal import Journal  # noqa: E402

MAX_PAGES = 50
PAGE_LIMIT = 1000
FEE_TOLERANCE = 0.011  # venue fee_cost is a decimal string; journal fee_actual dollars
COUNT_TOLERANCE = 1e-9
CASH_TOLERANCE = 0.02

STATUS_MATCHED = "MATCHED"
STATUS_FIELD_MISMATCH = "FIELD_MISMATCH"
STATUS_NOT_FOUND = "NOT_FOUND_IN_VENUE_HISTORY"
STATUS_ID_MISSING = "JOURNAL_ID_MISSING"
STATUS_VENUE_ONLY_FILL = "VENUE_ONLY_FILL"
STATUS_SETTLEMENT_MATCHED = "SETTLEMENT_MATCHED"
STATUS_SETTLEMENT_MISMATCH = "SETTLEMENT_MISMATCH"
STATUS_SETTLEMENT_NOT_FOUND = "SETTLEMENT_NOT_FOUND"
STATUS_SETTLEMENT_NOT_CHECKABLE = "SETTLEMENT_NOT_CHECKABLE"
STATUS_CASH_MATCHED = "CASH_MATCHED"
STATUS_CASH_MISMATCH = "CASH_MISMATCH"
STATUS_CASH_UNVERIFIABLE = "CASH_UNVERIFIABLE_SHARED_TICKER"


def _paginate(client, path: str, list_key: str, *, max_pages: int = MAX_PAGES) -> dict:
    """Cursor-paginated GET. Returns rows plus completeness evidence."""
    rows: list[dict] = []
    cursor: str | None = None
    pages = 0
    error: str | None = None
    terminated_cleanly = False
    while pages < max_pages:
        params: dict = {"limit": PAGE_LIMIT}
        if cursor:
            params["cursor"] = cursor
        try:
            data = client.request("GET", path, params=params)
        except Exception as exc:  # noqa: BLE001 -- recorded, never hidden
            error = repr(exc)
            break
        pages += 1
        batch = data.get(list_key) or []
        rows.extend(batch)
        cursor = data.get("cursor") or None
        if not cursor:
            terminated_cleanly = True
            break
    return {
        "rows": rows,
        "pages": pages,
        "terminated_cleanly": terminated_cleanly,
        "hit_page_cap": pages >= max_pages and not terminated_cleanly,
        "error": error,
    }


def fetch_venue_history(client, *, max_pages: int = MAX_PAGES) -> dict:
    """Pull fills, settlements, positions, and balance with completeness flags."""
    fills = _paginate(client, "/portfolio/fills", "fills", max_pages=max_pages)
    settlements = _paginate(
        client, "/portfolio/settlements", "settlements", max_pages=max_pages
    )
    positions = _paginate(
        client, "/portfolio/positions", "market_positions", max_pages=max_pages
    )
    balance = None
    balance_error = None
    try:
        balance = client.get_balance()
    except Exception as exc:  # noqa: BLE001
        balance_error = repr(exc)
    sections = {
        "fills": {k: v for k, v in fills.items() if k != "rows"},
        "settlements": {k: v for k, v in settlements.items() if k != "rows"},
        "positions": {k: v for k, v in positions.items() if k != "rows"},
        "balance": {"error": balance_error},
    }
    complete = all(
        s.get("terminated_cleanly") and not s.get("error")
        for s in (sections["fills"], sections["settlements"], sections["positions"])
    )
    return {
        "fills": fills["rows"],
        "settlements": settlements["rows"],
        "positions": positions["rows"],
        "balance": balance,
        "sections": sections,
        "complete": complete,
    }


def _fnum(value, default=None):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def reconcile(
    journal: Journal,
    venue: dict,
    *,
    combo_ticker_by_rfq: dict[str, str] | None = None,
) -> dict:
    """Join one arm journal to fetched venue history by venue identifiers."""
    combo_ticker_by_rfq = combo_ticker_by_rfq or {}
    with journal._lock:
        executions = [dict(r) for r in journal._c.execute("SELECT * FROM executions").fetchall()]
        positions = [dict(r) for r in journal._c.execute("SELECT * FROM positions").fetchall()]
        quotes = {
            str(r["quote_id"]): dict(r)
            for r in journal._c.execute("SELECT * FROM quotes").fetchall()
        }
        decisions = [dict(r) for r in journal._c.execute("SELECT * FROM decisions").fetchall()]

    arm_tickers: set[str] = set(combo_ticker_by_rfq.values())
    for dec in decisions:
        try:
            legs = json.loads(dec.get("legs_json") or "[]")
        except (TypeError, ValueError):
            legs = []
        for leg in legs:
            if isinstance(leg, dict) and leg.get("ticker"):
                arm_tickers.add(str(leg["ticker"]))

    fills = venue["fills"]
    fills_by_trade = {str(f.get("trade_id")): f for f in fills if f.get("trade_id")}
    fills_by_order = {str(f.get("order_id")): f for f in fills if f.get("order_id")}

    items: list[dict] = []
    consumed_fill_ids: set[str] = set()
    matched = 0
    field_mismatches: list[dict] = []
    not_found: list[str] = []
    id_missing: list[str] = []

    for ex in executions:
        exec_id = str(ex["execution_id"])
        venue_id = (ex.get("venue_execution_id") or "").strip()
        if not venue_id:
            id_missing.append(exec_id)
            items.append({
                "kind": "execution", "key": exec_id, "status": STATUS_ID_MISSING,
                "detail": {"venue_execution_id": None},
            })
            continue
        fill = fills_by_trade.get(venue_id) or fills_by_order.get(venue_id)
        if fill is None:
            not_found.append(exec_id)
            items.append({
                "kind": "execution", "key": exec_id, "status": STATUS_NOT_FOUND,
                "detail": {"venue_execution_id": venue_id},
            })
            continue
        consumed_fill_ids.add(str(fill.get("fill_id") or fill.get("trade_id") or ""))
        problems = []
        fill_count = _fnum(fill.get("count_fp"))
        if fill_count is None or abs(fill_count - float(ex["quantity"])) > COUNT_TOLERANCE:
            problems.append(
                f"count venue={fill.get('count_fp')} journal={ex['quantity']}"
            )
        fill_fee = _fnum(fill.get("fee_cost"))
        journal_fee = _fnum(ex.get("fee_actual"))
        if fill_fee is None or journal_fee is None or abs(fill_fee - journal_fee) > FEE_TOLERANCE:
            problems.append(
                f"fee venue={fill.get('fee_cost')} journal={ex.get('fee_actual')}"
            )
        if problems:
            entry = {
                "execution_id": exec_id,
                "venue_execution_id": venue_id,
                "problems": problems,
            }
            field_mismatches.append(entry)
            items.append({
                "kind": "execution", "key": exec_id,
                "status": STATUS_FIELD_MISMATCH, "detail": entry,
            })
        else:
            matched += 1
            items.append({
                "kind": "execution", "key": exec_id, "status": STATUS_MATCHED,
                "detail": {
                    "venue_execution_id": venue_id,
                    "fill_id": fill.get("fill_id"),
                    "ticker": fill.get("ticker"),
                },
            })

    venue_only_fills: list[dict] = []
    other_account_fills = 0
    for fill in fills:
        fid = str(fill.get("fill_id") or fill.get("trade_id") or "")
        if fid in consumed_fill_ids:
            continue
        ticker = str(fill.get("ticker") or fill.get("market_ticker") or "")
        if ticker in arm_tickers:
            entry = {
                "fill_id": fill.get("fill_id"),
                "trade_id": fill.get("trade_id"),
                "order_id": fill.get("order_id"),
                "ticker": ticker,
                "count_fp": fill.get("count_fp"),
                "created_time": fill.get("created_time"),
            }
            venue_only_fills.append(entry)
            items.append({
                "kind": "venue_fill", "key": fid or ticker,
                "status": STATUS_VENUE_ONLY_FILL, "detail": entry,
            })
        else:
            other_account_fills += 1

    settlements_by_ticker = {
        str(s.get("ticker")): s for s in venue["settlements"] if s.get("ticker")
    }
    fills_by_ticker: dict[str, list[dict]] = {}
    for fill in fills:
        fills_by_ticker.setdefault(str(fill.get("ticker") or ""), []).append(fill)

    settlement_results: list[dict] = []
    cash_mismatches: list[dict] = []
    settled_cash_by_ticker: dict[str, float] = {}
    for pos in positions:
        if pos.get("state") == "settled" and pos.get("cashflow") is not None:
            q = quotes.get(str(pos["quote_id"]))
            rfq_id = str(q["rfq_id"]) if q else None
            combo = combo_ticker_by_rfq.get(rfq_id or "")
            if combo:
                settled_cash_by_ticker[combo] = (
                    settled_cash_by_ticker.get(combo, 0.0) + float(pos["cashflow"])
                )
    checked_combos: set[str] = set()
    for pos in positions:
        if pos.get("state") != "settled":
            continue
        q = quotes.get(str(pos["quote_id"]))
        rfq_id = str(q["rfq_id"]) if q else None
        combo = combo_ticker_by_rfq.get(rfq_id or "")
        key = str(pos["position_id"])
        if not combo:
            items.append({
                "kind": "settlement", "key": key,
                "status": STATUS_SETTLEMENT_NOT_CHECKABLE,
                "detail": {"rfq_id": rfq_id, "reason": "combo ticker unavailable"},
            })
            settlement_results.append({"position_id": key, "status": STATUS_SETTLEMENT_NOT_CHECKABLE})
            continue
        row = settlements_by_ticker.get(combo)
        if row is None:
            items.append({
                "kind": "settlement", "key": key, "status": STATUS_SETTLEMENT_NOT_FOUND,
                "detail": {"combo_ticker": combo},
            })
            settlement_results.append({"position_id": key, "status": STATUS_SETTLEMENT_NOT_FOUND})
            continue
        market_result = str(row.get("market_result") or "").lower()
        expected = {"no_win": "no", "yes_win": "yes"}.get(str(pos.get("outcome")))
        if expected is None or market_result != expected:
            entry = {
                "position_id": key, "combo_ticker": combo,
                "venue_market_result": market_result,
                "journal_outcome": pos.get("outcome"),
            }
            items.append({
                "kind": "settlement", "key": key,
                "status": STATUS_SETTLEMENT_MISMATCH, "detail": entry,
            })
            settlement_results.append({"position_id": key, "status": STATUS_SETTLEMENT_MISMATCH, **entry})
            continue
        items.append({
            "kind": "settlement", "key": key, "status": STATUS_SETTLEMENT_MATCHED,
            "detail": {"combo_ticker": combo, "venue_market_result": market_result},
        })
        settlement_results.append({"position_id": key, "status": STATUS_SETTLEMENT_MATCHED})
        if combo in checked_combos:
            continue
        checked_combos.add(combo)
        ticker_fills = fills_by_ticker.get(combo, [])
        all_arm = all(
            str(f.get("fill_id") or f.get("trade_id") or "") in consumed_fill_ids
            for f in ticker_fills
        ) and len(ticker_fills) > 0
        if not all_arm:
            items.append({
                "kind": "settlement_cash", "key": combo,
                "status": STATUS_CASH_UNVERIFIABLE,
                "detail": {"reason": "venue fills on this ticker are not exclusively the arm's"},
            })
            continue
        venue_revenue = _fnum(row.get("revenue_dollars"))
        journal_cash = settled_cash_by_ticker.get(combo, 0.0)
        if venue_revenue is None or abs(venue_revenue - journal_cash) > CASH_TOLERANCE:
            entry = {
                "combo_ticker": combo,
                "venue_revenue_dollars": row.get("revenue_dollars"),
                "journal_cashflow_sum": round(journal_cash, 6),
            }
            cash_mismatches.append(entry)
            items.append({
                "kind": "settlement_cash", "key": combo,
                "status": STATUS_CASH_MISMATCH, "detail": entry,
            })
        else:
            items.append({
                "kind": "settlement_cash", "key": combo, "status": STATUS_CASH_MATCHED,
                "detail": {
                    "venue_revenue_dollars": row.get("revenue_dollars"),
                    "journal_cashflow_sum": round(journal_cash, 6),
                },
            })

    settlement_mismatches = [
        r for r in settlement_results if r["status"] == STATUS_SETTLEMENT_MISMATCH
    ]
    discrepancies = (
        [{"kind": "execution_field", **m} for m in field_mismatches]
        + [{"kind": "settlement_result", **m} for m in settlement_mismatches]
        + [{"kind": "settlement_cash", **m} for m in cash_mismatches]
    )
    summary = {
        "complete": bool(venue["complete"]),
        "sections": venue["sections"],
        "executions_total": len(executions),
        "executions_matched": matched,
        "field_mismatches": field_mismatches,
        "unreconciled_execution_ids": not_found + id_missing,
        "not_found_execution_ids": not_found,
        "id_missing_execution_ids": id_missing,
        "venue_only_fills": venue_only_fills,
        "other_account_fills_ignored": other_account_fills,
        "settlements_checked": settlement_results,
        "settlement_mismatches": settlement_mismatches,
        "cash_mismatches": cash_mismatches,
        "discrepancies": discrepancies,
        "venue_positions_rows": len(venue["positions"]),
        "balance": venue["balance"],
        "arm_tickers": sorted(arm_tickers),
    }
    return {"summary": summary, "items": items}


class VenueReconcileStore:
    def __init__(self, path: str):
        self._c = sqlite3.connect(path)
        self._c.row_factory = sqlite3.Row
        self._c.executescript(
            """
            CREATE TABLE IF NOT EXISTS runs (
                run_id TEXT PRIMARY KEY,
                ts REAL NOT NULL,
                arm TEXT,
                complete INTEGER NOT NULL,
                summary_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS items (
                run_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                item_key TEXT NOT NULL,
                status TEXT NOT NULL,
                detail_json TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_items_run ON items(run_id);
            """
        )
        self._c.commit()

    def record(self, run_id: str, ts: float, arm: str, result: dict) -> None:
        summary = result["summary"]
        self._c.execute(
            "INSERT INTO runs VALUES (?,?,?,?,?)",
            (run_id, ts, arm, 1 if summary["complete"] else 0, json.dumps(summary)),
        )
        self._c.executemany(
            "INSERT INTO items VALUES (?,?,?,?,?)",
            [
                (run_id, it["kind"], it["key"], it["status"], json.dumps(it["detail"]))
                for it in result["items"]
            ],
        )
        self._c.commit()

    def latest_summary(self) -> dict | None:
        row = self._c.execute(
            "SELECT summary_json FROM runs ORDER BY ts DESC LIMIT 1"
        ).fetchone()
        return json.loads(row["summary_json"]) if row else None

    def close(self) -> None:
        self._c.close()


def combo_tickers_from_funnel(funnel_path: str | None) -> dict[str, str]:
    if not funnel_path:
        return {}
    conn = sqlite3.connect(f"file:{funnel_path}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    try:
        rows = conn.execute(
            "SELECT rfq_id, market_ticker FROM funnel_rfqs WHERE market_ticker IS NOT NULL"
        ).fetchall()
    finally:
        conn.close()
    return {str(r["rfq_id"]): str(r["market_ticker"]) for r in rows}


def run_reconciliation(
    client,
    journal: Journal,
    store: VenueReconcileStore,
    *,
    arm: str,
    funnel_path: str | None = None,
    now: float | None = None,
) -> dict:
    venue = fetch_venue_history(client)
    result = reconcile(
        journal, venue, combo_ticker_by_rfq=combo_tickers_from_funnel(funnel_path)
    )
    run_id = uuid.uuid4().hex[:16]
    ts = time.time() if now is None else float(now)
    store.record(run_id, ts, arm, result)
    summary = dict(result["summary"])
    summary["run_id"] = run_id
    summary["run_ts"] = ts
    summary["arm"] = arm
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--journal", required=True)
    ap.add_argument("--store", required=True)
    ap.add_argument("--funnel", default=None)
    ap.add_argument("--arm", default="ops-226-s2")
    ap.add_argument("--env", default="production")
    args = ap.parse_args(argv)

    import runner as _runner
    import secrets_loader

    key_id, pem = secrets_loader.load_kalshi_credentials(args.env)
    client, _ = _runner._build_client(args.env, False, key_id, pem)
    journal = Journal(args.journal)
    store = VenueReconcileStore(args.store)
    try:
        summary = run_reconciliation(
            client, journal, store, arm=args.arm, funnel_path=args.funnel
        )
    finally:
        store.close()
        journal.close()
    print(json.dumps(summary, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
