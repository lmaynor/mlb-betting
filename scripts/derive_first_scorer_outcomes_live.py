#!/usr/bin/env python3
"""scripts/derive_first_scorer_outcomes_live.py -- OPS-94 parallel first-basket settlement.

The DEC-08 mirror derivation (scripts/derive_first_scorer_outcomes.py) reads the hoopR
season play-by-play mirror, which went stale at Nov 10, 2026; every DEC-08 priced NBA game
after that date is unsettled and the DEC-09 accrual is frozen. This runner derives the same
outcome rows PER GAME from that game's own ESPN play-by-play (nba.data.first_basket_live)
and banks them under the parallel prefix FirstScorer/outcomes_live/ -- beside the mirror
bank, never over it. The mirror path stays authoritative for its games; the live path only
ever fills games the mirror bank does not have.

Two modes:
  --validate-season YYYY [--limit N]
      Run the live derivation over games the MIRROR path has already settled (that
      season's banked outcomes parquet) and report per-variant agreement. Read-only
      against the bank; fetches ESPN per game. This is the gate: priced games are
      settled only when this agreement is exact, or every disagreement is explained
      as a mirror-path error with the play cited.
  --settle-priced
      Find priced NBA games (DEC-09 grader assembly) with no mirror-bank outcome,
      resolve each game's ESPN id from the scoreboard for its ET date, derive the
      outcome from the game's own play-by-play (final games only), and merge the
      rows into the parallel live outcomes parquet for their season.

DISABLED BY DEFAULT, same guard shape as the other first-scorer runners: without BOTH
--execute AND FIRST_SCORER_LIVE_SETTLEMENT_ENABLED=1 the settle mode writes NOTHING
(validation is read-only and runs ungated). No Decisions API calls are made here.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

log = logging.getLogger("derive_first_scorer_outcomes_live")
ENABLE_ENV = "FIRST_SCORER_LIVE_SETTLEMENT_ENABLED"

# Team abbreviations need NO translation for scoreboard matching: the ESPN scoreboard,
# the ESPN summary feed, and the hoopR outcomes bank all use the same convention
# (Utah = UTAH, Washington = WSH; measured Dec 7, 2026). The one mismatch found was in
# the DEC-09 grader's own NBA map (Washington Wizards -> "WAS", the NFL convention);
# fixed at the source in ev/first_scorer_grader.py by this lane.


def execution_allowed(execute_flag: bool, environ) -> tuple:
    if not execute_flag:
        return False, "no --execute flag"
    if environ.get(ENABLE_ENV) != "1":
        return False, f"{ENABLE_ENV} is not set to 1"
    return True, f"both gates present (--execute and {ENABLE_ENV}=1)"


def _norm(name) -> str:
    from ev.first_scorer_grader import normalize_player
    return normalize_player(name) if isinstance(name, str) else ""


def validate_season(storage, season: int, limit: int | None = None) -> dict:
    """Live derivation vs the mirror bank for one season: per-variant agreement."""
    from nba.data import first_basket_live as L
    bank = storage.read_parquet(
        f"FirstScorer/outcomes/basketball_nba/first_basket_{season}.parquet")
    bank = bank.sort_values(["game_date", "game_id"])
    if limit:
        bank = bank.head(limit)
    fields = ["first_point_player", "first_fg_player", "first_point_team",
              "first_fg_team", "home_team", "away_team", "game_date"]
    agree = {f: 0 for f in fields}
    disagreements = []
    underivable = []
    n = 0
    for _, row in bank.iterrows():
        gid = str(row["game_id"])
        try:
            summary = L.fetch_game_summary(gid)
        except Exception as exc:  # noqa: BLE001
            underivable.append({"game_id": gid, "reason": f"fetch failed: {exc}"})
            continue
        rec = L.derive_game_outcome(summary)
        if rec is None:
            underivable.append({"game_id": gid, "reason": "no derivable first basket"})
            continue
        n += 1
        diffs = {}
        for f in fields:
            mine, theirs = rec.get(f), row.get(f)
            same = (_norm(mine) == _norm(theirs)) if "player" in f else \
                (str(mine)[:10] == str(theirs)[:10] if f == "game_date"
                 else str(mine) == str(theirs))
            if same:
                agree[f] += 1
            else:
                diffs[f] = {"live": mine, "mirror": theirs}
        if diffs:
            disagreements.append({
                "game_id": gid, "game_date": str(row["game_date"])[:10],
                "matchup": f"{row['away_team']} @ {row['home_team']}", "diffs": diffs,
                "live_first_scoring_plays": {
                    "first_point_text": rec.get("first_point_text"),
                    "first_fg_text": rec.get("first_fg_text")}})
    return {"season": season, "bank_games": int(len(bank)), "derived": n,
            "underivable": underivable,
            "agreement": {f: (agree[f] / n if n else None) for f in fields},
            "agreement_counts": agree, "disagreements": disagreements}


def settle_priced(storage, execute: bool) -> dict:
    """Derive outcomes for priced NBA games the mirror bank cannot settle."""
    import pandas as pd
    from ev import first_scorer_grader as G
    from nba.data import first_basket_live as L

    games, funnel = G.assemble_games(storage, G.SPORT_NBA)
    outcomes = G.load_outcomes(storage, G.SPORT_NBA)
    # Incremental: games already settled by an earlier live run are not re-derived.
    import pandas as pd
    from nba.data import first_basket_live as _L
    live_frames = []
    for key in sorted(storage.list_keys(_L.LIVE_OUTCOME_PREFIX + "/")):
        if key.endswith(".parquet"):
            live_frames.append(storage.read_parquet(key))
    live_bank = pd.concat(live_frames, ignore_index=True) if live_frames else None
    priced = [g for g in games if "listed" in g]
    unsettled = []
    for g in priced:
        if G.join_outcome(g, outcomes, G.SPORT_NBA) is not None:
            continue
        if live_bank is not None and len(live_bank) and \
                G.join_outcome(g, live_bank, G.SPORT_NBA) is not None:
            continue
        unsettled.append(g)

    settled_rows, skipped = [], []
    board_cache: dict[str, list[dict]] = {}
    for g in unsettled:
        amap = G.NBA_TEAM_ABBREV
        home = amap.get(g["home_team"])
        away = amap.get(g["away_team"])
        ymd = g["date_et"].replace("-", "")
        if ymd not in board_cache:
            board_cache[ymd] = L.fetch_scoreboard(ymd)
        match = [e for e in board_cache[ymd]
                 if e["home"] == home and e["away"] == away]
        if len(match) != 1:
            skipped.append({"event_id": g["event_id"], "date_et": g["date_et"],
                            "matchup": f"{g['away_team']} @ {g['home_team']}",
                            "reason": f"scoreboard match count {len(match)}"})
            continue
        ev = match[0]
        if ev["state"] != "post":
            skipped.append({"event_id": g["event_id"], "date_et": g["date_et"],
                            "matchup": f"{g['away_team']} @ {g['home_team']}",
                            "reason": f"game not final (state={ev['state']})"})
            continue
        try:
            rec = L.derive_game_outcome(L.fetch_game_summary(ev["game_id"]))
        except Exception as exc:  # noqa: BLE001
            rec = None
            skipped.append({"event_id": g["event_id"], "date_et": g["date_et"],
                            "matchup": f"{g['away_team']} @ {g['home_team']}",
                            "reason": f"fetch failed: {exc}"})
            continue
        if rec is None:
            skipped.append({"event_id": g["event_id"], "date_et": g["date_et"],
                            "matchup": f"{g['away_team']} @ {g['home_team']}",
                            "reason": "no derivable first basket (never-guess)"})
            continue
        rec["_event_id"] = g["event_id"]
        rec["_date_et"] = g["date_et"]
        settled_rows.append(rec)

    written = {}
    if execute and settled_rows:
        by_season: dict[int, list[dict]] = {}
        for r in settled_rows:
            by_season.setdefault(int(r["season"]), []).append(r)
        for season, rows in by_season.items():
            key = L.live_outcome_key(season)
            new = pd.DataFrame(rows).drop(columns=["_event_id", "_date_et"])
            try:
                old = storage.read_parquet(key)
                new = pd.concat([old, new], ignore_index=True)
            except Exception:  # noqa: BLE001 -- no parallel file yet is the normal case
                pass
            new = new.drop_duplicates(subset=["game_id"], keep="last")
            storage.write_parquet(new, key)
            written[key] = int(len(new))
    return {"priced_total": len(priced), "unsettled_found": len(unsettled),
            "settled": [{k: r[k] for k in ("_event_id", "_date_et", "game_id",
                                            "first_point_player", "first_fg_player")}
                         for r in settled_rows],
            "skipped": skipped, "written": written}


def main(argv=None, environ=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--validate-season", type=int, help="compare live vs mirror bank for a season")
    ap.add_argument("--limit", type=int, help="validation: only the first N banked games")
    ap.add_argument("--settle-priced", action="store_true",
                    help="derive outcomes for priced games the mirror bank cannot settle")
    ap.add_argument("--execute", action="store_true",
                    help=f"allow writes (also requires env {ENABLE_ENV}=1)")
    ap.add_argument("--out", help="also write the JSON result to this local path")
    a = ap.parse_args(argv)
    environ = os.environ if environ is None else environ
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    from mlb_core import storage

    result = {"run_at": datetime.now(timezone.utc).isoformat()}
    if a.validate_season:
        result["validation"] = validate_season(storage, a.validate_season, a.limit)
        v = result["validation"]
        print(f"validation season {a.validate_season}: derived {v['derived']}/{v['bank_games']}, "
              f"underivable {len(v['underivable'])}, disagreements {len(v['disagreements'])}")
        for f, rate in v["agreement"].items():
            print(f"  agreement {f}: {rate if rate is None else round(rate, 4)}")
    if a.settle_priced:
        allowed, reason = execution_allowed(a.execute, environ)
        result["settle"] = settle_priced(storage, execute=allowed)
        s = result["settle"]
        print(f"settle-priced: priced {s['priced_total']}, unsettled found "
              f"{s['unsettled_found']}, settled {len(s['settled'])}, skipped {len(s['skipped'])} "
              f"(writes: {'EXECUTE' if allowed else 'NONE -- ' + reason})")
        for r in s["settled"]:
            print(f"  {r['_date_et']} event {r['_event_id']} -> game {r['game_id']}: "
                  f"point={r['first_point_player']} fg={r['first_fg_player']}")
        for r in s["skipped"]:
            print(f"  SKIPPED {r['date_et']} {r['matchup']}: {r['reason']}")
    if a.out:
        Path(a.out).write_text(json.dumps(result, indent=1, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
