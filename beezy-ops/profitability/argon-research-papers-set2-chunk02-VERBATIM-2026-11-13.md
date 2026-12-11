# Argon verbatim: research papers consult, set 2, chunk 02 (Devlin; Ding) — ran 22:58-23:02 CT, Nov 13, 2026

Neither remaining paper in set2-chunk-02.txt implies a concrete architecture or model change beezy should adopt (0 ADOPT, 2 REJECT, 0 NEEDS-LUC; 2 papers ruled, 2 skipped). Both papers are descriptive or standalone retrospective studies lacking multi-book consensus log-odds offsets, walk-forward calibration (ECE ≤ 0.015), and soft-line economic validation.

1. Orthogonal Spectral Decomposition (SCLP) of NBA Lineup & Subgroup Plus-Minus

Verdict: REJECT

Papers cited: Devlin & Uminsky (2020), "Identifying group contributions in NBA lineups with spectral analysis" (devlin-2020-identifying-group-contributions-nba-lineups.txt).

The change in one paragraph: Project NBA lineup plus-minus functions onto the six mutually orthogonal eigenspaces of the Johnson graph J(15,5) (L(X) = V0 ⊕ V1 ⊕ V2 ⊕ V3 ⊕ V4 ⊕ V5) and normalize Mallows' inner-product projections by log-possessions (Spectral Contribution per Log-Possession, S15). This is rejected because the authors explicitly frame spectral analysis as a non-model-based retrospective tool for describing what happened, not a forecasting model (Sections 1, 5, & 8). It fits an entire season of realized lineup plus-minus in-sample without opponent-strength or garbage-time adjustment, breaks down under NBA rotation sparsity (out of 3,003 possible 5-man combinations, ~236–255 play fewer than 10 possessions and only 12–13 play >100 possessions, while even a 2,572-possession triple exhibits a bootstrap plus-minus standard deviation of 82.8 around a mean of 145.9, Section 5 & Section 7), and produces team net-margin scores rather than player three-point or rebound prop distributions. This touches already-failed and killed tracks (Doctrine 5: Minutes Program on/off ridge refit failed its 10% error-reduction bar at 6.7%; Doctrine 7: standalone non-market-anchored models killed) and adds zero out-of-sample predictive or market-residual evidence to reopen either.

The gate or spike that proves it: No spike warranted under Doctrine 8; any future teammate-interaction feature for NBA threes/rebounds or minutes would first have to be computed strictly walk-forward from free play-by-play data and either beat the 10% error-reduction bar on beezy's locked same-case Minutes frame (Doctrine 5) or deliver a statistically significant paired log-loss gain over the de-vigged multi-book consensus offset with ECE ≤ 0.015 (Doctrine 1).

Doctrine conflicts: Conflicts with Doctrine 1 (standalone team-margin decomposition with no de-vigged multi-book consensus log-odds offset and no calibration check), Doctrine 3 (NBA live signal is threes and rebounds only; points/team margin are non-signal), Doctrine 5 (pooled on/off rotation adjustments already failed pre-registered minutes bars and require locked same-case grading), and Doctrine 7 (standalone models killed).

2. Trailing Shot-Window Save-Percentage Mean-Reversion & 4-Day Workload Flags for NHL Goalie Saves

Verdict: REJECT

Papers cited: Ding, Cribben, Ingolfsson, & Tran (2024/2025), "Do NHL goalies get hot in the playoffs? A Bayesian multi-level logistic regression study" (ding-2025-do-nhl-goalies-get-hot.txt).

The change in one paragraph: Incorporate a goaltender's trailing 120-shot save-percentage deviation from his trailing 840-shot baseline (x_ij' = SV%120 − SV%840) to fade "hot" goalies (or back "cold" goalies) and add a heavy-workload indicator (> 60 shots in the last 4 days) into beezy's live NHL goalie saves model. This is rejected because Ding et al. fit a standalone per-shot logistic regression on 2008–2016 NHL data that never tests that deviation against market-anchored residuals, walk-forward log-loss, ECE, or economic ROI. Economically, a 95-percentile swing in recent save-percentage deviation (−4.76 pp to +3.93 pp) moves next-shot save probability by only 0.91 pp (≈0.27 saves over a 30-shot game), roughly 28% of the estimated slope (β̄ = −0.51 out of −1.82) is a mechanical backward-window centering artifact proven by the authors' own permutation test (Section 3.5), and the 4-day heavy-workload covariate is statistically null (posterior mean +0.03, 90% CI [−0.08, +0.14], Table 1). As a negative guardrail on beezy's sole live NHL signal (Doctrine 3), the paper's null hot-hand result actually reinforces excluding any hot/cold streak adjustment: measurable covariates—Anderson's opponent shooting talent (−6 pp), shot distance (20 pp spread), shot angle (8 pp spread), and penalty-kill strength (−3 pp)—are what actually move per-shot save rates.

The gate or spike that proves it: No spike warranted under Doctrine 8; any candidate feature for NHL goalie saves would have to be built from already-banked free NHL play-by-play/shot data and clear a paired log-loss improvement over the de-vigged consensus log-odds offset with ECE ≤ 0.015 (Doctrine 1) plus positive soft-layer ROI (Doctrine 4) on held-out regular-season closing lines.

Doctrine conflicts: Conflicts with Doctrine 1 (standalone per-shot probability model without multi-book consensus log-odds offset or ECE verification), Doctrine 3 (NHL trained signal is full-game goalie saves only, whereas this models per-shot playoff save probability without shot volume), Doctrine 7 (standalone non-market-anchored models killed), and Doctrine 8 (do not spend build cycles on a ~0.27-save unanchored effect already priced into consensus goalie lines).

Auditable Chunk Coverage (Irrelevant & Skipped Papers in set2-chunk-02.txt)

Irrelevant papers in this chunk: None (0 papers)—both non-skipped papers (devlin-2020-identifying-group-contributions-nba-lineups.txt and ding-2025-do-nhl-goalies-get-hot.txt) directly concern active beezy modeling domains (NBA lineups/on-off and NHL goalie saves) and are ruled REJECT above.

Skipped papers in this chunk (already ruled in prior chat):

1. constantinou-2021-investigating-efficiency-asian-handicap-football.txt — Constantinou (2021/2022), "Investigating the efficiency of the Asian handicap football betting market with ratings and Bayesian networks" (Journal of Sports Analytics 8(3): 171–193); previously ruled REJECT (standalone soccer model with non-temporal LOOCV look-ahead leakage; Doctrine 7 soccer kill upheld).

2. deshpande-2016-estimating-nba-player-s-impact.txt — Deshpande & Jensen (2016), "Estimating an NBA player's impact on his team's chances of winning" (arXiv:1604.03186v1); previously ruled REJECT (retrospective shift-level WPA Impact Score with r = 0.242 YoY stability, unsuitable for forecasting; Doctrines 1, 5, and 7).
