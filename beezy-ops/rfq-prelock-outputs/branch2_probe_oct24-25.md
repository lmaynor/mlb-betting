# Branch 2 before/after probe — banked sample Oct 24–25, 2026

Sample: 13,619 combos created 2026-10-24/25 with 2–4 legs (combos_full.jsonl), CLI store
construction (cycle frames + raw props + NBA/NHL game lines [+ BestBook NFL store on Branch 2]),
max_age 120 min, `audit_legs` tallies. Baseline = base code (33d3750); Branch 2 =
feat/rfq-nfl-pricing-unlocks (5fb8554).

## Store-level
| | baseline | Branch 2 |
|---|---|---|
| raw nfl snapshots | 1 | 40 |
| store snapshots (total) | 71 | 111 |
| banked tickers | 5,036 | 6,858 |

## NFL game-line series (all)
- baseline: MISS_no_game_line 1,469; MISS_sport_not_covered 23
- Branch 2: identical (BestBook snapshot is Nov-dated; Oct combos precede its stamp — the
  unlock is live-forward and unit-verified, no banked NFL game-line history exists)

## All PROT series
- baseline: HIT_exact 718, HIT_curve 1,409, MISS_no_stat 4,260, MISS_no_rung 157,
  MISS_no_game 199, MISS_unknown_series 300, MISS_no_player 71, MISS_ambiguous_player 2,
  NO_SNAPSHOT 362, STARTED 1
- Branch 2: identical totals. Base NFL props: KXNFLRECYDS no_stat 518 → 516, HIT_curve
  108 → 110 (the only movement).

## Spot-check (raw store alone) on sampled KXNFLRECYDSPROT composite misses
- KXNFLRECYDSPROT-26OCT25GBDET-DETJGIBBS0-15 → no_rung (strike 14.5, below quoted ladder range)
- KXNFLRECYDSPROT-26OCT25LARLV-LARKWILLIAMS23-15 → no_rung (14.5)
- KXNFLRECYDSPROT-26OCT25PITNO-PITJWARREN30-15 → no_rung (14.5)
- KXNFLRECYDSPROT-26OCT25MIANYJ-NYJGWILSON5-50 → team_mismatch (fail-closed by design)
- KXNFLRECYDSPROT-26OCT25KCSEA-SEAJSMITHNJIGBA11-50 → no_game (game not in the in-force sweep)

## TDPROT source check
- EVSweep cycle frames for 2026-10-24: 6,062 rows; stats present: pass_tds, pass_yds,
  rec_yds, receptions, rush_yds. anytime_td rows: 0.
- NFL raw payloads (400 cached files scanned): 12 market keys, all player props; no
  anytime-TD market.
- GCS `updated` stamps for EVSweep/nfl_props/raw/2026-10-24/: all 142 files within
  2026-11-12 22:31:23–22:31:29 UTC (the bulk re-upload behind the T-3 collapse).
