"""Causal team priors, training-window league parameters, and dev BettingPros market loader."""

from __future__ import annotations

import math
from collections import defaultdict
from datetime import date
from pathlib import Path
from typing import Any

import numpy as np
from scipy.optimize import brentq

import pbp

BP_CACHE_PATH = Path("/home/hatch/workspace/beezy/modeling-build1-cache/bp_nba_games_moneyline.parquet")

BP_TO_PBP_ABBR = {
    "GSW": "GS",
    "NOR": "NO",
    "NYK": "NY",
    "PHO": "PHX",
    "SAS": "SA",
    "UTH": "UTAH",
    "WAS": "WSH",
}

DEFAULT_LEAGUE_PARAMS = {
    "league_ppp": 1.13,
    "league_pace": 200.0,
    "league_ft_pct": 0.78,
    "league_oreb_rate": 0.26,
    "league_tov_rate": 0.14,
    "league_ft_rate": 0.24,
    "league_three_pa_rate": 0.40,
    "base_dist": [0.55, 0.043, 0.283, 0.120, 0.004],
    "four_plus_mean": 4.02,
    "base_mean": 0.986,
    "duration_mu": 2.35,
    "duration_sigma": 0.58,
    "hca_ppp": 0.025,
    "b2b_ppp": -0.015,
    "oreb_missed_fg_share": 0.85,
}


def _parse_ymd(d: str) -> date:
    s = d.replace("-", "")[:8]
    return date(int(s[:4]), int(s[4:6]), int(s[6:8]))


def american_to_implied(odds: float) -> float:
    if odds < 0:
        return (-odds) / (-odds + 100.0)
    return 100.0 / (odds + 100.0)


def power_devig(q_home: float, q_away: float) -> float:
    """Power de-vig two-sided implied probabilities: q_h^k + q_a^k = 1."""
    qh = min(max(float(q_home), 1e-6), 1.0 - 1e-6)
    qa = min(max(float(q_away), 1e-6), 1.0 - 1e-6)
    total = qh + qa
    if abs(total - 1.0) < 1e-9:
        return qh
    if total < 1.0:
        # Negative vig / arb: normalize proportionally
        return qh / total
    f = lambda x: (qh ** x) + (qa ** x) - 1.0
    lo, hi = 0.5, 20.0
    # Stale/mismatched two-sided rows can push the root beyond k=20; widen adaptively.
    while f(hi) > 0.0 and hi < 512.0:
        hi *= 2.0
    if f(lo) < 0.0 or f(hi) > 0.0:
        # No power root in range: fall back to proportional normalization.
        return qh / total
    k = brentq(f, lo, hi, xtol=1e-10)
    return float(qh ** k)


def extract_game_observations(
    game: dict[str, Any],
    states: list[dict[str, Any]],
) -> dict[str, Any]:
    """Extract per-team stats and chance-level outcome/duration observations from one game."""
    stats = {
        "HOME": {"poss": 0, "fga": 0, "fg3a": 0, "fta": 0, "ftm": 0, "tov": 0, "oreb": 0, "dreb": 0},
        "AWAY": {"poss": 0, "fga": 0, "fg3a": 0, "fta": 0, "ftm": 0, "tov": 0, "oreb": 0, "dreb": 0},
    }
    chances: list[tuple[str, int, float]] = []

    cur_period = None
    cur_poss_team = None
    ch_start_clk = None
    ch_score = 0
    prev_ft_pending = False
    max_period = 4

    for s in states:
        max_period = max(max_period, int(s["period"]))
        pt = s["play_type"]
        if pt in ("End Period", "End Game", "Substitution", "Full Timeout", "Short Timeout", "Official Timeout"):
            continue
        pb = s["poss_before"]
        if pb not in ("HOME", "AWAY"):
            continue

        side = s["team_side"].upper() if s["team_side"] else "NONE"
        is_ft = pt.startswith("Free Throw")

        if cur_period is None or s["period"] != cur_period:
            # Close out any dangling chance at end of prior period (0 pts, elapsed to 0)
            if cur_period is not None and cur_poss_team in ("HOME", "AWAY") and ch_start_clk is not None and ch_start_clk > 0:
                chances.append((cur_poss_team, ch_score, max(1.0, ch_start_clk)))
            cur_period = s["period"]
            cur_poss_team = pb
            stats[pb]["poss"] += 1
            ch_start_clk = s["clock_seconds_remaining"]
            ch_score = 0
            prev_ft_pending = False

        if side in ("HOME", "AWAY"):
            if s["shooting_play"] and not is_ft:
                stats[side]["fga"] += 1
                if s["points_attempted"] == 3:
                    stats[side]["fg3a"] += 1
            elif is_ft:
                stats[side]["fta"] += 1
                if s["scoring_play"]:
                    stats[side]["ftm"] += 1
            if ("Turnover" in pt) or (pt == "Traveling"):
                stats[side]["tov"] += 1
            if pt == "Offensive Rebound" and not prev_ft_pending:
                stats[side]["oreb"] += 1
            elif pt == "Defensive Rebound":
                stats[side]["dreb"] += 1

        sv = int(s["score_value"]) if s["scoring_play"] else 0
        ch_score += sv

        is_fg_oreb = (pt == "Offensive Rebound") and not prev_ft_pending
        if s["poss_team"] != pb:
            dur = max(1.0, float(ch_start_clk) - float(s["clock_seconds_remaining"]))
            chances.append((pb, ch_score, dur))
            if s["poss_team"] in ("HOME", "AWAY"):
                stats[s["poss_team"]]["poss"] += 1
            cur_poss_team = s["poss_team"]
            ch_start_clk = s["clock_seconds_remaining"]
            ch_score = 0
        elif is_fg_oreb:
            dur = max(1.0, float(ch_start_clk) - float(s["clock_seconds_remaining"]))
            chances.append((pb, ch_score, dur))
            ch_start_clk = s["clock_seconds_remaining"]
            ch_score = 0

        prev_ft_pending = (s["ft_pending"] is not None)

    # Close final chance of game if open with clock elapsed
    if cur_poss_team in ("HOME", "AWAY") and ch_start_clk is not None and ch_start_clk > 0.5:
        chances.append((cur_poss_team, ch_score, max(1.0, float(ch_start_clk))))

    game_minutes = 48.0 + 5.0 * max(0, max_period - 4)
    return {
        "game_id": game["game_id"],
        "date": game["date"],
        "home_abbr": game["home_abbr"],
        "away_abbr": game["away_abbr"],
        "home_score": int(game["home_score"]),
        "away_score": int(game["away_score"]),
        "game_minutes": game_minutes,
        "home": stats["HOME"],
        "away": stats["AWAY"],
        "chances": chances,
    }


def compute_league_params(
    game_obs_list: list[dict[str, Any]],
    cutoff_date: str,
    inclusive: bool = False,
) -> dict[str, Any]:
    """Compute league base outcome distribution, duration lognormal params, HCA, and B2B from training games."""
    train = [
        g for g in game_obs_list
        if (g["date"] <= cutoff_date if inclusive else g["date"] < cutoff_date)
    ]
    if len(train) < 5:
        return dict(DEFAULT_LEAGUE_PARAMS)

    tot_pts = 0
    tot_poss = 0
    tot_mins = 0.0
    tot_fta = tot_ftm = tot_fga = tot_fg3a = tot_tov = tot_oreb = tot_dreb = 0
    home_pts = home_poss = away_pts = away_poss = 0

    # Track schedule causally within train window for B2B estimate
    last_date: dict[str, str] = {}
    b2b_diffs: list[float] = []

    counts = np.zeros(5, dtype=np.float64)
    four_plus_pts: list[int] = []
    durs: list[float] = []

    for g in sorted(train, key=lambda x: (x["date"], x["game_id"])):
        h, a = g["home"], g["away"]
        hp, ap = max(1, h["poss"]), max(1, a["poss"])
        tot_pts += g["home_score"] + g["away_score"]
        tot_poss += hp + ap
        tot_mins += g["game_minutes"]
        home_pts += g["home_score"]
        home_poss += hp
        away_pts += g["away_score"]
        away_poss += ap

        for side_s in (h, a):
            tot_fta += side_s["fta"]
            tot_ftm += side_s["ftm"]
            tot_fga += side_s["fga"]
            tot_fg3a += side_s["fg3a"]
            tot_tov += side_s["tov"]
            tot_oreb += side_s["oreb"]
            tot_dreb += side_s["dreb"]

        # B2B check (difference in PPP between B2B team and rested opponent)
        cur_d = _parse_ymd(g["date"])
        h_b2b = g["home_abbr"] in last_date and (cur_d - _parse_ymd(last_date[g["home_abbr"]])).days == 1
        a_b2b = g["away_abbr"] in last_date and (cur_d - _parse_ymd(last_date[g["away_abbr"]])).days == 1
        if h_b2b != a_b2b:
            h_ppp = g["home_score"] / hp
            a_ppp = g["away_score"] / ap
            if h_b2b:
                b2b_diffs.append(h_ppp - a_ppp)
            else:
                b2b_diffs.append(a_ppp - h_ppp)
        last_date[g["home_abbr"]] = g["date"]
        last_date[g["away_abbr"]] = g["date"]

        for _, pts, dur in g["chances"]:
            idx = 4 if pts >= 4 else pts
            counts[idx] += 1.0
            if pts >= 4:
                four_plus_pts.append(pts)
            if 0.5 <= dur <= 40.0:
                durs.append(max(dur, 1.0))

    base_dist = (counts / counts.sum()).tolist()
    four_plus_mean = float(np.mean(four_plus_pts)) if four_plus_pts else 4.02
    vals = np.array([0.0, 1.0, 2.0, 3.0, four_plus_mean])
    base_mean = float(np.dot(np.array(base_dist), vals))

    d_arr = np.array(durs, dtype=np.float64)
    # Match empirical total game-seconds per chance (accounting for [1, 24] shot-clock cap)
    n_chances_total = max(1.0, float(counts.sum()))
    target_chance_dur = (tot_mins * 60.0) / n_chances_total
    d_var = float(np.var(d_arr))
    d_emp_mean = float(np.mean(d_arr))
    sigma2 = math.log(1.0 + d_var / (d_emp_mean * d_emp_mean))
    duration_sigma = float(math.sqrt(sigma2))
    # Solve for duration_mu such that mixture of 24s normal chances and 14s OREB chances
    # matches target_chance_dur under shot-clock clipping.
    oreb_frac = float(base_dist[0]) * (tot_oreb / max(1, tot_oreb + tot_dreb)) * 0.85
    z_grid = np.linspace(-4.0, 4.0, 401)
    w_grid = np.exp(-0.5 * z_grid * z_grid)
    w_grid /= w_grid.sum()
    mu_init = math.log(target_chance_dur) - 0.5 * sigma2
    duration_mu = float(brentq(
        lambda m: float(
            (1.0 - oreb_frac) * np.dot(w_grid, np.clip(np.exp(m + duration_sigma * z_grid), 1.0, 24.0))
            + oreb_frac * np.dot(w_grid, np.clip(np.exp(m + duration_sigma * z_grid), 1.0, 14.0))
        ) - target_chance_dur,
        mu_init - 1.0,
        mu_init + 2.0,
        xtol=1e-6,
    ))

    league_ppp = tot_pts / max(1, tot_poss)
    league_pace = 48.0 * tot_poss / max(1.0, tot_mins)

    # Shrunk HCA (prior = 0.025 PPP, k = 100 games)
    raw_hca = (home_pts / max(1, home_poss)) - (away_pts / max(1, away_poss))
    n_g = len(train)
    hca_ppp = (n_g * raw_hca + 100.0 * 0.025) / (n_g + 100.0)

    # Shrunk B2B penalty (prior = -0.015 PPP, k = 80 games)
    raw_b2b = float(np.mean(b2b_diffs)) if b2b_diffs else -0.015
    n_b2b = len(b2b_diffs)
    b2b_ppp = (n_b2b * raw_b2b + 80.0 * (-0.015)) / (n_b2b + 80.0)

    return {
        "league_ppp": float(league_ppp),
        "league_pace": float(league_pace),
        "league_ft_pct": float(tot_ftm / max(1, tot_fta)),
        "league_oreb_rate": float(tot_oreb / max(1, tot_oreb + tot_dreb)),
        "league_tov_rate": float(tot_tov / max(1, tot_poss)),
        "league_ft_rate": float(tot_fta / max(1, tot_fga)),
        "league_three_pa_rate": float(tot_fg3a / max(1, tot_fga)),
        "base_dist": base_dist,
        "four_plus_mean": four_plus_mean,
        "base_mean": base_mean,
        "duration_mu": duration_mu,
        "duration_sigma": duration_sigma,
        "hca_ppp": float(hca_ppp),
        "b2b_ppp": float(b2b_ppp),
        "oreb_missed_fg_share": 0.85,
    }


def _blend_and_shrink(
    hist: list[dict[str, float]],
    num_key: str,
    den_key: str,
    league_mean: float,
    k: float = 250.0,
) -> float:
    if not hist:
        return float(league_mean)
    exp_num = sum(r[num_key] for r in hist)
    exp_den = sum(r[den_key] for r in hist)
    if exp_den <= 0:
        return float(league_mean)
    exp_rate = exp_num / exp_den

    r10 = hist[-10:]
    r10_num = sum(r[num_key] for r in r10)
    r10_den = sum(r[den_key] for r in r10)
    r10_rate = (r10_num / r10_den) if r10_den > 0 else exp_rate

    blended = 0.6 * r10_rate + 0.4 * exp_rate if len(hist) > 10 else exp_rate
    return float((exp_den * blended + k * league_mean) / (exp_den + k))


def compute_team_priors_for_game(
    target_game: dict[str, Any],
    all_game_obs: list[dict[str, Any]],
    league_params: dict[str, Any] | None = None,
    shrink_k: float = 250.0,
) -> dict[str, Any]:
    """Build strictly causal pre-tip priors for both teams in target_game (date < target_game.date ONLY)."""
    g_date = target_game["date"]
    prior_obs = sorted(
        [g for g in all_game_obs if g["date"] < g_date],
        key=lambda x: (x["date"], x["game_id"]),
    )
    if league_params is None:
        league_params = compute_league_params(prior_obs, g_date, inclusive=False)

    team_hist: dict[str, list[dict[str, float]]] = defaultdict(list)
    team_dates: dict[str, list[str]] = defaultdict(list)

    for g in prior_obs:
        h, a = g["home"], g["away"]
        hp, ap = max(1.0, float(h["poss"])), max(1.0, float(a["poss"]))
        gm = float(g["game_minutes"])
        pace_game = 48.0 * (hp + ap) / gm

        team_hist[g["home_abbr"]].append({
            "pts": float(g["home_score"]),
            "pts_allowed": float(g["away_score"]),
            "poss": hp,
            "opp_poss": ap,
            "pace_num": pace_game * hp,
            "fta": float(h["fta"]),
            "ftm": float(h["ftm"]),
            "fga": float(h["fga"]),
            "fg3a": float(h["fg3a"]),
            "tov": float(h["tov"]),
            "oreb": float(h["oreb"]),
            "reb_chances": float(h["oreb"] + a["dreb"]),
        })
        team_dates[g["home_abbr"]].append(g["date"])

        team_hist[g["away_abbr"]].append({
            "pts": float(g["away_score"]),
            "pts_allowed": float(g["home_score"]),
            "poss": ap,
            "opp_poss": hp,
            "pace_num": pace_game * ap,
            "fta": float(a["fta"]),
            "ftm": float(a["ftm"]),
            "fga": float(a["fga"]),
            "fg3a": float(a["fg3a"]),
            "tov": float(a["tov"]),
            "oreb": float(a["oreb"]),
            "reb_chances": float(a["oreb"] + h["dreb"]),
        })
        team_dates[g["away_abbr"]].append(g["date"])

    cur_d = _parse_ymd(g_date)

    def _for_team(abbr: str) -> dict[str, Any]:
        hist = team_hist.get(abbr, [])
        dates = team_dates.get(abbr, [])
        if dates:
            rest_days = max(0, (cur_d - _parse_ymd(dates[-1])).days - 1)
            b2b = (rest_days == 0)
        else:
            rest_days = 3
            b2b = False

        return {
            "abbr": abbr,
            "games_played": len(hist),
            "poss_played": float(sum(r["poss"] for r in hist)),
            "off_ppp": _blend_and_shrink(hist, "pts", "poss", league_params["league_ppp"], shrink_k),
            "def_ppp": _blend_and_shrink(hist, "pts_allowed", "opp_poss", league_params["league_ppp"], shrink_k),
            "pace": _blend_and_shrink(hist, "pace_num", "poss", league_params["league_pace"], shrink_k),
            "ft_pct": _blend_and_shrink(hist, "ftm", "fta", league_params["league_ft_pct"], shrink_k * 0.5),
            "ft_rate": _blend_and_shrink(hist, "fta", "fga", league_params["league_ft_rate"], shrink_k),
            "tov_rate": _blend_and_shrink(hist, "tov", "poss", league_params["league_tov_rate"], shrink_k),
            "oreb_rate": _blend_and_shrink(hist, "oreb", "reb_chances", league_params["league_oreb_rate"], shrink_k),
            "three_pa_rate": _blend_and_shrink(hist, "fg3a", "fga", league_params["league_three_pa_rate"], shrink_k),
            "rest_days": rest_days,
            "b2b": b2b,
        }

    return {
        "home": _for_team(target_game["home_abbr"]),
        "away": _for_team(target_game["away_abbr"]),
        "league": dict(league_params),
    }


def load_dev_closing_consensus(
    games: list[dict[str, Any]],
    bp_cache_path: Path = BP_CACHE_PATH,
    exclude_kalshi: bool = True,
) -> dict[str, dict[str, Any]]:
    """Load BettingPros closing moneyline consensus for dev games (2026-10-20..2026-11-26).

    Tries BettingPros GCS reader first; falls back to cached parquet when ADC is unavailable.
    Uses each book's last quote per game, power-de-vigs per book, returns median fair home win prob.
    """
    import os
    import pandas as pd

    df = None
    has_adc = bool(os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")) or Path(
        os.path.expanduser("~/.config/gcloud/application_default_credentials.json")
    ).exists()
    if has_adc:
        try:
            import sys
            bp_dir = "/home/hatch/workspace/beezy/bettingpros-library-v1"
            if bp_dir not in sys.path:
                sys.path.insert(0, bp_dir)
            import reader as bp_reader
            df = bp_reader.load("nba/games/moneyline", "2026-10-20", "2026-11-26")
        except Exception:
            df = None
    if df is None:
        if bp_cache_path.exists():
            df = pd.read_parquet(bp_cache_path)
            df = df[df["date"].astype(str) >= "2026-10-20"].copy()
            df = df[df["date"].astype(str) <= "2026-11-26"].copy()
        else:
            return {}

    if df is None or df.empty:
        return {}

    # Filter out open snapshots and BP's own synthetic Consensus row
    df = df[df["book_kind"].isin(["book", "exchange", "dfs"])].copy()
    if exclude_kalshi:
        df = df[df["book"] != "Kalshi"].copy()

    # Keep each book's last quote per (event_id, book, side)
    df = df.sort_values("updated").groupby(["event_id", "book", "side"], as_index=False).tail(1)

    df["pbp_home"] = df["home"].map(lambda x: BP_TO_PBP_ABBR.get(x, x))
    df["pbp_away"] = df["away"].map(lambda x: BP_TO_PBP_ABBR.get(x, x))
    df["pbp_date"] = df["date"].astype(str).str.replace("-", "", regex=False).str[:8]

    game_by_key = {(g["date"], g["home_abbr"], g["away_abbr"]): g["game_id"] for g in games}

    out: dict[str, dict[str, Any]] = {}
    for (pbp_date, home_abbr, away_abbr), grp in df.groupby(["pbp_date", "pbp_home", "pbp_away"]):
        gid = game_by_key.get((pbp_date, home_abbr, away_abbr))
        if gid is None:
            continue
        piv = grp.pivot(index="book", columns="side", values="odds")
        if "home" not in piv.columns or "away" not in piv.columns:
            continue
        piv = piv.dropna(subset=["home", "away"])
        fair_probs = [
            power_devig(american_to_implied(float(row["home"])), american_to_implied(float(row["away"])))
            for _, row in piv.iterrows()
        ]
        if len(fair_probs) < 3:
            continue
        out[gid] = {
            "p_cons": float(np.median(fair_probs)),
            "n_books": len(fair_probs),
            "dispersion": float(max(fair_probs) - min(fair_probs)),
        }
    return out


if __name__ == "__main__":
    games, plays_by_id = pbp.load_pbp("dev")
    obs = [extract_game_observations(g, pbp.reconstruct_game_states(g, plays_by_id[g["game_id"]])[0]) for g in games]
    lp = compute_league_params(obs, "20261130")
    print("League params (all dev):", lp)
    bp_cons = load_dev_closing_consensus(games)
    print("Matched BP dev closing consensus games:", len(bp_cons))
