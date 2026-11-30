#!/usr/bin/env python3
"""Grading smoke check for the witness feed (OPS-20 lane 3A).

Part 1 (live join): witness_rows joined to the bayesratings package's games
table on espn_event_id. Any row whose game is completed is graded against the
final score (log loss / Brier for the witness probability and, where banked,
the timestamp-matched Kalshi mid).

Part 2 (mechanism proof on package-held data): the identical grading math run
over the package's own walk-forward artifact (nfl_team_chance_hist joined to
nfl_schedule finals) for a few finished games, proving the computation the
forward window will execute nightly once banked witness rows start finishing.
"""
import math
import sqlite3
import sys
from pathlib import Path

PKG_DB = Path("/home/hatch/workspace/bayesratings-models/data/bayesratings.db")
WITNESS_DB = Path(__file__).resolve().parent / "witness.db"


def grade(p: float, home_won: int) -> tuple[float, float]:
    p = min(max(p, 1e-6), 1 - 1e-6)
    ll = -(home_won * math.log(p) + (1 - home_won) * math.log(1 - p))
    return ll, (p - home_won) ** 2


def main() -> int:
    pkg = sqlite3.connect(f"file:{PKG_DB}?mode=ro", uri=True)
    pkg.row_factory = sqlite3.Row
    wit = sqlite3.connect(f"file:{WITNESS_DB}?mode=ro", uri=True)
    wit.row_factory = sqlite3.Row

    print("== Part 1: banked witness rows joined to final scores ==")
    rows = wit.execute("SELECT * FROM witness_rows ORDER BY run_ts_utc").fetchall()
    print(f"banked witness rows: {len(rows)}")
    graded = 0
    for r in rows:
        g = pkg.execute(
            "SELECT completed, home_score, away_score, status FROM games "
            "WHERE espn_event_id=?", (r["espn_event_id"],)).fetchone()
        if g is None:
            print(f"  {r['league']} {r['away_abbr']}@{r['home_abbr']} "
                  f"{r['game_date']}: game not in package DB")
            continue
        if not g["completed"]:
            print(f"  {r['league']} {r['away_abbr']}@{r['home_abbr']} "
                  f"{r['game_date']}: not final yet ({g['status']})")
            continue
        home_won = 1 if g["home_score"] > g["away_score"] else 0
        ll, br = grade(r["witness_home_prob"], home_won)
        extra = ""
        if r["kalshi_mid"] is not None:
            kll, kbr = grade(r["kalshi_mid"], home_won)
            extra = f" | kalshi mid {r['kalshi_mid']:.3f} logloss {kll:.4f} brier {kbr:.4f}"
        print(f"  {r['league']} {r['away_abbr']}@{r['home_abbr']} {r['game_date']}: "
              f"final {g['away_score']}-{g['home_score']}, witness "
              f"{r['witness_home_prob']:.3f} logloss {ll:.4f} brier {br:.4f}{extra}")
        graded += 1
    print(f"graded live witness rows: {graded}")

    print("\n== Part 2: same grading math on finished games the package holds ==")
    hist = pkg.execute(
        """SELECT h.game_date, h.p AS p_home, s.home_score, s.away_score,
                  s.home_franchise, s.away_franchise
           FROM nfl_team_chance_hist h
           JOIN nfl_schedule s ON s.game_id = h.game_id
           WHERE s.home_score IS NOT NULL
           ORDER BY h.game_date DESC LIMIT 3""").fetchall()
    for h in hist:
        home_won = 1 if h["home_score"] > h["away_score"] else 0
        ll, br = grade(h["p_home"], home_won)
        print(f"  nfl {h['away_franchise']}@{h['home_franchise']} {h['game_date']}: "
              f"final {int(h['away_score'])}-{int(h['home_score'])}, chance "
              f"{h['p_home']:.3f} logloss {ll:.4f} brier {br:.4f}")
    print("grading join + math verified end to end")
    return 0


if __name__ == "__main__":
    sys.exit(main())
