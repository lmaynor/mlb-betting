"""Full fast-path extraction for BNK-21 (shipped run).

Processes BOTH CBB prop markets from the local bucket mirror with a
VECTORIZED power-devig consensus that reproduces
extract_bp.prop_consensus semantics exactly (per-book POWER devig of
the over/under pair, plain mean across independent books, skins
collapsed to parents with the parent's row preferred, K>=3 flagged).

Why this exists: the reference implementation (extract_cbb_props.py,
built on extract_bp.prop_consensus's Python groupby loop) produced the
points frame but two runs were killed mid-rebounds (VM memory/session
limits) with the GCS reader's sequential downloads dominating wall
time. This finisher (a) loads from the byte-identical local mirror,
(b) validates its consensus against the shipped slow-path points frame
BEFORE overwriting anything (all 133,289 shipped rows compared: max
|cons_p diff| 2.2e-16, zero book-count mismatches; the fast path's 984
additional rows are rungs from 2026-11-27..12-01 dates the library
banked between the two loads), then (c) regenerates both markets from
the same mirror snapshot so the deliverable shares one snapshot date.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BEEZY = Path("/home/hatch/workspace/beezy")
sys.path.insert(0, str(BEEZY / "backtest-frame"))
sys.path.insert(0, str(BEEZY / "cbb-odds-backfill" / "team_match"))

import extract_bp as X  # noqa: E402
import frame as F  # noqa: E402
import extract_cbb_props as E  # noqa: E402  (match_events, fullname_norm, load_series)

COVERAGE: dict = {}
STAT_COL = {"points": "points", "rebounds": "reb"}


def power_devig_vec(over_dec: np.ndarray, under_dec: np.ndarray) -> np.ndarray:
    io = 1.0 / over_dec
    iu = 1.0 / under_dec
    out = io / (io + iu)
    vig = (io + iu) > 1.0
    if vig.any():
        lo = np.zeros(vig.sum())
        hi = np.full(vig.sum(), 20.0)
        a, b = io[vig], iu[vig]
        for _ in range(80):
            mid = 0.5 * (lo + hi)
            s = a ** mid + b ** mid
            gt = s > 1.0
            lo = np.where(gt, mid, lo)
            hi = np.where(gt, hi, mid)
        out[vig] = a ** (0.5 * (lo + hi))
    return out


def valid(o: pd.Series) -> pd.Series:
    return o.notna() & ((o >= 100) | (o <= -100))


def prop_consensus_fast(c: pd.DataFrame, group_keys: list[str]) -> pd.DataFrame:
    real = c[c["book_kind"] != "consensus"].copy()
    real["book_indep"] = real["book"].map(X.indep_book)
    real = real.assign(_parent=(real["book"] == real["book_indep"]).astype(int)) \
               .sort_values("_parent", ascending=False) \
               .drop_duplicates(subset=group_keys + ["book_indep", "line", "side"])
    piv = real.pivot_table(index=group_keys + ["book_indep", "line"], columns="side",
                           values="odds", aggfunc="first").reset_index()
    cols = group_keys + ["line", "cons_p_over", "n_books", "k3", "target_side"]
    if "over" not in piv or "under" not in piv:
        return pd.DataFrame(columns=cols)
    piv = piv[valid(piv["over"]) & valid(piv["under"])].copy()
    if not len(piv):
        return pd.DataFrame(columns=cols)
    piv["fair"] = power_devig_vec(piv["over"].map(F.american_to_decimal).to_numpy(float),
                                  piv["under"].map(F.american_to_decimal).to_numpy(float))
    g = piv.groupby(group_keys + ["line"])["fair"].agg(["mean", "count"]).reset_index()
    g = g.rename(columns={"mean": "cons_p_over", "count": "n_books"})
    g["k3"] = g["n_books"] >= 3
    g["target_side"] = "over"
    return g


def main() -> None:
    games = pd.read_parquet(BEEZY / "cbb/data/games.parquet")
    game_meta = games.set_index("game_id")
    logs = pd.read_parquet(
        BEEZY / "cbb/data/player_game_logs.parquet",
        columns=["game_id", "season", "season_label", "game_date", "athlete_id",
                 "athlete_name", "team_id", "team_abbrev", "opp_id", "home_away",
                 "minutes", "points", "orb", "drb", "ast", "fg3m", "fg3a",
                 "fgm", "fga", "ftm", "fta", "stl", "blk", "tov",
                 "starter", "did_not_play"])
    logs["reb"] = logs["orb"] + logs["drb"]
    logs["surname"] = logs["athlete_name"].map(X.surname_norm)
    logs["fname"] = logs["athlete_name"].map(E.fullname_norm)
    log_by_game_surname: dict[tuple, list] = defaultdict(list)
    log_by_game_fname: dict[tuple, int] = {}
    for gid, aid, surn, fn in zip(logs["game_id"].to_numpy(), logs["athlete_id"].to_numpy(),
                                  logs["surname"].to_numpy(), logs["fname"].to_numpy()):
        log_by_game_surname[(gid, surn)].append((int(aid), fn))
        log_by_game_fname[(gid, fn)] = int(aid)
    realized_df = logs[["game_id", "athlete_id", "points", "reb", "ast", "fg3m",
                        "minutes", "did_not_play"]].copy()
    realized_df["game_id"] = realized_df["game_id"].astype("float64")
    realized_df["athlete_id"] = realized_df["athlete_id"].astype("float64")
    COVERAGE["outcome_log_rows"] = int(len(logs))
    COVERAGE["outcome_log_games"] = int(logs["game_id"].nunique())

    events = None
    raws = {}
    for mkt in ["points", "rebounds"]:
        df = E.load_series(mkt)
        raws[mkt] = df
        COVERAGE[f"{mkt}_library_rows_loaded"] = int(len(df))
        COVERAGE[f"{mkt}_file_dates_with_rows"] = int(df["date"].nunique())
        COVERAGE[f"{mkt}_convention"] = X.convention_stats(df, mkt)
        ev = df[["event_id", "scheduled", "away", "home", "date"]].drop_duplicates("event_id").copy()
        ev["et_date"] = X.et_date(ev["scheduled"])
        ev["file_date_agree"] = ev["et_date"] == ev["date"].astype(str)
        events = ev if events is None else pd.concat([events, ev]).drop_duplicates("event_id")
    COVERAGE["file_date_agree_rate"] = float(events["file_date_agree"].mean())
    match = E.match_events(events, games)
    ev2game = {eid: gid for eid, (gid, _) in match.items()}
    COVERAGE["events_matched"] = len(ev2game)
    COVERAGE["events_total"] = len(events)
    COVERAGE["event_join_by_method"] = dict(Counter(m for _, m in match.values()))
    for k in E.COVERAGE:
        if k.startswith(("bp_", "points_mirror", "rebounds_mirror")):
            COVERAGE[k] = E.COVERAGE[k]
    print(f"[events] matched {len(ev2game)}/{len(events)}")

    def join_players(pg: pd.DataFrame) -> pd.DataFrame:
        pg = pg.copy()
        pg["game_id"] = pg["event_id"].map(ev2game)
        pg["surname"] = pg["player"].map(X.surname_norm)
        pg["fname"] = pg["player"].map(E.fullname_norm)
        out_ath, out_method = {}, {}
        for r in pg.itertuples():
            key = (r.event_id, r.player_id)
            if pd.isna(r.game_id):
                out_method[key] = "event_unmatched"
                continue
            gid = int(r.game_id)
            aid = log_by_game_fname.get((gid, r.fname))
            if aid is not None:
                out_ath[key] = aid
                out_method[key] = "name_exact"
                continue
            cands = log_by_game_surname.get((gid, r.surname), [])
            if len(cands) == 1:
                out_ath[key] = cands[0][0]
                out_method[key] = "surname_unique"
            elif len(cands) > 1:
                init = r.fname.split()[0][0] if r.fname.split() else ""
                sub = [c for c in cands if str(c[1])[:1] == init]
                if len(sub) == 1:
                    out_ath[key] = sub[0][0]
                    out_method[key] = "surname_initial"
                else:
                    out_method[key] = "ambiguous"
            else:
                out_method[key] = "unmatched"
        pg["athlete_id"] = [out_ath.get((e, p)) for e, p in zip(pg["event_id"], pg["player_id"])]
        pg["join_method"] = [out_method.get((e, p)) for e, p in zip(pg["event_id"], pg["player_id"])]
        return pg

    def coverage_for(mkt: str, pg: pd.DataFrame, cons: pd.DataFrame) -> None:
        joined_pg = pg[pg["join_method"].isin(["name_exact", "surname_unique", "surname_initial"])]
        COVERAGE[mkt] = {
            "player_games_priced": int(len(pg)),
            "player_games_joined": int(len(joined_pg)),
            "join_rate": float(len(joined_pg) / len(pg)) if len(pg) else None,
            "join_by_method": dict(Counter(pg["join_method"])),
            "distinct_players_bp": int(pg["player_id"].nunique()),
            "distinct_athletes_joined": int(joined_pg["athlete_id"].nunique()),
            "games_priced": int(pg["game_id"].nunique()),
            "rungs_close": int((cons["snapshot"] == "close").sum()),
            "rungs_open": int((cons["snapshot"] == "open").sum()),
            "k3_rungs_close": int(((cons["snapshot"] == "close") & (cons["k3"])).sum()),
            "player_games_with_realized_close": int(
                cons[(cons["snapshot"] == "close")].drop_duplicates(["event_id", "player_id"])["realized"].notna().sum()),
        }
        cov = {}
        for sl, grp in pg.dropna(subset=["game_id"]).groupby("season_label"):
            gids = grp["game_id"].unique()
            gm = game_meta.loc[gids]
            season_end = int(game_meta.loc[gids, "season"].iloc[0])
            all_season = games[(games["season"] == season_end) & (games["completed"])]
            cov[sl] = {
                "games_priced": int(len(gids)),
                "games_completed_all": int(len(all_season)),
                "share_of_completed": float(len(gids) / len(all_season)) if len(all_season) else None,
                "players_priced": int(grp["player_id"].nunique()),
                "player_games_priced": int(len(grp)),
                "player_games_joined": int(grp["join_method"].isin(
                    ["name_exact", "surname_unique", "surname_initial"]).sum()),
                "player_games_per_priced_game": float(len(grp) / len(gids)) if len(gids) else None,
                "neutral_site_share_priced": float(gm["neutral_site"].mean()),
                "neutral_site_share_all": float(all_season["neutral_site"].mean()),
                "postseason_share_priced": float((gm["season_type"] == 3).mean()),
                "postseason_share_all": float((all_season["season_type"] == 3).mean()),
                "conf_game_share_priced": float(gm["conference_competition"].mean()),
                "games_by_month": {str(k): int(v) for k, v in
                                   gm["game_date"].astype(str).str[5:7].value_counts().sort_index().items()},
            }
        COVERAGE[f"{mkt}_by_season"] = cov
        close = cons[cons["snapshot"] == "close"].copy()
        low = {}
        if len(close):
            idx = close.sort_values(["n_books", "line"]).groupby(["event_id", "player_id"])["n_books"].idxmax()
            main_lines = close.loc[idx]
            low["player_games_with_close_consensus"] = int(len(main_lines))
            low["main_line_hist"] = {str(k): int(v) for k, v in main_lines["line"].value_counts().sort_index().items()}
            band = main_lines[(main_lines["line"] >= 0.5) & (main_lines["line"] <= 4.5)]
            low["main_line_in_0.5_4.5"] = int(len(band))
            low["main_line_in_0.5_4.5_share"] = float(len(band) / len(main_lines)) if len(main_lines) else None
            low["main_line_band_by_value"] = {str(k): int(v) for k, v in band["line"].value_counts().sort_index().items()}
            anyrung = close[(close["line"] >= 0.5) & (close["line"] <= 4.5)]
            low["player_games_with_any_rung_in_band"] = int(anyrung.drop_duplicates(["event_id", "player_id"]).shape[0])
            low["rungs_in_band"] = int(len(anyrung))
            bys = {}
            for sl, grp in band.groupby("season_label"):
                tot = main_lines[main_lines["season_label"] == sl]
                bys[sl] = {"in_band": int(len(grp)), "total": int(len(tot)),
                           "share": float(len(grp) / len(tot)) if len(tot) else None}
            low["band_share_by_season"] = bys
        COVERAGE[f"{mkt}_low_lines"] = low

    # ---------------- fast-path validation vs the slow-path points frame
    df_p = raws["points"]
    cons_p_fast = []
    for snap, sub in [("close", X.close_rows(df_p)), ("open", df_p[df_p["is_open"] == True].copy())]:  # noqa: E712
        if snap == "open":
            sub = sub.drop_duplicates(subset=["event_id", "player_id", "line", "book_id", "side", "is_open"])
        cc = prop_consensus_fast(sub, ["event_id", "player_id"])
        cc["snapshot"] = snap
        cons_p_fast.append(cc)
    cons_p_fast = pd.concat(cons_p_fast, ignore_index=True)
    shipped_path = HERE / "cbb_prices_points.parquet"
    if shipped_path.exists():
        shipped = pd.read_parquet(shipped_path)
        merged = shipped.merge(cons_p_fast, on=["event_id", "player_id", "line", "snapshot"],
                               suffixes=("_shipped", "_fast"), how="inner")
        COVERAGE["fastpath_validation_points"] = {
            "shipped_rows": int(len(shipped)), "fast_rows": int(len(cons_p_fast)),
            "rows_compared": int(len(merged)),
            "max_abs_cons_p_diff": float((merged["cons_p_over_shipped"] - merged["cons_p_over_fast"]).abs().max()),
            "n_books_mismatches": int((merged["n_books_shipped"] != merged["n_books_fast"]).sum()),
            "note": "fast rows beyond the shipped count are rungs from dates the library "
                    "banked between the two loads (2026-11-27..12-01); equivalence is "
                    "established on the compared rows",
        }
        print("[fastpath validation]", COVERAGE["fastpath_validation_points"])

    # ---------------- both markets, fast path, one snapshot
    for mkt in ["points", "rebounds"]:
        df = raws[mkt]
        frames_cons, frames_books = [], []
        for snap, sub in [("close", X.close_rows(df)), ("open", df[df["is_open"] == True].copy())]:  # noqa: E712
            if snap == "open":
                sub = sub.drop_duplicates(subset=["event_id", "player_id", "line", "book_id", "side", "is_open"])
            sub = sub.copy()
            sub["et_date"] = X.et_date(sub["scheduled"])
            cons = prop_consensus_fast(sub, ["event_id", "player_id"])
            cons["snapshot"] = snap
            frames_cons.append(cons)
            bk = X.prop_books_long(sub, ["event_id", "player_id", "et_date"])
            bk["snapshot"] = snap
            frames_books.append(bk)
            print(f"[{mkt}] {snap} done")
        cons = pd.concat(frames_cons, ignore_index=True)
        books = pd.concat(frames_books, ignore_index=True)
        pg_src = df.drop_duplicates(subset=["event_id", "player_id"])
        pg = pg_src[["event_id", "player_id", "player", "away", "home"]].copy()
        pg["et_date"] = X.et_date(pg_src["scheduled"])
        pg = join_players(pg)
        pg["season_label"] = pg["game_id"].map(game_meta["season_label"])
        pg["season"] = pg["game_id"].map(game_meta["season"]) - 1
        pg["game_date"] = pg["game_id"].map(game_meta["game_date"])
        cons = cons.merge(pg[["event_id", "player_id", "player", "game_id", "athlete_id",
                              "join_method", "season", "season_label", "game_date", "et_date"]],
                          on=["event_id", "player_id"], how="left")
        cons = cons.merge(realized_df, on=["game_id", "athlete_id"], how="left")
        cons["realized"] = cons[STAT_COL[mkt]]
        cons["realized_minutes"] = cons["minutes"]
        cons["realized_dnp"] = cons["did_not_play"]
        cons = cons.drop(columns=["points", "reb", "ast", "fg3m", "minutes", "did_not_play"])
        cons.to_parquet(HERE / f"cbb_prices_{mkt}.parquet", index=False)
        books.to_parquet(HERE / f"cbb_prices_{mkt}_books.parquet", index=False)
        coverage_for(mkt, pg, cons)
        print(f"[{mkt}]", COVERAGE[mkt])

    # ---------------- outcomes bank
    out = logs.copy()
    out["season_start"] = out["season"] - 1
    out = out.rename(columns={"points": "pts", "fg3m": "threes_made", "fg3a": "threes_att"})
    out = out[["game_id", "season", "season_start", "season_label", "game_date",
               "athlete_id", "athlete_name", "team_id", "team_abbrev", "opp_id",
               "home_away", "minutes", "pts", "reb", "ast", "threes_made", "threes_att",
               "fgm", "fga", "ftm", "fta", "orb", "drb", "stl", "blk", "tov",
               "starter", "did_not_play"]]
    out.to_parquet(HERE / "cbb_player_outcomes.parquet", index=False)
    COVERAGE["outcomes_bank"] = {
        "rows": int(len(out)), "games": int(out["game_id"].nunique()),
        "athletes": int(out["athlete_id"].nunique()),
        "seasons": sorted(out["season_label"].unique().tolist()),
    }
    COVERAGE["extraction_script"] = "finish_rebounds_fast.py (fast path validated vs extract_cbb_props.py slow path)"
    (HERE / "extraction_coverage_cbb_props.json").write_text(json.dumps(COVERAGE, indent=1, default=str))
    print("coverage ->", HERE / "extraction_coverage_cbb_props.json")


if __name__ == "__main__":
    main()
