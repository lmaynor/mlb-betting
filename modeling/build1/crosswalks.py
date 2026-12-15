"""Deliverable 3: Deterministic, fail-closed player crosswalks + >=95% main-line coverage audit.

Maps BettingPros `player_id` to:
  - NBA: ESPN `athlete_id` (via NBA/hoopr/player_boxscores + NBA/players_xwalk.csv)
  - NHL: NHL `player_id` (via NHL/skater_boxscores_master.csv + goalie + players_master.csv)

Never joins on BettingPros `team` column (dropped on read). Game matching uses
`date` (+-1 day UTC/ET tolerance) + canonical `(away, home)` event teams.
Enforces strict 1-to-1 consensus across appearances and fails closed on ambiguity.
"""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from mlb_core.data.player_names import PlayerResolver, norm_name
from nba.teams import team_code as nba_team_code
from nhl.props.history import canon_team as nhl_canon_team
from modeling.build1.book_dedup import is_reference_quote_mask
from modeling.build1.library_io import (
    BUILD1_SERIES,
    GLITCH_ODDS_FLOOR,
    MAX_TWO_WAY_HOLD,
    PLACEHOLDER_HIGH,
    PLACEHOLDER_LOW,
    load_nba_outside_assets,
    load_nhl_outside_assets,
    load_series,
)

MIN_CROSSWALK_COVERAGE = 0.95
PREGAME_GRACE_MIN = 5.0
BP_NBA_TEAM_FIX = {
    "PHO": "PHX",
    "NOR": "NOP",
    "UTH": "UTA",
    "BRK": "BKN",
    "CHO": "CHA",
}


def canon_nba_team(code, _date=None) -> str:
    s = str(code or "").strip()
    if not s:
        return s
    up = s.upper()
    if up in BP_NBA_TEAM_FIX:
        return BP_NBA_TEAM_FIX[up]
    return nba_team_code(s) or up


def _clean_date_str(s: pd.Series) -> pd.Series:
    return s.astype(str).str[:10]


def _match_games_by_date_teams(
    events_df: pd.DataFrame,
    games_df: pd.DataFrame,
    canon_fn,
) -> pd.DataFrame:
    """Match BettingPros events (`event_id`, `date`, `away`, `home`) to league games.

    Tries exact ET date first, then +-1 day (only accepting unique matches).
    """
    ev = events_df[["event_id", "date", "away", "home"]].drop_duplicates("event_id").copy()
    ev["bp_date"] = _clean_date_str(ev["date"])
    ev["away_c"] = [canon_fn(t, d) for t, d in zip(ev["away"], ev["bp_date"])]
    ev["home_c"] = [canon_fn(t, d) for t, d in zip(ev["home"], ev["bp_date"])]

    g = games_df[["game_id", "game_date", "away_abbr", "home_abbr"]].drop_duplicates("game_id").copy()
    g["g_date"] = _clean_date_str(g["game_date"])
    g["away_c"] = [canon_fn(t, d) for t, d in zip(g["away_abbr"], g["g_date"])]
    g["home_c"] = [canon_fn(t, d) for t, d in zip(g["home_abbr"], g["g_date"])]
    # Keep deterministic first if duplicate team pair same date (e.g. doubleheaders don't occur in NBA/NHL)
    g_exact = g.drop_duplicates(["g_date", "away_c", "home_c"], keep="first")

    m0 = ev.merge(
        g_exact[["game_id", "g_date", "away_c", "home_c"]],
        left_on=["bp_date", "away_c", "home_c"],
        right_on=["g_date", "away_c", "home_c"],
        how="left",
    )
    m0["match_offset_days"] = np.where(m0["game_id"].notna(), 0, np.nan)

    miss = m0["game_id"].isna()
    if miss.any():
        cands = []
        base = m0.loc[miss, ["event_id", "bp_date", "away_c", "home_c"]].copy()
        dt_base = pd.to_datetime(base["bp_date"])
        for off in (-1, 1):
            t = base.copy()
            t["try_date"] = (dt_base + pd.Timedelta(days=off)).dt.strftime("%Y-%m-%d")
            hit = t.merge(
                g_exact[["game_id", "g_date", "away_c", "home_c"]],
                left_on=["try_date", "away_c", "home_c"],
                right_on=["g_date", "away_c", "home_c"],
                how="inner",
            )
            hit["match_offset_days"] = off
            cands.append(hit[["event_id", "game_id", "g_date", "match_offset_days"]])
        if cands:
            alt = pd.concat(cands, ignore_index=True)
            # Fail closed if both -1 and +1 matched
            alt = alt[~alt["event_id"].duplicated(keep=False)]
            alt_map = alt.set_index("event_id")
            idx_hit = m0["event_id"].isin(alt_map.index)
            eids = m0.loc[idx_hit, "event_id"]
            m0.loc[idx_hit, "game_id"] = eids.map(alt_map["game_id"]).to_numpy()
            m0.loc[idx_hit, "g_date"] = eids.map(alt_map["g_date"]).to_numpy()
            m0.loc[idx_hit, "match_offset_days"] = eids.map(alt_map["match_offset_days"]).to_numpy()

    return m0[["event_id", "bp_date", "away_c", "home_c", "game_id", "g_date", "match_offset_days"]]


def _resolve_bp_players_deterministic(
    bp_obs: pd.DataFrame,
    game_matches: pd.DataFrame,
    roster_by_game: dict[int, list[dict]],
    global_players: list[dict],
) -> pd.DataFrame:
    """Resolve BettingPros `player_id` -> native id deterministically & 1-to-1 fail-closed."""
    obs = bp_obs[["player_id", "player", "event_id"]].drop_duplicates().copy()
    obs["bp_player_id"] = pd.to_numeric(obs["player_id"], errors="coerce")
    obs = obs[obs["bp_player_id"].notna()].copy()
    obs["bp_player_id"] = obs["bp_player_id"].astype(int)
    obs = obs.merge(game_matches[["event_id", "game_id", "away_c", "home_c"]], on="event_id", how="left")

    game_resolvers: dict[int, PlayerResolver] = {}
    global_res = PlayerResolver(global_players)

    votes: dict[int, Counter] = defaultdict(Counter)
    how_votes: dict[int, Counter] = defaultdict(Counter)
    bp_names: dict[int, Counter] = defaultdict(Counter)

    for r in obs.itertuples(index=False):
        bpid = int(r.bp_player_id)
        pname = str(r.player)
        bp_names[bpid][pname] += 1
        gid = r.game_id
        pid = None
        how = "unknown"
        if pd.notna(gid):
            igid = int(gid)
            if igid not in game_resolvers and igid in roster_by_game:
                game_resolvers[igid] = PlayerResolver(roster_by_game[igid])
            if igid in game_resolvers:
                pid, how = game_resolvers[igid].resolve(pname, within=[r.away_c, r.home_c])
        if pid is not None:
            votes[bpid][int(pid)] += 1
            how_votes[bpid][f"game:{how}"] += 1

    # Fallback ONLY for bp_player_ids with 0 game-level hits: unambiguous global exact/compat
    all_bpids = sorted(bp_names.keys())
    for bpid in all_bpids:
        if votes[bpid]:
            continue
        top_name = bp_names[bpid].most_common(1)[0][0]
        pid, how = global_res.resolve(top_name)
        if pid is not None:
            votes[bpid][int(pid)] += 1
            how_votes[bpid][f"global:{how}"] += 1

    records = []
    for bpid in all_bpids:
        top_name = bp_names[bpid].most_common(1)[0][0]
        c = votes[bpid]
        if not c:
            records.append(
                {
                    "bp_player_id": bpid,
                    "bp_name": top_name,
                    "native_id": pd.NA,
                    "status": "unresolved",
                    "n_votes": 0,
                    "n_distinct_candidates": 0,
                    "how": "unresolved",
                }
            )
            continue
        if len(c) > 1:
            # Fail closed on conflicting native ids for the same bp_player_id
            records.append(
                {
                    "bp_player_id": bpid,
                    "bp_name": top_name,
                    "native_id": pd.NA,
                    "status": "ambiguous_bp_split",
                    "n_votes": int(sum(c.values())),
                    "n_distinct_candidates": int(len(c)),
                    "how": str(dict(c)),
                }
            )
            continue
        nid, nv = c.most_common(1)[0]
        top_how = how_votes[bpid].most_common(1)[0][0]
        records.append(
            {
                "bp_player_id": bpid,
                "bp_name": top_name,
                "native_id": int(nid),
                "status": "ok",
                "n_votes": int(nv),
                "n_distinct_candidates": 1,
                "how": top_how,
            }
        )

    xw = pd.DataFrame(records)
    xw["native_id"] = pd.array(xw["native_id"], dtype="Int64")

    # Enforce strict 1-to-1: if two distinct bp_player_ids claim the same native_id,
    # check if they are true distinct BP ids colliding or fail closed
    ok = xw["status"] == "ok"
    dup_native = xw[ok].duplicated("native_id", keep=False)
    if dup_native.any():
        bad_idx = xw[ok][dup_native].index
        xw.loc[bad_idx, "status"] = "ambiguous_native_collision"
        xw.loc[bad_idx, "native_id"] = pd.NA
    return xw.sort_values("bp_player_id").reset_index(drop=True)


def build_nba_crosswalk(
    bp_frames: list[pd.DataFrame],
    nba_assets: dict[str, pd.DataFrame],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build BettingPros player_id -> ESPN athlete_id crosswalk for NBA."""
    pb = nba_assets["player_boxscores"]
    xw_espn = nba_assets["players_xwalk"]

    # Build NBA games table from hoopR player_boxscores (regular, playoff, play-in)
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

    ev_all = pd.concat([d[["event_id", "date", "away", "home"]].drop_duplicates("event_id") for d in bp_frames], ignore_index=True)
    game_matches = _match_games_by_date_teams(ev_all, games_df, canon_nba_team)

    # Roster per game (includes DNPs because hoopR logs DNPs in player_boxscores!)
    pb_roster = pb_real[["game_id", "athlete_id", "athlete_display_name", "team_c"]].drop_duplicates(
        ["game_id", "athlete_id"]
    )
    roster_by_game: dict[int, list[dict]] = {}
    for gid, g in pb_roster.groupby("game_id", sort=False):
        roster_by_game[int(gid)] = [
            {"player_id": int(a), "full_name": str(n), "team": str(t)}
            for a, n, t in zip(g["athlete_id"], g["athlete_display_name"], g["team_c"])
        ]

    # Global fallback: unique (athlete_id, name) from hoopR + players_xwalk
    g1 = pb_roster[["athlete_id", "athlete_display_name"]].rename(
        columns={"athlete_id": "player_id", "athlete_display_name": "full_name"}
    )
    g2 = xw_espn[["espn_id", "full_name"]].rename(columns={"espn_id": "player_id"})
    g_all = pd.concat([g1, g2], ignore_index=True).dropna().drop_duplicates(["player_id", "full_name"])
    # Drop any normalized name shared by >= 2 distinct ids for global fallback
    g_all["nn"] = g_all["full_name"].map(norm_name)
    id_counts = g_all.groupby("nn")["player_id"].nunique()
    uniq_names = set(id_counts[id_counts == 1].index)
    g_uniq = g_all[g_all["nn"].isin(uniq_names)]
    global_players = [
        {"player_id": int(p), "full_name": str(n)} for p, n in zip(g_uniq["player_id"], g_uniq["full_name"])
    ]

    bp_obs = pd.concat([d[["player_id", "player", "event_id"]].drop_duplicates() for d in bp_frames], ignore_index=True)
    xw = _resolve_bp_players_deterministic(bp_obs, game_matches, roster_by_game, global_players)
    xw = xw.rename(columns={"native_id": "espn_id"})
    return xw, game_matches


def build_nhl_crosswalk(
    bp_frames: list[pd.DataFrame],
    nhl_assets: dict[str, pd.DataFrame],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build BettingPros player_id -> NHL player_id crosswalk for NHL."""
    games = nhl_assets["games"]
    skaters = nhl_assets["skaters"]
    goalies = nhl_assets["goalies"]
    players = nhl_assets["players"]

    games_real = games[games["game_type"].isin([2, 3])][["game_id", "date", "away_abbr", "home_abbr"]].rename(
        columns={"date": "game_date"}
    )
    ev_all = pd.concat([d[["event_id", "date", "away", "home"]].drop_duplicates("event_id") for d in bp_frames], ignore_index=True)
    game_matches = _match_games_by_date_teams(ev_all, games_real, nhl_canon_team)

    g_dates = games_real.set_index("game_id")["game_date"].to_dict()
    sk = skaters[["game_id", "player_id", "name", "team_abbr"]].dropna(subset=["game_id", "player_id", "name"]).copy()
    gl = goalies[["game_id", "player_id", "name", "team_abbr"]].dropna(subset=["game_id", "player_id", "name"]).copy()
    both = pd.concat([sk, gl], ignore_index=True).drop_duplicates(["game_id", "player_id"])
    both["g_date"] = both["game_id"].map(g_dates).astype(str)
    both["team_c"] = [nhl_canon_team(t, d) for t, d in zip(both["team_abbr"], both["g_date"])]

    roster_by_game: dict[int, list[dict]] = {}
    for gid, g in both.groupby("game_id", sort=False):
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

    bp_obs = pd.concat([d[["player_id", "player", "event_id"]].drop_duplicates() for d in bp_frames], ignore_index=True)
    xw = _resolve_bp_players_deterministic(bp_obs, game_matches, roster_by_game, global_players)
    xw = xw.rename(columns={"native_id": "nhl_player_id"})
    return xw, game_matches


def measure_main_line_coverage(
    df: pd.DataFrame,
    series: str,
    game_matches: pd.DataFrame,
    crosswalk: pd.DataFrame,
    native_id_col: str,
    played_keys: set[tuple[int, int]],
    all_box_keys: set[tuple[int, int]],
    grace_min: float = PREGAME_GRACE_MIN,
    min_coverage: float = MIN_CROSSWALK_COVERAGE,
) -> dict:
    """Measure deterministic main-line join coverage on clean pre-game reference quotes."""
    # Filter to valid reference non-open quotes within grace and placeholder bounds (non-preseason)
    ref_mask = is_reference_quote_mask(df)
    d = df[ref_mask].copy()
    if "season_type" in d.columns:
        d = d[d["season_type"].astype(str).str.upper() != "PRE"]
    d["odds"] = pd.to_numeric(d["odds"], errors="coerce")
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d = d[d["odds"].notna() & d["line"].notna()]
    d = d[(d["odds"] > PLACEHOLDER_LOW) & (d["odds"] < PLACEHOLDER_HIGH)]
    d = d[d["odds"].abs() >= 100]

    sched = pd.to_datetime(d["scheduled"], utc=True, errors="coerce", format="mixed")
    upd = pd.to_datetime(d["updated"], utc=True, errors="coerce", format="mixed")
    late = upd.notna() & sched.notna() & (((upd - sched).dt.total_seconds() / 60.0) > grace_min)
    d = d[~late]

    # Unique (event_id, player_id) with >= 1 valid two-sided reference quote (or is_main)
    if "is_main" in d.columns and d["is_main"].notna().any():
        d_main = d[d["is_main"].astype("boolean").fillna(True).astype(bool)]
    else:
        d_main = d

    offers = d_main[["event_id", "player_id", "player", "date"]].drop_duplicates(["event_id", "player_id"]).copy()
    offers["bp_player_id"] = pd.to_numeric(offers["player_id"], errors="coerce").astype("Int64")

    gm_map = game_matches.set_index("event_id")["game_id"].to_dict()
    xw_ok = crosswalk[crosswalk["status"] == "ok"].set_index("bp_player_id")[native_id_col].to_dict()

    offers["game_id"] = offers["event_id"].map(gm_map)
    offers["native_id"] = offers["bp_player_id"].map(xw_ok)

    n_total = len(offers)
    has_game = offers["game_id"].notna()
    has_player = offers["native_id"].notna()
    has_both = has_game & has_player

    n_game_matched = int(has_game.sum())
    n_player_xwalk = int(has_player.sum())
    n_both = int(has_both.sum())

    in_box = [
        (int(g), int(p)) in all_box_keys if ok else False
        for ok, g, p in zip(has_both, offers["game_id"], offers["native_id"])
    ]
    played = [
        (int(g), int(p)) in played_keys if ok else False
        for ok, g, p in zip(has_both, offers["game_id"], offers["native_id"])
    ]

    cov_player_total = n_player_xwalk / max(n_total, 1)
    cov_both_total = n_both / max(n_total, 1)
    cov_both_of_game_matched = n_both / max(n_game_matched, 1)
    passed = cov_both_total >= min_coverage

    return {
        "series": series,
        "n_main_offers": int(n_total),
        "n_game_matched": int(n_game_matched),
        "n_player_crosswalked": int(n_player_xwalk),
        "n_game_and_player_matched": int(n_both),
        "n_in_boxscore_incl_dnp": int(sum(in_box)),
        "n_played_with_outcome": int(sum(played)),
        "game_match_rate": round(n_game_matched / max(n_total, 1), 6),
        "player_crosswalk_rate": round(cov_player_total, 6),
        "joint_coverage_rate": round(cov_both_total, 6),
        "player_rate_within_matched_games": round(cov_both_of_game_matched, 6),
        "coverage_bar": min_coverage,
        "passes_bar": bool(passed),
        "status": "PASS" if passed else "FAIL_CLOSED",
    }


def run_crosswalks(
    out_dir: Path | None = None,
    cache_dir: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    cols = [
        "date", "event_id", "scheduled", "season_type", "away", "home", "player_id", "player",
        "line", "side", "book_id", "book", "book_kind", "odds", "is_main", "is_open", "updated",
    ]
    nba_pts = load_series("nba/props/points", cache_dir=cache_dir, columns=cols)
    nba_reb = load_series("nba/props/rebounds", cache_dir=cache_dir, columns=cols)
    nba_assets = load_nba_outside_assets(cache_dir=cache_dir)
    nba_xw, nba_gm = build_nba_crosswalk([nba_pts, nba_reb], nba_assets)

    pb = nba_assets["player_boxscores"]
    pb_valid = pb[pb["season_type"].isin([2, 3, 5]) & pb["athlete_id"].notna() & pb["game_id"].notna()]
    nba_all_keys = set(zip(pb_valid["game_id"].astype(int), pb_valid["athlete_id"].astype(int)))
    pb_played = pb_valid[(~pb_valid["did_not_play"].fillna(False).astype(bool)) & pb_valid["minutes"].notna()]
    nba_played_keys = set(zip(pb_played["game_id"].astype(int), pb_played["athlete_id"].astype(int)))

    cov = {
        "nba/props/points": measure_main_line_coverage(
            nba_pts, "nba/props/points", nba_gm, nba_xw, "espn_id", nba_played_keys, nba_all_keys
        ),
        "nba/props/rebounds": measure_main_line_coverage(
            nba_reb, "nba/props/rebounds", nba_gm, nba_xw, "espn_id", nba_played_keys, nba_all_keys
        ),
    }
    del nba_pts, nba_reb, nba_assets, pb, pb_valid, pb_played

    nhl_sog = load_series("nhl/props/shots", cache_dir=cache_dir, columns=cols)
    nhl_ast = load_series("nhl/props/assists", cache_dir=cache_dir, columns=cols)
    nhl_assets = load_nhl_outside_assets(cache_dir=cache_dir)
    nhl_xw, nhl_gm = build_nhl_crosswalk([nhl_sog, nhl_ast], nhl_assets)

    sk = nhl_assets["skaters"]
    sk_valid = sk[sk["game_id"].notna() & sk["player_id"].notna()]
    nhl_all_keys = set(zip(sk_valid["game_id"].astype(int), sk_valid["player_id"].astype(int)))
    sk_played = sk_valid[sk_valid["played"].fillna(True).astype(bool)] if "played" in sk_valid.columns else sk_valid
    nhl_played_keys = set(zip(sk_played["game_id"].astype(int), sk_played["player_id"].astype(int)))

    cov["nhl/props/shots"] = measure_main_line_coverage(
        nhl_sog, "nhl/props/shots", nhl_gm, nhl_xw, "nhl_player_id", nhl_played_keys, nhl_all_keys
    )
    cov["nhl/props/assists"] = measure_main_line_coverage(
        nhl_ast, "nhl/props/assists", nhl_gm, nhl_xw, "nhl_player_id", nhl_played_keys, nhl_all_keys
    )
    del nhl_sog, nhl_ast, nhl_assets, sk, sk_valid, sk_played

    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        nba_xw.to_csv(out_dir / "crosswalk_nba.csv", index=False)
        nhl_xw.to_csv(out_dir / "crosswalk_nhl.csv", index=False)
        nba_gm.to_csv(out_dir / "game_matches_nba.csv", index=False)
        nhl_gm.to_csv(out_dir / "game_matches_nhl.csv", index=False)
        (out_dir / "crosswalk_coverage.json").write_text(json.dumps(cov, indent=2) + "\n", encoding="utf-8")

    return nba_xw, nhl_xw, cov
