# MOD-CBB-GL-v3 Build Report (MOD-27, slug mod-cbb-gl-v3)

Built Dec 2, 2026 under RUL-20261202-H. Owner context: the CBB game-line family was reopened the same day after v1 and v2 were killed against closing prices, and the grading standard changed with the reopen. A strategy now passes by beating a line that genuinely existed and was takeable at the moment the decision would have been made. Closing-line value is a witness, not the gate.

## Bottom line

The family is killed again, this time under the new standard, and the kill is cleaner than the v2 kill because the new test was run in full.

Three findings, in plain terms:

1. The surviving v2 model (called V3_0 here) is much closer to the opening line than to the closing line. Against the close it loses by 0.0209 log-loss per game on moneyline. Against the timestamped single-book open it loses by only 0.0051. The market still beats the model at the open, just by less.
2. The one new model piece the ruling authorized first, a luck-stripped four-factor head, genuinely helps spreads and totals in both test seasons and at both the open and the close. It does not fix moneyline: the moneyline gain is small, it appears in only one of the two test seasons, and calibration error gets slightly worse. It fails the improvement bar the ruling set for it, so the build stopped there, exactly as the ruling requires. The two later pieces (style and prior-trust adjustments, then a matchup and tempo head) were not built.
3. Graded against the full contract, the surviving configuration fails all three prongs: calibration is too loose at both the open and the close, the bets the firing rule would have placed at the open do not clear the profit bar, and the at-close floor is breached on all three markets. The ruling's master kill switch fires. Per RUL-20261202-H, CBB-GL is dead for the 2026-27 season.

Nothing is wired live. Nothing trades.

## What was built, in order

### Stage 0: baseline reproduction and the first at-open grade

V3_0 is the surviving v2 configuration exactly: the v2 walk-forward spine (prior-season-fitted ridge shrinkage on shrunk net rating, in-season blending, fold-fitted home-court and tournament adjustments, G0 = 3.0), with no availability delta, no state-space core, no market inputs.

Verification before any new grading: a from-scratch causal snapshot engine was built for this project (per-date team rating states computed only from games strictly before the cutoff date). At game-date cutoffs it reproduces v2's saved predictions to a maximum margin difference of 1.4e-14, and the refit fold home-court constants match v2's recorded values exactly (2.8934 for the 2025 fold, 2.9572 for the 2026 fold). The at-close grade re-derives the v2 decision read to the digit: moneyline -0.0209, spread -0.0237, total -0.0361 against the POWER-devig closing consensus.

The at-open population was then verified from the BNK-17 price bank, as the brief required before anything else:

- The bank's opening rows are one book per event and market (the book varies: FanDuel on 5,063 of 11,060 events with a moneyline open, DraftKings 2,023, theScore 986, bet365 908, BetMGM 831, Fanatics 650, the rest smaller). The row's update stamp is the open time: median 24.2 hours before tip, 99.4 percent of usable rows stamped before tip.
- Usable opens (both sides present, stamp 0 to 96 hours before tip): moneyline 10,716 games (5,212 in the 2025 fold, 5,504 in the 2026 fold), spread 10,727, total 10,971, out of 12,583 fold games.
- Under the ruling's firing rule (ask probability between 0.15 and 0.85, model edge over the ask at least +0.025), V3_0 fires 4,102 times: 2,017 in the 2025 fold, 2,085 in the 2026 fold. The Prong 2 minimums (300 pooled, 100 per fold) are comfortably attainable. No contract finding on population size was needed.

V3_0 graded at the open (paired log-loss against the devigged single-book open):

- Moneyline: -0.0051 plus or minus 0.0025 (z -2.04, n = 10,716). By fold: -0.0062 (2025), -0.0041 (2026). Calibration at the open: ECE 0.0362, slope 1.045, bias -3.62 percentage points.
- Spread: -0.0139 (z -6.41), cover slope against the open +0.24.
- Total: -0.0296 (z -12.45), cover slope against the open -0.02.
- Fires at the open: flat-stake ROI +1.13 percent pooled, date-clustered z 0.52, 95 percent interval [-3.0 percent, +5.6 percent]. Per fold +1.45 percent and +0.82 percent. Quarter-Kelly mean log growth positive in both folds (+0.0047, +0.0048). Mean closing-line value on fires against the devigged close: +0.66 cents per unit probability, 95 percent lower bound +0.51 cents (against the closing ask instead: -1.73 cents).

So the baseline loses to the open head-on, and its selected bets are mildly profitable but nowhere near statistically established. That is the control every increment had to beat.

### Rank 1: the luck-stripped four-factor head

Design, per the ruling: opponent-adjusted four-factor expected points built from the BNK-22 advanced layer, with opponent free-throw percentage replaced by the league average, defensive three-point percentage shrunk toward expectation (the shrink s3 tuned inside the ruling's 0.75 to 0.85 band), and full signal kept on two-point percentage, turnover rate, offensive rebound rate, and free-throw rate. The head's margin is blended with the spine margin at weight w_ff. Both parameters were tuned per fold on the last fit-window season only (the 2024 season for the 2025 fold, the 2025 season for the 2026 fold), with the inner home-court constant fit on the earlier window seasons, so nothing about the test fold leaks into the choice.

Tuning result: 2025 fold picked s3 = 0.85, w_ff = 0.45 (tuning moneyline log-loss 0.5483 against 0.5508 with the head off). 2026 fold picked s3 = 0.75, w_ff = 0.25 (0.5330 against 0.5336). At-open predictions use rating states cut off at the open stamp's own calendar date, strictly before the open existed; the head's trailing rates are causal cumulatives at the same cutoff.

Paired grades against V3_0 (pooled, then by fold):

- At open: moneyline +0.0011 (z 1.98), spread +0.0041 (z 5.84), total +0.0034 (z 6.78).
- At close: moneyline +0.0009 (z 1.51), spread +0.0042 (z 6.02), total +0.0029 (z 5.66).
- Moneyline by fold: at open, 2025 fold -0.0000 (z -0.01), 2026 fold +0.0022 (z 4.38). At close, 2025 fold -0.0004 (z -0.38), 2026 fold +0.0021 (z 4.00). The moneyline gain is a single-fold effect.
- Spread and total gains replicate in both folds at both populations (every fold z between 2.77 and 7.32).
- Rank 1's own fires at the open: 4,075 fires, ROI +2.36 percent pooled at date-clustered z 0.97 (interval [-2.3 percent, +7.1 percent]), quarter-Kelly log growth positive in both folds. Better than V3_0's fires, still not established.
- PICKEM read (games the Torvik closing frame prices within 4.5 points, n = 3,545, the population the ruling's 0.756 reference slope was measured on): V3_0 already sits at slope 0.970 there, because the v2 home-court repair is part of the spine. Rank 1 lifts the slope to 1.041, a gain of +0.070, but PICKEM ECE worsens slightly, 0.0378 to 0.0384, and pooled probability ECE worsens 0.0362 to 0.0382.

Verdict against the Rank 1 bar (at-open moneyline and spread gains of at least +0.0040 at 2.5 standard errors, at-close at least +0.0030 at 2.5 standard errors, both folds, plus the PICKEM slope clause without ECE worsening): FAIL. Spread clears both prongs. Moneyline misses the size bar at both populations and does not replicate across folds. The PICKEM clause fails on its ECE condition.

### The fork: why the build stopped at Rank 1

The ruling allows stacking to continue past a failed Rank 1 only if the increment lands within striking distance with its residual error isolated to the mid-conference-phase bias. That condition was tested directly on the priced population before deciding:

- After Rank 1, the moneyline deficit against the close by phase bucket is: early nonconference -0.0312, late and tournament -0.0172, mid conference -0.0130. The mid-conference bucket is the smallest deficit, not the isolated one. The level bias is -4.32 points in early nonconference, -4.39 in late and tournament, -2.58 in mid conference.
- Rank 1's own paired moneyline change by bucket: early nonconference +0.0028 (z 2.28), mid conference +0.0008 (z 1.17), late and tournament -0.0021 (z -2.30, a significant harm).

The residual error is a broad level problem, worst outside the mid-conference phase. The striking-distance condition is not met, so per section (d) of the ruling the sequence stops. Rank 2 (prior-trust modulator, heteroskedastic game sigma, conference-tier home-court and shrinkage) and Rank 3 (bounded matchup and tempo head for totals) were not built. The spread and total gains from Rank 1 are recorded in the kill ledger as measured effects of a killed increment; under the program's non-resurrection discipline they do not authorize a carve-out model.

### Final contract grade on the best surviving configuration (V3_0)

Prong 1, calibration floor, FAIL on both populations. At close: moneyline ECE 0.0358 against the 0.022 bar, slope 1.049 (inside [0.85, 1.15]), bias -3.58 points against the 1.25 point bar. At open: ECE 0.0362, slope 1.045, bias -3.62 points. Spread and total calibration also fail (at close, spread ECE 0.0784 with slope -0.03, total ECE 0.0981 with slope -0.08). The mid-conference exception never comes into play because the pooled read fails first.

Prong 2, executable gate at the open, FAIL. Paired moneyline against the devigged open is -0.0051, below zero. A descriptive logit blend of the model with the open does reach +0.0057 paired at the top of the allowed weight band (w = 0.35, lower bound +0.0036), and the blend gain rises monotonically toward that band edge; but the weight was not fit strictly before the fold from banked opens (the banked open extraction covers the fold seasons), so this is reported as a descriptive read, not a pass, and the binding profit prong fails regardless: fire ROI +1.13 percent at date-clustered z 0.52 against the bar of +2.0 percent at z 1.65. Quarter-Kelly log growth is positive in both folds, the one sub-prong that passes. Cover slopes against the open are +0.24 (spread) and -0.02 (total) against the +0.50 bar.

Prong 3, closing-line witness and at-close floor, FAIL on the floor. The witness itself is favorable: fires carry +0.66 cents of mean CLV against the devigged close with a positive lower bound. But the at-close paired reads breach the sanity floor on all three markets: moneyline -0.0209 against -0.0100, spread -0.0237 and total -0.0361 against -0.0120.

Master kill switch: fires. Failing Prong 1, Prong 2, or the Prong 3 floor each independently kills the family under RUL-20261202-H; V3_0 fails all three. Verdict: MOD-CBB-GL-v3 is killed, and with it the CBB-GL family for 2026-27 under this ruling. No shard reads were run, per the ruling's pooled-first rule.

## Design decisions and data notes (stated for the record)

- Open cutoff semantics: at-open predictions use team states built from games dated strictly before the Eastern calendar date of that market's own open stamp. A game tipping later the same day as an early-morning open stamp for another game cannot enter the state. This is the strictest reading of "every feature timestamp precedes the open's timestamp" available from date-granular game data.
- Single-book rule: where an event carries opening rows from two books (253 of 11,060 moneyline events), the earliest stamped row is used. That is one book's actual line, never an average or a consensus. No multi-book or mid-price fill assumption appears anywhere in the grade.
- Cost convention at the open: the firing rule compares the model probability to the raw ask (the vig is inside the ask), cost is set to zero beyond that, and ROI settles at the ask's actual decimal odds. This is the ruling's "ask is the price" convention.
- Four-factor priors: the head's trailing factor rates start from league priors shifted by the gap between the advanced layer's league level and the spine's league level, because the two layers' expected-points scales differ slightly (about 1.6 points per team-game). Without the shift the head's margin carries a constant offset that has nothing to do with team quality.
- PICKEM population: the ruling's slope clause references the bucket where v1 measured 0.756. That population is the Torvik closing frame's near-even games, and it is graded on each configuration's own probabilities over the same games.
- Blend caveat: the Prong 2 blend route could not be graded in its strict form because banked opens were extracted for the fold seasons only, leaving no pre-fold open population to fit the blend weight on. Recorded here rather than silently approximated.

## Artifacts

- Code: cbb-gl-v3/src/ (extract_opens.py, snapshots.py, predict.py, predict_fast.py, grade3.py, build_v3.py, verify_v30.py, d3_reads.py, final_grade.py, make_ledger3.py)
- Stage 0: cbb-gl-v3/outputs/stage0_v30.json, preds_v30_close.parquet, openframe_v30_{moneyline,spread,total}.parquet, fires_v30.parquet, opens.parquet, opens_qa.json
- Rank 1: cbb-gl-v3/outputs/rank1.json, tune1.json, preds_rank1_close.parquet, openframe_rank1_{moneyline,spread,total}.parquet, fires_rank1.parquet
- Final grade: cbb-gl-v3/outputs/final_grade.json
- Kill ledger rows: cbb-gl-v3/outputs/kill_ledger_rows.json (5 rows: the Rank 1 increment, the at-open moneyline grade, and the three final at-close market grades)
- Registry: MOD-27 in WORKSTREAMS.md
