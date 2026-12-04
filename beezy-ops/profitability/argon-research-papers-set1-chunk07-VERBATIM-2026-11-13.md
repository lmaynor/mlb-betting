# Argon verbatim: research papers consult, set 1, chunk 07 (Whisnant 2010; Williams MAYFIELD 2021; Yu 2019; Ward 2018 irrelevant) — ran 23:38-23:42 CT, Nov 13, 2026
# Chat: https://gemini.google.com/app/ef0b90b88d036dc7

Nothing in set1-chunk-07.txt implies a concrete architecture, model, or execution change beezy should adopt (0 ADOPT, 3 REJECT, 0 NEEDS-LUC, plus 1 auditable irrelevant paper out of the 4 papers in this set). Every modeling paper in this batch constructs either a standalone, non-market-anchored rating/forecasting system or a descriptive analysis dependent on proprietary tracking/sensor feeds barred by Doctrine 8, with zero de-vigged consensus log-odds offsets, zero calibration verification (ECE ≤ 0.015), and zero soft-line or closing-line validation.

1. Run-Distribution Shape / Slugging-Adjusted Pythagorean Factor for MLB Game Lines

Verdict: REJECT

Papers cited: Whisnant (2010), "Beyond Pythagorean expectation: How run distributions affect win percentage" (MIT Sloan Sports Analytics Conference, March 6, 2010; whisnant-2010-beyond-pythagorean-expectation.txt).

The change in one paragraph: Augment beezy's MLB moneyline, run-line, or extra-innings game-line models with Whisnant's second-moment run-distribution shape proxy—specifically a slugging-ratio factor (SLG1/SLG2)^β alongside mean runs per game (RPG1/RPG2)^α (where α = 0.723(RPG1+RPG2)^0.373 and β = 0.977(RPG1+RPG2)^−0.947) or a base-out-score Markov chain over team walk/single/home-run rates. This is rejected because Whisnant derives and evaluates a standalone full-season team win-percentage formula on 1999–2008 MLB data and synthetic Markov teams without starting-pitcher matchups, bullpen leverage, weather/park adjustments, or de-vigged multi-book closing odds. Even at the season level, a massive +0.080 team SLG advantage at fixed RPG adds only ~10 runs (~1 win over 162 games, or roughly 0.6 pp in single-game win probability—well inside standard vig and noise), and Doctrine 7 prohibits standalone non-market-anchored models anywhere searched.

The gate or spike that proves it: No spike warranted under Doctrine 8; any future MLB game-line shape feature would first require clearing MLB's historical closing-line audit, entering on top of a fixed de-vigged multi-book consensus log-odds offset, and demonstrating statistically significant held-out paired log-loss gain with ECE ≤ 0.015.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone Pythagorean/Markov win formula rather than a residual over de-vigged multi-book consensus log-odds, with no ECE check), Doctrine 7 (standalone non-market-anchored models killed), and Doctrine 8 (do not spend engineering cycles on unanchored game-line features without a justified spike).

2. MAYFIELD LSH-kNN Career-Trajectory Priors and 5-Year Stadium Factors for NFL Props

Verdict: REJECT

Papers cited: Williams, Brugler, & Clarke (2021), "MAYFIELD: Machine Learning Algorithm for Yearly Forecasting Indicators and Estimation of Long-Run Player Development" (williams-2021-mayfield-nfl-player-forecasting.txt).

The change in one paragraph: Port MAYFIELD's approximate k-nearest neighbor regression—which uses Locality-Sensitive Hashing (LSH), Minimum Covariance Determinant weighted Mahalanobis distance over 3-year career segments, autoregressive-directional neighbor interpolation, univariate LOESS smoothing, and 5-year moving-average Thorn-Palmer stadium factors (Ω)—to generate baseline player projections or venue adjustments for beezy's NFL prop models. This is rejected because MAYFIELD forecasts cumulative full-season totals 1 to 3 years into the future (posting 2010–2017 out-of-sample annual RMSEs of 508.44 passing yards, 161.23 rushing yards, and 157.14 receiving yards, Table 3), which cannot resolve single-game pre-kickoff prop distributions driven by weekly snap shares, injuries, opponent matchups, and closing game totals. Moreover, NFL hierarchical stats are already gated out of live serving pending the Nov 24 holdout (Doctrine 3), and MAYFIELD is a standalone percentile/box-score forecaster lacking market-consensus anchoring and probability calibration (Doctrines 1 & 7).

The gate or spike that proves it: No spike warranted under Doctrine 8; NFL hierarchical prop modeling remains frozen until the Nov 24 holdout gate is adjudicated on a market-anchored residual model meeting ECE ≤ 0.015.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone annual box-score point forecast with no de-vigged consensus log-odds offset or ECE calibration), Doctrine 3 (NFL hierarchical stats are gated out of live serving pending the Nov 24 holdout), and Doctrine 7 (standalone models killed).

3. SPORTLOGiQ Zonal Possession Speed (φT, φEW) and 5v5 WOWY Pace Features for NHL Props

Verdict: REJECT

Papers cited: Yu, Boucher, Bornn, & Javan (2019), "Playing Fast Not Loose: Evaluating team-level pace of play in ice hockey using spatio-temporal possession data" (SPORTLOGiQ, 2019 Research Papers Competition / MIT Sloan; yu-2019-playing-fast-not-loose-nhl-pace.txt).

The change in one paragraph: Incorporate team-level zonal possession speed (φT and east-west speed φEW in ft/s across defensive, neutral, and offensive zones), 5-second pre-shot speed quintiles, or 5v5 With-or-Without-You (WOWY) player pace splits as residual features in beezy's live NHL goalie saves model (Doctrine 3) or validated NHL shots-on-goal model (Doctrine 4). This is rejected because every pace metric in Yu et al. requires SPORTLOGiQ's proprietary spatio-temporal event feed (~3,650 X,Y timestamped possession events per game tracking every pass, reception, carry, and puck recovery), which is unavailable in public NHL play-by-play/shift-chart data and strictly barred by Doctrine 8 ($0 new paid data sources). Furthermore, the paper provides only retrospective descriptive correlations (showing higher pre-shot φT raises non-deflected shooting percentage from 2.9% to 4.1% while fast passes increase failed receptions) with zero out-of-sample prop forecasting, zero market-consensus offset, and zero calibration or soft-line ROI tests (Doctrines 1, 4, & 7).

The gate or spike that proves it: No spike warranted under Doctrine 8 ($0 new paid data sources); any future NHL saves or SOG pace feature must be derived exclusively from free public NHL play-by-play/shift charts and beat the locked market-anchored baseline on held-out paired log-loss with ECE ≤ 0.015 and positive soft-layer ROI at the 3–12 pp gate.

Doctrine conflicts: Conflicts with Doctrine 8 (depends on paid proprietary SPORTLOGiQ spatio-temporal tracking data), Doctrine 1 (no market-anchored residual formulation or ECE calibration check), Doctrine 5 (unadjusted WOWY on/off splits mirror failed on/off approaches), and Doctrine 7 (standalone models killed).

Papers Judged Irrelevant to Beezy

ward-2018-training-load-injury-incidence-football.txt — Ward et al. (2018), "Volume and Intensity are Important Training Related Factors in Injury Incidence in American Football Athletes" (2018 Research Papers Competition / MIT Sloan). Irrelevant to beezy: Fits pooled position-group logistic regressions on 100 Hz wearable inertial sensor metrics (Catapult Minimax S4 Player Load, IMA explosive movements, and >7g impacts per practice minute) across 76 training sessions for one NFL team (n=101 players, 28 non-contact soft-tissue injuries) to explain retrodictive practice-day injury incidence. Team wearable practice telemetry is strictly private club data unavailable to public markets (Doctrine 8), and retrodictive training-day soft-tissue risk has no connection to pre-game market-anchored player-prop or game-line residuals (Doctrines 1, 3, & 7).
