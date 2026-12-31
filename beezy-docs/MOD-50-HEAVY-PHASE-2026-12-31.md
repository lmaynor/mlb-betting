# MOD-50 Heavy Phase (Track A) — Desktop Run Report (Dec 31, 2026)

## Bottom line

The heavy phase ran, complete, on the desktop, and the frozen grade is
in: the thick blocks model does not clear any of the four frozen bars
on the untouched holdout. It scores worse than the incumbent rim
variant it was built to replace (B1 paired gain −0.0385, interval
entirely below zero), worse than the simple naive floor, and its best
blend with the market adds nothing the interval can confirm (B4).
MOD-50 does not become shadow co-runner, and MOD-29 v2's 0.14 shadow
component is unchanged. The preconditions mostly held: the panel
reconciliation passed its bar with room to spare (active-player misses
0.27% against a 1.0% limit), the holdout carried 5,122 lined rows
against the 2,500 minimum, every input matched the local bank
hash-for-hash, and the date ceiling, causality, and monotonicity
checks were all clean. One precondition did not hold as written: key
parity against the incumbent's graded frame was 89.4%, not the 100%
the ruling asserted; B1 was graded on the 1,778 paired rows that do
match. The numbers below are exactly as they landed; no threshold was
moved.

Money state is unchanged by this job: realized $2.20 all-time,
automated $0, fills 0. This was a research grade, not a money lane.

## What ran

Luc, Dec 31, 2026, 11:31 AM CT: "Run MOD-50's heavy phase on the
desktop too", with every transfer compressed. The run executed on
DESKTOP-0J6E5EV under the bounded resume window, after the ruling's
preconditions, in order:

1. Pre-fit amendment written and locked before any fit:
   `~/workspace/beezy/mod-50-nba-blocks-thick/MOD-50-prereg-amendment-2026-12-31.md`,
   SHA-256 01e4d14abd1b655ca39a3ed5c7802813fdf6d041b24abbcfb497ea02f78f9fb8.
   Borrows 1, 3, 4 locked as non-gating diagnostics with exact
   formulas and thresholds (Borrow 3 cutoffs set from the dev
   distribution: thin = fewer than 20 history games or 400 history
   minutes; limited = fewer than 80 games or 2,000 minutes); Borrow 2
   held post-grade / dev-only; Borrow 5 rejected with the wingspan
   sourcing ban; B4's two-stage retirement restated.
2. Panel reconciliation (inside the run, before the fit): below.
3. Track A fit and single frozen holdout grade: fit 2022-10-18 to
   2025-04-13 (77,117 player-games, converged; role-tier dispersions
   starter 0.180, rotation 0.194, deep 0.312), dev 2025-10-21 to
   2026-01-31 (7,985 lined rows; single Beta calibration per arm;
   w_dev = 0.13 frozen on dev), holdout 2026-02-01 to 2026-04-12
   graded once, bootstrap B = 2000, seed 20261231. Track B (the
   2026-27 shotdetail refresh) was not run; it stays decoupled and
   forward-only.

Run facts: exit 0, 555.1 seconds on the desktop; available RAM at
start 9.36 GB against the 1.5 GB floor; run manifest at
`~/workspace/beezy/mod-50-nba-blocks-thick/outputs/run_manifest.json`
(amendment SHA-256, code SHA-256 for mod50_heavy.py
80776af1a4960fc61deea9272bcf1f1244fd594de5349b74a96510cfc00a72f6 and
the transfer wrapper d63e61762522d8ddfac1b0540dc841cca0b1089f1bb0a29742e1e7e48bcf9896).

Transfer note: the grade code's own Python-subprocess gcloud path is
what failed twice for MOD-68 on this host, so this job's transfers ran
through the job wrapper's PowerShell gcloud calls (the route the
runner itself proves on every job), and the grade code ran in its
local mode against the staged inputs. It still wrote
inputs.resolved.json from the files it actually read.

## Panel reconciliation (precondition 2)

Of 78,110 consensus-panel rows, 13,105 arrived without an outcome.
Reconciled: 9,000 recovered by the full-name crosswalk, 65 by the
surname-plus-team crosswalk, 3,535 DNP voids, 470 unplayed dates, and
35 active-player misses. Active-miss share 0.267%, inside the 1.0%
bar. Realized rows after reconciliation: 74,070. One structural fact
drove the method: every one of the 13,105 outcome-less rows lacks a
person id, so the id join could recover none of them; the name
crosswalks (panel-taught plus shotdetail PLAYER_NAME to PLAYER_ID)
did the work. Also recorded: the panel's `realized` column is the
realized block count, not the over indicator; all grading derives the
outcome as count above the line.

Panel SHA-256: 4933b41428d057c18dbbc9015177ced0e0d2605f5bf982d72aebf12c3bcb7746
at reconciliation; final panel (with the section 5 shard columns)
6d9f0f68deb77a3fda18d5d53f2424b798dcc7a4dc99e0b16a4d6ee50f2c5234.

Parity shortfall, stated plainly: holdout key parity against the
incumbent frame (rim_graded_priced_rows.parquet) measured 89.44% on
the 1,988 K>=3 holdout rows (1,778 paired), not the 100% the ruling's
precondition asserted. B1 and the paired blend comparison were graded
on those 1,778 paired rows. The 210 unmatched K>=3 rows are a
frame-coverage gap in the banked incumbent artifact, recorded here as
measured; it does not change the direction of any read (B1's interval
sits far from its bar).

## The frozen bars, exactly as they landed

- B1 (paired log-loss gain vs the incumbent rim variant; bar: gain
  above 0 with game-clustered LB95 above −0.0003): FAIL. Paired gain
  −0.03845; game-clustered 95% CI [−0.06154, −0.01633];
  player-clustered [−0.09915, −0.00480]. Both intervals entirely
  below zero: on this holdout the thick model is clearly worse than
  the incumbent it was meant to replace, not inside any
  non-inferiority band.
- Borrow 1, the naive floor (non-gating, B1's strict superiority
  check): paired gain −0.01449; game-clustered CI
  [−0.01856, −0.01052], player-clustered [−0.02448, −0.00693]. The
  thick model also loses to recent-form times expected minutes with
  the same dispersion machinery. (The rim-feature-null classification
  in the amendment covers the narrow case of clearing B1 only through
  the band while failing Borrow 1; this run fails B1 outright, so
  the flag stays false and the read is the stronger one.)
- Paired blend vs incumbent: at each side's own best weight the
  model's blend trails the incumbent's blend by −0.00057
  [−0.00191, +0.00073].
- B2 (calibration; bars: slope in [0.88, 1.12], ECE at most 0.022,
  |bias| at most 1.25pp): FAIL on both reads. Lined (n 5,122): slope
  0.818, ECE 0.0397, bias +0.55pp (bias passes; slope and ECE do
  not). Full pool (n 32,469): slope 1.535, ECE 0.0470, bias +3.64pp.
- B3 (per-rung bias at most 2.5pp at 0.5 and 1.5): FAIL. 0.5 rung
  (n 4,469): +1.32pp, passes. 1.5 rung (n 602): −3.98pp, fails.
  2.5 rung (n 36, diagnostic): +2.33pp.
- B4 (blend weight tiers and the two-stage retirement): FAIL for
  Stage 1. w* = 0.05 (the bottom of the refinement tier, below the
  0.10 co-runner tier); blend uplift over consensus +0.000121 with CI
  [−0.000341, +0.000548], so blended-beats-market LB95 above 0 is not
  met. The dev-frozen w_dev = 0.13, taken untouched to the holdout,
  also does not beat consensus: −0.000174 [−0.001427, +0.000951].
  w* is far under 0.40, so no leakage quarantine triggers.
  Stage 1 verdict: NOT shadow co-runner. MOD-29 v2 (0.14) is not
  retired and is unchanged; Stage 2 is not reached.

## Non-gating diagnostics (as preregistered)

- Borrow 4 (mean accuracy, two columns): model MAE 0.6631, bias
  +0.0019 blocks per player-game; naive floor MAE 0.6320, bias
  +0.0003. The floor is the more accurate mean forecaster on this
  holdout as well.
- Borrow 3 (support shards; claim rule n at least 100, interval
  entirely above zero, at least 40 games): no shard comes close to a
  claim. ok (n 4,367, 495 games): paired gain vs consensus −0.0346
  [−0.0465, −0.0235]. limited (n 722): −0.0107 [−0.0286, +0.0077].
  thin (n 33): −0.0704 [−0.1844, +0.0298], ECE 0.267. The thin
  shard's miscalibration trips the amendment's Borrow 5 re-open
  diagnostic (thin |bias| or ECE beyond band); it is a diagnostic
  only and Borrow 5 stays rejected in MOD-50.
- De-vig verification: recomputing the consensus from the per-book
  file (one de-vigged fair per independent book, cross-book median,
  at the panel's line) reproduces the banked cons_p_over within 0.01
  on 30.7% of holdout rows, median absolute difference 0.0171. The
  banked construction additionally selects each book's
  closest-to-even two-sided line before de-vigging, so the two are
  not the same estimator; the grade used the banked panel consensus
  exactly as preregistered, and the gap is recorded as a witness
  diagnostic, not a grading input.
- Assertions: rung monotonicity violations 0; shotdetail ceiling
  2026-04-12 as required; causality spot check 200 rows recomputed
  from raw shotdetail, 0 violations; active-miss bar met.

## Disclosed construction gaps

Two pieces of the Dec 11 design could not be built from the six
banked inputs, and the report names them rather than papering over
them: there is no player position field anywhere in the bank, so the
design's position-based rim-proximity proxy and the teammate/opponent
absence terms are absent (the rim-exposure features that do exist —
opponent restricted-area share, rate, FG%, paint share,
blocked-against rate, and rim attempts faced per 36 — are all in the
fit); and the T2 minutes mixture is the banked played-conditional
expectation, so rung probabilities are conditional on playing by
construction and priced DNP rows settle as voids, matching how the
panel was reconciled. The panel's section 5 shard columns are stored
for every dimension the inputs carry; shard_position and
shard_game_total_line are null because no position field and no
game-total panel exist among the inputs.

## Compression / egress steps taken

- Shotdetail: four CSVs totaling about 176 MB moved only as gzip,
  about 3.6 MB each (about 12:1), 14.6 MB total.
- All other inputs are parquet, a natively compressed format
  (62.13 MB total staged, sizes verified object-for-object).
- The grade code and wrapper reached the desktop only as gzip
  (15,734 B and 1,276 B). Outputs returned as parquet plus small
  JSON (5.14 MB total). No uncompressed bulk moves were made.

## Artifacts

- grade.json, panel_audit.json, panel_reconciled.parquet,
  predictions.parquet, inputs.resolved.json, run_manifest.json:
  `~/workspace/beezy/mod-50-nba-blocks-thick/outputs/` and mirrored at
  `gs://concrete-crow-445205-m4-mlb-data/desktop-runner/outputs/mod50-heavy-phase/`.
- Code: `~/workspace/beezy/mod-50-nba-blocks-thick/code/mod50_heavy.py`
  and `mod50_wrapper.py`; amendment in the lane directory.
- Registry row MOD-50 updated in WORKSTREAMS.md.

## What this means next (for the parent)

The thick rim-feature rebuild, as specified and frozen, does not beat
the incumbent rim variant, the naive floor, or the market blend on
the untouched holdout. Any further work on this lane is a refinement
question for a Neon consult on this grade (the parent's call), not a
threshold change: the bars were frozen, the run was clean, and the
reads are what they are. MOD-29 v2 continues at 0.14 untouched.
