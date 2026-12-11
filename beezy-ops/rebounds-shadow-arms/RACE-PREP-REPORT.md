# Rebounds shadow race prep report

Built Dec 2, 2026, for the Dec 7-12 shadow race (RUL-20261202-C Q3,
OPS-34). All three owed pieces are built and proven: the per-slate
MOD-REB-v2 probability row-builder, the book-age value decision, and
the daily score/grade wrapper. One readiness item fails, and it is
blocking: the trunk data the row-builder reads does not cover the
2026-27 season, so today the builder cannot score a single race-day
row. Everything else on the checklist passes. The desk was not
touched; it stays on the incumbent panel with the wall locked at
0.48, and the arms module was not modified (the wall is a floor in
the code, correctly, per the parent ruling in RUNBOOK-NOTES.md).

## 1. The row-builder (reb_row_builder.py)

For a slate date and a set of requested player-games, it emits the
{date, ticker, player, game, strike, p_reb_cal} rows the arms module
consumes. It uses the batch pipeline's own inputs and math:

- Trunk inputs: ENGINE-01 T2 minutes mixture, priors-v2 reb36_mu,
  T1 pace, DUCK-02 player_game archive.
- Sequential states (team shooting EWM states, player OREB-share
  state) recomputed by replaying the archive in date order with
  build_rows.py's exact loops, so each game's states are the
  pre-game states the batch build used.
- Probability: fit_grade.py's node tensor and Negative Binomial
  survival at the strike, then the walk-forward Beta calibration
  layer. Only the calibrated probability is emitted as p_reb_cal;
  the raw probability (about 3x too wide in logit spread, per the
  MOD-REB-v2 build report) appears only in the diagnostics sidecar.
- Calibration chain, fit on strictly earlier seasons as in the
  batch chain: 2024-25 slates use the link fit on 2023-24, 2025-26
  slates the link fit on 2024-25, and 2026-27 slates a new link fit
  on 2025-26 (alpha 0.02007, Platt intercept -0.0476, slope 0.2902).
  Links are cached in reb_chain_fit.json, keyed to rows_all.parquet.
- Identity resolution is forward-safe: game by (date, home team),
  player by surname within (game, team), tie-broken by exact full
  name. No outcomes are read anywhere (the batch bridge's realized-
  rebounds identity check is deliberately not used). Unresolvable,
  quarantined, or input-missing requests emit no row and are counted
  by reason; the arms module accounts for them as NO_REB_ROW.

Proof on the already-graded Dec 1 slate (2025-12-01, the Dec 1 in
the batch pipeline's graded 2025-26 fold; the desk's live Dec 1
slate is 2026-12-01, which the archive does not cover): 122 requests
built from the fold-2 source file, 104 rows emitted, and all 104
graded batch rows matched, 104 of 104, with a maximum calibrated
delta of 5.0e-7, which is exactly the rounding of the 6-decimal
output format. The builder's chain links reproduce the batch fit
record bit-for-bit (alpha and both Platt parameters differ by 0.0
for both links), and the replayed league constants (misses per
possession 0.46561, league OREB share 0.24027) match bridge_meta
exactly. Full detail: proof/proof_dec1_report.json.

The 18 requests not emitted, with causes: 15 are one game, Houston
at Utah, whose fold-2 source rows spell Utah "UTH", an abbreviation
the shared map does not carry; the batch bridge dropped the same 15
rows for the same reason, so builder and batch agree exactly,
including on the gap. Adding the alias is a one-line change, but it
would make the builder emit rows the graded build never produced,
so it is flagged here rather than slipped in; it affects only the
fold-2 source file, not the desk path. The other 3: 2 players with
no archive row in the game, 1 ambiguous surname.

Drafter compatibility (noted, not wired): the emitted rows are the
same per-(date, ticker, strike) calibrated probabilities the tweet
drafter's rebounds rung pricer is starved for; the file is keyed by
(date, ticker) and by (date, game, player, strike), so the drafter
can read it without reshaping. Wiring it is a separate lane.

## 2. The book-age decision: 180 seconds

What book_age_s is: the age, at the moment the desk evaluated the
contract, of the Kalshi book snapshot the desk was holding for that
ticker (desk.py stamps book_age_s = now - snapshot time). The desk
banks book rows on change plus a 120-second heartbeat
(props_taker_books.jsonl), and its own freshness discipline is
BOOK_MAX_AGE_S = 180 in desk_core.py: an evaluation on a snapshot
older than 180s returns PASS_STALE_BOOK before any probability is
computed. The recorded decision rows are therefore bounded by the
desk's own gate by construction.

Measured on every recorded desk row across both live days (27,530
rows, Nov 30 and Dec 1, 2026): minimum age 38.4s, median 107-127s
(the 120s heartbeat plus evaluation lag), maximum exactly 180.0s.
Survival by candidate value: 30s keeps 0 rows (0.0%), 60s keeps
4.9% of the Dec 1 rows, 120s keeps 47.3%, 150s keeps 84.5%, 180s
keeps 100%. (The runbook's earlier note that the 30s default rejects
12,637 of 17,904 rows was measured on an earlier cut; on the current
banked file the 30s default rejects all 17,904, because no recorded
row is younger than 38.4s.)

Decision: the race run passes --max-book-age-s 180, the desk's own
value. Any lower value discards rows the desk legitimately decided
on (at 150s it would still throw away one row in six); any higher
value is dead code, since no recorded row exceeds 180s. At 180 the
arms' freshness re-check is a faithful no-op on desk rows and still
catches any row that ever arrives older than the desk's gate: in
the dry run below, the only price-verdict failures at 180s were
spread (3,233) and depth (2,034), with zero stale failures.

## 3. The daily wrapper (race_day.py)

Single entry point. For a race date it: extracts the day's desk
decision rows; derives one request per ticker (team parsed from the
ticker against the game code) and builds the REB-v2 rows; scores
the three arms (Challenger_B1 w 0.23 wall 0.48, Challenger_B2
w 0.23 wall 0.40, Sensitivity_B3 w 0.35 wall 0.48) at book-age
180s; banks decisions and fires under race_bank/<date>/score/;
then, once closing snapshots and outcomes exist, grades: CLV per
fire and paired shadow log loss from the arms module, plus a
post-pass adding paired Brier versus the incumbent (all priced
rows and fires), REST-verified fire flags, and the [0.40, 0.48)
slice bias. Each day appends to race_bank/race_ledger.json, whose
cumulative block pools the Dec 13 aggregates exactly from per-day
sums (hydration, paired LL and Brier, mean CLV, REST-verified
fires, slice fires/CLV/bias).

REST-verified, defined: a fire counts as REST-verified when its
source desk row carries the Verification Layer outcome VERIFIED
(the desk's synchronous REST recheck), carried through the arm
records. Consequence to know before Dec 13: the desk only runs the
recheck on rows it fires itself, so a shadow fire on a row the desk
did not fire carries no verification, and the Dec 13 counts consume
the flagged intersection. That is the conservative reading of the
ruling's "REST-rechecked touches"; if the parent wants shadow fires
rechecked on their own, that is an addition to decide, not
something this wrapper silently does.

Exact daily run command (from this folder):

  ~/workspace/.minutes-venv/bin/python race_day.py --date 2026-12-07 \
    --outcomes-from-logs ~/workspace/beezy/dataset-hunt/sportsleader/nba_player_game_logs_2027.parquet

Decisions and closing snapshots default to the desk's own banked
files (shadow_decisions.jsonl, closing_snapshots.jsonl); outcomes
can also be supplied as a prepared jsonl with --outcomes. Run it
after the slate's evaluations have banked for scoring, and again
(or with --score-dir at the banked score output) after games
complete for grading; the grade step is skipped cleanly, with the
day banked score-only, if the closing file is absent.

### Dry run A: the full production path on Dec 1, 2026

Command as above with --date 2026-12-01, the smoke decisions file,
the smoke closing file, and the sportsleader logs, banked under
race_bank_dryrun_a/. Result: 161 unique tickers requested from
17,904 decision rows; the builder resolved 0 games (the archive
holds no 2026-12-01 games) and emitted 0 rows; all three arms
accounted for all 17,904 rows as NO_REB_ROW with hydration 0.0%
and zero fires; grading ran and was vacuous; outcomes resolved
for 155 of 161 tickers from the logs; the ledger was written.
The wrapper's mechanics are proven end to end; the zero is the
trunk-coverage failure in the checklist below, measured, not
assumed.

### Dry run B: grade mechanics on the parent's smoke score outputs

race_day.py --date 2026-12-01 --score-dir smoke/out_lenient with
the smoke closing snapshots and log outcomes, banked under
race_bank_dryrun_b/ (flagged mechanics_dry_run, excluded from the
ledger's cumulative block by design). The grade path produced real
numbers on the parent's 861/1,025/1,197 arm fires: B1 861 of 861
fires gradeable, mean CLV -1.24c; B2 959 of 1,025 gradeable (66
without a closing row, matching the parent's smoke count), slice
fires 164 with mean CLV +1.10c; paired log loss and Brier computed
on 17,755 priced rows with outcomes; REST-verified fires counted
(9 for B1 and B2, 11 for B3); slice bias read produced. These
numbers validate the machinery only: the smoke probabilities are
synthetic (witness median plus noise), so none of them is model
evidence.

## 4. Dec 7 readiness checklist

- Arms module present, verified, and unmodified (wall is a floor;
  B1/B2/B3 configs as ruled): PASS
- Row-builder built, consuming only calibrated probabilities: PASS
- Row-builder proven against the batch pipeline on the graded
  Dec 1, 2025 slate (104 of 104 rows, max delta 5.0e-7 from output
  rounding; chain links and league constants bit-exact): PASS
- Calibration chain extended to the 2026-27 race season (fit on
  2025-26, cached, keyed to rows_all): PASS
- Book-age value decided from desk semantics with a measured
  survival curve (180s): PASS
- Daily wrapper built and dry-run end to end in both modes
  (production path and grade mechanics): PASS
- Outcomes source for grading identified and exercised (sportsleader
  2026-27 player logs through Dec 1, 2026; wrapper also accepts a
  prepared outcomes jsonl): PASS
- Desk untouched, still on the incumbent panel, wall locked at
  0.48 on the live side; the 0.40 arm exists only as the B2 shadow
  challenger: PASS
- REST-verified fire accounting implemented, with the definition
  and its intersection caveat stated above: PASS, with note
- Closing snapshots banked for CLV grading: FAIL, not yet verified.
  The desk's closing_snapshots.jsonl does not exist at prep time
  (Dec 2). The closing tracker was built and activated Dec 2 and
  its first emissions were expected the night of Dec 2; until the
  file is seen banking, race days would bank scores with no CLV
  grade, and the Dec 13 rules need CLV. Confirm the file exists
  and grows before Dec 7.
- Trunk inputs for the Dec 7-12 slates: FAIL, blocking. DUCK-02
  and the ENGINE-01 tables (team_game, T1 priors, T2 mixture,
  priors snapshots) end at 2026-06-13; DUCK-02 excludes 2026-27
  games by design (engine-build BUILD-REPORT). Dry run A measured
  the consequence: all 161 Dec 1, 2026 tickers resolve to NO_GAME.
  Remediation is a separate lane: bank 2026-27 player-game rows
  into the archive and extend the T1/T2/priors tables through each
  race eve. Until that lands, the race cannot score a single row
  and the Dec 13 read has nothing to read.

## Files

- reb_row_builder.py: the per-slate row-builder (CLI plus the
  RowBuilder class race_day.py imports).
- reb_chain_fit.json: cached walk-forward links, written by the
  builder on first use.
- proof_dec1.py and proof/ (proof_dec1_report.json,
  proof_dec1_matched.parquet): the Dec 1, 2025 rebuild proof.
- race_day.py: the daily wrapper.
- race_bank_dryrun_a/, race_bank_dryrun_b/: dry-run banks.
- The real race bank starts at race_bank/ on the first race_day.py
  run without a --bank-dir override.
