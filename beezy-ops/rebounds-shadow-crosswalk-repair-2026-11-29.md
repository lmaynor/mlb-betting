# Rebounds STACK+E shadow — crosswalk repair memo (Nov 29, 2026)

**Verdict up top:** the shadow's Nov 28 "0 fires" day was a data defect, not a
no-edge day. Five Nov 28 events sat in the crosswalk state with no game_id, so
the scoring run's panel merge silently dropped the entire day. The mechanism is
fixed, Nov 28 is rescored on the repaired panel (**61 eval rows, 1 fire**), the
live state is repaired, and the original banked Nov 28 record is untouched. The
frozen STACK+E rule, sizing, and gate bars were not changed anywhere in this
repair.

## The defect mechanism

- The shadow runner (`modeling/build1/rebounds_shadow.py::score_shadow_day`)
  keeps a persistent crosswalk state in
  `~/workspace/beezy/rebounds-shadow/_state/` and extends it each run via
  `extend_nba_crosswalk` (`modeling/build1/sweep_crosswalks.py`).
- An extension run on Nov 28 (state dir first written Nov 28 23:29 UTC, before
  the Nov 28 games were played) matched the day's five BettingPros events
  against hoopR boxscores that did not exist yet. `_match_games_by_date_teams`
  recorded the miss the only way it can: a state row with `game_id = NaN`.
- `extend_nba_crosswalk` then treated any event_id already present in state as
  "known" and never rematched it. The scoring run (Nov 29, 13:07 UTC) loaded
  the polluted state, skipped the rematch, and its
  `panel.merge(gm_ok, how="inner")` (gm_ok = state rows with a game_id) dropped
  every Nov 28 panel row. The day banked as `n_eval_rows=0, day_fires=0` with
  no error anywhere: an empty panel wearing a quiet day's clothes.
- Any future shadow day pre-registered before its boxscores land would have
  failed the same silent way. The shadow runs through Dec 12, so this was a
  live recurrence risk, not a one-off.

## Audit — every banked shadow day, Nov 28 onward

Only one non-smoke shadow day has banked so far. The full state file was also
scanned: of its 7,150 rows, 266 have no game_id; 261 are inherited build-seed
rows for October preseason slates (2023–2026, BettingPros events with no game
in the regular/playoff boxscore set — never shadow days, out of scope), and
exactly 5 are the defect below. No other regular-season date in state is
unmatched. The defect is contained to Nov 28, as reported.

| Day | Status | Evidence |
|---|---|---|
| 2026-11-28 (shadow day 1) | **AFFECTED — rescored** | Banked: `n_eval_rows=0`, 0 fires (shadow_daily_log.csv). State: all 5 events (28169 ORL@WAS, 28170 BKN@CHA, 28171 IND@CHI, 28172 OKC@MIL, 28173 PHI@HOU) present with `game_id` NaN. Raw BP file: 2,531 rows, 81 distinct player-games. Repaired panel: 75 open/close player-games → 61 eval rows → **1 fire**. |
| 2026-11-27 (smoke only) | Clean (not shadow data) | Smoke run banked separately under `smoke/`: 139 eval rows, 0 fires, a legitimate no-fire day — its events were already matched in the seed crosswalk. Included as a control: the pipeline scores fine when matches exist. |
| 2026-11-29 | Not yet banked | Scores on the Nov 30 07:00 CT cron. Its events are not in state yet, so they match fresh with boxscores available; with the fix in place it is covered either way (see below). |

Cross-check against the prop singles desk lane's independent repaired copy:
they reported 75 player-games and 1 STACK+E fire for Nov 28. Reproduced
exactly — 75 is the open/close panel size on the repaired matches (81 raw
player-games − 6 lost in panel pairing), and the production runner's full
pipeline then carries 61 of them to eval rows. Both pipelines agree on the
fire count: **1**.

## The fix (state mechanism only; rules untouched)

`modeling/build1/sweep_crosswalks.py`, `extend_nba_crosswalk` only:

- "Known" now means "has a game_id". Existing state rows with `game_id` NaN
  for events in the day's file are rematched against the current boxscores,
  and the fresh match replaces the stale miss row instead of being dropped by
  the old keep-first dedup.
- Rows with a real game_id are never rematched (matches are stable), and a
  rematch that still finds no boxscore simply rewrites the miss — no behavior
  change for genuinely unmatchable events (e.g. the preseason seed rows).

Regression tests (in `tests/test_rebounds_shadow.py`):

- `test_extend_nba_crosswalk_rematches_rows_missing_game_id` — a NaN state row
  is repaired once its boxscore exists; a matched row is preserved; the repair
  is idempotent.
- `test_extend_nba_crosswalk_repairs_preregistered_event_after_boxscores_land`
  — the full Nov 28 timeline: early run writes the miss, scoring run repairs
  it.

Both tests **fail on the pre-fix code and pass with the fix** (verified by
stash/re-run). Full related suites green: `test_rebounds_shadow.py`,
`test_modeling_build1_sweep.py`, `test_modeling_build1.py`,
`test_modeling_build1_improvements.py` — 25 passed.

Known sibling: `extend_nhl_crosswalk` in the same file carries the identical
"known event_id" pattern. It is not used by this shadow (NBA only) and no NHL
shadow state exists, so it was left untouched per the surgical scope; flagging
it here for any future NHL shadow.

## The rescore (repair files; original bank untouched)

Method: the production runner itself, unmodified rules, in an isolated shadow
dir seeded with a copy of the polluted live state, so the fixed rematch path
ran against the real defect:

```
cd ~/workspace/mlb-betting-modeling && nice -n 10 ~/.build1-venv/bin/python \
  -m modeling.build1.rebounds_shadow --date 2026-11-28 \
  --shadow-dir ~/workspace/beezy/rebounds-shadow/repairs/2026-11-28/shadow
```

Results for 2026-11-28, repaired panel: **61 eval rows, 1 fire, 0 vetoed.**

- The fire: **Goga Bitadze (ORL@WAS) UNDER 6.5 @ +106 (Underdog)**,
  edge +2.01pp, model EV-at-open +0.77%. Bitadze actually grabbed 11 rebounds,
  so the under lost. Sportsbook grade status: `ungraded_depth` (the frozen
  grading rules leave it ungraded on the sportsbook side). Kalshi-mapped and
  graded: KXNBAREB-26NOV28ORLWAS-ORLGBITADZE35-6, net EV −15.24%, prob CLV
  −4.81pp, net ROI −100%. One fire changes no gate conclusion; it changes the
  day from "no data" to "data", which is the point.

Files:

- Marked repair fires (runner output + `repair_rescored` / `repair_reason` /
  `repair_run_utc` columns):
  `~/workspace/beezy/rebounds-shadow/repairs/2026-11-28/fires_2026-11-28_repair_rescored.csv`
- Full repair run outputs (fires, panel parquet, repair daily log, repair
  cumulative grade): `~/workspace/beezy/rebounds-shadow/repairs/2026-11-28/shadow/`
- Polluted state as found (for provenance):
  `~/workspace/beezy/rebounds-shadow/repairs/2026-11-28/state_before/`

The original banked record is byte-identical after this repair (md5-verified:
`shadow_daily_log.csv/.md`, `cumulative_grade.json`, `fires_all.csv`,
`fires/fires_2026-11-28.csv` all unchanged). It still reads 0 eval rows /
0 fires. That is deliberate: the bank is the as-run record; the repair lives
beside it and the Dec 13 read reconciles the two using this memo as the map.

**Live state repair:** the repaired `game_matches_nba.csv` was copied back
into `~/workspace/beezy/rebounds-shadow/_state/`. The before/after diff is
exactly the five Nov 28 rows (NaN → game_ids 401910046–401910050); the player
crosswalk state needed no repair (content identical before/after — Nov 28
players had already resolved through the global fallback).

## Instruction for the Dec 13 decision read (follow exactly)

1. For 2026-11-28, **replace the banked day line with the repair-rescored
   line** in all cumulative gate math: 61 eval rows, 1 fire (Bitadze UNDER
   6.5, Kalshi-mapped graded at net EV −15.24% / prob CLV −4.81pp / net ROI
   −100%; sportsbook side `ungraded_depth`). The banked 0/0 line stays in the
   files for provenance and must be footnoted as the crosswalk defect, never
   counted as a no-edge day.
2. Daily runs from Nov 29 onward bank normally and need no adjustment: their
   cumulative files will not include the repair fire (it lives only in the
   repair dir), so add it from the marked repair CSV when computing the
   day-14 totals — do not re-run or overwrite any banked day to fold it in.
3. Side split (per the Nov 29 spec amendment): the repair fire is an UNDER;
   count it on the under side of the split read.

## Tomorrow's cron runs the fixed code — verified path

Cron `rebounds-shadow-daily` (07:00 CT, `~/workspace/cron.d/daily/`) runs:

```
cd /home/hatch/workspace/mlb-betting-modeling && nice -n 10 \
  /home/hatch/.build1-venv/bin/python -m modeling.build1.rebounds_shadow --date <previous-day>
```

That entry point calls `run_shadow_day` → `score_shadow_day` →
`extend_nba_crosswalk` imported from `modeling.build1.sweep_crosswalks` — the
exact function changed here, imported from the repo working tree the cron
`cd`s into. No separate installed copy exists on that path. Tomorrow's Nov 29
scoring therefore runs the fixed rematch logic, and the live state it loads
already carries the repaired Nov 28 matches.
