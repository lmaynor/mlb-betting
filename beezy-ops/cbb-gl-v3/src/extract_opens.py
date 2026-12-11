#!/usr/bin/env python3
"""Extract the banked single-book timestamped OPENING lines for the two
graded CBB folds from the BettingPros library v1 (BNK-17 source bank).

The library carries exactly one row per (event, book, side, is_open).
is_open=True rows are the opening snapshot: in practice ONE book per
event-market carries the flagged pair (the book BettingPros records as
the opener source; it varies by event). The `updated` stamp on the pair
is the open timestamp (BNK-17 verified the DraftKings opener stamp
byte-identical to the live API's opener `created` field).

Output: outputs/opens.parquet, one row per (game_id, market) with the
single book, both sides' odds, the line (spread/total), the open stamp
(UTC), the scheduled tip (UTC), and the ET date of the open stamp.
Join: the extract_bp staged join (exact abbrev on ET date -> learned
BP->ESPN dictionary -> swap-safe fuzzy pair match -> single-side
anchor), copied conventions.
"""
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

BEEZY = Path.home() / "workspace/beezy"
HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "outputs"
sys.path.insert(0, str(BEEZY / "bettingpros-library-v1"))
sys.path.insert(0, str(BEEZY / "cbb-odds-backfill" / "team_match"))
from reader import load  # noqa: E402
from cbb_team_match import match_pairs  # noqa: E402

ET = ZoneInfo("America/New_York")
LOAD_START, LOAD_END = "2024-11-01", "2026-04-30"


def et_date(s):
    ts = pd.to_datetime(s, utc=True)
    return ts.dt.tz_convert(ET).dt.strftime("%Y-%m-%d")


def main():
    graded = pd.read_parquet(BEEZY / "gl-wave3/outputs/cbb_graded.parquet")
    master = pd.read_parquet(BEEZY / "cbb/data/games.parquet")
    master = master[master["game_id"].isin(graded["game_id"])].copy()
    master["date"] = master["game_date"].astype(str)
    gmeta = graded[["game_id", "season", "graded"]].merge(
        master[["game_id", "date", "home_id", "away_id", "home_name", "away_name",
                "home_abbrev", "away_abbrev", "home_score", "away_score"]],
        on="game_id", how="left")
    gmeta = gmeta[gmeta["season"].isin([2025, 2026])].copy()
    print(f"fold games (master-joined): {len(gmeta)}")

    raw, events = {}, None
    for mkt in ["moneyline", "spread", "total"]:
        cache = OUT / f"raw_{mkt}.parquet"
        if cache.exists():
            df = pd.read_parquet(cache)
            print(f"{mkt}: from cache, {len(df)} rows", flush=True)
        else:
            parts = []
            for lo, hi in [("2024-11-01", "2025-04-15"), ("2025-11-01", "2026-04-15")]:
                parts.append(load(f"ncaab/games/{mkt}", lo, hi))
                print(f"{mkt}: loaded span {lo}..{hi}", flush=True)
            df = pd.concat(parts, ignore_index=True)
            df.to_parquet(cache, index=False)
        raw[mkt] = df
        ev = df[["event_id", "scheduled", "away", "home", "date"]].drop_duplicates("event_id").copy()
        ev["et_date"] = et_date(ev["scheduled"])
        events = ev if events is None else pd.concat([events, ev]).drop_duplicates("event_id")
    print(f"library events in span: {len(events)}")

    # ---------------- join (extract_bp stages) ----------------
    m_by_date = {}
    for r in gmeta.itertuples():
        m_by_date.setdefault(r.date, []).append(r)
    exact_idx = {}
    for rows in m_by_date.values():
        for r in rows:
            exact_idx[(r.date, r.away_abbrev, r.home_abbrev)] = r.game_id
    match, claimed = {}, set()
    for e in events.itertuples():
        gid = exact_idx.get((e.et_date, e.away, e.home))
        if gid is not None and gid not in claimed:
            match[e.event_id] = (gid, "exact_abbrev")
            claimed.add(gid)
    id_of_game = {r.game_id: (r.away_id, r.home_id) for r in gmeta.itertuples()}
    votes = defaultdict(Counter)
    for e in events.itertuples():
        if e.event_id in match:
            aid, hid = id_of_game[match[e.event_id][0]]
            votes[e.away][aid] += 1
            votes[e.home][hid] += 1
    bp2id = {a: c.most_common(1)[0][0] for a, c in votes.items()}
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
    games_by_team_date = defaultdict(list)
    for r in gmeta.itertuples():
        games_by_team_date[(r.date, r.away_id)].append(r.game_id)
        games_by_team_date[(r.date, r.home_id)].append(r.game_id)
    for e in events.itertuples():
        if e.event_id in match:
            continue
        for ab in (e.away, e.home):
            tid = bp2id.get(ab)
            if tid is None:
                continue
            cands = [g for g in games_by_team_date.get((e.et_date, tid), []) if g not in claimed]
            if len(cands) == 1:
                match[e.event_id] = (cands[0], "single_side_anchor")
                claimed.add(cands[0])
                break
    print(f"matched {len(match)}/{len(events)} events; {len(claimed)} fold games")
    ev2game = {eid: gid for eid, (gid, _) in match.items()}

    # ---------------- opens extraction ----------------
    rows, qa = [], {}
    for mkt, sides in [("moneyline", ("home", "away")),
                       ("spread", ("home", "away")),
                       ("total", ("over", "under"))]:
        df = raw[mkt]
        o = df[df["is_open"] == True].copy()  # noqa: E712
        o = o[o["event_id"].isin(ev2game)].copy()
        o["game_id"] = o["event_id"].map(ev2game)
        n_books_per = o.groupby(["event_id"])["book"].nunique()
        qa[mkt] = {
            "open_rows": int(len(o)),
            "events_with_open": int(o["event_id"].nunique()),
            "events_multi_book_open": int((n_books_per > 1).sum()),
            "books": {k: int(v) for k, v in o.groupby("book")["event_id"].nunique().items()},
        }
        for (gid, eid), grp in o.groupby(["game_id", "event_id"]):
            books = grp["book"].unique()
            book = books[0]
            g = grp[grp["book"] == book]
            sides_d = {r.side: r for r in g.itertuples()}
            if not all(s in sides_d for s in sides):
                continue
            s0, s1 = sides_d[sides[0]], sides_d[sides[1]]
            upd = pd.to_datetime(g["updated"]).max()  # pair stamp (sides share it in practice)
            sch = pd.to_datetime(g["scheduled"]).iloc[0]
            rows.append({
                "game_id": gid, "bp_event_id": eid, "market": mkt, "book": book,
                "odds_0": float(s0.odds), "odds_1": float(s1.odds),
                "line_0": float(s0.line) if pd.notna(s0.line) else np.nan,
                "line_1": float(s1.line) if pd.notna(s1.line) else np.nan,
                "t_open_utc": upd, "scheduled_utc": sch,
            })
    op = pd.DataFrame(rows)
    op["t_open_et_date"] = pd.to_datetime(op["t_open_utc"], utc=True).dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    op["hrs_before_tip"] = (pd.to_datetime(op["scheduled_utc"]) - pd.to_datetime(op["t_open_utc"])).dt.total_seconds() / 3600.0
    op.to_parquet(OUT / "opens.parquet", index=False)
    print(json.dumps(qa, indent=1))
    print(f"opens rows: {len(op)}; hrs_before_tip describe:")
    print(op.groupby("market")["hrs_before_tip"].describe().to_string())
    (OUT / "opens_qa.json").write_text(json.dumps(qa, indent=1, default=float))


if __name__ == "__main__":
    main()
