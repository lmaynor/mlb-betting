# MOD-PER-v2 pre-registration (refit of MOD-13 / mod-per-v1)

Written and committed BEFORE any v2 holdout grading. Status of every number
below: UNVALIDATED, shadow-grade. Nothing here is served, wired, or armed, and
no edge is claimed.

## 0. What is known going in (disclosure)

- v1's verdict was PARTIAL on the strict out-of-time holdout (games on or after
  2024-10-01, n = 2,359; fit window 2,370 games before that date). v1's holdout
  numbers are public in `beezy-ops/mod-per-v1/BUILD-REPORT.md`.
- The v1 frames were rebuilt from GCS (see `code/repro_v1.py`,
  `outputs/repro_v1_compare.json`): v1's own `build.py`, run unmodified on the
  rebuilt frames, reproduces every v1 metric to floating-point precision
  (max abs diff 5e-14 across 52 graded metrics; the only differing field is the
  crosswalk agreement rate, whose denominator now also counts 2026-27 games in
  the mirrored table, with the same 5,150 matched games). This was a data-recovery check on
  v1, not a v2 grade.
- The v2 holdout is therefore NOT virgin. The two changes below were chosen
  after reading v1's holdout failure report. Any holdout pass in v2 is weaker
  evidence than a fresh out-of-time pass. To partly offset this, a small set of
  games v1 never saw is graded separately (section 6).

## 1. Unchanged from v1 (nothing below moves after results)

- Scope: NBA only, regular season only, Q1 and 1H, margin and total.
- Frames: same PBP-derived period scores (hoopR PBP, ESPN id crosswalk on
  date + finals, Q3 cross-check filter of > 6 combined points), same T1 priors
  (rebuilt from `team_game.parquet` with the stage-2 algorithm).
- Split: fit = games before 2024-10-01; holdout = 2024-10-01 up to (not
  including) 2026-10-01. Strict out-of-time is asserted in code.
- Baseline: proportional full-game scaling (prior mean / 4 or / 2, fit-window
  full-game residual covariance / 4 or / 2, Normal). The literal divide
  baseline stays a secondary reference.
- Grading definitions: margin = binary LL of P(slice margin > 0) with 0.5
  continuity; total = discrete LL of P(total = realized integer); ECE = 10
  equal-mass bins on the margin win surface and the total over surface at
  floor(baseline mean); slope = logistic recalibration slope on the logit.
- Bars (13 total): per slice LL improvement >= 0.0040 nats (margin and total,
  Q1 and 1H = 4 bars); ECE < 0.025 (4 bars); slope in [0.90, 1.10] (4 bars);
  pooled LL improvement >= 0.0040 (1 bar).
- Verdict rule (point estimates, exactly v1's code): PASS if all 13 bars pass;
  PARTIAL if not all pass but at least one of the four slice LL bars passes;
  KILL if no slice LL bar passes.
- Margin calibration (2-parameter out-of-fold Platt), Normal/Student-t family
  choice, split-half out-of-fold total sd scale, shrinkage K = 40, 5
  chronological OOF blocks: unchanged.

## 2. Failed bars in v1 and one hypothesis each

v1 holdout results (n = 2,359): Q1 margin LL -0.0022, 1H margin LL +0.0007
(both fail the +0.0040 bar); ECE fails on all four surfaces (Q1 margin 0.0334,
Q1 total 0.0432, 1H margin 0.0253, 1H total 0.0307); slope fails on 1H margin
(0.856), Q1 total (4.09) and 1H total (3.65). Q1 margin slope (0.930) and both
total LL bars and the pooled LL bar passed in v1.

- H1 (margin LL, both slices). Out-of-time slice-margin bias from stale
  fit-window intercepts (v1 margin bias +0.027 Q1, +0.014 1H; total mean error
  -0.76 and -0.94 points, i.e. scoring and home-edge drift since 2022-24)
  accounts for most of the margin LL deficit. A bias of 0.027 in probability
  costs about 0.0015 nats; v1's Q1 deficit was 0.0022. Prediction: change 1
  moves both margin LL improvements up, by an amount smaller than the 0.0040
  bar for Q1 (so Q1 margin LL most likely still fails) and possibly to the bar
  for 1H. A fail on either margin LL bar after change 1 is a likely and valid
  outcome.
- H2 (margin ECE, both slices). ECE has two parts: real bias (addressed by
  change 1) and the estimation noise floor. For a perfectly calibrated
  forecast with probabilities near 0.5 and 10 bins of about 236 games, the
  expected ECE is about 0.025 by sampling noise alone, which is the bar. So
  this bar is probably not decidable at n = 2,359 whatever the model does.
  The bar is not moved. The null ECE distribution (resample y from the model's
  own probabilities) is reported next to every ECE so a reader can see how far
  above noise it is.
- H3 (margin slope, 1H only). The 1H margin slope of 0.856 is dominated by
  sampling noise (slope SE on near-0.5 probabilities is large). No change
  targets it. The bootstrap CI is reported. Prediction: CI contains 0.90, so
  the bar is undecidable.
- H4 (total over-surface ECE and slope, both slices). The v1 failure is an
  artifact of the calibration step, not a model-level miscalibration: the 2-
  parameter Platt fit on the over surface returned slope 0.21 out of fold,
  because the over probability at floor(prior/4) varies very little across
  games, so its slope is barely identified; after that compression the
  holdout slope is about 4. Prediction: change 2 (intercept-only calibration)
  brings the slope toward 1, and the ECE toward the noise floor. Whether the
  slope lands inside [0.90, 1.10] depends on the same weak identification, so
  it is likely to remain undecidable.

## 3. The two pre-specified changes (no others)

Change 1, recency-weighted fit (targets H1, H2). All fit-window regressions,
shrunk team adjustments, and residual covariances in the slice model are
estimated with exponential weights w = 0.5^(|d - a| / 365 days), normalized to
mean 1, where d is the game date and a is the anchor: for the final fit the
anchor is the fit cutoff (2024-10-01); for an out-of-fold block it is the
first date of the block being predicted. One fixed half-life (365 days), not
tuned. The baseline is unchanged.

Change 2, intercept-only calibration on the total over surface (targets H4).
Replace the 2-parameter Platt on the over surface by a 1-parameter logit shift
(slope fixed at 1) fit out of fold. Margin calibration stays 2-parameter.

## 4. Variants and multiple-testing

- Verdict variant: "v2" = change 1 + change 2. Exactly 1 variant carries the
  verdict, so the verdict itself has no selection penalty.
- Diagnostic ablations, graded only to explain v2, never to choose among
  variants: "c1only" (change 1 alone) and "c2only" (change 2 alone). Total
  variants graded on the holdout: 3 (v2, c1only, c2only), plus the v1
  reproduction as a reference row.
- If the verdict variant were changed to an ablation, or any variant beyond
  these three were tried, a Bonferroni penalty with the variant count k would
  be applied (95% CI widened to 1 - 0.05/k) and stated. No such change is
  planned.
- No threshold, half-life, K, or window is tuned. If the code needs a fix
  (bug), the fix is stated and the full set is rerun once; the rerun counts as
  the same variant.

## 5. Reading the result with n = 2,359

- Every bar is reported with a 95% bootstrap CI over games (2,000 resamples
  for LL, 500 for slope and ECE). A bar is DECIDABLE only if the CI lies
  entirely on one side of its threshold. Otherwise it is UNDECIDABLE and the
  report says so in plain words.
- Rough power: the LL paired SE is about 0.0016 to 0.0028 per slice, so a true
  improvement exactly at the 0.0040 bar is detected (CI excluding 0) only
  about 30 to 70 percent of the time; the margin slices cannot reliably
  resolve a pass from a fail near the bar.
- Headline verdict: v1's point rule (section 1) with a suffix
  "UNDERPOWERED on k of 13 bars" when k > 0 undecidable bars exist. If the
  verdict class itself could flip within the CIs (for example a slice LL bar
  whose CI straddles 0.0040 decides PARTIAL vs KILL), the headline is
  UNDERPOWERED, no verdict.
- A KILL, an unchanged PARTIAL, or UNDERPOWERED is a valid deliverable. Bars do
  not move after results.
- Paired comparison v2 vs v1 on the same holdout games (LL difference, paired
  bootstrap CI) is reported as descriptive evidence on whether the changes
  helped. It is not a bar.

## 6. Games v1 never saw (forward check, no bars)

Games dated on or after 2026-10-01 (2026-27 season through the PBP coverage
end, about 150 games after the same filters) were outside v1's fit and
holdout. They are graded with the same v2 and baseline, reported with CIs,
and given no bars: at that n the sample cannot decide any bar. Used only as
a direction check.

## 7. Price witness (not a bar)

As in v1, if the BettingPros Q1 and 1H over-under series for the 2024-25
regular season can be read from GCS, the v2 cover probabilities at the
consensus closing line are compared with the devigged market. Spreads were
single-sided and sign-inconsistent in v1's pull and are expected to stay
ungradeable on price. This comparison, not the proportional-scaling bars, is
the test closest to an edge, and v1 lost to the market on both totals.

## 8. Hard limits for this build

Read-only on GCS. No deploys, jobs, schedulers, or orders. Serving code is
untouched; all new files live under `beezy-ops/mod-per-v2/`. ASCII-only,
tests offline.
