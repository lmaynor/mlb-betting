"""CBB player-prop extraction lane (BNK-21, Dec 2, 2026).

Extracts the two NCAAB player-prop series that DO exist in the banked
BettingPros library v1 (ncaab/props/points, ncaab/props/rebounds — there
are NO ncaab assists or three-pointers series in the manifest) into the
backtest-frame conventions established by backtest-frame/extract_bp.py
for the NBA families:

  * one consensus row per (event, player, line) per snapshot
    (snapshot='close' from is_open=False rows, snapshot='open' from
    is_open=True rows), POWER-devigged across independent books via
    extract_bp.prop_consensus, K>=3 flagged (k3), never enforced;
  * a books-long file per market (per-book over/under odds, both
    snapshots);
  * events joined to ESPN game_ids with the same 4-stage matcher the
    CBB game-lines extraction used (exact abbrev pair -> learned
    BP-abbrev dictionary pair -> swap-safe fuzzy pair via
    cbb_team_match.match_pairs -> single-side anchor);
  * players joined to ESPN athlete_ids inside the matched game
    (full-name exact -> surname unique -> surname + first initial),
    outcomes taken from the sportsdataverse player game logs banked
    at ~/workspace/beezy/cbb/data/player_game_logs.parquet.

Outputs land in this directory (cbb-props/). No grading, no verdicts.
"""
from __future__ import annotations

import json
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BEEZY = Path("/home/hatch/workspace/beezy")
sys.path.insert(0, str(BEEZY / "backtest-frame"))
sys.path.insert(0, str(BEEZY / "bettingpros-library-v1"))
sys.path.insert(0, str(BEEZY / "cbb-odds-backfill" / "team_match"))

import extract_bp as X  # noqa: E402  (machinery: prop_consensus, close_rows, ...)
from reader import load  # noqa: E402

COVERAGE: dict = {}
MARKETS = {"points": "pts", "rebounds": "reb"}
MANIFEST_ROWS = {"points": 676_137, "rebounds": 516_117}
MIRROR = HERE / "library_mirror"


def load_series(mkt: str) -> pd.DataFrame:
    """Load one ncaab props series. Prefers the byte-identical local
    mirror of the bucket prefix (bulk-copied with gcloud storage cp -r
    after the reader's sequential per-file downloads proved too slow
    through this egress and two runs were killed mid-load); applies the
    reader's repairs for these series (drop feed-glitch odds below
    -100,000; sort by date) and verifies the row count against the
    manifest. Falls back to reader.load when no mirror is present."""
    folder = MIRROR / mkt
    if folder.exists():
        import re
        date_re = re.compile(r"^(\d{4}-\d{2}-\d{2})\.parquet$")
        files = sorted(p for p in folder.glob("*.parquet") if date_re.match(p.name))
        frames = [pd.read_parquet(p) for p in files]
        df = pd.concat(frames, ignore_index=True)
        df = df[~(df["odds"] < -100_000)]
        df = df.sort_values("date").reset_index(drop=True)
        COVERAGE[f"{mkt}_mirror_files"] = len(files)
        COVERAGE[f"{mkt}_mirror_rows_match_manifest"] = bool(len(df) == MANIFEST_ROWS[mkt])
        print(f"[load] {mkt}: mirror {len(files)} files, {len(df)} rows "
              f"(manifest {MANIFEST_ROWS[mkt]}, match={len(df) == MANIFEST_ROWS[mkt]})")
        return df
    return load(f"ncaab/props/{mkt}")


# ------------------------------------------------------------------ names
def fullname_norm(name: str) -> str:
    if not isinstance(name, str):
        return ""
    s = unicodedata.normalize("NFKD", name)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().replace(".", " ").replace("'", "").replace("-", " ")
    toks = [t for t in s.split() if t not in X._SUFFIXES]
    return " ".join(toks)


# ------------------------------------------------------------------ events
def match_events(events: pd.DataFrame, games: pd.DataFrame) -> dict:
    """BP event_id -> (espn game_id, method). Same 4 stages as the CBB
    game-lines extraction in extract_bp.run_cbb, target = all games."""
    g = games.copy()
    g["date"] = g["game_date"].astype(str)
    by_date: dict[str, list] = {}
    for r in g.itertuples():
        by_date.setdefault(r.date, []).append(r)

    exact_idx, swapped_idx = {}, {}
    for rows in by_date.values():
        for r in rows:
            exact_idx[(r.date, r.away_abbrev, r.home_abbrev)] = r.game_id
            swapped_idx[(r.date, r.home_abbrev, r.away_abbrev)] = r.game_id
    match: dict[int, tuple[int, str]] = {}
    claimed: set[int] = set()
    for e in events.itertuples():
        gid = exact_idx.get((e.et_date, e.away, e.home))
        if gid is not None and gid not in claimed:
            match[e.event_id] = (gid, "exact_abbrev")
            claimed.add(gid)

    id_of_game = {r.game_id: (r.away_id, r.home_id) for r in g.itertuples()}
    votes: dict[str, Counter] = defaultdict(Counter)
    ev_by_id = {e.event_id: e for e in events.itertuples()}
    for eid, (gid, _) in match.items():
        e = ev_by_id[eid]
        aid, hid = id_of_game[gid]
        votes[e.away][aid] += 1
        votes[e.home][hid] += 1
    bp2id = {a: c.most_common(1)[0][0] for a, c in votes.items()}
    COVERAGE["bp_abbrevs_learned"] = len(bp2id)
    COVERAGE["bp_abbrev_conflicts"] = {a: dict(c) for a, c in votes.items() if len(c) > 1}

    pair_idx = {}
    for r in g.itertuples():
        pair_idx[(r.date, frozenset([r.away_id, r.home_id]))] = r.game_id
    orient = {r.game_id: (r.away_id, r.home_id) for r in g.itertuples()}
    for e in events.itertuples():
        if e.event_id in match:
            continue
        a, h = bp2id.get(e.away), bp2id.get(e.home)
        if a is None or h is None:
            continue
        gid = pair_idx.get((e.et_date, frozenset([a, h])))
        if gid is not None and gid not in claimed:
            match[e.event_id] = (gid, "dict_pair" if orient[gid] == (a, h) else "dict_pair_swapped")
            claimed.add(gid)

    from cbb_team_match import match_pairs
    for date, rows in by_date.items():
        day_evs = [e for e in events.itertuples() if e.et_date == date and e.event_id not in match]
        left = [(e.away, e.home) for e in day_evs]
        left_ids = [e.event_id for e in day_evs]
        right_rows = [r for r in rows if r.game_id not in claimed]
        right = [(r.away_abbrev, r.home_abbrev) for r in right_rows]
        right_ids = [r.game_id for r in right_rows]
        if not left or not right:
            continue
        res = match_pairs(left, right, min_score=85)
        for entry in res["matched"]:
            lp, rp = entry["left"], entry["right"]
            if lp in left and rp in right:
                ev_id = left_ids[left.index(lp)]
                gid = right_ids[right.index(rp)]
                if gid not in claimed and ev_id not in match:
                    match[ev_id] = (gid, "fuzzy_pair" + ("_swapped" if entry.get("swapped") else ""))
                    claimed.add(gid)

    games_by_team_date: dict[tuple, list] = defaultdict(list)
    for r in g.itertuples():
        games_by_team_date[(r.date, r.away_id)].append(r.game_id)
        games_by_team_date[(r.date, r.home_id)].append(r.game_id)
    for e in events.itertuples():
        if e.event_id in match:
            continue
        for ab in (e.away, e.home):
            tid = bp2id.get(ab)
            if tid is None:
                continue
            cands = [gg for gg in games_by_team_date.get((e.et_date, tid), []) if gg not in claimed]
            if len(cands) == 1:
                match[e.event_id] = (cands[0], "single_side_anchor")
                claimed.add(cands[0])
                break

    COVERAGE["event_join_by_method"] = dict(Counter(m for _, m in match.values()))
    COVERAGE["events_matched"] = len(match)
    COVERAGE["events_total"] = len(events)
    return match


# ------------------------------------------------------------------ main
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
    logs["fname"] = logs["athlete_name"].map(fullname_norm)
    # compact join indexes: (game, surname) -> [(athlete_id, fname)], (game, fname) -> athlete_id
    log_by_game_surname: dict[tuple, list] = defaultdict(list)
    log_by_game_fname: dict[tuple, int] = {}
    for gid, aid, surn, fn in zip(logs["game_id"].to_numpy(), logs["athlete_id"].to_numpy(),
                                  logs["surname"].to_numpy(), logs["fname"].to_numpy()):
        log_by_game_surname[(gid, surn)].append((int(aid), fn))
        log_by_game_fname[(gid, fn)] = int(aid)
    COVERAGE["outcome_log_rows"] = int(len(logs))
    COVERAGE["outcome_log_games"] = int(logs["game_id"].nunique())

    raws, events = {}, None
    for mkt in MARKETS:
        df = load_series(mkt)
        raws[mkt] = df
        ev = df[["event_id", "scheduled", "away", "home", "date"]].drop_duplicates("event_id").copy()
        ev["et_date"] = X.et_date(ev["scheduled"])
        ev["file_date_agree"] = ev["et_date"] == ev["date"].astype(str)
        events = ev if events is None else pd.concat([events, ev]).drop_duplicates("event_id")
        COVERAGE[f"{mkt}_library_rows_loaded"] = int(len(df))
        COVERAGE[f"{mkt}_file_dates_with_rows"] = int(df["date"].nunique())
        COVERAGE[f"{mkt}_convention"] = X.convention_stats(df, mkt)
        print(f"[load] {mkt}: {len(df)} rows, {df['event_id'].nunique()} events")
    COVERAGE["file_date_agree_rate"] = float(events["file_date_agree"].mean())
    print(f"[events] union across markets: {len(events)}")

    match = match_events(events, games)
    ev2game = {eid: gid for eid, (gid, _) in match.items()}
    print(f"[events] matched {len(ev2game)}/{len(events)}")

    # ---------------- player join (per market, on priced player-games)
    def join_players(pg: pd.DataFrame) -> pd.DataFrame:
        pg = pg.copy()
        pg["game_id"] = pg["event_id"].map(ev2game)
        pg["surname"] = pg["player"].map(X.surname_norm)
        pg["fname"] = pg["player"].map(fullname_norm)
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

    # realized stats as a slim frame for a vectorized merge (no giant dicts)
    realized_df = logs[["game_id", "athlete_id", "points", "reb", "ast", "fg3m",
                        "minutes", "did_not_play"]].copy()
    realized_df["game_id"] = realized_df["game_id"].astype("float64")
    realized_df["athlete_id"] = realized_df["athlete_id"].astype("float64")
    STAT_COL = {"points": "points", "rebounds": "reb"}

    for mkt, stat in MARKETS.items():
        df = raws[mkt]
        frames_cons, frames_books = [], []
        for snap, sub in [("close", X.close_rows(df)),
                          ("open", df[df["is_open"] == True].copy())]:  # noqa: E712
            if snap == "open":
                key = ["event_id", "player_id", "line", "book_id", "side", "is_open"]
                sub = sub.drop_duplicates(subset=key)
            sub = sub.copy()
            sub["et_date"] = X.et_date(sub["scheduled"])
            cons = X.prop_consensus(sub, ["event_id", "player_id"])
            cons["snapshot"] = snap
            frames_cons.append(cons)
            bk = X.prop_books_long(sub, ["event_id", "player_id", "et_date"])
            bk["snapshot"] = snap
            frames_books.append(bk)
        cons = pd.concat(frames_cons, ignore_index=True)
        books = pd.concat(frames_books, ignore_index=True)

        pg = df.drop_duplicates(subset=["event_id", "player_id"])[
            ["event_id", "player_id", "player", "away", "home"]].copy()
        pg["et_date"] = X.et_date(df.drop_duplicates(subset=["event_id", "player_id"])["scheduled"])
        pg = join_players(pg)
        pg["season_label"] = pg["game_id"].map(game_meta["season_label"])
        pg["season"] = pg["game_id"].map(game_meta["season"]) - 1  # start year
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
        print(f"[{mkt}] {COVERAGE[mkt]}")

        # ---- per-season coverage truth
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

        # ---- low-line descriptive (close snapshot only)
        close = cons[cons["snapshot"] == "close"].copy()
        low = {}
        if len(close):
            idx = close.sort_values(["n_books", "line"]).groupby(
                ["event_id", "player_id"])["n_books"].idxmax()
            main = close.loc[idx]
            low["player_games_with_close_consensus"] = int(len(main))
            low["main_line_hist"] = {str(k): int(v) for k, v in
                                     main["line"].value_counts().sort_index().items()}
            band = main[(main["line"] >= 0.5) & (main["line"] <= 4.5)]
            low["main_line_in_0.5_4.5"] = int(len(band))
            low["main_line_in_0.5_4.5_share"] = float(len(band) / len(main)) if len(main) else None
            low["main_line_band_by_value"] = {str(k): int(v) for k, v in
                                              band["line"].value_counts().sort_index().items()}
            anyrung = close[(close["line"] >= 0.5) & (close["line"] <= 4.5)]
            low["player_games_with_any_rung_in_band"] = int(
                anyrung.drop_duplicates(["event_id", "player_id"]).shape[0])
            low["rungs_in_band"] = int(len(anyrung))
            by_season_band = {}
            for sl, grp in band.groupby("season_label"):
                tot = main[main["season_label"] == sl]
                by_season_band[sl] = {"in_band": int(len(grp)), "total": int(len(tot)),
                                      "share": float(len(grp) / len(tot)) if len(tot) else None}
            low["band_share_by_season"] = by_season_band
        COVERAGE[f"{mkt}_low_lines"] = low
        print(f"[{mkt}] low lines: {json.dumps(low)[:400]}")

    # ---------------- outcomes bank (full span, from the SDV logs)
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
    print("[outcomes]", COVERAGE["outcomes_bank"])

    (HERE / "extraction_coverage_cbb_props.json").write_text(
        json.dumps(COVERAGE, indent=1, default=str))
    print("coverage ->", HERE / "extraction_coverage_cbb_props.json")


if __name__ == "__main__":
    main()
