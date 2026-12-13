"""mlb.execution.prophetx.books -- ProphetX odds math and market/probe book adapters.

Safety invariants:
- `prob_to_american_conservative` guarantees implied_prob(result) <= clamped target prob so the
  quoter never posts a price more generous than its fair/offset/fee/skew target.
- `views_from_probe_rows` emits synthetic `probe:{outcome_id}` strike IDs for offline dry-run
  replay only; live quoting must always use `views_from_markets` with real venue `strike_id`s.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Iterable

TOURNAMENTS: dict[int, str] = {
    132: "NBA",
    234: "NHL",
    31: "NFL",
    27653: "NCAAF",
}


def american_to_prob(price: float | int | None) -> float | None:
    """Convert signed American odds to implied probability; returns None for 0 or None."""
    if price is None:
        return None
    p = float(price)
    if p > 0.0:
        return 100.0 / (p + 100.0)
    if p < 0.0:
        return (-p) / ((-p) + 100.0)
    return None


def _step_american(price: int, delta: int) -> int:
    """Step an integer American price by +1 (lower prob) or -1 (higher prob), skipping (-99..+99)."""
    if delta > 0:
        if price == -100:
            return 101
        return price + 1
    if delta < 0:
        if price == 100:
            return -101
        return price - 1
    return price


def prob_to_american_conservative(prob: float) -> int:
    """Return the integer American price whose implied prob is the largest value <= clamped prob.

    Inputs outside [0.001, 0.999] are clamped into [0.001, 0.999] before conversion.
    Increasing the signed integer American price by +1 decreases implied probability in both
    negative (<= -100) and positive (>= +100) regions; the (-99..+99) gap is skipped so the
    returned price always sits on a valid American odds ladder.
    """
    p = max(0.001, min(0.999, float(prob)))
    exact = (-100.0 * p / (1.0 - p)) if p >= 0.5 else (100.0 * (1.0 - p) / p)
    price = int(round(exact))
    if -99 <= price <= 99:
        price = -100 if p >= 0.5 else 100

    for _ in range(20):
        cur_p = american_to_prob(price)
        if cur_p is not None and cur_p > p:
            price = _step_american(price, +1)
            continue
        tighter = _step_american(price, -1)
        tighter_p = american_to_prob(tighter)
        if tighter_p is not None and tighter_p <= p:
            price = tighter
            continue
        break
    return price


def parse_ts(value: Any) -> datetime | None:
    """Parse an ISO-8601 timestamp (or numeric epoch) into a UTC-aware datetime, or None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(float(value), tz=timezone.utc)
    if isinstance(value, datetime):
        return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)
    text = str(value).strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


@dataclass(frozen=True)
class OutcomeView:
    strike_id: str
    name: str
    best_prob: float
    best_price: float
    touch_qty: float


@dataclass(frozen=True)
class BookView:
    event_id: str
    event_name: str
    tournament: str
    tournament_id: int
    market_id: str
    market_name: str
    market_type: str
    category: str
    line: Any
    scheduled_ts: float | None
    mins_to_start: float | None
    outcomes: tuple[OutcomeView, OutcomeView]
    spread: float
    sample_ts: float


def _norm_mid_distance(view: BookView) -> float:
    p0 = view.outcomes[0].best_prob
    p1 = view.outcomes[1].best_prob
    denom = p0 + p1
    if denom <= 0.0:
        return float("inf")
    return abs((p0 / denom) - 0.5)


def _select_main_rungs(views: list[BookView]) -> tuple[list[BookView], int]:
    """Group by (event_id, market_id); when >1 distinct line exists, keep only mid closest to 0.5."""
    groups: dict[tuple[str, str], list[BookView]] = {}
    for v in views:
        groups.setdefault((v.event_id, v.market_id), []).append(v)

    kept: list[BookView] = []
    non_main = 0
    for group in groups.values():
        if len(group) == 1:
            kept.append(group[0])
            continue
        best = min(group, key=lambda v: (_norm_mid_distance(v), str(v.line)))
        kept.append(best)
        non_main += len(group) - 1
    return kept, non_main


def views_from_probe_rows(rows: Iterable[dict[str, Any]]) -> tuple[list[BookView], dict[str, int]]:
    """Convert banked probe JSONL rows into deduplicated, main-rung `BookView`s and filter stats.

    Emits synthetic `probe:{outcome_id}` strike_ids suitable ONLY for offline dry-run replay.
    Computes `mins_to_start` from `(scheduled_utc - sample_ts_utc)` on the row itself so
    offline fixtures are deterministic regardless of wall-clock time.
    """
    stats = {
        "rows_in": 0,
        "kept_books": 0,
        "non_main_rungs": 0,
        "filtered_category": 0,
        "filtered_status": 0,
        "filtered_shape": 0,
    }
    deduped: dict[tuple[str, str, Any], BookView] = {}

    for row in rows:
        stats["rows_in"] += 1
        if not isinstance(row, dict):
            stats["filtered_shape"] += 1
            continue
        if row.get("category") != "Game Lines":
            stats["filtered_category"] += 1
            continue
        if row.get("event_status") != "not_started":
            stats["filtered_status"] += 1
            continue

        outcomes_raw = row.get("outcomes")
        if not isinstance(outcomes_raw, (list, tuple)) or len(outcomes_raw) != 2:
            stats["filtered_shape"] += 1
            continue
        if not all(isinstance(o, dict) and o.get("best_prob") is not None for o in outcomes_raw):
            stats["filtered_shape"] += 1
            continue

        sample_dt = parse_ts(row.get("sample_ts_utc"))
        if sample_dt is None:
            stats["filtered_shape"] += 1
            continue
        sample_ts = sample_dt.timestamp()
        sched_dt = parse_ts(row.get("scheduled_utc"))
        scheduled_ts = sched_dt.timestamp() if sched_dt is not None else None
        mins_to_start = ((scheduled_ts - sample_ts) / 60.0) if scheduled_ts is not None else None

        ov_list: list[OutcomeView] = []
        valid_probs = True
        for o in outcomes_raw:
            bp = float(o["best_prob"])
            if not (0.0 < bp < 1.0):
                valid_probs = False
                break
            oid = o.get("outcome_id")
            ov_list.append(
                OutcomeView(
                    strike_id=f"probe:{oid}" if oid is not None else "probe:",
                    name=str(o.get("name") or ""),
                    best_prob=bp,
                    best_price=float(o.get("best_price") or 0.0),
                    touch_qty=float(o.get("touch_qty") or 0.0),
                )
            )
        if not valid_probs or len(ov_list) != 2:
            stats["filtered_shape"] += 1
            continue

        event_id = str(row.get("event_id") or "")
        market_id = str(row.get("market_id") or "")
        line = row.get("line")
        tid = int(row.get("tournament_id") or 0)
        tournament = str(row.get("tournament") or TOURNAMENTS.get(tid) or "")
        spread = ov_list[0].best_prob + ov_list[1].best_prob - 1.0

        view = BookView(
            event_id=event_id,
            event_name=str(row.get("event") or row.get("event_name") or ""),
            tournament=tournament,
            tournament_id=tid,
            market_id=market_id,
            market_name=str(row.get("market_name") or ""),
            market_type=str(row.get("type") or ""),
            category=str(row.get("category") or ""),
            line=line,
            scheduled_ts=scheduled_ts,
            mins_to_start=mins_to_start,
            outcomes=(ov_list[0], ov_list[1]),
            spread=spread,
            sample_ts=sample_ts,
        )

        dkey = (event_id, market_id, line)
        prev = deduped.get(dkey)
        if prev is None or view.sample_ts >= prev.sample_ts:
            deduped[dkey] = view

    final_views, non_main = _select_main_rungs(list(deduped.values()))
    stats["non_main_rungs"] = non_main
    stats["kept_books"] = len(final_views)
    return final_views, stats


def _book_from_selections(
    *,
    event_id: str,
    event_name: str,
    tournament: str,
    tournament_id: int,
    market: dict[str, Any],
    selections: Any,
    line: Any,
    scheduled_ts: float | None,
    mins_to_start: float | None,
    sample_ts: float,
) -> BookView | None:
    if not isinstance(selections, (list, tuple)) or len(selections) != 2:
        return None

    ov_list: list[OutcomeView] = []
    for group in selections:
        if not isinstance(group, (list, tuple)) or not group:
            return None
        valid_levels = [
            lv for lv in group
            if isinstance(lv, dict) and american_to_prob(lv.get("price")) is not None
        ]
        if not valid_levels:
            return None
        best = max(valid_levels, key=lambda lv: float(lv["price"]))
        best_price = float(best["price"])
        best_prob = american_to_prob(best_price)
        if best_prob is None:
            return None
        ov_list.append(
            OutcomeView(
                strike_id=str(best.get("strike_id") or ""),
                name=str(best.get("name") or ""),
                best_prob=best_prob,
                best_price=best_price,
                touch_qty=float(best.get("quantity") or 0.0),
            )
        )

    if len(ov_list) != 2:
        return None

    spread = ov_list[0].best_prob + ov_list[1].best_prob - 1.0
    return BookView(
        event_id=event_id,
        event_name=event_name,
        tournament=tournament,
        tournament_id=tournament_id,
        market_id=str(market.get("id") or market.get("market_id") or ""),
        market_name=str(market.get("name") or ""),
        market_type=str(market.get("type") or ""),
        category=str(market.get("category_name") or ""),
        line=line,
        scheduled_ts=scheduled_ts,
        mins_to_start=mins_to_start,
        outcomes=(ov_list[0], ov_list[1]),
        spread=spread,
        sample_ts=sample_ts,
    )


def views_from_markets(
    event: dict[str, Any],
    markets: Iterable[dict[str, Any]],
    now: float | None = None,
) -> list[BookView]:
    """Build main-rung `BookView`s from raw ProphetX event + `/v4/mm/get_markets` payloads."""
    sample_ts = float(time.time() if now is None else now)
    event_id = str(event.get("event_id") or event.get("id") or "")
    event_name = str(event.get("name") or event.get("event_name") or event.get("display_name") or "")
    tid = int(event.get("tournament_id") or 0)
    tournament = str(event.get("tournament_name") or event.get("tournament") or TOURNAMENTS.get(tid) or "")
    sched_dt = parse_ts(event.get("scheduled") or event.get("scheduled_utc"))
    scheduled_ts = sched_dt.timestamp() if sched_dt is not None else None
    mins_to_start = ((scheduled_ts - sample_ts) / 60.0) if scheduled_ts is not None else None

    candidates: list[BookView] = []
    for market in markets or ():
        if not isinstance(market, dict):
            continue
        if market.get("category_name") != "Game Lines":
            continue

        top_sels = market.get("selections")
        if top_sels:
            v = _book_from_selections(
                event_id=event_id,
                event_name=event_name,
                tournament=tournament,
                tournament_id=tid,
                market=market,
                selections=top_sels,
                line=market.get("strike"),
                scheduled_ts=scheduled_ts,
                mins_to_start=mins_to_start,
                sample_ts=sample_ts,
            )
            if v is not None:
                candidates.append(v)

        for strike in market.get("market_strikes") or ():
            if not isinstance(strike, dict):
                continue
            s_sels = strike.get("selections")
            first_strike = None
            if isinstance(s_sels, (list, tuple)):
                for grp in s_sels:
                    if isinstance(grp, (list, tuple)) and grp and isinstance(grp[0], dict):
                        first_strike = grp[0].get("strike")
                        if first_strike is not None:
                            break
            s_line = first_strike if first_strike is not None else strike.get("name")
            v = _book_from_selections(
                event_id=event_id,
                event_name=event_name,
                tournament=tournament,
                tournament_id=tid,
                market=market,
                selections=s_sels,
                line=s_line,
                scheduled_ts=scheduled_ts,
                mins_to_start=mins_to_start,
                sample_ts=sample_ts,
            )
            if v is not None:
                candidates.append(v)

    kept, _ = _select_main_rungs(candidates)
    return kept
