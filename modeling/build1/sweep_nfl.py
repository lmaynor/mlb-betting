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
from modeling.build1.models import SHARED_OPEN_FEATURES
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
    """Load and locally cache nflverse schedules, players, player_stats, and snap_counts."""
    ensure_adc_env()
    os.environ.setdefault("GOOGLE_CLOUD_PROJECT", "concrete-crow-445205-m4")
    sched_p = cache_gcs_blob("NFL/nflverse/schedules/schedules.parquet", cache_dir)
    pl_p = cache_gcs_blob("NFL/nflverse/players/players.parquet", cache_dir)

    ps_frames = []
    sc_frames = []
    for s in seasons:
        p_ps = cache_gcs_blob(f"NFL/nflverse/player_stats/player_stats_{s}.parquet", cache_dir)
        ps_frames.append(pd.read_parquet(p_ps))
        try:
            p_sc = cache_gcs_blob(f"NFL/nflverse/snap_counts/snap_counts_{s}.parquet", cache_dir)
            sc_frames.append(pd.read_parquet(p_sc))
        except Exception:
            pass

    sched = pd.read_parquet(sched_p)
    players = pd.read_parquet(pl_p)
    ps = pd.concat(ps_frames, ignore_index=True)
    sc = pd.concat(sc_frames, ignore_index=True) if sc_frames else pd.DataFrame()
    return {"schedules": sched, "players": players, "player_stats": ps, "snap_counts": sc}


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


def _build_nfl_outcome_and_features(
    panel_df: pd.DataFrame,
    nfl_assets: dict[str, pd.DataFrame],
    series: str,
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
            "inj_covered": np.zeros(n, dtype=float),
            "own_inj_listed": np.zeros(n, dtype=float),
            "own_inj_q_or_worse": np.zeros(n, dtype=float),
            "team_out_count": np.zeros(n, dtype=float),
            "team_q_count": np.zeros(n, dtype=float),
            "team_missing_min_l10": np.zeros(n, dtype=float),
            "inj_report_id": pd.Series([None] * n, index=p_out.index, dtype="object"),
            "inj_asof_utc": pd.Series(pd.NaT, index=p_out.index, dtype="datetime64[ns, UTC]"),
            "inj_min_asof_utc": pd.Series(pd.NaT, index=p_out.index, dtype="datetime64[ns, UTC]"),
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


def run_nfl_prop_series(series: str, dedup: pd.DataFrame, cache_dir: Path, out_dir: Path) -> dict:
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

    nfl_assets = load_nfl_outside_assets(cache_dir=cache_dir)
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

    panel, feat = _build_nfl_outcome_and_features(panel, nfl_assets, series)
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

    feat_cols = list(SHARED_OPEN_FEATURES)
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
        p_t, f_t = _build_nfl_outcome_and_features(base_panel, assets_t, series)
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
    garb_p = _garble_score(garb_assets)
    diff_b = prediction_diff(clean_p, garb_p, key="row_id", cols=["p_glm", "p_lgb"], date_col="date", upto="2025-11-15", after=False)
    diff_a = prediction_diff(clean_p, garb_p, key="row_id", cols=["p_glm", "p_lgb"], date_col="date", upto="2025-11-15", after=True)
    garble_res = garble_summarize(diff_b, diff_a, int((clean_p["date"].astype(str) <= "2025-11-15").sum()))
    garble_res["cutoff_date"] = "2025-11-15"

    g = graded_res["recalibrated_gate_grid"]
    verdict = "PASS" if g["overall_phase2_eligible"] else "FAIL"
    return {
        "series": series, "sport": "NFL", "family": "props", "status": "TESTED",
        "verdict": verdict,
        "feature_mode": "panel+nfl_pit_form_rest (open_asof; no 2025 injury timestamps)",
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
