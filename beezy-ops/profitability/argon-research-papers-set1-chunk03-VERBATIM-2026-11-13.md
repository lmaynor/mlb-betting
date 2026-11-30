# Argon verbatim: research papers consult, set 1, chunk 03 (Green & Zwiebel 2016; Heaton & Mitra 2022; Heaton & Mitra 2023) — ran 23:38-23:41 CT, Nov 13, 2026
# Chat: https://gemini.google.com/app/6d8bee5b396ea312 (title: MLB Paper Set Architecture Review)
# Transcription note from the browser lane: mathematical symbols rendered as L = 25, K = 75, R², ECE ≤ 0.015. Ruling 2's paragraph contains a garbled passage in the page transcription (marked [sic] with an ellipsis by the lane); saved exactly as delivered.

Nothing in the attached 3-paper MLB set implies a concrete architecture, modeling, or execution change beezy should adopt (0 ADOPT, 3 REJECT, 0 NEEDS-LUC). All three papers construct standalone, non-market-anchored MLB outcome or classification models on historical Retrosheet or Statcast data without de-vigged multi-book consensus log-odds offsets, probability calibration checks (ECE ≤ 0.015), or soft-line ROI validation.

1. Rolling 25-Attempt "Hot Hand" State & 5-AB Pitch-Around Interaction Features for MLB and Cross-Sport Props

Verdict: REJECT

Papers cited: Green & Zwiebel (2016), "The Hot-Hand Fallacy: Cognitive Mistakes or Equilibrium Adjustments? Evidence from Major League Baseball" (green-2016-hot-hand-fallacy-mlb.txt).

The change in one paragraph: Incorporate trailing 25-attempt performance rates (L = 25 within 10 days, decomposed roughly 50/50 into Bayesian skill learning and transitory streakiness) as standalone "hot hand" predictors across sports, alongside a 5-at-bat recent home-run streak term (hr_ab_1_5) in MLB models to exploit opposing pitchers over-walking recent HR hitters (3.94x the justified walk rate, 31.00x overall intent, and 7.32x the per-plate-appearance "pitch around" walk rate for a 5-AB HR streak), as well as a subsequent hot-batter "pitch around" walk-inflation / at-bat compression effect for batters with recent HRs. This is rejected as a standalone modeling change because Green & Zwiebel estimate unanchored OLS/logit models on 2007–2013 Retrosheet data (4,811 batters, 5,372 pitchers, 3,592,780 plate appearances) without a fixed consensus log-odds offset, without ECE calibration checks, and without demonstrating a pre-registered ROI or soft-line holdout edge. Crucially, the paper's theoretical and empirical equilibrium proof (Section 7.1) serves as a negative result for beezy: hot batting persists only until the betting market / opponent adjusts, so the stranded lifetime of an unanchored hot-hand signal is bounded and should be treated as stale market information.

The gate or spike that proves it: No build warranted now under Doctrine 8 because MLB is out of season and the spike would exceed its 1-day scope without a market prior; if revisited, the cheapest < 1 day offline Python spike is testing whether a hr_ab_1_5 pitch-around walk-inflation / AB-compression interaction term improves held-out paired log-loss over a market-anchored residual baseline with ECE ≤ 0.015 and positive soft-layer ROI at the 3–12 pp gate.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone OLS/logit without a fixed de-vigged multi-book consensus log-odds offset, no calibration or ECE ≤ 0.015 verification), Doctrine 3 (reinforces why NBA/NHL scoring streaks are excluded in favor of NBA threes/rebounds and NHL goalie saves — streak features do not add residual signal beyond the market), and Doctrine 8 (no standalone build without a cheap < 1 day spike).

2. Contrastive BERT-Style Pitch-Sequence Player Form Embeddings & Discrete Form Clustering for MLB

Verdict: REJECT

Papers cited: Heaton & Mitra (2022), "Using Machine Learning to Describe How Players Impact the Game in Baseball" (heaton-2022-ml-player-impact-mlb.txt).

The change in one paragraph: Pre-train separate 8-layer, 8-head bidirectional transformers for batters and pitchers (2048-dim feed-forward networks, GELU activations, 512-dim embeddings) using MLB's 2015–2021 Statcast pitch sequence data (excluding the shortened 2020 season) with contrastive HDBSCAN clustering and K = 75 discrete form IDs, then aggregate each player's most recent 100 game-context pitches into a [CLS] form vector and cluster them into form IDs (K=75 concepts, each averaging 246 pitches) to form paired batter/pitcher form states for unordered matchup inputs, then feed the clustered [CLS] form vectors into K=75 discrete form IDs, and feed their top 5 principal components into tabular game-line or prop classifiers after shape-value SHAP interpretation. This is rejected because the paper evaluates only an unanchored MLB game-winner classifier on 2015–2021 data (84.8% reported game-winner accuracy, but the model learns from outcome-only labels with data leakage: training examples include at-bats that occurred after the game winner was already decided, including a single 2019 game that leaked 92% of observations, as well as individual-player game logs that [sic] and an average L1/L2 diagnostic ...).

The gate or spike that proves it: No spike warranted under Doctrine 8; heavy multi-GPU transformer pre-training is explicitly out of scope under the < 1 day spike rule, and there is no residual evidence to justify it. The cheapest test, if ever revisited, would be a < 1 day offline spike showing the [CLS] form vectors improve held-out paired log-loss over a market-anchored residual baseline with ECE ≤ 0.015.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone game-winner classification without de-vigged multi-book consensus log-odds offsets, no calibration or ECE ≤ 0.015), Doctrine 7 (standalone non-market-anchored models and unanchored latent-state/form mixtures are killed), and Doctrine 8 (no multi-day build without a cheap < 1 day spike rule without prior residual evidence).

3. Pre-Trained Masked-Gamestate Transformer Point Projections for MLB Pitcher Strikeouts & Batter Props

Verdict: REJECT

Papers cited: Heaton & Mitra (2023), "Learning Contextual Event Embeddings to Predict Player Performance" (heaton-2023-contextual-event-embeddings-mlb.txt).

The change in one paragraph: Pre-train a pitch-by-pitch Masked Gamestate Modeling transformer over 10 years of Statcast data (2015–2021, 7,000+ games, 12.5M+ pitches), then attempt to fine-tune the model for MLB player-prop point projections: pitcher strikeout counts and batter expected hits / total bases, using the model's 10-year gamestate embeddings (top 5 principal components) as inputs to tabular regression models. This is rejected because the model is a standalone MSE point forecaster with no de-vigged consensus log-odds offset and no calibration (no probability outputs, hence no ECE ≤ 0.015), near-zero batter R² (0.02–0.06), and worse pitcher strikeout MSE than all three benchmarked US sportsbooks on the 2021 season (5.37 vs. sportsbook MSEs of 4.90–5.36). The authors' headline claim of producing "50% more predictions" (4,856 vs. 3,239) merely reflects scoring unlined starters where sportsbooks offered no market, which creates zero actionable edge.

The gate or spike that proves it: No spike warranted under Doctrine 8; any MLB prop model must output calibrated probabilities (ECE ≤ 0.015) as residuals on top of a fixed multi-book consensus log-odds offset and demonstrate positive soft-line ROI at the 3–12 pp gate before any build.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone MSE count regression rather than a calibrated market-anchored residual model, no ECE ≤ 0.015 verification), Doctrine 7 (standalone non-market-anchored models are killed), and Doctrine 8 (no multi-day transformer build without a cheap < 1 day spike).

Auditable Coverage: Irrelevant Papers in This Set

Irrelevant papers in set1-chunk-03.txt: 0 papers. All three attached files — green-2016-hot-hand-fallacy-mlb.txt, heaton-2022-ml-player-impact-mlb.txt (which evaluates MLB game-winner classification rather than player props, but still falls inside beezy's MLB modeling scope), and heaton-2023-contextual-event-embeddings-mlb.txt — directly address MLB player or game prediction and are ruled REJECT above.
