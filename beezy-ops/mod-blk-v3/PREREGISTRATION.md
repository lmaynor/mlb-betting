# MOD-BLK-v3 - Pre-registration (written before any v3 model was fit or graded)

Date: Dec 23, 2026 (repo clock). Branch: research/mod-nba-blk-v3. Status of
everything below: UNVALIDATED, shadow-grade research. Nothing here is served,
wired, or armed. A KILL or an unchanged PARTIAL is a valid deliverable and will
be written up as such.

What I had read when this was written: the v1 and v2 BUILD-REPORTs and code,
the STL-v2 report, the registry rows (MOD-15, MOD-28, MOD-29). I had NOT read
any v3 number. No v3 model had been fit.

## (a) The single hypothesis for why c* fails

v1: c* = 0.11, v2: c* = 0.10 (floor 0.15). v2 showed that a monotone
recalibration of the priced slice (slope 0.748 -> 0.937, ECE 0.0406 -> 0.0196)
does not move c*. Consensus and the v2 model are now both calibrated on the
priced K>=3 slice (slopes 0.926 / 0.937) but the model is less discriminating
(priced log loss 0.6566 vs 0.6449). The blend share is set by that
discrimination gap, not by calibration. STL-v1 had a gap of 0.005 and c* = 0.26;
blocks has a gap of 0.012 and c* = 0.10.

Hypothesis H: the blocks model's per-row probabilities are insufficiently
discriminating on the priced slice (rotation regulars at low lines) for two
reasons that are both about information the model has but does not use, or
could build without a new data bridge:

  (i) one global constant spread shrink (s = 0.765) is applied to every player,
      so the rate of a well-measured regular (200+ prior games, a rim
      protector whose rate is a stable skill) is compressed as hard as a
      20-game player's. The priced slice is exactly the well-measured group.
      This is the same allocation defect STL-v2 repaired (per-player,
      evidence-weighted shrink).
  (ii) the model carries no matchup volume term. v1's own ablation used
      opponent FGA per possession, whose standard deviation across teams was
      0.014 (no signal by construction) and v1 named the fix: a volume
      measure that is pace-inclusive and restricted to the shots that get
      blocked. Opponent two-point attempts per game is such a measure and is
      buildable from the same duck02 tables.

## (b) The (at most two) pre-specified changes

CHANGE 1 - evidence-weighted per-player shrink (structural analog of the
change that fixed the failed bars in MOD-28 STL-v2).
  rate_i = r_pop + s_i * (blk36_mu_i - r_pop),
  s_i = s_max * n_prior_i / (n_prior_i + k),
  n_prior_i = n_prior_games from the priors_v2 snapshot.
  (s_max, k, alpha) fit jointly by Negative Binomial count likelihood on the
  fit window only (game_date < 2024-10-01), same likelihood and same
  alpha_eff construction as v1 (s replaced by s_i). Grid: s_max in
  {0.40, 0.45, ..., 1.00}, k in {0, 3, 6, 10, 15, 25, 40}, alpha in
  {0.02, 0.04, ..., 0.30}, then the same local refinement as v1. k = 0 is the
  nested constant shrink. r_pop, the minutes mixture, the Gauss-Hermite
  integration, the zero-inflation test (adopt only if fit LL gain > 10), the
  per-line OOF Beta calibration (5 game folds, all parameters refit inside each
  fold) are all unchanged from v1.

CHANGE 2 - opponent two-point-attempt volume multiplier.
  z = log( opp_fga2_pg / league_fga2_pg ), where opp_fga2_pg is the
  opponent team's mean field-goal two-point attempts per team-game over
  strictly prior games (cumulative sum minus the current game), shrunk toward
  the fit-window league mean with a prior weight of 15 games
  ((sum + 15 * league) / (n + 15)). rate is multiplied by exp(gamma * z);
  gamma is fit on the fit window only by the same count likelihood with the
  Change-1 parameters fixed (grid -1.5 .. 1.5 step 0.1, refine step 0.02).
  Shipped regardless of the holdout outcome: NO holdout-based adoption rule.
  (v1 adopted its context term by a holdout paired test; v3 does not, so the
  holdout is never used to choose structure.)

NOT in v3 (deliberately): rim/jumper channel split and lone-big anchor (need
a new id bridge / injury inputs, a data build, not a refit); per-bucket blend
weights or logit pooling (change the witness definition); any third
calibration stage; any new feature found after reading results.

Carried forward unchanged from v2 (not a new change, disclosed): the shipped
PRICED probability for the blend witness is the v2 recipe, i.e. a stage-2
logit-linear Beta per event-equivalent line bucket fit on fit-window K>=3
priced rows only, applied to v3's stage-1 (population-calibrated)
probability. Population bars are graded on the stage-1 probability, as in v2.
The blend witness is also reported on the stage-1 probability (v1 protocol) as
a sensitivity; the headline blend number is the stage-2 form, because v2 was
the incumbent best form.

## (c) Bars (unchanged from v1 and v2; not moveable)

Holdout: game_date >= 2024-10-01, expected minutes >= 20 for the population
frame; priced frame exactly as the v1 code (priced rows joined and
outcome-validated, holdout by date, blend on K>=3 rows).

| bar | threshold |
|---|---|
| ECE (pooled population, equal-mass 10 bins) | < 0.028 |
| calibration slope (pooled population) | in [0.85, 1.15] |
| bias (pooled population, mean predicted - realized) | absolute value < 1.25pp |
| dispersion audit IQR(p at line 0.5) | >= 0.16 |
| blend witness: p(c) = (1-c)*consensus + c*model, c grid step 0.01, game/event-cluster bootstrap B = 1000 | c* >= 0.15 AND P(c*>0) >= 0.90 AND n >= 500 |

Verdict rule (as in v1/v2): PASS = all five; PARTIAL = probability bars pass,
blend fails (or vice versa); KILL = both groups fail. If the four probability
bars pass and c* is within the v1/v2 range (0.10 to 0.12) the verdict is an
unchanged PARTIAL and will be reported as such.

## (d) Number of variants

Graded model variants: 3.
  V_A  = Change 1 only
  V_B  = Change 2 only
  V_AB = Change 1 + Change 2  <- the DESIGNATED shipped candidate, named now.
V_A and V_B exist only to decompose V_AB (as STL-v2 printed a static column);
the verdict is V_AB's and is not chosen after the fact. Controls (not
variants): v1 form re-run in-run on the same rows, and the v2 stage-2 recipe
on v1 form, to prove the rebuilt data reproduces the incumbent (expected
c* near 0.10 to 0.11). Sensitivities already named above (stage-1 witness) are
computed, not shipped. If any other variant is run it will be listed in the
report with a multiple-testing penalty: a Bonferroni-style requirement that
the winning c* clear the bar on a bootstrap lower percentile adjusted for the
number of variants run (alpha 0.05 / n_variants on the P(c*>0) criterion), and
the report will say it was not pre-registered.

## Data note (pre-declared)

The v1/v2 banked frames live on a dev VM that is not on this machine. They are
being REBUILT from GCS (bucket concrete-crow-445205-m4-mlb-data): duck02
player_game_repaired and team_game from desktop-mirror/mod48-inputs/, the
priors-v2 / T1 / T2 trunk tables re-derived with the repo's own stage code
(trunk-forward-extension/work/stages), and the blocks price frame re-extracted
from the BettingPros library (Odds/bettingpros_nba/blocks/) with the repo's
extract_bp.py logic. The trunk is the OPS-40 EXTENDED one (includes the
2026-27 season to Dec 1, 2026), as in the STL-v2 build, so the holdout
population is larger than v1's 34,035. Every comparison to v1/v2 is made
against v1/v2 forms re-run in-run on the identical rebuilt rows. If the in-run
controls do not reproduce v1 (c* outside 0.08 to 0.14 or population bars
off), that will be stated and the verdict labeled accordingly.
