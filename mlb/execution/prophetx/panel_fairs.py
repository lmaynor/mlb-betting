"""mlb.execution.prophetx.panel_fairs -- Panel-fair adapter for ProphetX quoting (DRY-RUN).

Wires the production maker-fair service of record
(~/workspace/beezy/panel-fair/panel_fair.py, Provisional v1 per
RUL-20261129: power devig, Tier1/Tier2 weighted median, leave-venue-out)
into the ProphetX quoter.

Fair source of record: the BestBook websocket bank
(~/workspace/beezy/bestbook-eval/bestbook_stream.jsonl, recorder fleet
process `bestbook-recorder`) and its board cache
(bestbook_state_cache.json). There is NO persisted production fairs
file in the FileFairProvider format today; fairs are computed on
demand by the panel service. This adapter is the bridge:

- `BestBookPanelFairProvider` seeds a panel_fair.FairService from the
  board cache (or folds live bank records via `apply_record`) and
  answers `fair_prob0(view)` with venue="prophetx", so ProphetX's own
  prices (book code `px`) are strictly excluded from its own fairs.
- `views_from_bestbook_cache` builds quoter BookViews from the `px`
  rows of the same cache (the ProphetX Market Data API key currently
  on file returns HTTP 401 -- see beezy/prophetx-api-path/PREP-REPORT.md
  Dec 11 update -- so the venue's own book is read through the banked
  BestBook px rows instead; sizes ride along as touch quantities).
- `export_fairs_snapshot` writes a FileFairProvider-format JSON so the
  existing `scripts/prophetx_live_quotes.py --fairs-file` path can
  consume panel fairs without code changes.

INCOMPLETE / dry-run only (see the Lane B report):
- BookView event/market/strike ids here are BestBook ids
  (`bb:{line_id}:{side}` strikes), NOT ProphetX venue ids. The
  ProphetX<->BestBook crosswalk does not exist yet; until it does,
  exported snapshot keys cannot match live `views_from_markets` keys
  and no order could be routed from these views. Dry-run evaluation
  only; nothing here constructs an orders client.
- No standing driver folds the live bank into this provider inside
  `run_live`; the live loop still uses FileFairProvider + reload.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from mlb.execution.prophetx.books import BookView, OutcomeView
from mlb.execution.prophetx.freshness import BookTick, FairObservation

PANEL_FAIR_DIR = Path.home() / "workspace" / "beezy" / "panel-fair"
BESTBOOK_DIR = Path.home() / "workspace" / "beezy" / "bestbook-eval"
VENUE = "prophetx"
GAME_LINE_TYPES = ("moneyline", "spread", "total")


def _load_panel_fair():
    if str(PANEL_FAIR_DIR) not in sys.path:
        sys.path.insert(0, str(PANEL_FAIR_DIR))
    import panel_fair  # noqa: WPS433 (path import is the integration seam)

    return panel_fair


def parse_iso_epoch(text: str | None) -> float | None:
    if not text:
        return None
    t = str(text).strip()
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(t)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.timestamp()


def load_mapping_starts(mapping_path: str | Path) -> dict[str, float]:
    """bb_event_id -> start epoch, from bestbook_mapping_<date>.json."""
    with open(mapping_path, "r", encoding="utf-8") as fh:
        raw = json.load(fh)
    starts: dict[str, float] = {}
    for entry in (raw.get("by_our_code") or {}).values():
        if not isinstance(entry, dict):
            continue
        ev = entry.get("bb_event_id")
        ts = parse_iso_epoch(entry.get("start"))
        if ev and ts is not None:
            starts[str(ev)] = ts
    return starts


class BestBookPanelFairProvider:
    """fair_prob0 provider backed by the production panel-fair service."""

    def __init__(self, line_filter=None):
        pf = _load_panel_fair()
        self._pf = pf
        self.service = pf.FairService(line_filter=line_filter)

    # -- state feeding -------------------------------------------------
    def seed_from_cache_lines(self, lines: dict[str, Any], recv_t: float) -> int:
        n = 0
        for line in lines.values():
            if isinstance(line, dict) and self.service.state.set_line_state(line, recv_t):
                n += 1
        return n

    def apply_record(self, rec: dict[str, Any]):
        """Fold one raw bank record (live tailing hook; unused in dry-run)."""
        return self.service.apply_record(rec)

    def set_start(self, bb_event: str, start_epoch: float | None) -> None:
        self.service.set_start(bb_event, start_epoch)

    # -- quoter provider interface --------------------------------------
    def fair_prob0(self, view: BookView) -> float | None:
        # BookView.market_id carries the BestBook line id in this adapter
        # (see views_from_bestbook_cache); event_id is the bb event id.
        res = self.service.fair(VENUE, view.event_id, view.market_id, as_of=view.sample_ts)
        if not res.get("valid"):
            return None
        prob = res.get("prob")
        return float(prob) if prob is not None else None

    def fair_detail(self, view: BookView) -> dict[str, Any]:
        return self.service.fair(VENUE, view.event_id, view.market_id, as_of=view.sample_ts)

    def fair_observation(self, view: BookView, now: float) -> FairObservation:
        """Build a `FairObservation` snapshot from `fair_detail(view)` for freshness gating."""
        detail = self.fair_detail(view)
        books = tuple(
            BookTick(
                book=str(b["book"]),
                prob=float(b["prob"]),
                tick_ts=(
                    view.sample_ts - float(b["age_s"])
                    if b.get("age_s") is not None
                    else view.sample_ts
                ),
                tier=int(b.get("tier") or 0),
                weight=float(b.get("weight") or 0.0),
            )
            for b in (detail.get("books_used") or [])
        )
        latest_book_tick_ts = max((b.tick_ts for b in books), default=None)
        fair_prob0 = (
            float(detail["prob"])
            if detail.get("valid") and detail.get("prob") is not None
            else None
        )
        last_msg_t = self.service.state.last_msg_t
        stream_last_ts = float(last_msg_t) if last_msg_t is not None else None
        raw_disp = detail.get("dispersion_c")
        dispersion_c = float(raw_disp) if raw_disp is not None else None
        return FairObservation(
            fair_prob0=fair_prob0,
            eval_ts=float(now),
            snapshot_ts=view.sample_ts,
            latest_book_tick_ts=latest_book_tick_ts,
            books=books,
            n_fresh_books=int(detail.get("n_fresh_books") or 0),
            dispersion_c=dispersion_c,
            stream_last_ts=stream_last_ts,
            bank_last_write_ts=view.sample_ts,
            mins_to_start=view.mins_to_start,
            started=(view.mins_to_start is not None and view.mins_to_start < 0),
            direct_stream=False,
            clock_stopped=False,
        )


def _px_outcomes(line: dict[str, Any]) -> tuple[OutcomeView, OutcomeView] | None:
    prices = {}
    for p in line.get("prices") or []:
        if p.get("book") == "px" and p.get("prob") is not None and p.get("side") in ("yes", "no"):
            prices[p["side"]] = p
    if "yes" not in prices or "no" not in prices:
        return None
    names = {o.get("side"): str(o.get("name") or "") for o in line.get("outcomes") or []}
    out = []
    for side in ("yes", "no"):
        p = prices[side]
        out.append(
            OutcomeView(
                strike_id=f"bb:{line.get('id')}:{side}",  # synthetic; NOT a venue strike_id
                name=names.get(side, side),
                best_prob=float(p["prob"]),
                best_price=float(p.get("american") or 0.0),
                touch_qty=float(p.get("size") or 0.0),
            )
        )
    return (out[0], out[1])


def views_from_bestbook_cache(
    lines: dict[str, Any],
    *,
    starts: dict[str, float],
    now: float,
    leagues: Iterable[str] = ("nba", "nhl", "cfb", "nfl"),
    event_date: str | None = None,
) -> tuple[list[BookView], dict[str, int]]:
    """Build main-rung full-game Game-Line BookViews from px rows in the board cache.

    market_id is set to the BestBook line id so the panel provider can
    look the fair up on the same key the panel service tracks.
    """
    stats = {"lines_in": 0, "kept": 0, "no_px_two_sided": 0, "not_game_line": 0, "no_start": 0}
    league_set = set(leagues)
    candidates: list[BookView] = []
    for line in lines.values():
        if not isinstance(line, dict):
            continue
        stats["lines_in"] += 1
        lid = str(line.get("id") or "")
        event_id = str(line.get("event") or "")
        league = event_id.split(":")[0] if event_id else ""
        if league not in league_set:
            stats["not_game_line"] += 1
            continue
        if event_date and f":{event_date}-" not in event_id:
            stats["not_game_line"] += 1
            continue
        if line.get("type") not in GAME_LINE_TYPES or line.get("period") != "full":
            stats["not_game_line"] += 1
            continue
        if line.get("player"):
            stats["not_game_line"] += 1
            continue
        outcomes = _px_outcomes(line)
        if outcomes is None:
            stats["no_px_two_sided"] += 1
            continue
        sched = starts.get(event_id)
        if sched is None:
            stats["no_start"] += 1
            continue
        candidates.append(
            BookView(
                event_id=event_id,
                event_name=event_id,
                tournament=league.upper(),
                tournament_id=0,
                market_id=lid,
                market_name=str(line.get("type")),
                market_type=str(line.get("type")),
                category="Game Lines",
                line=line.get("line"),
                scheduled_ts=sched,
                mins_to_start=(sched - now) / 60.0,
                outcomes=outcomes,
                spread=outcomes[0].best_prob + outcomes[1].best_prob - 1.0,
                sample_ts=now,
            )
        )
    # main-rung selection groups on (event_id, market_id); here market_id is
    # the full line id, so regroup on (event, market type) first.
    by_type: dict[tuple[str, str], list[BookView]] = {}
    for v in candidates:
        by_type.setdefault((v.event_id, v.market_name), []).append(v)
    kept: list[BookView] = []
    for group in by_type.values():
        if len(group) == 1:
            kept.append(group[0])
        else:
            best = min(group, key=lambda v: (abs((v.outcomes[0].best_prob / (v.outcomes[0].best_prob + v.outcomes[1].best_prob)) - 0.5), str(v.line)))
            kept.append(best)
    stats["kept"] = len(kept)
    return kept, stats


def export_fairs_snapshot(provider: BestBookPanelFairProvider, views: Iterable[BookView]) -> dict[str, float]:
    """FileFairProvider-format snapshot: "<event_id>:<market_id>:<line>" -> prob0.

    NOTE: keys carry BestBook ids (see module docstring); they match
    views built by this adapter, not live ProphetX venue views.
    """
    out: dict[str, float] = {}
    for v in views:
        prob = provider.fair_prob0(v)
        if prob is None:
            continue
        line_str = "None" if v.line is None else str(v.line)
        out[f"{v.event_id}:{v.market_id}:{line_str}"] = prob
    return out
