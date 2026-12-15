"""Change A: Contemporaneous consensus-at-open features and stale-open fire guard.

Strict open-as-of discipline:
  For an opening quote at timestamp `open_upd_utc` on `(event_id, bp_player_id, open_line)`,
  contemporaneous peer quotes are other deduplicated reference parent books (`is_open == False`,
  `is_reference_book == True`, `parent_book_id != open_parent_book_id`) on the same
  `(event_id, bp_player_id, open_line)` whose two-sided `updated` timestamp lies strictly in
  `[open_upd_utc - window_min, open_upd_utc]` — NEVER after `open_upd_utc`.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from modeling.build1.book_dedup import apply_parent_book_map
from modeling.build1.crosswalks import PREGAME_GRACE_MIN
from modeling.build1.datasets import _shin_fair_over_vec
from modeling.build1.library_io import MAX_TWO_WAY_HOLD, PLACEHOLDER_HIGH, PLACEHOLDER_LOW

OPEN_CONSENSUS_WINDOWS = (15, 30, 60)
STALE_GUARD_TAUS = (0.50, 0.70, 0.85, 1.00)

OPEN_CONSENSUS_FEATURES = [
    "has_open_peer_cons",
    "open_peer_depth",
    "open_cons_dist",
    "open_age_rank",
]


def build_open_consensus_features(
    raw_df: pd.DataFrame,
    panel_df: pd.DataFrame,
    dedup_table: pd.DataFrame,
    window_min: int = 60,
    grace_min: float = PREGAME_GRACE_MIN,
) -> pd.DataFrame:
    """Compute strictly pre/at-open contemporaneous peer consensus features for each row in `panel_df`.

    Columns returned (indexed like `panel_df`):
      - has_open_peer_cons: 1.0 if >= 1 peer reference parent book quoted the same open_line in
        [open_upd_utc - window_min, open_upd_utc], else 0.0
      - open_peer_depth: count of distinct peer parent books in that window (0.0 when none)
      - p_peer_cons_open: median Shin fair P(over) across those peer books (NaN when none)
      - open_cons_dist: p_open - p_peer_cons_open (0.0 when none)
      - open_age_rank: open's age rank among [open + peers] in window, in [0.5, 1.0] (0.5 when no peers)
      - open_peer_max_upd_utc: max peer timestamp used (NaT when none; asserted <= open_upd_utc)
    """
    assert "team" not in raw_df.columns, "BettingPros team column must be dropped on read"
    n_rows = len(panel_df)
    empty_out = pd.DataFrame(
        {
            "has_open_peer_cons": np.zeros(n_rows, dtype=float),
            "open_peer_depth": np.zeros(n_rows, dtype=float),
            "p_peer_cons_open": np.full(n_rows, np.nan, dtype=float),
            "open_cons_dist": np.zeros(n_rows, dtype=float),
            "open_age_rank": np.full(n_rows, 0.5, dtype=float),
            "open_peer_max_upd_utc": pd.Series(pd.NaT, index=panel_df.index, dtype="datetime64[ns, UTC]"),
        },
        index=panel_df.index,
    )
    if n_rows == 0 or len(raw_df) == 0:
        return empty_out

    d = raw_df.copy()
    if "season_type" in d.columns:
        d = d[d["season_type"].astype(str).str.upper() != "PRE"].copy()
    d["odds"] = pd.to_numeric(d["odds"], errors="coerce")
    d["line"] = pd.to_numeric(d["line"], errors="coerce")
    valid = (
        d["odds"].notna()
        & d["line"].notna()
        & (d["odds"] > PLACEHOLDER_LOW)
        & (d["odds"] < PLACEHOLDER_HIGH)
        & (d["odds"].abs() >= 100)
    )
    d = d[valid].copy()
    if len(d) == 0:
        return empty_out

    d["sched_utc"] = pd.to_datetime(d["scheduled"], utc=True, errors="coerce", format="mixed")
    d["upd_utc"] = pd.to_datetime(d["updated"], utc=True, errors="coerce", format="mixed")
    late = d["upd_utc"].notna() & d["sched_utc"].notna() & (
        ((d["upd_utc"] - d["sched_utc"]).dt.total_seconds() / 60.0) > grace_min
    )
    d = d[~late & d["upd_utc"].notna()].copy()
    d["side_n"] = d["side"].astype(str).str.strip().str.lower()
    d = d[d["side_n"].isin(["over", "under"])].copy()
    d["bp_player_id"] = pd.to_numeric(d["player_id"], errors="coerce").astype("Int64")
    d = d[d["bp_player_id"].notna()].copy()
    d["bp_player_id"] = d["bp_player_id"].astype(int)

    # Filter to events & players present in panel_df before heavy dedup/devig
    panel_eids = set(panel_df["event_id"].unique())
    panel_pids = set(panel_df["bp_player_id"].unique())
    d = d[d["event_id"].isin(panel_eids) & d["bp_player_id"].isin(panel_pids)].copy()
    if len(d) == 0:
        return empty_out

    d = apply_parent_book_map(d, dedup_table)
    is_open = d["is_open"].fillna(False).astype(bool)
    peer = d[(~is_open) & d["is_reference_book"]].copy()
    if len(peer) == 0:
        return empty_out

    peer["is_canon_parent"] = (peer["book_id"].astype(int) == peer["parent_book_id"].astype(int)).astype(int)
    peer = peer.sort_values(["is_canon_parent", "upd_utc"], kind="mergesort")
    peer = peer.drop_duplicates(["event_id", "bp_player_id", "line", "parent_book_id", "side_n"], keep="last")

    po = peer[peer["side_n"] == "over"][
        ["event_id", "bp_player_id", "line", "parent_book_id", "odds", "upd_utc"]
    ].rename(columns={"odds": "p_over_odds", "upd_utc": "upd_o"})
    pu = peer[peer["side_n"] == "under"][
        ["event_id", "bp_player_id", "line", "parent_book_id", "odds", "upd_utc"]
    ].rename(columns={"odds": "p_under_odds", "upd_utc": "upd_u"})
    p2 = po.merge(pu, on=["event_id", "bp_player_id", "line", "parent_book_id"], how="inner")
    if len(p2) == 0:
        return empty_out

    p2["peer_upd_utc"] = p2[["upd_o", "upd_u"]].max(axis=1)
    fair, hold = _shin_fair_over_vec(p2["p_over_odds"], p2["p_under_odds"])
    p2["peer_fair_over"] = fair
    p2["peer_hold"] = hold
    p2 = p2[(p2["peer_hold"] <= MAX_TWO_WAY_HOLD) & (p2["peer_hold"] >= -0.05) & p2["peer_fair_over"].notna()].copy()
    if len(p2) == 0:
        return empty_out

    q = panel_df[["event_id", "bp_player_id", "open_line", "open_upd_utc", "open_parent_book_id", "p_open"]].copy()
    q["_pos"] = np.arange(n_rows)
    q["open_upd_utc"] = pd.to_datetime(q["open_upd_utc"], utc=True, errors="coerce")

    m = q.merge(
        p2[["event_id", "bp_player_id", "line", "parent_book_id", "peer_upd_utc", "peer_fair_over"]].rename(
            columns={"line": "open_line"}
        ),
        on=["event_id", "bp_player_id", "open_line"],
        how="inner",
    )
    m = m[m["parent_book_id"] != m["open_parent_book_id"]].copy()
    if len(m) == 0:
        return empty_out

    dt_min = (m["open_upd_utc"] - m["peer_upd_utc"]).dt.total_seconds() / 60.0
    m = m[(dt_min >= 0.0) & (dt_min <= float(window_min))].copy()
    if len(m) == 0:
        return empty_out

    m["is_older"] = (m["peer_upd_utc"] < m["open_upd_utc"]).astype(float)
    m["is_tied"] = (m["peer_upd_utc"] == m["open_upd_utc"]).astype(float)

    agg = (
        m.groupby("_pos", sort=False)
        .agg(
            open_peer_depth=("parent_book_id", "nunique"),
            p_peer_cons_open=("peer_fair_over", "median"),
            open_peer_max_upd_utc=("peer_upd_utc", "max"),
            n_older=("is_older", "sum"),
            n_tied=("is_tied", "sum"),
        )
        .reset_index()
    )
    agg["has_open_peer_cons"] = 1.0
    agg["open_age_rank"] = (agg["n_older"] + 0.5 * (agg["n_tied"] + 1.0)) / (1.0 + agg["open_peer_depth"])

    out = empty_out.copy()
    pos_idx = agg["_pos"].to_numpy(dtype=int)
    idx_labels = panel_df.index[pos_idx]
    out.loc[idx_labels, "has_open_peer_cons"] = 1.0
    out.loc[idx_labels, "open_peer_depth"] = agg["open_peer_depth"].to_numpy(dtype=float)
    out.loc[idx_labels, "p_peer_cons_open"] = agg["p_peer_cons_open"].to_numpy(dtype=float)
    out.loc[idx_labels, "open_cons_dist"] = (
        panel_df["p_open"].to_numpy(dtype=float)[pos_idx] - agg["p_peer_cons_open"].to_numpy(dtype=float)
    )
    out.loc[idx_labels, "open_age_rank"] = agg["open_age_rank"].to_numpy(dtype=float)
    out.loc[idx_labels, "open_peer_max_upd_utc"] = pd.to_datetime(
        agg["open_peer_max_upd_utc"].to_numpy(), utc=True
    )

    # Hard open-as-of assertion on peer consensus timestamps
    op_ts = pd.to_datetime(panel_df["open_upd_utc"], utc=True, errors="coerce")
    peer_ts = pd.to_datetime(out["open_peer_max_upd_utc"], utc=True, errors="coerce")
    viol = int((peer_ts.notna() & (peer_ts > op_ts)).sum())
    if viol > 0:
        raise AssertionError(f"OPEN_CONSENSUS_ASOF_VIOLATION: {viol} rows have peer_upd_utc > open_upd_utc")
    return out


def stale_open_guard_stats(
    df: pd.DataFrame,
    p_col: str,
    threshold: float = 0.01,
    max_edge: float | None = 0.08,
    off_cons_tau: float = 0.70,
) -> tuple[np.ndarray, np.ndarray]:
    """Return (keep_fire_mask, dropped_stale_mask) for candidate fires under the stale-open guard.

    A fire on side `s` is dropped as stale-open when `has_open_peer_cons == 1` and
    `(p_peer_side - p_open_side) / max(p_hat_side - p_open_side, 1e-6) >= off_cons_tau`.
    """
    p_hat = df[p_col].to_numpy(dtype=float)
    imp_o = df["imp_open_over"].to_numpy(dtype=float)
    imp_u = df["imp_open_under"].to_numpy(dtype=float)
    p_open = df["p_open"].to_numpy(dtype=float)

    edge_o = p_hat - imp_o
    edge_u = (1.0 - p_hat) - imp_u
    bet_over = edge_o >= edge_u
    best_edge = np.where(bet_over, edge_o, edge_u)
    cap = float(max_edge) if max_edge is not None else float("inf")
    base_fire = (best_edge >= float(threshold)) & (best_edge <= cap)

    if "has_open_peer_cons" not in df.columns or "p_peer_cons_open" not in df.columns:
        return base_fire, np.zeros(len(df), dtype=bool)

    has_peer = df["has_open_peer_cons"].fillna(0.0).to_numpy(dtype=float) == 1.0
    p_peer = df["p_peer_cons_open"].to_numpy(dtype=float)

    p_hat_side = np.where(bet_over, p_hat, 1.0 - p_hat)
    p_open_side = np.where(bet_over, p_open, 1.0 - p_open)
    p_peer_side = np.where(bet_over, p_peer, 1.0 - p_peer)

    gap_vs_open = p_hat_side - p_open_side
    peer_offset = p_peer_side - p_open_side
    off_cons_share = np.where(
        has_peer & np.isfinite(p_peer) & (gap_vs_open > 1e-6),
        peer_offset / np.maximum(gap_vs_open, 1e-6),
        0.0,
    )
    is_stale = base_fire & has_peer & np.isfinite(p_peer) & (off_cons_share >= float(off_cons_tau))
    return base_fire & (~is_stale), is_stale
