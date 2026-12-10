"""Live (in-play) pricing pass: fetches Kalshi prices for live contest games and writes them as 'kalshi-live'."""
from __future__ import annotations

from datetime import datetime
from typing import Mapping

from contest import halftime, store
from contest.rules import ContestRules


def live_pass(engine, contest_id: int, events: list[dict], kalshi: Mapping[str, list[dict]] | None, now: datetime) -> dict[int, int]:
    """Price every live contest game from `kalshi` and write its quotes with source='kalshi-live'. Returns {game_id: quotes written}."""
    c = store.contest_by_slug_id(engine, contest_id)
    rules: ContestRules = c["rules"]
    out: dict[int, int] = {}
    if not rules.live_enabled or kalshi is None:
        return out
    by_espn = {g["espn_event_id"]: g for g in store.games_of(engine, contest_id)}
    names = lambda team: {halftime.norm(x) for x in (team.get("name"), team.get("full"), team.get("abbr")) if x}
    for ev in events:
        if ev.get("status") != "live":
            continue
        g = by_espn.get(ev["espn_id"])
        if g is None or g["status"] != "scheduled":
            continue
        qs = halftime.game_quotes(names(ev["home"]), names(ev["away"]), kalshi, rules, now, margin_bp=rules.live_margin_bp)
        if qs:
            store.write_quotes(engine, g["id"], qs, now, source="kalshi-live")
            out[g["id"]] = len(qs)
    return out
