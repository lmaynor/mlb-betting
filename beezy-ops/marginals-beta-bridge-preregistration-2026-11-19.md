# Pre-registration — Beta tail-shrink bridge for the NBA 10+ milestone marginals (Preference 2, RUL-20261119)

Registered: Nov 19, 2026, at Luc's approval. Status: **document only.** No fitting has been run, no code has changed, no production distribution has changed. The fit runs later, under this document, on a separate go-ahead from Luc.

Sources: RUL-20261119-milestone-marginals-verbatim.md (Neon); marginals-diagnostic-results-2026-11-19.md and marginals-diagnostic-outputs/ (the diagnostic run at Luc's direction under that ruling's Q2/Q3 protocol).

## Plain-language summary

Our 10+ prices for rebounds and assists are too high — rebounds by about 1.1 points of probability, assists by about 0.6 — and a diagnostic has now pinned down the shape of the error: the prices are too high mostly for players projected just below the 10 line, about right for long shots, and (for rebounds) too *low* for players projected above the line. The curves we draw are too wide around the threshold.

This document locks, in advance, a small correction layer that would be fitted to bend those prices back toward reality, band by band, using only past data the diagnostic already used — and locks the exact tests the correction must pass on data the fit never sees. If it passes every bar, the next step is still Luc's call before anything ships. If it fails any bar, the correction is rejected as designed here: nobody re-tunes it and tries again under this document. A different attempt would need a new pre-registration.

## 1. The defect, as measured (diagnostic numbers; settled, not to be relitigated by the fit)

Population: the RES-15 calibration frame — 12,818 NBA player-games with frozen Form A distributions and realized outcomes (frame definition in §3). Full-frame 10+ gaps (mean fair − realized):

- Rebounds: **+1.07pp** (fair 9.87% vs realized 8.80%; 95% CI +0.65 to +1.50)
- Assists: **+0.60pp** (fair 2.88% vs realized 2.28%; 95% CI +0.37 to +0.84)
- Points (control): −0.58pp (fair 57.72% vs realized 58.30%; CI spans zero — clean)

The shape of the defect, by standardized threshold distance z10 = (9.5 − μ̂)/σ̂ (diagnostic table `b_z10_bins.csv`; P_fair ranges measured from the frame when this pre-registration was written):

| z10 band | ≈ P_fair range | Reb gap (n) | Ast gap (n) |
|---|---|---|---|
| < 0 (projected above the line) | 0.45–0.83 | **−3.94pp** (700) | +5.88pp (74) |
| [0, 0.75) (just below the line) | 0.21–0.46 | **+5.62pp** (1,339) | **+6.63pp** (384) |
| [0.75, 1.5) | 0.08–0.21 | +3.72pp (2,043) | +4.40pp (949) |
| [1.5, 2.25) | 0.025–0.08 | +1.16pp (2,573) | +0.69pp (1,309) |
| ≥ 2.25 (deep long shots) | 0–0.027 | −0.26pp (6,163) | −0.03pp (10,102) |

So the heat peaks where fair ≈ 23–50%, declines with tail depth, reverses sign above the line (rebounds), and vanishes for deep long shots. Measured directly in the stable-role subset, realized outcomes are *less* dispersed than the family assumes: R_var = 0.80 (Reb), 0.86 (Ast) against the > 1.15 / > 1.25 the ruling's variance-reflection mechanism required. The fingerprint is a family carrying **too much dispersion around the threshold** — a variant of the ruling's cause (b) that the ruling did not specify; cause (b) as written was neither indicted nor cleared under its own rules. The points iso-quantile leg did hold (points at tail-equivalent thresholds runs +1.23pp at 25+, +1.32pp at 30+): the defect follows tail depth, not the stat label.

Downstream, the double-double construction inherits the heat: pooled DD fair 10.42% vs realized 8.87% (+1.55pp), with decile gaps D0 −0.80pp (fair 0.07% vs realized 0.87%), D6 +3.30pp, D7 +4.26pp, D8 +6.35pp, D9 +1.72pp.

**Settled exclusions.** The diagnostic cleared the following, and the fit under this pre-registration does not reopen any of them:

- **(f) Boundary / off-by-one — cleared.** One shared exceedance function; negbin evaluates 1 − F(9), normal evaluates 1 − Φ((9.5 − μ)/σ); each is the exact P(X ≥ 10) under its family; recomputation reproduces the frame's marginals to the last decimal.
- **(c) Role/minutes mixture — cleared as the cause of the heat.** The stable-role stratum is hotter than the full sample (Reb +1.29pp, Ast +1.17pp; stable-role starters +1.05 / +1.25), the high-volatility stratum is the coolest role stratum, and the realized-minutes oracle *widens* the gaps (Reb +1.58 vs +1.07; Ast +0.84 vs +0.60). Its promotion-jump sub-mechanism is confirmed only for the separate Decile-0 underprediction (§6), not for this heat.
- **(a) Blend construction — cleared.** Market-only 10+ tails, reconstructed by inversion, run hotter than the model's (Reb +1.64pp, Ast +0.73pp, on all 12,818 rows). The frame's marginal is the unblended model tail; no per-row blend weight exists in the frozen construction.
- **(d) Market-anchor asymmetry — cleared.** Code audit: the Form A projection path ingests no odds of any kind; milestone prices exist only in the downstream comparison panel. Rebounds quoted vs unquoted: +1.06 vs +1.08pp.
- **(e) μ̂ shrinkage failure — not indicted.** Rebounds calibration slope β̂ = 1.02 (inside the clears band) and shrinkage toward the role mean moves the gap by at most 0.030pp in the wrong direction; assists β̂ = 0.85 but the prescribed remedy removes nothing (the engine's μ̂ is already an exponentially-weighted mean of the same history the prior is built from).

## 2. The layer's form — decided here, not left to the fit

**Form.** A post-layer on the served Form A 10+ marginals for **rebounds and assists only**, applied before the DD/TD copula composition. The layer is **banded by z10**: each row is assigned to one of the five z10 bands in §1 (boundaries exactly the diagnostic's published strata: < 0; [0, 0.75); [0.75, 1.5); [1.5, 2.25); ≥ 2.25), and within a fitted band the corrected probability is

P′(10+) = F_Beta(P_fair; a_{stat,band}, b_{stat,band}),

the Beta CDF map of Preference 2, with parameters fit per stat per band (§3). Within a band the map is a Beta CDF, hence monotone in P_fair. The Points 10+ marginal is **not** passed through the layer (identity), and no main-line probability is touched — the layer operates only at the 10+ milestone tail, as the ruling's Preference 2 specifies.

**Which bands are fitted, locked now:**

| z10 band | Rebounds | Assists | Basis (measured full-frame gap; fit-partition n) |
|---|---|---|---|
| < 0 | **FIT** | **IDENTITY (not fit)** | Reb: −3.94pp on n=700 (fit n=496) — the layer must *add* probability here. Ast: +5.88pp but n=74 total (fit n=49), below the 150-row minimum fit size locked below, and its sign contradicts the rebounds band; recorded as a known uncorrected cell, not silently fitted on 49 rows. |
| [0, 0.75) | **FIT** | **FIT** | The peak-heat band: +5.62pp (fit n=846) / +6.63pp (fit n=208). |
| [0.75, 1.5) | **FIT** | **FIT** | +3.72pp (fit n=1,278) / +4.40pp (fit n=588). |
| [1.5, 2.25) | **FIT** | **FIT** | +1.16pp (fit n=1,640) / +0.69pp (fit n=844). |
| ≥ 2.25 | **IDENTITY** | **IDENTITY** | Measured gaps −0.26pp / −0.03pp — no correction warranted; identity here also preserves Decile 0, per the ruling's design intent. |

**Fitting rule (locked).** For each fitted (stat, band): (a, b) by maximum Bernoulli likelihood on the fit partition only — maximize Σ [y·log P′ + (1−y)·log(1−P′)] over the band's fit rows, with a, b bounded to [0.05, 50]. A band is fitted only if its fit-partition n ≥ 150; any band failing that, or whose optimization fails to converge, falls back to identity and the fallback is reported — it is not rescued by hand-tuning. No other parameters exist. There is no global shrink factor, no isotonic step, and no post-hoc band redefinition under this pre-registration.

**Why not the ruling's literal single-map form — recorded deviation.** RUL-20261119's Preference 2 as written is one Beta (a_stat, b_stat) per stat, constrained to identity for P_fair > 0.65 and P_fair < 0.02. The diagnostic the ruling ordered as the deciding input measured a correction profile that form cannot represent: shrinkage must peak at fair ≈ 23–50% (+5.6 / +6.6pp), shrink to ≈ 0 at the deep tail, and *reverse sign* above the line for rebounds (−3.94pp, i.e. probability must be added, across a band whose measured P_fair spans 0.45–0.83 — squarely through the ruling's > 0.65 identity region). A single two-parameter Beta CDF has one identity crossing; forcing it would either leave the peak band under-corrected or corrupt the deep tail the diagnostic shows is already calibrated. This pre-registration therefore keeps the ruling's map family (Beta CDF), its post-layer placement, its fit-set discipline, and its deep-tail identity (z10 ≥ 2.25 ↔ P_fair ≲ 0.027, measured gap ≈ 0 — consistent with the ruling's < 0.02 intent), but bands the parameters by the diagnostic's strata and drops the > 0.65 identity constraint for the rebounds above-line band only. The diagnostic's warning is recorded with it: **any fix keyed to shrinking the far tail would miss where the heat actually lives** — the heat is at the threshold, not in the far tail. Known cost of banding, accepted in advance: rows with near-identical P_fair but different σ̂ can fall in adjacent bands and receive different corrections; the holdout decile and z10 checks in §4 are the guard, and if they fail, the bridge fails.

## 3. Fit-set discipline

- **Frame (exact, as the diagnostic used it).** `res10-work/dists.parquet` filtered to league = nba, source = nba05_form_a, stat ∈ {points, rebounds, assists}; pivoted on (date, name_key) with (μ, disp, family, y) per stat; inner join across the three stats; rows with any missing realized y dropped. Result: 12,818 player-games, dates **2025-01-02 through 2026-06-14**. P_fair(10+) is computed by the production exceedance function (negbin 1 − F(9); normal 1 − Φ((9.5 − μ)/σ)). This frame, and no other data, is the fit and evaluation universe.
- **Split (locked, with a flagged correction — see §7).** Fit partition: game dates 2025-01-02 – 2025-12-31 (**8,506 rows**). Holdout (evaluation) partition: game dates 2026-01-01 – 2026-06-14 (**4,312 rows**). The fit sees only the fit partition. All bars in §4 are computed on the holdout, pre-layer and post-layer on identical rows.
- **Never on judgment panels.** No row from any RES-15 breadth-examination judgment panel, and no other evaluation set, is used for fitting. The recalibration's fit data is this frame's fit partition; the divergence monitor's trailing empirical rates are live data disjoint from this frame (ruling Q6, Rule 1).
- The diagnostic itself used no split (full-frame measurement); the split exists only for this fit/evaluation and is fixed here, before any fit.

## 4. Evaluation — bars fixed in advance

All quantities computed on the holdout partition (4,312 rows), pre-layer vs post-layer, same rows, same code path. ECE is the standing doctrine quantity: mean absolute gap across the ten DD deciles (measured-correlation construction, as in RES-15), ceiling **ECE ≤ 0.015**.

| # | Check | PASS bar |
|---|---|---|
| B1 | Pooled 10+ gap per stat | Post-layer \|Δ\| ≤ **0.50pp (Reb)** and ≤ **0.30pp (Ast)** (the ruling's Q2 indictment magnitudes), and post-layer \|Δ\| strictly less than pre-layer \|Δ\| for both stats. |
| B2 | DD ECE | Post-layer ECE ≤ **0.015** and less than pre-layer ECE. |
| B3 | DD decile profile | Each of D6, D7, D8 post-layer gap ≤ 60% of its pre-layer holdout gap (≥ 40% reduction). D0 post-layer gap no more than 0.50pp worse than D0 pre-layer holdout gap. No decile's \|gap\| increases by more than 1.00pp. |
| B4 | Log-loss | Per-stat Bernoulli log-loss of the 10+ marginal: post < pre for rebounds **and** for assists. DD joint log-loss: post < pre. |
| B5 | **z10 profile check** (the diagnostic's demand — the fitted shape is judged against the z10 profile, not only the pooled gap) | In every fitted band: post-layer \|Δ\| ≤ 50% of that band's full-frame measured gap (§1 table) **and** ≤ 2.00pp absolute in the peak band [0, 0.75). Identity bands: post-layer \|Δ\| ≤ 0.75pp (Reb ≥ 2.25) and ≤ 0.50pp (Ast ≥ 2.25). The assists above-line identity band (test n=25) is reported but carries no bar — it is too thin to judge, which is why it was not fitted. |
| B6 | Points control (validity, not a grade) | The layer cannot touch the Points marginal. If the pooled Points holdout gap differs pre vs post in the evaluation output, the run is **invalid** (pipeline error) and is rerun after the bug is found — it is not scored as a pass or a fail of the bridge. |

**Verdict rule.** PASS requires B1–B5 all to pass. **On any failure, the bridge is rejected as registered.** No re-tuning, no band redefinition, no split change, no second attempt under this document; a revised attempt requires a new pre-registration and Luc's approval. The evaluation report must publish: fitted (a, b) per fitted band with fit-partition n; pre/post pooled gaps, ECE, decile table (D0–D9), per-stat and DD log-loss, and the full pre/post z10 band table on the holdout — whether the verdict is pass or fail.

## 5. Sequencing after a pass (each step still gated)

A pass under §4 does **not** ship anything by itself. Adoption is Luc's separate approval. If Luc approves adoption:

**(a) Divergence-monitor transition (ruling Q6, verbatim in substance).** The monitor runs on recalibrated P_fair as primary, with dual reporting: **weeks 1–4**, report raw and recalibrated P_fair for every leg and quarantine if *either* test triggers (OR rule), trigger source labeled; **weeks 5–8**, quarantine on recalibrated P_fair only, but flag any leg where raw P_fair would have triggered and recalibrated does not (masking flag); **after week 8**, recalibrated only, raw retained as a shadow audit metric. During the transition, any leg quarantining on raw but not on recalibrated is manually reviewed, never auto-cleared. Check (ii) thresholds are **unchanged** (two-sided exact binomial p < 0.01; gap > 0.18 mid-range / ratio > 3.0× tail). Quarantine rate is reported per stat per week; **if the quarantine rate falls by more than 50%, the transition halts** and the recalibration is re-examined. The Nov 18 Green leg is the named expectation: it should quarantine **more** after the fix (its recalibrated P_fair is lower, so the observed outcome sits further in the tail); if it stops quarantining, the fix overcorrected and the transition halts.

**(b) Copula ρ re-estimation (ruling Q5) — a separate step, not part of this fit.** Only after the recalibrated marginals are live: re-estimate the DD/TD copula correlations by fit-partition conditional MLE — maximize the Gaussian-copula likelihood of realized DD/TD outcomes given the *recalibrated* marginals, on a fit partition that is neither this frame's holdout nor any judgment panel. Report the re-estimated ρ alongside the RES-12 Run 1 measured values (0.416 pts×reb, 0.439 pts×ast, 0.256 milestone) and the shipped table values (0.18 / 0.22), with the difference attributed to the marginal recalibration; re-check that ρ = 0 still reproduces the product formula exactly. Until that step completes and Luc approves, DD/TD composition keeps the existing linkage. Rationale (ruling): the measured correlations are tetrachoric on realized indicators, while the copula consumes model marginals; recalibrated marginals move the latent thresholds, so reusing the old ρ would overstate the joint probability.

## 6. Explicitly out of scope

- **Preference 1 (minutes-conditioned mixture rebuild) is demoted, not part of this bridge.** The diagnostic cleared its target mechanism as the heat's cause. It remains the candidate fix for one separate, smaller defect: the Decile-0 underprediction (+0.80pp on the cheapest DD prices), which the diagnostic traced to promotion-jump games — excluding the 310 rows where realized minutes beat the projection by more than 6 minutes removes 109.5% of it (the residual flips to −0.08pp). If pursued, it gets its own pre-registration.
- Preference 3 (isotonic recalibration) remains diagnostic-only per the ruling — not recommended, not registered here. Preference 4 (global tail shrink) remains fallback-only and is not registered here.
- The assists above-line band (z10 < 0) is knowingly left uncorrected by this bridge (identity; §2). If it matters later, it is a new pre-registration with a population that can support a fit.
- **No production distribution, pricer table, or served marginal changes** until the §4 evaluation passes **and** Luc approves adoption. This document authorizes neither the fit nor any shipment; the fit itself awaits Luc's separate go-ahead.

## 7. Discrepancies found while registering — flagged, not papered over

1. **The ruling's temporal split cannot be executed as written.** RUL-20261119 (Q4, all preferences) prescribes "train Jan 2025–Jun 2026, test Jul–Nov 2026." The calibration frame it names — the same 12,818 rows the diagnostic verified — runs 2025-01-02 through **2026-06-14**: its prescribed test window (Jul–Nov 2026) contains zero frame rows, and its prescribed train window is the entire frame. The split locked in §3 (fit = calendar 2025, 8,506 rows; holdout = Jan–Jun 2026, 4,312 rows) is the nearest faithful implementation of the ruling's intent (temporal, fit-before-test, roughly 2:1) inside the data that actually exists. If a later, larger frame is ever substituted, that substitution is itself a new pre-registration.
2. **The ruling's Preference 2 form vs the diagnostic's measurement.** The single per-stat Beta map with identity above P_fair 0.65 cannot represent the measured correction profile (§2). This pre-registration adopts the banded variant and records the deviation and its basis there, rather than registering a form the deciding diagnostic already showed to be misspecified. The ruling's execution order made the boundary check and the Q3 stratification the deciding input for how Preference 2 is pre-registered; this is that input applied.
3. **Assists above the line.** The Ast z10 < 0 gap (+5.88pp, n=74) has the opposite sign to rebounds (−3.94pp, n=700) and rests on 74 rows. No mechanism in the ruling or the diagnostic explains the sign difference. It is excluded from the fit (§2) and carries no evaluation bar (§4, B5); it is not evidence for or against the bridge.
