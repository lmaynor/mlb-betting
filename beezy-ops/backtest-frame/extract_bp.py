"""BettingPros library extraction lane (Dec 2, 2026).

Extracts CLOSING prices from the banked BettingPros library v1 (GCS) and
joins them to the fleet's outcome frames. NO grading, NO verdicts, NO
kill-ledger rows — extraction + join + coverage only, per the lane brief.

Closing convention (verified empirically in this lane, see
EXTRACTION-REPORT.md): the library carries exactly one row per
(event, book, side, is_open). is_open=False rows are the closing snapshot:
is_main=True on ~100% of them and their `updated` stamps cluster at
tip + ~3-5 min (96%+ within +/-30 min of scheduled tip in the Nov 2025
probe). is_open=True rows are opening snapshots stamped ~a day before
tip. This matches the convention the RES-07 panel used (loaders.py:
"closing consensus = the is_open=False snapshot side").

Consensus rules (documented, grading lanes may re-cut):
  * independent books only: book_kind 'consensus' pseudo-book excluded;
    skins collapsed to parents (PartyCasino -> BetMGM, SugarHouse ->
    BetRivers; parent's row preferred when both quote);
  * per-book two-way POWER devig via frame.power_devig, then a plain
    mean across independent books (frame.consensus_from_panel's method);
  * K >= 3 is FLAGGED (k3), never enforced here — thin panels are
    emitted with their true book counts;
  * spread/total: consensus line = median book line; consensus prob =
    mean of per-book fairs among books quoting the consensus line when
    >= 2 such books exist, else the mean of all book fairs (flagged
    cons_off_line=True).

Usage: extract_bp.py [cbb|nba|nhl|all]
Outputs land in this directory (backtest-frame/).
"""
from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
BEEZY = Path("/home/hatch/workspace/beezy")
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(BEEZY / "bettingpros-library-v1"))
sys.path.insert(0, str(BEEZY / "cbb-odds-backfill" / "team_match"))

import frame as F  # noqa: E402
from reader import load  # noqa: E402

ET = ZoneInfo("America/New_York")
SKIN_PARENT = {"PartyCasino": "BetMGM", "SugarHouse": "BetRivers"}
COVERAGE: dict = {}


def indep_book(book: str) -> str:
    return SKIN_PARENT.get(book, book)


def et_date(scheduled: pd.Series) -> pd.Series:
    ts = pd.to_datetime(scheduled, utc=True)
    return ts.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def close_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Closing snapshot side only, deduped on the library's natural key."""
    c = df[df["is_open"] == False].copy()  # noqa: E712
    key = ["event_id", "book_id", "side", "is_open"]
    if "player_id" in c.columns:
        key = ["event_id", "player_id", "line", "book_id", "side", "is_open"]
    before = len(c)
    c = c.drop_duplicates(subset=key)
    c.attrs["dupes_dropped"] = before - len(c)
    return c


def convention_stats(df: pd.DataFrame, label: str) -> dict:
    """Timing/flag evidence for the is_open convention on one raw load."""
    d = df.copy()
    d["mins"] = (pd.to_datetime(d["updated"]) - pd.to_datetime(d["scheduled"])).dt.total_seconds() / 60.0
    out = {}
    for flag, name in [(False, "close"), (True, "open")]:
        s = d[d["is_open"] == flag]["mins"]
        if len(s):
            out[f"{label}_{name}_n"] = int(len(s))
            out[f"{label}_{name}_mins_median"] = float(s.median())
            out[f"{label}_{name}_mins_p10"] = float(s.quantile(0.10))
            out[f"{label}_{name}_mins_p90"] = float(s.quantile(0.90))
            out[f"{label}_{name}_within_pm30"] = float(s.between(-30, 30).mean())
            out[f"{label}_{name}_before_m30"] = float((s < -30).mean())
    cl = d[d["is_open"] == False]  # noqa: E712
    if len(cl):
        out[f"{label}_close_is_main_true"] = float((cl["is_main"] == True).mean())  # noqa: E712
    return out


def devig_pair(odds_a: float, odds_b: float) -> float:
    """POWER-devigged fair prob of side A from American odds pair."""
    return F.power_devig(F.american_to_decimal(odds_a), F.american_to_decimal(odds_b))


# --------------------------------------------------------------------- CBB
def run_cbb() -> None:
    graded = pd.read_parquet(BEEZY / "gl-wave3/outputs/cbb_graded.parquet")
    master = pd.read_parquet(BEEZY / "cbb/data/games.parquet")
    master = master[master["game_id"].isin(graded["game_id"])].copy()
    master["date"] = master["game_date"].astype(str)
    gmeta = graded[["game_id", "season", "graded"]].merge(
        master[["game_id", "date", "home_id", "away_id", "home_name", "away_name",
                "home_abbrev", "away_abbrev", "home_score", "away_score"]],
        on="game_id", how="left")
    print(f"[cbb] graded games with master names: {gmeta['home_name'].notna().sum()}/{len(gmeta)}")

    raw, events = {}, None
    conv = {}
    for mkt in ["moneyline", "spread", "total"]:
        df = load(f"ncaab/games/{mkt}", "2024-11-04", "2026-11-28")
        raw[mkt] = df
        conv.update(convention_stats(df, mkt))
        ev = df[["event_id", "scheduled", "away", "home", "date"]].drop_duplicates("event_id").copy()
        ev["et_date"] = et_date(ev["scheduled"])
        ev["file_date_agree"] = ev["et_date"] == ev["date"].astype(str)
        events = ev if events is None else pd.concat([events, ev]).drop_duplicates("event_id")
    COVERAGE["cbb_convention"] = conv
    COVERAGE["cbb_file_date_agree"] = float(events["file_date_agree"].mean())
    print(f"[cbb] library events in span: {len(events)}")

    # ---- join stage 1: exact abbreviation pair on ET date (naive baseline)
    m_by_date: dict[str, list] = {}
    for r in gmeta.itertuples():
        m_by_date.setdefault(r.date, []).append(r)
    exact_idx, swapped_idx = {}, {}
    for rows in m_by_date.values():
        for r in rows:
            exact_idx[(r.date, r.away_abbrev, r.home_abbrev)] = r.game_id
            swapped_idx[(r.date, r.home_abbrev, r.away_abbrev)] = r.game_id
    match: dict[int, tuple[int, str]] = {}  # event_id -> (game_id, method)
    claimed: set[int] = set()
    for e in events.itertuples():
        gid = exact_idx.get((e.et_date, e.away, e.home))
        if gid is not None and gid not in claimed:
            match[e.event_id] = (gid, "exact_abbrev")
            claimed.add(gid)

    # ---- learn BP-abbrev -> ESPN team id from stage-1 matches
    id_of_game = {r.game_id: (r.away_id, r.home_id) for r in gmeta.itertuples()}
    from collections import Counter, defaultdict
    votes: dict[str, Counter] = defaultdict(Counter)
    for e in events.itertuples():
        if e.event_id in match:
            aid, hid = id_of_game[match[e.event_id][0]]
            votes[e.away][aid] += 1
            votes[e.home][hid] += 1
    bp2id = {a: c.most_common(1)[0][0] for a, c in votes.items()}
    COVERAGE["cbb_bp_abbrevs_learned"] = len(bp2id)
    COVERAGE["cbb_bp_abbrev_conflicts"] = {
        a: dict(c) for a, c in votes.items() if len(c) > 1}

    # ---- join stage 2: learned dictionary pair
    pair_idx = {}
    for r in gmeta.itertuples():
        pair_idx[(r.date, frozenset([r.away_id, r.home_id]))] = r.game_id
    orient = {r.game_id: (r.away_id, r.home_id) for r in gmeta.itertuples()}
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

    # ---- join stage 3: swap-safe fuzzy pair match on abbreviations (team_match module)
    from cbb_team_match import match_pairs
    for date, rows in m_by_date.items():
        left = [(e.away, e.home) for e in events.itertuples()
                if e.et_date == date and e.event_id not in match]
        left_ids = [e.event_id for e in events.itertuples()
                    if e.et_date == date and e.event_id not in match]
        right = [(r.away_abbrev, r.home_abbrev) for r in rows if r.game_id not in claimed]
        right_ids = [r.game_id for r in rows if r.game_id not in claimed]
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

    # ---- join stage 4: single-side dictionary anchor, unique candidate
    games_by_team_date: dict[tuple, list] = defaultdict(list)
    for r in gmeta.itertuples():
        games_by_team_date[(r.date, r.away_id)].append(r.game_id)
        games_by_team_date[(r.date, r.home_id)].append(r.game_id)
    for e in events.itertuples():
        if e.event_id in match:
            continue
        for ab, other in [(e.away, e.home), (e.home, e.away)]:
            tid = bp2id.get(ab)
            if tid is None:
                continue
            cands = [g for g in games_by_team_date.get((e.et_date, tid), []) if g not in claimed]
            if len(cands) == 1:
                match[e.event_id] = (cands[0], "single_side_anchor")
                claimed.add(cands[0])
                break

    from collections import Counter as _C
    COVERAGE["cbb_join_by_method"] = dict(_C(m for _, m in match.values()))
    COVERAGE["cbb_events_matched"] = len(match)
    COVERAGE["cbb_events_total"] = len(events)
    COVERAGE["cbb_graded_games_matched"] = len(claimed)
    print(f"[cbb] matched {len(match)}/{len(events)} events; {len(claimed)} graded games")

    ev2game = {eid: gid for eid, (gid, _) in match.items()}
    method_of = {gid: m for _, (gid, m) in match.items()}

    # ---- closing extraction + consensus
    book_rows, cons_rows = [], {}
    for mkt in ["moneyline", "spread", "total"]:
        c = close_rows(raw[mkt])
        c = c[c["event_id"].isin(ev2game)].copy()
        c["game_id"] = c["event_id"].map(ev2game)
        c["book_indep"] = c["book"].map(indep_book)
        for r in c.itertuples():
            book_rows.append({"game_id": r.game_id, "bp_event_id": r.event_id, "market": mkt,
                              "book": r.book, "book_indep": r.book_indep, "book_kind": r.book_kind,
                              "side": r.side, "line": r.line, "odds": r.odds})
        real = c[c["book_kind"] != "consensus"]
        # parent book preferred over skin: sort so parent (book == book_indep) wins dedupe
        real = real.assign(_parent=(real["book"] == real["book_indep"]).astype(int)) \
                   .sort_values("_parent", ascending=False) \
                   .drop_duplicates(subset=["event_id", "book_indep", "side"])
        piv = {}
        for (eid, bk), grp in real.groupby(["event_id", "book_indep"]):
            sides = {r.side: r for r in grp.itertuples()}
            piv.setdefault(eid, []).append((bk, sides))
        for eid, books in piv.items():
            gid = ev2game[eid]
            if mkt == "moneyline":
                fairs = [devig_pair(s["home"].odds, s["away"].odds)
                         for _, s in books if "home" in s and "away" in s]
                if fairs:
                    cons_rows[(gid, mkt)] = {"cons_p": float(np.mean(fairs)),
                                             "cons_line": np.nan, "n_books": len(fairs),
                                             "n_at_line": len(fairs), "off_line": False}
            elif mkt == "spread":
                fairs, lines = [], []
                for _, s in books:
                    if "home" in s and "away" in s and pd.notna(s["home"].line):
                        fairs.append(devig_pair(s["home"].odds, s["away"].odds))
                        lines.append(float(s["home"].line))
                if fairs:
                    cl = float(np.median(lines))
                    at = [f for f, ln in zip(fairs, lines) if abs(ln - cl) < 0.01]
                    cons_rows[(gid, mkt)] = {
                        "cons_p": float(np.mean(at)) if len(at) >= 2 else float(np.mean(fairs)),
                        "cons_line": cl, "n_books": len(fairs), "n_at_line": len(at),
                        "off_line": len(at) < 2}
            else:  # total
                fairs, lines = [], []
                for _, s in books:
                    if "over" in s and "under" in s and pd.notna(s["over"].line):
                        fairs.append(devig_pair(s["over"].odds, s["under"].odds))
                        lines.append(float(s["over"].line))
                if fairs:
                    cl = float(np.median(lines))
                    at = [f for f, ln in zip(fairs, lines) if abs(ln - cl) < 0.01]
                    cons_rows[(gid, mkt)] = {
                        "cons_p": float(np.mean(at)) if len(at) >= 2 else float(np.mean(fairs)),
                        "cons_line": cl, "n_books": len(fairs), "n_at_line": len(at),
                        "off_line": len(at) < 2}

    out = gmeta.copy()
    out["bp_event_id"] = out["game_id"].map({g: e for e, g in ev2game.items()})
    out["join_method"] = out["game_id"].map(method_of)
    for mkt, short in [("moneyline", "ml"), ("spread", "spread"), ("total", "total")]:
        for field, col in [("cons_p", f"{short}_cons_p"), ("cons_line", f"{short}_cons_line"),
                           ("n_books", f"{short}_n_books"), ("n_at_line", f"{short}_n_at_line"),
                           ("off_line", f"{short}_off_line")]:
            out[col] = [cons_rows.get((g, mkt), {}).get(field) for g in out["game_id"]]
        out[f"{short}_k3"] = out[f"{short}_n_books"].fillna(0) >= 3
    out = out.rename(columns={"ml_cons_p": "ml_cons_p_home", "spread_cons_p": "spread_cons_p_home_cover",
                              "total_cons_p": "total_cons_p_over"})
    out.to_parquet(HERE / "cbb_prices.parquet", index=False)
    pd.DataFrame(book_rows).to_parquet(HERE / "cbb_prices_books.parquet", index=False)

    # ---- coverage by season x market + join QA
    cov = {}
    for season, grp in out.groupby("season"):
        cov[str(season)] = {"games": int(len(grp)), "join_matched": int(grp["join_method"].notna().sum())}
        for short in ["ml", "spread", "total"]:
            cov[str(season)][f"{short}_close"] = int(grp[f"{short}_n_books"].notna().sum())
            cov[str(season)][f"{short}_k3"] = int(grp[f"{short}_k3"].sum())
    COVERAGE["cbb_by_season"] = cov
    qa = out.dropna(subset=["spread_cons_line"]).copy()
    COVERAGE["cbb_qa_spread_line_vs_margin_r"] = float(
        np.corrcoef(qa["spread_cons_line"], qa["home_score"] - qa["away_score"])[0, 1])
    qa2 = out.dropna(subset=["ml_cons_p_home"]).copy()
    COVERAGE["cbb_qa_ml_mean_cons_p"] = float(qa2["ml_cons_p_home"].mean())
    COVERAGE["cbb_qa_ml_home_win_rate"] = float((qa2["home_score"] > qa2["away_score"]).mean())
    qa3 = out.dropna(subset=["total_cons_line"]).copy()
    COVERAGE["cbb_qa_total_line_vs_realized_r"] = float(
        np.corrcoef(qa3["total_cons_line"], qa3["home_score"] + qa3["away_score"])[0, 1])
    print("[cbb] done:", json.dumps(cov, indent=1))


# --------------------------------------------------------------------- NBA
_SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


def surname_norm(name: str) -> str:
    if not isinstance(name, str):
        return ""
    toks = name.strip().split()
    while len(toks) > 1 and toks[-1].lower().strip(".") in _SUFFIXES:
        toks = toks[:-1]
    s = toks[-1] if toks else ""
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    return s.lower().strip(".'- ")


def _valid_odds(o) -> bool:
    # American odds are >= +100 or <= -100; 0 / in-between values are
    # feed artifacts (observed: odds == 0 rows crash the devig)
    return o is not None and pd.notna(o) and (o >= 100 or o <= -100)


def prop_consensus(c: pd.DataFrame, group_keys: list[str],
                   sides: tuple[str, str] = ("over", "under")) -> pd.DataFrame:
    """Per (group, line): POWER-devigged consensus prob of sides[0] across
    independent books from closing rows. Returns one row per group+line."""
    real = c[c["book_kind"] != "consensus"].copy()
    real["book_indep"] = real["book"].map(indep_book)
    real = real.assign(_parent=(real["book"] == real["book_indep"]).astype(int)) \
               .sort_values("_parent", ascending=False) \
               .drop_duplicates(subset=group_keys + ["book_indep", "line", "side"])
    rows = []
    for key, grp in real.groupby(group_keys + ["line"]):
        books = {}
        for r in grp.itertuples():
            books.setdefault(r.book_indep, {})[r.side] = r.odds
        fairs = [devig_pair(v[sides[0]], v[sides[1]]) for v in books.values()
                 if sides[0] in v and sides[1] in v
                 and _valid_odds(v[sides[0]]) and _valid_odds(v[sides[1]])]
        if not fairs:
            continue
        rec = dict(zip(group_keys + ["line"], key))
        rec.update({"cons_p_over": float(np.mean(fairs)), "n_books": len(fairs),
                    "k3": len(fairs) >= 3, "target_side": sides[0]})
        rows.append(rec)
    return pd.DataFrame(rows)


def prop_consensus_single_sided(c: pd.DataFrame, group_keys: list[str]) -> pd.DataFrame:
    """Single-sided markets (first-basket self rows): per book the raw
    implied prob of the quoted side; consensus = mean across independent
    books. No devig is possible — the number carries the book's overround,
    flagged via target_side='implied_raw'."""
    real = c[c["book_kind"] != "consensus"].copy()
    real["book_indep"] = real["book"].map(indep_book)
    real = real.assign(_parent=(real["book"] == real["book_indep"]).astype(int)) \
               .sort_values("_parent", ascending=False) \
               .drop_duplicates(subset=group_keys + ["book_indep", "line"])
    rows = []
    for key, grp in real.groupby(group_keys + ["line"]):
        imps = [1.0 / F.american_to_decimal(r.odds) for r in grp.itertuples()
                if _valid_odds(r.odds)]
        if not imps:
            continue
        rec = dict(zip(group_keys + ["line"], key))
        rec.update({"cons_p_over": float(np.mean(imps)), "n_books": len(imps),
                    "k3": len(imps) >= 3, "target_side": "implied_raw"})
        rows.append(rec)
    return pd.DataFrame(rows)


def prop_books_long(c: pd.DataFrame, id_cols: list[str]) -> pd.DataFrame:
    real = c.copy()
    real["book_indep"] = real["book"].map(indep_book)
    piv = real.pivot_table(index=id_cols + ["book", "book_indep", "line"],
                           columns="side", values="odds", aggfunc="first").reset_index()
    return piv


def run_nba() -> None:
    games = pd.read_parquet(BEEZY / "live-sniper-signals/nba/data/games.parquet")
    games["date"] = pd.to_datetime(games["game_date"]).dt.strftime("%Y-%m-%d")
    date_of_game = dict(zip(games["game_id"], games["date"]))
    tri_of_team = {}
    for r in games.itertuples():
        tri_of_team[r.home_team_id] = r.home_tricode
        tri_of_team[r.away_team_id] = r.away_tricode

    duck = pd.read_parquet(BEEZY / "refit-program/duck02/player_game_repaired.parquet")
    duck["date"] = duck["game_id"].map(date_of_game)
    duck["surname"] = duck["player_name"].map(surname_norm)
    duck["tri"] = duck["team_id"].map(tri_of_team)
    duck_idx: dict[tuple, list] = {}
    for i, r in duck.iterrows():
        if isinstance(r["date"], str):
            duck_idx.setdefault((r["date"], r["surname"]), []).append(i)
    COVERAGE["nba_duck_games_with_dates"] = int(duck["date"].notna().sum())
    duck_rec = {i: {"person_id": r.person_id, "tri": r.tri, "pts": r.pts, "reb": r.reb,
                    "ast": r.ast, "stl": r.stl, "blk": r.blk}
                for i, r in duck.iterrows()}

    fams = {"steals": "stl", "blocks": "blk", "double-double": None, "first-basket": None}
    only = sys.argv[2] if len(sys.argv) > 2 else None
    if only:
        fams = {k: v for k, v in fams.items() if k == only}
    for fam, stat in fams.items():
        df = load(f"nba/props/{fam}", "2022-10-01", "2026-06-30")
        if fam == "steals":
            COVERAGE["nba_convention"] = convention_stats(df, "steals")
        c = close_rows(df)
        c["et_date"] = et_date(c["scheduled"])
        if fam == "first-basket":
            # The series replicates the whole candidate list under each
            # scraped player's page; only self rows (side == player) carry
            # that player's own price. ~1 featured player per game.
            c = c[c["player"].str.lower() == c["side"]].copy()
            cons = prop_consensus_single_sided(c, ["event_id", "player_id"])
        elif fam == "double-double":
            cons = prop_consensus(c, ["event_id", "player_id"], sides=("yes", "no"))
        else:
            cons = prop_consensus(c, ["event_id", "player_id"])
        books = prop_books_long(c, ["event_id", "player_id", "et_date"])
        # player-game identity for the join: one row per (event, player)
        pg = c.drop_duplicates(subset=["event_id", "player_id"])[
            ["event_id", "player_id", "player", "away", "home", "et_date"]].copy()
        pg["surname"] = pg["player"].map(surname_norm)
        # join to duck02 on (date, surname), disambiguated by team-in-event
        joined = amb = miss = 0
        j_person, j_real, j_dd = {}, {}, {}
        for r in pg.itertuples():
            cands = duck_idx.get((r.et_date, r.surname), [])
            ok = [i for i in cands if duck_rec[i]["tri"] in (r.away, r.home)]
            key = (r.event_id, r.player_id)
            if len(ok) == 1:
                d = duck_rec[ok[0]]
                joined += 1
                j_person[key] = d["person_id"]
                j_real[key] = float(d[stat]) if stat else np.nan
                j_dd[key] = (bool(sum([d["pts"] >= 10, d["reb"] >= 10, d["ast"] >= 10]) >= 2)
                             if fam == "double-double" else np.nan)
            else:
                if len(ok) > 1:
                    amb += 1
                else:
                    miss += 1
        pg["duck_person_id"] = [j_person.get((e, p)) for e, p in zip(pg["event_id"], pg["player_id"])]
        pg["realized"] = [j_real.get((e, p), np.nan) for e, p in zip(pg["event_id"], pg["player_id"])]
        pg["dd_hit"] = [j_dd.get((e, p), np.nan) for e, p in zip(pg["event_id"], pg["player_id"])]
        if cons.empty:
            cons = pg.assign(line=np.nan, cons_p_over=np.nan, n_books=0, k3=False,
                             target_side=None)
        else:
            cons = cons.merge(pg, on=["event_id", "player_id"], how="left")
        cons.to_parquet(HERE / f"nba_prices_{fam.replace('-', '_')}.parquet", index=False)
        books.to_parquet(HERE / f"nba_prices_{fam.replace('-', '_')}_books.parquet", index=False)
        pg_total = cons.drop_duplicates(subset=["event_id", "player_id"]).shape[0]
        COVERAGE[f"nba_{fam}"] = {
            "library_rows_span": int(len(df)), "close_rows": int(len(c)),
            "player_games_priced": int(pg_total),
            "rungs_priced": int(len(cons)),
            "joined_player_games": int(joined), "ambiguous": int(amb), "unmatched": int(miss),
            "join_rate": float(joined / pg_total) if pg_total else None,
            "k3_rungs": int(cons["k3"].sum()),
            "outcome_available": fam != "first-basket",
        }
        print(f"[nba] {fam}: {COVERAGE[f'nba_{fam}']}")


# --------------------------------------------------------------------- NHL
def run_nhl() -> None:
    df = load("nhl/props/blocked-shots")  # reader clamps to >= 2026-01-01
    COVERAGE["nhl_blocked_shots"] = {
        "rows_served": int(len(df)),
        "date_min": str(df["date"].min()) if len(df) else None,
        "date_max": str(df["date"].max()) if len(df) else None,
        "by_month": {str(k): int(v) for k, v in
                     df["date"].astype(str).str[:7].value_counts().sort_index().items()} if len(df) else {},
        "note": "reader serves no pre-2026 rows (manifest read restriction); "
                "no assembled NHL blocked-shots outcome frame exists in the audited "
                "banks, so no outcome join was attempted",
    }
    if not len(df):
        print("[nhl] blocked shots: reader served 0 rows")
        return
    c = close_rows(df)
    c["et_date"] = et_date(c["scheduled"])
    cons = prop_consensus(c, ["event_id", "player_id"])
    pg = c.drop_duplicates(subset=["event_id", "player_id"])[
        ["event_id", "player_id", "player", "away", "home", "et_date"]]
    cons = cons.merge(pg, on=["event_id", "player_id"], how="left")
    books = prop_books_long(c, ["event_id", "player_id", "et_date"])
    cons.to_parquet(HERE / "nhl_prices_blocked_shots.parquet", index=False)
    books.to_parquet(HERE / "nhl_prices_blocked_shots_books.parquet", index=False)
    COVERAGE["nhl_blocked_shots"].update({
        "close_rows": int(len(c)), "rungs_priced": int(len(cons)),
        "player_games_priced": int(cons.drop_duplicates(subset=["event_id", "player_id"]).shape[0]),
        "k3_rungs": int(cons["k3"].sum())})
    print("[nhl] blocked shots:", COVERAGE["nhl_blocked_shots"])


def external_crosscheck() -> dict:
    """Spot-check joined CBB closes against the backfill lane's external
    sample IF one exists on disk at run time; otherwise say so."""
    base = BEEZY / "cbb-odds-backfill"
    cands = [p for p in base.rglob("*") if p.is_file()
             and p.suffix in (".csv", ".parquet", ".json") and "team_match" not in str(p)]
    return {"external_sample_files_found": [str(p) for p in cands],
            "spot_check_done": False,
            "note": "no external sample existed on disk at extraction time"
            if not cands else "files present but not in a documented schema; not consumed"}


if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    if which in ("cbb", "all"):
        run_cbb()
    if which in ("nba", "all"):
        run_nba()
    if which in ("nhl", "all"):
        run_nhl()
    COVERAGE["external_crosscheck"] = external_crosscheck()
    suffix = f"{which}_{sys.argv[2]}" if len(sys.argv) > 2 else which
    out = HERE / f"extraction_coverage_{suffix}.json"
    out.write_text(json.dumps(COVERAGE, indent=1, default=str))
    print("coverage ->", out)
