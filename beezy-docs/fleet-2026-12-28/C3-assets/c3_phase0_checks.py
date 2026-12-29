"""C3 / MOD-36 Phase 0 read-only checks (Dec 28, 2026). Source only, no data.

Inputs are the staged copies at
gs://concrete-crow-445205-m4-mlb-data/Models/nba-pra/inputs/ (read with
`gcloud storage cp`), plus optional pool files in the generator's
family_probs format (one JSON object per line; one row = one
(game_id, person_id) = one player-game). The family file's game_id is an
ESPN event id (e.g. 401937096) while the trunk game_id is an NBA game id
(e.g. 22300216), so the pool table joins on person_id within the slate
date (a player plays at most one game per date).

Subcommands:
  clock   <tables_dir>
      PROXY point-in-time audit. The staged tables carry NO column named
      available_at. The nearest columns are last_update_date (priors_v2,
      t2) and asof_date (t1). Counts rows whose as-of date is NOT strictly
      before game_date. This is NOT the ruling's available_at audit.
  pool    <tables_dir> <pool_dir> <start_date> <end_date>
      Four-column pool table per slate date from the trunk (played) and
      one family-format file per date (given). Date range is inclusive.
  inj     <family_file.jsonl> <report.csv>
      Injury-source clock check on one slate: counts rows whose
      injury_report_ts is later than the row's own tip_utc, and whether
      the report file's banked_at_utc is later than the slate's first and
      last tip. report.csv is the injury-bank file named by the rows'
      injury_report_ts (columns report_ts_et, banked_at_utc).
Run with: python -I c3_phase0_checks.py <subcommand> ...
Needs pandas + pyarrow.
"""
import json
import os
import sys

import pandas as pd


def clock(tables):
    out = {}
    for name, col in (("priors_v2_snapshots", "last_update_date"),
                      ("t2_minutes_mixture", "last_update_date"),
                      ("t1_game_priors", "asof_date")):
        d = pd.read_parquet(os.path.join(tables, name + ".parquet"))
        gd = pd.to_datetime(d["game_date"])
        a = pd.to_datetime(d[col])
        out[name] = {"rows": int(len(d)), "asof_col": col,
                     "asof_null": int(a.isna().sum()),
                     "asof_ge_game_date": int((a >= gd).sum()),
                     "asof_gt_game_date": int((a > gd).sum())}
    print(json.dumps(out, indent=1))


def pool(tables, pool_dir, d0, d1):
    pg = pd.read_parquet(os.path.join(tables, "player_game_repaired.parquet"))
    dt = pd.read_parquet(os.path.join(tables, "priors_v2_snapshots.parquet"),
                         columns=["game_id", "person_id", "game_date"])
    pg = pg.merge(dt, on=["game_id", "person_id"], how="left")
    pg["game_date"] = pd.to_datetime(pg["game_date"])
    rows = []
    for day in pd.date_range(d0, d1):
        ds = day.strftime("%Y-%m-%d")
        f = os.path.join(pool_dir, f"probabilities_KXNBAPRA_{ds}.jsonl")
        if not os.path.exists(f):
            rows.append({"date": ds, "status": "NO_POOL_FILE"})
            continue
        with open(f) as fh:
            given = {r["person_id"]
                     for r in map(json.loads, (x for x in fh if x.strip()))}
        day_pg = pg[pg["game_date"] == day]
        played = {r.person_id
                  for r in day_pg.itertuples()
                  if r.played_official is not False and r.minutes > 0}
        gp = given & played
        sat = given - played
        miss = played - given
        rows.append({"date": ds, "status": "OK", "given": len(given),
                     "given_and_played": len(gp), "sat": len(sat),
                     "played_but_missed": len(miss),
                     "played_total": len(played),
                     "check_given_eq_played_plus_sat":
                         len(given) == len(gp) + len(sat),
                     "check_played_eq_in_pool_plus_missed":
                         len(played) == len(gp) + len(miss)})
    print(pd.DataFrame(rows).to_string(index=False))


def inj(family_file, report_csv):
    with open(family_file) as fh:
        rows = [json.loads(x) for x in fh if x.strip()]
    rep = pd.read_csv(report_csv)
    banked = pd.to_datetime(rep["banked_at_utc"], utc=True).max()
    tips = pd.to_datetime([r["tip_utc"] for r in rows], utc=True)
    ts = [r["injury_report_ts"] for r in rows]
    none = sum(1 for t in ts if t is None)
    late = sum(1 for r in rows if r["injury_report_ts"] is not None and
               pd.Timestamp(r["injury_report_ts"]).tz_convert("UTC")
               > pd.Timestamp(r["tip_utc"]))
    print(json.dumps({
        "rows": len(rows), "rows_injury_report_ts_null": none,
        "rows_injury_report_ts_after_own_tip": late,
        "report_banked_at_utc_max": str(banked),
        "first_tip_utc": str(tips.min()), "last_tip_utc": str(tips.max()),
        "banked_after_first_tip": bool(banked > tips.min()),
        "banked_after_last_tip": bool(banked > tips.max())}, indent=1))


if __name__ == "__main__":
    if len(sys.argv) >= 3 and sys.argv[1] == "clock":
        clock(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == "inj":
        inj(sys.argv[2], sys.argv[3])
    elif len(sys.argv) == 6 and sys.argv[1] == "pool":
        pool(*sys.argv[2:])
    else:
        print(__doc__)
        sys.exit(2)
