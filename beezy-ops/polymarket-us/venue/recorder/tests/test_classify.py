"""Classification tests over record shapes measured from the live
catalog on Nov 30, 2026 (trimmed fixtures, real field values)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))))
from classify import (classify, prop_scope, market_league, team_sides,  # noqa: E402
                      game_teams, event_key_of, parse_game_slug)

NBA_ML = {
    "slug": "aec-nba-lal-hou-2026-11-30", "marketType": "moneyline",
    "sportsMarketType": "basketball_team_full_game_winner",
    "gameStartTime": "2026-12-01T00:30:00Z",
    "marketSides": [
        {"team": {"abbreviation": "lal", "displayAbbreviation": "LAL",
                  "league": "nba", "ordering": "away"}},
        {"team": {"abbreviation": "hou", "displayAbbreviation": "HOU",
                  "league": "nba", "ordering": "home"}},
    ],
}

NBA_FUTURES = {
    "slug": "tec-nba-champion-2026-06-15-bos", "marketType": "futures",
    "sportsMarketType": "futures", "gameStartTime": None,
    "marketSides": [{"team": {"abbreviation": "bos", "league": "nba"}}],
}

SOCCER_ML = {
    "slug": "aec-epl-ars-che-2026-12-01", "marketType": "moneyline",
    "sportsMarketType": "soccer_team_full_time_winner",
    "gameStartTime": "2026-12-01T20:00:00Z",
    "marketSides": [
        {"team": {"abbreviation": "ars", "league": "epl", "ordering": "away"}},
        {"team": {"abbreviation": "che", "league": "epl", "ordering": "home"}},
    ],
}

NBA_PROP = {
    "slug": "pp-nba-lal-hou-2026-11-30-lebron-points",
    "marketType": "props", "sportsMarketType": "basketball_player_points",
    "gameStartTime": "2026-12-01T00:30:00Z", "marketSides": [],
}


NBA_TOTAL = {
    "slug": "tsc-nba-lal-hou-2026-11-30-205pt5", "marketType": "totals",
    "sportsMarketType": "basketball_team_full_game_total",
    "gameStartTime": "2026-12-01T00:30:00Z",
    "marketSides": [{"description": "Over"}, {"description": "Under"}],
}

NBA_SPREAD = {
    "slug": "asc-nba-lal-hou-2026-11-30-neg-20pt5",
    "marketType": "spreads",
    "sportsMarketType": "basketball_team_full_game_spread",
    "gameStartTime": "2026-12-01T00:30:00Z",
    "marketSides": [
        {"team": {"abbreviation": "lal", "displayAbbreviation": "LAL",
                  "league": "nba", "ordering": "away"}},
        {"team": {"abbreviation": "hou", "displayAbbreviation": "HOU",
                  "league": "nba", "ordering": "home"}},
    ],
}


def test_nba_moneyline_is_a_game():
    assert classify(NBA_ML) == "game"
    assert market_league(NBA_ML) == "nba"
    away, home = team_sides(NBA_ML)
    assert away["displayAbbreviation"] == "LAL"
    assert home["displayAbbreviation"] == "HOU"
    assert event_key_of(NBA_ML) == "nba:2026-11-30:LAL-HOU"


def test_total_teams_come_from_slug():
    assert classify(NBA_TOTAL) == "game"
    assert game_teams(NBA_TOTAL) == ("LAL", "HOU")
    parsed = parse_game_slug(NBA_TOTAL["slug"])
    assert parsed["strike"] == 205.5
    assert parsed["date"] == "2026-11-30"
    # the whole ladder shares one event key
    assert event_key_of(NBA_TOTAL) == event_key_of(NBA_ML)
    assert event_key_of(NBA_SPREAD) == event_key_of(NBA_ML)


def test_spread_strike_signs():
    assert parse_game_slug(NBA_SPREAD["slug"])["strike"] == -20.5
    assert parse_game_slug(
        "asc-nba-lal-hou-2026-11-30-pos-7pt5")["strike"] == 7.5
    assert parse_game_slug(NBA_ML["slug"])["strike"] is None


def test_nba_futures_kept():
    assert classify(NBA_FUTURES) == "futures"


def test_soccer_out_of_scope():
    assert classify(SOCCER_ML) is None


def test_props_out_of_scope():
    assert classify(NBA_PROP) is None


def test_league_falls_back_to_slug():
    m = dict(NBA_FUTURES)
    m["marketSides"] = [{"description": "Yes"}]   # no team object
    assert market_league(m) == "nba"


def _prop(slug, smt, market_type="props"):
    return {"slug": slug, "marketType": market_type, "sportsMarketType": smt}


def test_prop_scope_nba():
    assert prop_scope(_prop(
        "astatc-nba-por-ind-2026-12-17-reb-doncli-gte2",
        "basketball_player_rebounds",
    )) == "nba"
    for smt in ("basketball_player_points",
                "basketball_player_points_rebounds_assists",
                "basketball_player_double_double"):
        assert prop_scope(_prop(
            "astatc-nba-por-ind-2026-12-17-stat-player-gte1", smt
        )) == "nba"


def test_prop_scope_nhl_and_exclusions():
    assert prop_scope(_prop(
        "astatc-nhl-sea-pit-2026-12-18-goals-thonov-gte3",
        "hockey_player_goals",
    )) == "nhl"
    for smt in ("hockey_player_points", "hockey_player_assists"):
        assert prop_scope(_prop(
            "astatc-nhl-sea-pit-2026-12-18-stat-player-gte1", smt
        )) == "nhl"
    assert prop_scope(_prop(
        "astatc-nhl-sea-pit-2026-12-18-team-total-goals",
        "hockey_team_total_goals",
    )) is None
    assert prop_scope(_prop(
        "astatc-nhl-sea-pit-2026-12-18-sog-player-gte3",
        "hockey_player_shots_on_goal",
    )) is None


def test_prop_scope_nfl_soccer_and_mlb_exclusion():
    assert prop_scope(_prop(
        "astatc-nfl-kc-buf-2026-12-20-passyd-mahpat-gte250",
        "football_player_passing_yards",
    )) == "nfl"
    assert prop_scope(_prop(
        "astatc-mls-la-sea-2026-12-20-goals-player-gte1",
        "soccer_player_goals",
    )) == "soccer"
    assert prop_scope(_prop(
        "astatc-mls-la-sea-2026-12-20-exact-score-2-1",
        "soccer_game_exact_score",
    )) is None
    assert prop_scope(_prop(
        "astatc-mlb-nyy-bos-2026-06-01-hits-judge-gte1",
        "baseball_player_hits",
    )) is None


def test_prop_scope_slug_mismatch_and_game_record_unchanged():
    assert prop_scope(_prop(
        "astatc-nba-lal-bos-2026-12-18-passyd-foo-gte200",
        "football_player_passing_yards",
    )) is None
    assert prop_scope(NBA_ML) is None
    assert classify(NBA_ML) == "game"
    assert classify(NBA_FUTURES) == "futures"
    assert classify(NBA_PROP) is None
