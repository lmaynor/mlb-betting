# Fair-Value Scoring Declaration — NBA Overreaction Confirmation

Declared: December 30, 2026 (Luc's decision, Dec 30, 2026, 12:37 PM CT:
"Verify the detector and declare the fair-value scoring alongside the
preregistered one". Luc's design, in his words: "we would have our live fair
value and assess dramatic changes in odds, then hit if gap based on kelly".)

Status: co-primary analysis for the separately declared confirmation run
(signals Dec 30, 2026 to Jan 21, 2027 00:00Z exclusive; package
`~/workspace/beezy/nba-overreaction-confirm/`). This declaration is written and
frozen before any scoring output from the confirmation window has been
inspected. It sits alongside the preregistered venue-dislocation scoring
(Astra ruling of Dec 21, 2026, frozen in `freeze_manifest.json`). It does not
replace that scoring, does not change the capture, the detector, or any
preregistered parameter, and neither scoring may be used to rescue the other
after the fact.

## 1. Fair value

Fair value at any instant is the frozen MOD-58 replacement GAM's calibrated
home win probability, computed exactly as `detect_events.py` computes its
state probability (`FrozenGAM.predict_home_prob` on the causal Fox state):

- Artifact: `~/workspace/beezy/mod58-replacement-fit-output/results.json`,
  sha256 `0767e3be9f3cb55842374783f39820134972078744e85eab45aeacc3859fecd7`,
  final outer fold (fold 2 of 3; the detector's loader takes `folds[-1]`).
- Fold 2 parameters, frozen: 37 coefficients on the original scale,
  intercept `-0.29756693503706877`, chosen penalty `0.001`, Platt calibration
  `(a, b) = (-0.031173486131300915, 1.116719997910729)`. Out-of-fold calibrated
  log loss 0.46640 on 5,328 OOF events.
- Fitting data: the MOD-58 replacement fit's development frame, 296 games,
  dev dates through Nov 29, 2026 (fold 2 trained on 222 games with train max
  date 2026-11-18). No parameter of this model was fitted on, or may be tuned
  on, any confirmation-window game or outcome.
- Inputs (37 features built by the frozen feature code): score margin scaled
  by remaining-possession scale over a piecewise-linear time basis, possession
  sign, free-throw state, bonus differential, timeout differential, shot
  clock, overtime flag. Priors are the detector's frozen league-average
  fallback (combined pace 100.0 per 48, home/away PPP 1.13/1.13, league FT%
  0.78), because the capture supplies no per-game priors file. This is the
  same computation the running detector performs; the FV scoring changes the
  event definition and the reporting, not the model.

## 2. Price series

The market price is the Kalshi KXNBAGAME home-team mid (`yes_mid` of the HOME
ticker, or the bid/ask midpoint where `yes_mid` is absent), the same series
the detector uses. Reason: Kalshi is the only venue in this lane with a
banked 1-second full book, exact frozen fees, and takeable prices that the
shadow fill model can grade. The BestBook panel quotes banked by this capture
carry null sizes and unverified depth; they are reference witnesses, not
execution evidence. The venue-set median construction belongs to the
preregistered scoring's reconciliation (ruling section 3); this co-primary
asks a different question, the gap between the executable venue's price and
our own fair value, so it is graded at the executable venue.

## 3. Event definition (FV-gap events)

Evaluated on the detector's 1-second receipt-time grid, with the detector's
presence, halt, and exclusion rules unchanged (two-sided book no older than
2 s at every grid point in the lookback on both moneyline tickers where both
exist; no book gap or halt over 10 s in the window; same period throughout;
regulation only; mid inside [0.05, 0.95]; first 120 s of game time excluded;
states with under 300 s remaining excluded, matching the declared run's
stricter bound).

Let `p` be the Kalshi home mid and `FV` the fair value of section 1, at grid
time `t` and at `t0 = t - 20 s`. Let `s = sign(p_t - p_t0)`. An FV-gap event
fires at the first grid second where all three hold:

1. Dramatic move: `|p_t - p_t0| >= 0.060` (6.0 cents).
2. Unexplained by fair value: `s * [(p_t - p_t0) - (FV_t - FV_t0)] >= 0.045`
   (signed residual at least 4.5 cents; the detector's frozen residual bar).
3. Standing gap: `s * (p_t - FV_t) >= 0.050` (after the move, the market sits
   at least 5.0 cents beyond our fair value in the move's direction).

Difference from the detector, stated plainly: the detector also requires
`|FV_t - FV_t0| <= 0.015`; this scoring drops that cap. Under Luc's design a
move fair value partly explains still leaves a tradeable gap if conditions 2
and 3 hold; the residual and the standing gap, not the raw state move, are
the gates. Episode mechanics are the detector's: first qualifying second per
continuous episode, one open episode per game, 200-second game-level
cooldown, imposed even when entry fails. No fired event is removed by later
corrections, missing exits, or outcomes; those are audit labels.

## 4. Grading

- Trade: fade the gap. If the home price jumped up (s = +1), buy AWAY; if it
  fell, buy HOME. Entry is the faded side's ask at the signal second, on
  Kalshi, 25 contracts of $1 face, graded with the detector's shadow fill
  model unchanged: depth at or better than the limit continuously from
  detection through simulated arrival (1 s base latency, 2 s stress), an
  authoritative confirmation within 250 ms after arrival, at least 25
  contracts and at least $100 of displayed cash at the relevant price.
- Exits: prescribed horizons +60 s, +120 s (primary, Net_120), and close,
  each graded with the same fill model against the horizon bid. An unproved
  or missing exit receives zero proceeds, retaining entry cost and entry fee
  (the conservative loss assignment of the preregistered scoring).
- Costs: the exact Kalshi taker fee frozen in `freeze_manifest.json`
  (quadratic, base rate 0.07, series multiplier 1.0, rounded up to the
  centicent), charged on entry and on each proved exit. Net per $1 face in
  cents: `100 * [exit_bid - entry_ask - (F_entry + F_exit) / 25]`.
- Report, flat: event-weighted mean Net_120 with the game-clustered bootstrap
  of the freeze manifest (10,000 draws, seed 20261221, 2.5%/97.5%
  percentiles), plus mean Net_60 and the close benchmark, entry survival at
  both latencies, missing-exit fraction, and the concentration figures, all
  computed identically to the preregistered scoring.
- Report, Kelly-weighted (the money picture): for each filled entry, let
  `a` = entry ask of the faded side, `m` = the faded side's mid at the signal
  second (the market's probability for that side), and `f` = fair value for
  that side (`FV` if HOME, `1 - FV` if AWAY). The blended probability is
  `p_hat = 0.75 * m + 0.25 * f` (blended heavily to market, per standing
  doctrine). Edge `e = p_hat - a`. Full Kelly fraction for a $1 binary
  contract bought at `a` is `e / (1 - a)` when `e > 0`, else 0. The stake
  weight is quarter-Kelly, fixed: `w = min(0.25 * e / (1 - a), 0.10)`,
  and `w = 0` when `e <= 0` (the event still counts in the flat report).
  Report the Kelly-weighted mean Net_120, `sum(w_i * Net_120_i) / sum(w_i)`,
  and the simple sum `sum(w_i * Net_120_i)` in cents per $1 face as the
  non-compounded bankroll-growth picture at the stated weights. The 0.75/0.25
  blend, the 0.25 Kelly fraction, and the 0.10 cap are frozen here and may
  not be retuned after scoring output is seen.

## 5. Advancement

The FV scoring is judged on the same numeric bars as the preregistered
scoring, applied to its own filled cohort: at least 200 base filled entries,
at least 50 games, at least 10 UTC slate dates; Net_120 LB95 above +1.00c
after exact costs and above 0 after the extra 1.00c charge; entry survival at
least 90% at each latency; missing/unproved exits at most 5%; the manifest's
concentration caps and largest-game removal test.

A pass by this scoring earns SHADOW PASS consideration only: eligibility to
propose a separately authorized execution experiment. It does not authorize
live orders, live money, or any change to S2 or any other lane; live
enablement remains Luc's separate call. A pass by one scoring does not rescue
a failed other scoring, and a failure of one does not veto the other; both
results are reported side by side at the single post-window scoring. Too few
events or deficient coverage is an evidence failure, not proof the gap does
not exist.

## 6. The timeActual question

Neon's Dec 21 amendment (true arena `timeActual` recording on fired events)
is unsettled. It applies to both scorings equally, and it remains Luc's call
to settle before the scoring runs. Neither scoring is gated on it under the
frozen Astra specification; raw payloads are banked so post-hoc attribution
audits remain possible either way.

## 7. What this declaration does not do

It does not modify `detect_events.py`, the capture, the freeze manifest, or
the preregistered scoring. The FV scoring is implemented at scoring time from
banked data (Fox states, Kalshi book, panel quotes) using the frozen model
and the definitions above. Any material implementation defect found in this
scoring's code invalidates this co-primary's run, not the preregistered one,
and requires a separately declared replacement.
