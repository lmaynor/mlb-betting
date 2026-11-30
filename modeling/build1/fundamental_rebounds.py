"""Fundamental NBA rebounds outcome model (MOD-04 cluster (b), Nov 29, 2026).

First bottom-up build under the Nov 29 modeling doctrine: probabilities derive
from performance data ONLY. Market odds are never a feature and never an
offset; they enter exclusively as the grading benchmark (realized CLV through
Build 1's bet-rule gate machinery, same folds as the improvement build).

Pipeline:
  1. Rebound chances from banked hoopR play-by-play: on-floor lineups are
     reconstructed from box-score starters + substitution events; a chance is
     a missed FG or a missed FINAL free throw while the player is on the floor,
     split offensive (own team missed) / defensive (opponent missed).
  2. Per player-game chance table + team-game pace/missed-shot table.
  3. As-of panel features (same discipline as Build 1: a history game counts
     only when tip + 3h <= open_upd_utc): trailing conversion (rebounds per
     chance, shrunk to league priors fit on the training window), trailing
     chance share / frontcourt competition, pace + matchup block, minutes
     projection, and a chance-weighted injury redistribution multiplier that
     extends Build 1's minutes-weighted `team_missing_min_l10`.
  4. Outcome model: projected chances x conversion -> negative-binomial
     rebounds distribution (dispersion fit on the training window only) ->
     P(over the line). The line is the market's contract threshold; it is an
     input to the probability question, never to the mean.

Minutes-restriction note: GCS `NBA/minutes_restriction/` holds only the
`arm_s_index/` artifacts of the MIN-01 spike (model outputs, not a per-player
restriction feed), so no restriction flag is used; the minutes projection is
trailing starts + L5/L10/L20 minutes + the player's own as-of injury status.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

from modeling.build1.library_io import DEFAULT_CACHE_DIR, cache_gcs_blob

BOXSCORE_DURATION_HOURS = 3.0
SEASONS = (2022, 2023, 2024, 2025, 2026, 2027)
FIT_END_DATE = "2025-07-31"
FOLD2_START_DATE = "2025-08-01"
FOLD2_END_DATE = "2026-07-31"

# Shrinkage (in chances) for trailing conversion rates, fixed a priori.
CONV_SHRINK_CHANCES = 60.0
MIN_PRIOR_GAMES = 3

_FT_RE = re.compile(r"Free Throw - (\d+) of (\d+)")


# ---------------------------------------------------------------------------
# 1. Play-by-play chances
# ---------------------------------------------------------------------------

def _missed_final_ft(type_text: str, scoring_play: bool) -> bool:
    if scoring_play:
        return False
    m = _FT_RE.match(str(type_text))
    return bool(m) and m.group(1) == m.group(2)


def compute_game_chances(pbp_game: pd.DataFrame, starters: dict[int, set[int]]) -> tuple[dict, dict]:
    """Reconstruct lineups for one game; return (player_rows, game_diag).

    starters: team_id -> set of athlete_ids starting the game (from box score).
    A chance is credited to every on-floor player: offensive for the shooting
    team's five, defensive for the other five.
    """
    lineups: dict[int, set[int]] = {t: set(s) for t, s in starters.items()}
    teams = list(lineups.keys())
    players: dict[int, dict] = {}
    diag = {"n_chances": 0, "n_lineup_anomalies": 0, "n_chance_events_bad_lineup": 0}

    def _row(aid: int, tid: int) -> dict:
        r = players.get(aid)
        if r is None:
            r = players[aid] = {
                "athlete_id": aid, "team_id": tid,
                "off_chances": 0, "def_chances": 0,
                "pbp_off_reb": 0, "pbp_def_reb": 0,
            }
        return r

    for ev in pbp_game.itertuples(index=False):
        tid = int(ev.team_id) if pd.notna(ev.team_id) else None
        ttype = int(ev.type_id)
        if ttype == 584:  # Substitution: athlete_id_1 enters, athlete_id_2 leaves
            if tid in lineups and pd.notna(ev.athlete_id_1) and pd.notna(ev.athlete_id_2):
                lineups[tid].discard(int(ev.athlete_id_2))
                lineups[tid].add(int(ev.athlete_id_1))
            continue
        # Missed FG: shooting play, not scored, and not a free throw (FT rows are
        # also shooting_play=True). points_attempted is NaN in the 2022-2024
        # hoopR files, so it cannot be part of the test there.
        is_missed_fg = (bool(ev.shooting_play) and not bool(ev.scoring_play)
                        and not str(ev.type_text).startswith("Free Throw"))
        is_missed_ft = _missed_final_ft(ev.type_text, bool(ev.scoring_play))
        if (is_missed_fg or is_missed_ft) and tid in lineups and len(teams) == 2:
            other = teams[1] if tid == teams[0] else teams[0]
            if len(lineups[tid]) != 5 or len(lineups[other]) != 5:
                diag["n_chance_events_bad_lineup"] += 1
            diag["n_chances"] += 1
            for aid in lineups[tid]:
                _row(aid, tid)["off_chances"] += 1
            for aid in lineups[other]:
                _row(aid, other)["def_chances"] += 1
            continue
        if ttype in (155, 156) and pd.notna(ev.athlete_id_1) and tid in lineups:
            r = _row(int(ev.athlete_id_1), tid)
            if ttype == 156:
                r["pbp_off_reb"] += 1
            else:
                r["pbp_def_reb"] += 1
    for t, s in lineups.items():
        if len(s) != 5:
            diag["n_lineup_anomalies"] += 1
    return players, diag


def build_player_game_chances(cache_dir: Path = DEFAULT_CACHE_DIR, seasons=SEASONS,
                              force: bool = False) -> pd.DataFrame:
    """Per player-game chance/rebound table from banked hoopR PBP + box scores."""
    out_path = Path(cache_dir) / "fundamental_player_game_chances.parquet"
    if out_path.exists() and not force:
        return pd.read_parquet(out_path)
    frames = []
    for season in seasons:
        pbp_path = cache_gcs_blob(f"NBA/hoopr/pbp/play_by_play_{season}.parquet", cache_dir)
        box_path = Path(cache_dir) / "NBA" / "hoopr" / "player_boxscores" / f"player_box_{season}.parquet"
        pbp = pd.read_parquet(pbp_path)
        box = pd.read_parquet(box_path)
        pbp = pbp[pbp["season_type"] == 2].copy()
        box = box[box["season_type"] == 2].copy()
        pbp = pbp.sort_values(["game_id", "sequence_number"], kind="mergesort")
        starters = (
            box[box["starter"].fillna(False)]
            .groupby(["game_id", "team_id"])["athlete_id"]
            .agg(lambda s: set(int(x) for x in s))
        )
        starters_by_game: dict[int, dict[int, set[int]]] = {}
        for (g, t), s in starters.items():
            starters_by_game.setdefault(int(g), {})[int(t)] = s
        box_idx = box.set_index(["game_id", "athlete_id"])
        rows = []
        diags = []
        for gid, gdf in pbp.groupby("game_id", sort=False):
            st = starters_by_game.get(int(gid), {})
            if len(st) != 2 or any(len(s) != 5 for s in st.values()):
                continue
            players, diag = compute_game_chances(gdf, st)
            diag["game_id"] = int(gid)
            diags.append(diag)
            for aid, r in players.items():
                r["game_id"] = int(gid)
                rows.append(r)
        pg = pd.DataFrame(rows)
        if len(pg) == 0:
            continue
        keep = ["minutes", "offensive_rebounds", "defensive_rebounds", "rebounds",
                "starter", "did_not_play", "game_date_time", "team_id",
                "opponent_team_id", "athlete_position_abbreviation", "home_away"]
        b = box.set_index(["game_id", "athlete_id"])[keep].rename(columns={
            "offensive_rebounds": "box_off_reb", "defensive_rebounds": "box_def_reb",
            "rebounds": "box_reb", "team_id": "box_team_id"})
        pg = pg.merge(b, left_on=["game_id", "athlete_id"], right_index=True, how="left")
        pg["season"] = season
        dg = pd.DataFrame(diags).set_index("game_id")
        pg = pg.merge(dg, left_on="game_id", right_index=True, how="left")
        frames.append(pg)
    out = pd.concat(frames, ignore_index=True)
    out.to_parquet(out_path, index=False)
    return out


def build_team_games_from_pbp(cache_dir: Path = DEFAULT_CACHE_DIR, seasons=SEASONS) -> pd.DataFrame:
    """Exact team-game missed-shot (chance) counts from PBP + pace from box sums."""
    out_path = Path(cache_dir) / "fundamental_team_games.parquet"
    if out_path.exists():
        return pd.read_parquet(out_path)
    frames = []
    for season in seasons:
        box_path = Path(cache_dir) / "NBA" / "hoopr" / "player_boxscores" / f"player_box_{season}.parquet"
        if not box_path.exists():
            continue
        box = pd.read_parquet(box_path)
        box = box[(box["season_type"] == 2) & ~box["did_not_play"].fillna(False)]
        frames.append(box.groupby(["game_id", "team_id"], as_index=False).agg(
            game_date_time=("game_date_time", "first"),
            team_minutes=("minutes", "sum"),
            fga=("field_goals_attempted", "sum"),
            fgm=("field_goals_made", "sum"),
            fta=("free_throws_attempted", "sum"),
            oreb=("offensive_rebounds", "sum"),
            dreb=("defensive_rebounds", "sum"),
            tov=("turnovers", "sum"),
            opp_team_id=("opponent_team_id", "first"),
        ))
    tg = pd.concat(frames, ignore_index=True)
    tg["possessions"] = tg["fga"] + 0.44 * tg["fta"] - tg["oreb"] + tg["tov"]
    tg["pace48"] = tg["possessions"] / (tg["team_minutes"] / 5.0) * 48.0
    # Exact chance counts: for each game, a team's offensive chances equal the
    # number of its missed FG + missed final FT. Count events directly.
    counts = []
    for season in seasons:
        pbp_path = Path(cache_dir) / "NBA" / "hoopr" / "pbp" / f"play_by_play_{season}.parquet"
        if not pbp_path.exists():
            continue
        pbp = pd.read_parquet(pbp_path, columns=["game_id", "season_type", "team_id",
                                                 "shooting_play", "scoring_play", "type_text"])
        pbp = pbp[pbp["season_type"] == 2]
        missed_fg = pbp["shooting_play"] & ~pbp["scoring_play"] & ~pbp["type_text"].astype(str).str.startswith("Free Throw")
        m = pbp["type_text"].astype(str).str.extract(r"Free Throw - (\d+) of (\d+)")
        ft = (m[0] == m[1]) & m[0].notna() & ~pbp["scoring_play"]
        ev = pbp[missed_fg | ft]
        c = ev.groupby(["game_id", "team_id"]).size().rename("team_off_chances").reset_index()
        counts.append(c)
    cc = pd.concat(counts, ignore_index=True)
    tg = tg.merge(cc, on=["game_id", "team_id"], how="left")
    # Defensive chances = opponent's offensive chances, via the opponent join.
    opp = tg[["game_id", "team_id", "team_off_chances"]].rename(
        columns={"team_id": "opp_team_id", "team_off_chances": "opp_off_chances"})
    tg = tg.merge(opp, on=["game_id", "opp_team_id"], how="left")
    tg = tg.rename(columns={"opp_off_chances": "team_def_chances"})
    # Player OREB conceded per defensive chance (like-for-like with conv_off,
    # whose numerator is player rebounds only; 1 - dreb_rate would wrongly
    # count team rebounds as offensive conversions).
    opp_reb = tg[["game_id", "team_id", "oreb"]].rename(
        columns={"team_id": "opp_team_id", "oreb": "opp_oreb"})
    tg = tg.merge(opp_reb, on=["game_id", "opp_team_id"], how="left")
    tg["oreb_conceded_rate"] = tg["opp_oreb"] / tg["team_def_chances"]
    tg["oreb_rate"] = tg["oreb"] / tg["team_off_chances"]
    tg["dreb_rate"] = tg["dreb"] / tg["team_def_chances"]
    tg.to_parquet(out_path, index=False)
    return tg


# ---------------------------------------------------------------------------
# 2. As-of features + outcome model
# ---------------------------------------------------------------------------

def _window_sums(cum: np.ndarray, idx: int, k: int) -> float:
    """Sum of the last k history values strictly before position idx (cum is cumsum with leading 0)."""
    lo = max(idx - k, 0)
    return float(cum[idx] - cum[lo])


def _prep_history(df: pd.DataFrame, key: str) -> dict:
    """Group a history table by key with end-time sorted arrays + cumsums."""
    out = {}
    d = df.sort_values("end_utc", kind="mergesort")
    for k, g in d.groupby(key, sort=False):
        out[k] = g
    return out


def build_fundamental_features(panel: pd.DataFrame,
                               player_games: pd.DataFrame,
                               team_games: pd.DataFrame,
                               league_priors: dict) -> pd.DataFrame:
    """Attach fundamental features + projected mean rebounds to each panel row.

    Every history aggregate uses only games with end_utc = tip + 3h <= the
    row's open_upd_utc (Build 1's as-of standard). No market column is read.
    """
    pg = player_games.copy()
    # Data-quality gate: drop games whose PBP is partial (full games have ~98
    # chance events; partial files would bias conversion rates).
    if "n_chances" in pg.columns:
        pg = pg[pg["n_chances"] >= 60].copy()
    pg["end_utc"] = pd.to_datetime(pg["game_date_time"], utc=True) + pd.Timedelta(hours=BOXSCORE_DURATION_HOURS)
    pg["chances"] = pg["off_chances"] + pg["def_chances"]
    pg["frontcourt"] = pg["athlete_position_abbreviation"].isin(["C", "PF", "SF", "F"]).astype(float)
    # Player's share of team chance exposure and frontcourt teammates' share,
    # computed within each historical game (exposure = chances seen on floor).
    tot = pg.groupby(["game_id", "team_id"])["chances"].transform("sum")
    pg["chance_share"] = np.where(tot > 0, pg["chances"] / tot, 0.0)
    fc = pg[pg["frontcourt"] > 0].groupby(["game_id", "team_id"])["chance_share"].sum().rename("fc_share_team").reset_index()
    pg = pg.merge(fc, on=["game_id", "team_id"], how="left")
    pg["fc_teammate_share"] = pg["fc_share_team"].fillna(0.0) - np.where(pg["frontcourt"] > 0, pg["chance_share"], 0.0)
    pg = pg.sort_values(["athlete_id", "end_utc"], kind="mergesort")

    # Cumulative arrays per athlete for O(1) trailing windows.
    hist: dict[int, dict] = {}
    for aid, g in pg.groupby("athlete_id", sort=False):
        arr = {"end_ns": g["end_utc"].astype("int64").to_numpy()}
        for col in ["minutes", "off_chances", "def_chances", "box_off_reb", "box_def_reb",
                    "chance_share", "fc_teammate_share", "starter"]:
            v = pd.to_numeric(g[col], errors="coerce").fillna(0.0).to_numpy(dtype=float)
            arr[col] = np.concatenate([[0.0], np.cumsum(v)])
        arr["games"] = np.arange(len(g) + 1, dtype=float)
        arr["pos"] = g["athlete_position_abbreviation"].astype(str).tolist()
        hist[int(aid)] = arr

    tg = team_games.copy()
    tg = tg[tg["team_off_chances"] >= 30].copy()  # drop partial-PBP games from team history
    tg["end_utc"] = pd.to_datetime(tg["game_date_time"], utc=True) + pd.Timedelta(hours=BOXSCORE_DURATION_HOURS)
    tg["off_ch_per_poss"] = tg["team_off_chances"] / tg["possessions"]
    tg["def_ch_per_poss"] = tg["team_def_chances"] / tg["possessions"]
    tg = tg.sort_values(["team_id", "end_utc"], kind="mergesort")
    thist: dict[int, dict] = {}
    for tid, g in tg.groupby("team_id", sort=False):
        arr = {"end_ns": g["end_utc"].astype("int64").to_numpy()}
        for col in ["pace48", "off_ch_per_poss", "def_ch_per_poss", "oreb_rate", "dreb_rate", "oreb_conceded_rate", "possessions"]:
            v = pd.to_numeric(g[col], errors="coerce").to_numpy(dtype=float)
            ok = np.isfinite(v)
            v = np.where(ok, v, 0.0)
            arr[col] = np.concatenate([[0.0], np.cumsum(v)])
            arr[col + "_n"] = np.concatenate([[0.0], np.cumsum(ok.astype(float))])
        arr["games"] = np.arange(len(g) + 1, dtype=float)
        thist[int(tid)] = arr

    def _team_win(tid: int, open_ns: int, col: str, k: int = 10) -> float:
        a = thist.get(int(tid))
        if a is None:
            return np.nan
        idx = int(np.searchsorted(a["end_ns"], open_ns, side="right"))
        n = _window_sums(a[col + "_n"], idx, k)
        if n <= 0:
            return np.nan
        return _window_sums(a[col], idx, k) / n

    # Target-game team identity from the player's box row (identity only).
    box_ids = pg.drop_duplicates(["game_id", "athlete_id"]).set_index(["game_id", "athlete_id"])[["team_id", "opponent_team_id"]]
    team_map = box_ids.to_dict("index")

    p_off0 = league_priors["off_conv"]
    p_def0 = league_priors["def_conv"]
    lg_oreb = league_priors["oreb_rate"]

    recs = []
    open_ns_all = pd.to_datetime(panel["open_upd_utc"], utc=True).astype("int64").to_numpy()
    for row, open_ns in zip(panel.itertuples(index=False), open_ns_all):
        aid = int(row.native_id)
        gid = int(row.game_id)
        tm = team_map.get((gid, aid))
        rec = {"row_id": row.row_id}
        if tm is None or aid not in hist:
            rec["fund_has_hist"] = 0.0
            recs.append(rec)
            continue
        team_id = int(tm["team_id"])
        opp_id = int(tm["opponent_team_id"])
        a = hist[aid]
        idx = int(np.searchsorted(a["end_ns"], int(open_ns), side="right"))
        n_prior = idx
        if n_prior < MIN_PRIOR_GAMES:
            rec["fund_has_hist"] = 0.0
            recs.append(rec)
            continue
        def W(col, k):
            return _window_sums(a[col], idx, k)
        def N(k):
            return min(idx, k)
        min_l5, min_l10, min_l20 = W("minutes", 5) / N(5), W("minutes", 10) / N(10), W("minutes", 20) / N(20)
        start_l10 = W("starter", 10) / N(10)
        off_ch20, def_ch20 = W("off_chances", 20), W("def_chances", 20)
        conv_off = (W("box_off_reb", 20) + CONV_SHRINK_CHANCES * p_off0) / (off_ch20 + CONV_SHRINK_CHANCES)
        conv_def = (W("box_def_reb", 20) + CONV_SHRINK_CHANCES * p_def0) / (def_ch20 + CONV_SHRINK_CHANCES)
        share20 = W("chance_share", 20) / N(20)
        fc_share20 = W("fc_teammate_share", 20) / N(20)

        # Minutes projection: trailing starts + L5/L20 blend; own as-of injury
        # status (Questionable or worse) haircut; DNP-risk via recent minutes.
        proj_min = 0.45 * min_l5 + 0.35 * min_l10 + 0.20 * min_l20
        if getattr(row, "own_inj_q_or_worse", 0.0) and getattr(row, "inj_covered", 0.0):
            proj_min *= 0.92
        proj_min = float(np.clip(proj_min, 0.0, 40.0))

        # Pace / matchup block (trailing 10 team games, as-of).
        pace_t = _team_win(team_id, int(open_ns), "pace48")
        pace_o = _team_win(opp_id, int(open_ns), "pace48")
        pace_proj = np.nanmean([pace_t, pace_o])
        off_ch_pp = _team_win(team_id, int(open_ns), "off_ch_per_poss")
        def_ch_pp = _team_win(opp_id, int(open_ns), "off_ch_per_poss")  # our def chances come from opp misses
        opp_oreb = _team_win(opp_id, int(open_ns), "oreb_rate")           # opp offensive rebounding strength
        opp_oreb_allowed = _team_win(opp_id, int(open_ns), "oreb_conceded_rate")  # player OREB rate opp concedes
        if not np.isfinite(pace_proj):
            pace_proj = league_priors["pace48"]
        off_ch_pp = off_ch_pp if np.isfinite(off_ch_pp) else league_priors["off_ch_per_poss"]
        def_ch_pp = def_ch_pp if np.isfinite(def_ch_pp) else league_priors["off_ch_per_poss"]
        opp_oreb = opp_oreb if np.isfinite(opp_oreb) else lg_oreb
        opp_oreb_allowed = opp_oreb_allowed if np.isfinite(opp_oreb_allowed) else lg_oreb

        # Chance-weighted redistribution: missing teammates' chance exposure is
        # proportional to their missing minutes (every on-floor player sees
        # every chance), so survivors' conversion scales by 1/(1-share).
        # Two guards against Build 1's minutes-weighted input: it sums stale
        # L10 averages (observed values exceed 240, impossible for one game),
        # and long-term absences are already reflected in trailing conversion.
        # The share is therefore capped at 0.15 and the uplift half-shrunk.
        miss_min = float(getattr(row, "team_missing_min_l10", 0.0) or 0.0) if getattr(row, "inj_covered", 0.0) else 0.0
        miss_share = float(np.clip(miss_min / 240.0, 0.0, 0.15))
        redistrib = float(1.0 + 0.5 * (1.0 / (1.0 - miss_share) - 1.0)) if miss_min > 0 else 1.0

        exp_off_ch = proj_min / 48.0 * pace_proj * off_ch_pp
        exp_def_ch = proj_min / 48.0 * pace_proj * def_ch_pp
        conv_off_adj = conv_off * (opp_oreb_allowed / lg_oreb) * redistrib
        conv_def_adj = conv_def * ((1.0 - opp_oreb) / (1.0 - lg_oreb)) * redistrib
        mu = exp_off_ch * conv_off_adj + exp_def_ch * conv_def_adj
        rec.update({
            "fund_has_hist": 1.0,
            "fund_proj_minutes": proj_min,
            "fund_min_l5": min_l5, "fund_min_l10": min_l10, "fund_min_l20": min_l20,
            "fund_start_rate_l10": start_l10,
            "fund_off_chances_l20": off_ch20, "fund_def_chances_l20": def_ch20,
            "fund_chances_l20": off_ch20 + def_ch20,
            "fund_prior_mu": float(proj_min * league_priors.get("reb_per_min_by_pos", {}).get(
                a["pos"][idx - 1], league_priors["reb_per_min"])),
            "fund_conv_off": conv_off, "fund_conv_def": conv_def,
            "fund_chance_share_l20": share20, "fund_fc_teammate_share_l20": fc_share20,
            "fund_pace_proj": float(pace_proj),
            "fund_exp_off_chances": float(exp_off_ch), "fund_exp_def_chances": float(exp_def_ch),
            "fund_opp_oreb_rate": float(opp_oreb), "fund_opp_oreb_allowed": float(opp_oreb_allowed),
            "fund_miss_share": miss_share, "fund_redistrib": redistrib,
            "fund_mu": float(mu),
        })
        recs.append(rec)
    out = pd.DataFrame(recs)
    return panel[["row_id"]].merge(out, on="row_id", how="left")


def fit_league_priors(player_games: pd.DataFrame, team_games: pd.DataFrame,
                      fit_end: str = FIT_END_DATE) -> dict:
    """League conversion/pace priors from games ending on or before fit_end only."""
    pg = player_games.copy()
    d = pd.to_datetime(pg["game_date_time"], utc=True) + pd.Timedelta(hours=BOXSCORE_DURATION_HOURS)
    pg = pg[d <= pd.Timestamp(fit_end, tz="UTC") + pd.Timedelta(days=1)]
    tg = team_games.copy()
    d2 = pd.to_datetime(tg["game_date_time"], utc=True) + pd.Timedelta(hours=BOXSCORE_DURATION_HOURS)
    tg = tg[d2 <= pd.Timestamp(fit_end, tz="UTC") + pd.Timedelta(days=1)]
    pg["reb_per_min"] = pg["box_reb"] / pg["minutes"].replace(0, np.nan)
    by_pos = pg.groupby("athlete_position_abbreviation")["reb_per_min"].mean().to_dict()
    return {
        "off_conv": float(pg["box_off_reb"].sum() / max(pg["off_chances"].sum(), 1)),
        "def_conv": float(pg["box_def_reb"].sum() / max(pg["def_chances"].sum(), 1)),
        "oreb_rate": float(tg["oreb"].sum() / max(tg["team_off_chances"].sum(), 1)),
        "pace48": float(np.average(tg["pace48"], weights=tg["possessions"])),
        "off_ch_per_poss": float(tg["team_off_chances"].sum() / tg["possessions"].sum()),
        "reb_per_min_by_pos": {str(k): float(v) for k, v in by_pos.items()},
        "reb_per_min": float(pg["box_reb"].sum() / pg["minutes"].sum()),
    }


def fit_nb_dispersion(mu: np.ndarray, y: np.ndarray) -> float:
    """Fit negative-binomial size r by grid MLE on training rows only."""
    mu = np.asarray(mu, dtype=float)
    y = np.asarray(y, dtype=float)
    ok = np.isfinite(mu) & np.isfinite(y) & (mu > 0.05)
    mu, y = mu[ok], y[ok]
    best_r, best_ll = 12.0, -np.inf
    for r in np.concatenate([np.arange(2.0, 30.0, 1.0), np.arange(30.0, 81.0, 5.0)]):
        p = r / (r + mu)
        ll = float(np.sum(stats.nbinom.logpmf(y, r, p)))
        if ll > best_ll:
            best_ll, best_r = ll, float(r)
    return best_r


def fit_shrinkage_k(mu: np.ndarray, prior_mu: np.ndarray, chances: np.ndarray,
                    y: np.ndarray, r_grid_r: float = 8.0) -> float:
    """Fit the empirical-Bayes shrinkage constant K on training rows only.

    mu_adj = w*mu + (1-w)*prior_mu with w = chances/(chances+K); K chosen by
    negative-binomial outcome log-likelihood on the training window.
    """
    mu = np.asarray(mu, dtype=float); prior_mu = np.asarray(prior_mu, dtype=float)
    chances = np.asarray(chances, dtype=float); y = np.asarray(y, dtype=float)
    ok = np.isfinite(mu) & np.isfinite(prior_mu) & np.isfinite(chances) & np.isfinite(y) & (mu > 0.05)
    mu, prior_mu, chances, y = mu[ok], prior_mu[ok], chances[ok], y[ok]
    best_k, best_ll = 400.0, -np.inf
    for k in (0.0, 100.0, 200.0, 400.0, 800.0, 1600.0, 3200.0):
        w = chances / (chances + k) if k > 0 else np.ones_like(chances)
        m = w * mu + (1.0 - w) * prior_mu
        p = r_grid_r / (r_grid_r + m)
        ll = float(np.sum(stats.nbinom.logpmf(y, r_grid_r, p)))
        if ll > best_ll:
            best_ll, best_k = ll, float(k)
    return best_k


def p_over_line(mu: np.ndarray, r: float, line: np.ndarray) -> np.ndarray:
    """P(X > line) for X ~ NegBin(mean=mu, size=r); lines are x.5 (or integer)."""
    mu = np.asarray(mu, dtype=float)
    line = np.asarray(line, dtype=float)
    p = r / (r + mu)
    k = np.floor(line)
    return 1.0 - stats.nbinom.cdf(k, r, p)


# ---------------------------------------------------------------------------
# 3. Evaluation: fundamental vs frozen STACK+E control vs conjunction
# ---------------------------------------------------------------------------

def run_evaluation(cache_dir: Path = DEFAULT_CACHE_DIR,
                   out_path: Path | None = None) -> dict:
    """Grade the fundamental model on Fold 2 through Build 1's gate machinery.

    Comparators:
      (a) control     = frozen STACK+E fire rule, refit exactly as the
                        improvement build did (same features/hp/scope) and
                        graded by the frozen `_score_custom_fired_gates`.
      (b) fundamental = chances x conversion NegBin P(over), fire rule =
                        canonical 1pp / 8pp bet rule on its own probabilities.
      (c) conjunction = STACK+E fire AND fundamental fire, same side.
    """
    from modeling.build1.nba_dataset_builder import select_open_consensus_window
    from modeling.build1.models import grade_bet_rule, grade_close_predictions
    from modeling.build1.rebounds_hardening import apply_side_aware_rule
    from modeling.build1.rebounds_shadow import STACK_E_CONFIG, STACK_E_FEATURES
    from modeling.build1.run_improvements import OUT_DIR, _fit_and_grade_fold2_once, _score_custom_fired_gates

    cache_dir = Path(cache_dir)
    panel = pd.read_parquet(cache_dir / "joined_imp_nba_props_rebounds.parquet")
    player_games = build_player_game_chances(cache_dir)
    team_games = build_team_games_from_pbp(cache_dir)
    priors = fit_league_priors(player_games, team_games)
    feats = build_fundamental_features(panel, player_games, team_games, priors)
    panel = panel.merge(feats, on="row_id", how="left")

    dates = panel["date"].astype(str).str[:10]
    train = panel[(dates <= FIT_END_DATE) & panel["passes_train_depth"] & (panel["fund_has_hist"] == 1.0)]
    # Empirical-Bayes shrinkage of the projected mean toward the minutes x
    # position prior (K fit on train only), then dispersion on shrunk means.
    shrink_k = fit_shrinkage_k(train["fund_mu"].to_numpy(), train["fund_prior_mu"].to_numpy(),
                               train["fund_chances_l20"].to_numpy(), train["actual"].to_numpy())
    w_all = panel["fund_chances_l20"].to_numpy(dtype=float)
    w_all = np.where(np.isfinite(w_all), w_all, 0.0)
    wgt = w_all / (w_all + shrink_k) if shrink_k > 0 else np.ones(len(panel))
    panel["fund_mu_adj"] = wgt * panel["fund_mu"].to_numpy(dtype=float) + (1.0 - wgt) * panel["fund_prior_mu"].to_numpy(dtype=float)
    train = panel[(dates <= FIT_END_DATE) & panel["passes_train_depth"] & (panel["fund_has_hist"] == 1.0)]
    r_nb = fit_nb_dispersion(train["fund_mu_adj"].to_numpy(), train["actual"].to_numpy())
    panel["p_fund"] = np.where(
        panel["fund_has_hist"] == 1.0,
        p_over_line(panel["fund_mu_adj"].to_numpy(), r_nb, panel["open_line"].to_numpy()),
        np.nan,
    )
    panel["p_fund_unshrunk"] = np.where(
        panel["fund_has_hist"] == 1.0,
        p_over_line(panel["fund_mu"].to_numpy(), r_nb, panel["open_line"].to_numpy()),
        np.nan,
    )

    dedup = pd.read_csv(OUT_DIR / "parent_book_dedup.csv")
    df_cfg = select_open_consensus_window(panel.drop(columns=["p_fund"]), int(STACK_E_CONFIG["consensus_window_min"]))
    hp = {"half_life": STACK_E_CONFIG["half_life"], "lam_main": STACK_E_CONFIG["lam_main"],
          "lam_book": STACK_E_CONFIG["lam_book"], "lam_player": None, "lam_pb": None}
    e_rule = {"name": "STACK+E", "over_thr": STACK_E_CONFIG["over_thr"],
              "under_thr": STACK_E_CONFIG["under_thr"],
              "excluded_books": STACK_E_CONFIG["excluded_books"]}
    res = _fit_and_grade_fold2_once(
        df_cfg, dedup, STACK_E_CONFIG["series"], STACK_E_FEATURES, hp,
        train_scope=STACK_E_CONFIG["train_scope"],
        min_n_close_at_open=int(STACK_E_CONFIG["min_n_close_at_open"]),
        lgb_hp={"half_life": 270.0, "num_boost_round": 220},
        rebounds_rule=e_rule,
    )
    scored = res.pop("_scored_fold2")
    fund_lookup = panel.set_index("row_id")["p_fund"]
    scored["p_fund"] = scored["row_id"].map(fund_lookup)
    scored["fund_mu"] = scored["row_id"].map(panel.set_index("row_id")["fund_mu_adj"])
    scored["fund_has_hist"] = scored["row_id"].map(panel.set_index("row_id")["fund_has_hist"]).fillna(0.0)

    # (a) control: frozen STACK+E gates straight from the refit.
    control_gates = res["rebounds_change_E_fold2"]
    stack_fire, stack_over = apply_side_aware_rule(
        scored, "p_glm", over_thr=e_rule["over_thr"], under_thr=e_rule["under_thr"],
        max_edge=0.08, excluded_books=[])

    # (b) fundamental standalone: canonical 1pp / 8pp bet rule on p_fund.
    sub = scored[scored["fund_has_hist"] == 1.0].copy()
    fund_bet = grade_bet_rule(sub, "p_fund", threshold=0.01, max_edge=0.08)
    sub["p_fund_unshrunk"] = sub["row_id"].map(panel.set_index("row_id")["p_fund_unshrunk"])
    fund_bet_unshrunk = grade_bet_rule(sub, "p_fund_unshrunk", threshold=0.01, max_edge=0.08)
    fund_close = grade_close_predictions(sub.assign(
        p_open_ctrl=sub["p_open_ctrl"], p_calib=sub["p_calib"], p_glm=sub["p_glm"]), "p_fund") \
        if len(sub) else {}
    pf = scored["p_fund"].to_numpy(dtype=float)
    eo = pf - scored["imp_open_over"].to_numpy(dtype=float)
    eu = (1.0 - pf) - scored["imp_open_under"].to_numpy(dtype=float)
    fund_over = eo >= eu
    fund_fire = np.isfinite(pf) & (np.where(fund_over, eo, eu) >= 0.01) & (np.where(fund_over, eo, eu) <= 0.08)
    swapped = scored.copy()
    swapped["p_glm"] = pf
    fund_gates = _score_custom_fired_gates(
        swapped, dedup, fund_fire, fund_over,
        {"name": "fundamental_1pp", "over_thr": 0.01, "under_thr": 0.01})

    # (c) conjunction: STACK+E fire AND fundamental fire, same side.
    conj_fire = stack_fire & fund_fire & (stack_over == fund_over)
    conj_gates = _score_custom_fired_gates(
        scored, dedup, conj_fire, stack_over,
        {"name": "conjunction_stackE_and_fundamental", "over_thr": e_rule["over_thr"],
         "under_thr": e_rule["under_thr"]})

    out = {
        "league_priors_train_only": priors,
        "nb_dispersion_r_train_only": r_nb,
        "shrinkage_k_train_only": shrink_k,
        "n_panel_rows": int(len(panel)),
        "fund_coverage_fold2": {
            "n_eval": int(len(scored)),
            "n_with_hist": int((scored["fund_has_hist"] == 1.0).sum()),
        },
        "control_stack_e": {
            "n_train_fit": res["n_train_fit"],
            "bet_metrics": control_gates["bet_metrics"],
            "recalibrated_gate_grid": control_gates["recalibrated_gate_grid"],
        },
        "fundamental": {
            "bet_rule_1pp": fund_bet,
            "bet_rule_1pp_unshrunk_ablation": fund_bet_unshrunk,
            "close_prediction_grades": fund_close,
            "bet_metrics": fund_gates["bet_metrics"],
            "recalibrated_gate_grid": fund_gates["recalibrated_gate_grid"],
            "mu_mae_fold2": float(np.nanmean(np.abs(
                sub["fund_mu"].to_numpy(dtype=float) - sub["actual"].to_numpy(dtype=float)))) if len(sub) else None,
        },
        "conjunction": {
            "bet_metrics": conj_gates["bet_metrics"],
            "recalibrated_gate_grid": conj_gates["recalibrated_gate_grid"],
        },
    }
    if out_path is not None:
        Path(out_path).parent.mkdir(parents=True, exist_ok=True)
        Path(out_path).write_text(json.dumps(out, indent=2, default=str), encoding="utf-8")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description="Fundamental NBA rebounds build + Fold 2 grading")
    ap.add_argument("--cache-dir", default=str(DEFAULT_CACHE_DIR))
    ap.add_argument("--out", default="docs/analysis/modeling_build1/fundamental_rebounds_results.json")
    ap.add_argument("--build-chances-only", action="store_true")
    args = ap.parse_args()
    cache_dir = Path(args.cache_dir)
    pg = build_player_game_chances(cache_dir)
    tg = build_team_games_from_pbp(cache_dir)
    print(f"player-game chance rows: {len(pg)}; team-game rows: {len(tg)}")
    if args.build_chances_only:
        return
    out = run_evaluation(cache_dir, Path(args.out))
    print(json.dumps({k: out[k] for k in ("nb_dispersion_r_train_only", "fund_coverage_fold2")}, indent=2))
    for name in ("control_stack_e", "fundamental", "conjunction"):
        bm = out[name]["bet_metrics"]
        print(name, json.dumps(bm, default=str)[:600])


if __name__ == "__main__":
    main()
