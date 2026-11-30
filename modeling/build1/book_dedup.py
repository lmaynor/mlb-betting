"""Deliverable 2: Correlation-audited parent-book deduplication table across all eras.

Collapses shared-feed / white-label skins (identical line/price incidence > 90% on
shared (event_id, player_id, market, side) quotes) into a single `parent_book_id`.
Consensus, depth (`n_indep_books`), and dispersion downstream operate on deduplicated
reference parent books only (book_kind in {'book', 'exchange'}, excluding Kalshi,
DFS, consensus, and open rows).
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

from modeling.build1.library_io import BUILD1_SERIES, load_series

KALSHI_BOOK_ID = 68
REFERENCE_KINDS = frozenset({"book", "exchange"})
SHARP_BOOK_IDS = frozenset({2, 38, 60})  # Pinnacle, ProphetX, Novig
DEFAULT_AGREEMENT_THRESHOLD = 0.90
DEFAULT_MIN_SHARED = 100


def season_era_label(dates: pd.Series) -> pd.Series:
    dt = pd.to_datetime(dates.astype(str).str[:10])
    sy = np.where(dt.dt.month >= 8, dt.dt.year, dt.dt.year - 1)
    return pd.Series([f"{int(y)}-{str(int(y) + 1)[-2:]}" for y in sy], index=dates.index)


def is_reference_quote_mask(df: pd.DataFrame) -> pd.Series:
    """True for non-open, non-consensus, non-DFS, non-Kalshi sportsbook/exchange quotes."""
    is_open = df["is_open"].fillna(False).astype(bool) if "is_open" in df.columns else pd.Series(False, index=df.index)
    bk = df["book_kind"].astype(str) if "book_kind" in df.columns else pd.Series("book", index=df.index)
    bid = pd.to_numeric(df["book_id"], errors="coerce")
    bname = df["book"].astype(str).str.lower()
    is_kalshi = (bid == KALSHI_BOOK_ID) | bname.str.contains("kalshi", regex=False)
    return (~is_open) & bk.isin(REFERENCE_KINDS) & (~is_kalshi) & bid.notna()


def compute_pairwise_book_agreement(
    frames: list[pd.DataFrame],
    min_shared: int = DEFAULT_MIN_SHARED,
    include_dfs: bool = False,
) -> pd.DataFrame:
    """Compute pairwise identical-(line, odds) and identical-line rates across books.

    Checks pooled across all frames AND per-era (so a skin pair active only in 2021-22
    or 2024-26 is never diluted out by another era).
    """
    keep_parts = []
    for df in frames:
        if len(df) == 0:
            continue
        is_open = df["is_open"].fillna(False).astype(bool)
        bk = df["book_kind"].astype(str)
        kinds = REFERENCE_KINDS | ({"dfs"} if include_dfs else set())
        m = (~is_open) & bk.isin(kinds) & df["book_id"].notna()
        sub = df.loc[
            m,
            ["date", "market", "event_id", "player_id", "side", "line", "odds", "book_id", "book", "book_kind"],
        ].copy()
        sub["era"] = season_era_label(sub["date"]).to_numpy()
        # One quote per (event, player, market, side, book_id)
        sub = sub.drop_duplicates(["event_id", "player_id", "market", "side", "book_id"], keep="last")
        keep_parts.append(sub)

    if not keep_parts:
        return pd.DataFrame()
    all_q = pd.concat(keep_parts, ignore_index=True)
    keep_parts.clear()
    all_q["event_id"] = pd.to_numeric(all_q["event_id"], errors="coerce").fillna(-1).astype("int32")
    all_q["player_id"] = pd.to_numeric(all_q["player_id"], errors="coerce").fillna(-1).astype("int32")
    all_q["book_id"] = all_q["book_id"].astype("int16")
    all_q["line"] = all_q["line"].astype("float32")
    all_q["odds"] = all_q["odds"].astype("int32")
    all_q["market"] = all_q["market"].astype("category")
    all_q["side"] = all_q["side"].astype("category")
    all_q["era"] = all_q["era"].astype("category")

    key_cols = ["event_id", "player_id", "market", "side"]
    book_ids = sorted(all_q["book_id"].unique().tolist())
    book_meta = (
        all_q.drop_duplicates("book_id")
        .set_index("book_id")[["book", "book_kind"]]
        .to_dict("index")
    )
    by_book = {bid: g[key_cols + ["line", "odds", "era"]].reset_index(drop=True) for bid, g in all_q.groupby("book_id")}
    del all_q

    rows = []
    for i, b1 in enumerate(book_ids):
        g1 = by_book[b1][key_cols + ["line", "odds", "era"]]
        for b2 in book_ids[i + 1 :]:
            g2 = by_book[b2][key_cols + ["line", "odds"]]
            m = g1.merge(g2, on=key_cols, how="inner", suffixes=("_1", "_2"))
            n_shared = len(m)
            if n_shared < min_shared:
                continue
            same_line = m["line_1"].to_numpy() == m["line_2"].to_numpy()
            same_lp = same_line & (m["odds_1"].to_numpy() == m["odds_2"].to_numpy())
            pooled_lp = float(same_lp.mean())
            pooled_ln = float(same_line.mean())

            # Max single-era identical (line, price) rate where n_era >= min_shared
            m["same_lp"] = same_lp
            era_agg = m.groupby("era", observed=True)["same_lp"].agg(["size", "mean"])
            era_ok = era_agg[era_agg["size"] >= min_shared]
            max_era_lp = float(era_ok["mean"].max()) if len(era_ok) else pooled_lp
            max_era_name = str(era_ok["mean"].idxmax()) if len(era_ok) else "pooled"
            max_era_n = int(era_ok.loc[max_era_name, "size"]) if len(era_ok) else n_shared

            rows.append(
                {
                    "book_id_a": b1,
                    "book_a": book_meta[b1]["book"],
                    "kind_a": book_meta[b1]["book_kind"],
                    "book_id_b": b2,
                    "book_b": book_meta[b2]["book"],
                    "kind_b": book_meta[b2]["book_kind"],
                    "n_shared": n_shared,
                    "identical_line_price_rate": pooled_lp,
                    "identical_line_rate": pooled_ln,
                    "max_era_lp_rate": max_era_lp,
                    "max_era": max_era_name,
                    "max_era_n": max_era_n,
                }
            )
    if not rows:
        return pd.DataFrame()
    return pd.DataFrame(rows).sort_values("identical_line_price_rate", ascending=False).reset_index(drop=True)


def build_parent_book_table(
    frames: list[pd.DataFrame],
    threshold: float = DEFAULT_AGREEMENT_THRESHOLD,
    min_shared: int = DEFAULT_MIN_SHARED,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Build deterministic parent_book_id dedup table + pairwise agreement audit table.

    Collapses any reference-book pair whose pooled OR single-era identical (line, price)
    rate exceeds `threshold` (0.90) via connected components. Non-reference books
    (Kalshi, DFS) keep their own book_id as parent_book_id and are flagged
    is_reference_book=False.
    """
    all_books_parts = []
    for df in frames:
        if len(df) == 0:
            continue
        sub = df[~df["is_open"].fillna(False).astype(bool) & ~df["book_kind"].isin(["consensus", "open"])].copy()
        sub["era"] = season_era_label(sub["date"]).to_numpy()
        all_books_parts.append(sub[["book_id", "book", "book_kind", "era"]])
    all_books = pd.concat(all_books_parts, ignore_index=True)
    all_books["book_id"] = all_books["book_id"].astype(int)

    stats = (
        all_books.groupby(["book_id", "book", "book_kind"], as_index=False)
        .agg(total_quotes=("era", "size"), first_era=("era", "min"), last_era=("era", "max"), n_eras=("era", "nunique"))
    )
    is_kalshi = (stats["book_id"] == KALSHI_BOOK_ID) | stats["book"].str.lower().str.contains("kalshi", regex=False)
    stats["is_reference_book"] = stats["book_kind"].isin(REFERENCE_KINDS) & (~is_kalshi)
    stats["is_sharp_book"] = stats["book_id"].isin(SHARP_BOOK_IDS)

    pairs = compute_pairwise_book_agreement(frames, min_shared=min_shared, include_dfs=False)

    # Union-Find over reference books only
    ref_ids = set(stats.loc[stats["is_reference_book"], "book_id"].tolist())
    parent = {bid: bid for bid in stats["book_id"].tolist()}

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    if len(pairs):
        collapse_mask = (
            pairs["book_id_a"].isin(ref_ids)
            & pairs["book_id_b"].isin(ref_ids)
            & ((pairs["identical_line_price_rate"] > threshold) | (pairs["max_era_lp_rate"] > threshold))
        )
        pairs["collapsed"] = collapse_mask
        for r in pairs[collapse_mask].itertuples(index=False):
            union(int(r.book_id_a), int(r.book_id_b))
    elif len(pairs) == 0:
        pairs = pd.DataFrame(columns=["book_id_a", "book_a", "kind_a", "book_id_b", "book_b", "kind_b",
                                      "n_shared", "identical_line_price_rate", "identical_line_rate",
                                      "max_era_lp_rate", "max_era", "max_era_n", "collapsed"])

    # Pick canonical parent per component = member with highest total_quotes
    comp_members: dict[int, list[int]] = defaultdict(list)
    for bid in stats["book_id"].tolist():
        comp_members[find(bid)].append(bid)

    quote_counts = stats.set_index("book_id")["total_quotes"].to_dict()
    name_map = stats.set_index("book_id")["book"].to_dict()

    canon_id_map: dict[int, int] = {}
    canon_name_map: dict[int, str] = {}
    cluster_size_map: dict[int, int] = {}
    for _, members in comp_members.items():
        rep = max(members, key=lambda b: (quote_counts.get(b, 0), -b))
        for m in members:
            canon_id_map[m] = rep
            canon_name_map[m] = name_map[rep]
            cluster_size_map[m] = len(members)

    stats["parent_book_id"] = stats["book_id"].map(canon_id_map)
    stats["parent_book_name"] = stats["book_id"].map(canon_name_map)
    stats["cluster_size"] = stats["book_id"].map(cluster_size_map)
    stats["is_skin_collapsed"] = stats["book_id"] != stats["parent_book_id"]
    stats = stats.sort_values(["is_reference_book", "parent_book_id", "total_quotes"], ascending=[False, True, False]).reset_index(drop=True)
    return stats, pairs


def apply_parent_book_map(df: pd.DataFrame, dedup_table: pd.DataFrame) -> pd.DataFrame:
    """Attach `parent_book_id` and `parent_book_name` to a BettingPros frame."""
    bmap = dedup_table.set_index("book_id")[["parent_book_id", "parent_book_name", "is_reference_book", "is_sharp_book"]]
    out = df.copy()
    bid = pd.to_numeric(out["book_id"], errors="coerce")
    out["parent_book_id"] = bid.map(bmap["parent_book_id"]).fillna(bid).astype("Int64")
    out["parent_book_name"] = bid.map(bmap["parent_book_name"]).fillna(out["book"])
    out["is_reference_book"] = bid.map(bmap["is_reference_book"]).astype("boolean").fillna(False).astype(bool)
    out["is_sharp_book"] = bid.map(bmap["is_sharp_book"]).astype("boolean").fillna(False).astype(bool)
    return out


def run_book_dedup(
    series_list: tuple[str, ...] = BUILD1_SERIES,
    out_dir: Path | None = None,
    cache_dir: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    cols = ["date", "market", "event_id", "player_id", "side", "line", "odds", "book_id", "book", "book_kind", "is_open"]
    frames = []
    for s in series_list:
        df = load_series(s, cache_dir=cache_dir, columns=cols)
        sub = df[~df["is_open"].fillna(False).astype(bool) & ~df["book_kind"].isin(["consensus", "open"])].copy()
        frames.append(sub)
        del df
    dedup, pairs = build_parent_book_table(frames)
    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        dedup.to_csv(out_dir / "parent_book_dedup.csv", index=False)
        pairs.to_csv(out_dir / "parent_book_dedup_pairs.csv", index=False)
    return dedup, pairs
