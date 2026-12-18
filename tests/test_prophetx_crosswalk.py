"""Tests for the ProphetX <-> BestBook crosswalk matching rules.

Matching is governed: full canonical team names + start tolerance for
events, exact strike checks against banked line ids for markets. Misses
carry reasons and are never string-guessed.
"""

from __future__ import annotations

from mlb.execution.prophetx.crosswalk import (
    CanonicalEvent,
    load_canonical_events,
    match_market_line,
    match_px_event,
    normalize_name,
    parse_bb_line_id,
    split_event_name,
)

START = 1797552600.0  # 2026-12-18T00:10:00Z


def _canon(**kw) -> CanonicalEvent:
    base = dict(
        code="DALPHI", bb_event_id="nba:2026-12-17-DAL-PHI", league="nba",
        date="2026-12-17", start_ts=START, away_name="Dallas Mavericks",
        home_name="Philadelphia 76ers", away_id="DAL", home_id="PHI",
    )
    base.update(kw)
    return CanonicalEvent(**base)


def test_normalize_and_split():
    assert normalize_name("  Dallas   Mavericks! ") == "dallas mavericks"
    assert split_event_name("Dallas Mavericks at Philadelphia 76ers") == (
        "Dallas Mavericks", "Philadelphia 76ers")
    assert split_event_name("No delimiter here") is None


def test_event_match_happy_path_and_tolerance():
    pool = [_canon()]
    m = match_px_event("Dallas Mavericks at Philadelphia 76ers", START + 600, pool)
    assert m.status == "matched" and m.canonical.code == "DALPHI"
    m = match_px_event("Dallas Mavericks at Philadelphia 76ers", START + 4 * 3600, pool)
    assert m.status == "missed" and m.reason == "start_mismatch"


def test_event_match_misses():
    pool = [_canon()]
    m = match_px_event("Boston Celtics at Philadelphia 76ers", START, pool)
    assert m.status == "missed" and m.reason == "no_canonical_entry"
    m = match_px_event("Dallas Mavericks at Philadelphia 76ers", None, pool)
    assert m.status == "missed" and m.reason == "px_start_unknown"
    m = match_px_event("gibberish", START, pool)
    assert m.status == "missed" and m.reason == "unparseable_name"
    dup = _canon(code="DALPH2", bb_event_id="nba:2026-12-17-DAL-PHI-2")
    m = match_px_event("Dallas Mavericks at Philadelphia 76ers", START, [_canon(), dup])
    assert m.status == "missed" and m.reason == "ambiguous"


def test_load_canonical_events(tmp_path):
    import json

    p = tmp_path / "bestbook_mapping_2026-12-17.json"
    p.write_text(json.dumps({"by_our_code": {"DALPHI": {
        "league": "nba", "date": "2026-12-17", "start": "2026-12-18T00:10:00Z",
        "bb_event_id": "nba:2026-12-17-DAL-PHI", "our_code": "DALPHI",
        "away": {"id": "DAL", "name": "Dallas Mavericks"},
        "home": {"id": "PHI", "name": "Philadelphia 76ers"},
    }}}))
    events = load_canonical_events([p])
    assert len(events) == 1
    assert events[0].start_ts == START
    assert events[0].away_id == "DAL"


def test_parse_and_match_market_lines():
    ev = "nba:2026-12-17-DAL-PHI"
    ids = {
        f"{ev}/moneyline/full/-/-",
        f"{ev}/total/full/-/224.5",
        f"{ev}/total/full/-/225.5",
        f"{ev}/spread/full/DAL/3.5",
        f"{ev}/spread/full/PHI/-3.5",
        f"{ev}/moneyline/1h/-/-",
    }
    assert parse_bb_line_id(f"{ev}/spread/full/PHI/-3.5")["strike_val"] == -3.5
    hits, reason = match_market_line("moneyline", None, ids)
    assert hits == [f"{ev}/moneyline/full/-/-"] and reason == ""
    hits, _ = match_market_line("total", 224.5, ids)
    assert hits == [f"{ev}/total/full/-/224.5"]
    hits, reason = match_market_line("total", 226.5, ids)
    assert hits == [] and reason == "no_bb_total_at_strike"
    hits, _ = match_market_line("spread", -3.5, ids)
    assert sorted(hits) == [f"{ev}/spread/full/DAL/3.5", f"{ev}/spread/full/PHI/-3.5"]
    hits, reason = match_market_line("spread", 4.5, ids)
    assert hits == [] and reason == "no_bb_spread_at_strike"
    hits, reason = match_market_line("total", None, ids)
    assert hits == [] and reason == "px_line_missing"
