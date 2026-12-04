# Packet — Why the NBA 10+ milestone marginals run hot: causes, diagnostics, fix

Consult date: Nov 19, 2026. Reviewer: Argon/Neon (web lane). Please hold until you have the complete packet; it is a single message.

## Labeling discipline (standing, agreed Nov 18)

Label every number in your answer one of three ways: traced to this packet by section, "[Argon estimate — basis: ...]", or "[Unverified — not in packet]". An unlabeled number is treated as unverified on our side. If your answer changes any value, threshold, or default from a prior ruling of yours, tag it inline [REVISION OF ...] with old value, new value, and basis, and add a Supersedes/Revisions block at the top of the ruling.

## 1. The decision this consult informs

The RES-15 breadth examination (Nov 18, 2026) re-priced the NBA double-double (DD) and triple-double (TD) constructs with RES-12 Run 1's **measured** correlations in place of the shipped table values. The corrected linkage moved prices ~9–10% — and changed no verdict, because **the Form A distributions' own 10+ marginals overpredict realized rates**. The defect is in the marginals, not the linkage. These same marginals feed every milestone price we serve (10+ points/rebounds/assists and the DD/TD constructs built on them), so the cause matters beyond the constructs. We need: a ranked cause list, a diagnostic protocol that separates the causes on banked data, and a fix that composes with the copula pricing and with the divergence monitor you specified Nov 18.

## 2. Evidence (traced)

Source: RES-15 fresh work A; outputs in breadth-exam-outputs/ddtd/ (ddtd_summary.json, ddtd_calibration.csv, ddtd_rows.parquet). Population: **12,818 NBA player-games** carrying all three frozen Form A distributions (points, rebounds, assists) with realized outcomes, Jan 2025 – Nov 2026 (copula population n=12,681 after one degenerate row). Marginals priced with the production pop screen's own tail function; joints from a Gaussian copula under three correlation sets. Copula validated against scipy's multivariate normal CDF (max error 2.2e-05); the independence case reproduces the product formula exactly (max abs err 2.2e-16).

**Marginals — mean fair P(10+) vs realized rate, same player-games:**

| Stat | Mean fair | Realized | Gap |
|---|---|---|---|
| Points 10+ | 57.72% | 58.30% | **−0.58pp (clean)** |
| Rebounds 10+ | 9.87% | 8.80% | **+1.07pp hot** |
| Assists 10+ | 2.88% | 2.28% | **+0.60pp hot** |

**Joints — mean fair vs realized (copula population, realized DD 8.87%, TD 0.449%):**

| Construct | Shipped table | Measured correlations | Independence |
|---|---|---|---|
| DD fair | 9.62% | 10.42% | 9.03% |
| TD fair | 0.513% | 0.563% | 0.348% |

- Measured correlations raise DD fair +8.4% relative and TD fair +9.6% relative vs shipped — direction as expected from Run 1 (DD components measured 0.416 pts×reb and 0.439 pts×ast at literal 10/10 lines vs the table's 0.18; milestone correlation measured 0.256 vs 0.22). But **every variant overpredicts the realized rate**, including independence for DD (9.03% vs 8.87%). Stacking a larger correlation on hot marginals moves the joint further from reality.
- **Decile structure (DD at measured correlations):** the overprediction is concentrated in the upper-middle deciles — decile 6: fair 8.74% vs realized 5.44%; decile 7: 14.12% vs 9.86%; decile 8: 22.91% vs 16.56%; decile 9: 46.59% vs 44.87% (near-calibrated at the very top). The bottom deciles *underpredict* (decile 0: fair 0.07% vs realized 0.87%).
- **Market subset (n=2,580 player-games carrying Action Network 10+ milestone prices for all three stats):** realized DD 11.6%; the books' three milestone prices multiplied imply 16.2% (the one-sided milestone hold LAD-05 measured); our measured-correlation fair 14.4%, shipped 13.6%.
- Corroborating record: LAD-05 (Nov 16, 2026) found one-sided milestone prices imply ~4.5–5.4pp more probability than realized exceedance while our distribution is calibrated to ~1pp overall — but the slices where fair is high run 6–16pp below prediction (winner's-curse signature, also seen in LAD-04). RES-10 found zero NBA milestone pops at any book, side, or gate.
- Points being clean while rebounds and assists run hot is itself evidence: the three marginals come out of the same Form A machinery on the same player-games.

## 3. Constraints

- ECE ≤ 0.015 is standing calibration doctrine for served probabilities; any proposed recalibration layer must state its effect on ECE, not just on the 10+ slice.
- The fix must compose with (a) Gaussian-copula joint pricing (the DD/TD constructs and SGP proxies consume these marginals) and (b) the divergence monitor from your Nov 18 Green ruling (RUL-20261118): its check (ii) uses the trailing empirical hit rate p̂_emp at the exact line (n_emp ≥ 8 same-season, same-team) as a *corroborating* trigger — quarantine requires a two-sided exact binomial p < 0.01 under P_fair (or gap > 0.18 mid-range / ratio > 3.0× tail) AND (n_sharp < 2 OR p̂_emp closer to P_sharp than to P_fair). A marginal fix that changes P_fair changes what check (ii) tests against; address the interaction explicitly.
- No production values change on the basis of this consult alone; the output is a diagnostic protocol and a fix design to be pre-registered and measured.

## 4. Questions

Q1. **Ranked candidate causes.** Rank these (and add any we missed) by prior likelihood given the evidence pattern — points clean, rebounds +1.07pp, assists +0.60pp, overprediction concentrated in upper-middle deciles with underprediction at the bottom: (a) blend construction for milestone stats (the market-anchored blend weight behaves differently in the 10+ tail than at the main line); (b) distribution tail shape (the fitted family is too heavy-tailed for counting stats with role-driven ceilings); (c) role/minutes drift inside the blend window (the window averages over rotation states, inflating P(10+) for players whose current role is smaller — a mixture effect); (d) market-anchor asymmetry at milestone lines (one-sided milestone prices carry the 4.5–5.4pp hold LAD-05 measured, and any anchor contamination pulls fair up). For each cause, state the signature it would leave in the decile table above.

Q2. **Diagnostic protocol.** For each cause in Q1: the exact computation on banked data that indicts or clears it — population, conditioning variables (e.g., projected minutes band, blend weight, days since role change, starter vs bench), statistic, and the decision rule (what result indicts, what clears). The protocol must be runnable on the frozen Form A frames and box-score masters we already bank; flag anything that needs data we do not have as a data ask, not an assumption.

Q3. **Mixture test specifically.** The decile shape (bottom underpredicts, upper-middle overpredicts, top calibrated) is what a minutes/role mixture would produce. Design the sharpest single test of (c): e.g., recompute the marginal gaps conditioned on realized minutes vs projected minutes, or on within-window minutes variance. What gap pattern across those conditions confirms the mixture story vs a pure tail-shape story?

Q4. **The fix.** Specify the correction, in order of preference: per-stat marginal recalibration (parametric shrink of the 10+ tail), a tail-specific shrinkage keyed to the marginal's own level, an isotonic recalibration layer per stat, or a construction change (e.g., minutes-conditioned mixture components). State where it applies (at distribution construction, or as a post-layer on served marginals), what it does to the main-line probabilities (which are clean for points and are the PRD-04 officials' inputs), and how its parameters are estimated without fitting on the judgment panels.

Q5. **Composition with the copula.** After marginal recalibration, do the Run 1 measured correlations (0.416 / 0.439 / milestone 0.256) remain the right linkage inputs, or does recalibration change what the copula should consume? Address the tetrachoric subtlety: the measured correlations were estimated on realized outcomes, while the copula consumes model marginals.

Q6. **Composition with the divergence monitor.** If P_fair at milestone lines drops by roughly the measured hot gaps after recalibration, what happens to check (ii)'s quarantine rate and to cases like the Nov 18 Green leg (which quarantined on both checks)? Should the monitor's empirical check use recalibrated P_fair, raw P_fair, or both during a transition window — and how do we avoid the recalibration silently absorbing the exact model failures the monitor exists to catch?
