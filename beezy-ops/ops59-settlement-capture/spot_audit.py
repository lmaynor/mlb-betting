#!/usr/bin/env python3
"""OPS-59 acceptance-5 spot audit: independently re-derive 20 banked
resolved rows from the raw source files (a separate code path from
resolve_settlements.py: direct pandas/csv reads, no resolver imports
except the shared norm_name identity primitive) and compare
actual_stat and outcome exactly. Also cross-checks all 10 Dec 3 NHL
fires against the shadow bank's own graded summary list, and scans
the whole bank for PUSH_VOID / did_not_play rows.
"""
import csv
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, "/home/hatch/workspace/mlb-betting-modeling")
from ev.props import norm_name  # noqa: E402

BANK = Path("/home/hatch/workspace/beezy/settlement-bank")
NBA_MASTER = Path("/home/hatch/workspace/beezy/novig-offset-ladder/data/"
                  "nba_player_boxscores_master.csv")
SKATER = Path("/home/hatch/workspace/beezy/res07-work/data/nhlroot/NHL/"
              "skater_boxscores_master.csv")
LOGS = Path("/home/hatch/workspace/beezy/dataset-hunt/sportsleader/"
            "nba_player_game_logs_2027.parquet")
STATCOL = {"rebounds": "rebounds", "steals": "steals", "blocks": "blocks"}


def latest(date):
    out = {}
    for line in open(BANK / date / "settlements.jsonl"):
        r = json.loads(line)
        tag = ""
        for part in (r.get("notes") or "").split(";"):
            if part.strip().startswith("seed_population="):
                tag = part.strip().split("=", 1)[1]
        out[(r["ticker"], r["side"], tag)] = r
    return out


def expect_outcome(side, strike, actual):
    if actual == strike:
        return "PUSH_VOID"
    over = actual > strike
    return "WIN" if (side == "yes") == over else "LOSS"


def main():
    checks = []  # (label, ok, detail)

    def check(label, bank_row, actual):
        want = expect_outcome(bank_row["side"], bank_row["strike"], actual)
        ok = (bank_row["actual_stat"] == actual
              and bank_row["outcome"] == want)
        checks.append((label, ok,
                       f"bank actual={bank_row['actual_stat']} "
                       f"outcome={bank_row['outcome']} | hand actual={actual} "
                       f"outcome={want}"))

    # ---- Nov 30 NBA from the sportsleader parquet, direct read ----
    logs = pd.read_parquet(LOGS)
    logs["game_date"] = logs["game_date"].astype(str).str[:10]
    logs = logs[logs["game_date"] == "2026-11-30"]
    logs["nn"] = logs["player_name"].map(norm_name)
    b30 = latest("2026-11-30")
    nba30 = [r for r in b30.values() if r["family"] == "KXNBAREB"]
    for r in nba30[:4]:
        hit = logs[logs["nn"] == norm_name(r["player"])]
        assert len(hit) == 1, (r["player"], len(hit))
        check(f"Nov30 {r['player']}", r, float(hit.iloc[0]["rebounds"]))

    # ---- Dec 1 seed rows from the race-bank outcomes file ----
    outcomes = {json.loads(l)["ticker"]: json.loads(l)["actual_rebounds"]
                for l in open("/home/hatch/workspace/beezy/rebounds-shadow-arms/"
                              "race_bank/2026-12-01/outcomes_day.jsonl")}
    b01 = latest("2026-12-01")
    a1 = [r for (t, s, tag), r in b01.items()
          if tag == "verification_audit_verified"]
    a2 = [r for (t, s, tag), r in b01.items()
          if tag == "challenger_b1_fires" and r["outcome"] != "UNRESOLVED"]
    for r in a1[:2] + a2[:2]:
        check(f"Dec1 {r['player']}", r, float(outcomes[r["ticker"]]))

    # ---- Dec 3 + Dec 4 NBA from the refreshed master, direct read ----
    want_dates = {"2026-12-04", "2026-12-05"}  # provider dates slate+1
    games_seen = {}
    rows_by_key = {}
    with open(NBA_MASTER, newline="") as fh:
        for row in csv.DictReader(fh):
            if row["date"] in want_dates and row["played"] == "True":
                rows_by_key.setdefault(
                    (row["date"], norm_name(row["name"])),
                    row)
    b03, b04 = latest("2026-12-03"), latest("2026-12-04")
    picks = []
    for fam in ("KXNBASTL", "KXNBABLK"):
        picks += [r for r in b03.values() if r["family"] == fam][:2]
    picks += [r for r in b03.values() if r["family"] == "KXNBAREB"][:1]
    picks += [r for r in b04.values() if r["family"] == "KXNBAREB"][:4]
    for r in picks:
        prov = "2026-12-04" if r["date"] == "2026-12-03" else "2026-12-05"
        row = rows_by_key[(prov, norm_name(r["player"]))]
        check(f"{r['date']} {r['player']} {r['stat_name']}", r,
              float(row[STATCOL[r["stat_name"]]]))

    # ---- NHL goals from the skater master, direct read ----
    skat = {}
    with open(SKATER, newline="") as fh:
        for row in csv.DictReader(fh):
            if row["date"] in ("2026-11-30", "2026-12-02", "2026-12-03"):
                skat[(row["date"], int(row["player_id"]))] = row
    nhl_picks = ([r for r in b30.values() if r["family"] == "KXNHLGOAL"][:1]
                 + [r for r in latest("2026-12-02").values()
                    if r["family"] == "KXNHLGOAL"][:2]
                 + [r for r in b03.values()
                    if r["family"] == "KXNHLGOAL"][:2])
    for r in nhl_picks:
        row = skat[(r["date"], r["player_id"])]
        check(f"{r['date']} NHL {r['player']}", r, float(row["goals"]))

    # ---- Dec 3 NHL: full 10-fire cross-check vs the shadow's own grades ----
    summ = json.load(open("/home/hatch/workspace/beezy/nhl-wave3/shadow_bank/"
                          "2026-12-03.summary.json"))
    graded = summ["grade"]["fires"]
    by_ticker = {r["ticker"]: r for r in b03.values()
                 if r["family"] == "KXNHLGOAL"}
    x_ok = 0
    for g in graded:
        br = by_ticker[g["ticker"]]
        won = br["outcome"] == "WIN"
        if float(g["actual_goals"]) == br["actual_stat"] and won == g["won"]:
            x_ok += 1
    checks.append((f"Dec3 NHL shadow-summary cross-check ({x_ok}/10)", x_ok == 10,
                   "bank actual_goals and won flags vs shadow summary grades"))

    # ---- whole-bank PUSH_VOID / DNP scan ----
    npv = ndnp = 0
    for d in sorted(p.name for p in BANK.glob("2026-*")):
        for r in latest(d).values():
            if r["outcome"] == "PUSH_VOID":
                npv += 1
            if r["did_not_play"]:
                ndnp += 1
    print(f"PUSH_VOID rows in bank: {npv}; did_not_play rows: {ndnp}")

    bad = 0
    for label, ok, detail in checks:
        print(("PASS " if ok else "FAIL ") + label + " | " + detail)
        bad += 0 if ok else 1
    print(f"spot audit: {len(checks) - bad}/{len(checks)} checks pass "
          f"(20 row re-derivations + 1 ten-row cross-check)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
