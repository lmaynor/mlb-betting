# MOD-BLK-v2 (MOD-29) - Build Report

Built: Dec 3, 2026. Lane: `mod-blk-v2`. Code: `code/build.py`.
Outputs: `outputs/metrics.json`, `outputs/fitted_params.json`,
`outputs/kill_ledger_row.json`, `outputs/graded_priced_rows.parquet`
(holdout priced rows with v1 and v2 probabilities side by side),
`outputs/build.log`. Shadow output only; nothing served, wired, or
armed; no desk or fleet process touched. This is a refit of
MOD-BLK-v1 (MOD-15) under the owner's Dec 3, 2026 iterate order: fix
the one failed bar, touch nothing else. Same holdout (games on or
after 2024-10-01), same five bars, same blend witness protocol,
replicated line for line from the v1 code.

## Verdict up top

**PARTIAL, unchanged. The refit repaired the model's calibration on
the priced slice, and the blend weight did not move: c* = 0.10 after
the refit against 0.11 before it, with every sensitivity variant
landing between 0.10 and 0.12, all under the 0.15 floor. The four
probability bars pass again, re-checked from v1's own graded rows.
The honest conclusion is that the blend floor was never a
calibration problem: the model's share of the blend is set by how
much information it carries that consensus does not already have,
and a monotone recalibration adds no information. Calibration repair
is now tested and excluded as the cause; the remaining route to a
higher weight is new information, which is the identity-bridge work
v1 already named.**

What the refit did achieve, on the holdout K>=3 priced set
(n = 14,638) where v1 was weakest: model log loss 0.6613 to 0.6566,
calibration slope 0.748 to 0.937, ECE 0.0406 to 0.0196, bias
-3.06pp to -1.44pp. Against the flat prior the v2 model improves
priced log loss by 0.1012 plus or minus 0.0047 paired, slightly more
than v1's 0.0965 plus or minus 0.0042. The blend at its optimum still
beats consensus alone (0.64478 vs 0.64494), and P(c* > 0) = 0.976
says the model's contribution is real. It is just small, and no
calibration shape makes it bigger.

## The refit (one pre-specified change)

v1's diagnosis, verified in this build before any fitting: the
shipped probabilities are calibrated on the population frame and
pass every population bar, but on the priced frame (the frame the
blend witness grades) they run low against outcomes in both windows.
On fit-window K>=3 priced rows, v1's p_cal grades bias -1.17pp and
slope 0.838 pooled, and far worse at the higher buckets (line 1.5:
bias -6.58pp, slope 0.468; line 2.5: bias -6.08pp, slope 0.508; line
0.5: bias -0.48pp, slope 0.876). On the holdout the same defect
reads bias -3.06pp, slope 0.748. Books price a selected slice and
the population calibration does not describe that slice.

The change: a second calibration stage fit on the priced frame
itself. Per event-equivalent line bucket (v1's cal_line_for mapping:
integer lines map to their event-equivalent half line, 3.5 and above
to 2.5), a logit-linear Beta recalibration of v1's shipped p_cal,
fit only on fit-window (game_date before 2024-10-01) K>=3 priced
rows: 19,694 rows at bucket 0.5, 2,131 at 1.5, 436 at 2.5. Fitted
stage-2 Betas: bucket 0.5 (a = -0.051, b = 0.876), bucket 1.5
(a = +0.017, b = 0.468), bucket 2.5 (a = +0.037, b = 0.508). The
count model (s = 0.765, alpha = 0.075), the minutes mixture, and the
population Beta stage are untouched, so the population probabilities
are v1's exactly. Consensus is never an input to the fit; the
stage-2 Betas are fit on outcomes only, and consensus appears only
as the blend partner and grading witness, as in v1.

## Controls (both run before any v2 number was read)

- **v1 witness recomputed in this script** from v1's saved p_cal on
  the identical holdout K>=3 set: c* = 0.11, model LL 0.66128,
  consensus LL 0.64494, LL at c* 0.64471, all exact to the last
  digit against v1's metrics.json; bootstrap P = 0.987 against
  v1's 0.988 (Monte Carlo noise at B = 1,000). The witness harness
  is the same harness.
- **Population bars re-checked from v1's graded rows**
  (graded_rows.parquet, p_ship column, recomputed pooled): LL
  0.3470, slope 0.997, ECE 0.0025, bias -0.04pp, dispersion IQR at
  line 0.5 = 0.233. These reproduce v1's published metrics to
  assertion tolerance; the population model is unchanged by
  construction and the re-check proves it from data.

## Bar-by-bar check (same bars as v1)

| bar | threshold | v1 value | v2 value | result |
|---|---|---|---|---|
| ECE (pooled population) | < 0.028 | 0.0025 | 0.0025 | PASS |
| calibration slope (pooled population) | [0.85, 1.15] | 0.997 | 0.997 | PASS |
| bias (pooled population) | under 1.25pp absolute | -0.04pp | -0.04pp | PASS |
| dispersion audit IQR(p at L = 0.5) | at least 0.16 | 0.233 | 0.233 | PASS |
| blend witness | c* at least 0.15, P at least 0.90, n at least 500 | c* 0.11, P 0.988 | c* 0.10, P 0.976, n 14,638 | FAIL |

## Priced-slice grades (holdout)

| set | v1 model cal | v2 model | consensus |
|---|---|---|---|
| K>=3, n = 14,638 | LL 0.6613, slope 0.748, ECE 0.0406, bias -3.06pp | LL 0.6566, slope 0.937, ECE 0.0196, bias -1.44pp | LL 0.6449, slope 0.926, ECE 0.0116, bias +0.76pp |
| all lines, n = 35,237 | LL 0.6078, slope 0.873, ECE 0.0145, bias -0.98pp | LL 0.6059, slope 1.025, ECE 0.0095, bias +0.54pp | LL 0.5948, slope 0.915, ECE 0.0129, bias +0.74pp |

Per-bucket on K>=3 after stage 2: bucket 0.5 (n = 11,622) slope
0.970, bias -2.31pp; bucket 1.5 (n = 2,725) slope 0.818, bias
+2.07pp; bucket 2.5 (n = 291) slope 0.058, ECE 0.0942, too thin to
read as anything but noise. The pooled bias does not fully close
(-1.44pp residual) because the priced-slice level gap widened
between the fit window and the holdout (v1's pooled fit-window bias
-1.17pp against holdout -3.06pp): the stage-2 intercepts transfer
only the fit-window part of the correction. That partial-transfer
behavior is the same species as the NHL blocks lane's
calibration-transfer failure, and it is recorded here rather than
patched after the fact.

## Sensitivities (computed, not shipped)

- **S1, stage-2 fit on all fit-window priced rows** (any book
  count, per bucket): c* = 0.10, P = 0.983, model LL 0.6568.
- **S2, one pooled stage-2 Beta** (no bucket split, a = -0.039,
  b = 0.838): c* = 0.12, P = 0.998, model LL 0.6584, and the best
  blend LL of any variant (0.64466). Still under the floor.
- **S3, stage-2 fit on p_raw** instead of p_cal (per bucket):
  c* = 0.10, P = 0.980, model LL 0.6566.

No variant reaches 0.15, and the spread across variants (0.10 to
0.12) is small next to the 0.04-plus gap to the floor. The result
does not rest on the bucket choice.

## Kill-ledger row

{slot: blocks, baseline_LL: 0.75781, treatment_LL: 0.65662,
paired_SE: 0.00470, slope_before: 0.035, slope_after: 0.937,
verdict: PARTIAL}. Saved in `outputs/kill_ledger_row.json`. The
baseline is the same flat-prior artifact as v1; the treatment is
the v2 (stage-2 recalibrated) model on the same K>=3 priced
holdout set, paired by event-cluster bootstrap.

## What was deliberately not tried

Per-bucket blend weights and logit-space pooling would both move
the number, and both change the definition of the witness the bar
is written against. They were not pre-specified, and fitting the
witness form to this holdout after reading it would not be an
honest grade. If the program wants a per-bucket witness, that is a
ruling change to make before the next build, not a repair inside
this one. Likewise no third calibration stage was stacked on after
seeing the -1.44pp residual bias: the residual is a window-drift
fact, and chasing it on the same holdout is the overfit the
protocol exists to prevent.

## Race recommendation

Unchanged from v1 in share, improved in quality: enter MOD-BLK as
a shadow blend witness at roughly the measured weight (0.10 to
0.12), not the 0.15 the bar wanted, and as a standalone probability
for population-side research, where it passes every bar. For any
priced use, consume the v2 stage-2 probabilities rather than v1's:
they are the same model with the priced slice's level and scale
repaired (holdout slope 0.937, ECE 0.0196 against v1's 0.748 and
0.0406). The path to a blend share over the floor is information,
not calibration: the ESPN-to-NBA identity bridge and the rim and
jumper channel split it unlocks, then the lone-big lineup anchor,
in the order v1 named. The Dec 15 Prop Liquidity Recorder read on
Kalshi blocks depth and fee drag still gates any execution use.

## Process record

- Single run, no rerun needed; both controls asserted in code and
  passed before the refit was fit. Peak RSS 283 MB.
- The fit uses v1's banked joined priced rows (64,602 rows, both
  windows) as its only priced input; no new join was built, so the
  v1 join's validation (99.4% at date shift 0, outcome-checked)
  carries over unchanged, including its known defect: 16.8% of
  frame rungs carry no player bridge or realized outcome, shared
  with the steals frame and still worth one upstream fix.
