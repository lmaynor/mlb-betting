# RES-11 Stage 1: intraday distribution-pop replay

**Verdict: FAIL, on one element only, and that element is a coverage condition rather than a metric miss.** At the primary delta (0.045, 1-snapshot variant), four of the five co-primary metrics clear their Stage 1 bars outright and the fifth, dislocation retention, clears its value bar (0.83 vs 0.50 required) but not the bar's own anchored-subset size condition (n = 162 vs 300 required). No kill criterion is met at any delta. The pooled supply frame the ruling specified was actually met (N = 607 triggers at delta 0.030 across G = 28 game days, vs N >= 600 and G >= 12 required), so the coordinator's banking-start-date concern did not bind at the pooled level; the binding shortfall is peer depth at first sighting, which caps the anchored subset. Under the ruling as written, Stage 2 requires a Stage 1 pass, so Stage 2 does not arm on this result. Whether to arm it anyway, or re-judge after more intraday banking accrues anchored depth, is Luc's call. At the observed accrual rate (162 anchored triggers over 28 game days), anchored n = 300 arrives in roughly 24 more game days of banking at current snapshot cadence and book depth; that is a straight-line extrapolation, not a promise.

Spec of record: RUL-20261116-intraday-pop-approach. Coordinator amendment applied: the insufficient-supply kill was not executed; shortfalls are reported as coverage facts and the metrics are judged on the achievable frame.

## The five co-primary metrics, pooled, primary delta 0.045, variant 1 (t0)

429 triggers, G = 28 game days, 344 with a closing consensus attached, 405 settled (94%), 0 pushes.

| Metric | Result | Bar | Call |
|---|---|---|---|
| Closing price-ratio CLV | +5.31% [+4.01, +6.61], n=344 | >= +1.0%, lo CI > 0 | PASS |
| Dislocation retention R_ret | 0.83, anchored n=162 | >= 0.50 with anchored n >= 300 | FAIL on the n condition; value passes |
| Post-sighting consensus drift | -0.48pp [-0.98, +0.02], n=162 | >= -0.50pp | PASS, by 0.02pp |
| Settled flat ROI (fee drag on exchanges) | +12.15% [+0.96, +23.34], n=405 | > 0.0% | PASS |
| Fired-slice calibration vs distribution | -0.67pp [-5.97, +4.64], n=405 | >= -2.0pp | PASS |
| Fired-slice calibration vs closing consensus | +3.05pp [-2.91, +9.02], n=329 | >= 0.0pp | PASS |

Kill criteria, checked across the full delta grid (variant 1): pooled CLV stays between +4.93% and +8.22% (kill needs < +0.50% at every delta); retention stays between 0.76 and 0.84 (kill needs < 0.40 at every delta); ROI is positive at deltas 0.030 / 0.045 / 0.060 (kill needs <= 0 at every delta); primary-delta calibration vs the distribution is -0.67pp (kill needs < -4.0pp). No kill.

## Per slice, primary delta 0.045, variant 1

| Slice | N | CLV | Retention | Drift (pp) | ROI (settled n) | Calib vs dist (pp) |
|---|---|---|---|---|---|---|
| NBA points | 71 | +5.89% [+1.80, +9.98] | 1.08 | +0.26 | -3.5% (68) | -7.11 |
| NBA rebounds | 86 | +2.87% [+0.85, +4.89] | 0.39 | -1.62 [-2.39, -0.85] | -20.3% (78) | -15.59 |
| NBA threes | 83 | +5.33% [+2.55, +8.11] | 0.72 | -0.70 | +25.0% (73) | +4.21 |
| NHL saves | 13 | +4.14% [+1.58, +6.70] | 0.76 (anchored n=2) | -0.49 (n=2) | +22.8% (13) | +4.75 |
| NHL SOG | 176 | +6.35% [+5.38, +7.33] | 1.04 | +0.09 | +26.7% [+3.20, +50.25] (173) | +6.13 |

Per-slice retention floors (>= 0.35 for points / rebounds / threes / SOG) all pass, rebounds barely (0.39). Saves is reported separately per the ruling (n < 100) and is far too thin to judge: 13 triggers, 2 anchored.

What the slices say:

- **NHL SOG is the standout.** Largest slice, tightest CLV interval, retention above 1.0 (the closing consensus moved toward the popped price by more than the t0 peer gap), ROI +26.7% with the interval excluding zero, calibration positive. This is the same market where the program already holds a verified near-edge on closing panels.
- **NBA threes is genuinely good**: positive on every metric, ROI +25.0% on 73 settled.
- **NBA points is mixed**: price metrics strong (CLV +5.89%, retention 1.08, drift +0.26pp) but the settled slice ran -3.5% and the fired slice realized 7.11pp below the distribution. The distribution is overconfident exactly where points pops fire, on this frame.
- **NBA rebounds is the weak slice on every outcome metric** despite positive CLV: retention 0.39, consensus drift -1.62pp with the interval entirely below zero (the market moves away from rebounds pops after sighting), ROI -20.3%, calibration -15.59pp. This is consistent with the standing rebounds contradiction flag from the trio work; the pop screen does not rescue rebounds.
- **NHL saves cannot be judged here.** Only 84 priced goalie-games carry the trained distribution in the whole window (see inventory). The 13 triggers point positive but mean nothing at this size.

## Variant comparison (the persistence question)

Variant 2 (a second snapshot at least 5 minutes later still popped, no adverse consensus move >= 1.0pp, trigger taken at the confirming price) retains 193 of 429 triggers at the primary delta (45%) and improves every pooled metric: CLV +6.04% (vs +5.31%), retention 1.03 (vs 0.83), drift +0.05pp (vs -0.48pp), ROI +17.69% (vs +12.15%), calibration vs distribution +1.12pp (vs -0.67pp). Persistence is doing real filtering work, not just shrinking the sample. If Stage 2 is ever armed, variant 2 is the form the replay supports.

## Inventory (what is actually banked)

Coordinator-required first step. The replay ran on everything banked; no new captures, no spend.

| Stream | Snapshots | Days | Two-sided quote rows | Events | Books |
|---|---|---|---|---|---|
| NBA (OddsAccum) | 274 | 30 (Oct 16 - Nov 16) | 339,234 | 219 | 13, incl. Pinnacle, Novig, ProphetX |
| NHL (OddsAccum) | 255 | 32 (Oct 15 - Nov 16) | 91,367 | 220 | 10, incl. Pinnacle, Novig, ProphetX |

430,601 quote rows total; 324,555 (75%) matched a frozen production distribution. Frozen distributions recovered from the production board archives: NBA points 2,716 / rebounds 2,869 / threes 2,571 prop-games over 27 game days; NHL SOG 4,483 over 31 game days; NHL saves 84 (only 84 goalie-games in the window carry a priced line under the trained bundle). The AUT-01 funnel records and PRD-04 shadow tapes cover Nov 16 only (both armed that morning) and add nothing beyond the OddsAccum frame. Settlement: NBA box-score master and NHL skater/goalie masters from the same mirrors; 405 of 429 primary triggers settled (94%); the unsettled remainder is Nov 16 games not yet in the masters plus DNP scratches.

## Guard funnel (candidate sides with delta >= 0.045, pre-dedupe)

139,175 candidate sides carried delta >= 0.030; 112,004 of them reach delta >= 0.045.

| Stage | Survivors | Note |
|---|---|---|
| Raw pop (delta >= 0.045) | 112,004 | |
| 12pp hard cap | 77,209 | |
| Odds window [-250, +300] | 69,475 | |
| Quote freshness (age <= 300s) | 60,456 | |
| Two-way / hold hygiene | 45,156 | |
| Model-vs-peer gap cap (6pp) | 3,739 | The structural cut: 92% of raw pops are the whole market disagreeing with the distribution, not one book |
| Peer-corroboration lock | 812 | |
| G1 entry window [T-14h, T-30m] | 566 | |
| G2 injury/news veto (NBA) | 544 | Removes 22 |
| G3 goalie veto (NHL) | 544 | Removes 0 on this frame |
| G4 line-velocity veto | 502 | Removes 42; evaluable on 82.4% of candidates reaching it |
| G5 dispersion veto | 500 | Removes 2 |
| Armed | 500 | |
| After first-sighting dedupe | 429 (v1) / 193 (v2) | |

The news guards are not what limits this screen. The gap cap and the corroboration lock are: they remove 99.3% of raw pops between them, which is the ruling working as designed (a pop the peers do not corroborate is treated as a model error until proven otherwise).

## Full grid, pooled (variant / delta)

| Cell | N | G | CLV | Retention | Drift (pp) | ROI | Calib vs dist (pp) | Calib vs close (pp) |
|---|---|---|---|---|---|---|---|---|
| v1 / 0.030 | 607 | 28 | +4.93% | 0.80 | -0.51 | +4.40% | -3.17 | -0.63 |
| v1 / 0.045 | 429 | 28 | +5.31% | 0.83 | -0.48 | +12.15% | -0.67 | +3.05 |
| v1 / 0.060 | 252 | 28 | +6.07% | 0.84 | -0.48 | +7.60% | -3.26 | +1.79 |
| v1 / 0.080 | 52 | 16 | +8.22% | 0.76 | -0.86 | -1.68% | -7.97 | -2.53 |
| v2 / 0.030 | 280 | 24 | +5.66% | 1.00 | 0.00 | +0.88% | -5.26 | -2.63 |
| v2 / 0.045 | 193 | 23 | +6.04% | 1.03 | +0.05 | +17.69% | +1.12 | +6.24 |
| v2 / 0.060 | 104 | 21 | +5.99% | 0.97 | -0.14 | +10.87% | -2.55 | +4.05 |
| v2 / 0.080 | 14 | 7 | +8.76% | 1.15 | +0.44 | -30.09% | -22.77 | -17.65 |

The primary delta is also the empirical sweet spot for variant 1: ROI peaks there and calibration is cleanest there. Delta 0.080 is noise in both variants (N = 52 and 14).

## G6 stale-opener flag: the ruling's -6.9% figure is NOT confirmed

The flag (book's quote unchanged >= 120 minutes by its own last_update while the consensus modal line moved >= 1.0) fired on exactly **1 of 429** primary triggers. That trigger's CLV was -2.37% and its single settled bet returned +94.3%; the unflagged 428 ran CLV +5.34% and ROI +11.9%. On n = 1 there is no measurable effect in either direction. The -6.9% figure Argon cited was not in our packet and this replay cannot reproduce it; treat it as unverified. As specced, the flag almost never fires on the banked snapshots.

## G7 window tags (variant 1, primary delta)

| Tag | n | CLV | ROI | Note |
|---|---|---|---|---|
| Late (inside T-90m) | 43 | +6.87% | +37.5% | Only 14 of 43 have a later close snapshot; all 43 settled |
| Midday | 218 | +5.10% | +13.7% | |
| Opener | 168 | +5.45% | +2.8% | Similar CLV to midday, much worse settlement: opener pops decay |

No tag is disqualifying. The opener tag's CLV-to-ROI leakage is the pattern to watch if Stage 2 is armed.

## Method and caveats

- **Anomaly and guards implemented as specced**: per-book delta vs the frozen distribution on raw vig-inclusive implied probability; delta grid {0.030, 0.045, 0.060, 0.080}, 0.045 primary; 12pp cap; 6pp model-vs-peer gap cap; odds window [-250, +300]; quote age <= 300s; hold <= 7.5% (9.5% alternate ladders); window [T-14h, T-30m]; first-sighting t0 per book with 30-minute re-arm; corroboration lock (>= 2 active peers or >= 1 sharp book at least 1.5pp closer to the distribution than the target book); G1-G5 hard vetoes; G6 flag only; G7 tags. Active peer = quoted within 25 minutes. Sharp set {pinnacle, novig, prophetx}. Exchange drag 0.37% applied to Novig / ProphetX / Kalshi returns, 0% retail. All CIs game-day clustered (CR1, t on G-1 df).
- **Distributions are the production distributions as served**, recovered from the EVSweep board archives by inverting (proj_mean, line, p_over_model) under the production family (NegBin for rebounds / threes / SOG / saves; Normal for points with the sd/mean plausibility filter used by the earlier screens). Where the NegBin tail is non-monotone in the dispersion parameter, recovery takes the first root on the near-Poisson branch, where production dispersion values live. NHL saves uses the trained bundle as served (rows tagged trained_v1); NHL SOG has no trained bundle in production, so its frozen distribution is the production board distribution (hierarchical_v1), the only one that exists.
- **Close** is the last pre-commence snapshot at the same line, leave-target-out median of two-sided peers; 344 of 429 primary triggers (80%) have one. Retention's anchored subset additionally requires >= 3 active peers at t0, per the ruling's definition; that peer-depth condition, not the close, is what holds the anchored subset at 162.
- **Drift passes by 0.02pp** (-0.48 vs the -0.50 floor). That is inside any reasonable measurement tolerance; report it as a marginal pass, not a comfortable one.
- **Settlement date convention**: the NBA master dates late tips by UTC date. Settlement tries the event's ET date, then its UTC date, then its CT date (this raised settled primary triggers from 245 to 405). Residual risk: a player who DNP'd the target game on a back-to-back could in principle settle against the adjacent game via the UTC fallback; the effect is bounded by the DNP count and disclosed here rather than silently absorbed.
- **G2 is NBA-only.** Official NBA injury reports are banked at 15-minute cadence and drive the player / teammate / unresolved-questionable tests. No NHL injury stream is banked; NHL relies on the G3 goalie checks (market-consensus starter at t0 vs the trigger goalie, and opposing-starter flips). G3 removed nothing on this frame.
- **G4 evaluable share is 82.4%**; non-evaluable candidates pass through, per the ruling.
- Snapshot file timestamps are ET wall-clock (the production stream convention), validated against book last_update fields. Pushes: none occurred in the settled primary set (all count-stat lines in the trigger set were half-points after the modal-line restriction); the push-adjusted under probability is implemented and unit-tested regardless.
- The frame's snapshot cadence rises over the window (about 2/day in mid-October to about 10/day after Oct 31), so late-window game days carry more triggers. Results are pooled as the ruling specifies; no date weighting was applied.

## Files

- Code: `ev/res11_pop.py` (primitives), `scripts/run_res11_stage1.py` (driver), `tests/test_res11_pop.py` (11 tests, all passing), branch `feat/res-11-intraday-pop-replay`, PR #323 opened unmerged.
- Run artifacts: `~/workspace/res11-work/out/` (results.json, candidates.parquet, trigger frames for both variants at the primary delta, distributions.parquet, quotes.parquet).
