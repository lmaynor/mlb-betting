# MOD-58 Replacement — Promotion Preregistration (v1)

Frozen: 2026-12-20 (America/Chicago), before any fit that touches evaluation-adjacent
data. Authority: Luc's approval of the MOD-58 replacement build sequence, Dec 20, 2026.
Governing design: Astra ultra ruling, verbatim at
`~/workspace/beezy/astra-rulings/MOD-58-OPTIMIZATION-ASTRA-ULTRA-2026-12-20.md`.
This preregistration governs the SUCCESSOR candidate only. It does not amend, in any
particular, the frozen M4/v4abl 70-game evaluation
(`MOD-58-V4ABL-EVALUATION-PREREG-2026-12-18.md`, sha256 1b5a52d9…): candidate,
sampler, panel, blend, bars, eligibility, and stopping rule are untouched.

## 1. The candidate (one locked specification)

A market-free penalized logistic GAM fitted directly to eventual home win
(overtime included), as specified in the ruling, section 2:

- Features: the ruling's `win_features` fragment. Piecewise-linear time basis with
  knots at 0, 120, 360, 720, 1440, 2880 seconds remaining; basis interacted with
  intercept, normalized margin z, tanh(z/2), remaining prior advantage r, and
  possession q; plus the fragment's 7 extra terms (pending-FT expectation,
  FT retention, bonus difference, timeout difference, possession-signed shot-clock
  state, shot-clock missingness, OT indicator). 37 coefficients before calibration.
- Priors: causal team-only priors in the existing `priors.py` form (strictly
  date < game date). Expected team PPP = off_ppp x opponent def_ppp / league_ppp;
  HCA applied once to the home team, the B2B penalty applied once to a
  back-to-back team, both from the causal league parameters. No market odds
  anywhere in features, priors, or loss. No actual-player-rate features. No serial
  (rev) term. No in-game realized-points update.
- Constraints: coefficients on both margin blocks (z and tanh(z/2)) >= 0 at every
  knot. Ridge penalty plus a difference penalty on adjacent time coefficients
  within each basis-interacted block. Penalty selected from the locked grid
  {1e-4, 1e-3, 1e-2, 1e-1} by inner chronological validation only.
- Fitting: equal total weight per game; expanding chronological outer folds;
  standardization from training data only.
- Calibration: one global sigmoid calibration shrunk toward identity (the ruling's
  `fit_calibration` fragment, penalty 0.01), fitted on out-of-fold predictions
  generated within the outer training period only. Calibrating on the evaluated
  period is prohibited.
- Terminal states: exact probabilities only for an authoritative final state. A
  tied completed regulation transitions to an OT state; OT uses the same feature
  form with current-period remaining time and the shrunk OT indicator. OT trading
  remains banned (OT states are excluded from the decision population regardless).
- Decision layer (separate from the model, fitted separately, section 5):
  logit F = logit q + c {logit p_cal - logit q}, c in [0, 1] shrunk toward 0,
  q = target-excluded consensus; and the anchored alternative
  F_anchor = logistic[logit q_pre + beta {logit p_post - logit p_pre}].
- Ambiguous states: where reconstruction marks possession or pending-FT state as
  ambiguous, the prediction is the equal-weighted mixture over the legal state
  hypotheses, p = sum_z w_z p(s_z), w_z equal until source-specific weights are
  validated by a separate preregistered test. In the value test (section 5), a
  trade requires the minimum edge across plausible states to clear the trade rule.
- Minutes: the bounded conserving projection of BL1 (the ruling's
  `conserve_minutes` fragment) is built for the OFFLINE simulator challenger
  only. It is not an input to this candidate. The semi-Markov allocator is not
  built. Independent per-player minute budgets are not used anywhere.

The candidate's code and configuration hash must be recorded in a hashed
amendment to this preregistration before any prediction is generated on the
successor test set (section 3). Any change to the specification above after that
amendment requires a new candidate and a new preregistration.

## 2. Development data

Development fits use only the existing dev bank: games with date <= 20261129
(296 games, Oct 20 - Nov 29, 2026), the same window every prior MOD-58 dev pass
used. The spent Nov 30 - Dec 12, 2026 holdout is not used for fitting, selection,
or precision planning. The accruing frozen-evaluation games (Dec 14, 2026 onward)
are not development data.

## 3. Successor test set (probability test)

- Eligibility: completed regular-season games tipping strictly after the tip
  instant of the 70th game of the frozen M4 evaluation set, so the successor set
  can never overlap the frozen set or the dev bank. First N eligible games by tip
  instant, no substitution, where N is set by section 4.
- Outcomes for these games stay unopened (no prediction, no grading, no summary
  statistic) until the section-4 count amendment and the section-1 code-hash
  amendment are both frozen.
- Event manifest (fixed, model-independent, identical for every candidate):
  causally eligible in-play event states reconstructed from ESPN PBP; pre-tip
  states excluded; banned clocks excluded (Q4 with <= 60 seconds remaining, and
  all overtime). At most 24 events per game, selected as the lowest
  sha256("mod58-replacement-v1|game_id|event_index") values. A model's own
  trigger never defines the population. Missing predictions and missing market
  observations are retained and counted, never inner-joined away.
- Primary comparison: candidate (calibrated) vs frozen FULL (M4), paired on the
  identical manifest. Equal-game weighting is primary; event weighting secondary.
  Complete reporting also against the possession-blind baseline and M3/NONE.

## 4. Precision planning and the game count

The ruling's promotion bar (section 6) is an effect of 0.00050 nats. The game
count is set from spent development data only: the desktop dev fit reports the
standard deviation s_D of paired per-game log-loss differences (candidate vs
FULL) across dev games on the dev decision manifest. Then

  N = ceil( ((z_0.975 + z_0.80) x s_D / 0.0005)^2 ),  z_0.975 = 1.96, z_0.80 = 0.8416,

bounded to [100, 4000]. N is frozen in a hashed amendment before any successor
outcome opens. If the formula gives N > 4000, the probability test is declared
underpowered in advance and does not run as a promotion gate; the candidate
returns to development. No other quantity in this preregistration may be revised
by the count amendment.

## 5. Executable-value test (independent of the probability test)

- Population: the first eligible games tipping strictly after the last game of
  the probability test set, chronological, count set by the same precision
  discipline applied to per-game net-return differences on development data and
  frozen by amendment before outcomes open.
- Policies, all on the identical opportunity universe with abstentions retained:
  (1) target-excluded consensus alone; (2) the selected live-calibrated blend;
  (3) the selected anchored-delta alternative; (4) no trade.
- Selection: c (blend) and beta (anchor) are fitted on a calibration block
  strictly before the value-test block; blend vs anchor is selected on that same
  calibration block; the selected policy is then frozen for the test block.
  Selecting and confirming on the same games is prohibited.
- Opportunity: an event-jump opportunity at lag L in {15s, 20s} as certified by
  the state-and-quote pipeline trial (a separate workstream; opportunities whose
  state was not decision-ready by event+L are counted as unavailable, never
  backdated). Trade rule, unchanged from the standing lane-2 terms: net edge
  F - a - f >= 0.02 AND net ROI (F - a - f)/(a + f) >= 0.025, where a is the ask
  available at simulated order arrival under the as-of rule and f is the exact
  venue fee with venue rounding; size limited to the recorded available size and
  the standing position caps. Ambiguous-state opportunities must clear the rule
  at the minimum edge across plausible states.
- Primary measure: incremental net return per game of the selected policy over
  the consensus-only policy, game-cluster bootstrap, two-sided 95% CI.
  Promotion on this test requires the point estimate > 0 AND the one-sided
  97.5% lower bound > 0. Secondary: net return per unit of capital at risk,
  coverage, turnover, price survival, concentration by game and by book.
- BestBook-only results are labeled price-survival / conditional paper results
  until native target-venue depth and execution evidence exist. BestBook size
  fields are never used for depth gating.

## 6. Promotion gates (all three required; no partial promotion)

1. Probability: decision-population paired dLL (candidate minus FULL) <= -0.00050
   with the ordinary two-sided 95% CI upper endpoint < 0; paired dBrier upper
   endpoint <= +0.00020. One locked candidate, one primary comparison, no
   subgroup rescue.
2. Serving: end-to-end inference (features + prediction + calibration) p99
   <= 25 ms per state at anticipated concurrent load (10 simultaneous games),
   measured on at least 10,000 manifest states with the benchmark protocol
   recorded in the grading report.
3. Value: the section-5 test clears its stated bar.

Passing all three makes the candidate eligible for a separate promotion decision
by Luc. Nothing in this lane promotes anything by itself. Failing any gate
returns the candidate to development; the frozen M4 evaluation and its routing
are unaffected either way.

## 7. Leakage and integrity rules

- No corrected post-game PBP value may be used as if available at the historical
  deadline; receipt-time availability governs the value test, sequence order
  alone does not establish it.
- Period-start possession must not be filled from a later offensive event for
  any state at or before that event in the value test's receipt-time replay.
- Starting-five or lineup information from final box scores receives
  point-in-time treatment at pre-tip; this candidate uses no lineup inputs.
- Calibration, blend/anchor fitting, and event selection are fitting stages and
  obey the same chronology as model fitting.
- Score corrections create new state versions and invalidate stale predictions;
  no monotonic-score guard may suppress a genuine correction.
- The permanent tape holes (Dec 16-18 and Dec 20, 2026) are retained as holes;
  later quotes cannot repair historical availability.

## 8. Amendments

Amendments are appended as new hashed versions, never edits. An amendment may
only: (a) record the candidate code/configuration hash (section 1); (b) freeze
the game counts (sections 4 and 5). No bar, population, or rule in this document
may be relaxed by amendment. Any other change voids this preregistration and
requires a new one, frozen before the affected data is touched.
