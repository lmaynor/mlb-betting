# Extraction Report — BettingPros library price frames (Dec 2, 2026)

Lane: EXTRACTION (owner directive, Dec 2, 12:42 CT: "if we have it already
lets use it"). Extraction + join + coverage ONLY — no grading, no verdicts,
no kill-ledger rows. Code: `backtest-frame/extract_bp.py` (reader:
`bettingpros-library-v1/reader.py`, bucket
`concrete-crow-445205-m4-mlb-data`). Coverage JSONs:
`extraction_coverage_*.json` in this directory. Run logs: `extract_run.log`,
`extract_run2.log`.

## Deliverable 1 — CBB closing frame: ADOPTED from BNK-17 (not rebuilt)

Mid-lane, the parent directed adoption of the CBB backfill lane's (BNK-17)
extraction of the same library bank. It is the frame of record:

- **File:** `~/workspace/beezy/cbb-odds-backfill/cbb_closing_lines_pilot.parquet`
  — 135,974 game-book rows, **11,165 distinct games**, per-book
  spread/total/moneyline closes with both sides' odds, keyed directly by
  the graded frame's `game_id` (plus a BettingPros `Consensus` book row
  per game). Full detail: `~/workspace/beezy/cbb-odds-backfill/REPORT.md`.
- **Closing convention: PROVEN by BNK-17, three ways** — the library
  DraftKings close for Clemson @ Florida State (2025-02-15) is byte-identical
  to a fresh live API pull of the same game (and the pull's opener field is
  exactly the library's `is_open=True` row); the extracted Consensus rows
  match an independent API pull on 58/58 comparable games, all three
  markets, max diff 0.0; consensus closes also agree with Action Network
  web and j-ed35 within closing-line tolerance. This satisfies the
  cross-check requirement (≥25 games against an external sample) — it was
  done by BNK-17 against live external sources, so this lane cites it
  rather than duplicating it.
- **Join to the graded frame** (`gl-wave3/outputs/cbb_graded.parquet`):
  a direct key join on `game_id`; no name matching is needed downstream
  because BNK-17 already resolved the library's team abbreviations to
  ESPN ids (their alias table is in their `extraction_stats.json`).

### Count reconciliation (BNK-17 vs the graded frame)

| Count | Value | Source |
|---|---|---|
| Graded frame, all games | 14,163 | `cbb_graded.parquet` |
| — season 2025 (2024-25 fold) | 6,285 | graded frame |
| — season 2026 (2025-26 fold) | 6,298 | graded frame |
| — season 2027 (Nov 2026 games) | 1,580 | graded frame |
| BNK-17 extraction scope (the two folds) | 12,583 | 6,285 + 6,298 |
| BNK-17 parquet, distinct games with closes | 11,165 | parquet |
| — of which fold games | **11,160** | 5,548 + 5,612 (BNK-17 stats) |
| — of which non-graded master games | 5 | 5,553 matched − 5,548 graded, 2025 |
| Fold coverage 2024-25 | 5,548 / 6,285 = 88.3% | |
| Fold coverage 2025-26 | 5,612 / 6,298 = 89.1% | |
| Fold games without closes | 1,423 | 737 + 686 |

The 11,165 vs 11,160 difference is exactly the 5 non-graded master games
above — the two lanes' counts agree. The 1,580 season-2027 games were
outside BNK-17's fold scope; the library runs through 2026-11-26, so a
follow-up extraction could cover most of them if a future frame needs
them. Consensus for grading: POWER-devig the per-book rows with
`frame.py` (`power_devig` / `consensus_from_panel`, K ≥ 3 enforced there),
or take BNK-17's Consensus book row as the quick path.

**My own partial CBB work:** my parallel extraction run was stopped ~20
minutes in, during the GCS load phase, when the scope update arrived. It
wrote no output files (no competing `cbb_prices.parquet` exists); the CBB
code path remains in `extract_bp.py` as scratch only.

## Closing convention — props series (this lane's verification)

The games-series convention is BNK-17's, proven above. For the props
series I verified the same flag semantics on the full steals load
(954,127 rows): exactly one row per (event, player, line, book, side,
is_open); `is_main=True` on 100% of `is_open=False` rows; `is_open=True`
rows are opening snapshots (median stamp 992 min ≈ 16.5 h before tip).
One honest difference from the games series: props close stamps are the
quote's own last-update time, not a capture at tip — median −19.6 min vs
scheduled tip, 58.0% within ±30 min, 42.0% stamped >30 min before tip
(the price simply never moved late), and ~0% stamped >30 min after tip.
So `is_open=False` is the final pre-tip quote per book — the closing
price — but its timestamp must not be read as a capture time.

## Deliverable 2 — NBA prop archives, joined to duck02

Extraction span **2022-10-01 → 2026-06-30** (the duck02 outcome span;
the library archives start 2021-10-01 — the 2021-22 rows exist but have
no duck02 outcomes; widening the span is a one-line change if a future
outcome bank covers that season). Closing rows only (`is_open=False`).
Consensus: per (event, player, line rung) — **all rungs priced**, per
Luc's Dec 2 rule — POWER-devig each independent book's two-way pair,
mean across books; skins collapsed (PartyCasino→BetMGM, SugarHouse→
BetRivers, parent preferred); `book_kind='consensus'` pseudo-book
excluded from consensus but kept in the per-book files; K ≥ 3 flagged
(`k3`), never enforced here. Invalid odds pairs (odds of 0 or strictly
between −100 and +100 — feed artifacts that crash the devig) are dropped
from consensus. Join to duck02 `player_game_repaired.parquet` (112,345
player-games, all with dates via `live-sniper-signals/nba/data/games.parquet`)
on (ET date, normalized surname), disambiguated by the player's team
being one of the event's two teams; ambiguous keys dropped and counted.
The library's `team` column was never used (current team, per the
library's own rule).

| Family | Library rows (span / full archive) | Close rows | Player-games priced | Rungs priced | Joined to duck02 | Ambiguous | Unmatched | K≥3 rungs |
|---|---|---|---|---|---|---|---|---|
| Steals | 954,127 / 1,124,594 | 799,644 | 77,192 | 81,442 | 64,272 (83.3%) | 2,533 | 10,429 | 48,915 |
| Blocks | 922,521 / 1,061,768 | 769,572 | 76,441 | 78,110 | 63,607 (83.2%) | 2,506 | 10,343 | 44,397 |
| Double-double | 557,218 / 626,147 | 453,694 | 47,867 | 51,555 | 43,990 (91.9%) | 1,736 | 7,760 | 16,025 |
| First-basket | 419,000 / 519,115 | 30,295 self rows | 5,280 | 5,280 | 4,316 identity only (81.7%) | 169 | 795 | 4,188 |

Outputs per family in `backtest-frame/`: `nba_prices_<family>.parquet`
(per-rung consensus + `duck_person_id` + realized stat / `dd_hit`) and
`nba_prices_<family>_books.parquet` (per-book closing odds pairs).

Family notes:

- **Steals / blocks** are standard over/under rung ladders. Consensus
  sanity (not grading): mean cons p_over 0.500 (steals), 0.351 (blocks).
- **Double-double** is a yes/no market (line is a 0.5/1.0/2.0 artifact,
  kept as the rung key). Consensus is the POWER-devigged p_yes
  (`target_side='yes'`). Only books quoting BOTH yes and no enter the
  devig, which is why K≥3 coverage is thinner (31% of rungs). Sanity:
  mean cons p_yes 0.192 vs realized double-double rate 0.200 on joined
  rows.
- **First-basket is not a full board.** The series replicates the entire
  candidate list under each scraped player's page (`side` = candidate
  name); only self rows (`side` == the player) carry that player's own
  price, and the files carry roughly one featured player per game. The
  extraction keeps self rows only: 5,280 player-games over four seasons.
  Prices are single-sided, so no devig exists — `cons_p_over` is the
  mean raw implied prob across books (`target_side='implied_raw'`,
  mean 0.117) and carries the books' overround. **No outcome join is
  possible**: first-basket scorer is not a duck02 column (prep lane
  finding stands); `realized` is empty by construction, only the
  identity join (person_id) was attached.

Unmatched player-games (~8–17% by family) are the expected residue:
preseason and other games outside duck02's bank, surname collisions the
team filter cannot resolve, and name-form gaps. They are counted above,
never silently dropped.

## NHL blocked shots — real coverage

The manifest advertises 280,467 rows (2022-10-01 → 2026-11-26), but the
reader serves **77,582 rows, all 2026**: 2026-01-01 → 2026-11-25
(Jan 19,748; Feb 4,904; Mar 16,894; Apr 12,890; May 4,261; Jun 1,020;
Oct 7,721; Nov 10,144) — the pre-2026 files are zero-row markers, per
the manifest's read restriction. From those: 66,676 closing rows,
**5,452 player-games priced, 5,612 rungs, 4,369 rungs at K≥3 (78%)**.
Outputs: `nhl_prices_blocked_shots.parquet` +
`nhl_prices_blocked_shots_books.parquet`. No outcome join was attempted:
no assembled NHL blocked-shots outcome frame exists in the audited
banks (prep lane finding stands). Pre-2026 price grading for this
family is impossible from this bank, stated plainly.

## What the grading lanes get

- CBB: BNK-17's parquet (frame of record) — join on `game_id`, devig
  per-book rows via `frame.py` or use the Consensus row.
- NBA steals/blocks/double-double: per-rung consensus closes already
  joined to duck02 outcomes in the files above.
- NBA first-basket: prices only (thin featured-player slice, raw
  implied) — ungradeable until an outcome source is banked.
- NHL blocked shots: 2026-only prices, no outcome frame — same status.

Nothing was graded, served, or promoted in this lane.
