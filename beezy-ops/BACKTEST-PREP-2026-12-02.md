# Backtest Prep — coverage audit + common frame (Dec 2, 2026)

Lane: BACKTEST PREP (frame assembly + coverage audit ONLY — no grading, no
verdicts, no kill-ledger rows were produced in this lane, per the program's
no-piecemeal rule). Program: `BACKTEST-PROGRAM-2026-12-02.md`. Frame code:
`backtest-frame/` (tests 8/8 passing, incl. an end-to-end plumbing run on
real rebounds rows).

## Verdict on Luc's claim ("we should have all the data we need to back test")

**Mostly true, and better than the standing record said — with four named
exceptions.** Every family whose model is already built (waves 1–3) has a
complete paired bank: model rows, outcomes, and a devigged-consensus price
side on the same rows. Two families the record called ungradeable on price
(CBB game lines; NBA steals/blocks/double-doubles) turn out to have full
historical price archives in the BettingPros library v1 banked in our own
GCS bucket — the wave-3 CBB lane's "no closing archive exists" verdict
missed it, and this audit verified the archive live (see below). The real
gaps are: (1) the CLV column is empty, not thin — zero live closing
snapshots banked as of this audit; (2) NBA turnovers have no historical
price source anywhere; (3) tip-off props have a price series (first basket)
but no outcome bank; (4) NHL blocked shots prices exist only for 2026.
Wave-4 families (periods, steals, blocks, turnovers, double-doubles,
tip-off, NHL points, NHL blocked shots) have no model rows yet by
definition — their data sides are audited below so the grading lanes can
fire the moment wave 4 is parent-verified.

## Per-family coverage statement

Counts are from the banked sources themselves, counted in this audit.
"Paired" = a model-vs-market grade on identical rows is possible.

### NBA

| Family | Model + outcome rows | Price rows | Paired grade? |
|---|---|---|---|
| Points (MOD-03e) | 47,383 graded rows w/ panel probs (`mod03e/outputs/graded_pts.parquet`); holdout folds 33,690 | BettingPros panel: cons 81,903 / priced 77,701 rows, 2021-10-19 → 2026-06-13, best + median odds in `res07-work/out/nba/` | YES |
| Combos / PRA (MOD-03e) | 43,896 graded rows; holdout 32,698 | Panel cons 64,275 / priced 60,828, same span | YES |
| Rebounds (MOD-REB-v2) | 30,552 graded rows (2024-25 fold 15,035 + 2025-26 priced fold 15,517), 2024-10-22 → 2026-06-10; frame loader yields 29,743 gradeable (809 dropped: no consensus) with softest/median prices bridged on 79.8% | Panel cons 86,566 / priced 82,200; PLUS forward desk bank: verification audit 4,951 rows + shadow decisions 27,530 (Nov 30 – Dec 1, 2026), desk Kalshi books tape 237,702 rows (Nov 30 – Dec 2) | YES |
| Assists (MOD-AST-v2) | 30,843 holdout graded rows w/ consensus (`mod-ast-3pm-v2/outputs/holdout_graded.parquet`) | Panel cons 80,317 / priced 76,268, 2021-10-19 → 2026-06-13 | YES |
| Threes (MOD-3PM-v2) | 29,123 holdout graded rows w/ consensus | Panel cons 70,224 / priced 66,646, same span | YES |
| Periods (MOD-PER-v1, wave 4) | No model rows yet. Outcomes: duck02 is full-game only — no quarter splits in the outcome bank | BP library: q1–q4 spread + over-under, 1H/2H markets, all CORE, 2021-10-01 → 2026-11-26 (q1 spread 126,394 rows; q1 OU 125,116; 1H spread 135,414; 1H OU 137,458; …). BestBook tape also carries period markets but only Dec 2, 2026 events | NOT YET — price side banked (library); outcome side (quarter linescores) not in the audited banks; model pending wave 4 |
| Steals (MOD-STL-v1, wave 4) | No model rows yet. Outcomes: duck02 `stl`, 112,345 player-games, 2022-23 → 2025-26 | BP library `nba/props/steals`: **1,124,594 rows, CORE, 2021-10-01 → 2026-11-26** (verified readable in this audit). The RES-07 panel extract never pulled it; BestBook tape adds 11,619 rows (Dec 2026 only); Kalshi lists no steals series | YES once wave-4 rows land — price side EXISTS (library), contrary to the pre-audit assumption |
| Blocks (MOD-BLK-v1, wave 4) | No model rows yet. Outcomes: duck02 `blk`, same 112,345 player-games | BP library `nba/props/blocks`: **1,061,768 rows, CORE, 2021-10-01 → 2026-11-26**. BestBook 4,512 rows (Dec 2026); no Kalshi series | YES once wave-4 rows land |
| Turnovers (MOD-TOV-v1, wave 4) | No model rows yet. Outcomes: duck02 `tov`, same bank | **No historical price source exists**: not in the BP library manifest at all, no Kalshi series, BestBook tape carries ~114 lines total (Dec 2026) | NO — price side missing. Accuracy-vs-baseline only; price-facing grade ungradeable, stated |
| Double-doubles (MOD-DDTD-v1, wave 4) | No model rows yet. Outcomes derivable from duck02 (pts/reb/ast ≥ 10 in 2+ categories), same bank | BP library `nba/props/double-double`: **626,147 rows, CORE, 2021-10-01 → 2026-11-26**. BestBook 4,690 rows (Dec 2026); no Kalshi series | YES once wave-4 rows land |
| Tip-off props (MOD-TPS-v1, wave 4) | No model rows yet. Outcomes: NOT in duck02 or any audited bank (first-basket scorer is not a box-score column here) | BP library `nba/props/first-basket`: 519,115 rows, CORE, 2021-10-01 → 2026-11-26 (the banked tip-off-adjacent price series). BestBook/Kalshi: zero tip-off markets | NO — outcome side missing. Price side exists (library, first-basket); ungradeable until an outcome source is banked |

### NHL

| Family | Model + outcome rows | Price rows | Paired grade? |
|---|---|---|---|
| Saves (MOD-NHL-SV-v1.1) | RES-07 replay bank `grades_wf.parquet`: 4,442 rows w/ model probs + consensus + outcomes, 2025-01-01 → 2026-10-14; split grades 2,920; live bank 349 rows (Nov 2–25, 2026) w/ market probs | Same rows carry cons_fair + best over/under; median panel 7,520 rows (2022-10-12 → 2026-10-14); BP library saves series 200,114 rows (FIX) as supplement | YES (Dec 6 RUL-20261202-C bars read is precomputed by the saves lane) |
| Goals (wiring) | RES-07 bank `props_goals_xg_exp.parquet`: 52,783 rows w/ consensus + outcomes, 2025-03-14 → 2026-10-14; wave-3 shadow wiring forward rows: 5,694 across 11 slate files (Nov 2 – Dec 1, 2026) + daily cron from Dec 2 | Same bank rows carry cons_fair + best prices; median panel 54,945 rows | YES on the historical bank; the wiring's own Track A read stays forward (Dec 15) |
| Shots on goal (MOD-NHL-SOG-v2) | 15,515 outside graded rows w/ model + consensus + outcomes, 2025-10-15 → 2026-04-16 (`nhl-wave3/outputs/sog_outside_graded.parquet`) | Same rows carry best odds + books and median decimals; median panel 74,222 rows | YES, incl. price-facing ROI columns |
| Game lines (MOD-NHL-GL-v1) | 1,394 graded games w/ model + market probs (`gl-wave3/outputs/nhl_graded.parquet`) | HF closing file: 1,394 games, 2025-10-07 → 2026-06-14; close ML prob, spread, total all 1,394/1,394 non-null, with final scores | YES — closing-line accuracy. No intraday price path banked, so ROI is at-close only, stated. (Family is killed for Month 1; the backtest grades it anyway per program scope) |
| Skater points (MOD-NHL-PTS-v1, wave 4) | RES-07 bank `props_points_xg_exp.parquet`: 44,662 rows w/ consensus + outcomes (trained predecessor's bank), 2024-10-04 → 2026-10-14; the Dec-2 model's own rows land with wave 4 | Same rows carry cons_fair + best prices; median panel 67,469 rows; BP library points 1,494,534 rows | YES once wave-4 rows land — price + outcome bank complete |
| Blocked shots (MOD-NHL-BLK-v1, wave 4) | No model rows yet; no assembled outcome frame in the audited banks | BP library `nhl/props/blocked-shots`: 280,467 rows on paper (FIX, 2022-10-01 → 2026-11-26) BUT the reader serves **no pre-2026 rows** (pre-2026 files are zero-row markers) → effective coverage = 2026 season only. BestBook NHL tape: 0 blocked-shot rows | PARTIAL — price side exists for 2026 only; pre-2026 ungradeable on price, stated |

### CBB

| Family | Model + outcome rows | Price rows | Paired grade? |
|---|---|---|---|
| Game lines (MOD-CBB-GL-v1) | 14,163 graded games w/ model probs + final scores, 2024-11-04 → 2026-11-28 (`gl-wave3/outputs/cbb_graded.parquet`); probability-graded subset 11,230. The graded frame carries **zero price columns** | **The archive the wave-3 lane reported missing EXISTS**: BP library `ncaab/games/` moneyline 633,685 + spread 630,536 + total 597,914 + team-total 733,308 rows, CORE, 2021-11-01 → 2026-11-26, per-book odds with is_open/is_main flags and updated stamps. Verified live in this audit (3,806 moneyline rows loaded for Nov 10–12, 2025 alone). BestBook tape CBB rows (spread 63,520 / total 58,162 / team-total 40,935) are Dec 2, 2026 events only — after the outcome layer ends Nov 28 — and do NOT substitute | YES after a library extraction joins closes to the graded games — the gap is an extraction step, not a missing archive. One caution for the grading lane: confirm the library's closing-snapshot convention (is_open=False side) on the joined sample before treating rows as closes, the same convention the RES-07 panel used |

## Cross-cutting findings (all confirmed with counts, not assumptions)

1. **CLV column is EMPTY, not thin.** The desk's closing snapshots were
   expected to bank at
   `live-sniper-signals/nba/props_taker_desk/closing_snapshots.jsonl`
   (desk.py `CLOSING_PATH`). **That file does not exist** and
   `state/closing_tracker.json` reads `{"games": {}}` — zero live closing
   snapshots banked as of Dec 2, ~18:35 CT. The only closing evidence is
   the build's offline replay artifact
   (`closing_snapshot_replay_output.json`: 36 candidates across the Nov 30
   + Dec 1 slates), which is a replay reconstruction, not a banked file a
   backtest can join. First live emissions are expected when tonight's
   tracked games tip. Every family's CLV block therefore grades on forward
   data only; the frame's `clv_block` is built and unit-tested for when
   rows exist. This sharpens the expected finding ("exists only from
   Dec 2") — the mechanism is live but has not yet emitted.
2. **OPS-29 game-line price coverage gap — confirmed, and it is a bank
   gap, not a quote gap.** The Dec 1 pregrade run never landed a bank (no
   coverage.json, no graded bank; probe passes only). The Dec 2 re-run was
   in flight at audit time: `pregrade/catalog_2026-12-02.json` holds 3,062
   tickers (KXNBAGAME 22, KXNBASPREAD 363, KXNBATOTAL 319, KXNBAREB 532,
   KXNBAPTS 472, KXNBAAST 427, KXNBA3PT 554, KXNBAPRA 373) and
   `probe_bank.jsonl` held 248 rows. Raw Kalshi game quotes DO exist
   (nba_kalshi_books.jsonl 107,442 rows from Nov 29; market meta: SPREAD
   7,571 / TOTAL 6,681 / GAME 742), as do BestBook spread/total rows for
   Dec 2 events. What is missing is the pregrade bank of decision-time
   fairs — and no Dec-2-queue NBA game-line model exists to grade against
   them (NBA game lines are not in the program's NBA family list).
3. **BestBook tapes are forward-only.** The live-odds tape holds
   1,054,832 rows but its events are Dec 2–10, 2026 only (110 events,
   NBA/CBB/NFL/NHL); the desk tape holds 235,244 rows over Dec 2–5, 2026
   events, with rotated segments reaching back to Nov 30, 2026. There is
   no BestBook price history before Nov 30, 2026. Historical prices come
   from the BettingPros sources (RES-07 panel extract + the library),
   the HF NHL file, and the RES-07 NHL median panels — full stop.
4. **Kalshi prop tape covers five series only** (meta counts: KXNBAPTS
   8,046; KXNBAREB 8,745; KXNBAAST 6,683; KXNBA3PT 9,121; KXNBAPRA 6,147).
   No steals, blocks, turnovers, double-double, or tip-off series exists
   on the Kalshi tape to price against — those families' price side is
   the BP library or nothing.
5. **The RES-07 panel extract is a 5-stat subset of the library.** The
   library (348 series, manifest-driven, GCS bucket
   `concrete-crow-445205-m4-mlb-data`) is the deeper bank: it carries the
   steals/blocks/double-double/first-basket NBA series, all NBA period
   game markets, full NCAAB game lines, and NHL blocked shots (2026-only
   in practice). `backtest-frame/loaders.py: bp_library()` wraps its
   reader for the grading lanes. Standing cautions from the library
   itself: never join on its `team` column (current team, not game-date
   team); player identity keys on `player_id`; drop odds < −100,000 at
   read time (feed glitches).

## The common frame (built + tested)

`~/workspace/beezy/backtest-frame/`:

- `frame.py` — the shared machinery, implementing the program's frame
  rules: walk-forward strictly out-of-time with the **<s rule enforced**
  (`assert_walk_forward` refuses any row whose `fit_max_season` is not
  strictly before its scored season; a missing fit window is itself a
  violation); **POWER-devigged consensus** pairing (`power_devig`,
  `consensus_from_panel`, K ≥ 3 books enforced); **game-clustered
  bootstrap SEs, B = 2,000** (`cluster_boot_mean`, `paired_ll`);
  paired log loss + ECE; calibration slope/bias; the **Tier-2 blend-uplift
  test** over w ∈ [0.15, 0.40] in logit space with bootstrap lower bound
  (`blend_uplift`); softest-line + median-book ROI blocks priced at the
  row's own decision-time snapshot (no line shopping); a CLV block vs the
  Kalshi closing touch; **per-strike buckets** (`strike_buckets`) — and
  per Luc's Dec 2 standing rule the row schema is per-rung: **all rungs
  are priced, not just main lines**; the **kill-ledger row schema**
  {slot, baseline_LL, treatment_LL, paired_SE, slope_before, slope_after,
  verdict} (`kill_ledger_row` — it assembles the row; the verdict string
  is supplied by the grading lane against the standing bars).
- `loaders.py` — banked-source loaders: rebounds (full, exercised),
  RES-07 NBA panel, HF NHL closing, desk audit, the BP library wrapper,
  and a filtered-slice BestBook streamer (whole-tape materialization is
  banned by the tape-layer rule).
- `tests/test_frame.py` — 8/8 passing: POWER devig sanity, the K ≥ 3
  panel rule, <s-rule enforcement (pass + two violation modes), paired-LL
  and blend machinery, ROI/CLV blocks, kill-ledger schema shape on
  synthetic rows, strike-bucket accounting, and the rebounds plumbing
  test: the loader assembles 29,743 real gradeable rows across 16 strikes
  and both folds, bridges softest/median prices onto 79.8% of them, and
  the paired machinery + strike buckets run end to end. **Plumbing only:
  the test asserts structure (row counts, finiteness, accounting), never
  quality, and no kill-ledger row was written for any family.**

## What the grading lanes still need (when wave 4 is verified)

1. CBB: extract library closes (moneyline/spread/total) and join to the
   14,163 graded games; verify the closing convention on the join sample.
2. Steals/blocks/double-doubles/periods/NHL points/NHL blocked shots:
   consume wave-4 model rows against the library/panel banks above.
3. Turnovers: accuracy-only grading (no price side exists) — the report
   must say ungradeable-on-price, in the BAND-CLV manner.
4. Tip-off props: bank a first-basket outcome source or grade as
   ungradeable (both sides must exist; today only prices do).
5. CLV: join closing snapshots once the live file has rows (forward
   only; nothing historical can be reconstructed honestly).
6. Periods: source quarter linescores for the outcome side.

Nothing was graded, served, armed, or promoted in this lane.
