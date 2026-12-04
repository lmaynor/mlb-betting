# ENGINE-01 BUILD REPORT — NBA shared trunk (T1 + T2 + priors v2)

Built Dec 1–2, 2026 (owner order: the Dec 2–4 engine window pulled
forward overnight). Home: `~/workspace/beezy/engine-build/`
(code/, tables/, outputs/). All training inputs are the DUCK-02
repaired tables; the duck01 tables and the raw archive were never read
as training inputs.

## Verdict in one paragraph

The trunk is built and the contract validator passes on every check.
Priors v2 (the per-player sequential state) beat both baselines on
every stat on the engine's own holdout. The T2 minutes mixture beat the
priors-only distribution on holdout minutes and its threshold
probabilities are calibrated (slopes 1.03 and 1.06). T1's margin, pace,
team-total, blowout and OT outputs all beat their stated baselines. One
clean failure: the M16 per-game sigma head loses to the plain global
sigma on holdout margin log score, so the global sigma is the shipped
number and the head ships only as a record column. The WP state-feature
test (M12) is reported in its own section below.

## Training inputs and provenance (M13(1) refuse-to-fit)

SHA-256 receipts were recorded before any fit and are re-verified at
the start of every stage and by the validator; a mismatch hard-fails
the run. File: `~/workspace/beezy/engine-build/receipts.json`.

| input | sha256 |
|---|---|
| player_game_repaired.parquet | 92bc327c32ebc1389f4a30e5b2b5e95f96f12a762719cc5cb172b0501dc26688 |
| lineup_stint_repaired.parquet | ef6eccc30fbc7e232df339ecbaf12c9a526a5decd3a5f53be9359097e4adb26b |
| repair_log.parquet | d901e605252bd9a5713b6380f64cd4d9ae19c50a463c92bbee72fc136c6e08c4 |
| quarantine.parquet (duck02) | 4306264e26b01088c8b66523c1a7b5be042a59e56231d11d46cf2e6019241280 |

One metadata exception, declared in receipts.json: `games.parquet`
(the WP lane's game index) is read only for game_date and home_team_id;
its finals were cross-checked against player_game point sums (80 of
10,510 team-games differ, each by exactly 1.0 point, a known feed quirk
class; player_game sums are the training truth because DUCK-02
reconciled them exactly to the events archive). Exposure is
coalesce(minutes_official, minutes): official box minutes for 98.15% of
player-games, corrected possession-clock minutes for the rest.

Split discipline: fit window = game_date before 2024-10-01 (2022-23 +
2023-24), holdout = 2024-25 + 2025-26. The archive's own split label
marks 2024-25 as "train"; the brief's stricter discipline was followed
instead. Universe: 5,255 games, 112,345 player-games, 877 players,
30 teams. The 2026-27 games in the source metadata are not in DUCK-02
and were not touched.

## Quarantine manifest (Stage 0 waiver enforcement)

`~/workspace/beezy/engine-build/tables/quarantine_manifest.parquet` —
**25 rows**. Definition, reproducing RUL-20261202 exactly: 2025-26
playoff games whose possession-weighted lineup resolution in the
repaired stint table is below 1.0. The slice is cleanly bimodal: the 25
games sit below 1.0, the other 60 slice games sit at exactly 1.00000,
and the slice aggregate is 0.92878880, the ruling's 92.88%. These games
are excluded from every lineup-dependent fit in this lane (they fall in
the holdout era, so the exclusion binds on grading slices and on any
future in-window refit) and are flagged on T2 output rows (570
player-games carry in_quarantine = true).

## Trunk contract validator — ALL PASS

`code/trunk_contract_check.py`, results in
`outputs/validator_results.json`. 21 checks, all pass:

- receipt hashes match; schemas/dtypes of all four shipped tables;
- regime probabilities sum to 1 per team-game in T1 and T2 (max
  deviation 2.2e-16);
- regime-conditional minutes conservation per team-game: competitive,
  blowout and foul component means sum to exactly 240.0, OT means to
  the T1 OT regime total (max deviation 0.0000 on the means);
- zero NaNs in all required columns; typed rejections counted (T1: 4
  rows = the 2 opening-night games with no prior league history, both
  teams; they carry league base rates plus reject_reason
  NO_PRIOR_LEAGUE_HISTORY, the model's defined prior behavior, flagged
  rather than silently filled per M13(4); T2: 0);
- pre-tip monotonicity: priors v2 last_update_date is strictly before
  game_date (or null for a player's first games) on all 112,345
  snapshots; T1 asof_date strictly before game_date on all 10,482 dated
  rows;
- quarantine manifest = 25 rows, all 2025-26 playoffs, and T2 flags
  exactly those games;
- consumer dry-runs: a 15-point Gauss-Hermite quadrature consumer over
  the T2 mixture returns threshold probabilities in [0,1] and monotone
  in the line on a 2,000-row sample; the Monte Carlo consumer
  (minutes_sampler) ran 50 games x 4,000 draws in float32 with max
  per-draw team-sum deviation 0.0001 minutes from the allowed totals
  {240, 265, 290}; a Stage-1-style harness consumer joins priors v2 to
  realized outcomes on all 112,345 rows with no NaNs.

## Priors v2 (M8) — earns its place

Closed-form diagonal Kalman state per player, updated game by game:
per-36 rates for pts, ast (ast_official where present), reb, fgm3, stl,
blk, tov, pf, plus a minutes state. Population priors come from the fit
window; the state's variance grows with layoff length (prior variance
per 365 days, capped at population variance). Every snapshot is the
PRE-GAME state. Tables: `tables/priors_v2_snapshots.parquet` (112,345
rows), `tables/priors_v2_final.parquet` (877 players).

One estimator correction, documented in the code: the first run scaled
observation noise by the MEDIAN of squared residuals, a biased variance
estimator (the median of a chi-square-1 scaled variable is about 0.455x
its mean), which understated noise about 2.2x and made the filter chase
noise; priors v2 lost to both baselines on every rate stat in that run.
The estimator was corrected to a winsorized mean (99th percentile cap)
using fit-window quantities only. That is an estimator fix, not holdout
tuning.

Final holdout grades (game_date on/after 2024-10-01, players with at
least one prior game; rates on 47,452 rows with exposure at least 10
minutes, minutes on 56,410 rows; Gaussian log score, higher is better):

| stat | priors v2 | static prior | EWM8 |
|---|---|---|---|
| pts | -3.451 | -3.595 | -3.578 |
| ast | -2.348 | -2.519 | -2.496 |
| reb | -2.624 | -2.795 | -2.787 |
| fgm3 | -1.992 | -2.094 | -2.087 |
| stl | -1.767 | -1.811 | -1.821 |
| blk | -1.527 | -1.638 | -1.638 |
| tov | -1.984 | -2.068 | -2.073 |
| pf | -2.153 | -2.256 | -2.268 |
| minutes | -3.325 | -3.734 | -3.636 |

Priors v2 beat BOTH baselines on every stat. This is exactly the
between-row shrinkage the Stage-1 diagnosis called for: the per-player
posterior variance is the shrinkage strength, per player and per stat.
The Dec 7–8 refits still owe the Stage-1 harness rerun as their own
confirmation; on the engine's holdout, M8 is confirmed.

## T1 — game priors (pace, team totals, margin, blowout, OT)

Walk-forward team ratings: exponentially weighted offensive/defensive
points-per-possession and pace, shrunk toward the expanding league
mean (K = 6 games-equivalent). Every game on a date is predicted before
any of that date's results update state; strictly prior dates only.
Table: `tables/t1_game_priors.parquet` (10,510 team-game rows).

M6 (recency weighting, choose-then-confirm): halflife 25 games was
CHOSEN on Oct 2023 to mid-Jan 2024 (log score -3.8847, best of 10 / 25 /
60 / equal weights) and CONFIRMED on the disjoint later window mid-Jan
to May 2024 (-3.9085 vs -3.9273 for equal weights). The chosen value
was never tuned on the reported holdout. Home-court advantage fitted at
2.51 points; global margin sigma 13.72; total sigma 11.78.

Holdout grades (2,629 games):

- Margin distribution: log score -4.1084 (global sigma). Margin MAE
  11.47.
- Derived tip win probability: log loss 0.6211 vs 0.6892 for an
  HCA-only baseline. A real win on log loss, but calibration slope 1.62
  and ECE 0.061: shrinkage compresses the mean while sigma stays large,
  so the derived probability is underconfident. Recorded as a
  diagnostic; the learned WP model, not this derived number, is the
  engine's win probability.
- Team totals: log score -3.9118, MAE 9.63. Pace: log score -3.0286,
  MAE 3.84 possessions.
- Blowout hazard (Q3 margin at least 18, via a fit-window mapping from
  predicted final margin to Q3 margin): log loss 0.5514 vs 0.5616 base
  rate and 0.5541 for a naive independent-increments scaling; slope
  0.80, ECE 0.033. Excluding quarantine games: 0.5516.
- OT probability: log loss 0.1903 vs 0.1907 base rate, a marginal win;
  the fitted tie-mass correction (c_ot = 2.02) repairs the normal
  model's roughly 2x underestimate of exact ties. P(2OT | OT) = 0.124;
  OT regime total = 240 + 25 x E[OT periods | OT].

Two bugs were caught and fixed during this stage, both by their own
diagnostics: an EWM weight-sum that was decayed but never incremented
(silently reduced every prediction to league mean; caught because all
M6 halflife candidates scored identically), and a Q3 pro-rata split
that divided by the repaired (rescaled) stint duration while start/end
clocks are raw (produced fractions up to about 370 on 3 games; fixed to
the raw clock span clamped to [0,1]; max |Q3 margin| is now 61.0, and
1,608 stints straddle the Q3 boundary).

### M16 — heteroscedastic margin sigma: CLEAN FAILURE

A per-game sigma head (log-linear on predicted pace and rating
volatility, fitted on fit-window squared margin residuals, same mean
model as the global sigma) scored -4.1274 on holdout margin log score
vs -4.1084 for the global sigma. The head's coefficients are sensible
in sign and size; the log-residual head is simply too noisy at this
sample size. Reported as a failure, not tuned around. The sigma_head
column ships in T1 for the record; sigma_global is the graded winner
and the number downstream consumers should use.

## T2 — minutes allocator (regime mixture x independent foul component)

Per RUL-20261201-B as corrected by RUL-20261202(c): a team MACRO regime
(competitive / blowout / overtime, probabilities from T1) composed with
an INDEPENDENT player-level foul component. They are factored apart,
never merged into one regime. Each regime's team means are normalized
to exactly the regime total (240 for the regulation regimes, the T1 OT
regime total for OT), verified to 0.0000 by the validator. Base means
are the priors v2 pre-game state. Role is a pre-game EWM of started
share (halflife 8 games, shifted), never the realized started flag, in
both fitting and prediction. Table:
`tables/t2_minutes_mixture.parquet` (112,345 rows), with per-regime
mu/sd, p_foul, mu_foul, sd_foul, exp_minutes, the T1 weights and OT
total, and the quarantine flag.

Fitted on the fit window only (hook deltas vs the priors v2 mean):

- blowout: starters -3.32 min, bench +0.72 min (n = 12,296 player-games
  in blowout games). The fitted starter hook is smaller than the
  ruling's hypothesized 5.5–7.5 min band; the fitted value ships.
- overtime: closing five (top-5 priors mean on the team) +5.91 min,
  others +0.95 (n = 2,823). Larger than the ruling's +4.2 constant;
  the fitted value ships.
- competitive-regime residual sd by predicted-minutes band: 7.32
  (under 15), 7.40 (15–25), 5.80 (25–32), 4.64 (32+); blowout sd scale
  1.05x, OT sd scale 1.26x.
- foul component: P(pf at least 5) from a logistic on the priors pf
  rate and expected minutes (fit-window base rate 5.96%). Measured
  finding, stated plainly: at game grain the pf-at-least-5 group plays
  MORE minutes than its prior mean (+2.31), because reaching five fouls
  requires minutes on the floor. The component is therefore a
  minutes-positive marker in the data, not a truncation; the actual
  hook lives in the blowout regime deltas. The factorization the ruling
  ordered is preserved structurally; its fitted sign is what the data
  says.

Holdout grades (56,651 player-games with observed exposure):

- Mixture log score -3.2489 vs -3.3291 for the priors-v2-only normal
  and -3.6364 for an EWM8 normal. The regime structure earns 0.080 nats
  over the priors alone.
- Sampled CRPS 3.435 minutes.
- P(minutes at least 20): log loss 0.3749, slope 1.028, ECE 0.0239.
  P(minutes at least 30): log loss 0.3549, slope 1.058, ECE 0.0277.
  Both inside the Tier-2 slope band with no post-hoc calibration
  applied.
- Expected team totals vs realized (240 + 25 per OT period): bias
  -0.32 min, MAE 2.19 min. The small negative bias is the known gap
  between the archive's player list and official box player lists
  (DUCK-02 residue), not a normalization error; the validator proves
  the predicted side sums exactly.

Shared-draw contract for Monte Carlo consumers:
`code/minutes_sampler.py` draws ONE macro regime per draw for the whole
game, applies the independent foul replacement per player, and
renormalizes each team's drawn minutes to exactly the regime total for
that draw. All of a player's stats in a draw must be generated off that
one minutes draw; points are to be built from components
(PTS = 2 x 2PM + 3 x 3PM + FTM) so PTS >= 3 x 3PM holds by
construction. The validator's MC dry-run exercised this contract.

## WP state features (M12) — ablation under the shipped model's discipline

Provenance, stated plainly: the frozen artifact
(wp_model_artifact.joblib) was NOT loaded in this lane. A tool result
carrying its path failed an execution-risk check in this session, and
loading a joblib file executes pickle code, so the lane did not import
or load it. Instead the model was re-implemented faithfully from the
module's documented design (feature list, split discipline,
hyperparameters and seed read from the source as text). Both arms share
that implementation, so the ablation contrast is internally valid.
Fidelity check: the shipped model's published out-of-sample log loss
is 0.4671 (Stern 0.4947); this re-implementation's full arm scores
0.4670 (Stern 0.4949) on the same 2025-26 states. The re-implementation
reproduces the shipped model.

Protocol (the shipped model's own discipline): LightGBM, learning rate
0.03, 63 leaves, min_data_in_leaf 200, feature/bagging fraction 0.9,
seed 20261129, at most 1,500 rounds with early stopping (100 rounds) on
the latest 12% of fit games by date; isotonic calibration fitted on
2024-25 games on/after 2025-01-01; nothing from 2025-26 in any fit.
States: 1,045,567 possessions (train 543,246 / early-stop 74,587 /
calibration 164,366 / out-of-sample 263,368). Early stopping triggered
at 116 rounds (base arm) and 107 rounds (full arm). One compute-only
deviation, disclosed: the thread count was set to 2 because the build
box is cgroup-limited and was heavily contended (the default
23-thread pool thrashed); thread count is not a modeling parameter and
every data, split, feature, seed and hyperparameter choice is the
documented one. Arms: BASE = the documented 28 features minus the
8-feature state block (team fouls off/def, last-2-minute penalty fouls
off/def, bonus flags off/def, timeouts off/def); FULL = all 28.

Out-of-sample (2025-26) log loss, lower is better:

| slice | n | Stern | BASE (no state) | FULL (with state) |
|---|---|---|---|---|
| all states | 263,368 | 0.4949 | 0.4684 | 0.4670 |
| Q4 | 63,075 | 0.2719 | 0.2609 | 0.2607 |
| Q4 last 5 min | 26,446 | 0.1935 | 0.1852 | 0.1853 |
| clutch: Q4, last 5, within 8 | 10,943 | 0.4518 | 0.4242 | 0.4223 |

Clutch-slice detail: slope 1.051 (base) to 1.035 (full); ECE 0.0309 to
0.0288. The state block improves the clutch slice by 0.0019 log loss,
so it does not hit the M12 kill bar (no clutch improvement). But the
decomposition matters more than the headline: in the full arm, SIX of
the eight state features (both team-foul counts, both penalty-foul
counts, both bonus flags) have exactly zero gain importance — the
trees never split on them in 107 rounds. The entire measured gain
rides on the two timeouts-remaining features. Verdict: keep timeouts
in the WP feature set; the foul/bonus block earns nothing measurable
even when offered, and should be dropped from the feature list rather
than carried as dead weight. The effect size is small either way; this
is a keep-the-two, drop-the-six result, not a breakthrough. On the
unrestricted Q4-last-5 slice the full arm is a hair worse (0.18530 vs
0.18521), which is what a near-zero true effect looks like outside the
close-game slice where timeouts actually bind.

## Known exceptions and residues (declared, not hidden)

1. The PregameAnchor inside the WP lane imputes missing pre-tip
   features with medians. That is inherited from the shipped design;
   both ablation arms share it, so the M12 contrast is unaffected. It
   is flagged here for the Dec 12 audit as the one known M13(4)
   exception in the consumed stack.
2. 80 team-games where player_game point sums exceed the game index
   finals by exactly 1.0 point (feed quirk; player_game is truth, see
   provenance).
3. Q3 points for 1,608 stints straddling the Q3 boundary are allocated
   pro-rata by clock span; the blowout label inherits that
   approximation.
4. The 430 over-populated-lineup games from DUCK-02: durations and
   totals are repaired, on-court lists are not rebuilt; official
   minutes as primary exposure is the protection, and T2's role/closing
   inputs come from priors means, not realized lineups.
5. Cumulative free-throw state features (part of the M12 candidate set)
   were not tested: the WP lane's possession table carries no
   per-possession free-throw-attempt column, so the feature is not
   derivable from the table the model consumes. Recorded as a data gap,
   not a negative result.

## What MOD-03e (Dec 5) can now consume

- `tables/t1_game_priors.parquet`: per team-game pace, predicted team
  totals, margin mean, sigma_global (use this, not sigma_head),
  blowout/OT probabilities and regime weights, OT regime total,
  p_2ot_given_ot.
- `tables/t2_minutes_mixture.parquet`: per player-game regime-conditional
  minutes means/sds, the independent foul component, expected minutes,
  closing-five and role flags, quarantine flags.
- `tables/priors_v2_snapshots.parquet` and
  `tables/priors_v2_final.parquet`: pre-game per-player ability means
  and variances (the shrinkage layer for every per-market mean).
- `code/minutes_sampler.py`: the shared-draw Monte Carlo contract
  (one regime draw per game-draw, exact per-draw team sums, all stats
  off one minutes draw, points built from components).
- `tables/quarantine_manifest.parquet`: the 25 hard-excluded games.
- `tables/team_game.parquet`: realized team-game training frame
  (points, possessions, Q3 points, periods) for any further trunk fits.
- The validator (`code/trunk_contract_check.py`) re-runs against any
  rebuilt table before a consumer ships on it.

Not yet built (by design, later calendar slots): T3 usage reallocation
(MOD-03e's own build), T4 spatial priors, and any per-market conversion
models. Nothing in this lane earns live weight; the trunk feeds the
Dec 5–8 builds, which earn or die by their own gates.
