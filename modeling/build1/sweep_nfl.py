"""NFL outside asset loader, fail-closed GSIS crosswalk, open-as-of PIT features, and prop runner."""
from __future__ import annotations

import gc
import os
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from mlb_core.data.player_names import PlayerResolver, norm_name
from mlb_core.eval.garble import garble_columns, prediction_diff, summarize as garble_summarize
from modeling.build1.crosswalks import MIN_CROSSWALK_COVERAGE, PREGAME_GRACE_MIN, _match_games_by_date_teams
from modeling.build1.datasets import CLIP, assert_open_asof_discipline
from modeling.build1.library_io import (
    DEFAULT_CACHE_DIR,
    MAX_TWO_WAY_HOLD,
    PLACEHOLDER_HIGH,
    PLACEHOLDER_LOW,
    cache_gcs_blob,
    ensure_adc_env,
    load_series,
)
from modeling.build1.book_dedup import is_reference_quote_mask
from modeling.build1.models import (
    NFL_INJURY_BASE_FEATURES,
    NFL_INJURY_QB_FEATURES,
    SHARED_OPEN_FEATURES,
)
from modeling.build1.sweep_panels import (
    build_generic_open_close_panels,
    check_panel_adequacy,
    fit_predict_walkforward_generic,
    grade_and_gate_fold,
    infer_market_kind,
)
from nfl.data.keys import ev_code

NFL_SEASONS = (2021, 2022, 2023, 2024, 2025, 2026)
NFL_BOXSCORE_DURATION_HOURS = 3.5

NFL_QB_STATUS_FAMILIES = frozenset({
    "nfl/props/receiving-yards",
    "nfl/props/receptions",
    "nfl/props/rushing-attempts",
    "nfl/props/rushing-yards",
})

NFL_TESTED_PROP_SERIES = (
    "nfl/props/interceptions",
    "nfl/props/passing-attempts",
    "nfl/props/passing-completions",
    "nfl/props/passing-touchdowns",
    "nfl/props/passing-yards",
    "nfl/props/receiving-yards",
    "nfl/props/receptions",
    "nfl/props/rushing-attempts",
    "nfl/props/rushing-yards",
)

NFL_PROP_SPEC = {
    "nfl/props/passing-yards": {"cols": ("passing_yards",), "usage": "attempts"},
    "nfl/props/passing-touchdowns": {"cols": ("passing_tds",), "usage": "attempts"},
    "nfl/props/passing-attempts": {"cols": ("attempts",), "usage": "attempts"},
    "nfl/props/passing-completions": {"cols": ("completions",), "usage": "attempts"},
    "nfl/props/interceptions": {"cols": ("passing_interceptions",), "usage": "attempts"},
    "nfl/props/rushing-yards": {"cols": ("rushing_yards",), "usage": "carries"},
    "nfl/props/rushing-attempts": {"cols": ("carries",), "usage": "carries"},
    "nfl/props/receiving-yards": {"cols": ("receiving_yards",), "usage": "targets"},
    "nfl/props/receptions": {"cols": ("receptions",), "usage": "targets"},
    "nfl/props/rushing-receiving-yards": {"cols": ("rushing_yards", "receiving_yards"), "usage": "touches"},
}


def canon_nfl_team(code, _date=None) -> str:
    c = ev_code(str(code or ""))
    return c or str(code or "").strip().upper()


def load_nfl_outside_assets(
    seasons: tuple[int, ...] = NFL_SEASONS,
    cache_dir: Path = DEFAULT_CACHE_DIR,
) -> dict[str, pd.DataFrame]:
    """Load and locally cache nflverse schedules, players, player_stats, snap_counts, and injuries."""
    ensure_adc_env()
    os.environ.setdefault("GOOGLE_CLOUD_PROJECT", "concrete-crow-445205-m4")
    sched_p = cache_gcs_blob("NFL/nflverse/schedules/schedules.parquet", cache_dir)
    pl_p = cache_gcs_blob("NFL/nflverse/players/players.parquet", cache_dir)

    ps_frames = []
    sc_frames = []
    inj_frames = []
    for s in seasons:
        p_ps = cache_gcs_blob(f"NFL/nflverse/player_stats/player_stats_{s}.parquet", cache_dir)
        ps_frames.append(pd.read_parquet(p_ps))
        try:
            p_sc = cache_gcs_blob(f"NFL/nflverse/snap_counts/snap_counts_{s}.parquet", cache_dir)
            sc_frames.append(pd.read_parquet(p_sc))
        except Exception:
            pass
        try:
            p_inj = cache_gcs_blob(f"NFL/nflverse/injuries/injuries_{s}.parquet", cache_dir)
            df_inj = pd.read_parquet(p_inj)
            if "date_modified" not in df_inj.columns:
                df_inj["date_modified"] = pd.NaT
            inj_frames.append(df_inj)
        except Exception:
            pass

    sched = pd.read_parquet(sched_p)
    players = pd.read_parquet(pl_p)
    ps = pd.concat(ps_frames, ignore_index=True)
    sc = pd.concat(sc_frames, ignore_index=True) if sc_frames else pd.DataFrame()
    inj = pd.concat(inj_frames, ignore_index=True) if inj_frames else pd.DataFrame()
    return {"schedules": sched, "players": players, "player_stats": ps, "snap_counts": sc, "injuries": inj}


def _parse_nfl_kickoff_utc(schedules: pd.DataFrame) -> pd.Series:
    """Convert nflverse ET gameday + gametime into UTC timestamps."""
    gd = schedules["gameday"].astype(str).str[:10]
    gt = schedules["gametime"].fillna("13:00").astype(str).str.strip()
    gt = np.where(gt.str.len() == 5, gt, "13:00")
    naive = pd.to_datetime(gd + " " + gt, errors="coerce")
    return naive.dt.tz_localize(ZoneInfo("America/New_York"), ambiguous="NaT", nonexistent="shift_forward").dt.tz_convert("UTC")


def build_nfl_crosswalk(
    bp_frames: list[pd.DataFrame],
    nfl_assets: dict[str, pd.DataFrame],
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Deterministic fail-closed NFL crosswalk: BettingPros player_id -> nflverse gsis_id (str)."""
    sched = nfl_assets["schedules"]
    ps = nfl_assets["player_stats"]
    sc = nfl_assets["snap_counts"]
    players = nfl_assets["players"]

    s_sub = sched[sched["season"].isin(NFL_SEASONS)][
        ["game_id", "gameday", "away_team", "home_team", "season", "week", "game_type"]
    ].drop_duplicates("game_id").copy()
    s_sub = s_sub.rename(columns={"gameday": "game_date", "away_team": "away_abbr", "home_team": "home_abbr"})

    ev_all = pd.concat([d[["event_id", "date", "away", "home"]].drop_duplicates("event_id") for d in bp_frames], ignore_index=True)
    ev_all = ev_all.drop_duplicates("event_id")
    game_matches = _match_games_by_date_teams(ev_all, s_sub, canon_nfl_team)

    # Map gsis_id <-> integer surrogate id so PlayerResolver can operate deterministically
    pfr_to_gsis = (
        players[["pfr_id", "gsis_id"]]
        .dropna()
        .drop_duplicates("pfr_id")
        .set_index("pfr_id")["gsis_id"]
        .to_dict()
    )
    all_gsis = sorted(set(players["gsis_id"].dropna().astype(str)) | set(ps["player_id"].dropna().astype(str)))
    gsis_to_int = {g: i + 1 for i, g in enumerate(all_gsis)}
    int_to_gsis = {i + 1: g for i, g in enumerate(all_gsis)}

    # Build per-game rosters from player_stats + snap_counts
    ps_r = ps[["game_id", "player_id", "player_display_name", "team"]].dropna(subset=["game_id", "player_id", "player_display_name"]).copy()
    ps_r["gsis_id"] = ps_r["player_id"].astype(str)
    ps_r["full_name"] = ps_r["player_display_name"].astype(str)
    ps_r["team_c"] = ps_r["team"].map(canon_nfl_team)

    parts = [ps_r[["game_id", "gsis_id", "full_name", "team_c"]]]
    if len(sc):
        sc_r = sc[["game_id", "pfr_player_id", "player", "team"]].dropna(subset=["game_id", "pfr_player_id", "player"]).copy()
        sc_r["gsis_id"] = sc_r["pfr_player_id"].map(pfr_to_gsis)
        sc_r = sc_r[sc_r["gsis_id"].notna()].copy()
        sc_r["full_name"] = sc_r["player"].astype(str)
        sc_r["team_c"] = sc_r["team"].map(canon_nfl_team)
        parts.append(sc_r[["game_id", "gsis_id", "full_name", "team_c"]])

    comb_r = pd.concat(parts, ignore_index=True).drop_duplicates(["game_id", "gsis_id"])
    roster_by_game: dict[str, list[dict]] = {}
    for gid, g in comb_r.groupby("game_id", sort=False):
        roster_by_game[str(gid)] = [
            {"player_id": gsis_to_int[gs], "full_name": str(n), "team": str(t)}
            for gs, n, t in zip(g["gsis_id"], g["full_name"], g["team_c"])
            if gs in gsis_to_int
        ]

    # Global fallback for unique names
    g_all = players[["gsis_id", "display_name"]].dropna().drop_duplicates(["gsis_id", "display_name"]).copy()
    g_all["nn"] = g_all["display_name"].map(norm_name)
    id_cnt = g_all.groupby("nn")["gsis_id"].nunique()
    uniq_nn = set(id_cnt[id_cnt == 1].index)
    g_uniq = g_all[g_all["nn"].isin(uniq_nn)]
    global_res = PlayerResolver([
        {"player_id": gsis_to_int[g], "full_name": str(n)}
        for g, n in zip(g_uniq["gsis_id"], g_uniq["display_name"])
        if g in gsis_to_int
    ])

    bp_obs = pd.concat([d[["player_id", "player", "event_id"]].drop_duplicates() for d in bp_frames], ignore_index=True)
    bp_obs["bp_player_id"] = pd.to_numeric(bp_obs["player_id"], errors="coerce")
    bp_obs = bp_obs[bp_obs["bp_player_id"].notna()].copy()
    bp_obs["bp_player_id"] = bp_obs["bp_player_id"].astype(int)
    bp_obs = bp_obs.merge(game_matches[["event_id", "game_id", "away_c", "home_c"]], on="event_id", how="left")

    from collections import Counter, defaultdict
    votes: dict[int, Counter] = defaultdict(Counter)
    how_votes: dict[int, Counter] = defaultdict(Counter)
    bp_names: dict[int, Counter] = defaultdict(Counter)
    game_resolvers: dict[str, PlayerResolver] = {}

    for r in bp_obs.itertuples(index=False):
        bpid = int(r.bp_player_id)
        pname = str(r.player)
        bp_names[bpid][pname] += 1
        gid = r.game_id
        pid = None
        how = "unknown"
        if pd.notna(gid):
            sgid = str(gid)
            if sgid not in game_resolvers and sgid in roster_by_game:
                game_resolvers[sgid] = PlayerResolver(roster_by_game[sgid])
            if sgid in game_resolvers:
                pid, how = game_resolvers[sgid].resolve(pname, within=[r.away_c, r.home_c])
        if pid is not None:
            votes[bpid][int(pid)] += 1
            how_votes[bpid][f"game:{how}"] += 1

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
            records.append({"bp_player_id": bpid, "bp_name": top_name, "gsis_id": None, "status": "unresolved", "n_votes": 0, "how": "unresolved"})
            continue
        if len(c) > 1:
            records.append({"bp_player_id": bpid, "bp_name": top_name, "gsis_id": None, "status": "ambiguous_bp_split", "n_votes": int(sum(c.values())), "how": str(dict(c))})
            continue
        nid, nv = c.most_common(1)[0]
        records.append({"bp_player_id": bpid, "bp_name": top_name, "gsis_id": int_to_gsis[nid], "status": "ok", "n_votes": int(nv), "how": how_votes[bpid].most_common(1)[0][0]})

    xw = pd.DataFrame(records)
    ok = xw["status"] == "ok"
    dup_nat = xw[ok].duplicated("gsis_id", keep=False)
    if dup_nat.any():
        bad_idx = xw[ok][dup_nat].index
        xw.loc[bad_idx, "status"] = "ambiguous_native_collision"
        xw.loc[bad_idx, "gsis_id"] = None
    return xw.sort_values("bp_player_id").reset_index(drop=True), game_matches


def measure_nfl_main_line_coverage(
    df: pd.DataFrame,
    series: str,
    game_matches: pd.DataFrame,
    crosswalk: pd.DataFrame,
    played_keys: set[tuple[str, str]],
    grace_min: float = PREGAME_GRACE_MIN,
    min_coverage: float = MIN_CROSSWALK_COVERAGE,
) -> dict:
    """Measure deterministic main-line join coverage on clean NFL reference quotes."""
    ref_mask = is_reference_quote_mask(df)
    d = df[ref_mask].copy()
    if "season_type" in d.columns:
        d = d[d["season_type"].astype(str).str.upper() != "PRE"]
    d["odds"] = pd.to_numeric(d["odds"], errors="coerce")
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    d = d[d["odds"].notna() & d["line"].notna()]
    d = d[(d["odds"] > PLACEHOLDER_LOW) & (d["odds"] < PLACEHOLDER_HIGH) & (d["odds"].abs() >= 100)]

    sched = pd.to_datetime(d["scheduled"], utc=True, errors="coerce", format="mixed")
    upd = pd.to_datetime(d["updated"], utc=True, errors="coerce", format="mixed")
    late = upd.notna() & sched.notna() & (((upd - sched).dt.total_seconds() / 60.0) > grace_min)
    d = d[~late]
    if "is_main" in d.columns and d["is_main"].notna().any():
        d_main = d[d["is_main"].astype("boolean").fillna(True).astype(bool)]
    else:
        d_main = d

    offers = d_main[["event_id", "player_id", "player", "date"]].drop_duplicates(["event_id", "player_id"]).copy()
    offers["bp_player_id"] = pd.to_numeric(offers["player_id"], errors="coerce").astype("Int64")
    gm_map = game_matches.set_index("event_id")["game_id"].to_dict()
    xw_ok = crosswalk[crosswalk["status"] == "ok"].set_index("bp_player_id")["gsis_id"].to_dict()
    offers["game_id"] = offers["event_id"].map(gm_map)
    offers["gsis_id"] = offers["bp_player_id"].map(xw_ok)

    n_total = len(offers)
    has_game = offers["game_id"].notna()
    has_player = offers["gsis_id"].notna()
    has_both = has_game & has_player
    n_game = int(has_game.sum())
    n_player = int(has_player.sum())
    n_both = int(has_both.sum())
    played = [
        (str(g), str(p)) in played_keys if ok else False
        for ok, g, p in zip(has_both, offers["game_id"], offers["gsis_id"])
    ]
    cov_both = n_both / max(n_total, 1)
    return {
        "series": series,
        "n_main_offers": int(n_total),
        "n_game_matched": n_game,
        "n_player_crosswalked": n_player,
        "n_game_and_player_matched": n_both,
        "n_played_with_outcome": int(sum(played)),
        "game_match_rate": round(n_game / max(n_total, 1), 6),
        "player_crosswalk_rate": round(n_player / max(n_total, 1), 6),
        "joint_coverage_rate": round(cov_both, 6),
        "coverage_bar": min_coverage,
        "passes_bar": bool(cov_both >= min_coverage),
        "status": "PASS" if cov_both >= min_coverage else "FAIL_CLOSED",
    }


def _empty_nfl_injury_frame(index: pd.Index) -> pd.DataFrame:
    """Return all-zero no-report injury feature frame."""
    n = len(index)
    return pd.DataFrame(
        {
            "inj_covered": np.zeros(n, dtype=float),
            "own_inj_listed": np.zeros(n, dtype=float),
            "own_inj_q_or_worse": np.zeros(n, dtype=float),
            "own_prac_dnp_or_lp": np.zeros(n, dtype=float),
            "team_out_count": np.zeros(n, dtype=float),
            "team_q_count": np.zeros(n, dtype=float),
            "team_missing_min_l10": np.zeros(n, dtype=float),
            "qb_inj_q_or_worse": np.zeros(n, dtype=float),
            "qb_prac_dnp_or_lp": np.zeros(n, dtype=float),
            "inj_report_id": pd.Series([None] * n, index=index, dtype="object"),
            "inj_asof_utc": pd.Series(pd.NaT, index=index, dtype="datetime64[ns, UTC]"),
            "inj_min_asof_utc": pd.Series(pd.NaT, index=index, dtype="datetime64[ns, UTC]"),
        },
        index=index,
    )


def _nfl_injury_features(
    p_out: pd.DataFrame,
    logs: pd.DataFrame,
    sched: pd.DataFrame,
    ps: pd.DataFrame,
    sc: pd.DataFrame,
    pfr_to_gsis: dict[str, str],
    injuries: pd.DataFrame | None,
    op_ts: pd.Series,
    include_qb: bool,
) -> pd.DataFrame:
    """Strictly open-time PIT NFL injury features (team date_modified <= open_upd_utc).

    Seasons/weeks lacking valid `date_modified` (including 2025 and 2026, where nflverse
    dropped `date_modified`) receive the no-report state (`inj_covered=0`, all counts=0).
    """
    out = _empty_nfl_injury_frame(p_out.index)
    if len(p_out) == 0 or injuries is None or len(injuries) == 0 or "date_modified" not in injuries.columns:
        return out

    inj = injuries.copy()
    inj["dm_utc"] = pd.to_datetime(inj["date_modified"], utc=True, errors="coerce")
    inj["season_i"] = pd.to_numeric(inj["season"], errors="coerce")
    inj["week_i"] = pd.to_numeric(inj["week"], errors="coerce")
    inj = inj[inj["season_i"].notna() & inj["week_i"].notna() & inj["gsis_id"].notna()].copy()
    if len(inj) == 0:
        return out
    inj["season_i"] = inj["season_i"].astype(int)
    inj["week_i"] = inj["week_i"].astype(int)
    inj["team_c"] = inj["team"].map(canon_nfl_team)
    inj["gsis_id"] = inj["gsis_id"].astype(str)

    # A team-week report has a defensible as-of iff EVERY row in that (season, week, team_c) carries dm_utc.
    tw_stats = inj.groupby(["season_i", "week_i", "team_c"], as_index=False).agg(
        team_max_dm=("dm_utc", "max"),
        n_na=("dm_utc", lambda s: int(s.isna().sum())),
    )
    tw_valid = tw_stats[(tw_stats["n_na"] == 0) & tw_stats["team_max_dm"].notna()][
        ["season_i", "week_i", "team_c", "team_max_dm"]
    ].copy()
    if len(tw_valid) == 0:
        return out

    tw_map = tw_valid.set_index(["season_i", "week_i", "team_c"])["team_max_dm"].to_dict()

    # Keep only rows belonging to timestamped team-weeks; deduplicate intraday updates keeping latest dm_utc.
    inj_v = inj.merge(tw_valid[["season_i", "week_i", "team_c"]], on=["season_i", "week_i", "team_c"], how="inner")
    inj_v = (
        inj_v.sort_values(["season_i", "week_i", "team_c", "gsis_id", "dm_utc"], kind="mergesort")
        .drop_duplicates(["season_i", "week_i", "team_c", "gsis_id"], keep="last")
        .copy()
    )
    rs = inj_v["report_status"].fillna("").astype(str).str.strip().str.lower()
    ps_txt = inj_v["practice_status"].fillna("").astype(str).str.strip().str.lower()
    inj_v["is_out_d"] = rs.isin(["out", "doubtful"]).astype(float)
    inj_v["is_q"] = (rs == "questionable").astype(float)
    inj_v["is_q_or_worse"] = rs.isin(["questionable", "doubtful", "out"]).astype(float)
    inj_v["is_prac_dnp_lp"] = (ps_txt.str.startswith("did not") | ps_txt.str.startswith("limited")).astype(float)

    own_lookup = {
        (int(r.season_i), int(r.week_i), str(r.team_c), str(r.gsis_id)): (
            1.0,
            float(r.is_q_or_worse),
            float(r.is_prac_dnp_lp),
            float(r.is_out_d),
            float(r.is_q),
        )
        for r in inj_v.itertuples(index=False)
    }

    # Resolve row team_c strictly from played logs (with prior-game fallback for DNP rows matching game away/home).
    sched_meta = sched[["game_id", "season", "week", "away_c", "home_c"]].drop_duplicates("game_id")
    q = pd.DataFrame({
        "row_pos": np.arange(len(p_out)),
        "game_id": p_out["game_id"].astype(str).to_numpy(),
        "gsis_id": p_out["native_id"].astype(str).to_numpy(),
        "open_upd_utc": op_ts.to_numpy(),
    })
    q["open_upd_utc"] = pd.to_datetime(q["open_upd_utc"], utc=True)
    q["open_ns"] = q["open_upd_utc"].astype("int64")
    q = q.merge(sched_meta, on="game_id", how="left")
    q = q.merge(logs[["game_id", "gsis_id", "team_c"]].drop_duplicates(["game_id", "gsis_id"]), on=["game_id", "gsis_id"], how="left")

    miss_tm = q["team_c"].isna()
    if miss_tm.any() and len(logs):
        prior_tm = logs.dropna(subset=["pb_end_utc"])[["gsis_id", "pb_end_utc", "team_c"]].sort_values("pb_end_utc", kind="mergesort")
        q_miss = q[miss_tm].drop(columns=["team_c"]).sort_values("open_upd_utc", kind="mergesort")
        q_miss = pd.merge_asof(
            q_miss, prior_tm, left_on="open_upd_utc", right_on="pb_end_utc", by="gsis_id",
            allow_exact_matches=True, direction="backward",
        )
        valid_tm = (q_miss["team_c"] == q_miss["away_c"]) | (q_miss["team_c"] == q_miss["home_c"])
        q_miss.loc[~valid_tm, "team_c"] = None
        q_miss_ord = q_miss.sort_values("row_pos", kind="mergesort")
        q.loc[q_miss_ord["row_pos"].to_numpy(), "team_c"] = q_miss_ord["team_c"].to_numpy()

    # Evaluate coverage per row: team_max_dm <= open_upd_utc
    team_max_dms = []
    covered_mask = np.zeros(len(q), dtype=bool)
    for idx, r in enumerate(q.itertuples(index=False)):
        if pd.isna(r.season) or pd.isna(r.week) or pd.isna(r.team_c):
            team_max_dms.append(pd.NaT)
            continue
        dm = tw_map.get((int(r.season), int(r.week), str(r.team_c)))
        if dm is not None and dm <= r.open_upd_utc:
            covered_mask[idx] = True
            team_max_dms.append(dm)
        else:
            team_max_dms.append(pd.NaT)

    if not covered_mask.any():
        return out

    q["team_max_dm"] = pd.to_datetime(pd.Series(team_max_dms), utc=True)
    cov_q = q[covered_mask].copy()
    cov_q["season_i"] = cov_q["season"].astype(int)
    cov_q["week_i"] = cov_q["week"].astype(int)

    # Prior L10 offensive snaps strictly pb_end_utc <= open_upd_utc for Out/Doubtful teammates
    post_snaps = pd.DataFrame(columns=["gsis_id", "pb_end_utc", "snaps_l10_post"])
    if len(sc):
        sc_h = sc.copy()
        sc_h["gsis_id"] = sc_h["pfr_player_id"].map(pfr_to_gsis)
        sc_h["off_snaps"] = pd.to_numeric(sc_h["offense_snaps"], errors="coerce").fillna(0.0)
        sc_h = sc_h[sc_h["gsis_id"].notna()].merge(
            sched[["game_id", "g_dt", "pb_end_utc"]].drop_duplicates("game_id"), on="game_id", how="inner"
        )
        sc_h = sc_h.dropna(subset=["pb_end_utc"]).sort_values(["gsis_id", "pb_end_utc", "g_dt", "game_id"], kind="mergesort")
        if len(sc_h):
            sc_h["snaps_l10_post"] = sc_h.groupby("gsis_id", sort=False)["off_snaps"].transform(
                lambda s: s.rolling(10, min_periods=1).mean()
            )
            post_snaps = sc_h[["gsis_id", "pb_end_utc", "snaps_l10_post"]].sort_values("pb_end_utc", kind="mergesort")

    # Aggregate team counts and Out/D prior snaps per unique covered (season_i, week_i, team_c, open_ns)
    tw_queries = cov_q[["season_i", "week_i", "team_c", "open_ns", "open_upd_utc"]].drop_duplicates()
    lst_tw = tw_queries.merge(
        inj_v[inj_v["is_q_or_worse"] > 0][["season_i", "week_i", "team_c", "gsis_id", "is_out_d", "is_q"]],
        on=["season_i", "week_i", "team_c"],
        how="inner",
    )
    if len(lst_tw) and len(post_snaps):
        lst_out = lst_tw[lst_tw["is_out_d"] > 0].sort_values("open_upd_utc", kind="mergesort").copy()
        if len(lst_out):
            lst_out = pd.merge_asof(
                lst_out, post_snaps, left_on="open_upd_utc", right_on="pb_end_utc", by="gsis_id",
                allow_exact_matches=True, direction="backward",
            )
            lst_out["snaps_l10_post"] = lst_out["snaps_l10_post"].fillna(0.0)
            lst_out["miss_snaps"] = lst_out["is_out_d"] * lst_out["snaps_l10_post"]
            out_snaps_map = {
                (int(r.season_i), int(r.week_i), str(r.team_c), int(r.open_ns), str(r.gsis_id)): (float(r.miss_snaps), r.pb_end_utc)
                for r in lst_out.itertuples(index=False)
            }
        else:
            out_snaps_map = {}
    else:
        out_snaps_map = {}

    team_counts_map: dict[tuple[int, int, str, int], tuple[float, float, float, object]] = {}
    if len(lst_tw):
        for (sn, wk, tm, o_ns), gdf in lst_tw.groupby(["season_i", "week_i", "team_c", "open_ns"], sort=False):
            t_out_s = float(gdf["is_out_d"].sum())
            t_q_s = float(gdf["is_q"].sum())
            miss_sum = 0.0
            max_pb = pd.NaT
            for gid_p in gdf.loc[gdf["is_out_d"] > 0, "gsis_id"]:
                val = out_snaps_map.get((int(sn), int(wk), str(tm), int(o_ns), str(gid_p)))
                if val is not None:
                    ms, pbt = val
                    miss_sum += ms
                    if pd.notna(pbt) and (pd.isna(max_pb) or pbt > max_pb):
                        max_pb = pbt
            team_counts_map[(int(sn), int(wk), str(tm), int(o_ns))] = (t_out_s, t_q_s, miss_sum, max_pb)

    # PIT starting QB per covered (team_c, open_upd_utc) strictly pb_end_utc <= open_upd_utc
    qb_map: dict[tuple[str, int], tuple[str, object]] = {}
    if include_qb and len(ps):
        ps_qb = ps.copy()
        ps_qb["attempts_num"] = pd.to_numeric(ps_qb["attempts"], errors="coerce").fillna(0.0)
        ps_qb["team_c"] = ps_qb["team"].map(canon_nfl_team)
        ps_qb = ps_qb[(ps_qb.get("position", pd.Series("", index=ps_qb.index)).fillna("") == "QB") | (ps_qb["attempts_num"] >= 5)].copy()
        if len(ps_qb):
            ps_qb = (
                ps_qb.sort_values(["game_id", "team_c", "attempts_num"], ascending=[True, True, False], kind="mergesort")
                .drop_duplicates(["game_id", "team_c"])
                .merge(sched[["game_id", "pb_end_utc"]].drop_duplicates("game_id"), on="game_id", how="inner")
            )
            ps_qb = ps_qb.dropna(subset=["pb_end_utc"]).sort_values("pb_end_utc", kind="mergesort")
            qb_hist = ps_qb[["team_c", "pb_end_utc", "gsis_id"]].rename(columns={"gsis_id": "qb_gsis_id", "pb_end_utc": "qb_pb_end_utc"})
            qb_q = cov_q[["team_c", "open_ns", "open_upd_utc"]].drop_duplicates().sort_values("open_upd_utc", kind="mergesort")
            qb_m = pd.merge_asof(
                qb_q, qb_hist, left_on="open_upd_utc", right_on="qb_pb_end_utc", by="team_c",
                allow_exact_matches=True, direction="backward",
            )
            for r in qb_m.itertuples(index=False):
                if pd.notna(r.qb_gsis_id):
                    qb_map[(str(r.team_c), int(r.open_ns))] = (str(r.qb_gsis_id), r.qb_pb_end_utc)

    n = len(p_out)
    cov_arr = np.zeros(n, dtype=float)
    own_lst = np.zeros(n, dtype=float)
    own_qw = np.zeros(n, dtype=float)
    own_pr = np.zeros(n, dtype=float)
    t_out = np.zeros(n, dtype=float)
    t_q = np.zeros(n, dtype=float)
    t_min = np.zeros(n, dtype=float)
    qb_qw = np.zeros(n, dtype=float)
    qb_pr = np.zeros(n, dtype=float)
    rep_ids: list[str | None] = [None] * n
    rep_ts_list: list = [pd.NaT] * n
    min_ts_list: list = [pd.NaT] * n

    for r in cov_q.itertuples(index=False):
        pos = int(r.row_pos)
        sn = int(r.season_i)
        wk = int(r.week_i)
        tm = str(r.team_c)
        gid = str(r.gsis_id)
        o_ns = int(r.open_ns)

        cov_arr[pos] = 1.0
        rep_ids[pos] = f"{sn}_w{wk}_{tm}"
        rep_ts_list[pos] = r.team_max_dm

        own_info = own_lookup.get((sn, wk, tm, gid))
        own_out_i = 0.0
        own_q_i = 0.0
        if own_info is not None:
            own_lst[pos] = own_info[0]
            own_qw[pos] = own_info[1]
            own_pr[pos] = own_info[2]
            own_out_i = own_info[3]
            own_q_i = own_info[4]

        t_info = team_counts_map.get((sn, wk, tm, o_ns))
        max_min_ts = pd.NaT
        if t_info is not None:
            tc_out, tc_q, tc_miss, max_pb = t_info
            t_out[pos] = max(0.0, tc_out - own_out_i)
            t_q[pos] = max(0.0, tc_q - own_q_i)
            own_ms_pair = out_snaps_map.get((sn, wk, tm, o_ns, gid))
            own_ms = own_ms_pair[0] if (own_out_i > 0 and own_ms_pair is not None) else 0.0
            t_min[pos] = max(0.0, tc_miss - own_ms)
            if pd.notna(max_pb):
                max_min_ts = max_pb

        if include_qb:
            qb_pair = qb_map.get((tm, o_ns))
            if qb_pair is not None:
                qb_id, qb_pb_ts = qb_pair
                qb_info = own_lookup.get((sn, wk, tm, qb_id))
                if qb_info is not None:
                    qb_qw[pos] = qb_info[1]
                    qb_pr[pos] = qb_info[2]
                if pd.notna(qb_pb_ts) and (pd.isna(max_min_ts) or qb_pb_ts > max_min_ts):
                    max_min_ts = qb_pb_ts

        min_ts_list[pos] = max_min_ts

    out["inj_covered"] = cov_arr
    out["own_inj_listed"] = own_lst
    out["own_inj_q_or_worse"] = own_qw
    out["own_prac_dnp_or_lp"] = own_pr
    out["team_out_count"] = t_out
    out["team_q_count"] = t_q
    out["team_missing_min_l10"] = t_min
    out["qb_inj_q_or_worse"] = qb_qw
    out["qb_prac_dnp_or_lp"] = qb_pr
    out["inj_report_id"] = pd.Series(rep_ids, index=p_out.index, dtype="object")
    out["inj_asof_utc"] = pd.to_datetime(pd.Series(rep_ts_list, index=p_out.index), utc=True, errors="coerce")
    out["inj_min_asof_utc"] = pd.to_datetime(pd.Series(min_ts_list, index=p_out.index), utc=True, errors="coerce")
    return out


def _build_nfl_outcome_and_features(
    panel_df: pd.DataFrame,
    nfl_assets: dict[str, pd.DataFrame],
    series: str,
    use_injuries: bool = True,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Attach NFL outcome (`actual`, `is_dnp`) and strictly open-as-of PIT features."""
    spec = NFL_PROP_SPEC[series]
    sched = nfl_assets["schedules"].copy()
    sched["kickoff_utc"] = _parse_nfl_kickoff_utc(sched)
    sched["pb_end_utc"] = sched["kickoff_utc"] + pd.Timedelta(hours=NFL_BOXSCORE_DURATION_HOURS)
    sched["g_dt"] = pd.to_datetime(sched["gameday"].astype(str).str[:10]).astype("datetime64[ns]")
    sched["away_c"] = sched["away_team"].map(canon_nfl_team)
    sched["home_c"] = sched["home_team"].map(canon_nfl_team)

    ps = nfl_assets["player_stats"].copy()
    ps = ps[ps["player_id"].notna() & ps["game_id"].notna()].copy()
    ps["gsis_id"] = ps["player_id"].astype(str)
    stat_val = np.zeros(len(ps), dtype=float)
    for c in spec["cols"]:
        stat_val += pd.to_numeric(ps[c], errors="coerce").fillna(0.0).to_numpy()
    ps["stat_val"] = stat_val
    if spec["usage"] == "touches":
        ps["usage_val"] = (
            pd.to_numeric(ps["carries"], errors="coerce").fillna(0.0)
            + pd.to_numeric(ps["targets"], errors="coerce").fillna(0.0)
        )
    else:
        ps["usage_val"] = pd.to_numeric(ps[spec["usage"]], errors="coerce").fillna(0.0)

    # Also build played set from snap_counts (offense_snaps > 0 -> played with 0 stat if absent from player_stats)
    players = nfl_assets["players"]
    pfr_to_gsis = players[["pfr_id", "gsis_id"]].dropna().drop_duplicates("pfr_id").set_index("pfr_id")["gsis_id"].to_dict()
    sc = nfl_assets["snap_counts"]
    sc_played = pd.DataFrame(columns=["game_id", "gsis_id", "team"])
    if len(sc):
        sc_p = sc[pd.to_numeric(sc["offense_snaps"], errors="coerce").fillna(0.0) > 0].copy()
        sc_p["gsis_id"] = sc_p["pfr_player_id"].map(pfr_to_gsis)
        sc_played = sc_p[sc_p["gsis_id"].notna()][["game_id", "gsis_id", "team"]].drop_duplicates(["game_id", "gsis_id"])

    # Unified played game log for outcomes + trailing PIT form
    ps_sub = ps[["game_id", "gsis_id", "team", "stat_val", "usage_val"]].drop_duplicates(["game_id", "gsis_id"]).copy()
    ps_sub["played_flag"] = True
    if len(sc_played):
        sc_only = sc_played.merge(ps_sub[["game_id", "gsis_id"]], on=["game_id", "gsis_id"], how="left", indicator=True)
        sc_only = sc_only[sc_only["_merge"] == "left_only"][["game_id", "gsis_id", "team"]].copy()
        sc_only["stat_val"] = 0.0
        sc_only["usage_val"] = 0.0
        sc_only["played_flag"] = True
        logs = pd.concat([ps_sub, sc_only], ignore_index=True)
    else:
        logs = ps_sub

    logs = logs.merge(
        sched[["game_id", "g_dt", "kickoff_utc", "pb_end_utc", "away_c", "home_c"]],
        on="game_id",
        how="inner",
    )
    logs["team_c"] = logs["team"].map(canon_nfl_team)
    logs["is_home"] = (logs["team_c"] == logs["home_c"]).astype(float)

    # Outcome join onto panel_df
    p_out = panel_df.merge(
        logs[["game_id", "gsis_id", "stat_val", "played_flag"]].rename(
            columns={"gsis_id": "native_id", "stat_val": "actual"}
        ),
        on=["game_id", "native_id"],
        how="left",
    )
    p_out["is_dnp"] = ~p_out["played_flag"].astype("boolean").fillna(False).astype(bool)
    p_out = p_out.drop(columns=["played_flag"])

    # Strictly open-as-of PIT rolling features
    op_ts = pd.to_datetime(p_out["open_upd_utc"], utc=True, errors="coerce")
    if op_ts.isna().any():
        raise ValueError(f"NFL open_upd_utc has {int(op_ts.isna().sum())} NaT")

    hist = logs.dropna(subset=["pb_end_utc"]).sort_values(["gsis_id", "pb_end_utc", "g_dt", "game_id"], kind="mergesort").copy()
    by = hist.groupby("gsis_id", sort=False)
    hist["stat_l5"] = by["stat_val"].transform(lambda s: s.rolling(5, min_periods=1).mean())
    hist["stat_l10"] = by["stat_val"].transform(lambda s: s.rolling(10, min_periods=1).mean())
    hist["stat_sd20"] = by["stat_val"].transform(lambda s: s.rolling(20, min_periods=4).std())
    hist["use_l5"] = by["usage_val"].transform(lambda s: s.rolling(5, min_periods=1).mean())
    hist["use_l20"] = by["usage_val"].transform(lambda s: s.rolling(20, min_periods=1).mean())
    hist["n_prior_games"] = by.cumcount() + 1
    hist["last_g_dt"] = hist["g_dt"]
    hist["prior_boxscore_tip_utc"] = hist["kickoff_utc"]
    hist["prior_boxscore_end_utc"] = hist["pb_end_utc"]

    q = p_out[["game_id", "native_id", "open_line", "g_date"]].copy()
    q["_row_pos"] = np.arange(len(q))
    q["gsis_id"] = q["native_id"].astype(str)
    q["open_upd_utc"] = op_ts.to_numpy()
    q["open_upd_utc"] = pd.to_datetime(q["open_upd_utc"], utc=True)
    q = q.merge(logs[["game_id", "gsis_id", "is_home"]], on=["game_id", "gsis_id"], how="left")
    q["target_dt"] = pd.to_datetime(q["g_date"].astype(str).str[:10]).astype("datetime64[ns]")

    q_sorted = q.sort_values("open_upd_utc", kind="mergesort")
    hist_asof = hist[
        ["gsis_id", "g_dt", "stat_l5", "stat_l10", "stat_sd20", "use_l5", "use_l20",
         "n_prior_games", "last_g_dt", "prior_boxscore_tip_utc", "prior_boxscore_end_utc"]
    ].sort_values("prior_boxscore_end_utc", kind="mergesort")

    m = pd.merge_asof(
        q_sorted,
        hist_asof,
        left_on="open_upd_utc",
        right_on="prior_boxscore_end_utc",
        by="gsis_id",
        allow_exact_matches=True,
        direction="backward",
    ).sort_values("_row_pos")

    q_day = m["target_dt"].to_numpy().astype("datetime64[D]").astype("int64")
    last_day = m["last_g_dt"].to_numpy().astype("datetime64[D]").astype("int64")
    rest = np.where(m["last_g_dt"].notna(), np.clip(q_day - last_day, 0, 14), 7.0)
    is_short_week = (rest <= 5).astype(float)

    sd0 = 0.5 * np.sqrt(np.maximum(m["open_line"].to_numpy(float), 0.5))
    sd = np.where(m["stat_sd20"].notna(), np.maximum(m["stat_sd20"].to_numpy(float), sd0), sd0)
    z10 = np.clip(np.where(m["stat_l10"].notna(), (m["stat_l10"].to_numpy(float) - m["open_line"].to_numpy(float)) / sd, 0.0), -4.0, 4.0)
    z5 = np.clip(np.where(m["stat_l5"].notna(), (m["stat_l5"].to_numpy(float) - m["open_line"].to_numpy(float)) / sd, 0.0), -4.0, 4.0)
    ratio = m["use_l5"].to_numpy(float) / np.where(m["use_l20"].to_numpy(float) > 0, m["use_l20"].to_numpy(float), np.nan)
    usage_ratio = np.clip(np.where(np.isfinite(ratio), np.log(np.clip(ratio, 0.3, 3.0)), 0.0), -1.0, 1.0)

    n = len(p_out)
    if use_injuries:
        inj_feat = _nfl_injury_features(
            p_out=p_out,
            logs=logs,
            sched=sched,
            ps=ps,
            sc=sc,
            pfr_to_gsis=pfr_to_gsis,
            injuries=nfl_assets.get("injuries"),
            op_ts=op_ts,
            include_qb=(series in NFL_QB_STATUS_FAMILIES),
        )
    else:
        inj_feat = _empty_nfl_injury_frame(p_out.index)

    feat = pd.DataFrame(
        {
            "has_form": m["stat_l10"].notna().to_numpy(float),
            "z_form_l10": z10,
            "z_form_l5": z5,
            "n_prior_games_log": np.log1p(m["n_prior_games"].fillna(0.0).to_numpy(float)),
            "usage_ratio": usage_ratio,
            "rest_days": rest,
            "is_b2b": is_short_week,
            "games_in_7d": np.zeros(n, dtype=float),
            "is_home": m["is_home"].fillna(0.5).to_numpy(float),
            "inj_covered": inj_feat["inj_covered"].to_numpy(float),
            "own_inj_listed": inj_feat["own_inj_listed"].to_numpy(float),
            "own_inj_q_or_worse": inj_feat["own_inj_q_or_worse"].to_numpy(float),
            "own_prac_dnp_or_lp": inj_feat["own_prac_dnp_or_lp"].to_numpy(float),
            "team_out_count": inj_feat["team_out_count"].to_numpy(float),
            "team_q_count": inj_feat["team_q_count"].to_numpy(float),
            "team_missing_min_l10": inj_feat["team_missing_min_l10"].to_numpy(float),
            "qb_inj_q_or_worse": inj_feat["qb_inj_q_or_worse"].to_numpy(float),
            "qb_prac_dnp_or_lp": inj_feat["qb_prac_dnp_or_lp"].to_numpy(float),
            "inj_report_id": inj_feat["inj_report_id"].to_numpy(),
            "inj_asof_utc": pd.to_datetime(inj_feat["inj_asof_utc"].to_numpy(), utc=True),
            "inj_min_asof_utc": pd.to_datetime(inj_feat["inj_min_asof_utc"].to_numpy(), utc=True),
            "prior_boxscore_last_date": np.where(
                m["last_g_dt"].notna(),
                m["last_g_dt"].dt.strftime("%Y-%m-%d"),
                None,
            ),
            "prior_boxscore_tip_utc": pd.to_datetime(m["prior_boxscore_tip_utc"].to_numpy(), utc=True),
            "prior_boxscore_end_utc": pd.to_datetime(m["prior_boxscore_end_utc"].to_numpy(), utc=True),
        },
        index=p_out.index,
    )
    return p_out, feat


def _summarize_nfl_injury_coverage(non_push: pd.DataFrame) -> dict:
    """Summarize real as-of injury coverage across train (2021-2024), val (2024), and grade (2025)."""
    dates_s = non_push["date"].astype(str).str[:10]
    cov_b = non_push["inj_covered"].fillna(0.0).to_numpy(float) == 1.0
    own_l = non_push["own_inj_listed"].fillna(0.0).to_numpy(float) == 1.0
    own_qw = non_push["own_inj_q_or_worse"].fillna(0.0).to_numpy(float) == 1.0
    own_pr = non_push["own_prac_dnp_or_lp"].fillna(0.0).to_numpy(float) == 1.0
    qb_qw = non_push["qb_inj_q_or_worse"].fillna(0.0).to_numpy(float) == 1.0
    qb_pr = non_push["qb_prac_dnp_or_lp"].fillna(0.0).to_numpy(float) == 1.0

    def _slice_stats(mask: np.ndarray) -> dict:
        n_tot = int(mask.sum())
        n_cov = int((mask & cov_b).sum())
        return {
            "n_rows": n_tot,
            "n_inj_covered": n_cov,
            "pct_inj_covered": round(100.0 * n_cov / max(n_tot, 1), 2),
            "n_own_listed": int((mask & own_l).sum()),
            "n_own_q_or_worse": int((mask & own_qw).sum()),
            "n_own_prac_dnp_or_lp": int((mask & own_pr).sum()),
            "n_qb_q_or_worse": int((mask & qb_qw).sum()),
            "n_qb_prac_dnp_or_lp": int((mask & qb_pr).sum()),
        }

    train_m = (dates_s <= "2025-03-01") & non_push["passes_train_depth"].to_numpy(bool)
    val_m = (dates_s >= "2024-08-01") & (dates_s <= "2025-03-01") & non_push["passes_train_depth"].to_numpy(bool)
    grade_m = (dates_s >= "2025-08-01") & (dates_s <= "2026-03-01") & non_push["passes_eval_depth"].to_numpy(bool)
    return {
        "asof_rule": "team_max(date_modified) <= open_upd_utc per (season, week, team); missing date_modified (all 2025-2026) -> no-report state",
        "non_push_all": _slice_stats(np.ones(len(non_push), dtype=bool)),
        "train_full_thru_2024": _slice_stats(train_m),
        "val_inner_2024": _slice_stats(val_m),
        "grade_eval_2025": _slice_stats(grade_m),
    }


def run_nfl_prop_series(
    series: str,
    dedup: pd.DataFrame,
    cache_dir: Path,
    out_dir: Path,
    use_injuries: bool = True,
    nfl_assets: dict[str, pd.DataFrame] | None = None,
) -> dict:
    """Run Steps 1-4 + walk-forward + gates + future-garble for one NFL prop series."""
    cols = [
        "date", "event_id", "scheduled", "season_type", "away", "home", "player_id", "player",
        "line", "side", "book_id", "book", "book_kind", "odds", "is_main", "is_open", "updated",
    ]
    df = load_series(series, cache_dir=cache_dir, columns=cols)
    struct = infer_market_kind(series, df)
    if not struct["compatible"]:
        return {"series": series, "sport": "NFL", "family": "props", "status": "NOT TESTED", "reason": struct["reason"], "structure": struct}

    panel, panel_counts = build_generic_open_close_panels(df, dedup, market_kind=struct["market_kind"], is_prop=True)
    ok_panel, panel_reason = check_panel_adequacy(panel, panel_counts)
    if not ok_panel:
        return {"series": series, "sport": "NFL", "family": "props", "status": "NOT TESTED", "reason": panel_reason, "panel_counts": panel_counts}

    nfl_assets = nfl_assets if nfl_assets is not None else load_nfl_outside_assets(cache_dir=cache_dir)
    nfl_xw, nfl_gm = build_nfl_crosswalk([df], nfl_assets)
    xw_path = out_dir / "crosswalk_nfl.csv"
    gm_path = out_dir / "game_matches_nfl.csv"
    nfl_xw.to_csv(xw_path, index=False)
    nfl_gm.to_csv(gm_path, index=False)

    ps = nfl_assets["player_stats"]
    played_keys = set(zip(ps["game_id"].astype(str), ps["player_id"].astype(str)))
    cov = measure_nfl_main_line_coverage(df, series, nfl_gm, nfl_xw, played_keys)
    del df
    gc.collect()
    if not cov["passes_bar"]:
        return {
            "series": series, "sport": "NFL", "family": "props", "status": "NOT TESTED",
            "reason": f"outcome join below 95% ({cov['joint_coverage_rate']:.2%})",
            "panel_counts": panel_counts, "crosswalk_coverage": cov,
        }

    gm_ok = nfl_gm[nfl_gm["game_id"].notna()][["event_id", "game_id", "g_date"]].drop_duplicates("event_id")
    xw_ok = nfl_xw[nfl_xw["status"] == "ok"][["bp_player_id", "gsis_id"]].rename(columns={"gsis_id": "native_id"})
    panel = panel.merge(gm_ok, on="event_id", how="inner").merge(xw_ok, on="bp_player_id", how="inner")
    panel["game_id"] = panel["game_id"].astype(str)
    panel["native_id"] = panel["native_id"].astype(str)
    panel["date"] = panel["date"].astype(str).str[:10]
    panel["g_date"] = panel["g_date"].astype(str).str[:10]
    panel["family"] = series
    panel["stat"] = series.split("/")[-1]
    panel["row_id"] = [f"{series}:{e}:{p}" for e, p in zip(panel["event_id"], panel["bp_player_id"])]

    panel, feat = _build_nfl_outcome_and_features(panel, nfl_assets, series, use_injuries=use_injuries)
    panel = pd.concat([panel, feat], axis=1)

    graded = panel[~panel["is_dnp"] & panel["actual"].notna()].copy()
    is_push = np.isclose(graded["actual"].to_numpy(float), graded["open_line"].to_numpy(float))
    n_pushes = int(is_push.sum())
    non_push = graded[~is_push].copy()
    non_push["y_open"] = (non_push["actual"].to_numpy(float) > non_push["open_line"].to_numpy(float)).astype(float)
    non_push["is_push_modal"] = np.isclose(non_push["actual"].to_numpy(float), non_push["close_modal_line"].to_numpy(float))
    non_push["y_modal"] = np.where(
        non_push["is_push_modal"], np.nan,
        (non_push["actual"].to_numpy(float) > non_push["close_modal_line"].to_numpy(float)).astype(float),
    )

    asof_full = assert_open_asof_discipline(non_push, label=f"{series}:non_push")
    inj_cov_summary = _summarize_nfl_injury_coverage(non_push) if use_injuries else {}

    # NFL split: fit <= 2025-03-01 (2021..2024 seasons), val >= 2024-08-01, grade 2025-08-01..2026-03-01
    dates_s = non_push["date"].astype(str).str[:10]
    n_tr_in = int(((dates_s < "2024-08-01") & non_push["passes_train_depth"]).sum())
    n_va_in = int(((dates_s >= "2024-08-01") & (dates_s <= "2025-03-01") & non_push["passes_train_depth"]).sum())
    n_gr_ev = int(((dates_s >= "2025-08-01") & (dates_s <= "2026-03-01") & non_push["passes_eval_depth"]).sum())
    if n_tr_in < 100 or n_va_in < 50 or n_gr_ev < 50:
        return {
            "series": series, "sport": "NFL", "family": "props", "status": "NOT TESTED",
            "reason": f"insufficient history (tr_inner={n_tr_in}, val_inner={n_va_in}, grade_eval={n_gr_ev})",
            "panel_counts": panel_counts, "crosswalk_coverage": cov,
        }

    if use_injuries:
        inj_cols = list(NFL_INJURY_QB_FEATURES) if series in NFL_QB_STATUS_FAMILIES else list(NFL_INJURY_BASE_FEATURES)
        feat_cols = list(SHARED_OPEN_FEATURES) + inj_cols
        feature_mode = "panel+nfl_pit_form_rest_nflverse_injuries (open_asof; date_modified<=open pre-2025, no 2025 timestamps->no-report)"
    else:
        feat_cols = list(SHARED_OPEN_FEATURES)
        feature_mode = "panel+nfl_pit_form_rest (open_asof; no 2025 injury timestamps)"

    scored_f2, meta_f2 = fit_predict_walkforward_generic(
        non_push, series, feat_cols,
        fit_end_date="2025-03-01", val_start_date="2024-08-01",
        grade_start_date="2025-08-01", grade_end_date="2026-03-01",
        fold_name="fold2_2025",
    )
    graded_res = grade_and_gate_fold(scored_f2, dedup, max_edge=0.08)
    clean_p = scored_f2[["row_id", "date", "p_glm", "p_lgb"]].copy()
    del scored_f2
    gc.collect()

    # Future garble test on cutoff 2025-11-15
    drop_feat = [c for c in list(feat.columns) + ["actual", "is_dnp"] if c in non_push.columns]
    base_panel = non_push.drop(columns=drop_feat).copy()

    def _garble_score(assets_t: dict[str, pd.DataFrame]) -> pd.DataFrame:
        p_t, f_t = _build_nfl_outcome_and_features(base_panel, assets_t, series, use_injuries=use_injuries)
        full = pd.concat([p_t, f_t], axis=1)
        sc, _ = fit_predict_walkforward_generic(
            full, series, feat_cols,
            fit_end_date="2025-03-01", val_start_date="2024-08-01",
            grade_start_date="2025-08-01", grade_end_date="2026-03-01",
            fold_name="garble_check",
        )
        return sc[["row_id", "date", "p_glm", "p_lgb"]]

    g_map = nfl_assets["schedules"].set_index("game_id")["gameday"].astype(str).str[:10].to_dict()
    ps_g = garble_columns(
        nfl_assets["player_stats"].copy(),
        ["passing_yards", "passing_tds", "attempts", "completions", "passing_interceptions",
         "rushing_yards", "carries", "receiving_yards", "receptions", "targets"],
        nfl_assets["player_stats"]["game_id"].map(g_map).fillna("9999-99-99") >= "2025-11-15",
        seed=123,
    )
    garb_assets = dict(nfl_assets)
    garb_assets["player_stats"] = ps_g
    if len(nfl_assets.get("snap_counts", pd.DataFrame())):
        sc_orig = nfl_assets["snap_counts"].copy()
        garb_assets["snap_counts"] = garble_columns(
            sc_orig,
            ["offense_snaps"],
            sc_orig["game_id"].map(g_map).fillna("9999-99-99") >= "2025-11-15",
            seed=123,
        )
    if use_injuries and len(nfl_assets.get("injuries", pd.DataFrame())):
        inj_orig = nfl_assets["injuries"].copy()
        sw_max_date = (
            nfl_assets["schedules"]
            .groupby(["season", "week"])["gameday"]
            .max()
            .astype(str)
            .str[:10]
            .to_dict()
        )
        inj_mask = [
            sw_max_date.get((int(s), int(w)), "9999-99-99") >= "2025-11-15"
            if pd.notna(s) and pd.notna(w) else False
            for s, w in zip(inj_orig["season"], inj_orig["week"])
        ]
        garb_assets["injuries"] = garble_columns(
            inj_orig,
            ["report_status", "practice_status"],
            pd.Series(inj_mask, index=inj_orig.index),
            seed=123,
        )
    garb_p = _garble_score(garb_assets)
    diff_b = prediction_diff(clean_p, garb_p, key="row_id", cols=["p_glm", "p_lgb"], date_col="date", upto="2025-11-15", after=False)
    diff_a = prediction_diff(clean_p, garb_p, key="row_id", cols=["p_glm", "p_lgb"], date_col="date", upto="2025-11-15", after=True)
    garble_res = garble_summarize(diff_b, diff_a, int((clean_p["date"].astype(str) <= "2025-11-15").sum()))
    garble_res["cutoff_date"] = "2025-11-15"

    g = graded_res["recalibrated_gate_grid"]
    verdict = "PASS" if g["overall_phase2_eligible"] else "FAIL"
    rec = {
        "series": series, "sport": "NFL", "family": "props", "status": "TESTED",
        "verdict": verdict,
        "feature_mode": feature_mode,
        "walkforward_split": "fit<=2025-03-01, val>=2024-08-01, grade=2025-08-01..2026-03-01",
        "panel_counts": panel_counts,
        "crosswalk_coverage": cov,
        "n_pushes_excluded": n_pushes,
        "asof_full_audit": asof_full,
        "fold2_meta": meta_f2,
        "fold2_grades": graded_res["fold2_grades"],
        "fold2_bets": graded_res["fold2_bets"],
        "recalibrated_gate_grid": g,
        "garble_test": garble_res,
    }
    if use_injuries:
        rec["injury_coverage"] = inj_cov_summary
    return rec


def _gate_pass_map(gates: dict) -> dict[str, bool]:
    out = {}
    for k, v in gates.items():
        if k == "overall_phase2_eligible" or not isinstance(v, dict):
            continue
        out[k] = bool(v["pass"] if "pass" in v else v["pass_post_a1_clean"])
    return out


def run_nfl_injury_rerun(
    cache_dir: Path = DEFAULT_CACHE_DIR,
    out_dir: Path = Path("docs/analysis/modeling_build1"),
) -> dict:
    """Rerun the 9 tested NFL prop families with nflverse injuries and record `injury_rerun` in sweep_results.json."""
    import json
    import math
    import subprocess

    sweep_path = out_dir / "sweep_results.json"
    sweep_data = json.loads(sweep_path.read_text(encoding="utf-8"))
    dedup = pd.read_csv(out_dir / "parent_book_dedup.csv")
    nfl_assets = load_nfl_outside_assets(cache_dir=cache_dir)

    def _sanitize(obj):
        if isinstance(obj, dict):
            return {str(k): _sanitize(v) for k, v in obj.items()}
        if isinstance(obj, list):
            return [_sanitize(v) for v in obj]
        if isinstance(obj, (float, np.floating)):
            v = float(obj)
            return v if math.isfinite(v) else None
        if isinstance(obj, (np.integer,)):
            return int(obj)
        if isinstance(obj, (np.bool_,)):
            return bool(obj)
        return obj

    def _headline(rec: dict) -> dict:
        g = rec["recalibrated_gate_grid"]
        f2g = rec["fold2_grades"]["p_glm"]
        b1 = rec["fold2_bets"]["p_glm_1pp"]
        b2 = rec["fold2_bets"].get("p_glm_2pp", {})
        return {
            "n_eval": int(f2g["n"]),
            "G_eval": int(f2g["G"]),
            "delta_ll_open": g["layer_1_global_close_accuracy"]["delta_ll_open"],
            "kl_cap_pct": g["layer_1_global_close_accuracy"]["oracle_kl_capture_pct"],
            "z_open": g["layer_1_global_close_accuracy"]["z_vs_open"],
            "delta_ll_calib": g["layer_2_feature_value_add"]["delta_ll_calib"],
            "z_calib": g["layer_2_feature_value_add"]["z_vs_calib"],
            "slope_close": g["layer_3_close_target_calibration"]["slope_close"],
            "ece_close": g["layer_3_close_target_calibration"]["ece_close"],
            "n_bets_1pp": int(b1.get("n_bets", 0)),
            "G_bets_1pp": int(b1.get("G", 0)),
            "fire_wk_1pp": b1.get("fire_rate_per_week", 0.0),
            "ev_close_pct_1pp": b1.get("mean_ev_at_close_pct", {}).get("mean"),
            "ev_ci_lo_1pp": b1.get("mean_ev_at_close_pct", {}).get("ci_lo"),
            "ev_ci_hi_1pp": b1.get("mean_ev_at_close_pct", {}).get("ci_hi"),
            "prob_clv_pp_1pp": b1.get("mean_prob_clv_pp", {}).get("mean"),
            "roi_pct_1pp": b1.get("roi_pct", {}).get("mean"),
            "n_bets_2pp": int(b2.get("n_bets", 0)),
            "ev_close_pct_2pp": b2.get("mean_ev_at_close_pct", {}).get("mean"),
            "roi_pct_2pp": b2.get("roi_pct", {}).get("mean"),
        }

    results = {}
    code_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    for series in NFL_TESTED_PROP_SERIES:
        rec = run_nfl_prop_series(series, dedup, cache_dir, out_dir, use_injuries=True, nfl_assets=nfl_assets)
        rec["headline"] = _headline(rec)
        rec["code_sha"] = code_sha

        orig = sweep_data["families"][series]
        orig_g = _gate_pass_map(orig["recalibrated_gate_grid"])
        new_g = _gate_pass_map(rec["recalibrated_gate_grid"])
        changed = {k: {"before": orig_g[k], "after": new_g[k]} for k in new_g if orig_g.get(k) != new_g[k]}
        rec["gate_comparison_vs_baseline"] = {
            "verdict_before": orig["verdict"],
            "verdict_after": rec["verdict"],
            "gates_before": orig_g,
            "gates_after": new_g,
            "gates_changed": changed,
        }
        # Record under injury_rerun WITHOUT overwriting original family fields/verdict
        orig["injury_rerun"] = rec
        results[series] = rec

    sweep_path.write_text(json.dumps(_sanitize(sweep_data), indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return results


if __name__ == "__main__":
    import json
    res = run_nfl_injury_rerun()
    for ser, r in res.items():
        h = r["headline"]
        cmp = r["gate_comparison_vs_baseline"]
        cov = r["injury_coverage"]
        print(
            f"{ser}: {cmp['verdict_before']}->{cmp['verdict_after']} | "
            f"changed={list(cmp['gates_changed'].keys())} | "
            f"bets={h['n_bets_1pp']} ev={h['ev_close_pct_1pp']} roi={h['roi_pct_1pp']} | "
            f"cov_tr={cov['train_full_thru_2024']['pct_inj_covered']}% cov_eval={cov['grade_eval_2025']['pct_inj_covered']}%"
        )
