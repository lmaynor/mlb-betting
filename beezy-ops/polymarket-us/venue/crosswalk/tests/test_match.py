import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from match import match_events, norm_team  # noqa: E402


def k(league, date, away, home, ticker="KX"):
    return {"league": league, "date": date, "away": away,
            "home": home, "event_ticker": ticker}


def p(league, date, away, home, slug="aec"):
    return {"league": league, "date": date, "away": away,
            "home": home, "moneyline": slug}


def test_exact_match():
    m, uk, up, amb = match_events(
        [k("nba", "2026-11-30", "LAL", "HOU")],
        [p("nba", "2026-11-30", "LAL", "HOU")])
    assert len(m) == 1 and m[0]["order_agrees"] is True
    assert not uk and not up and not amb


def test_alias_match_both_directions():
    # Kalshi GSW/NOP vs PMUS GS/NO — same game, must match
    m, uk, up, _ = match_events(
        [k("nba", "2026-12-01", "GSW", "NOP")],
        [p("nba", "2026-12-01", "GS", "NO")])
    assert len(m) == 1 and not uk and not up
    assert norm_team("nba", "GSW") == "GS"


def test_date_disagreement_never_matches():
    m, uk, up, _ = match_events(
        [k("nba", "2026-11-30", "LAL", "HOU")],
        [p("nba", "2026-12-01", "LAL", "HOU")])
    assert not m and len(uk) == 1 and len(up) == 1
    # different dates are not even near misses
    assert uk[0]["near_miss"] == []


def test_one_team_off_is_a_near_miss_not_a_match():
    m, uk, up, _ = match_events(
        [k("nba", "2026-11-30", "LAL", "HOU")],
        [p("nba", "2026-11-30", "LAL", "DEN")])
    assert not m
    assert len(uk[0]["near_miss"]) == 1
    assert len(up[0]["near_miss"]) == 1


def test_home_away_flip_matches_but_is_flagged():
    m, *_ = match_events(
        [k("nba", "2026-11-30", "LAL", "HOU")],
        [p("nba", "2026-11-30", "HOU", "LAL")])
    assert len(m) == 1 and m[0]["order_agrees"] is False


def test_ambiguity_blocks_the_match():
    m, uk, up, amb = match_events(
        [k("nba", "2026-11-30", "LAL", "HOU", "K1"),
         k("nba", "2026-11-30", "LAL", "HOU", "K2")],
        [p("nba", "2026-11-30", "LAL", "HOU")])
    assert not m and len(amb) == 1
    assert not uk and not up  # ambiguous events are listed once,
    # in the ambiguous bucket, not double-counted as unmatched


def test_unknown_alias_stays_unmatched():
    # CBB has no alias table: near-identical codes must NOT match
    m, uk, up, _ = match_events(
        [k("cbb", "2026-11-30", "MOST", "EVAN")],
        [p("cbb", "2026-11-30", "MOSU", "EVAN")])
    assert not m and len(uk) == 1 and len(up) == 1
