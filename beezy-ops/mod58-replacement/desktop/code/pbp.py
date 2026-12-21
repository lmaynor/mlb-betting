"""Play-by-play loading and causal per-play state reconstruction (MOD-58 lane 1)."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

DEFAULT_LOCAL_DIR = Path("/home/hatch/workspace/beezy/nba-pbp-2026-27")
DEFAULT_DATA_DIR = Path(__file__).resolve().parent / "data"

DEV_MAX_DATE = "20261129"
HOLDOUT_MIN_DATE = "20261130"
HOLDOUT_MAX_DATE = "20261212"

# Team fouls counted toward period bonus (offensive & technical fouls excluded).
TEAM_FOUL_PLAY_TYPES = frozenset({
    "Personal Foul",
    "Shooting Foul",
    "Loose Ball Foul",
    "Away from Play Foul",
    "Personal Take Foul",
    "Transition Take Foul",
    "Clear Path Foul",
    "Flagrant Foul Type 1",
    "Flagrant Foul Type 2",
})

NON_SHOOTING_DEF_FOULS = frozenset({
    "Personal Foul",
    "Loose Ball Foul",
    "Away from Play Foul",
    "Personal Take Foul",
    "Transition Take Foul",
})

TIMEOUT_PLAY_TYPES = frozenset({
    "Full Timeout",
    "Short Timeout",
})

_FT_KN_RE = re.compile(r"(\d+)\s+of\s+(\d+)")


def parse_clock_seconds(play: dict[str, Any]) -> float:
    """Parse clock string with 0.1s resolution where available."""
    clock = play.get("clock")
    if isinstance(clock, str) and clock:
        try:
            if ":" in clock:
                m, s = clock.split(":", 1)
                return float(m) * 60.0 + float(s)
            return float(clock)
        except ValueError:
            pass
    val = play.get("clock_seconds_remaining")
    return float(val) if val is not None else 0.0


def period_duration_seconds(period: int) -> float:
    return 720.0 if period <= 4 else 300.0


def total_seconds_remaining(period: int, clock_sec: float) -> float:
    """Total regulation seconds remaining (0 during OT except current OT period)."""
    if period <= 4:
        return (4 - period) * 720.0 + clock_sec
    return clock_sec


def _opp_side(side: str) -> str:
    if side == "HOME":
        return "AWAY"
    if side == "AWAY":
        return "HOME"
    return "NONE"


def _norm_side(team_side: str | None) -> str:
    if not team_side:
        return "NONE"
    s = team_side.upper()
    return s if s in ("HOME", "AWAY") else "NONE"


def _is_turnover(play_type: str) -> bool:
    return ("Turnover" in play_type) or (play_type == "Traveling")


def _parse_ft(play_type: str) -> tuple[bool, int, int, bool]:
    """Return (is_ft, k, n, retains_possession)."""
    if not play_type.startswith("Free Throw"):
        return False, 0, 0, False
    if "Technical" in play_type:
        return True, 1, 1, True
    retains = ("Flagrant" in play_type) or ("Clear Path" in play_type)
    m = _FT_KN_RE.search(play_type)
    if m:
        return True, int(m.group(1)), int(m.group(2)), retains
    return True, 1, 1, retains


def _first_offensive_team_in_period(plays: list[dict[str, Any]], period: int) -> str:
    """Determine period-start possession from the period's first offensive event."""
    for p in plays:
        if p.get("period") != period:
            continue
        pt = p.get("play_type") or ""
        side = _norm_side(p.get("team_side"))
        if side == "NONE":
            continue
        is_ft, _, _, _ = _parse_ft(pt)
        if p.get("shooting_play") and not is_ft:
            return side
        if _is_turnover(pt) or pt in ("Offensive Foul", "Offensive Charge"):
            return side
        if pt in ("Shooting Foul", "Personal Take Foul", "Clear Path Foul", "Transition Take Foul"):
            return _opp_side(side)
        if is_ft and "Technical" not in pt:
            return side
    return "NONE"


def pre_tip_state(game: dict[str, Any]) -> dict[str, Any]:
    """Return the strictly pre-tip state vector for a game."""
    return {
        "game_id": game["game_id"],
        "date": game["date"],
        "sequence": 0,
        "play_id": f"{game['game_id']}_pretip",
        "wallclock": game.get("start_utc"),
        "period": 1,
        "clock_seconds_remaining": 720.0,
        "home_score": 0,
        "away_score": 0,
        "poss_team": "NONE",
        "poss_before": "NONE",
        "shot_clock": 24.0,
        "ft_pending": None,
        "team_fouls_home": 0,
        "team_fouls_away": 0,
        "timeouts_home": 7,
        "timeouts_away": 7,
        "review_active": False,
        "play_type": "PreTip",
        "team_side": None,
        "shooting_play": False,
        "scoring_play": False,
        "score_value": 0,
        "points_attempted": 0,
    }


def reconstruct_game_states(
    game: dict[str, Any],
    plays: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Reconstruct per-play state in sequence order and emit possession validation counts."""
    ordered = sorted(plays, key=lambda r: (r.get("sequence") or 0, r.get("play_id") or ""))

    max_period_seen = 0
    cur_period = 1
    cur_clock = 720.0
    game_ended = False
    home_score = 0
    away_score = 0
    poss_team = "NONE"
    shot_clock = 24.0
    ft_pending: dict[str, Any] | None = None
    pre_tech_poss = "NONE"
    team_fouls_home = 0
    team_fouls_away = 0
    timeouts_home = 7
    timeouts_away = 7

    fg_shooting_total = 0
    fg_shooting_matched = 0

    states: list[dict[str, Any]] = []

    for p in ordered:
        pt = p.get("play_type") or ""
        pt_l = pt.lower()
        p_period = int(p.get("period") or cur_period)
        p_clock = parse_clock_seconds(p)
        side = _norm_side(p.get("team_side"))

        # Guard against out-of-order late insertions (e.g. delayed substitutions or plays logged after End Game).
        is_out_of_order = (
            game_ended
            or p_period < max_period_seen
            or (p_period == max_period_seen and p_clock > cur_clock + 1.0)
        )
        if is_out_of_order:
            states.append({
                "game_id": game["game_id"],
                "date": game["date"],
                "sequence": p.get("sequence"),
                "play_id": p.get("play_id"),
                "wallclock": p.get("wallclock"),
                "period": cur_period,
                "clock_seconds_remaining": cur_clock,
                "home_score": home_score,
                "away_score": away_score,
                "poss_team": poss_team,
                "poss_before": poss_team,
                "shot_clock": shot_clock,
                "ft_pending": dict(ft_pending) if ft_pending else None,
                "team_fouls_home": team_fouls_home,
                "team_fouls_away": team_fouls_away,
                "timeouts_home": timeouts_home,
                "timeouts_away": timeouts_away,
                "review_active": ("challenge" in pt_l) or ("review" in pt_l),
                "play_type": pt,
                "team_side": p.get("team_side"),
                "shooting_play": bool(p.get("shooting_play")),
                "scoring_play": bool(p.get("scoring_play")),
                "score_value": int(p.get("score_value") or 0),
                "points_attempted": int(p.get("points_attempted") or 0),
            })
            continue

        if pt == "End Game":
            game_ended = True

        # Period transition (monotonic)
        if p_period > max_period_seen:
            max_period_seen = p_period
            cur_period = p_period
            cur_clock = period_duration_seconds(cur_period)
            team_fouls_home = 0
            team_fouls_away = 0
            shot_clock = 24.0
            ft_pending = None
            first_off = _first_offensive_team_in_period(ordered, cur_period)
            if first_off != "NONE":
                poss_team = first_off

        elapsed = max(0.0, cur_clock - p_clock) if p_clock <= cur_clock else 0.0
        cur_clock = p_clock if p_clock <= cur_clock else cur_clock

        # Scores are given on each play row
        if p.get("home_score") is not None:
            home_score = int(p["home_score"])
        if p.get("away_score") is not None:
            away_score = int(p["away_score"])

        poss_before = poss_team

        is_ft, ft_k, ft_n, ft_retains = _parse_ft(pt)
        is_shooting = bool(p.get("shooting_play"))
        is_scoring = bool(p.get("scoring_play"))

        # Validation check on non-FT FG attempts
        if is_shooting and not is_ft and side != "NONE":
            fg_shooting_total += 1
            if poss_before == side:
                fg_shooting_matched += 1

        # Team fouls (excluding offensive & technical fouls)
        if pt in TEAM_FOUL_PLAY_TYPES:
            if side == "HOME":
                team_fouls_home += 1
            elif side == "AWAY":
                team_fouls_away += 1

        # Remember possession before a Technical Foul so Technical FT restores it
        if "Technical" in pt and not is_ft:
            pre_tech_poss = poss_team

        # Timeouts
        if pt in TIMEOUT_PLAY_TYPES:
            if side == "HOME":
                timeouts_home = max(0, timeouts_home - 1)
            elif side == "AWAY":
                timeouts_away = max(0, timeouts_away - 1)

        # Possession transition rules
        if is_ft:
            if "Technical" in pt:
                ft_pending = None
                if pre_tech_poss != "NONE":
                    poss_team = pre_tech_poss
            else:
                if ft_k < ft_n:
                    ft_pending = {
                        "remaining": ft_n - ft_k,
                        "shooting_team": side,
                        "retains_possession": ft_retains,
                    }
                    if side != "NONE":
                        poss_team = side
                else:
                    ft_pending = None
                    if ft_retains:
                        if side != "NONE":
                            poss_team = side
                    elif is_scoring and side != "NONE":
                        poss_team = _opp_side(side)
                    elif side != "NONE":
                        # Missed final FT: shooter's side until rebound play sets it
                        poss_team = side
        elif is_shooting and is_scoring and side != "NONE":
            # Made field goal -> other team
            poss_team = _opp_side(side)
            ft_pending = None
        elif pt == "Defensive Rebound" and side != "NONE":
            poss_team = side
            ft_pending = None
        elif pt == "Offensive Rebound" and side != "NONE":
            poss_team = side
        elif _is_turnover(pt) and side != "NONE":
            poss_team = _opp_side(side)
            ft_pending = None
        elif pt == "Jumpball" and cur_period > 4 and side != "NONE":
            # OT tip-off: if first offensive team wasn't already set or mid-period held ball
            pass

        # Shot clock rules (deterministic)
        sc = max(0.0, shot_clock - elapsed)
        if poss_team != poss_before:
            shot_clock = 24.0
        elif pt == "Offensive Rebound":
            shot_clock = 14.0
        elif pt in NON_SHOOTING_DEF_FOULS and side != "NONE" and side != poss_before:
            shot_clock = 14.0 if sc < 14.0 else sc
        else:
            shot_clock = sc

        review_active = ("challenge" in pt_l) or ("review" in pt_l)

        states.append({
            "game_id": game["game_id"],
            "date": game["date"],
            "sequence": p.get("sequence"),
            "play_id": p.get("play_id"),
            "wallclock": p.get("wallclock"),
            "period": cur_period,
            "clock_seconds_remaining": cur_clock,
            "home_score": home_score,
            "away_score": away_score,
            "poss_team": poss_team,
            "poss_before": poss_before,
            "shot_clock": shot_clock,
            "ft_pending": dict(ft_pending) if ft_pending else None,
            "team_fouls_home": team_fouls_home,
            "team_fouls_away": team_fouls_away,
            "timeouts_home": timeouts_home,
            "timeouts_away": timeouts_away,
            "review_active": review_active,
            "play_type": pt,
            "team_side": p.get("team_side"),
            "shooting_play": is_shooting,
            "scoring_play": is_scoring,
            "score_value": int(p.get("score_value") or 0),
            "points_attempted": int(p.get("points_attempted") or 0),
        })

    return states, {
        "fg_shooting_total": fg_shooting_total,
        "fg_shooting_matched": fg_shooting_matched,
    }


def _read_jsonl(path: Path) -> list[dict[str, Any]]:
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def load_pbp(
    split: str = "all",
    local_dir: Path = DEFAULT_LOCAL_DIR,
    data_dir: Path = DEFAULT_DATA_DIR,
) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """Load games and plays grouped by game_id for 'dev', 'holdout', or 'all'.

    Dev: local games with date <= 20261129 (296 games).
    Holdout: local games with date in [20261130, 20261201] PLUS gs_games/gs_plays
             (Dec 1..12), deduplicating Dec 1 by game_id preferring local (68 games).
    """
    local_games = _read_jsonl(local_dir / "games.jsonl")
    local_plays_raw = _read_jsonl(local_dir / "plays.jsonl")

    games_by_id: dict[str, dict[str, Any]] = {}
    plays_by_id: dict[str, list[dict[str, Any]]] = defaultdict(list)

    if split in ("dev", "all"):
        for g in local_games:
            if g["date"] <= DEV_MAX_DATE:
                games_by_id[g["game_id"]] = g
        for p in local_plays_raw:
            if p["game_id"] in games_by_id and p["date"] <= DEV_MAX_DATE:
                plays_by_id[p["game_id"]].append(p)

    if split in ("holdout", "all"):
        local_holdout_ids = set()
        for g in local_games:
            if HOLDOUT_MIN_DATE <= g["date"] <= HOLDOUT_MAX_DATE:
                games_by_id[g["game_id"]] = g
                local_holdout_ids.add(g["game_id"])
        for p in local_plays_raw:
            if p["game_id"] in local_holdout_ids:
                plays_by_id[p["game_id"]].append(p)

        gs_games_path = data_dir / "gs_games.jsonl"
        gs_plays_path = data_dir / "gs_plays.jsonl"
        if gs_games_path.exists() and gs_plays_path.exists():
            gs_games = _read_jsonl(gs_games_path)
            gs_added_ids = set()
            for g in gs_games:
                gid = g["game_id"]
                if HOLDOUT_MIN_DATE <= g["date"] <= HOLDOUT_MAX_DATE and gid not in games_by_id:
                    games_by_id[gid] = g
                    gs_added_ids.add(gid)
            if gs_added_ids:
                for p in _read_jsonl(gs_plays_path):
                    if p["game_id"] in gs_added_ids:
                        plays_by_id[p["game_id"]].append(p)

    games = sorted(games_by_id.values(), key=lambda g: (g["date"], g["game_id"]))
    for gid in plays_by_id:
        plays_by_id[gid].sort(key=lambda r: (r.get("sequence") or 0, r.get("play_id") or ""))
    return games, dict(plays_by_id)


def validate_possession_tracker(
    games: list[dict[str, Any]],
    plays_by_id: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    """Run state reconstruction across games and report shooter==possession match rate."""
    tot = 0
    matched = 0
    for g in games:
        _, stats = reconstruct_game_states(g, plays_by_id.get(g["game_id"], []))
        tot += stats["fg_shooting_total"]
        matched += stats["fg_shooting_matched"]
    rate = matched / tot if tot > 0 else 0.0
    return {
        "n_games": len(games),
        "fg_shooting_total": tot,
        "fg_shooting_matched": matched,
        "match_rate": rate,
    }


if __name__ == "__main__":
    dev_g, dev_p = load_pbp("dev")
    hold_g, hold_p = load_pbp("holdout")
    print("Dev validation:", validate_possession_tracker(dev_g, dev_p))
    print("Holdout count:", len(hold_g))
