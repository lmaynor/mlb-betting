# MOD-PER-v2 (refit of MOD-13): NBA Q1 and 1H period lines

Status: UNVALIDATED, shadow-grade. No edge claimed. Nothing served, wired, or armed.
Research branch only (`research/mod-nba-per-v2`), serving code untouched.

## Verdict

**PARTIAL (point verdict, same class as v1), UNDERPOWERED on 8 of 13 bars, and v2 is
not an improvement on v1.** The two pre-registered changes were rejected by the data:
they left margins unchanged and made totals worse. Keep v1 as the reference. The only
bar that is a clean, decidable pass is Q1 total LL.

The verdict class itself is stable (Q1 total LL passes with its CI wholly above the bar,
and no slice LL bar can plausibly rescue a PASS), so the headline is PARTIAL rather than
"no verdict". What the sample cannot do is settle the margin LL bars, the 1H total LL bar,
the pooled bar, all margin ECE and slope bars, and the total slopes (listed below).

## Data: v1's frames were rebuilt from GCS (no VM needed)

All inputs are on GCS (read-only pulls with the gcloud CLI, `fetch_data.sh`):

| Need | Source |
|---|---|
| `team_game.parquet` (finals, Q3 cumulative, poss) | `desktop-mirror/mod48-inputs/team_game.parquet` (the trunk-extended copy, 11,130 rows) |
| T1 priors (`t1_game_priors`) | rebuilt with the ENGINE-01 stage-2 algorithm from `team_game` only (`code/rebuild_t1.py`) |
| Period scores | hoopR PBP `NBA/hoopr/pbp/play_by_play_{2023..2027}.parquet` |
| Q1/1H prices (witness) | BettingPros library via `bettingpros-library-v1/reader.py` |

Proof that the rebuild is faithful: v1's own `build.py`, run unmodified on the rebuilt
frames (`code/repro_v1.py`), reproduces all 51 graded numeric metrics in v1's
`metrics.json` to a max abs difference of 4.7e-14, and `v1ref` inside v2's pipeline
reproduces them to 8.9e-16 (asserted in code). Only the crosswalk agreement-rate field
differs (denominator also counts 2026-27 games; same 5,150 matched games). The pre-reg
text says "52 metrics"; the correct count is 51.

## What was pre-registered (committed before grading: `PREREGISTRATION.md`, 6e83a563)

Changes (exactly two): C1 recency-weighted fit (half-life 365 days, fixed); C2
intercept-only (slope fixed at 1) calibration on the total over surface. Bars, baseline,
holdout (n = 2,359, games >= 2024-10-01 and < 2026-10-01), verdict rule: unchanged from v1.
Variants graded on the holdout: 3 (v2 = C1+C2, carrying the verdict; diagnostic
ablations c1only, c2only) plus the v1 reference. The verdict is on one pre-designated
variant, so no multiple-testing penalty applies; if one of the ablations were promoted,
k = 3 would apply (Bonferroni, 98.3% CIs).

## Holdout results, v2 (n = 2,359; 95% bootstrap CI over games)

| Bar | Value | CI | Threshold | Result | Decidable? |
|---|---|---|---|---|---|
| Q1 margin LL gain | -0.0022 | [-0.0052, +0.0008] | >= 0.0040 | FAIL | yes (fail) |
| Q1 total LL gain | +0.0134 | [+0.0072, +0.0192] | >= 0.0040 | PASS | yes (pass) |
| 1H margin LL gain | +0.0003 | [-0.0039, +0.0047] | >= 0.0040 | FAIL | no |
| 1H total LL gain | +0.0018 | [-0.0037, +0.0073] | >= 0.0040 | FAIL (v1: pass) | no |
| Pooled LL gain | +0.0033 | [+0.0005, +0.0063] | >= 0.0040 | FAIL (v1: pass) | no |
| Q1 margin ECE | 0.0342 | [0.027, 0.061] | < 0.025 | FAIL | yes (fail) |
| 1H margin ECE | 0.0259 | [0.021, 0.053] | < 0.025 | FAIL | no |
| Q1 total (over) ECE | 0.0475 | [0.037, 0.073] | < 0.025 | FAIL | yes (fail) |
| 1H total (over) ECE | 0.0494 | [0.039, 0.074] | < 0.025 | FAIL | yes (fail) |
| Q1 margin slope | 0.922 | [0.741, 1.140] | [0.90, 1.10] | PASS | no |
| 1H margin slope | 0.844 | [0.709, 0.980] | [0.90, 1.10] | FAIL | no |
| Q1 total slope | 0.661 | [0.139, 1.134] | [0.90, 1.10] | FAIL | no |
| 1H total slope | 0.745 | [0.363, 1.127] | [0.90, 1.10] | FAIL | no |

2 of 13 bars pass at the point estimate (v1: 4 of 13). Undecidable bars (CI straddles the
threshold): 1H margin LL, 1H total LL, pooled LL, 1H margin ECE, all four slopes.

### Versus v1, same games (paired, v1ref = v1 reproduced; positive = v2 better)

| | diff | 95% CI |
|---|---|---|
| Pooled LL | -0.0022 | [-0.0032, -0.0011] |
| Q1 margin | +0.0000 | [-0.0007, +0.0007] |
| 1H margin | -0.0003 | [-0.0010, +0.0003] |
| Q1 total | -0.0044 | [-0.0064, -0.0023] |
| 1H total | -0.0039 | [-0.0064, -0.0017] |

v2 is significantly WORSE than v1 on both totals and indistinguishable on margins.

### Ablations (diagnostic only)

- C1 alone gives the same LL as v2 (C2 does not touch LL). C1 is the entire LL loss.
- C2 alone leaves LL identical to v1 (pooled +0.0055, 4 of 13 bars at the point estimate)
  and moves the total-over slope from 4.09 / 3.65 (v1) to 0.84 / 0.85 with CIs about
  [0.2, 1.4] and [0.3, 1.3]; it cannot be shown to be in or out of the [0.90, 1.10] band.
  Total-over ECE 0.0374 / 0.0298 (v1: 0.0432 / 0.0307), still above the bar.
  Full per-bar tables for every variant are in `outputs/metrics.json`.

## Pre-registered hypotheses, scored

- H1 (stale intercepts drive the margin LL deficit; C1 should help): REFUTED. Margin bias
  barely moves (Q1 +0.0268 to +0.0256; 1H +0.0137 to +0.0121). The slice-margin mean
  error is the same in both holdout seasons (Q1 +0.40 pts in 2024-25 and +0.14 in
  2025-26 for v1; v2 within 0.01), so this is not a simple intercept-drift story. Totals
  got worse: model mean error moves from -0.76 / -0.94 to -1.09 / -1.50 points. The
  recency-weighted total intercept (-26.5 vs -15.8) and slope (0.365 vs 0.320) fit the
  2023-24 season but extrapolate worse to 2024-26 scoring.
- H2 (margin ECE is mostly the noise floor): CONFIRMED. For a perfectly calibrated
  model with these probabilities the expected ECE is 0.024 to 0.026 (95% interval about
  0.013 to 0.039), and P(ECE < 0.025 | perfect calibration) is only 0.45 to 0.56 on all
  four surfaces. The 0.025 bar is a coin flip at n = 2,359 for any model. The Q1 margin
  ECE of 0.034 sits above the null interval's centre but inside its 95% range (0.015 to
  0.038): consistent with mild miscalibration or with noise.
- H3 (1H margin slope is noise-dominated): CONFIRMED. Slope SE is 0.07 to 0.10 on the
  margin surface; the 1H margin CI [0.709, 0.980] is the only slope CI that excludes
  1.0 but it still reaches into the band.
- H4 (the total-over slope 4.09 / 3.65 is a calibration-fit artifact): CONFIRMED for the
  artifact (C2 brings the slope to about 0.85), but the slope is weakly identified
  (SE 0.2 to 1.4 depending on the variant), so the bar cannot be resolved.

## Games v1 never saw (forward check, no bars, n = 159)

Games dated 2026-10-20 to 2026-11-10 (hoopR PBP end), same filters. v2: pooled gain
+0.0067 (95% CI [-0.0052, +0.0178]); Q1 total +0.0209 [-0.0008, +0.0397]; margins
about 0 (Q1 -0.0013, 1H -0.0004). v1: pooled +0.0056. At this n the SE is about 0.006,
so this is a direction check only: it neither confirms nor contradicts the holdout.

## Price witness (not a bar; same BettingPros pull window as v1)

Totals, 2024-25 regular season, consensus closing line, model cover probability vs
devigged market (LL difference model minus market, lower is better; positive means the
market is better):

| Slice | n | v1 reproduced | v2 | v2 minus v1 (95% CI) |
|---|---|---|---|---|
| Q1 total | 689 | +0.0244 (half-aware) / +0.0269 (v1 formula) | +0.0254 / +0.0298 | +0.0010 [-0.0030, +0.0048] |
| 1H total | 680 | +0.0388 / +0.0407 | +0.0455 / +0.0483 | +0.0067 [+0.0027, +0.0110] |

The market beats the model on both totals, v2 is no better than v1, and on 1H it is
worse. Spreads remain UNGRADEABLE-ON-PRICE (single-sided feed with inconsistent line
signs; no price fabricated). v1's published witness figures (Q1 +0.0277, 1H +0.0462, 681 matched 1H games) differ
from the v1 reproduction here by 0.0008 nats on Q1 and 0.0055 nats on 1H (one fewer matched
1H game, one more push). The model side is identical to v1 (same means and sds, checked),
so the difference most likely comes from the price side or the game-to-event crosswalk
(the library may have changed since v1's pull; I could not verify either, so the cause is
unconfirmed).
Comparisons between v1 and v2 use the same pull.

## What this does and does not show

- The proportional-scaling bars are not the test of an edge; the price witness is, and
  both v1 and v2 lose to the market on totals.
- The holdout is not virgin (see PREREGISTRATION section 0); it was already the v1
  holdout, so even a pass would have been weak evidence. The result was a null, so that
  caveat only strengthens the negative reading of the changes.
- Calibration bars (ECE 0.025, slopes in [0.90, 1.10]) are mostly unresolvable at this
  n; do not read their pass or fail as model quality.
- Period labels carry known noise (Q3 cumulative agreement between the NBA feed and the
  PBP is only about 50% exact, about 90% within 2 points; unchanged from v1).

## Files

- `PREREGISTRATION.md`: committed first.
- `code/build_v2.py` (pipeline, variants, grading, CIs, verdict), `code/rebuild_t1.py`
  (T1 priors), `code/repro_v1.py` (v1 reproduction harness), `code/pull_prices.py` and
  `code/witness_v2.py` (price witness), `fetch_data.sh`, `tests/test_build_v2.py`
  (9 offline tests).
- `outputs/metrics.json` (all variants, all bars, CIs, ECE null, paired vs v1),
  `outputs/price_witness.json`, `outputs/repro_v1_compare.json`,
  `outputs/graded_rows_v2.parquet` (2 rows per game, holdout + forward; gitignored by `*.parquet`, regenerated by build_v2.py, so not in the branch).

## Reproduce

```
export OMP_NUM_THREADS=2 PERV2_DATA=<scratch dir>
sh beezy-ops/mod-per-v2/fetch_data.sh          # read-only gcloud pulls
python beezy-ops/mod-per-v2/code/rebuild_t1.py
python beezy-ops/mod-per-v2/code/repro_v1.py   # optional: v1 reproduction check
python beezy-ops/mod-per-v2/code/build_v2.py   # about 75 s
python beezy-ops/mod-per-v2/code/pull_prices.py && python beezy-ops/mod-per-v2/code/witness_v2.py
python -m pytest -q beezy-ops/mod-per-v2/tests
```
