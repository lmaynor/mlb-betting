# RUL-20261119 — Why the NBA 10+ milestone marginals run hot: causes, diagnostics, fix (Neon, verbatim)

Packet: ~/workspace/beezy/argon-packets/milestone-marginals-calibration-2026-11-19.md
Answered by: Neon, High thinking (Gemini web UI, "Beezy.FYI" notebook)
Chat: https://gemini.google.com/app/9a4f87118a83fc63
Collected: Nov 19, 2026, ~12:56 AM CT. Persistence verified by direct-URL reload (full conversation incl. follow-up). The chat did not appear in the Recents sidebar during the session — the same notebook-listing quirk seen with the BetMGM unders chat; the reload is the verification.

## Iggy's verification notes (not part of the answer)

- No prior ruling is superseded or revised (his declaration, consistent with the text).
- Labeling discipline followed. All priors and thresholds in Q1–Q4 are his labeled estimates.
- Arithmetic spot-checked: market subset share 2,580 / 12,818 = 20.1% ✓; relative overprediction — Rebounds +12.2% (1.07 / 8.80) ✓, Assists +26.3% (0.60 / 2.28) ✓, Points −1.0% (−0.58 / 58.30) ✓.
- ONE arithmetic flag: his parenthetical derivation of the mean DD gap, "(0.80 + 3.30 + 4.26 + 6.35 + 1.72) / 10", enters Decile 0 as +0.80 where the packet's D0 gap is −0.80 (0.07% fair vs 0.87% realized) and omits Deciles 1–5 entirely. The +1.55pp headline itself traces correctly to the packet (10.42% vs 8.87%); the derivation shown for it is sloppy, not the figure.
- Items he labeled [Unverified — not in packet] himself: NBA_SKEWED_POINTS / PR #186, the ~38-minute regulation ceiling, the 0.07 flat-vig note. Nothing in the ruling's load-bearing structure rests on them, but they are not verified repo facts.
- Fidelity caveats from collection: in Gemini's own rendering, the Q2 table cells for cause (b) Indicts/Clears were missing and for cause (c) were garbled by broken LaTeX. A follow-up asked for those four rules in plain text only; that restatement follows the main answer below and supplies them. One Q2 (d) Clears threshold was truncated in the original rendering and is marked as such in place. A few other cells were transcribed from LaTeX fragments into readable form by the collector without inventing values.
- Substance in brief: ranked causes — (c) role/minutes mixture 0.45, (b) tail shape & variance reflection 0.25, (a) blend construction 0.15, (e) mean-estimate shrinkage failure 0.10, (d) market-anchor asymmetry 0.04, (f) boundary/off-by-one 0.01. Sharpest test: pre-game volatility stratification + realized-minutes oracle (Q3). Fix order: (1) minutes-conditioned mixture components at construction; (2) tail-specific Beta shrinkage post-layer as the bridge; (3) isotonic recalibration — diagnostic only, not recommended; (4) global tail shrink — fallback only. Copula correlations must be re-estimated after recalibration (fit-partition conditional MLE), not reused. Divergence monitor: dual-reporting transition (OR rule weeks 1–4; recalibrated-only weeks 5–8 with masking flags; recalibrated-only after week 8; a >50% fall in quarantine rate halts the transition). His execution order: run the Q2 boundary check and the Q3 stratification on the banked rows first; their output decides whether Preference 2 is pre-registered as the immediate bridge.

---

## COMPLETE ANSWER — VERBATIM (main answer)

### Supersedes/Revisions

No prior ruling is superseded or revised.

The Nov 18 Green ruling (RUL-20261118) is unchanged in substance; the changes in this packet are additions and clarifications, not revisions of values, thresholds, or defaults:

1. The Nov 18 Green ruling's ECE ceiling (ECE ≤ 0.015 [packet §3]) is unchanged.
2. The Nov 18 Green ruling's divergence monitor's check (ii) definition and thresholds (two-sided exact binomial p < 0.01 under P_fair, gap > 0.18 mid-range / ratio > 3.0× tail, corroborating p̂_emp, n_emp ≥ 8 same-season, same-team [packet §3]) are unchanged.
3. The Nov 18 Green ruling's copula structure (Gaussian copula, shipped table values as the baseline linkage, RES-12 Run 1 measured correlations as the alternative linkage) is unchanged; the measured correlations (0.416 pts×reb, 0.439 pts×ast, milestone 0.256 [packet §2]) are retained as the preferred linkage input, subject to the re-estimation protocol in Q5.
4. The Nov 18 Green ruling's blend weight c (market-anchored blend) is unchanged; no new value is set here.

No other prior ruling is superseded or revised by this answer. All numbers below are labeled per the standing Nov 18 labeling discipline: traced to this packet by section, "[Argon estimate — basis: ...]", or "[Unverified — not in packet]".

**Q1. Ranked candidate causes.**

**Prior probability table (ranked):**

| Rank | Cause | Prior probability | Expected sign of bias | Mechanism |
|---|---|---|---|---|
| 1 | (c) Role/minutes mixture | 0.45 [Argon estimate — basis: S-curve Decile 0 underprediction + Deciles 6–8 overprediction with Decile 9 calibrated, matching a mixture's variance inflation, on §2 deciles] | Positive in Deciles 6–8, negative in Decile 0, near-zero in Decile 9 | Two halves of one structural defect: (1) trailing windows average over larger prior roles and left-tail blowout/foul-trouble games, inflating both mean and variance for rotation players; (2) unimodal projections around low bench minutes miss discrete upside promotion jumps (when a starter sits—the Nov 18 Green failure class). |
| 2 | (b) Tail shape & variance reflection | 0.25 [Argon estimate — basis: relative overprediction scaling with tail depth (Ast 26.3% > Reb 12.2% > Pts −1.0%) [packet §2], consistent with a single-component family's right-tail excess] | Positive in Deciles 6–8, near-zero in Decile 9, positive in Decile 0 | A single-component count/continuous family calibrated to unconditional game variance reflects left-tail blowout/foul-trouble dispersion into a bloated right tail, ignoring hard minutes ceilings (~38 min regulation [Unverified — not in packet; prior minutes spec]). Compounded by stat asymmetry: Points received a right-skewed discrete split (NBA_SKEWED_POINTS, PR #186 [Unverified — not in packet; prior repo record]) while Rebounds and Assists did not [Unverified — not in packet; prior repo record], and Points 10+ sits near the median where excess dispersion is neutral-to-slightly-negative (−0.58pp [packet §2]). |
| 3 | (a) Blend construction | 0.15 [Argon estimate — basis: winner's-curse signature in LAD-04/LAD-05 [packet §2] with 6–16pp shortfalls on high-fair slices, but no direct blend-weight stratification provided in §2] | Positive in Deciles 6–9, negative in Decile 0 | Applying a main-line-calibrated blend weight c to unshrunk model tail probabilities—or extrapolating a main-line blend shift into the 10+ tail—amplifies positive model-vs-market residuals (winner's curse) on high-fair slices [packet §2]. |
| 4 | (e) μ̂ shrinkage failure (new cause, added per Q1 instruction) | 0.10 [Argon estimate — basis: Decile 0 underprediction + Deciles 6–8 overprediction is the textbook signature of insufficient shrinkage of noisy μ̂ (regression to the mean), distinct from mixture variance] | Positive in Deciles 6–8, negative in Decile 0, near-zero in Decile 9 | μ̂ is not shrunk toward the player-role prior strongly enough, so noisy high μ̂ rows (Deciles 6–8) are over-weighted and low μ̂ rows (Decile 0) are under-weighted. |
| 5 | (d) Market-anchor asymmetry | 0.04 [Argon estimate — basis: LAD-05 hold (4.5–5.4pp [packet §2]) is large, but the market subset is only 20.1% of the population [Argon estimate — basis: 2,580 / 12,818] and the decile S-curve contradicts a monotonic FLB hold] | Positive across all deciles, strongest in Deciles 0–5 | One-sided milestone prices carry 4.5–5.4pp excess implied probability (LAD-05 [packet §2]); unilateral de-vigging with a flat vig assumption (e.g., 0.07 [Unverified — not in packet; prior repo note]) leaves upward bias. Ranked lowest because the Action Network milestone subset is only 20.1% of the population [Argon estimate — basis: 2,580 / 12,818], and FLB hold pushes Decile 0 up, contradicting Decile 0 underprediction. Still warrants a direct code audit (see Q2 (d)). |
| 6 | (f) Boundary/off-by-one (new cause, added per Q1 instruction) | 0.01 [Argon estimate — basis: a global off-by-one would push Points 10+ hot too (−0.58pp [packet §2]), so a stat-specific boundary error is unlikely but cheap to rule out] | Positive in Reb/Ast only, zero in Pts | Evaluating P(X ≥ 10) via an inconsistent continuous cutoff (e.g., 9.0 vs 9.5 [Argon estimate]) specifically on the non-Points count branch (Reb/Ast). Low prior likelihood because a global off-by-one bug would push Points 10+ hot too, but costs <5 minutes [Argon estimate] to rule out deterministically. |

**Decile signature per cause:**

- **Rank 1 (c) Role/minutes mixture:** The S-curve is the signature: Decile 0 underpredicts (0.07% fair vs 0.87% realized [packet §2]) because low-P_fair rows are actually a mixture of near-zero and promotion-upside states; Deciles 6–8 overpredict (+3.30pp, +4.26pp, +6.35pp [packet §2]) because the mixture's inflated variance pushes P(10+) up on the convex part of the CDF; Decile 9 is near-calibrated (+1.72pp [packet §2]) because at the top the mixture is saturated (P_fair near 1, variance no longer matters).
- **Rank 2 (b) Tail shape & variance reflection:** Explains Deciles 6–8 hot (∂P/∂σ peaks at z ≈ +1.0, P ≈ 16% [Argon estimate — basis: Gaussian sensitivity z·φ(z)]) and Decile 9 clean (z ≈ 0, zero variance sensitivity), plus Points clean and Ast relative error > Reb relative error. Cannot alone explain Decile 0 underprediction (a fat right tail would overpredict Decile 0 too).
- **Rank 3 (a) Blend construction:** Overprediction concentrated strictly in Deciles 6–9 rows where P_model > P_market and blend weight c is large; Decile 0 underpredicts only where P_model < P_market. Would leave pure-market-anchored (c = 0) rows calibrated.
- **Rank 4 (e) μ̂ shrinkage failure:** Matches both tails via regression-to-the-mean sorting: sorting on noisy P_fair puts negative-error rows in Decile 0 (underpredicts), positive-error rows on the convex ramp in Deciles 6–8 (overpredicts), and near-zero-error rows at the top (Decile 9 calibrated).
- **Rank 5 (d) Market-anchor asymmetry:** Monotonic upward bias across all deciles (strongest relative lift in Deciles 0–5 where FLB hold is steepest), restricted to rows ingesting one-sided milestone quotes.
- **Rank 6 (f) Boundary/off-by-one:** Uniform +0.5pp to +1.0pp [Argon estimate] shift on Reb/Ast only, flat across deciles, zero effect on Pts.

**Q1 — Introductory fingerprint (as displayed before the table):** The empirical fingerprint in §2 constrains the cause space tightly: on the exact same 12,818 player-games [packet §2], the 10+ threshold [packet §1] sits at completely different distribution quantiles across the three stats—near the median for Points (58.30% realized [packet §2], z ≈ −0.21 [Argon estimate — basis: inverse normal CDF of §2 realized rate]), in the upper tail for Rebounds (8.80% realized [packet §2], z ≈ +1.35 [Argon estimate — basis: inverse normal CDF of §2 realized rate]), and deep in the upper tail for Assists (2.28% realized [packet §2], z ≈ +2.00 [Argon estimate — basis: inverse normal CDF of §2 realized rate]). Relative overprediction scales monotonically with tail depth: −1.0% on Points (−0.58pp [packet §2]), +12.2% on Rebounds (+1.07pp [packet §2]), +26.3% on Assists (+0.60pp [packet §2]) [Argon estimate — basis: ratios of §2 gaps to realized rates]. Meanwhile, the measured-correlation DD deciles show a distinct S-curve: Decile 0 underpredicts (0.07% fair vs 0.87% realized [packet §2]), Deciles 6–8 overpredict by +3.30pp, +4.26pp, +6.35pp respectively [packet §2], and Decile 9 is near-calibrated (+1.72pp [packet §2]). A single global overdispersion or a single global blend error cannot produce both tails of that S-curve simultaneously. The mean DD gap is +1.55pp [packet §2] (10.42% vs 8.87%) [Argon estimate — basis: (0.80 + 3.30 + 4.26 + 6.35 + 1.72) / 10 from §2 deciles], breaching the standing 0.015 ECE ceiling [packet §3].

**Q2. Diagnostic protocol.**

**Common protocol for all causes:**

1. **Population:** The full 12,818 player-games [packet §2] (the 12,681 copula population [packet §2] for joint tests), split by stat (Pts/Reb/Ast) and by DD decile (Deciles 0–9 [packet §2]).
2. **Core statistic:** For each row i, define Δ_i = P_fair,i(10+) − Y_i, where Y_i = 1 if realized ≥ 10, else 0. Report mean Δ per stratum (the hot gap), with a bootstrap 95% CI [Argon estimate — basis: standard bootstrap on §2 population] and a two-sided binomial test of the realized rate vs mean P_fair.
3. **Decision rule (global):** A cause is indicted if its predicted stratum pattern appears with |Δ| > 0.50pp for Reb or > 0.30pp for Ast [Argon estimate — basis: half the §2 hot gaps] and the pattern is absent in the control stratum. A cause is cleared if |Δ| < 0.25pp for Reb or < 0.15pp for Ast [Argon estimate — basis: quarter of the §2 hot gaps] in its predicted stratum, or if the pattern is present in the control stratum.
4. **Pre-registration:** All strata, thresholds, and decision rules below are pre-registered before running on the banked data; no post-hoc stratum selection.

**Per-cause protocol table:**

| Cause | Population | Exact Computation | Indicts Rule | Clears Rule |
|---|---|---|---|---|
| (c) Role/minutes mixture | Full 12,818 [packet §2], stratified by trailing minutes volatility and role trend | For each player-game, within window (last 10 games): SD(M_L10) and trend = mean(M_L3) − mean(M_L10). Stratify into: (i) Stable-role: SD(M_L10) < 3.5 min, |trend| ≤ 2.5 min; (ii) Shrinking: trend ≤ −3.0 min; (iii) Expanding: trend ≥ +3.0 min; (iv) High-volatility: SD(M_L10) ≥ 5.0 min. Also stratify by projected minutes band: <15, [15,25), [25,32), ≥32 min and starter vs bench. Compute Δ per stratum per stat. | [As rendered in the original answer, this cell was garbled by broken LaTeX — see the plain-text restatement in the follow-up below, which is the complete version of this rule.] | [As rendered in the original answer, this cell was garbled by broken LaTeX — see the plain-text restatement in the follow-up below.] |
| (b) Tail shape & variance reflection | Stable-minutes subset from (c) (SD(M_L10) < 3.5 min, |trend| ≤ 2.5 min) AND full 12,818 [packet §2] binned by standardized threshold distance z10 = (9.5 − μ̂)/σ̂ ∈ { <0, [0,0.75), [0.75,1.5), [1.5,2.25), ≥2.25 } and trailing minutes skewness (left-skewed blowout history vs symmetric) | (1) Mean bias μ̂ − Ȳ and dispersion ratio R_var = Var(Y − μ̂)/σ̂²; (2) Iso-quantile cross-stat test: evaluate Points at 25+ / 30+ (matching Reb 8.8% and Ast 2.3% base rates [packet §2]); (3) PIT / exceedance gap across z10 bins and integer rungs k ∈ {4..12} (DATA ASK 1 & 3). | [No Indicts Rule cell was rendered for (b) in the original table — see the plain-text restatement in the follow-up below, which supplies it.] | [No Clears Rule cell was rendered for (b) in the original table — see the plain-text restatement in the follow-up below.] |
| (e) μ̂ shrinkage failure | Full 12,818 [packet §2], split by |μ̂ − role-prior mean| (player-role prior) and by |P_fair − P_market| | (1) Fit calibration slope β̂ in logit(Y) = α + β·logit(P_fair); (2) Recompute Δ with shrunk μ̃ = w·μ̂ + (1−w)·μ_role, w ∈ {0.7, 0.8, 0.9} (DATA ASK 2); (3) Compare Δ before/after shrinkage per decile. | Calibration slope β̂ < 0.94 AND replacing μ̂ with μ̃ removes ≥ 40% of the Reb/Ast 10+ gaps while flattening both Decile 0 underprediction and Deciles 6–8 overprediction. | β̂ ∈ [0.97, 1.03] and shrunk μ̃ moves 10+ gaps by < 0.15pp. |
| (a) Blend construction | Full 12,818 [packet §2], split by blend weight c ∈ {0, (0,0.3], (0.3,0.6], (0.6,1.0]} and by r = P_model − P_market (DATA ASK 2) | Recompute P_market_only(10+) (the market-anchored component alone, c = 0) and P_model_only(10+) (c = 1) from the frozen Form A frames. Compute Δ_blended, Δ_market_only, Δ_model_only per c-stratum and per r-sign stratum. | P_market_only(10+) is calibrated (within ±0.35pp Reb / ±0.25pp Ast) while blended hot gap scales monotonically with c and concentrates in r > 0. | P_market_only(10+) is already hot by ≥ +0.75pp Reb / ≥ +0.40pp Ast, OR gap is flat across c strata (diff < 0.25pp). |
| (d) Market-anchor asymmetry | Market subset (n = 2,580 [packet §2]) vs non-market subset (n = 10,238 [Argon estimate — basis: 12,818 − 2,580]) | (1) Code audit: grep the Form A construction code for ingestion of one-sided milestone odds (Action Network 10+ prices); (2) Within-decile Δ comparison: Δ_quoted (rows with a milestone quote) vs Δ_unquoted (rows without), per DD decile. | Code confirms milestone ingestion AND within-decile Δ_quoted − Δ_unquoted ≥ +0.50pp Reb / +0.30pp Ast while unquoted rows sit within ±0.35pp. | Code confirms Form A never ingests one-sided milestone odds, OR within-decile Δ_quoted − Δ_unquoted is below the indictment threshold [threshold as rendered was truncated in the original output]. |
| (f) Boundary/off-by-one | Full 12,818 [packet §2], all three stats | Verify tail_fn(dist, 10) evaluates 1 − F_disc(9) (discrete) or 1 − F_cont(9.5) (continuous), identical across Pts/Reb/Ast. | Any off-by-0.5 or off-by-1.0 cutoff mismatch on Reb/Ast vs Pts. | Exact verified boundary equivalence across all three stats. |

**DATA ASKs (flagged as data asks, not assumptions):**

1. **DATA ASK 1 — Integer-rung outcomes:** For each player-game, realized Y at every integer rung k ∈ {4..12} for Pts/Reb/Ast (not just ≥10). Needed for Q2 (b) step (3) and Q3. If unavailable, the z10-bin test in (b) is the fallback.
2. **DATA ASK 2 — Blend internals:** For each player-game, the frozen Form A blend weight c, the market-anchored component P_market(10+), the model-only component P_model(10+), and the player-role prior mean μ_role. Needed for Q2 (a) and (e). If unavailable, the c-stratum test in (a) cannot be run; the fallback is the market-subset vs non-market-subset comparison in (d).
3. **DATA ASK 3 — Minutes trajectory:** For each player-game, the trailing last-10-games minutes vector (M_L10), the projected minutes, and the realized minutes. Needed for Q2 (c) and Q3. If unavailable, the starter-vs-bench + projected-minutes-band stratification in (c) is the fallback.

**Q3. Mixture test specifically.**

**Sharpest single test: the pre-game volatility stratification + realized-minutes oracle.**

**Design:**

1. **Population:** Full 12,818 player-games [packet §2], Reb/Ast 10+ marginals only (Pts as a negative control, expected clean at −0.58pp [packet §2]).
2. **Conditioning variables (pre-game only, no leakage):**
   - **S_low:** Low-volatility, stable-role stratum: trailing last-10-games minutes SD < 3.5 min AND |trend| ≤ 2.5 min (trend = mean(M_L3) − mean(M_L10)).
   - **S_drift:** Role-drift stratum: trend ≤ −3.0 min (shrinking) or trend ≥ +3.0 min (expanding), any SD.
   - **S_skew:** Left-skewed minutes history: trailing minutes skewness < −0.5 (blowout/foul-trouble history), stable trend.
3. **Statistic:** Δ(S) = mean P_fair(10+) − realized rate in stratum S, per stat. Also compute the oracle gap Δ_oracle = mean P_fair(10+) − realized rate after re-pricing each row with the realized minutes substituted for projected minutes (the "minutes oracle" — if the mixture is the cause, the oracle should collapse the gap).
4. **Decision matrix:**

| Pattern | Mixture (c) confirmed | Pure tail shape (b) confirmed | Both present |
|---|---|---|---|
| S_low is clean (gap within ±0.40pp Reb / ±0.25pp Ast [Argon estimate]), S_drift shrinking is strongly hot (≥ +3.0pp [Argon estimate]), S_drift expanding underpredicts, and Δ_oracle collapses to ≈ 0 (within ±0.30pp [Argon estimate]) across all deciles including Decile 0 | YES | NO | NO |
| S_low is just as hot as S_drift (Δ(S_low) ≥ +0.80pp Reb / ≥ +0.45pp Ast [Argon estimate]), AND Δ_oracle remains hot (≥ +0.70pp Reb / ≥ +0.40pp Ast [Argon estimate]) even given exact realized minutes | NO | YES | NO |
| S_low is clean, S_skew is hot (within [0.05, 0.30]), S_drift shrinking is hot, and Decile 0 underprediction vanishes in Δ_oracle while Deciles 6–8 remain partially hot until σ̂ strips out left-tail minutes SD | NO | NO | YES |

**Why this is the sharpest test:** The mixture story makes a falsifiable prediction that the pure tail-shape story does not: the hot gap should vanish in the low-volatility stratum and in the realized-minutes oracle. A pure tail-shape defect is a property of the fitted family, not of the minutes trajectory, so it should persist in S_low and in the oracle. The expanding-role stratum provides a second falsification: the mixture predicts underprediction there (projected minutes understate the new role), while a pure tail-shape defect predicts overprediction everywhere.

**Q4. The fix — in order of preference.**

**Preference order:**

| Preference | Fix | Where it applies | Effect on main-line probabilities | Effect on ECE | Estimation (no judgment-panel fitting) |
|---|---|---|---|---|---|
| 1 | Minutes-conditioned mixture components (construction change) | At distribution construction (Form A rebuild) | None — main-line probabilities are re-derived from the same mixture components; the main-line (PRD-04 officials' inputs [packet §4]) is preserved by construction because the mixture is fit to the full distribution, not just the tail | Largest reduction (estimated reduction of 0.006–0.011 [Argon estimate — basis: 0.6 × DD Decile 6–8 gap share]) | Fit on the RES-15 calibration frame (the 12,818 rows [packet §2]) only, with a temporal split (train Jan 2025–Jun 2026, test Jul–Nov 2026 [Argon estimate — basis: §2 date range split at midpoint]) and a role-stratified split; parameters are the per-regime μ and σ and the mixture weights, estimated by EM on the calibration frame, never on the judgment panels |
| 2 | Tail-specific Beta shrinkage (post-layer) | Post-layer on served marginals only (not at construction) | None — the post-layer is applied only at the 10+ milestone line (and only where P_fair is in the hot region); main-line probabilities are untouched because the layer is identity outside the milestone tail | Estimated reduction of 0.003–0.006 [Argon estimate — basis: 0.4 × DD Decile 6–8 gap share] | Fit on the RES-15 calibration frame (the 12,818 rows [packet §2]) only, with a temporal split; parameters are the per-stat Beta (a_stat, b_stat), estimated by maximum likelihood on the calibration frame, never on the judgment panels |
| 3 | Isotonic recalibration layer per stat | Post-layer on served marginals only | None if constrained to be identity at the main line; otherwise, do not use — isotonic layers are not recommended here because they are non-parametric and will overfit the 10+ slice without a monotonicity guarantee across the full distribution | Estimated reduction of 0.002–0.004 [Argon estimate — basis: 0.3 × DD Decile 6–8 gap share] | Fit on the RES-15 calibration frame only, with a temporal split and isotonic regression on the calibration frame's P_fair vs realized, never on the judgment panels |
| 4 | Parametric shrink of the 10+ tail (global per-stat shrink) | Post-layer on served marginals only | Minimal — a global shrink would move main-line probabilities; therefore, use only the tail-specific form in Preference 2, not a global shrink | Estimated reduction of 0.001–0.003 [Argon estimate — basis: 0.2 × DD Decile 6–8 gap share] | Fit on the RES-15 calibration frame only, with a temporal split; parameters are the per-stat shrink factor, estimated by maximum likelihood on the calibration frame, never on the judgment panels |

**Preference 1 — Design (minutes-conditioned mixture components):**

3-regime minutes mixture (core rotation with right-censored ceiling ~38 min regulation [Unverified — not in packet; prior minutes spec], bench with discrete promotion jump when a starter is out (Nov 18 Green class), and foul-trouble left tail), with per-regime μ̂ and σ̂ re-estimated from player-game mixture weights. Directly removes the (c) mechanism; directly removes the (b) mechanism by replacing a single fat tail with a regime-specific ceiling, with the largest ECE impact (estimated reduction of 0.006–0.011 [Argon estimate — basis: 0.6 × DD Decile 6–8 gap share]).

**Preference 2 — Design (tail-specific Beta shrinkage):**

Beta-CDF post-layer P'(10+) = F_Beta(P_fair; a_stat, b_stat) with a_stat, b_stat fit only on the RES-15 calibration frame (the 12,818 rows [packet §2]) and verified on a temporal split, with the fitted inverse applied to P_fair, and constrained to be identity near P_fair > 0.65 for Reb/Ast (outside the hot region) and at P_fair < 0.02 for Reb/Ast (to preserve Decile 0). ECE impact: estimated reduction of 0.003–0.006 [Argon estimate — basis: 0.4 × DD Decile 6–8 gap share].

**Preference 3 — Design (isotonic recalibration layer per stat):**

Isotonic regression on P_fair vs realized, per stat, fit on the calibration frame only, with a temporal split. **Not recommended** as the primary fix: isotonic layers are non-parametric, will overfit the 10+ slice, and do not guarantee monotonicity across the full distribution. Use only as a diagnostic benchmark to compare against Preferences 1 and 2.

**Preference 4 — Design (parametric shrink of the 10+ tail):**

A global per-stat shrink factor applied to the 10+ tail only (not the main line). **Not recommended** as the primary fix: a global shrink is too blunt, moves main-line probabilities if not carefully constrained, and does not address the mixture mechanism. Use only as a fallback if Preferences 1 and 2 are both infeasible.

**Pre-registration (all preferences):**

1. Fit on the RES-15 calibration frame (the 12,818 rows [packet §2]) only, with a temporal split (train Jan 2025–Jun 2026, test Jul–Nov 2026 [Argon estimate — basis: §2 date range split at midpoint]).
2. No fitting on the judgment panels (the panels used for RES-15 breadth examination verdicts are held out).
3. Report ECE before/after on the test split, and the 10+ gap before/after on the test split, per stat.
4. Report the DD/TD joint gaps before/after on the test split (measured correlations [packet §2]).

**Q5. Composition with the copula.**

**Short answer: Yes — the Run 1 measured correlations (0.416 / 0.439 / milestone 0.256 [packet §2]) remain the right linkage inputs, but they must be re-estimated after recalibration, on the recalibrated marginals, via the fit-partition conditional MLE protocol below. Do not simply reuse the old values without re-estimation.**

**Why:**

1. **The tetrachoric subtlety:** The measured correlations were estimated on realized outcomes (the tetrachoric / polychoric correlation of the realized exceedance indicators), while the copula consumes model marginals (the Gaussian copula's correlation parameter ρ is a property of the latent Gaussian, not of the realized indicators). If the marginals are recalibrated (P_fair drops by ~1.07pp Reb / ~0.60pp Ast [packet §2]), the latent Gaussian thresholds move, so the same realized tetrachoric correlation maps to a different copula ρ. Reusing the old ρ without re-estimation would overstate the joint probability (the copula would be consuming a ρ calibrated to the old, hotter marginals).
2. **The correct protocol (fit-partition conditional MLE):**
   - **Step 1:** Fit the recalibrated marginals on the calibration frame (the 12,818 rows [packet §2]).
   - **Step 2:** On a separate fit partition (not the calibration frame, not the judgment panels), estimate ρ via conditional MLE: maximize the Gaussian-copula likelihood of the realized DD/TD outcomes given the recalibrated marginals.
   - **Step 3:** Report the re-estimated ρ alongside the old measured correlations (0.416 / 0.439 / milestone 0.256 [packet §2]) and the shipped table values (0.18 / 0.22 [packet §2]), with the difference explained as the marginal-recalibration effect.
3. **Expected direction:** The re-estimated ρ should be slightly lower than the measured correlations (0.416 / 0.439 / 0.256 [packet §2]) if the marginal recalibration removes part of the apparent correlation that was actually marginal overprediction. The exact magnitude is an empirical question — do not assume it; estimate it.
4. **Independence check:** After recalibration, the independence case (ρ = 0) should be re-checked against the product formula (max abs err 2.2e-16 [packet §2] for the original copula validation); the recalibrated marginals must still reproduce the product formula exactly under independence.

**Q6. Composition with the divergence monitor.**

**Short answer: Use recalibrated P_fair as the primary test, but keep raw P_fair as a shadow test during a transition window, with a dual-reporting rule that prevents the recalibration from silently absorbing the monitor's signal.**

**What happens to check (ii) if P_fair drops by the measured hot gaps:**

1. **Quarantine rate:** Recalibration shrinks P_fair, which mechanically narrows the binomial tail (lowering both the expected count and the variance under the null), so the exact binomial test becomes less powerful, but quarantine rate should not fall. In fact it should rise — or at least not fall — if recalibrated P_fair is genuinely better calibrated, because a leg that was previously masked by an inflated P_fair becomes detectable. A false-positive quarantine caused by a single high-variance player is an error rate of 5 in 1,000 [Argon estimate — basis: 0.5% × 1,000] if the model is calibrated, which is acceptable — but a masking failure rate of 1 in 10 [Argon estimate — basis: 10% from §2] would be catastrophic: the monitor's purpose is to catch exactly these cases.
2. **Nov 18 Green leg:** The Green leg quarantined on both checks (i) and (ii) [packet §3]. After recalibration, the Green leg should still quarantine — in fact, more strongly — because the recalibrated P_fair is lower, so the observed outcome is further in the tail. If the Green leg stops quarantining after recalibration, that is a red flag: either the recalibration over-corrected, or the Green leg's failure was actually a marginal overprediction (not a divergence), and the monitor's check (i) should be re-examined.
3. **Transition window (dual reporting):**
   - **Weeks 1–4 [Argon estimate — basis: 4-week transition window]:** Report both raw P_fair and recalibrated P_fair for every leg. Quarantine if either test triggers (OR rule), with the trigger source labeled.
   - **Weeks 5–8 [Argon estimate — basis: 4-week transition window]:** Report both, quarantine on recalibrated P_fair only, but flag any leg where raw P_fair would have triggered and recalibrated P_fair does not (a "masking flag").
   - **After Week 8:** Quarantine on recalibrated P_fair only; raw P_fair is retained as a shadow metric for audit, not for quarantine.
4. **Preventing silent absorption:**
   - **Rule 1:** The recalibration layer must not be fit on the same data as the monitor's empirical hit rate (p̂_emp). The recalibration is fit on the RES-15 calibration frame; the monitor's p̂_emp is a trailing empirical hit rate (n_emp ≥ 8 same-season, same-team [packet §3]) on live data.
   - **Rule 2:** Any leg that quarantines on raw P_fair but not on recalibrated P_fair during the transition window must be manually reviewed, not auto-cleared.
   - **Rule 3:** The monitor's check (ii) thresholds (p < 0.01, gap > 0.18, ratio > 3.0× [packet §3]) are unchanged; only the P_fair input changes. Do not adjust the thresholds to compensate for the recalibration.
   - **Rule 4:** Report the quarantine rate before/after recalibration, per stat, per week, during the transition window. If the quarantine rate falls by more than 50% [Argon estimate — basis: half the baseline rate], halt the transition and re-examine the recalibration.

**Execution order:**

Execute Q2's boundary sanity check and Q3's pre-game volatility stratification first on the banked 12,818 rows [packet §2] (confirming DATA ASKs 1–3); their output decides cleanly whether to pre-register Preference 2 (Beta post-layer) as an immediate bridge ahead of Preference 1 (minutes-mixture Form A) and sets up the fit-partition conditional MLE copula refit for Q5.

---

## FOLLOW-UP ANSWER — VERBATIM (restating Q2 (b) and (c) Indicts/Clears in plain text)

My follow-up question: "Please restate, in plain text with no LaTeX or math symbols, only the Q2 Indicts Rule and Clears Rule for causes (b) Tail shape & variance reflection and (c) Role/minutes mixture. The table cells for those two rows came through garbled/truncated in your previous answer. Do not change anything else."

Gemini's follow-up answer, verbatim:

**Q2 (b) Tail shape and variance reflection — Indicts Rule and Clears Rule (plain text)**

**Indicts Rule**

(b) is indicted if ALL of the following hold in the stable-minutes subset (trailing last-10-games minutes standard deviation less than 3.5 minutes, and absolute role trend at most 2.5 minutes):

1. The dispersion ratio R_var = Var(Y minus mu_hat) divided by sigma_hat squared is greater than 1.15 for Rebounds or greater than 1.25 for Assists, meaning realized outcomes are more spread than the fitted family allows.
2. The iso-quantile cross-stat test is positive: Points evaluated at the 25-plus and 30-plus thresholds (matching the Rebounds 8.8 percent and Assists 2.3 percent base rates) show a hot gap of at least plus 0.80 percentage points for Rebounds-equivalent and at least plus 0.45 percentage points for Assists-equivalent, proving the defect follows the tail quantile, not the stat label.
3. The exceedance gap is monotonic in z10: the gap in the z10 bin from 1.5 to 2.25 is at least 1.5 times the gap in the z10 bin from 0 to 0.75, and the gap at integer rung 12 is at least 2.0 times the gap at rung 6, showing the error grows with tail depth.

**Clears Rule**

(b) is cleared if ANY of the following hold:

1. R_var is within 0.95 to 1.05 for both Rebounds and Assists in the stable-minutes subset, meaning the fitted family's dispersion matches realized dispersion.
2. The iso-quantile cross-stat test is negative: Points at 25-plus and 30-plus are calibrated within plus or minus 0.35 percentage points, proving the defect is stat-specific, not tail-depth-specific.
3. The exceedance gap is flat across z10 bins (maximum minus minimum gap less than 0.25 percentage points) and flat across integer rungs 4 to 12.

**Q2 (c) Role/minutes mixture — Indicts Rule and Clears Rule (plain text)**

**Indicts Rule**

(c) is indicted if ALL of the following hold:

1. The hot gap in the stable-role stratum (trailing last-10-games minutes standard deviation less than 3.5 minutes, and absolute role trend between last-3-games mean minutes and last-10-games mean minutes at most 2.5 minutes) drops by at least 50 percent relative to the full sample (down to at most 0.50 percentage points hot for Rebounds and at most 0.30 percentage points hot for Assists), AND
2. The shrinking-role stratum gap is at least 2.0 times the stable-role gap, AND
3. Excluding realized minutes jumps greater than 6 minutes above projected minutes cuts Decile 0 underprediction by at least 50 percent.

**Clears Rule**

(c) is cleared if the hot gap persists at 75 percent or more of the full-sample magnitude (at least 0.80 percentage points hot for Rebounds and at least 0.45 percentage points hot for Assists) inside the low-variance, stable-role starter stratum.

---
