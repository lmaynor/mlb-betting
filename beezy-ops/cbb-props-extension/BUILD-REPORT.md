# CBB props extension (assists, threes made, steals, blocks): BUILD REPORT

Built Dec 23, 2026. Lane: `beezy-ops/cbb-props-extension/` on branch `research/mod-cbb-props-extension`. Everything is UNVALIDATED.
Shadow research only: nothing served, wired, deployed, or written to GCS. Documents: DATA-AUDIT.md (what exists),
PREREGISTRATION.md (bars, variants, addendum 1), this report. Metrics: `outputs/metrics_<stat>.json` (registered),
`outputs/metrics_E1_<stat>.json` (exploratory).

## Verdicts up top

| Stat | Price source | Registered verdict | Why |
|---|---|---|---|
| Assists | Action Network (AN) consensus, 2024-11 to 2026-12, n = 7,406 close player-games | **KILL** (Tier-2) | bias -14.4pp (bar 1.25), ECE 0.144 (bar 0.030), slope 0.56 (bar 0.85-1.15); blend uplift LB > 0 only for w <= 0.25 |
| Threes made | AN consensus, n = 6,813 | **KILL** (Tier-2) | bias -10.5pp, ECE 0.105, slope 0.67; blend uplift LB > 0 at all six weights (only the three calibration prongs fail) |
| Steals | none (UNGRADEABLE) | **PROBABILITY-ONLY PASS, price bar UNGRADEABLE** (weak, caveated) | pooled ECE 0.0129, slope 0.954, bias -0.04pp, flat-prior LL gain +0.0047 (LB +0.0036); within-line slopes and IQR are weak (below) |
| Blocks | none (UNGRADEABLE) | **PROBABILITY-ONLY PASS, price bar UNGRADEABLE** | pooled ECE 0.0129, slope 0.932, bias +0.03pp, flat-prior LL gain +0.0307 (LB +0.0295) |

A probability-only pass is a calibration and accuracy result, not an edge. No edge is claimed for any stat; no
forward CLV exists. Assists/threes are dead on the registered design; the failure is a calibration-population
mismatch (diagnosed below), not evidence the information is absent (blend uplift is positive), but fixing it is a
new variant that this run does not get to count.

## Data (see DATA-AUDIT.md)

BNK-24's claim holds for the BettingPros library but the bank is not empty: Action Network NCAAB props carry two-sided
assists (52,242 rows) and threes (47,961 rows) from 2024-11-04 to 2026-12-22. No steals or blocks price history exists
anywhere (BP forward capture started 2026-12-17). Outcomes rebuilt locally from the public sportsdataverse release files
(1,077,388 player-games through 2026-12-22; not in GCS). AN consensus close tracks the BP consensus close on points
(8,959 joined, same line 76%, mean fair-p difference +0.12pp, MAE 1.0pp where lines match).

## Model and method (frozen before running; see PREREGISTRATION.md)

MOD-23 v1 skeleton: expected minutes x per-minute rate x game pace, NegBin (dispersion r: assists 5.01, threes 3.89,
steals 6.37, blocks 3.27, fit on 2021-22/2022-23) with DNP zero mass; variants A (no opponent term) and B (one
opponent-context ratio), A/B chosen on the 2023-24 outcome-only grid: B won for assists only (paired gain +0.0011, LB +0.0006);
A for threes, steals, blocks. Platt calibration on the outcome-only rung grid of prior seasons. Test folds 2024-25,
2025-26, 2026-27 (YTD). Registered variants: 8 (2 per stat); exploratory E1 adds 4 (total 12). All lower bounds: 1.25th
percentile (registered, 400 draws) or 0.4th percentile (E1, 1,000 draws), cluster bootstrap.

## Registered Tier-2 grade (assists, threes), AN consensus close main line, folds pooled

| | n | model LL | consensus LL | standalone gain (LB) | ECE (< 0.030) | slope (0.85-1.15) | bias pp (< 1.25) | blend uplift LB>0 at w=.15/.20/.25/.30/.35/.40 | label |
|---|---|---|---|---|---|---|---|---|---|
| Assists (B) | 7,406 | 0.7337 | 0.6796 | -0.0541 (-0.0656) | 0.1437 | 0.562 | -14.37 (95% -15.5 to -13.0) | Y Y Y N N N | KILL |
| Threes (A) | 6,813 | 0.6977 | 0.6686 | -0.0291 (-0.0387) | 0.1054 | 0.669 | -10.54 (95% -11.8 to -9.2) | Y Y Y Y Y Y | KILL |

Per fold (n / bias pp / slope): assists 1,749 / -11.4 / 0.55, 4,048 / -15.2 / 0.63, 1,609 / -15.6 / 0.45; threes 1,648 / -7.5 / 0.65,
3,670 / -11.6 / 0.71, 1,495 / -11.3 / 0.62. Consensus reference on the same rows: bias +3.0pp (assists), +4.1pp (threes),
slope 0.97 and 0.88, ECE 0.030 and 0.042. Bias is the same sign and size in every fold, so not fold noise.

Diagnosis (measured, descriptive): the registered grid carries DNP rows as y = 0 (MOD-23 convention) and 29.0% of its
player-games with expected minutes >= 15 are DNP, against 0.4% in the priced population, with model DNP mass at only 9.5%
there. The Platt layer deflates all probabilities for absences that do not exist in priced rows. Raw model mean on the priced rows
is right (assists mean mu_A 2.65 vs realized 2.63) but the raw probability is still low by 5.5pp (the B opponent ratio is
0.93 on average in AN-priced games) and the raw slope is only 0.53: near the median line the model is overconfident
relative to the market, and a pool of five rungs around the player's mean (slope ~1 overall) does not capture that.

## Exploratory E1 (conditional on playing; 12 variants counted, 0.4th-percentile bounds; cannot overturn the registered label)

| | n | ECE | slope | bias pp (95% interval) | standalone gain (LB) | blend LB>0 at w=.15..0.40 | label |
|---|---|---|---|---|---|---|---|
| Assists | 7,376 | 0.0472 | 0.576 | -4.69 (-5.9 to -3.4) | -0.0118 (-0.0200) | Y Y Y Y Y Y (w=.40: +0.00008) | EXPLORATORY KILL |
| Threes | 6,786 | 0.0373 | 0.713 | -2.71 (-3.9 to -1.5) | -0.0046 (-0.0117) | Y Y Y Y Y Y | EXPLORATORY KILL |

Smaller bias, still failing all three calibration prongs; the model remains overconfident at market lines (slope 0.58 and 0.71),
and trails the consensus standalone. The blend uplift is real and positive at every weight in E1 (assists w=0.30 +0.0031,
threes w=0.40 +0.0036), so the model carries some information the AN consensus does not, but a Tier-2 pass requires
calibration first. Next step (NOT run: it would be variant 13+, and a calibration pool of priced main lines exists only
for 2025-26 and 2026-27): calibrate on prior priced main-line rows as MOD-23 v1 did.

## Executable grade vs the open (descriptive, registered rule: calibrated p minus open fair p + 0.01 >= 0.025)

| | fires (over/under) | ROI at registered cost (fair + 1pp) | ROI at the QUOTED open price (vig in) | blanket "every under" at quoted price | blanket "every over" at quoted |
|---|---|---|---|---|---|
| Assists registered | 52 / 9,083 of 9,475 | under +2.5% (LB +0.2%); both +2.6% | under -2.2% (CI -4.5% to -0.2%); both -2.1% | -2.4% | -10.9% |
| Threes registered | 85 / 7,979 of 8,579 | under +4.8% (LB +2.1%); both +4.8% | under -0.1% (CI -2.7% to +1.7%) | -0.1% | -12.6% |
| Assists E1 | 991 / 5,823 of 9,383 | both +3.5% (LB -0.3%) | both -1.5% (CI -5.2% to +1.8%) | -3.3% | -10.0% |
| Threes E1 | 771 / 5,460 of 8,492 | both +4.6% (LB +1.1%) | both -0.7% (CI -3.9% to +2.5%) | -1.1% | -11.7% |

NOT AN EDGE: the registered cost rule (1pp over fair) is far more generous than the AN open pairs, whose hold averages
6-9%; at the quoted price every fire set loses or breaks even. The model fires on almost every under because the miscalibrated
probabilities are low; the "ROI" at fair + 1pp equals the market-wide under effect (overs hit about 3 to 4pp less than the fair price on the
DNP = under convention; blanket unders beat fair + 1pp by +2.3% and +4.7%), not model skill. Do not read the +2.5% and +4.8% as signals.

## Probability-only grade (outcome-only rung grid, test folds pooled; registered bars ECE < 0.028, slope 0.85-1.15, |bias| < 1.25pp, flat-prior gain LB > 0)

| | n rows (player-games) | ECE | slope | bias pp (95%) | LL model / flat | paired gain (LB) | IQR p at median line, model vs flat | label |
|---|---|---|---|---|---|---|---|---|
| Blocks (A) | 1,036,646 | 0.0129 | 0.932 | +0.03 (-0.04, +0.10) | 0.2118 / 0.2425 | +0.0307 (+0.0295) | 0.035 vs 0.024 (line 1.5) | PASS |
| Steals (A) | 1,258,746 | 0.0129 | 0.954 | -0.04 (-0.12, +0.03) | 0.3154 / 0.3200 | +0.0047 (+0.0036) | 0.100 vs 0.068 (line 1.5) | PASS |
| Assists (B), secondary | 1,389,953 | 0.0061 | 0.951 | +0.10 | 0.4267 / 0.4694 | +0.0427 (+0.0410) | 0.128 vs 0.071 (line 2.5) | pass (not the headline: priced KILL stands) |
| Threes (A), secondary | 1,272,073 | 0.0167 | 0.946 | -0.09 | 0.3327 / 0.3754 | +0.0428 (+0.0414) | 0.156 vs 0.067 (line 1.5) | pass |

Caveats that matter (read before using any of these):
1. The registered grid is 29% DNP rows. Those structural zeros flatter pooled discrimination. The E1 (played-only) version of
   steals and blocks also passes the pooled bars (blocks ECE 0.0098, slope 0.943, bias +0.07, gain +0.0412; steals ECE 0.0070,
   slope 0.965, bias +0.04, gain +0.0036 with LB +0.0020) but steals discrimination is thin.
2. Pooled bars hide per-line misfit. Played-only per-line slopes: steals 0.58 (line 0.5), 0.77, 0.78, 0.81; blocks 0.72 (line 0.5),
   then 1.01, 1.01, 0.98. Per-line bias is large at the top rungs (blocks 4.5+: +4.0pp and above; steals 4.5+: +3.8pp and above; low n there).
   Steals is a PASS on the bars as registered and a weak, over-steep model in practice (gain +0.0047 LL, IQR 0.10).
3. Assists and threes grid per-line bias in the registered run: assists line 0.5 +6.3pp, lines 2.5-5.5 -1.7 to -3.6pp; threes line 0.5
   +3.7pp. The pooled slope pass is a mixture effect.
4. Fold 2026-27 (YTD, 47 days) has slopes 0.80 to 0.90 on several stats (blocks 0.798, assists 0.829): partial-season, small.

## Variants and multiple testing

Registered: 8 candidates (A and B for 4 stats), 4 selected on the dev split before test, test touched once per stat.
Exploratory: 4 (E1 for each stat). Total 12; E1 bounds carry a Bonferroni-12 penalty (0.4th percentile, 1,000 draws); no verdict
depends on a bound that fails under the penalty. One implementation bug was fixed and the pipeline rerun before any number was final
(NaN features on DNP rows dropped them from the grid): a rerun, not a variant. The first run's numbers were looked at (they showed
the same ast/fg3m failure); disclosed here and in the addendum. I looked at the consensus bias (hit rate vs fair price) and AN counts before
registering; the descriptive checks are listed in PREREGISTRATION.md.

## What I could not verify

- AN consensus quote timing and constituents (scraped after the fact; treated as the close). One aggregated quote, no K>=3 flag.
- The BestBook CBB prop tape BNK-24 cites (desktop, Dec 2): not in the bucket; not checked.
- BNK-24's frames and MOD-06 player logs live on another machine (/home/hatch/workspace/beezy): not reachable; outcomes were rebuilt
  from the same public source (new rows through Dec 22), so the player-game count differs from the earlier bank by design.
- That a bucket-wide search found no further CBB steals/blocks/assist/threes history: I listed the named prefixes, not every object.
- All numbers above are from my own runs on this laptop; nothing is from an external agent.

## Files

code/ fetch_raw.py, fetch_inputs.sh, concat_an.py, build_data.py, model_lib.py, build_model.py, crosscheck_an_vs_bp.py;
tests/test_cbb_props_extension.py (9 offline tests, synthetic data); outputs/ metrics JSON, priced prediction parquets (close, registered and E1),
match and cross-check reports, SHA256SUMS of the raw release files.

## Reproduce

    S=<scratch>; python code/fetch_raw.py $S/raw; sh code/fetch_inputs.sh $S; python code/concat_an.py $S
    export CBBEXT_RAW=$S/raw CBBEXT_AN=$S CBBEXT_WORK=$S/work CBBEXT_OUT=$S/out OMP_NUM_THREADS=2
    python code/build_data.py
    CBBEXT_MODE=reg python code/build_model.py blk stl ast fg3m      # registered
    CBBEXT_MODE=E1  python code/build_model.py blk stl ast fg3m      # exploratory
    BP points cross-check: CBBEXT_BPPTS=$S/bp/pts python code/crosscheck_an_vs_bp.py
    pytest beezy-ops/cbb-props-extension/tests
