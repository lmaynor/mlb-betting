# MOD-BLK-v3 - Build Report (research, shadow-grade, UNVALIDATED)

Built Dec 23, 2026. Branch research/mod-nba-blk-v3. Pre-registration:
`PREREGISTRATION.md` (committed before any v3 model was fit). Code in `code/`,
tests in `tests/`, outputs in `outputs/`. Nothing served, wired, or deployed;
GCS was read-only. No edge is claimed.

## Verdict up top

**PARTIAL, unchanged. c* = 0.11 (P = 0.993, n = 14,638) against the 0.15 floor.
The four probability bars pass. Neither pre-registered change moved the blend
weight to the bar.** The designated shipped variant (AB) is within noise of v2
(c* 0.10) and v1 (0.11). This is the third refit of the family with the same
answer, and it leaves the information-bound reading of v2 intact: the lever
that fixed STL-v2 does not exist in blocks, and a pace-inclusive opponent
two-point-volume term, the best matchup variable buildable without a new data
bridge, adds almost nothing.

## Data: rebuilt from GCS, reproduces v1/v2

The v1/v2 frames are on a dev VM. They were rebuilt (no substitution, no
fabrication):

- duck02 `player_game_repaired.parquet` (119,217 rows) and `team_game.parquet`
  (11,130): `gs://.../desktop-mirror/mod48-inputs/`.
- priors v2 / T1 / T2 trunk tables: re-derived with the repo's own stage code
  (`trunk-forward-extension/work/stages/stage1-3`), only path constants patched,
  VM-only SHA receipt check disabled (`code/rebuild_trunk.py`).
- blocks closing-price frame: re-extracted from the BettingPros library
  (`Odds/bettingpros_nba/blocks/`, 1,449 daily files) with the repo's
  `extract_bp.py` functions imported unchanged (`code/build_price_frame.py`).

Reproduction evidence (all asserted by me, from my own run):

| quantity | v1/v2 published | rebuilt |
|---|---|---|
| frame: library rows / close rows / player-games / rungs / joined / K>=3 rungs | 922,521 / 769,572 / 76,441 / 78,110 / 63,607 / 44,397 | identical, every one |
| r_pop, fit rows, fitted (s, alpha) | 0.7388, 55,665, 0.765 / 0.075 | identical |
| priced join (outcome-validated) | 64,602 | 64,602 (99.4%), K>=3 holdout n 14,638 |
| v1 witness (CTRL, stage 1) | c* 0.11, LL model 0.66128, cons 0.64494, blend 0.64471 | c* 0.11, 0.66127, 0.64494, 0.64471 |
| v2 witness (CTRL, stage 2) | c* 0.10, model LL 0.65662, slope 0.937, bias -1.44pp | c* 0.10, 0.65662, 0.937, -1.44pp |

The 6e-6 model-LL difference at stage 1 comes from the random game-fold
assignment of the OOF Beta. One disclosed difference: the trunk is the
OPS-40 extended one (2026-27 to Dec 1), as in the STL-v2 build, so the
POPULATION holdout is 38,022 player-games (v1: 34,035). The priced frame ends
2026-06-30, so the priced sets are identical to v1/v2. The T2 table could not
be byte-checked against the VM (the mirrored `t2_new_*` files are a different
lane's variant: w_competitive and sd_comp match to 1e-15, mu_comp does not),
but the controls above reproduce v1 and v2 end to end through T2.

## Bars (V_AB, designated; holdout >= 2024-10-01, expected minutes >= 20, population n = 38,022)

| bar | threshold | v1 (published) | CTRL (v1 form, re-run) | V_AB | result |
|---|---|---|---|---|---|
| ECE (pooled) | < 0.028 | 0.0025 | 0.0024 | 0.0036 | PASS |
| slope (pooled) | [0.85, 1.15] | 0.997 | 0.989 | 0.987 | PASS |
| bias (pooled) | abs < 1.25pp | -0.04pp | -0.02pp | -0.23pp | PASS |
| dispersion IQR(p at L=0.5) | >= 0.16 | 0.233 | 0.236 | 0.234 | PASS |
| blend witness (K>=3, n = 14,638, stage-2 form) | c* >= 0.15, P >= 0.90, n >= 500 | c* 0.11 | c* 0.10 (v2 form) | **c* 0.11, P 0.993** | **FAIL** |

Per-season population bias for AB: -0.06 / -0.42 / -0.19pp (2024-25,
2025-26, 2026-27 to date); CTRL +0.08 / -0.15 / +0.17pp. The context term
cost about 0.2pp of population level, inside the bar.

## Decomposition (three variants, one control)

| form | s_max, k | gamma | pop LL | priced K>=3 LL (stage 2) | witness c* (stage 1 / stage 2) | P(c*>0) stage 2 |
|---|---|---|---|---|---|---|
| CTRL (v1) | 0.765, 0 | 0 | 0.3476 | 0.65662 | 0.11 / 0.10 | 0.972 |
| A (Change 1) | 0.765, 0 | 0 | 0.3476 | 0.65662 | 0.11 / 0.10 | 0.968 |
| B (Change 2) | 0.765, 0 | 1.04 | 0.3475 | 0.65635 | 0.12 / 0.11 | 0.993 |
| AB (shipped) | 0.765, 0 | 1.04 | 0.3475 | 0.65635 | 0.12 / 0.11 | 0.993 |

Consensus K>=3 LL 0.64494; the model-vs-consensus gap moved from 0.0117 to
0.0114. Bootstrap 5th percentile of c* for AB stage 2: 0.04.

- **Change 1 (evidence-weighted shrink) selected no evidence weighting.** On
  the full fit window the pre-registered grid (which nests the constant form)
  chose k = 0, s_max = 0.765, alpha = 0.075, exactly v1's fit; fit-LL gain
  +0.0. Two of the five out-of-fold refits chose k = 3 (s_max 0.835 / 0.845),
  which is why A differs from CTRL by -0.000006 pooled LL (paired, SE 0.000005)
  and nothing else. STL-v2's lever (+12.7 fit LL points for the differentiated
  form) is absent in blocks. Hypothesis (i) is not supported: constant
  compression of well-measured regulars is not what limits the model.
- **Change 2 (opponent 2PA volume) is real on the fit window and nearly inert
  out of time.** gamma = 1.04, fit LL gain +42.9 over 55,665 rows (z sd across
  teams is 0.055, about 5.7 percent of rate, versus 1.4 percent for v1's
  FGA-per-possession variable). Holdout population paired pooled LL: B - CTRL
  -0.00009 +/- 0.00011; AB - CTRL -0.00010 +/- 0.00011 (n.s.). Priced K>=3
  model LL 0.65662 -> 0.65635. c* 0.10 -> 0.11. Priced bias widened from
  -1.44pp to -1.71pp. Hypothesis (ii) is supported in direction and rejected
  in size: the variable carries a little matchup information and it is not
  enough to bridge a 0.011 log-loss gap to consensus.

Kill ledger (AB stage 2 vs flat prior, K>=3 holdout): baseline LL 0.75781,
treatment 0.65635, paired diff -0.1015 +/- 0.0045, priced slope 0.035 -> 0.939
(v2: 0.65662, -0.1012, 0.937). Verdict field: PARTIAL.

## Multiple testing

Variants graded: 3 (A, B, AB) plus the control, as pre-registered; no extra
variants were run and no thresholds, grids or adoption rules were changed after
seeing results. The verdict is the designated AB's. Because no variant (and no
stage form) reached c* = 0.15, selecting among them could not change the
verdict, so no penalty adjustment applies to the headline. The one
within-family comparison that looks like movement (c* 0.10 -> 0.11, P 0.972 ->
0.993) is far below the bar and inside the 0.10 to 0.12 band v2 already showed
for its own sensitivities; it should not be read as an improvement in weight.

## What this adds to the record

1. Information-bound reading confirmed a third time. Calibration (v2), a
   structurally different shrink (v3 Change 1) and a matchup-volume term (v3
   Change 2) each leave c* in 0.10 to 0.12.
2. Do not spend another refit on the same family without new information. The
   named routes (rim vs jumper channel split via an ESPN-to-NBA id bridge; the
   lone-big anchor from lineup and injury inputs) are data builds. The ESPN
   pbp and shot data under `NBA/shots/` and `NBA/pbp/` in GCS are the likely
   source; not tested here.
3. Operational stance unchanged from v2: shadow blend witness at about
   0.10 to 0.12, not 0.15; population-side use passes every probability bar;
   any execution use stays gated by the Dec 15 liquidity read.

## Not verified / limits

- The rebuilt T2 could not be compared byte for byte with the VM's T2; the
  end-to-end controls (v1 and v2 numbers reproduced) are the evidence.
- The graded priced parquet was not committed (`*.parquet` is gitignored in
  beezy-ops); it regenerates with the command below.
- The sample is one holdout (2024-10 to 2026-06 priced). Numbers are not
  forward evidence of anything.

## Reproduce

```
export OMP_NUM_THREADS=2
BKT=gs://concrete-crow-445205-m4-mlb-data
W=$SCRATCH   # any work dir
mkdir -p $W/m48 $W/bp_blocks $W/trunk/refit-program/duck02 $W/trunk/engine-build/tables $W/frame
gcloud storage cp "$BKT/desktop-mirror/mod48-inputs/*" $W/m48/
gcloud storage cp -r "$BKT/Odds/bettingpros_nba/blocks/*" $W/bp_blocks/
cp $W/m48/player_game_repaired.parquet $W/trunk/refit-program/duck02/
cp $W/m48/team_game.parquet $W/trunk/engine-build/tables/
cd beezy-ops/mod-blk-v3/code   # venv: pandas 2.3.3, numpy<2.4, scipy, scikit-learn, duckdb, pyarrow
python rebuild_trunk.py $W/trunk
python build_price_frame.py $W/bp_blocks $W/m48/player_game_repaired.parquet \
    $W/m48/team_game.parquet $W/m48/team_map.parquet $W/frame
python build.py $W/trunk/engine-build/tables $W/m48/player_game_repaired.parquet \
    $W/frame/nba_prices_blocks.parquet $W/out
python -m pytest -q ../tests
```

About 6 minutes of build.py plus the one-off trunk rebuild; peak RSS 435 MB.
