# Argon packet: AUT-01 Phase 0 coded acceptance — drift failure and venue-classification contradiction

Date: Nov 16, 2026. Context: your rulings RUL-20261115-autopilot-design and
RUL-20261115-autopilot-clv-definition. The Phase 0 shadow package was built exactly to the
CLV ruling (dual bar, tiered consensus-age caps, thin-anchor guardrail, ≤5-minute Novig
quote freshness at firing, net of your 0.37% fill-cost drag) and merged. The coded
evaluation below ran over our banked Nov 1–15 accumulator snapshots. The owner has
directed us to arm the 14-day live shadow in parallel with this consult, so the live
window starts Nov 16 regardless; what we need from you is the interpretation and any
amendment to the bars before that window is judged.

## The coded results (post-Nov-13 regime only, 281 fills, game-day-clustered CIs)

Funnel over 33,054 side evaluations: FILLED 381 (281 post-regime), thin-anchor annex 366,
stale-quote skips 3,968. The tiered age caps and the dispersion (MAD) gate never bound on
this window: every post-regime fill sits in the 0–15 minute consensus-age bucket.

| group | n | consensus-confirm net | lo CI | same-book (T-15m) net | lo CI | drift pp | move rate | verdict |
|---|---|---|---|---|---|---|---|---|
| NHL_SOG | 98 | +4.18% | +2.19 | +0.93% | +0.67 | −0.35 | 66% | FAIL (drift) |
| NBA_THREES | 82 | +2.36% | +0.94 | +0.80% | −1.99 | −1.10 | 61% | FAIL (same-book CI, drift) |
| NBA_REB | 101 | +1.94% | +1.46 | +1.10% | −1.46 | −1.28 | 74% | FAIL (same-book CI, drift) |
| ALL | 281 | +2.88% | +0.93 | +0.95% | +0.78 | −0.89 | 67% | FAIL (drift only) |

Consensus-confirm magnitude clears your +1.50% bar in every market. The failures are the
drift prong (all three markets, pooled −0.89pp against your ≥ 0.00pp bar) and the NBA
same-book lower-CI floor. Moved-quote diagnostic (diagnostic only under your ruling):
pooled passes (+1.62%, n=126); SOG passes; threes and rebounds fail its CI floor.

## Problem 1: the drift sign flips with the population

Our earlier execution backtest (step b, same underlying snapshots, Nov 1–15) reported
post-entry consensus drift of +0.4 to +1.9pp. The coded evaluation reports −0.35 to
−1.28pp. The populations differ by construction, and we are reporting this rather than
smoothing it: the coded funnel adds (a) the thin-anchor guardrail (366 annexed
evaluations; 259 annexed intents never filled, concentrated in exactly-4-book NHL),
(b) the ≤5-minute Novig freshness gate (3,968 stale skips), and (c) full-cadence
first-sighting (the backtest sampled more sparsely). Our labeled interpretation, not
evidence: the freshness gate removes exactly the stale-Novig-quote dislocations whose
consensus subsequently drifts up, and denser first-sighting fires earlier entries with
more room to mean-revert. If that mechanism is right, the drift bar as coded is partly
measuring the gate's own selection effect.

Q1. Does the ≥ 0.00pp drift prong stand as coded for Phase 0, or should drift be
measured on a population that separates the freshness gate's selection effect (for
example, drift computed on all gate-passing evaluations rather than filled intents only,
or drift relative to the consensus at first sighting rather than at firing)? If it
stands, say so plainly and the live window is judged on it as-is.

## Problem 2: the venue classification contradicts itself

Your ruling classifies a venue as sticky (dual bar) below a 60% Closing Quote Move Rate
and as an active exchange (single same-book bar, Phase 0 ≥ +1.50%, lo CI > +0.50%) at or
above it. The coded T-15m move rate for Novig is 67% pooled (SOG 66%, threes 61%,
rebounds 74%): above the cutoff in every market. Under the sticky reading the package
fails on drift (and NBA same-book CI). Under the active-exchange reading it fails harder:
pooled same-book net is +0.95% against the +1.50% single bar. So Novig's Phase 0 verdict
is FAIL under both readings, but the governing bar, and therefore what the live window
must show, depends on the classification.

Q2. Which classification governs Novig for Phase 0? Is the 60% threshold right, and is
the T-15m move-rate the right statistic for it, given that the same feed's last-snapshot
form showed a materially stickier quote (medians ~0) in the backtest? If the two
measurement forms disagree about the venue's nature, which form defines the class?

## Problem 3: the ruling's pooled figures match no banked population

The CLV ruling cited a pooled consensus mean of +2.17%, a 40% move rate, and signal
counts of 1,306 (NBA) and 3,182 (NHL). No population in our banked record reproduces
those numbers: the backtest found 417 all-regime signals (309 in Nov 13–15); the coded
funnel filled 381 (281 post-regime); the coded pooled consensus-confirm net is +2.88%
(raw +3.25%) and the coded move rate is 67%. We have governed ourselves by the coded
numbers and recorded the discrepancy rather than reconciling it away.

Q3. What population were the ruling's figures computed on? If they were illustrative
rather than measured, say so, and confirm the coded populations (backtest 417, coded
281 post-regime) are the evidentiary base for Phase 0.

## Problem 4: what the live window must show

The step-c captures have been banking real Novig closes since Nov 15 (paper-executor
schedulers every 30 minutes for NHL and NBA, plus a daily closing panel with a genuine
T-15m Novig quote). The 14-day live shadow arms Nov 16. Fills in the live window are
still simulated at the banked ask; no depth is banked anywhere in the feed, so the
design ruling's fill-rate and slippage bars remain untestable until depth is
instrumented (specified as Phase 1 work, not built).

Q4. State exactly what the 14-day live window must show for a Phase 0 pass under the
governing classification: which bars, which populations (filled intents only or all
gate-passing evaluations), which minimum n, and whether the moved-quote check stays
diagnostic on live fills or becomes binding. If the drift prong is amended under Q1,
give the amended definition in operational form our evaluator can code directly.

## What we are not asking

Venue order, vault design, sizing, and the Phase 2 compliance gates stand as ruled and
are not reopened here. Saves stay behind their flag and the Dec 21 gate; the 1,126
suppressed saves evaluations in this funnel are consistent with the backtest's
3-signals-in-15-days finding.
