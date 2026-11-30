# PredictQ NFL Combo Pricer — read note (Nov 16, 2026)

Source: https://predictq.market/articles/nfl-combo-pricer-how-we-price-correlated-nfl-combos (PredictQ Team, published Oct 19, 2026; Luc sent the link Nov 16). PredictQ is a marketing partner of Kalshi and Polymarket (referral commissions disclosed in the article) — discount its venue comparisons accordingly; its methodology disclosure is unusually candid about its own weak spots.

## What it is
A game-level simulation (50,000 sims per game) that prices same-game combos on prediction markets (Kalshi, Polymarket US, Novig). Each leg's simulated distribution is rank-mapped onto the venue's ladder so the leg's probability equals the market price at every strike — the model claims NOTHING about any single leg; it contributes only the dependence structure. Combo fair = share of sims where all legs hit. This is our market-anchored doctrine applied to combos: marginals from the market, model owns only the residual (here, correlation).

## Measured correlation multipliers (NFL 2016-2025, legs at trailing median)
- QB over + his WR1 over: 1.28x (n=3,172); QB + TE: 1.22x; QB + RB receiving: 1.24x
- Two same-team pass catchers both over: 0.98x (shared target pool); top-2 same-team anytime TD both score: 0.96x
- Opposing QBs both over: 1.05x (attempt counts correlate -0.18 via the shared clock; the positive link runs through game-state volume response)
- Multipliers are line-dependent: both-QBs-over is 1.15x at 30%-clear lines, 1.02x at two-thirds lines, indistinguishable from 1.00 at median lines in either era scored separately.
- Biggest single component gain over independence: game-to-game target/carry share variation (Dirichlet, concentration ~20; WR1 share up means WR2 down, -0.18). Per-touch efficiency is independent across teammates (-0.02).

## Validation (their numbers)
- Walk-forward 2022-24: log-loss gain over independence +0.0068/combo [+0.0048, +0.0089], 24,530 combos; direction right on 11 of 12 archetypes.
- 2025 holdout: +0.0045 [+0.0006, +0.0084].
- Vs Kalshi market makers (Oct 2, 680 combos, 5,600+ quotes): model fair inside the tightest bid/ask 68% of the time (independence: 38%); mean absolute gap from best mid 1.2c; mean signed gap +0.6c. On the large correlations the tightest quotes sit within ~0.5c of the model — PredictQ's own words: the value there is a reference price before requesting a quote, not a source of mispricing.
- Settled live evidence: ONE week (14 games); gain over independence +0.0115 with CI [-0.002, +0.025] — includes zero. Model and market indistinguishable (market better in 7 of 14 games).
- Weak spot they flag themselves: same-player receiving yards over + anytime TD priced 1.32x by the model, 1.24x by the market, realized 1.04x in week one.

## The only candidate gap
Three archetypes the tightest Kalshi market maker quoted at or near independence on Oct 2 while the backtest puts them above 1.00: both QBs over (market 1.00 vs model 1.14), QB over + opposing WR1 over (0.98 vs 1.07), QB over + his top WR/TE anytime TD (1.04 vs 1.10). Size: about 2c on a 30c contract, roughly one bid/ask spread, BEFORE fees of 1.5-2.3c per contract on that price point. Watch item, not a build.

## Fee facts (bank into the venue file; cross-checks the walrusquant note)
- Kalshi taker: 0.07 x p(1-p). Worked example at p~0.31: 1.5c.
- Polymarket US: p x (0.0695 x (1-p) + 0.06 x (1-p)^4). Example: 1.9c.
- Novig: 0.10 x p(1-p), ASSUMED on top of the quote — Novig's documentation does not state whether its parlay price already includes the fee. Open fact; matters for AUT venue math. Example: 2.3c.
- Venue cheapness by archetype (Oct 4-28, 77,432 hourly quote pairs, after fees): Polymarket US cheaper on QB-over + pass-catcher-under combos (76-80%) and same-team TD combos (62-76%, strengthening to >90% by week 4); Kalshi cheaper on spread-leg and cross-team combos (78-91%). Overall split 52/48 Polymarket US, median gap zero.

## Bearing on our program
- Does NOT reopen P9 as Argon killed it this morning (RUL-20261116-profitable-markets-paths): that kill was retail book SGPs (compounded hold, unbanked prices, marginal selection bias). This surface is single-contract prediction-market combos — no compounded hold — so the kill transfers only partially. But the article's own evidence closes most of the gap anyway: market makers price the major correlations in, the residual is ~one spread before fees, and the model's live edge is unproven (one settled week, CI spans zero).
- Method transfer if combo contracts are ever screened (e.g. under the AUT venues or a P4-style screen): calibrate marginals to the venue, model only dependence, per-game multipliers (never a fixed per-type rule), Dirichlet share variation as the load-bearing component, and judge on log loss vs the independence baseline with game-clustered intervals.
- The three near-independence archetypes are the only concrete candidate; at ~2c gross vs 1.5-2.3c fees they do not clear a build bar today.
