"""Deliverable 4: Point-in-time joined datasets for NHL SOG, NHL Assists, NBA Rebounds, NBA Points.

Enforces:
  - BettingPros `team` column dropped on read (never used as join or feature)
  - Manifest exclusions, odds glitch/placeholder caps, two-way hold <= 12%, 5-min pregame grace
  - Parent-book deduplication before any consensus, depth, or dispersion metric
  - >= 95% fail-closed crosswalk coverage bar
  - Exact pushes excluded from binary outcome labels and retained separately
  - Strictly point-in-time outside features (games strictly before target date AND
    boxscore end tip + 3h <= is_open timestamp; NBA official injuries <= is_open timestamp,
    else no-report state with inj_covered=0 and counts=0; NHL adopted Nov 25 primary/secondary
    assist split)
"""
from __future__ import annotations

import bisect
import json
from pathlib import Path

import numpy as np
import pandas as pd

from mlb_core.odds.utils import american_to_decimal, american_to_implied_prob, devig_two_way
from nba.props import official_availability as OA
from modeling.build1.book_dedup import apply_parent_book_map
from modeling.build1.crosswalks import (
    MIN_CROSSWALK_COVERAGE,
    PREGAME_GRACE_MIN,
    canon_nba_team,
)
from modeling.build1.library_io import (
    DEFAULT_CACHE_DIR,
    MAX_TWO_WAY_HOLD,
    PLACEHOLDER_HIGH,
    PLACEHOLDER_LOW,
    load_nba_outside_assets,
    load_nhl_outside_assets,
    load_series,
    sync_nba_official_injuries,
)
from nhl.props.history import canon_team as canon_nhl_team

CLIP = (0.005, 0.995)

SERIES_META = {
    "nba/props/points": {"sport": "NBA", "stat": "points", "box_col": "points"},
    "nba/props/rebounds": {"sport": "NBA", "stat": "rebounds", "box_col": "rebounds"},
    "nhl/props/shots": {"sport": "NHL", "stat": "sog", "box_col": "sog"},
    "nhl/props/assists": {"sport": "NHL", "stat": "assists", "box_col": "assists"},
}


def logit_arr(p) -> np.ndarray:
    a = np.clip(np.asarray(p, dtype=float), *CLIP)
    return np.log(a / (1.0 - a))


def sigmoid_arr(z) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-np.clip(np.asarray(z, dtype=float), -20.0, 20.0)))


def _shin_fair_over_vec(over_odds: pd.Series, under_odds: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    """Vectorized Shin de-vig and two-way hold via unique (over, under) price pairs."""
    pairs = pd.DataFrame({
        "o": np.round(over_odds.to_numpy(dtype=float), 3),
        "u": np.round(under_odds.to_numpy(dtype=float), 3),
    })
    uniq = pairs.drop_duplicates().copy()
    fair_list = []
    hold_list = []
    for o, u in zip(uniq["o"], uniq["u"]):
        po = american_to_implied_prob(o)
        pu = american_to_implied_prob(u)
        hold_list.append(po + pu - 1.0)
        fa, _ = devig_two_way(po, pu, method="shin")
        fair_list.append(fa)
    uniq["fair"] = np.asarray(fair_list, dtype=float)
    uniq["hold"] = np.asarray(hold_list, dtype=float)
    m = pairs.merge(uniq, on=["o", "u"], how="left")
    return m["fair"].to_numpy(dtype=float), m["hold"].to_numpy(dtype=float)


def _mad(vals: np.ndarray) -> float:
    return float(np.median(np.abs(vals - np.median(vals)))) if len(vals) else float("nan")


def _season_start_year(dates: pd.Series) -> np.ndarray:
    dt = pd.to_datetime(dates.astype(str).str[:10])
    return np.where(dt.dt.month >= 8, dt.dt.year, dt.dt.year - 1).astype(int)


def build_open_close_panels(
    df: pd.DataFrame,
    dedup_table: pd.DataFrame,
    grace_min: float = PREGAME_GRACE_MIN,
) -> tuple[pd.DataFrame, dict]:
    """Extract clean two-sided open quotes paired with parent-book-deduplicated closing consensus."""
    assert "team" not in df.columns, "BettingPros team column must be dropped on read"
    counts = {"raw_rows": int(len(df))}

    d = df.copy()
    if "season_type" in d.columns:
        pre_mask = d["season_type"].astype(str).str.upper() == "PRE"
        counts["dropped_preseason_rows"] = int(pre_mask.sum())
        d = d[~pre_mask]
    else:
        counts["dropped_preseason_rows"] = 0

    d["odds"] = pd.to_numeric(d["odds"], errors="coerce")
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    valid_price = (
        d["odds"].notna()
        & d["line"].notna()
        & (d["odds"] > PLACEHOLDER_LOW)
        & (d["odds"] < PLACEHOLDER_HIGH)
        & (d["odds"].abs() >= 100)
    )
    counts["dropped_invalid_or_placeholder_odds"] = int((~valid_price).sum())
    d = d[valid_price].copy()

    d["sched_utc"] = pd.to_datetime(d["scheduled"], utc=True, errors="coerce", format="mixed")
    d["upd_utc"] = pd.to_datetime(d["updated"], utc=True, errors="coerce", format="mixed")
    late = d["upd_utc"].notna() & d["sched_utc"].notna() & (
        ((d["upd_utc"] - d["sched_utc"]).dt.total_seconds() / 60.0) > grace_min
    )
    counts["dropped_late_postgame_rows"] = int(late.sum())
    d = d[~late].copy()

    d["side_n"] = d["side"].astype(str).str.strip().str.lower()
    d = d[d["side_n"].isin(["over", "under"])].copy()
    d["bp_player_id"] = pd.to_numeric(d["player_id"], errors="coerce").astype("Int64")
    d = d[d["bp_player_id"].notna()].copy()
    d["bp_player_id"] = d["bp_player_id"].astype(int)

    d = apply_parent_book_map(d, dedup_table)

    # --- 1. Opening Panel (is_open == True) ---
    is_open = d["is_open"].fillna(False).astype(bool)
    op = d[is_open].sort_values("upd_utc", kind="mergesort").copy()
    op = op.drop_duplicates(["event_id", "bp_player_id", "line", "side_n"], keep="first")

    op_o = op[op["side_n"] == "over"][
        ["event_id", "bp_player_id", "line", "odds", "book_id", "parent_book_id", "parent_book_name",
         "upd_utc", "sched_utc", "date", "away", "home", "season_type"]
    ].rename(columns={
        "odds": "open_over_odds", "book_id": "open_book_id",
        "parent_book_id": "open_parent_book_id", "parent_book_name": "open_parent_book_name",
        "upd_utc": "open_upd_utc",
    })
    op_u = op[op["side_n"] == "under"][
        ["event_id", "bp_player_id", "line", "odds"]
    ].rename(columns={"odds": "open_under_odds"})
    op_2way = op_o.merge(op_u, on=["event_id", "bp_player_id", "line"], how="inner")

    op_fair, op_hold = _shin_fair_over_vec(op_2way["open_over_odds"], op_2way["open_under_odds"])
    op_2way["p_open"] = op_fair
    op_2way["open_hold"] = op_hold
    bad_op_hold = (op_2way["open_hold"] > MAX_TWO_WAY_HOLD) | (op_2way["open_hold"] < -0.05) | op_2way["p_open"].isna()
    counts["dropped_open_broken_hold"] = int(bad_op_hold.sum())
    op_2way = op_2way[~bad_op_hold].copy()
    op_2way = op_2way.sort_values(["event_id", "bp_player_id", "open_hold"]).drop_duplicates(
        ["event_id", "bp_player_id"], keep="first"
    )
    op_2way = op_2way.rename(columns={"line": "open_line"})

    # Map original book_kind for the opener (sportsbook vs dfs vs exchange)
    kind_lookup = dedup_table.set_index("book_id")["book_kind"].to_dict()
    op_2way["open_source_kind"] = op_2way["open_book_id"].map(kind_lookup).fillna("book")
    op_2way["open_lead_hours"] = np.clip(
        (op_2way["sched_utc"] - op_2way["open_upd_utc"]).dt.total_seconds() / 3600.0,
        0.0,
        72.0,
    ).fillna(12.0)
    op_2way["dec_open_over"] = op_2way["open_over_odds"].map(american_to_decimal)
    op_2way["dec_open_under"] = op_2way["open_under_odds"].map(american_to_decimal)
    op_2way["imp_open_over"] = op_2way["open_over_odds"].map(american_to_implied_prob)
    op_2way["imp_open_under"] = op_2way["open_under_odds"].map(american_to_implied_prob)
    op_2way["z_open"] = logit_arr(op_2way["p_open"])

    # --- 2. Closing Panel (is_open == False, deduplicated reference parent books) ---
    cl = d[(~is_open) & d["is_reference_book"]].copy()
    # Collapse skins per (event_id, bp_player_id, line, parent_book_id, side_n):
    # prefer canonical book_id == parent_book_id, then latest updated
    cl["is_canon_parent"] = (cl["book_id"].astype(int) == cl["parent_book_id"].astype(int)).astype(int)
    cl = cl.sort_values(["is_canon_parent", "upd_utc"], kind="mergesort")
    cl = cl.drop_duplicates(["event_id", "bp_player_id", "line", "parent_book_id", "side_n"], keep="last")

    cl_o = cl[cl["side_n"] == "over"][
        ["event_id", "bp_player_id", "line", "parent_book_id", "odds"]
    ].rename(columns={"odds": "cl_over"})
    cl_u = cl[cl["side_n"] == "under"][
        ["event_id", "bp_player_id", "line", "parent_book_id", "odds"]
    ].rename(columns={"odds": "cl_under"})
    cl_2way = cl_o.merge(cl_u, on=["event_id", "bp_player_id", "line", "parent_book_id"], how="inner")

    cl_fair, cl_hold = _shin_fair_over_vec(cl_2way["cl_over"], cl_2way["cl_under"])
    cl_2way["fair_over"] = cl_fair
    cl_2way["hold"] = cl_hold
    bad_cl_hold = (cl_2way["hold"] > MAX_TWO_WAY_HOLD) | (cl_2way["hold"] < -0.05) | cl_2way["fair_over"].isna()
    counts["dropped_close_broken_hold"] = int(bad_cl_hold.sum())
    cl_2way = cl_2way[~bad_cl_hold].copy()
    cl_2way["dec_over"] = cl_2way["cl_over"].map(american_to_decimal)
    cl_2way["dec_under"] = cl_2way["cl_under"].map(american_to_decimal)

    # Aggregate per (event_id, bp_player_id, line)
    agg_line = (
        cl_2way.groupby(["event_id", "bp_player_id", "line"], sort=False)
        .agg(
            n_close_books=("parent_book_id", "nunique"),
            p_close_med=("fair_over", "median"),
            close_disp=("fair_over", lambda s: _mad(s.to_numpy(dtype=float))),
            close_med_hold=("hold", "median"),
            med_close_over=("cl_over", "median"),
            med_close_under=("cl_under", "median"),
            best_close_over=("cl_over", "max"),
            best_close_under=("cl_under", "max"),
        )
        .reset_index()
    )
    agg_line["dist_half"] = (agg_line["p_close_med"] - 0.5).abs()
    modal = (
        agg_line.sort_values(
            ["event_id", "bp_player_id", "n_close_books", "dist_half", "line"],
            ascending=[True, True, False, True, True],
            kind="mergesort",
        )
        .drop_duplicates(["event_id", "bp_player_id"], keep="first")
        .rename(
            columns={
                "line": "close_modal_line",
                "n_close_books": "n_close_parent_books",
                "p_close_med": "p_close_modal",
            }
        )
        .drop(columns=["dist_half"])
    )

    # Also attach exact closing consensus at open_line when >= 1 close parent book quotes open_line
    at_open = agg_line[
        ["event_id", "bp_player_id", "line", "n_close_books", "p_close_med", "close_disp",
         "med_close_over", "med_close_under"]
    ].rename(
        columns={
            "line": "open_line",
            "n_close_books": "n_close_at_open",
            "p_close_med": "p_close_at_open",
            "close_disp": "close_disp_at_open",
            "med_close_over": "med_close_over_at_open",
            "med_close_under": "med_close_under_at_open",
        }
    )

    panel = op_2way.merge(modal, on=["event_id", "bp_player_id"], how="inner")
    panel = panel.merge(at_open, on=["event_id", "bp_player_id", "open_line"], how="left")
    panel["n_close_at_open"] = panel["n_close_at_open"].fillna(0).astype(int)
    panel["is_same_line"] = panel["open_line"] == panel["close_modal_line"]
    panel["line_move"] = panel["close_modal_line"] - panel["open_line"]

    # Argon depth & dispersion guardrails
    n_b = panel["n_close_parent_books"]
    disp = panel["close_disp"]
    panel["passes_train_depth"] = n_b >= 2
    panel["passes_eval_depth"] = (n_b >= 4) & (((n_b == 4) & (disp <= 0.045)) | ((n_b >= 5) & (disp <= 0.060)))
    panel["is_thin_3book_era"] = n_b == 3

    counts["paired_open_close_rows"] = int(len(panel))
    counts["same_line_rows"] = int(panel["is_same_line"].sum())
    counts["passes_train_depth_rows"] = int(panel["passes_train_depth"].sum())
    counts["passes_eval_depth_rows"] = int(panel["passes_eval_depth"].sum())
    return panel.reset_index(drop=True), counts


BOXSCORE_DURATION_HOURS = 3.0
INJURY_ZERO_COLS = (
    "own_inj_listed",
    "own_inj_q_or_worse",
    "own_prac_dnp_or_lp",
    "team_out_count",
    "team_q_count",
    "team_missing_min_l10",
    "qb_inj_q_or_worse",
    "qb_prac_dnp_or_lp",
)


def assert_open_asof_discipline(df: pd.DataFrame, label: str = "dataset") -> dict:
    """Hard pipeline assert: max feature as-of timestamp <= is_open quote timestamp on every row."""
    if len(df) == 0:
        raise ValueError(f"OPEN_ASOF_EMPTY ({label}): cannot verify empty dataframe")
    if "open_upd_utc" not in df.columns:
        raise AssertionError(f"OPEN_ASOF_VIOLATION ({label}): missing open_upd_utc column")

    op_ts = pd.to_datetime(df["open_upd_utc"], utc=True, errors="coerce")
    n_open_na = int(op_ts.isna().sum())

    inj_cov = df["inj_covered"].fillna(0.0).to_numpy(dtype=float) == 1.0
    inj_ts = pd.to_datetime(df["inj_asof_utc"], utc=True, errors="coerce")
    n_inj_cov_na = int((inj_cov & inj_ts.isna()).sum())
    n_inj_leaked = int((inj_cov & inj_ts.notna() & (inj_ts > op_ts)).sum())
    n_uncov_has_ts = int(((~inj_cov) & inj_ts.notna()).sum())
    n_uncov_nonzero = 0
    for c in INJURY_ZERO_COLS:
        if c in df.columns:
            vals = pd.to_numeric(df[c], errors="coerce")
            n_uncov_nonzero += int(((~inj_cov) & (vals.isna() | (vals != 0.0))).sum())

    has_form = df["has_form"].fillna(0.0).to_numpy(dtype=float) == 1.0
    if "prior_boxscore_end_utc" in df.columns:
        pb_end = pd.to_datetime(df["prior_boxscore_end_utc"], utc=True, errors="coerce")
    else:
        pb_tip = pd.to_datetime(df["prior_boxscore_tip_utc"], utc=True, errors="coerce")
        pb_end = pb_tip + pd.Timedelta(hours=BOXSCORE_DURATION_HOURS)
    n_pb_na = int((has_form & pb_end.isna()).sum())
    n_pb_leaked = int((has_form & pb_end.notna() & (pb_end > op_ts)).sum())

    if "inj_min_asof_utc" in df.columns:
        inj_min_ts = pd.to_datetime(df["inj_min_asof_utc"], utc=True, errors="coerce")
        n_inj_min_leaked = int((inj_min_ts.notna() & (inj_min_ts > op_ts)).sum())
    else:
        inj_min_ts = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns, UTC]")
        n_inj_min_leaked = 0

    if "open_peer_max_upd_utc" in df.columns:
        peer_ts = pd.to_datetime(df["open_peer_max_upd_utc"], utc=True, errors="coerce")
        n_peer_leaked = int((peer_ts.notna() & (peer_ts > op_ts)).sum())
    else:
        peer_ts = pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns, UTC]")
        n_peer_leaked = 0

    max_ts = pd.concat(
        [
            inj_ts.where(inj_cov, pd.NaT),
            pb_end.where(has_form, pd.NaT),
            inj_min_ts.where(inj_cov, pd.NaT),
            peer_ts,
        ],
        axis=1,
    ).max(axis=1)
    n_max_leaked = int((max_ts.notna() & (max_ts > op_ts)).sum())

    total_viols = (
        n_open_na
        + n_inj_cov_na
        + n_inj_leaked
        + n_uncov_has_ts
        + n_uncov_nonzero
        + n_pb_na
        + n_pb_leaked
        + n_inj_min_leaked
        + n_peer_leaked
        + n_max_leaked
    )
    if total_viols > 0:
        raise AssertionError(
            f"OPEN_ASOF_VIOLATION ({label}): n={len(df)}, "
            f"open_na={n_open_na}, inj_cov_na={n_inj_cov_na}, inj_leaked={n_inj_leaked}, "
            f"uncov_has_ts={n_uncov_has_ts}, uncov_nonzero={n_uncov_nonzero}, "
            f"pb_na={n_pb_na}, pb_leaked={n_pb_leaked}, inj_min_leaked={n_inj_min_leaked}, "
            f"peer_leaked={n_peer_leaked}, max_leaked={n_max_leaked}"
        )

    def _age_summary(ts_s: pd.Series, mask: np.ndarray) -> dict:
        if int(mask.sum()) == 0:
            return {}
        age_h = (op_ts[mask] - ts_s[mask]).dt.total_seconds() / 3600.0
        qs = age_h.quantile([0.0, 0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99, 1.0])
        out_d = {str(k): round(float(v), 4) for k, v in qs.items()}
        out_d["mean"] = round(float(age_h.mean()), 4)
        return out_d

    return {
        "label": label,
        "n_rows": int(len(df)),
        "n_inj_covered": int(inj_cov.sum()),
        "n_inj_uncovered": int((~inj_cov).sum()),
        "pct_inj_covered": round(100.0 * float(inj_cov.mean()), 3),
        "n_has_form": int(has_form.sum()),
        "violations": {
            "open_ts_missing": n_open_na,
            "inj_cov_missing_ts": n_inj_cov_na,
            "inj_leaked_gt_open": n_inj_leaked,
            "uncov_has_ts": n_uncov_has_ts,
            "uncov_nonzero": n_uncov_nonzero,
            "pb_missing_ts": n_pb_na,
            "pb_leaked_gt_open": n_pb_leaked,
            "inj_min_leaked_gt_open": n_inj_min_leaked,
            "peer_leaked_gt_open": n_peer_leaked,
            "max_feature_leaked_gt_open": n_max_leaked,
        },
        "inj_age_at_open_hours": _age_summary(inj_ts, inj_cov),
        "max_feature_age_at_open_hours": _age_summary(max_ts, max_ts.notna().to_numpy()),
    }


def _select_open_injury_versions(
    reports_res: pd.DataFrame,
    queries_df: pd.DataFrame,
) -> tuple[dict[tuple[int, str, int], dict], pd.DataFrame]:
    """Select last official report version with report_ts <= open_upd_utc per (game_id, team, open_ns).

    If no report exists at or before open_upd_utc, or the latest report <= open_upd_utc
    has NOT_SUBMITTED for that team, no report is selected (no-report state).
    """
    if len(reports_res) == 0 or len(queries_df) == 0:
        return {}, pd.DataFrame(columns=["game_id", "team", "open_ns", "espn_id", "status", "report_id", "ts_utc"])

    r = reports_res.copy()
    r["gd_str"] = pd.to_datetime(r["game_date"]).dt.strftime("%Y-%m-%d")
    r["ts_utc"] = pd.to_datetime(r["ts_utc"], utc=True, errors="coerce")
    r = r[r["ts_utc"].notna() & r["m_a"].notna() & r["m_b"].notna()].copy()
    if len(r) == 0:
        return {}, pd.DataFrame(columns=["game_id", "team", "open_ns", "espn_id", "status", "report_id", "ts_utc"])

    r["ts_ns"] = r["ts_utc"].astype("int64")
    r["rid_str"] = r["report_id"].astype(str)
    ma = r["m_a"].astype(str)
    mb = r["m_b"].astype(str)
    r["t_lo"] = np.where(ma <= mb, ma, mb)
    r["t_hi"] = np.where(ma <= mb, mb, ma)
    r["is_ns"] = r["status"] == OA.R.NOT_SUBMITTED
    r["is_listed"] = r["status"].isin(OA.LISTED_STATUSES) & r["espn_id"].notna()

    # Pre-index per (gd_str, t_lo, t_hi): sorted list of timestamps & version payloads
    game_versions: dict[tuple[str, str, str], tuple[list[int], list[tuple]]] = {}
    for gkey, gdf in r.groupby(["gd_str", "t_lo", "t_hi"], sort=False):
        versions = []
        for (ts_ns, rid), vdf in gdf.groupby(["ts_ns", "rid_str"], sort=True):
            ts_utc = vdf["ts_utc"].iloc[0]
            per_team: dict[str, tuple[bool, list[tuple[int, str]]]] = {}
            for tcode, tdf in vdf.groupby("team_code", sort=False):
                known = not bool(tdf["is_ns"].any())
                if known:
                    sub_l = tdf[tdf["is_listed"]]
                    items = [(int(e), str(st)) for e, st in zip(sub_l["espn_id"], sub_l["status"])]
                else:
                    items = []
                per_team[str(tcode)] = (known, items)
            versions.append((int(ts_ns), str(rid), ts_utc, per_team))
        ts_list = [v[0] for v in versions]
        game_versions[(str(gkey[0]), str(gkey[1]), str(gkey[2]))] = (ts_list, versions)

    selected_meta: dict[tuple[int, str, int], dict] = {}
    listing_rows: list[tuple] = []

    for q in queries_df.itertuples(index=False):
        gid = int(q.game_id)
        team = str(q.team)
        opp = str(q.opp)
        gd_str = str(q.date)
        open_ns = int(q.open_ns)
        key = (gid, team, open_ns)

        t_lo, t_hi = (team, opp) if team <= opp else (opp, team)
        entry = game_versions.get((gd_str, t_lo, t_hi))
        if entry is None:
            continue
        ts_list, versions = entry
        idx = bisect.bisect_right(ts_list, open_ns) - 1
        if idx < 0:
            continue

        _, rid, newest_ts, per_team = versions[idx]
        t_info = per_team.get(team)
        if t_info is not None:
            known, items = t_info
            if not known:
                continue
        else:
            items = []

        selected_meta[key] = {"report_id": rid, "ts_utc": newest_ts}
        for e, st in items:
            listing_rows.append((gid, team, open_ns, e, st, rid, newest_ts))

    listing = pd.DataFrame(
        listing_rows,
        columns=["game_id", "team", "open_ns", "espn_id", "status", "report_id", "ts_utc"],
    )
    return selected_meta, listing


def _nba_official_injury_features(
    panel_df: pd.DataFrame,
    pb_real: pd.DataFrame,
    store_dir: Path,
) -> pd.DataFrame:
    """Strictly open-time PIT NBA official injury status & teammate missing minutes (as-of <= open_upd_utc)."""
    op_ts = pd.to_datetime(panel_df["open_upd_utc"], utc=True, errors="coerce")
    if op_ts.isna().any():
        raise ValueError(f"open_upd_utc has {int(op_ts.isna().sum())} NaT values")
    op_ns_arr = op_ts.astype("int64").to_numpy()

    # Pre-game prior L10 minutes per athlete strictly finished (tip + 3h <= open_upd_utc)
    played = pb_real[(~pb_real["did_not_play"].fillna(False).astype(bool)) & pb_real["minutes"].notna()].copy()
    played["g_dt"] = pd.to_datetime(played["game_date"].astype(str).str[:10]).astype("datetime64[ns]")
    played["pb_tip_utc"] = pd.to_datetime(played["game_date_time"], utc=True, errors="coerce")
    played["pb_end_utc"] = played["pb_tip_utc"] + pd.Timedelta(hours=BOXSCORE_DURATION_HOURS)
    played = played[played["pb_end_utc"].notna()].copy()
    played["min_val"] = pd.to_numeric(played["minutes"], errors="coerce").fillna(0.0)
    played = played.sort_values(["athlete_id", "pb_end_utc", "g_dt", "game_id"], kind="mergesort")
    played["min_l10_post"] = (
        played.groupby("athlete_id", sort=False)["min_val"]
        .transform(lambda s: s.rolling(10, min_periods=1).mean())
    )
    post_min = played[["athlete_id", "pb_end_utc", "min_l10_post"]].sort_values("pb_end_utc", kind="mergesort")

    # Team-game table for matchup lookup
    tg_home = pb_real[pb_real["home_away"] == "home"].drop_duplicates("game_id")[
        ["game_id", "game_date", "team_abbreviation"]
    ].rename(columns={"team_abbreviation": "home_abbr"})
    tg_away = pb_real[pb_real["home_away"] == "away"].drop_duplicates("game_id")[
        ["game_id", "team_abbreviation"]
    ].rename(columns={"team_abbreviation": "away_abbr"})
    g_both = tg_home.merge(tg_away, on="game_id", how="inner")
    g_both["home_c"] = g_both["home_abbr"].map(canon_nba_team)
    g_both["away_c"] = g_both["away_abbr"].map(canon_nba_team)
    g_both["date"] = g_both["game_date"].astype(str).str[:10]
    needed_gids = set(panel_df["game_id"].dropna().astype(int).unique())
    g_need = g_both[g_both["game_id"].isin(needed_gids)].copy()

    game_teams_map: dict[int, tuple[str, str, str]] = {}
    for r in g_need.itertuples(index=False):
        game_teams_map[int(r.game_id)] = (str(r.date), str(r.home_c), str(r.away_c))

    # Identify each player's team in that game from boxscore (never from BettingPros `team`!)
    pt_map = (
        pb_real[["game_id", "athlete_id", "team_abbreviation"]]
        .drop_duplicates(["game_id", "athlete_id"])
        .assign(team_c=lambda x: x["team_abbreviation"].map(canon_nba_team))
        .set_index(["game_id", "athlete_id"])["team_c"]
        .to_dict()
    )

    # Build unique (game_id, team, opp, date, open_ns) queries across panel_df
    q_recs = []
    row_keys: list[tuple[int, str, int] | None] = []
    for r, o_ns in zip(panel_df.itertuples(index=False), op_ns_arr):
        gid = int(r.game_id)
        eid = int(r.native_id)
        tm = pt_map.get((gid, eid))
        gt = game_teams_map.get(gid)
        if tm is None or gt is None:
            row_keys.append(None)
            continue
        gd_str, hc, ac = gt
        opp = ac if tm == hc else hc
        row_keys.append((gid, tm, int(o_ns)))
        q_recs.append((gid, tm, opp, gd_str, int(o_ns)))

    # Default no-report state: inj_covered = 0.0, all counts = 0.0
    n_rows = len(panel_df)
    out = pd.DataFrame(
        {
            "inj_covered": np.zeros(n_rows, dtype=float),
            "own_inj_listed": np.zeros(n_rows, dtype=float),
            "own_inj_q_or_worse": np.zeros(n_rows, dtype=float),
            "team_out_count": np.zeros(n_rows, dtype=float),
            "team_q_count": np.zeros(n_rows, dtype=float),
            "team_missing_min_l10": np.zeros(n_rows, dtype=float),
            "inj_report_id": pd.Series([None] * n_rows, index=panel_df.index, dtype="object"),
            "inj_asof_utc": pd.Series(pd.NaT, index=panel_df.index, dtype="datetime64[ns, UTC]"),
            "inj_min_asof_utc": pd.Series(pd.NaT, index=panel_df.index, dtype="datetime64[ns, UTC]"),
        },
        index=panel_df.index,
    )

    if not q_recs:
        return out

    queries_df = pd.DataFrame(q_recs, columns=["game_id", "team", "opp", "date", "open_ns"]).drop_duplicates()

    # Load banked official reports only for dates in panel_df (cached parquet if present)
    needed_dates = set(g_need["date"].unique())
    inj_dir = Path(store_dir) / "NBA" / "injuries" / "official"
    cons_cache = Path(store_dir) / "nba_official_injuries_all.parquet"
    res_cache = Path(store_dir) / "nba_official_injuries_resolved.parquet"
    if cons_cache.exists() and res_cache.exists():
        all_res = pd.read_parquet(res_cache)
        all_res["game_date"] = pd.to_datetime(all_res["game_date"])
        all_res["ts_utc"] = pd.to_datetime(all_res["ts_utc"], utc=True, errors="coerce")
        reports_res = all_res[all_res["game_date"].dt.strftime("%Y-%m-%d").isin(needed_dates)].copy()
        if len(reports_res) == 0:
            return out
    else:
        saving_full_res = False
        if cons_cache.exists():
            all_rep = pd.read_parquet(cons_cache)
            reports = all_rep.copy()
            saving_full_res = True
        else:
            frames = []
            for d in sorted(needed_dates):
                day_dir = inj_dir / d
                if not day_dir.exists():
                    continue
                for f in sorted(day_dir.glob("report_*.csv")):
                    df_r = pd.read_csv(f)
                    df_r["report_id"] = f"{d}/{f.stem}"
                    frames.append(df_r)
            if not frames:
                return out
            reports = pd.concat(frames, ignore_index=True)
            if len(needed_dates) >= 500:
                reports.to_parquet(cons_cache, index=False)

        if len(reports) == 0:
            return out

        reports["ts_utc"] = pd.to_datetime(reports["report_ts_et"], utc=True, errors="coerce")
        mt = reports["matchup"].astype(str).str.split("@", n=1, expand=True)
        reports["m_a"] = mt[0].map(canon_nba_team)
        reports["m_b"] = mt[1].map(canon_nba_team) if mt.shape[1] > 1 else None
        reports["game_date"] = pd.to_datetime(reports["game_date"])

        # Resolve names using NBA player_boxscores roster (schema expected by nba_injury_report.resolve_ids)
        rows_for_res = pb_real[
            ["game_id", "game_date_time", "athlete_id", "athlete_display_name", "team_abbreviation"]
        ].dropna().copy()
        rows_for_res["player_id"] = rows_for_res["athlete_id"].astype(int)
        rows_for_res["name"] = rows_for_res["athlete_display_name"].astype(str)
        rows_for_res["team"] = rows_for_res["team_abbreviation"].map(canon_nba_team)
        rows_for_res["tip_sort"] = pd.to_datetime(rows_for_res["game_date_time"], utc=True, errors="coerce")
        rows_for_res = rows_for_res[["game_id", "tip_sort", "player_id", "name", "team"]].dropna(subset=["team"])
        reports_res, _ = OA.resolve(reports, rows_for_res)
        if saving_full_res:
            reports_res.to_parquet(res_cache, index=False)
            reports_res = reports_res[reports_res["game_date"].dt.strftime("%Y-%m-%d").isin(needed_dates)].copy()
            if len(reports_res) == 0:
                return out

    selected_meta, listing = _select_open_injury_versions(reports_res, queries_df)
    if not selected_meta:
        return out

    # Attach strictly prior trailing L10 minutes (pb_end_utc <= open_upd_utc) to listed players
    if len(listing):
        lst = listing.copy()
        lst["open_upd_utc"] = pd.to_datetime(lst["open_ns"], unit="ns", utc=True)
        lst = lst.sort_values("open_upd_utc", kind="mergesort")
        lst = pd.merge_asof(
            lst,
            post_min.rename(columns={"athlete_id": "espn_id"}),
            left_on="open_upd_utc",
            right_on="pb_end_utc",
            by="espn_id",
            allow_exact_matches=True,
            direction="backward",
        )
        lst["min_l10_post"] = lst["min_l10_post"].fillna(0.0)
        lst["is_out_d"] = lst["status"].isin(["Out", "Doubtful"]).astype(float)
        lst["is_q"] = (lst["status"] == "Questionable").astype(float)
        lst["miss_min"] = lst["is_out_d"] * lst["min_l10_post"]
        lst["miss_min_end_utc"] = lst["pb_end_utc"].where(lst["is_out_d"] > 0, pd.NaT)

        team_agg = (
            lst.groupby(["game_id", "team", "open_ns"], as_index=False)
            .agg(
                team_out_count=("is_out_d", "sum"),
                team_q_count=("is_q", "sum"),
                team_missing_min_l10=("miss_min", "sum"),
                inj_min_asof_utc=("miss_min_end_utc", "max"),
            )
        )
        team_map = team_agg.set_index(["game_id", "team", "open_ns"]).to_dict("index")
        own_map = {
            (int(g), int(o_ns), int(e)): OA.STATUS_CODE[s]
            for g, o_ns, e, s in zip(lst["game_id"], lst["open_ns"], lst["espn_id"], lst["status"])
        }
    else:
        team_map = {}
        own_map = {}

    cov_arr = np.zeros(n_rows, dtype=float)
    own_lst = np.zeros(n_rows, dtype=float)
    own_qw = np.zeros(n_rows, dtype=float)
    t_out = np.zeros(n_rows, dtype=float)
    t_q = np.zeros(n_rows, dtype=float)
    t_min = np.zeros(n_rows, dtype=float)
    rep_ids: list[str | None] = [None] * n_rows
    rep_ts_list: list = [pd.NaT] * n_rows
    min_ts_list: list = [pd.NaT] * n_rows

    for idx, (r, key) in enumerate(zip(panel_df.itertuples(index=False), row_keys)):
        if key is None:
            continue
        meta_q = selected_meta.get(key)
        if meta_q is None:
            # No pre-open report -> keep no-report state (inj_covered=0.0, all counts=0.0)
            continue

        gid = int(r.game_id)
        eid = int(r.native_id)
        _, _, o_ns = key
        cov_arr[idx] = 1.0
        rep_ids[idx] = meta_q["report_id"]
        rep_ts_list[idx] = meta_q["ts_utc"]

        st_code = own_map.get((gid, o_ns, eid), 0)
        own_lst[idx] = 1.0 if st_code > 0 else 0.0
        own_qw[idx] = 1.0 if st_code >= OA.STATUS_CODE["Questionable"] else 0.0
        ta = team_map.get(key)
        if ta is not None:
            own_out = 1.0 if st_code >= OA.STATUS_CODE["Doubtful"] else 0.0
            own_q = 1.0 if st_code == OA.STATUS_CODE["Questionable"] else 0.0
            t_out[idx] = max(0.0, float(ta["team_out_count"]) - own_out)
            t_q[idx] = max(0.0, float(ta["team_q_count"]) - own_q)
            t_min[idx] = float(ta["team_missing_min_l10"])
            min_ts_list[idx] = ta["inj_min_asof_utc"]

    out["inj_covered"] = cov_arr
    out["own_inj_listed"] = own_lst
    out["own_inj_q_or_worse"] = own_qw
    out["team_out_count"] = t_out
    out["team_q_count"] = t_q
    out["team_missing_min_l10"] = t_min
    out["inj_report_id"] = pd.Series(rep_ids, index=panel_df.index, dtype="object")
    out["inj_asof_utc"] = pd.to_datetime(pd.Series(rep_ts_list, index=panel_df.index), utc=True, errors="coerce")
    out["inj_min_asof_utc"] = pd.to_datetime(pd.Series(min_ts_list, index=panel_df.index), utc=True, errors="coerce")
    return out


def build_nba_pit_features(
    panel_df: pd.DataFrame,
    player_boxscores: pd.DataFrame,
    stat_col: str,
    store_dir: Path,
) -> pd.DataFrame:
    """Compute strictly open-time PIT NBA features (boxscore end <= open_upd_utc, injuries <= open_upd_utc)."""
    op_ts = pd.to_datetime(panel_df["open_upd_utc"], utc=True, errors="coerce")
    if op_ts.isna().any():
        raise ValueError(f"build_nba_pit_features: open_upd_utc has {int(op_ts.isna().sum())} NaT values")

    pb_real = player_boxscores[
        player_boxscores["season_type"].isin([2, 3, 5])
        & player_boxscores["athlete_id"].notna()
        & player_boxscores["game_id"].notna()
    ].copy()
    played = pb_real[(~pb_real["did_not_play"].fillna(False).astype(bool)) & pb_real["minutes"].notna()].copy()
    played["g_dt"] = pd.to_datetime(played["game_date"].astype(str).str[:10]).astype("datetime64[ns]")
    played["athlete_id"] = played["athlete_id"].astype(int)
    played["stat_val"] = pd.to_numeric(played[stat_col], errors="coerce")
    played["min_val"] = pd.to_numeric(played["minutes"], errors="coerce")
    played["prior_boxscore_tip_utc"] = pd.to_datetime(played["game_date_time"], utc=True, errors="coerce")
    played["prior_boxscore_end_utc"] = played["prior_boxscore_tip_utc"] + pd.Timedelta(hours=BOXSCORE_DURATION_HOURS)
    played = played.dropna(subset=["stat_val", "min_val", "prior_boxscore_end_utc"]).sort_values(
        ["athlete_id", "prior_boxscore_end_utc", "g_dt", "game_id"], kind="mergesort"
    )

    by = played.groupby("athlete_id", sort=False)
    played["stat_l5"] = by["stat_val"].transform(lambda s: s.rolling(5, min_periods=1).mean())
    played["stat_l10"] = by["stat_val"].transform(lambda s: s.rolling(10, min_periods=1).mean())
    played["stat_l20"] = by["stat_val"].transform(lambda s: s.rolling(20, min_periods=1).mean())
    played["stat_sd20"] = by["stat_val"].transform(lambda s: s.rolling(20, min_periods=5).std())
    played["min_l5"] = by["min_val"].transform(lambda s: s.rolling(5, min_periods=1).mean())
    played["min_l20"] = by["min_val"].transform(lambda s: s.rolling(20, min_periods=1).mean())
    played["n_prior_games"] = by.cumcount() + 1
    played["last_g_dt"] = played["g_dt"]

    # Games in last 7 days per team (strictly finished <= open_upd_utc and strictly prior g_dt < target_dt)
    tg = played[["game_id", "g_dt", "prior_boxscore_end_utc", "team_abbreviation"]].drop_duplicates(
        ["game_id", "team_abbreviation"]
    ).copy()
    tg["team_c"] = tg["team_abbreviation"].map(canon_nba_team)
    tg = tg[tg["team_c"].notna()].sort_values(["team_c", "g_dt", "prior_boxscore_end_utc", "game_id"], kind="mergesort")
    t_days_map = {
        t: (
            g["g_dt"].to_numpy().astype("datetime64[D]").astype("int64"),
            g["prior_boxscore_end_utc"].astype("int64").to_numpy(),
        )
        for t, g in tg.groupby("team_c")
    }

    # Player team & home flag per game (known from schedule/matchup)
    pt = pb_real[["game_id", "athlete_id", "team_abbreviation", "home_away", "game_date"]].drop_duplicates(
        ["game_id", "athlete_id"]
    )
    pt["athlete_id"] = pt["athlete_id"].astype(int)
    pt["team_c"] = pt["team_abbreviation"].map(canon_nba_team)
    pt["is_home"] = (pt["home_away"] == "home").astype(float)
    pt["target_dt"] = pd.to_datetime(pt["game_date"].astype(str).str[:10]).astype("datetime64[ns]")

    q = panel_df[["game_id", "native_id", "open_line"]].copy()
    q["_row_pos"] = np.arange(len(q))
    q["athlete_id"] = q["native_id"].astype(int)
    q["open_upd_utc"] = op_ts.to_numpy()
    q["open_upd_utc"] = pd.to_datetime(q["open_upd_utc"], utc=True)
    q = q.merge(pt[["game_id", "athlete_id", "team_c", "is_home", "target_dt"]], on=["game_id", "athlete_id"], how="left")
    q["target_dt"] = q["target_dt"].fillna(pd.to_datetime(panel_df["g_date"].astype(str).str[:10]).astype("datetime64[ns]"))

    q_sorted = q.sort_values("open_upd_utc", kind="mergesort")
    played_asof = played[
        ["athlete_id", "g_dt", "stat_l5", "stat_l10", "stat_l20", "stat_sd20", "min_l5", "min_l20",
         "n_prior_games", "last_g_dt", "prior_boxscore_tip_utc", "prior_boxscore_end_utc"]
    ].sort_values("prior_boxscore_end_utc", kind="mergesort")

    m = pd.merge_asof(
        q_sorted,
        played_asof,
        left_on="open_upd_utc",
        right_on="prior_boxscore_end_utc",
        by="athlete_id",
        allow_exact_matches=True,
        direction="backward",
    ).sort_values("_row_pos")

    # Rest days & games in last 7 days (strictly finished <= open_upd_utc and strictly prior date)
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
    ratio = m["min_l5"].to_numpy(float) / np.where(m["min_l20"].to_numpy(float) > 0, m["min_l20"].to_numpy(float), np.nan)
    usage_ratio = np.clip(np.where(np.isfinite(ratio), np.log(np.clip(ratio, 0.3, 3.0)), 0.0), -1.0, 1.0)

    inj = _nba_official_injury_features(panel_df, pb_real, store_dir)

    feat = pd.DataFrame(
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
            "inj_covered": inj["inj_covered"].to_numpy(float),
            "own_inj_listed": inj["own_inj_listed"].to_numpy(float),
            "own_inj_q_or_worse": inj["own_inj_q_or_worse"].to_numpy(float),
            "team_out_count": inj["team_out_count"].to_numpy(float),
            "team_q_count": inj["team_q_count"].to_numpy(float),
            "team_missing_min_l10": inj["team_missing_min_l10"].to_numpy(float),
            "inj_report_id": inj["inj_report_id"].to_numpy(),
            "inj_asof_utc": pd.to_datetime(inj["inj_asof_utc"].to_numpy(), utc=True),
            "inj_min_asof_utc": pd.to_datetime(inj["inj_min_asof_utc"].to_numpy(), utc=True),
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
    return feat


def build_nhl_pit_features(
    panel_df: pd.DataFrame,
    games: pd.DataFrame,
    skaters: pd.DataFrame,
    goalies: pd.DataFrame,
    assist_split: pd.DataFrame,
    stat_col: str,
) -> pd.DataFrame:
    """Compute strictly point-in-time NHL features (games strictly < target_game_date).

    Includes adopted Nov 25 primary/secondary assist split for assists, and prior-games
    opponent shots-against / goalie workload context for SOG.
    """
    g_real = games[games["game_type"].isin([2, 3])][
        ["game_id", "date", "away_abbr", "home_abbr", "away_sog", "home_sog", "away_score", "home_score"]
    ].drop_duplicates("game_id").copy()
    g_real["g_dt"] = pd.to_datetime(g_real["date"].astype(str).str[:10]).astype("datetime64[ns]")
    g_real["away_c"] = [canon_nhl_team(t, d) for t, d in zip(g_real["away_abbr"], g_real["date"])]
    g_real["home_c"] = [canon_nhl_team(t, d) for t, d in zip(g_real["home_abbr"], g_real["date"])]

    sk = skaters.merge(g_real[["game_id", "g_dt", "date", "away_c", "home_c"]], on="game_id", how="inner", suffixes=("_s", ""))
    if "played" in sk.columns:
        sk = sk[sk["played"].fillna(True).astype(bool)]
    sk = sk[sk["toi_sec"].notna() & (pd.to_numeric(sk["toi_sec"], errors="coerce") > 0)].copy()
    sk["player_id"] = sk["player_id"].astype(int)
    sk["stat_val"] = pd.to_numeric(sk[stat_col], errors="coerce")
    sk["toi_min"] = pd.to_numeric(sk["toi_sec"], errors="coerce") / 60.0
    sk["sog_val"] = pd.to_numeric(sk["sog"], errors="coerce")
    sk["goals_val"] = pd.to_numeric(sk["goals"], errors="coerce")

    # Merge adopted Nov 25 primary/secondary assist split strictly on (game_id, player_id)
    asplit = assist_split[["game_id", "player_id", "primary_assists", "secondary_assists"]].drop_duplicates(
        ["game_id", "player_id"]
    )
    sk = sk.merge(asplit, on=["game_id", "player_id"], how="left")
    sk["primary_assists"] = pd.to_numeric(sk["primary_assists"], errors="coerce")
    sk["secondary_assists"] = pd.to_numeric(sk["secondary_assists"], errors="coerce")

    sk = sk.dropna(subset=["stat_val", "toi_min"]).sort_values(["player_id", "g_dt", "game_id"], kind="mergesort")
    by = sk.groupby("player_id", sort=False)
    sk["stat_l5"] = by["stat_val"].transform(lambda s: s.rolling(5, min_periods=1).mean())
    sk["stat_l10"] = by["stat_val"].transform(lambda s: s.rolling(10, min_periods=1).mean())
    sk["stat_l20"] = by["stat_val"].transform(lambda s: s.rolling(20, min_periods=1).mean())
    sk["stat_sd20"] = by["stat_val"].transform(lambda s: s.rolling(20, min_periods=5).std())
    sk["toi_l5"] = by["toi_min"].transform(lambda s: s.rolling(5, min_periods=1).mean())
    sk["toi_l20"] = by["toi_min"].transform(lambda s: s.rolling(20, min_periods=1).mean())
    sk["sog_l20"] = by["sog_val"].transform(lambda s: s.rolling(20, min_periods=1).mean())
    sk["prim_ast_l10"] = by["primary_assists"].transform(lambda s: s.rolling(10, min_periods=1).mean())
    sk["sec_ast_l10"] = by["secondary_assists"].transform(lambda s: s.rolling(10, min_periods=1).mean())
    sk["prim_ast_l20"] = by["primary_assists"].transform(lambda s: s.rolling(20, min_periods=1).mean())
    sk["tot_ast_l20"] = by["stat_val"].transform(lambda s: s.rolling(20, min_periods=1).mean())
    sk["n_prior_games"] = by.cumcount() + 1
    sk["last_g_dt"] = sk["g_dt"]

    # Opponent shots-against & goals-against L10 strictly from prior games
    opp_home = g_real[["game_id", "g_dt", "home_c", "away_sog", "away_score"]].rename(
        columns={"home_c": "opp_c", "away_sog": "opp_sa", "away_score": "opp_ga"}
    )
    opp_away = g_real[["game_id", "g_dt", "away_c", "home_sog", "home_score"]].rename(
        columns={"away_c": "opp_c", "home_sog": "opp_sa", "home_score": "opp_ga"}
    )
    opp_g = pd.concat([opp_home, opp_away], ignore_index=True).sort_values(["opp_c", "g_dt", "game_id"], kind="mergesort")
    opp_g["opp_sa_l10"] = opp_g.groupby("opp_c", sort=False)["opp_sa"].transform(
        lambda s: s.rolling(10, min_periods=1).mean()
    )
    opp_g["opp_ga_l10"] = opp_g.groupby("opp_c", sort=False)["opp_ga"].transform(
        lambda s: s.rolling(10, min_periods=1).mean()
    )
    t_days_map = {t: g["g_dt"].to_numpy().astype("datetime64[D]").astype("int64") for t, g in opp_g.groupby("opp_c")}

    # Player team / opp / is_home per game (from skater boxscore, fallback to event away/home)
    sk_meta = sk[["game_id", "player_id", "team_abbr", "is_home", "date", "away_c", "home_c"]].drop_duplicates(
        ["game_id", "player_id"]
    )
    sk_meta["team_c"] = [canon_nhl_team(t, d) for t, d in zip(sk_meta["team_abbr"], sk_meta["date"])]
    sk_meta["opp_c"] = np.where(sk_meta["is_home"].astype(bool), sk_meta["away_c"], sk_meta["home_c"])

    q = panel_df[["game_id", "native_id", "open_line", "g_date"]].copy()
    q["_row_pos"] = np.arange(len(q))
    q["player_id"] = q["native_id"].astype(int)
    q = q.merge(sk_meta[["game_id", "player_id", "team_c", "opp_c", "is_home"]], on=["game_id", "player_id"], how="left")
    q["target_dt"] = pd.to_datetime(q["g_date"].astype(str).str[:10]).astype("datetime64[ns]")

    q_sorted = q.sort_values("target_dt", kind="mergesort")
    sk_asof = sk[
        ["player_id", "g_dt", "stat_l5", "stat_l10", "stat_l20", "stat_sd20", "toi_l5", "toi_l20",
         "sog_l20", "prim_ast_l10", "sec_ast_l10", "prim_ast_l20", "tot_ast_l20", "n_prior_games", "last_g_dt"]
    ].sort_values("g_dt", kind="mergesort")

    m = pd.merge_asof(
        q_sorted,
        sk_asof,
        left_on="target_dt",
        right_on="g_dt",
        by="player_id",
        allow_exact_matches=False,
        direction="backward",
    )

    # Opponent prior game stats asof
    opp_asof = opp_g[["opp_c", "g_dt", "opp_sa_l10", "opp_ga_l10"]].dropna(subset=["opp_c"]).sort_values("g_dt", kind="mergesort")
    m_with_opp = m[m["opp_c"].notna()].sort_values("target_dt", kind="mergesort")
    m_no_opp = m[m["opp_c"].isna()].copy()
    m_with_opp = pd.merge_asof(
        m_with_opp,
        opp_asof,
        left_on="target_dt",
        right_on="g_dt",
        by="opp_c",
        allow_exact_matches=False,
        direction="backward",
        suffixes=("", "_opp"),
    )
    m_no_opp["opp_sa_l10"] = np.nan
    m_no_opp["opp_ga_l10"] = np.nan
    m = pd.concat([m_with_opp, m_no_opp], ignore_index=True).sort_values("_row_pos")

    # Goalie prior-games starter workload & save-rate context for opponent team (strictly < target_dt)
    gl = goalies.merge(g_real[["game_id", "g_dt", "date", "away_c", "home_c"]], on="game_id", how="inner", suffixes=("_g", ""))
    gl = gl[gl["toi_sec"].notna() & (pd.to_numeric(gl["toi_sec"], errors="coerce") > 0)].copy()
    gl["team_c"] = [canon_nhl_team(t, d) for t, d in zip(gl["team_abbr"], gl["date"])]
    gl["sa"] = pd.to_numeric(gl["shots_against"], errors="coerce")
    gl["ga"] = pd.to_numeric(gl["goals_against"], errors="coerce") if "goals_against" in gl.columns else np.nan
    gl["is_starter"] = (
        gl["starter"].astype("boolean").fillna(False).astype(bool).astype(float)
        if "starter" in gl.columns
        else 0.5
    )
    gl_team = (
        gl.groupby(["team_c", "game_id", "g_dt"], as_index=False)
        .agg(sa=("sa", "sum"), ga=("ga", "sum"), starter_toi=("toi_sec", "max"))
        .sort_values(["team_c", "g_dt", "game_id"], kind="mergesort")
    )
    gl_team["sv_pct"] = np.where(gl_team["sa"] > 0, (gl_team["sa"] - gl_team["ga"]) / gl_team["sa"], np.nan)
    gl_team["opp_goalie_sv_pct_l10"] = gl_team.groupby("team_c", sort=False)["sv_pct"].transform(
        lambda s: s.rolling(10, min_periods=3).mean()
    )
    gl_asof = gl_team[["team_c", "g_dt", "opp_goalie_sv_pct_l10"]].rename(columns={"team_c": "opp_c"}).sort_values(
        "g_dt", kind="mergesort"
    )
    m_wo = m[m["opp_c"].notna()].sort_values("target_dt", kind="mergesort")
    m_no = m[m["opp_c"].isna()].copy()
    m_wo = pd.merge_asof(
        m_wo,
        gl_asof,
        left_on="target_dt",
        right_on="g_dt",
        by="opp_c",
        allow_exact_matches=False,
        direction="backward",
        suffixes=("", "_gl"),
    )
    m_no["opp_goalie_sv_pct_l10"] = np.nan
    m = pd.concat([m_wo, m_no], ignore_index=True).sort_values("_row_pos")

    q_day = m["target_dt"].to_numpy().astype("datetime64[D]").astype("int64")
    last_day = m["last_g_dt"].to_numpy().astype("datetime64[D]").astype("int64")
    rest = np.where(m["last_g_dt"].notna(), np.clip(q_day - last_day, 0, 7), 7.0)
    is_b2b = (rest == 1).astype(float)

    g7 = np.zeros(len(m), dtype=float)
    for idx, (tm, d_int) in enumerate(zip(m["team_c"], q_day)):
        arr = t_days_map.get(tm)
        if arr is not None:
            hi = np.searchsorted(arr, d_int, side="left")
            lo = np.searchsorted(arr, d_int - 7, side="left")
            g7[idx] = float(hi - lo)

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

    tot20 = m["tot_ast_l20"].to_numpy(float)
    prim20 = m["prim_ast_l20"].to_numpy(float)
    prim_share_l20 = np.full(len(m), np.nan)
    ok_ast = np.isfinite(tot20) & (tot20 > 0.05) & np.isfinite(prim20)
    prim_share_l20[ok_ast] = prim20[ok_ast] / tot20[ok_ast]

    feat = pd.DataFrame(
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
            "prim_ast_l10": m["prim_ast_l10"].to_numpy(float),
            "sec_ast_l10": m["sec_ast_l10"].to_numpy(float),
            "primary_share_l20": prim_share_l20,
            "prior_boxscore_last_date": np.where(
                m["last_g_dt"].notna(),
                m["last_g_dt"].dt.strftime("%Y-%m-%d"),
                None,
            ),
        },
        index=panel_df.index,
    )
    return feat


def assemble_family_dataset(
    series: str,
    dedup_table: pd.DataFrame,
    crosswalk: pd.DataFrame,
    game_matches: pd.DataFrame,
    coverage_info: dict,
    cache_dir: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """Build full PIT-joined dataset and separate push frame for one Build 1 family."""
    if not coverage_info.get("passes_bar", False):
        raise RuntimeError(
            f"FAIL_CLOSED: {series} failed 95% crosswalk bar ({coverage_info.get('joint_coverage_rate')})"
        )

    meta = SERIES_META[series]
    cdir = Path(cache_dir) if cache_dir is not None else DEFAULT_CACHE_DIR
    cols = [
        "date", "event_id", "scheduled", "season_type", "away", "home", "player_id",
        "line", "side", "book_id", "book", "book_kind", "odds", "is_main", "is_open", "updated",
    ]
    df = load_series(series, cache_dir=cdir, columns=cols)
    panel, panel_counts = build_open_close_panels(df, dedup_table)
    del df

    gm_ok = game_matches[game_matches["game_id"].notna()][["event_id", "game_id", "g_date"]].drop_duplicates("event_id")
    native_col = "espn_id" if meta["sport"] == "NBA" else "nhl_player_id"
    xw_ok = crosswalk[crosswalk["status"] == "ok"][["bp_player_id", native_col]].rename(
        columns={native_col: "native_id"}
    )

    panel = panel.merge(gm_ok, on="event_id", how="inner")
    panel = panel.merge(xw_ok, on="bp_player_id", how="inner")
    panel["game_id"] = panel["game_id"].astype(int)
    panel["native_id"] = panel["native_id"].astype(int)
    panel["date"] = panel["date"].astype(str).str[:10]
    panel["g_date"] = panel["g_date"].astype(str).str[:10]
    panel["season"] = _season_start_year(panel["g_date"])
    panel["family"] = series
    panel["stat"] = meta["stat"]
    panel["row_id"] = [f"{series}:{e}:{p}" for e, p in zip(panel["event_id"], panel["bp_player_id"])]

    if meta["sport"] == "NBA":
        nba = load_nba_outside_assets(cache_dir=cdir)
        pb = nba["player_boxscores"]
        pb_real = pb[pb["season_type"].isin([2, 3, 5]) & pb["athlete_id"].notna() & pb["game_id"].notna()].copy()
        pb_real["athlete_id"] = pb_real["athlete_id"].astype(int)
        pb_real["game_id"] = pb_real["game_id"].astype(int)
        out_box = pb_real[["game_id", "athlete_id", "did_not_play", "minutes", meta["box_col"]]].rename(
            columns={"athlete_id": "native_id", meta["box_col"]: "actual"}
        )
        out_box["is_dnp"] = out_box["did_not_play"].fillna(False).astype(bool) | out_box["minutes"].isna()
        panel = panel.merge(out_box[["game_id", "native_id", "actual", "is_dnp"]], on=["game_id", "native_id"], how="left")
        panel["is_dnp"] = panel["is_dnp"].astype("boolean").fillna(True).astype(bool)
        panel["actual"] = pd.to_numeric(panel["actual"], errors="coerce")

        # Sync official injury CSVs if needed and compute PIT features
        sync_nba_official_injuries(panel["g_date"].unique(), cache_dir=cdir)
        feat = build_nba_pit_features(panel, pb_real, meta["box_col"], cdir)
    else:
        nhl = load_nhl_outside_assets(cache_dir=cdir)
        sk = nhl["skaters"].copy()
        sk = sk[sk["game_id"].notna() & sk["player_id"].notna()].copy()
        sk["game_id"] = sk["game_id"].astype(int)
        sk["player_id"] = sk["player_id"].astype(int)
        out_box = sk[["game_id", "player_id", "played", "toi_sec", meta["box_col"]]].rename(
            columns={"player_id": "native_id", meta["box_col"]: "actual"}
        )
        played_flag = out_box["played"].fillna(True).astype(bool) & (pd.to_numeric(out_box["toi_sec"], errors="coerce") > 0)
        out_box["is_dnp"] = ~played_flag
        panel = panel.merge(out_box[["game_id", "native_id", "actual", "is_dnp"]], on=["game_id", "native_id"], how="left")
        panel["is_dnp"] = panel["is_dnp"].astype("boolean").fillna(True).astype(bool)
        panel["actual"] = pd.to_numeric(panel["actual"], errors="coerce")

        feat = build_nhl_pit_features(
            panel, nhl["games"], nhl["skaters"], nhl["goalies"], nhl["assist_split"], meta["box_col"]
        )

    panel = pd.concat([panel, feat], axis=1)

    # Void DNPs; separate exact pushes from binary outcome labels
    n_joined = len(panel)
    n_dnp = int(panel["is_dnp"].sum())
    graded = panel[~panel["is_dnp"] & panel["actual"].notna()].copy()
    is_push_open = np.isclose(graded["actual"].to_numpy(float), graded["open_line"].to_numpy(float))
    pushes_df = graded[is_push_open].copy()
    non_push = graded[~is_push_open].copy()
    non_push["y_open"] = (non_push["actual"].to_numpy(float) > non_push["open_line"].to_numpy(float)).astype(float)
    non_push["is_push_modal"] = np.isclose(non_push["actual"].to_numpy(float), non_push["close_modal_line"].to_numpy(float))
    non_push["y_modal"] = np.where(
        non_push["is_push_modal"],
        np.nan,
        (non_push["actual"].to_numpy(float) > non_push["close_modal_line"].to_numpy(float)).astype(float),
    )

    asof_audit = None
    if meta["sport"] == "NBA":
        asof_audit = assert_open_asof_discipline(non_push, label=f"{series}:non_push")
        if len(pushes_df):
            assert_open_asof_discipline(pushes_df, label=f"{series}:pushes")

    manifest = {
        "series": series,
        "sport": meta["sport"],
        "stat": meta["stat"],
        **panel_counts,
        "n_crosswalked_joined": int(n_joined),
        "n_dnp_voided": int(n_dnp),
        "n_pushes_excluded": int(len(pushes_df)),
        "n_non_push_graded": int(len(non_push)),
        "n_eval_depth_non_push": int(non_push["passes_eval_depth"].sum()),
        "date_min": str(non_push["date"].min()) if len(non_push) else None,
        "date_max": str(non_push["date"].max()) if len(non_push) else None,
        "seasons": {str(int(k)): int(v) for k, v in non_push["season"].value_counts().sort_index().items()},
        "eval_depth_by_season": {
            str(int(k)): int(v)
            for k, v in non_push[non_push["passes_eval_depth"]]["season"].value_counts().sort_index().items()
        },
        "feature_non_null_rates": {
            c: round(float(non_push[c].notna().mean()), 4) for c in feat.columns
        },
        "open_asof_audit": asof_audit,
    }
    return non_push.reset_index(drop=True), pushes_df.reset_index(drop=True), manifest
