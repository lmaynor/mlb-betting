# Argon bias-correction consult — reframe note (Nov 10, 2026, evening)

## Why this note exists

The Argon queue as of 21:14 UTC on Nov 10 put an architecture consult on
"the marginal bias correction itself, with the joint-backtest gate designed in"
at the front, ahead of the PR #212 and #213 reviews. That queue was set before
the later RFQ audit landed (22:16 UTC).

## What the later audit changed

- Measured across every settled prop market (n=5,919) with the same consensus
  builder, the bias is -2.95 points (consensus runs slightly high) and -0.30
  at 4+ books (essentially exact).
- The low bias exists only inside combo legs (+5.5 points in-band). That makes
  it requester selection, not a broken fair.
- The earlier "+6.8pp consensus bias" and NBA "+15 to +27 points" figures do
  not survive. The "fix the marginals" program is dead, and a global bias
  correction would break currently fine calibration.
- Qualification for Argon's gate work: Argon's same-player calibration verdict
  needs a population control (all settled props, not only combo legs) before
  its kill criterion can fire. The rho table itself (NBA points x threes 0.70,
  NFL receiving yards x receptions 0.78) is not impeached by the retraction.

## Reframed consult questions (replace the original premise)

1. Given the bias is combo-leg selection rather than a global marginal defect,
   is any correction warranted at all, and if so is it priced at the leg level,
   the combo level, or handled by the existing edge/collateral gates?
2. Design the population control for the same-player calibration verdict:
   all settled props as the control population, combo legs as the treated
   population, same consensus builder both sides.
3. Does the joint-backtest gate still make sense, and if so, what does it gate
   now that there is no global correction to validate?

## What does not change

- PR #212 still gates the Argon-directed defaults build (SGP on,
  max_unpriced_legs capped at 3) and the same-player grade, with the Nov 11
  replay at zero config overrides needing at least +5.0c on the capped cohort.
- PR #212 and #213 conflict textually in the pricer file; whichever merges
  second needs a rebase pass.
- Luc's Nov 10 priority rule stands: Argon sessions go to architectural design
  decisions and work-generating consults before PR reviews.
- Luc's profitability gate for the RFQ production chain stays closed on the
  current evidence (would-fill toxicity result survived the audit).

Status: draft reframe only. No Argon session has been run on this reframe,
nothing merged or built from it.
