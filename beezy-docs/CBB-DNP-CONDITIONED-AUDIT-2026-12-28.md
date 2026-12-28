# CBB DNP-conditioned audit: is the rebounds gain real, or a DNP-zero label artifact?

Date: Dec 28, 2026. Requested by: the MOD-23 Neon ruling (Dec 27, 2026, ~/workspace/beezy/argon-rulings/2026-12-27-mod23-cbb-props-NEON-RULING.md), Q7 option (d), Step 1. Scope: read-only re-grade of the existing saved predictions for MOD-23 points and the MOD-25 / MOD-26 rebounds lineage, spent folds 2023-24, 2024-25, 2025-26 only. Zero contact with 2026-27 data (the season filter is applied before any grading; 2026-27 rows exist in the files and were never read into a grade). No model was re-run, no code was changed, no registry row was edited.

## Verdict, in plain words

**The rebounds gain is not a DNP-zero label artifact. The grades never contained a single DNP row.** The audit set out to remove the did-not-play rows from the old grades and re-score what was left. It found there was nothing to remove: every DNP row in the priced data (497 rebounds rows and 729 points rows in the graded seasons' close frames) was already excluded by the original builds, because a player who did not play has no box-score row, so the feature join produced no prediction for him and the builds graded only rows with a prediction. The original paired log-loss gains (rebounds v1 +0.0041, MOD-26 V3a +0.0055) were earned entirely on games the player actually played. This audit reproduced those original numbers exactly before changing anything, so the population is proven, not assumed.

**Judged against the ruling's candidacy hurdle (z >= 2.70 on the played-only population, Q5), the rebounds gain clears it under both readings of "conditional":**

- Played-only, saved probabilities as graded originally (which is already the played-only grade): v1 rebounds +0.00409 (z = 4.94), MOD-25 R3 +0.00515 (z = 6.16), MOD-26 V3a +0.00550 (z = 6.29), all-rungs scope.
- Played-only, with the model's probability strictly re-expressed as P(over | play) by dividing out its own saved DNP discount, p / (1 - dnp_prob): v1 rebounds +0.00238 (z = 2.95), R3 +0.00401 (z = 5.14), V3a +0.00461 (z = 5.62). The gain shrinks (by about 42% for v1, about 16% for V3a) but stays positive and clears the hurdle for every rebounds variant on the all-rungs scope, and for R3 and V3a on the main-line scope as well.
- Points, the control, has no gain under any frame: saved-probability played-only -0.00063 (z = -1.63), conditional -0.00211 (z = -5.11). The audit does not disturb points' provisional blend-only status, which rests on blend uplift, not on a standalone gain.

**The high-line rebounds bias persists.** It was never a DNP effect, because there were no DNP rows to remove. On the main-line scope the bias still climbs monotonically with line height for every variant, and on the ruling's primary conditional frame the best variant (V3a) sits at +4.06pp in the 6.5-8.5 band and +3.96pp above 8.5, outside the ruling's Q1 per-band cap of 3.0pp.

**Decision branch (the ruling's Q7): the middle branch.** The played-only gain clears z >= 2.70 and the high-line bias persists, so the branch the evidence selects is: queue option (c), the comb's Borrow 5 variance-law challenger (Var = a * mu^c), as a single scoped challenger inside the MOD-26 lineage before the 2026-27 scorecard is frozen. This audit queues nothing itself; it reports the branch. The ruling's settling test for that challenger, on the minutes > 0 frame: high-line bias (> 6.5 and > 8.5) drops inside 1.50pp pooled and 3.0pp per fold without degrading paired LL, or the challenger dies immediately.

**Two honest caveats that travel with the verdict.** First, the gain is concentrated in one fold: on the conditional frame, every rebounds variant is negative in 2023-24 (v1 -0.00337, z = -3.12; R3 -0.00064; V3a -0.00062), near zero to modest in 2024-25, and large in 2025-26 (v1 +0.00972; R3 +0.01128; V3a +0.01276). The pooled pass is a 2025-26 pass with a weak-to-negative first fold. Second, these are spent folds: under Q5 the most any of this can confer is DEV-PROVISIONAL CANDIDATE status. Certification still lives entirely in the sealed 2026-27 forward test, which this audit did not touch.

## Why the DNP rows were never in the grade (the mechanism, with counts)

The priced close frames for the graded seasons hold 47,941 rebounds rows and 65,435 points rows. Of those, 497 rebounds rows (1.04%) and 729 points rows (1.11%) are players who did not play (realized_dnp = True, realized minutes missing, realized stat 0). Every one of those rows has empty exp_min, empty mu, and empty p_raw in the saved predictions: the model's features are joined from the outcomes frame on (athlete, game), and a player with no box-score appearance has no feature row. The builds then grade only rows where p_raw exists (build_model.py: close frame filtered on y not null and p_raw_A not null), and the Platt calibration for each fold is fit on the same filtered frame. So the exclusion happened upstream of both calibration and grading, in all three builds (v2 and v3 inherit the v1 prediction frame). The premise in the ruling's Q3 and in the MOD-23 pack, that the old outcomes "include did-not-play zeros," is wrong about this frame: the zeros were priced but never graded. One consequence worth recording: the ruling's Q6 item 3 asks for a verified DNP-parity grader that "correctly splits minutes > 0 vs minutes == 0 rows." On the spent folds that split is already exact by construction; the verification that matters for 2026-27 is that the same feature-join exclusion holds in the forward pipeline.

## Validation: the audit frame reproduces the original grades exactly

Unconditional re-grade of the saved predictions on the audit's population (close snapshot, folds 2023-24 to 2025-26, outcome present, calibrated probability present), before any played-only restriction:

| Variant | n | Model LL | Consensus LL | Paired gain | Published figure |
|---|---|---|---|---|---|
| Points v1 Model B, all rungs | 64,013 | 0.6904 | 0.6898 | -0.00063 | -0.0006, LL 0.6904 / 0.6898 |
| Points v1 Model B, main | 39,176 | 0.6915 | 0.6921 | +0.00061 | +0.0006, LL 0.6915 / 0.6921 |
| Rebounds v1 Model A, all rungs | 46,292 | 0.6844 | 0.6885 | +0.00409 | +0.0041, LL 0.6844 / 0.6885 |
| Rebounds v1 Model A, main | 35,548 | 0.6848 | 0.6876 | +0.00285 | +0.0028 |
| Rebounds v2 R3, all rungs | 46,292 | 0.6834 | 0.6885 | +0.00515 | +0.0051, LL 0.6834 |
| Rebounds v3 V3a, all rungs | 46,292 | 0.6830 | 0.6885 | +0.00550 | +0.0055, LL 0.6830 |
| Rebounds v3 file's R3 control | 46,292 | 0.6834 | 0.6885 | +0.00515 | matches v2 R3 exactly |

Biases also reproduce: v1 rebounds pooled bias +2.56pp all rungs and +2.76pp main; consensus +4.77pp all rungs; V3a pooled bias +1.03pp. The R3 column carried inside the v3 file reproduces the v2 R3 grade to the fourth decimal, which cross-checks the v2 and v3 files against each other.

## The played-only re-grade (the audit itself)

Played-only means realized minutes > 0. Because the graded population already satisfies it, the played-only row counts equal the graded counts (46,292 rebounds; 64,013 points), and the played-only grade with saved probabilities is identical to the original grade. The only DNP adjustment left to test is the probability itself: the model's saved probability is an unconditional P(over) carrying a (1 - dnp_prob) discount (build code: p_over = (1 - dnp) * NegBin survival), while the consensus close is a price from books that void DNPs, i.e. already a played-conditional price. The conditional column re-expresses the model's probability as P(over | play) = p / (1 - dnp_prob), using each row's saved dnp_prob. One honesty note on that transform: each variant's Platt or recalibration layer was fit on played-only frames, so the saved calibrated probability already aims at the played population, and dividing by (1 - dnp_prob) after calibration removes the discount a second time. The conditional column is therefore the conservative bound, and the saved-probability column is the calibration-consistent estimate. The verdict is the same under both, which is why the artifact question can be answered cleanly.

All-rungs scope, paired log-loss gain vs the POWER-devig consensus close, date-clustered standard errors (analytic cluster-robust; the original date-cluster bootstrap method was also run and agrees, bootstrap lower bounds shown for the conditional frame):

| Variant | Played-only, saved p: gain (z) | Played-only, conditional p: gain (z) | Conditional bootstrap 95% LB | Clears z >= 2.70? |
|---|---|---|---|---|
| Points v1 B (control) | -0.00063 (-1.63) | -0.00211 (-5.11) | -0.00288 | No gain under any frame |
| Points v1 A (context) | -0.00093 (-2.46) | -0.00234 (-5.84) | -0.00317 | No |
| Rebounds v1 A | +0.00409 (+4.94) | +0.00238 (+2.95) | +0.00087 | Yes, both frames |
| Rebounds v1 B (context) | +0.00405 (+4.67) | +0.00242 (+2.84) | +0.00077 | Yes, both frames |
| Rebounds v2 R1 (context) | +0.00494 (+6.02) | +0.00384 (+5.03) | +0.00233 | Yes, both frames |
| Rebounds v2 R3 | +0.00515 (+6.16) | +0.00401 (+5.14) | +0.00253 | Yes, both frames |
| Rebounds v3 V3a | +0.00550 (+6.29) | +0.00461 (+5.62) | +0.00290 | Yes, both frames |

Main-line scope, conditional frame: v1 A +0.00104 (z = 1.33, bootstrap LB -0.00044, does not clear), R3 +0.00270 (z = 3.69), V3a +0.00341 (z = 4.44). Saved-probability frame, main scope: v1 A +0.00285 (z = 3.69), R3 +0.00394 (z = 5.16), V3a +0.00437 (z = 5.50). The one sub-result that flips with the frame is v1 rebounds on main lines; v1 is already killed and retired under the ruling's Q4, so no live disposition turns on it. The candidacy claims that matter (R3, V3a) clear on both scopes under both frames.

Per-fold played-only conditional gains (all rungs), the concentration caveat in numbers:

| Variant | 2023-24 (n 17,957) | 2024-25 (n 13,260) | 2025-26 (n 15,075) |
|---|---|---|---|
| Rebounds v1 A | -0.00337 (z -3.12) | +0.00181 (z +1.72) | +0.00972 (z +7.41) |
| Rebounds v2 R3 | -0.00064 (z -0.64) | +0.00204 (z +1.84) | +0.01128 (z +8.29) |
| Rebounds v3 V3a | -0.00062 (z -0.64) | +0.00241 (z +2.09) | +0.01276 (z +8.98) |
| Points v1 B (n 20,424 / 23,317 / 20,272) | -0.00054 (z -0.86) | -0.00462 (z -7.15) | -0.00079 (z -1.05) |

## Played-only bias by line-height band, rebounds, main-line scope

Bias is mean(model probability) minus mean(outcome), in percentage points, on main-line rows. The played-only saved-probability column equals the original published band biases, because the population is unchanged. The conditional column divides out the DNP discount as above. Consensus is shown for reference; its played-only and original figures are also identical (same population).

| Variant | Band | n | Model bias, played-only saved p | Model bias, played-only conditional p | Consensus bias |
|---|---|---|---|---|---|
| v1 A | <= 4.5 | 21,419 | +2.33 | +3.64 | +3.91 |
| v1 A | 4.5-6.5 | 8,904 | +2.96 | +4.17 | +4.65 |
| v1 A | 6.5-8.5 | 3,943 | +4.14 | +5.50 | +6.37 |
| v1 A | > 8.5 | 1,282 | +4.25 | +5.41 | +7.13 |
| v2 R3 | <= 4.5 | 21,419 | +1.28 | +2.56 | +3.91 |
| v2 R3 | 4.5-6.5 | 8,904 | +1.92 | +3.10 | +4.65 |
| v2 R3 | 6.5-8.5 | 3,943 | +3.19 | +4.52 | +6.37 |
| v2 R3 | > 8.5 | 1,282 | +3.30 | +4.44 | +7.13 |
| v3 V3a | <= 4.5 | 21,419 | +0.75 | +2.02 | +3.91 |
| v3 V3a | 4.5-6.5 | 8,904 | +1.42 | +2.59 | +4.65 |
| v3 V3a | 6.5-8.5 | 3,943 | +2.74 | +4.06 | +6.37 |
| v3 V3a | > 8.5 | 1,282 | +2.84 | +3.96 | +7.13 |
| v3 V3a | main pooled | 35,548 | +1.21 | +2.46 | +4.49 |

Read: recalibration (R3, then V3a) shrinks the bias at every band, but the upward climb with line height survives in all three variants and both frames, and on the conditional frame both high bands breach the Q1 3.0pp per-band cap for every variant. Removing DNPs does not make the high-line bias disappear, under the branch test in Q7, because DNPs were never in it.

## A diagnostic the audit did not expect: the consensus bias is a short-minutes effect

Since the graded frame is played-only, the consensus's +4.77pp bias cannot be a DNP-zero artifact either. Splitting the graded rebounds rows by realized minutes shows where it actually lives:

| Realized minutes | n | Consensus bias | v1 A model bias | Realized over rate |
|---|---|---|---|---|
| > 0 and < 10 | 267 | +48.98pp | +46.05pp | 0.011 |
| 10-20 | 3,054 | +34.12pp | +31.68pp | 0.161 |
| 20-25 | 5,474 | +20.28pp | +17.85pp | 0.298 |
| >= 25 | 37,497 | -0.20pp | -2.36pp | 0.505 |
| >= 20 pooled | 42,971 | +2.41pp | +0.22pp | 0.479 |

For players who logged a full workload (25+ minutes), the consensus is essentially unbiased (-0.20pp) and the model is the biased side (-2.36pp, under-predicting overs, consistent with its DNP discount and level shrinkage). The big positive biases on both sides come from players who played but played little: injury exits, foul trouble, blowout benches. Prices are set before the game against an expected workload, so a played-but-short game grades like a near-DNP without being one, and no venue voids it. Two consequences. First, the ruling's Q3 story for the +4.77pp consensus bias (DNP zeros in outcomes) should be corrected in the lineage's records to: short-minutes played games, not DNPs. Second, part of the model's measured edge over consensus is genuinely about pricing the low-minutes tail better than the market does. That is real predictive content on this frame, not a settlement artifact, but it is also the part of the edge least likely to be capturable at posted prices, and it is a further reason the spent folds can only confer candidacy, per Q5.

## Method and inputs

- Inputs (all on this VM, read-only): ~/workspace/beezy/cbb-props-model/outputs/preds_points.parquet and preds_rebounds.parquet (v1; p_cal_A, p_cal_B); ~/workspace/beezy/cbb-props-model-v2/outputs/preds_rebounds_v2.parquet (p_R1, p_R3); ~/workspace/beezy/cbb-props-model-v3/outputs/preds_rebounds_v3.parquet (p_R3, p_V3a). The BNK-24 bank (~/workspace/beezy/cbb-props/) was not needed; the prediction files carry realized minutes, the DNP flag, dnp_prob, the consensus close, and the outcome.
- Population: snapshot = close, season in {2023-24, 2024-25, 2025-26}, outcome present (pushes on integer lines are already null in the saved outcome, exactly as the original builds dropped them), calibrated probability present. Played-only: realized_minutes > 0 (DNP rows carry missing minutes and a true DNP flag; 63 rebounds and 193 points non-DNP rows with missing minutes also fall outside the graded population because they carry no prediction).
- Scoring: log loss with the original builds' clipping (1e-9), paired per row against cons_p_over. Standard errors clustered by game date two ways: analytic cluster-robust (CR1) for the z values, and the builds' own date-cluster bootstrap (2,000 resamples, fixed seed) for the lower bounds. The two agree closely throughout.
- The ruling's optional Borrow 2 diagnostic (full-PMF log score / CRPS) was not run: the ruling marks it optional and not a gate blocker, and the saved per-row parameters cannot distinguish the recalibration variants' PMFs (R3 and V3a change rung probabilities, not a saved per-row PMF), so it cannot rank the candidates this audit is about.
- Nothing was re-fit: no Platt refits, no recalibration, no model re-runs. The conditional probabilities are arithmetic on saved columns only.

## What this audit did not check

- Anything in 2026-27. The season filter excluded it before grading; the seal is intact.
- Whether the forward (2026-27) capture pipeline reproduces the same feature-join exclusion of DNP players. That is the Q6 item 3 verification, and it belongs with the scorecard freeze, not with this spent-fold audit.
- Executable prices, ROI, or CLV. This was a probability audit against the consensus close, per the ruling's Step 1; the Q1 Stage 2 gate is a separate, later test on a named venue.
- MOD-25 / MOD-26 code or their comb halves. Their saved predictions were graded as found; their rows remain OWED-BOTH and their consolidated review is a separate pack, now with this audit available to include in it.
