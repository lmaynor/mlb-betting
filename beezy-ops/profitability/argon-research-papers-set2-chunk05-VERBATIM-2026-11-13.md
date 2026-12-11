# Argon verbatim: research papers consult, set 2, chunk 05 (Levitt; Macdonald 2011; Macdonald 2012; Maddox irrelevant) — ran 22:58-23:02 CT, Nov 13, 2026

Nothing in set2-chunk-05.txt implies a concrete architecture or model change beezy should adopt (0 ADOPT, 3 REJECT, 0 NEEDS-LUC, plus 1 auditable irrelevant paper out of the 4 papers in this chunk).

1. Public Bet-Share Features & Favourite/Road-Shading Adjustments Against Consensus Lines

Verdict: REJECT

Papers cited: Levitt (2004), "Why Are Gambling Markets Organised so Differently from Financial Markets?" (The Economic Journal 114(495): 223–246; levitt-2004-why-are-gambling-markets-organised.txt).

The change in one paragraph: Ingest public wager-share percentages as a contrarian/consensus feature or apply a systematic underdog/home-team shading offset against posted sportsbook lines to capture bookmaker price distortion. This is rejected because Levitt's own regressions show that aggregating bettor popularity yields statistically insignificant predictive power (p = 0.81 jointly across fourth-order polynomial and linear specifications on 19,770 NFL contest wagers, with mock wagerline.com picks hitting 49.5%), while individual bettor win rates exhibit zero persistence (R² = 0.0001–0.0041). Furthermore, Levitt's empirical spread-shading anomaly—that bookmakers shade prices toward favourites (attracting 60.6% of bets overall and 68.2% on visiting favourites) so favourites cover only 48.2% over 1980–2001 (46.7% for visiting favourites) and home underdogs cover 57.7% in 2001–02 NFL, 53.2% in 2002 NCAAF, and 53.0% in 2002 NBA—reflects a 25-to-45-year-old structural bias in pre-electronic game spreads rather than a modern player-prop residual. Note that this paper also touches an already-killed track (Doctrine 7: resting/RFQ seat market making, killed after +6.71 pp pickoff against a 2.0 pp bar): Levitt adds foundational market-microstructure evidence explaining why passive bid-ask market making fails in fixed-odds sports betting (pp. 224, 228, 243–245)—unlike financial market makers, fixed-odds sportsbooks survive only by actively shading prices and managing adverse selection against informed bettors who exploit stale quotes.

The gate or spike that proves it: No spike warranted under Doctrine 8; any future market-microstructure feature must use free, already-banked multi-book timestamps and clear held-out log-loss gain over the leave-one-out de-vigged consensus offset with ECE ≤ 0.015.

Doctrine conflicts:

Doctrine 1 (Tension / Premise Flag): Levitt's evidence directly challenges the implicit premise that retail sportsbook lines are unbiased fair probabilities—showing that traditional position-taking books intentionally shade popular sides up to the ~52.4% vig arbitrage bound to boost gross hold by 23% (from 5.0% to 6.16%). Beezy already neutralizes this retail shading by anchoring to sharp/exchange books (Pinnacle, Novig, ProphetX) and fitted logit calibration intercepts rather than naive retail averages.

Doctrine 7: Standalone shading heuristics and passive resting market making are killed.

Doctrine 8: Beezy does not bank public handle/ticket splits, and new paid data sources are barred.

2. Shift-Level Weighted OLS Adjusted Plus-Minus (OPM/60, DPM/60, APM/60) for NHL Player Props

Verdict: REJECT

Papers cited: Macdonald (2011), "A Regression-based Adjusted Plus-Minus Statistic for NHL Players" (Journal of Quantitative Analysis in Sports 7(3), Art. 4; macdonald-2011-regression-adjusted-plus-minus-statistic.txt).

The change in one paragraph: Fit shift-duration-weighted ordinary least squares (OLS) regressions (averaging Ilardi-Barzilai offense/defense splits and Rosenbaum net/total goals models) on NHL shift charts to estimate player-level even-strength offensive and defensive goal rates per 60 minutes (OPM/60, DPM/60, APM/60) as player/teammate-impact inputs for NHL props. This touches already-killed/failed tracks (Doctrine 7: standalone models killed; Doctrine 5: on/off regression modeling, where beezy's ridge refit Arm S cut error 6.7% against a 10% bar) and adds no new evidence to reopen either: Macdonald (2011) is a standalone, non-market-anchored season-rate estimator that omits special teams and faceoff zone starts, suffers from severe linemate collinearity (e.g., Henrik and Daniel Sedin play 83%–92% of their ice time together, yielding APM/60 standard errors of 0.328 and 0.326 goals/60 across 798,214 shifts), and is explicitly superseded by the author's own 2012 ridge paper. Crucially, Macdonald (2011, Section 3.3, pp. 20–21) demonstrates that shift-level goals APM fails to isolate individual goalie ability from team shot suppression—directly confirming that goals-based APM cannot improve beezy's sole live NHL trained signal (goalie saves).

The gate or spike that proves it: No spike warranted; OLS shift-level APM is strictly dominated by regularized RAPM and fails Doctrine 1, 5, and 7.

Doctrine conflicts:

Doctrine 1 & Doctrine 7: Standalone non-market-anchored player rating with no consensus log-odds offset or probability calibration (ECE ≤ 0.015).

Doctrine 3: Live NHL trained signal is goalie saves only (skater goals/assists/points are display-only plus shadow), and the paper admits DPM/60 does not isolate goalie skill.

Doctrine 5: Unregularized OLS on/off estimation is noisier than beezy's already-failed Arm S ridge refit.

3. Zone-Start-Adjusted Ridge RAPM on Goals, Shots, Fenwick, and Corsi for NHL Props

Verdict: REJECT

Papers cited: Macdonald (2012), "Adjusted Plus-Minus for NHL Players using Ridge Regression with Goals, Shots, Fenwick, and Corsi" (arXiv:1201.0317v2; macdonald-2012-adjusted-plus-minus-nhl-players.txt).

The change in one paragraph: Build a shift-level Ridge Adjusted Plus-Minus (RAPM) pipeline across 5v5, power-play, and shorthanded shifts—incorporating offensive and defensive faceoff zone-start indicators (Z_off, Z_def) and fitting separate L2-penalized regressions on Goals, Shots on Goal (S), Fenwick (F), and Corsi (C)—to generate skater on-ice shot-generation and shot-suppression rates for beezy's NHL props. This is rejected on four grounds: first, as a standalone player-rate model it falls under Doctrine 7's kill of non-market-anchored models; second, for beezy's live NHL official signal (goalie saves, Doctrine 3), Macdonald (2012, Section 2, p. 9) drops goalies from the shot, Fenwick, and Corsi models altogether because goaltenders do not drive on-ice shot attempts; third, beezy's ridge on/off refit (Arm S) already failed its 10% error-reduction bar (Doctrine 5); and fourth, beezy currently banks boxscore masters, shots_master, closing lines, and early-market logs rather than 2.8M-row 12-skater shift-by-shift matrices with zone starts, making a full shift-matrix ingestion and sparse ridge solver exceed a one-day spike (Doctrine 8). Exact new evidence the paper adds: Replacing OLS goals with L2-regularized Ridge on higher-frequency shot-attempt proxies (which occur ~10x as often as goals and are independent of goalie save percentage) substantially improves year-to-year stability (even-strength offense correlation rises from 0.36 OLS Goals to 0.44 Ridge Goals, 0.47 Shots, 0.56 Fenwick, and 0.63 Corsi; shorthanded defense rises from 0.18 Goals to 0.29 Corsi).

The gate or spike that proves it: No build warranted now under Doctrine 8; if beezy ever ingests NHL shift-chart matrices for another pipeline, zone-start-adjusted Fenwick/Corsi RAPM could only enter as a residual covariate inside the market-anchored logit model (Doctrine 1) and would have to clear a paired closing log-loss gain (p < 0.05) and ECE ≤ 0.015 on held-out NHL SOG or goalie saves.

Doctrine conflicts:

Doctrine 1 & Doctrine 7: Produces standalone per-60 rate estimates rather than market-anchored log-odds residuals.

Doctrine 3: NHL live official trained signal is goalie saves only, whereas Macdonald (2012) excludes goalies from its shot/Fenwick/Corsi models.

Doctrine 5: Ridge on/off regression already failed its pre-registered bar in Arm S.

Doctrine 8: Shift-by-shift lineup matrix scraping and 2.8M-row sparse ridge estimation exceed a one-day spike without free banked shift data.

Papers Judged Irrelevant to Beezy

maddox-2022-bayesian-estimation-game-home-team.txt — Maddox, Sides, & Harvill (2022), "Bayesian estimation of in-game home team win probability for college basketball" (arXiv:2204.11777v1). Irrelevant to beezy: Estimates real-time in-game (live play-by-play) win probability p_{t,ℓ} for NCAA Division I men's basketball by blending a dynamic Beta prior over [t−3, t+3] × [ℓ−2, ℓ+2] score-time windows with a time-decayed pre-game win probability (2400−t)/2400 p̂_p derived from teamrankings.com daily power ratings. Beezy is strictly a pre-game analytics product across NBA, NHL, NFL, MLB, and soccer (in-play/WHEN_LIVE trading is guarded out in code, NCAAB is not modeled, and NBA game lines are already permanently shut down). (As an aside, its core empirical result—that unanchored in-game state estimates overreact to early game noise and drop Brier score from 0.1450 to 0.1284 only when anchored to a pre-game prior—conceptually echoes Doctrine 1's anchoring principle, but requires zero action.)
