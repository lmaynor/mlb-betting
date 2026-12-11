# BettingPros library v1 — build report (Nov 27, 2026)

## What this is, in plain language

Library v1 is a cleaned, manifest-driven view over the BettingPros data in
the bucket. Nothing in the bucket was deleted or changed. Instead,
`manifest.json` classifies every one of the 348 series (152 CORE, 31 FIX,
165 EXCLUDED), and `reader.py` is the only door in: it refuses EXCLUDED
series outright and applies the profile's repairs as it reads. Every number
below comes from a full census of the bucket — all 175,135 daily parquet
files were listed and their row counts read from the parquet footers, with
zero read errors — not from samples. The census totals 38,698,894 rows
(the backfill ledger's 20.88M written rows plus the pre-banked core history
the daily crawl had already stored).

## What was excluded, and why (165 series)

Exclusion is by manifest only; the reader raises `ExcludedSeriesError`
before touching the bucket. No source data was deleted or modified.

| Group | Series | Files | Evidence |
|---|---|---|---|
| Always-empty markets | 4 | 3,065 | `nfl/games/first-team-penalty`, `nfl/games/shutout`, `nfl/games/special-teams-touchdown` (985 files each) and `ncaaf/props/longest-field-goal` (110 files) hold zero rows across their entire history in the census — five seasons of pure markers. |
| Coin-toss markets | 2 | 1,970 | `nfl/games/coin-toss-outcome` (86 rows total) and `nfl/games/coin-toss-winner` (389 rows) across 985 dates each. Near-empty novelty; nothing gradeable. |
| Draft-special placeholders | 49 | 392 | 11 NBA + 38 NFL folders (e.g. `nba/props/eighth-overall-pick`) holding 8 forward marker files each, Nov 19–26, 2026, and no history. The backfill excluded them by design; they are placeholders, not data. |
| Futures prefixes | 96 | ~250 | All `bettingpros_{sport}_futures` folders across 8 sports. No historical prices exist — contents are weekly snapshots from Nov 2026 forward only. Treating them as history would fabricate a price record. |
| MLB folders | 30 | 368 | 14 `bettingpros_mlb_games` + 16 `bettingpros_mlb_futures` folders. Outside the profile's scope: MLB was excluded from the backfill by design (0 units); the profile's library is the other seven sports. |

A safety net also ran: any further series with zero rows across its whole
span would have been excluded on the same criterion as the always-empty
four. The census found none — the memo's junk list was complete.

## What was repaired (31 FIX series)

Repairs happen at read time in `reader.py`; the source files are untouched.

- **NHL puck line unified** (`nhl/games/puck-line`, FIX). One market
  (market_id 195) lived in two folders: `spread/` through 2026-11-18,
  `puck-line/` from 2026-11-19. The manifest lists both as sources of the
  single series; the reader unions them at the seam and relabels the
  `market` column to "puck-line".
- **Feed-glitch odds filter** (all series). Rows with odds below -100,000
  are dropped at read time. Genuine extremes (e.g. -50,000) are kept.
- **NHL blocked shots restriction** (`nhl/props/blocked-shots`, FIX). The
  reader returns no pre-2026 rows. One honest nuance the census adds to
  the profile: the memo's samples (2022 files) were all markers, and 2022
  is indeed empty, but pre-2026 content does exist further on — 16,644
  rows in 2023, 72,868 in 2024, 113,373 in 2025. The restriction follows
  the profile's rule (treat pre-2026 as no-panel; grade from the 2026
  season forward) and withholds those 202,885 rows anyway. If a future
  revision trusts the 2024–25 panel, the change is one manifest field.
- **Flagged, no read-time transform** (the remaining 28 FIX series):
  `nhl/props/saves` (early panel thin — 3 books in Nov 2022 vs 16 by 2026;
  era-aware depth gates required), six NFL leader props
  (`most-passing-yards`, `most-passing-touchdowns`, `most-rushing-yards`,
  `most-receiving-yards`, `touchdowns`, `weekly-fantasy-points`) plus
  `nfl/games/team-last-touchdown` (rows on only 8–56% of game dates;
  per-date availability check required), and all 21 remaining NCAAF props
  (retention is the 2026 season only — usable, but not deep history).
- **Standing usage rules** (in the manifest and the reader's docstring):
  never join on the `team` column — it is the player's current team, not
  his game-date team; player identity is keyed on `player_id`. Depth
  gates must count independent books by era (PartyCasino = BetMGM skin,
  SugarHouse = BetRivers skin) and separate `book_kind`. Ignore `line`
  for moneyline. Zero-row marker files inside CORE/FIX series stay: they
  are the absence record, not junk.

## Verification (all loads through reader.py, Nov 27, 2026)

1. **NBA core props — `nba/props/points`.** October 2021 window
   (2021-10-01 → 10-31): 10,952 rows, 6 books, 237 players (the thin
   early panel the profile describes). November 2026 window
   (2026-11-01 → 11-26): 97,284 rows, 20 books, 330 players. The series
   loads cleanly at both ends of its five-year span.
2. **NHL puck line across the Nov 18/19 seam** — load
   `nhl/games/puck-line` for 2026-11-01 → 2026-11-26: 6,422 rows total,
   of which 4,568 are dated ≤ 2026-11-18 (the `spread/` side) and 1,854
   are dated ≥ 2026-11-19 (the `puck-line/` side). Every row carries
   market "puck-line" and market_id 195, and 6,422 exactly equals the
   raw row count of both folders summed directly from the bucket — the
   union loses nothing and double-counts nothing.
3. **NHL blocked shots restriction** — a full-span load of
   `nhl/props/blocked-shots` returns 77,582 rows, min date 2026-01-01,
   max date 2026-11-25, and exactly 0 pre-2026 rows, against 202,885
   pre-2026 rows present in the raw source. The restriction bites and
   the 2026 panel is intact.
4. **EXCLUDED series raise.** `load()` on `nfl/games/first-team-penalty`,
   `nfl/games/shutout`, `nfl/games/special-teams-touchdown`,
   `ncaaf/props/longest-field-goal`, `nfl/games/coin-toss-winner`, a
   draft special (`nba/props/eighth-overall-pick`), and a futures series
   (`mlb/futures/make-playoffs`) each raised `ExcludedSeriesError`.
5. **Glitch filter spot check** — NCAAB moneyline, 2026-11-03 (the file
   the profile named): raw file has 672 rows including 13 with odds
   below -100,000 (min -10,000,000). Through the reader: 659 rows, zero
   below the floor, min odds -100,000. Exactly the 13 glitch rows are
   removed, nothing else.

## Files

- `manifest.json` — every series with status, span, file and row counts,
  sources, and the reason for any non-CORE status, plus the global
  repairs and usage rules.
- `reader.py` — `list_series()` / `load(series, start, end)`; see its
  docstring for the player-identity rule and the repair list.
- `BUILD_REPORT.md` — this file.
