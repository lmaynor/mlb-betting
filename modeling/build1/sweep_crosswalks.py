"""Crosswalks, outcome resolvers, and strictly open-as-of PIT feature builders for the 152-series sweep."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from mlb_core.data.player_names import norm_name
from modeling.build1.crosswalks import (
    _match_games_by_date_teams,
    _resolve_bp_players_deterministic,
    canon_nba_team,
    measure_main_line_coverage,
)
from modeling.build1.datasets import (
    BOXSCORE_DURATION_HOURS,
    build_nba_pit_features,
)
from modeling.build1.library_io import (
    DEFAULT_CACHE_DIR,
    load_nba_outside_assets,
    load_nhl_outside_assets,
    sync_nba_official_injuries,
)
from nhl.props.history import canon_team as canon_nhl_team

NBA_PROP_STAT_EXPR = {
    "nba/props/points": ("points",),
    "nba/props/rebounds": ("rebounds",),
    "nba/props/assists": ("assists",),
    "nba/props/blocks": ("blocks",),
    "nba/props/steals": ("steals",),
    "nba/props/threes": ("three_point_field_goals_made",),
    "nba/props/points-assists": ("points", "assists"),
    "nba/props/points-rebounds": ("points", "rebounds"),
    "nba/props/rebounds-assists": ("rebounds", "assists"),
    "nba/props/points-assists-rebounds": ("points", "assists", "rebounds"),
    "nba/props/double-double": ("double_double",),
}

NHL_PROP_STAT_COL = {
    "nhl/props/shots": "sog",
    "nhl/props/assists": "assists",
    "nhl/props/goals": "goals",
    "nhl/props/points": "points",
}


def compute_nba_boxscore_stat(pb: pd.DataFrame, series: str) -> pd.Series:
    """Compute target stat series on NBA hoopR player_boxscores."""
    spec = NBA_PROP_STAT_EXPR[series]
    if spec == ("double_double",):
        cats = ["points", "rebounds", "assists", "steals", "blocks"]
        n_ge10 = np.zeros(len(pb), dtype=int)
        for c in cats:
            n_ge10 += (pd.to_numeric(pb[c], errors="coerce").fillna(0.0) >= 10.0).to_numpy()
        return pd.Series((n_ge10 >= 2).astype(float), index=pb.index)
    total = np.zeros(len(pb), dtype=float)
    for col in spec:
        total += pd.to_numeric(pb[col], errors="coerce").fillna(0.0).to_numpy()
    return pd.Series(total, index=pb.index)


def extend_nba_crosswalk(
    bp_df: pd.DataFrame,
    nba_assets: dict[str, pd.DataFrame],
    existing_xw: pd.DataFrame | None = None,
    existing_gm: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Extend NBA game_matches and fail-closed player crosswalk with any new events/players."""
    pb = nba_assets["player_boxscores"]
    xw_espn = nba_assets["players_xwalk"]

    pb_real = pb[pb["season_type"].isin([2, 3, 5]) & pb["athlete_id"].notna()].copy()
    pb_real["team_c"] = pb_real["team_abbreviation"].map(canon_nba_team)
    pb_real = pb_real[pb_real["team_c"].notna()].copy()

    home = pb_real[pb_real["home_away"] == "home"].drop_duplicates("game_id")[["game_id", "game_date", "team_c"]].rename(
        columns={"team_c": "home_abbr"}
    )
    away = pb_real[pb_real["home_away"] == "away"].drop_duplicates("game_id")[["game_id", "team_c"]].rename(
        columns={"team_c": "away_abbr"}
    )
    games_df = home.merge(away, on="game_id", how="inner")

    ev_new = bp_df[["event_id", "date", "away", "home"]].drop_duplicates("event_id").copy()
    if existing_gm is not None and len(existing_gm):
        # An existing row with no game_id is NOT a known match: it was written by
        # an extension run before the game's boxscores existed (e.g. a slate
        # pre-registered before tip), and _match_games_by_date_teams could only
        # record the miss. Rematch those events against today's boxscores, or
        # every later run treats the event as matched and the day's panel
        # silently scores empty downstream (shadow Nov 28, 2026 defect).
        matched_eids = set(existing_gm.loc[existing_gm["game_id"].notna(), "event_id"].tolist())
        ev_missing = ev_new[~ev_new["event_id"].isin(matched_eids)]
        if len(ev_missing):
            gm_add = _match_games_by_date_teams(ev_missing, games_df, canon_nba_team)
            keep = existing_gm[~existing_gm["event_id"].isin(set(gm_add["event_id"].tolist()))]
            game_matches = pd.concat([keep, gm_add], ignore_index=True).drop_duplicates("event_id", keep="first")
        else:
            game_matches = existing_gm.copy()
    else:
        game_matches = _match_games_by_date_teams(ev_new, games_df, canon_nba_team)

    obs = bp_df[["player_id", "player", "event_id"]].drop_duplicates().copy()
    obs["bp_player_id"] = pd.to_numeric(obs["player_id"], errors="coerce")
    obs = obs[obs["bp_player_id"].notna()].copy()
    obs["bp_player_id"] = obs["bp_player_id"].astype(int)

    if existing_xw is not None and len(existing_xw):
        ok_existing = set(existing_xw.loc[existing_xw["status"] == "ok", "bp_player_id"].astype(int).tolist())
        obs_missing = obs[~obs["bp_player_id"].isin(ok_existing)]
    else:
        obs_missing = obs

    if len(obs_missing) == 0 and existing_xw is not None:
        return existing_xw.copy(), game_matches

    pb_roster = pb_real[["game_id", "athlete_id", "athlete_display_name", "team_c"]].drop_duplicates(
        ["game_id", "athlete_id"]
    )
    roster_by_game: dict[int, list[dict]] = {}
    needed_gids = set(
        obs_missing.merge(game_matches[["event_id", "game_id"]], on="event_id", how="left")["game_id"].dropna().astype(int)
    )
    pb_sub = pb_roster[pb_roster["game_id"].isin(needed_gids)]
    for gid, g in pb_sub.groupby("game_id", sort=False):
        roster_by_game[int(gid)] = [
            {"player_id": int(a), "full_name": str(n), "team": str(t)}
            for a, n, t in zip(g["athlete_id"], g["athlete_display_name"], g["team_c"])
        ]

    g1 = pb_roster[["athlete_id", "athlete_display_name"]].rename(
        columns={"athlete_id": "player_id", "athlete_display_name": "full_name"}
    )
    g2 = xw_espn[["espn_id", "full_name"]].rename(columns={"espn_id": "player_id"})
    g_all = pd.concat([g1, g2], ignore_index=True).dropna().drop_duplicates(["player_id", "full_name"])
    g_all["nn"] = g_all["full_name"].map(norm_name)
    id_counts = g_all.groupby("nn")["player_id"].nunique()
    uniq_names = set(id_counts[id_counts == 1].index)
    g_uniq = g_all[g_all["nn"].isin(uniq_names)]
    global_players = [
        {"player_id": int(p), "full_name": str(n)} for p, n in zip(g_uniq["player_id"], g_uniq["full_name"])
    ]

    xw_new = _resolve_bp_players_deterministic(obs_missing, game_matches, roster_by_game, global_players)
    xw_new = xw_new.rename(columns={"native_id": "espn_id"})

    if existing_xw is None or len(existing_xw) == 0:
        return xw_new, game_matches

    # Merge preserving strict 1-to-1 invariant
    comb = pd.concat([existing_xw, xw_new], ignore_index=True).drop_duplicates("bp_player_id", keep="first")
    ok = comb["status"] == "ok"
    dup_native = comb[ok].duplicated("espn_id", keep=False)
    if dup_native.any():
        # Prefer existing_xw over newly added collision
        existing_ok_eids = set(existing_xw.loc[existing_xw["status"] == "ok", "espn_id"].dropna().astype(int))
        new_mask = ~comb["bp_player_id"].isin(set(existing_xw["bp_player_id"].astype(int)))
        bad_idx = comb[ok & dup_native & (new_mask | ~comb["espn_id"].isin(existing_ok_eids))].index
        comb.loc[bad_idx, "status"] = "ambiguous_native_collision"
        comb.loc[bad_idx, "espn_id"] = pd.NA
    return comb.sort_values("bp_player_id").reset_index(drop=True), game_matches


def extend_nhl_crosswalk(
    bp_df: pd.DataFrame,
    nhl_assets: dict[str, pd.DataFrame],
    existing_xw: pd.DataFrame | None = None,
    existing_gm: pd.DataFrame | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Extend NHL game_matches and fail-closed player crosswalk with any new events/players."""
    games = nhl_assets["games"]
    skaters = nhl_assets["skaters"]
    goalies = nhl_assets["goalies"]
    players = nhl_assets["players"]

    games_real = games[games["game_type"].isin([2, 3])][["game_id", "date", "away_abbr", "home_abbr"]].rename(
        columns={"date": "game_date"}
    )
    ev_new = bp_df[["event_id", "date", "away", "home"]].drop_duplicates("event_id").copy()
    if existing_gm is not None and len(existing_gm):
        known_eids = set(existing_gm["event_id"].tolist())
        ev_missing = ev_new[~ev_new["event_id"].isin(known_eids)]
        if len(ev_missing):
            gm_add = _match_games_by_date_teams(ev_missing, games_real, canon_nhl_team)
            game_matches = pd.concat([existing_gm, gm_add], ignore_index=True).drop_duplicates("event_id", keep="first")
        else:
            game_matches = existing_gm.copy()
    else:
        game_matches = _match_games_by_date_teams(ev_new, games_real, canon_nhl_team)

    obs = bp_df[["player_id", "player", "event_id"]].drop_duplicates().copy()
    obs["bp_player_id"] = pd.to_numeric(obs["player_id"], errors="coerce")
    obs = obs[obs["bp_player_id"].notna()].copy()
    obs["bp_player_id"] = obs["bp_player_id"].astype(int)

    if existing_xw is not None and len(existing_xw):
        ok_existing = set(existing_xw.loc[existing_xw["status"] == "ok", "bp_player_id"].astype(int).tolist())
        obs_missing = obs[~obs["bp_player_id"].isin(ok_existing)]
    else:
        obs_missing = obs

    if len(obs_missing) == 0 and existing_xw is not None:
        return existing_xw.copy(), game_matches

    g_dates = games_real.set_index("game_id")["game_date"].to_dict()
    sk = skaters[["game_id", "player_id", "name", "team_abbr"]].dropna(subset=["game_id", "player_id", "name"]).copy()
    gl = goalies[["game_id", "player_id", "name", "team_abbr"]].dropna(subset=["game_id", "player_id", "name"]).copy()
    both = pd.concat([sk, gl], ignore_index=True).drop_duplicates(["game_id", "player_id"])
    both["g_date"] = both["game_id"].map(g_dates).astype(str)
    both["team_c"] = [canon_nhl_team(t, d) for t, d in zip(both["team_abbr"], both["g_date"])]

    needed_gids = set(
        obs_missing.merge(game_matches[["event_id", "game_id"]], on="event_id", how="left")["game_id"].dropna().astype(int)
    )
    roster_by_game: dict[int, list[dict]] = {}
    for gid, g in both[both["game_id"].isin(needed_gids)].groupby("game_id", sort=False):
        roster_by_game[int(gid)] = [
            {"player_id": int(a), "full_name": str(n), "team": str(t)}
            for a, n, t in zip(g["player_id"], g["name"], g["team_c"])
        ]

    g1 = both[["player_id", "name"]].rename(columns={"name": "full_name"})
    g2 = players[["player_id", "full_name"]]
    g_all = pd.concat([g1, g2], ignore_index=True).dropna().drop_duplicates(["player_id", "full_name"])
    g_all["nn"] = g_all["full_name"].map(norm_name)
    id_counts = g_all.groupby("nn")["player_id"].nunique()
    uniq_names = set(id_counts[id_counts == 1].index)
    g_uniq = g_all[g_all["nn"].isin(uniq_names)]
    global_players = [
        {"player_id": int(p), "full_name": str(n)} for p, n in zip(g_uniq["player_id"], g_uniq["full_name"])
    ]

    xw_new = _resolve_bp_players_deterministic(obs_missing, game_matches, roster_by_game, global_players)
    xw_new = xw_new.rename(columns={"native_id": "nhl_player_id"})

    if existing_xw is None or len(existing_xw) == 0:
        return xw_new, game_matches

    comb = pd.concat([existing_xw, xw_new], ignore_index=True).drop_duplicates("bp_player_id", keep="first")
    ok = comb["status"] == "ok"
    dup_native = comb[ok].duplicated("nhl_player_id", keep=False)
    if dup_native.any():
        existing_ok_ids = set(existing_xw.loc[existing_xw["status"] == "ok", "nhl_player_id"].dropna().astype(int))
        new_mask = ~comb["bp_player_id"].isin(set(existing_xw["bp_player_id"].astype(int)))
        bad_idx = comb[ok & dup_native & (new_mask | ~comb["nhl_player_id"].isin(existing_ok_ids))].index
        comb.loc[bad_idx, "status"] = "ambiguous_native_collision"
        comb.loc[bad_idx, "nhl_player_id"] = pd.NA
    return comb.sort_values("bp_player_id").reset_index(drop=True), game_matches


def build_nhl_pit_features_open_asof(
    panel_df: pd.DataFrame,
    games: pd.DataFrame,
    skaters: pd.DataFrame,
    goalies: pd.DataFrame,
    assist_split: pd.DataFrame,
    stat_col: str,
) -> pd.DataFrame:
    """Strictly open-time PIT NHL features (prior_boxscore_end_utc = start_utc + 3h <= open_upd_utc)."""
    op_ts = pd.to_datetime(panel_df["open_upd_utc"], utc=True, errors="coerce")
    if op_ts.isna().any():
        raise ValueError(f"build_nhl_pit_features_open_asof: open_upd_utc has {int(op_ts.isna().sum())} NaT values")

    g_real = games[games["game_type"].isin([2, 3])][
        ["game_id", "date", "start_utc", "away_abbr", "home_abbr", "away_sog", "home_sog", "away_score", "home_score"]
    ].drop_duplicates("game_id").copy()
    g_real["g_dt"] = pd.to_datetime(g_real["date"].astype(str).str[:10]).astype("datetime64[ns]")
    g_real["prior_boxscore_tip_utc"] = pd.to_datetime(g_real["start_utc"], utc=True, errors="coerce")
    g_real["prior_boxscore_end_utc"] = g_real["prior_boxscore_tip_utc"] + pd.Timedelta(hours=BOXSCORE_DURATION_HOURS)
    g_real["away_c"] = [canon_nhl_team(t, d) for t, d in zip(g_real["away_abbr"], g_real["date"])]
    g_real["home_c"] = [canon_nhl_team(t, d) for t, d in zip(g_real["home_abbr"], g_real["date"])]

    sk = skaters.merge(
        g_real[["game_id", "g_dt", "prior_boxscore_tip_utc", "prior_boxscore_end_utc", "date", "away_c", "home_c"]],
        on="game_id",
        how="inner",
        suffixes=("_s", ""),
    )
    if "played" in sk.columns:
        sk = sk[sk["played"].fillna(True).astype(bool)]
    sk = sk[sk["toi_sec"].notna() & (pd.to_numeric(sk["toi_sec"], errors="coerce") > 0)].copy()
    sk["player_id"] = sk["player_id"].astype(int)
    sk["stat_val"] = pd.to_numeric(sk[stat_col], errors="coerce")
    sk["toi_min"] = pd.to_numeric(sk["toi_sec"], errors="coerce") / 60.0
    sk["sog_val"] = pd.to_numeric(sk["sog"], errors="coerce")

    asplit = assist_split[["game_id", "player_id", "primary_assists", "secondary_assists"]].drop_duplicates(
        ["game_id", "player_id"]
    )
    sk = sk.merge(asplit, on=["game_id", "player_id"], how="left")
    sk["primary_assists"] = pd.to_numeric(sk["primary_assists"], errors="coerce")
    sk["secondary_assists"] = pd.to_numeric(sk["secondary_assists"], errors="coerce")

    sk = sk.dropna(subset=["stat_val", "toi_min", "prior_boxscore_end_utc"]).sort_values(
        ["player_id", "prior_boxscore_end_utc", "g_dt", "game_id"], kind="mergesort"
    )
    by = sk.groupby("player_id", sort=False)
    sk["stat_l5"] = by["stat_val"].transform(lambda s: s.rolling(5, min_periods=1).mean())
    sk["stat_l10"] = by["stat_val"].transform(lambda s: s.rolling(10, min_periods=1).mean())
    sk["stat_l20"] = by["stat_val"].transform(lambda s: s.rolling(20, min_periods=1).mean())
    sk["stat_sd20"] = by["stat_val"].transform(lambda s: s.rolling(20, min_periods=5).std())
    sk["toi_l5"] = by["toi_min"].transform(lambda s: s.rolling(5, min_periods=1).mean())
    sk["toi_l20"] = by["toi_min"].transform(lambda s: s.rolling(20, min_periods=1).mean())
    sk["sog_l20"] = by["sog_val"].transform(lambda s: s.rolling(20, min_periods=1).mean())
    sk["n_prior_games"] = by.cumcount() + 1
    sk["last_g_dt"] = sk["g_dt"]

    opp_home = g_real[["game_id", "g_dt", "prior_boxscore_end_utc", "home_c", "away_sog", "away_score"]].rename(
        columns={"home_c": "opp_c", "away_sog": "opp_sa", "away_score": "opp_ga"}
    )
    opp_away = g_real[["game_id", "g_dt", "prior_boxscore_end_utc", "away_c", "home_sog", "home_score"]].rename(
        columns={"away_c": "opp_c", "home_sog": "opp_sa", "home_score": "opp_ga"}
    )
    opp_g = pd.concat([opp_home, opp_away], ignore_index=True).dropna(subset=["prior_boxscore_end_utc"]).sort_values(
        ["opp_c", "prior_boxscore_end_utc", "g_dt", "game_id"], kind="mergesort"
    )
    opp_g["opp_sa_l10"] = opp_g.groupby("opp_c", sort=False)["opp_sa"].transform(lambda s: s.rolling(10, min_periods=1).mean())
    opp_g["opp_ga_l10"] = opp_g.groupby("opp_c", sort=False)["opp_ga"].transform(lambda s: s.rolling(10, min_periods=1).mean())
    t_days_map = {
        t: (
            g["g_dt"].to_numpy().astype("datetime64[D]").astype("int64"),
            g["prior_boxscore_end_utc"].astype("int64").to_numpy(),
        )
        for t, g in opp_g.groupby("opp_c")
    }

    sk_meta = sk[["game_id", "player_id", "team_abbr", "is_home", "date", "away_c", "home_c"]].drop_duplicates(
        ["game_id", "player_id"]
    )
    sk_meta["team_c"] = [canon_nhl_team(t, d) for t, d in zip(sk_meta["team_abbr"], sk_meta["date"])]
    sk_meta["opp_c"] = np.where(sk_meta["is_home"].astype(bool), sk_meta["away_c"], sk_meta["home_c"])

    q = panel_df[["game_id", "native_id", "open_line", "g_date"]].copy()
    q["_row_pos"] = np.arange(len(q))
    q["player_id"] = q["native_id"].astype(int)
    q["open_upd_utc"] = op_ts.to_numpy()
    q["open_upd_utc"] = pd.to_datetime(q["open_upd_utc"], utc=True)
    q = q.merge(sk_meta[["game_id", "player_id", "team_c", "opp_c", "is_home"]], on=["game_id", "player_id"], how="left")
    q["target_dt"] = pd.to_datetime(q["g_date"].astype(str).str[:10]).astype("datetime64[ns]")

    q_sorted = q.sort_values("open_upd_utc", kind="mergesort")
    sk_asof = sk[
        ["player_id", "g_dt", "stat_l5", "stat_l10", "stat_l20", "stat_sd20", "toi_l5", "toi_l20",
         "sog_l20", "n_prior_games", "last_g_dt", "prior_boxscore_tip_utc", "prior_boxscore_end_utc"]
    ].sort_values("prior_boxscore_end_utc", kind="mergesort")

    m = pd.merge_asof(
        q_sorted,
        sk_asof,
        left_on="open_upd_utc",
        right_on="prior_boxscore_end_utc",
        by="player_id",
        allow_exact_matches=True,
        direction="backward",
    )

    opp_asof = opp_g[["opp_c", "prior_boxscore_end_utc", "opp_sa_l10", "opp_ga_l10"]].dropna(subset=["opp_c"]).sort_values(
        "prior_boxscore_end_utc", kind="mergesort"
    )
    m_with_opp = m[m["opp_c"].notna()].sort_values("open_upd_utc", kind="mergesort")
    m_no_opp = m[m["opp_c"].isna()].copy()
    m_with_opp = pd.merge_asof(
        m_with_opp,
        opp_asof,
        left_on="open_upd_utc",
        right_on="prior_boxscore_end_utc",
        by="opp_c",
        allow_exact_matches=True,
        direction="backward",
        suffixes=("", "_opp"),
    )
    m_no_opp["opp_sa_l10"] = np.nan
    m_no_opp["opp_ga_l10"] = np.nan
    m = pd.concat([m_with_opp, m_no_opp], ignore_index=True).sort_values("_row_pos")

    # Goalie prior-games strictly <= open_upd_utc
    gl = goalies.merge(
        g_real[["game_id", "g_dt", "prior_boxscore_end_utc", "date"]], on="game_id", how="inner", suffixes=("_g", "")
    )
    gl = gl[gl["toi_sec"].notna() & (pd.to_numeric(gl["toi_sec"], errors="coerce") > 0) & gl["prior_boxscore_end_utc"].notna()].copy()
    gl["team_c"] = [canon_nhl_team(t, d) for t, d in zip(gl["team_abbr"], gl["date"])]
    gl["sa"] = pd.to_numeric(gl["shots_against"], errors="coerce")
    gl["ga"] = pd.to_numeric(gl["goals_against"], errors="coerce") if "goals_against" in gl.columns else np.nan
    gl_team = (
        gl.groupby(["team_c", "game_id", "g_dt", "prior_boxscore_end_utc"], as_index=False)
        .agg(sa=("sa", "sum"), ga=("ga", "sum"))
        .sort_values(["team_c", "prior_boxscore_end_utc", "g_dt", "game_id"], kind="mergesort")
    )
    gl_team["sv_pct"] = np.where(gl_team["sa"] > 0, (gl_team["sa"] - gl_team["ga"]) / gl_team["sa"], np.nan)
    gl_team["opp_goalie_sv_pct_l10"] = gl_team.groupby("team_c", sort=False)["sv_pct"].transform(
        lambda s: s.rolling(10, min_periods=3).mean()
    )
    gl_asof = gl_team[["team_c", "prior_boxscore_end_utc", "opp_goalie_sv_pct_l10"]].rename(
        columns={"team_c": "opp_c"}
    ).sort_values("prior_boxscore_end_utc", kind="mergesort")

    m_wo = m[m["opp_c"].notna()].sort_values("open_upd_utc", kind="mergesort")
    m_no = m[m["opp_c"].isna()].copy()
    m_wo = pd.merge_asof(
        m_wo,
        gl_asof,
        left_on="open_upd_utc",
        right_on="prior_boxscore_end_utc",
        by="opp_c",
        allow_exact_matches=True,
        direction="backward",
        suffixes=("", "_gl"),
    )
    m_no["opp_goalie_sv_pct_l10"] = np.nan
    m = pd.concat([m_wo, m_no], ignore_index=True).sort_values("_row_pos")

    q_day = m["target_dt"].to_numpy().astype("datetime64[D]").astype("int64")
    last_day = m["last_g_dt"].to_numpy().astype("datetime64[D]").astype("int64")
    rest = np.where(m["last_g_dt"].notna(), np.clip(q_day - last_day, 0, 7), 7.0)
    is_b2b = (rest == 1).astype(float)

    q_op_ns = m["open_upd_utc"].astype("int64").to_numpy()
    g7 = np.zeros(len(m), dtype=float)
    for idx, (tm, d_int, op_ns) in enumerate(zip(m["team_c"], q_day, q_op_ns)):
        pair_t = t_days_map.get(tm)
        if pair_t is not None:
            d_arr, end_arr = pair_t
            hi = np.searchsorted(d_arr, d_int, side="left")
            lo = np.searchsorted(d_arr, d_int - 7, side="left")
            if hi > lo:
                g7[idx] = float(np.sum(end_arr[lo:hi] <= op_ns))

    sd0 = 0.5 * np.sqrt(np.maximum(m["open_line"].to_numpy(float), 0.5))
    sd = np.where(m["stat_sd20"].notna(), np.maximum(m["stat_sd20"].to_numpy(float), sd0), sd0)
    z10 = np.clip(np.where(m["stat_l10"].notna(), (m["stat_l10"].to_numpy(float) - m["open_line"].to_numpy(float)) / sd, 0.0), -4.0, 4.0)
    z5 = np.clip(np.where(m["stat_l5"].notna(), (m["stat_l5"].to_numpy(float) - m["open_line"].to_numpy(float)) / sd, 0.0), -4.0, 4.0)
    ratio = m["toi_l5"].to_numpy(float) / np.where(m["toi_l20"].to_numpy(float) > 0, m["toi_l20"].to_numpy(float), np.nan)
    usage_ratio = np.clip(np.where(np.isfinite(ratio), np.log(np.clip(ratio, 0.3, 3.0)), 0.0), -1.0, 1.0)
    toi20 = m["toi_l20"].to_numpy(float)
    sog20 = m["sog_l20"].to_numpy(float)
    sog_per60_l20 = np.full(len(m), np.nan)
    ok_toi = np.isfinite(toi20) & (toi20 > 1.0) & np.isfinite(sog20)
    sog_per60_l20[ok_toi] = sog20[ok_toi] / (toi20[ok_toi] / 60.0)

    n = len(panel_df)
    return pd.DataFrame(
        {
            "has_form": m["stat_l10"].notna().to_numpy(float),
            "z_form_l10": z10,
            "z_form_l5": z5,
            "n_prior_games_log": np.log1p(m["n_prior_games"].fillna(0.0).to_numpy(float)),
            "usage_ratio": usage_ratio,
            "rest_days": rest,
            "is_b2b": is_b2b,
            "games_in_7d": g7,
            "is_home": m["is_home"].fillna(0.5).to_numpy(float),
            "sog_per60_l20": sog_per60_l20,
            "opp_sa_l10": m["opp_sa_l10"].to_numpy(float),
            "opp_ga_l10": m["opp_ga_l10"].to_numpy(float),
            "opp_goalie_sv_pct_l10": m["opp_goalie_sv_pct_l10"].to_numpy(float),
            "inj_covered": np.zeros(n, dtype=float),
            "own_inj_listed": np.zeros(n, dtype=float),
            "own_inj_q_or_worse": np.zeros(n, dtype=float),
            "team_out_count": np.zeros(n, dtype=float),
            "team_q_count": np.zeros(n, dtype=float),
            "team_missing_min_l10": np.zeros(n, dtype=float),
            "inj_report_id": pd.Series([None] * n, index=panel_df.index, dtype="object"),
            "inj_asof_utc": pd.Series(pd.NaT, index=panel_df.index, dtype="datetime64[ns, UTC]"),
            "inj_min_asof_utc": pd.Series(pd.NaT, index=panel_df.index, dtype="datetime64[ns, UTC]"),
            "prior_boxscore_last_date": np.where(
                m["last_g_dt"].notna(),
                m["last_g_dt"].dt.strftime("%Y-%m-%d"),
                None,
            ),
            "prior_boxscore_tip_utc": pd.to_datetime(m["prior_boxscore_tip_utc"].to_numpy(), utc=True),
            "prior_boxscore_end_utc": pd.to_datetime(m["prior_boxscore_end_utc"].to_numpy(), utc=True),
        },
        index=panel_df.index,
    )
