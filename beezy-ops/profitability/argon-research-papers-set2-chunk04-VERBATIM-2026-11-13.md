# Argon verbatim: research papers consult, set 2, chunk 04 (Kiriazis 2024) — ran 22:58-23:01 CT, Nov 13, 2026

Nothing in Kiriazis (2024) ("A Bayesian two-stage framework for lineup-independent assessment of individual rebounding ability in the NBA", McGill University MSc thesis, July 2023) implies a concrete architecture or model change beezy should adopt (0 ADOPT, 3 REJECT, 0 NEEDS-LUC). While the thesis targets NBA rebounding—one of beezy's two live NBA signal stats under Doctrine 3—it is a standalone, retrospective front-office player-evaluation model fitted via Stan HMC on realized play-by-play stints, with zero market-consensus anchoring, zero pre-game minutes or pace forecasting, and no calibration or betting-market evaluation.

1. Two-Stage Bayesian Logistic + Variable-Category Multinomial Lineup Model for NBA Rebounds

Verdict: REJECT

Paper cited: Kiriazis (2024), "A Bayesian two-stage framework for lineup-independent assessment of individual rebounding ability in the NBA" (McGill University MSc thesis, July 2023), Sections 2.3 & 2.5–2.6.

The change in one paragraph: Replace or augment beezy's NBA rebounds prop model with Kiriazis's two-stage Bayesian factorization, Pr(Player A collects rebound | Missed shot) = Pr(Player A collects rebound | A's team collects rebound) × Pr(A's team collects rebound | Missed shot), where Stage 1 models 10-man stint defensive rebound probability via Bernoulli logistic regression (p_L = sigmoid(∑_{i=1}^5 β_i^D − ∑_{j=1}^5 β_j^O + α) with N(REB%_i, 0.1^2) priors) and Stage 2 models conditional individual rebound share among the five on-court players plus an out-of-bounds "team rebound" baseline via variable-category multinomial logit (p_{Li} = e^{γ_i} / (1 + ∑_{m=1}^5 e^{γ_m})), estimated via Stan MCMC. Although NBA rebounds is an active signal stat under Doctrine 3, this architecture is rejected because it is a standalone per-missed-shot rate model with no de-vigged multi-book consensus offset, leaves missed-shot volume and pre-game player minutes unmodeled, omits home-court advantage, rest days, and garbage time (Section 2.7.3), suffers from shot-blocker out-of-bounds attribution distortion (Section 2.7.2), and had to exclude ~80% of out-of-sample 2021–22 missed shots because any lineup containing a rookie or prior-year low-possession player was dropped from validation (Section 2.6.1).

The gate or spike that proves it: No spike warranted under Doctrine 8; any future lineup-level rebounding adjustment would have to enter as a lightweight feature inside beezy's market-anchored log-odds residual model and beat the locked NBA rebounds baseline on paired held-out log-loss, ECE ≤ 0.015, and soft-book ROI (3–12 pp gate) across full slates without dropping rookie or roster-change lineups.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone model without de-vigged consensus log-odds offset; evaluated only via Hosmer–Lemeshow p-values of 0.015–0.0483 at G = 10 rather than ECE ≤ 0.015), Doctrine 5 (conditions on realized play-by-play stints rather than solving pre-game minutes/rotation uncertainty on a locked frame), Doctrine 7 (standalone non-market-anchored models and on/off RAPM derivatives are killed), and Doctrine 8 (heavy Stan HMC play-by-play fitting violates the cheap-spike-first rule).

2. Two-Step PCA + Gaussian Mixture Model (GMM) Style-of-Play "Replacement Player" Clustering

Verdict: REJECT

Paper cited: Kiriazis (2024), "A Bayesian two-stage framework for lineup-independent assessment of individual rebounding ability in the NBA" (McGill University MSc thesis, July 2023), Section 2.4 & Appendices A–E.

The change in one paragraph: Implement Kiriazis's two-step PCA and EM Gaussian Mixture Model (initialized across 100 random seeds and selected via a listed-position label-homogeneity plus likelihood rank heuristic on nba_api per-100-possession tracking features, splitting traditional centers via 1 PC and non-centers into 4–5 clusters, with n(i)/1000 or n(i)/500 possession-count linear smoothing toward listed-position priors) to pool low-sample NBA players (<1,000 possessions) into shared archetype parameters for prop or minutes modeling. This is rejected because the clustering is unsupervised with respect to the prediction target (grouping players by general offensive/defensive style rather than rebounding or market residuals), depends on arbitrary possession thresholds (1,000 for non-centers, 500 for centers), and breaks down on inter-season roster changes—Kiriazis himself refused to apply his replacement-player parameters to rookies or returning/promoted rotation players (such as Jaren Jackson Jr., Spencer Dinwiddie, and Gary Payton II) in 2021–22, forcing him to discard 80% of out-of-sample missed shots (Section 2.6.1).

The gate or spike that proves it: No spike warranted; empirical-Bayes shrinkage toward position-informed priors inside a market-anchored residual model already handles low-sample players without discarding games involving rookies or newly promoted starters.

Doctrine conflicts: Conflicts with Doctrine 1 (unsupervised generative archetype pooling rather than market-anchored residual learning), Doctrine 5 (does not solve low-sample or returning-player minutes forecasting on beezy's locked frame), and Doctrine 8 (adds multi-stage EM clustering overhead with no pre-registered calibration or log-loss bar).

3. Teammate Rebounding Crowding-Out & Rank-Discordance (β vs. γ) Covariates for Absence Redistribution

Verdict: REJECT

Paper cited: Kiriazis (2024), "A Bayesian two-stage framework for lineup-independent assessment of individual rebounding ability in the NBA" (McGill University MSc thesis, July 2023), Sections 2.3.3, 2.6.2–2.6.3, & 2.7.2–2.7.3.

The change in one paragraph: Extract player-level "team rebounding contribution" (β) versus "individual rebound collection" (γ) discordance ranks (separating box-out enablers such as Steven Adams from uncontested collectors such as Andre Drummond or defensive-rebound-funneled ball-handlers) to adjust teammate rebound redistribution when a starter is ruled out. This is rejected because Kiriazis explicitly demonstrates in Section 2.7.3 ("Validity of the constant rebounding ability assumption") that player rebounding parameters are not invariant to lineup context—citing Draymond Green and Kevon Looney, he notes that remaining players actively change their rebounding aggressiveness when a starting center sits, causing his constant-parameter model to systematically underestimate teammate rebound surges—while Section 2.7.2 shows that shot-blockers (Rudy Gobert, Hassan Whiteside) and rim-attacking guards (Ja Morant) receive distorted β estimates because blocked shots swatted out of bounds register as offensive team rebounds.

The gate or spike that proves it: No spike warranted; any injury-redistribution covariate for NBA rebounds must be estimated from leakage-free pre-game absence data and clear a paired log-loss and soft-layer ROI gate (3–12 pp) over the de-vigged consensus offset on held-out NBA rebounds lines.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone latent player parameters rather than market-anchored residuals), Doctrine 5 (on/off player-impact adjustments already failed their 10% error-reduction bar in Arm S), and Doctrine 7 (on/off and standalone player-rating formulations are killed).

Doctrinal Conflicts & Previously Killed Tracks

Killed Track — Standalone Models & On/Off Player-Impact Ratings (Doctrines 5 & 7): Kiriazis (2024) is a direct nonlinear extension of Rosenbaum's (2004) APM and Sill's (2010) RAPM. Standalone (non-market-anchored) models anywhere searched (Doctrine 7) and on/off player-impact adjustments (Doctrine 5, Arm S ridge refit at 6.7% error reduction vs. 10% bar) are already killed and must not be resurrected.

Precise New Evidence Added by Kiriazis (2024): The thesis adds two statistical refinements to linear RAPM: (1) a two-stage log-odds factorization (Pr(Team Reb | Miss) × Pr(Player Reb | Team Reb)) that captures diminishing returns when stacking strong rebounders and separates box-out team impact (β) from individual board collection (γ); and (2) informative Normal priors centered on empirical individual rebounding rates (N(REB%_i, 0.1^2)) paired with PCA+GMM replacement-player pooling. However, it adds zero new evidence on betting-market efficiency or pre-game prop forecasting: it never compares predictions against closing or soft bookmaker odds, reports no log-loss, Brier, or ECE metrics, discards ~80% of out-of-sample 2021–22 stints, and concedes that constant parameters fail under teammate substitution shifts.

Other Doctrinal Contradictions: Kiriazis's own caveats reinforce rather than overturn beezy's doctrines—specifically, his admission that static on/off parameters fail to capture behavioral role shifts when a starter sits (Section 2.7.3) aligns with beezy's rejection of static on/off adjustments in Doctrine 5.

Relevance Judgment

Judged irrelevant to beezy's production architecture and modeling roadmap. Although Kiriazis (2024) studies NBA rebounding—one of beezy's two live NBA signal stats under Doctrine 3—it is a descriptive front-office trade and roster-evaluation tool (e.g., analyzing the Timberwolves' Rudy Gobert acquisition) conditioned on realized play-by-play stints rather than a pre-game sports-betting forecasting model. Because it omits market-consensus anchoring (Doctrine 1), leaves pre-game minutes and shot-volume generation unsolved (Doctrine 5), excludes ~80% of out-of-sample game stints involving rookies or newly promoted players, and provides zero calibration (ECE), log-loss, CLV, or soft-book ROI evidence, it warrants zero engineering cycles.
