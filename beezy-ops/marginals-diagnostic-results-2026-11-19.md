# Marginals diagnostic — results (Nov 19, 2026)

Protocol: RUL-20261119 (Neon) Q2 diagnostic protocol + Q3 mixture test, run at Luc's direction on the RES-15 calibration frame. Every threshold below is the ruling's own (labeled Argon estimates in the ruling), applied as written. Outputs: `~/workspace/beezy/marginals-diagnostic-outputs/` (stratum tables, verdicts.json, the analysis script, and the joined analysis frame).

## The answer in plain words

Our 10+ prices for rebounds and assists run hot — rebounds by about 1.1 points of probability, assists by about 0.6 — and the diagnostic says the cause is **not** the players' minutes or roles, **not** a coding slip at the 10 threshold, **not** the market blend, and **not** the books' milestone prices leaking in. The heat survives every one of those tests at full strength: it is just as large for players whose minutes have been rock-stable, it gets *bigger* (not smaller) when each player is repriced with the minutes he actually played, and the market's own version of the same 10+ prices runs even hotter than ours.

What the evidence does point at is the **shape of the distribution family itself**, in a specific way the ruling did not quite describe. The prices are too hot exactly where the player's projected total sits just below the 10 line, they flip to too *cold* for players projected above the line, and they are accurate for long-shot players deep below it. Measured directly, real outcomes in the cleanest subset are *less* spread out than the family assumes (about 80–86% of the assumed spread). In plain terms: our curves are too wide around the threshold, so they push too much probability over the 10 line for the big group of players projected just under it. The one piece of the minutes story that *is* real is at the other end of the board: the cheapest double-double prices are too *low* almost entirely because of games where a player's minutes jumped by more than 6 over his projection (the promotion games, the Josh Green class). That is a separate, smaller defect with the opposite sign.

**Bridge recommendation (per the ruling's execution order):** pre-register **Preference 2 — the tail-specific Beta shrinkage post-layer** — as the immediate bridge, ahead of Preference 1. The minutes-mixture rebuild (Preference 1) targets a mechanism this diagnostic cleared as the heat's cause; it stays on the list only as the candidate fix for the Decile-0 promotion-jump underpricing. Nothing has been fit or changed; pre-registering and adopting are Luc's calls.

## Frame validation (before anything new was run)

The population was rebuilt from `res10-work/dists.parquet` with the RES-15 reprice script's own pivot: 12,818 player-games with all three frozen Form A distributions and outcomes. It reproduces the packet's headlines exactly — Points 10+ fair 57.72% vs realized 58.30% (−0.58pp, clean; bootstrap CI −1.35 to +0.19, binomial p = 0.19); Rebounds 9.87% vs 8.80% (**+1.07pp**, CI +0.65 to +1.50, p = 3.8e-5); Assists 2.88% vs 2.28% (**+0.60pp**, CI +0.37 to +0.84, p = 2.7e-5); DD deciles D0 0.07 vs 0.87, D6 +3.30pp, D7 +4.26pp, D8 +6.35pp, D9 +1.72pp.

## Data asks — how each was resolved

1. **Integer-rung outcomes (k = 4..12):** resolved from the frame's banked realized counts per stat; rung indicators computed directly.
2. **Blend internals (per-row c, P_market, P_model, role prior):** *not present in the frozen frames, by construction.* The replay's μ comes from `ev/daily_projections._nba_projection` over prior box-score rows only; the market enters the replay solely as the main-line evaluation target, so no blend weight exists at the milestone tail in this construction. P_market(10+) was reconstructed by inversion (solving each row's market-implied μ from its main line, consensus probability, and the frame's own dispersion) to run cause (a)'s test. The role-prior mean for cause (e) was derived from the box-score master (trailing-10 played-game mean per stat).
3. **Minutes trajectories:** resolved from the same box-score master the replay used (`~/workspace/beezy/nba05-work/player_boxscores_master.csv`), joined on (master_pid, date). Validation: the master's counting stats reproduce the frame's realized outcomes on **99.89–99.91% of rows per stat, zero missing** — the join is right. This master is keyed on the same UTC tip date the replay itself used, so the join is internally consistent; the RES-13 Eastern-date hazard applies to the hoopR/ESPN masters, not this one. Projected minutes were replicated as the engine's own `ewm_minutes` (EWM, halflife 8, last 20 played games, ≥4 required): coverage 12,811 of 12,818 rows.

Conventions (stated once): trailing windows use prior *played* games (minutes > 0), matching the engine's history treatment; last-10 SD is the sample SD; the oracle reprices by rate rescaling (μ × realized/projected minutes; negbin dispersion held, normal SD scaled with μ), labeled as a reconstruction from the frame's (μ, disp, family) — an exact oracle would require re-running the engine.

## Per-cause verdicts

### (f) Boundary / off-by-one — CLEARED

Code audit of the production pop screen's `exceedance_prob` (the function that priced the packet's marginals; the RES-15 copy is verbatim): one shared function serves all three stats. NegBin evaluates 1 − F(9) at the 10 threshold; Normal evaluates 1 − Φ((9.5 − μ)/σ). Points is the Normal family and rebounds/assists are NegBin in the frozen frames, and each evaluation is the *exact* P(X ≥ 10) under its family. No off-by-0.5 or off-by-1.0 cutoff exists anywhere in the path. Numeric confirmation: recomputing the marginals from (μ, disp, family) with this function reproduces the packet's headlines to the last decimal.

### (c) Role/minutes mixture — CLEARED as the cause of the heat; promotion-jump sub-mechanism confirmed for Decile 0 only

The ruling's indict rule needs all three of: the stable-role gap dropping at least 50%, the shrinking-role gap at least twice the stable gap, and the Decile-0 jump test. The first two fail outright:

| Stratum (pre-game info only) | n | Reb Δ | Ast Δ | Pts Δ (control) |
|---|---|---|---|---|
| Full sample | 12,818 | +1.07pp | +0.60pp | −0.58pp |
| Stable role (L10 min SD < 3.5, |trend| ≤ 2.5) | 1,746 | **+1.29pp** | **+1.17pp** | −0.23pp |
| Stable-role starters | 1,126 | +1.05pp | +1.25pp | −1.48pp |
| Shrinking role (trend ≤ −3.0) | 2,084 | +1.98pp | +0.97pp | +2.80pp |
| Expanding role (trend ≥ +3.0) | 2,083 | −0.69pp | −0.03pp | −5.58pp |
| High volatility (L10 min SD ≥ 5.0) | 6,604 | +0.71pp | +0.64pp | −1.38pp |
| Left-skewed minutes history | 2,375 | +0.73pp | +0.64pp | +0.57pp |

The stable stratum is *hotter* than the full sample for both stats, and the high-volatility stratum — where the mixture story says the heat should concentrate — is the *coolest* of the role strata. The clears rule is met directly: in the stable-role starter stratum the gaps persist at 98% (Reb, +1.05pp vs the ≥0.80pp bar) and 208% (Ast, +1.25pp vs the ≥0.45pp bar) of full-sample size.

The **oracle** settles it: repricing every row with the minutes the player actually played does not collapse the gaps — it widens them (Reb +1.58pp vs +1.07pp on the same rows; Ast +0.84pp vs +0.60pp). By DD decile the oracle gaps stay positive throughout the upper half (D8 Reb +4.68pp). Extra realized minutes do not buy 10+ outcomes at the projected rate, which is exactly what a non-minutes defect looks like.

The one indict leg that passes is the third: the Decile-0 underprediction (+0.80pp) is carried by minutes-jump games — excluding the 310 rows where realized minutes beat the projection by more than 6 removes 109.5% of it (the remainder flips to +0.08pp of overprediction). So the promotion-jump half of the mixture story is real, but it explains the *bottom* decile's underpricing, not the upper-middle heat. (The points control shows the minutes dynamics are genuinely in the data — shrinking-role players run +2.80pp hot and expanding-role −5.58pp cold at the points line — but points 10+ sits at the median, where those errors cancel; they are not what ails the tail prices.)

**Q3 decision matrix:** Row 1 (mixture) fails at its first clause (S_low is not clean). Row 3 (both) fails on the same clause. **Row 2 matches for both stats** — S_low is at least as hot as S_drift (+1.29/+1.17 vs the +0.80/+0.45 bars) and the oracle remains hot (+1.58/+0.84 vs the +0.70/+0.40 bars). In the matrix's labels that is the "pure tail shape" row; see (b) for the important caveat about mechanism.

### (b) Tail shape & variance reflection — NOT INDICTED and NOT CLEARED under the ruling's own rules

The indict rule needs all three legs. Only one holds:

1. **Dispersion ratio (stable subset): FAILS, in the opposite direction.** Realized residual variance is 0.80× (Reb) and 0.86× (Ast) of the family's assumed variance — outcomes are *tighter* than the family, where the variance-reflection mechanism requires them to be *wider* (bars: > 1.15 / > 1.25). (Points, the control: 0.43×.)
2. **Iso-quantile cross-stat test: HOLDS.** Points evaluated at tail-equivalent thresholds runs hot by *more* than the stats under indictment: 25+ is +1.23pp (bar +0.80), 30+ is +1.32pp (bar +0.45). The defect follows tail depth, not the stat label — points 10+ is clean only because 10 points sits near the median, where dispersion errors are near-neutral.
3. **Exceedance growth with tail depth: FAILS, inverted.** The gap *shrinks* as the threshold moves deeper into the tail (Reb by z10 band: +5.62pp at [0, 0.75), +3.72 at [0.75, 1.5), +1.16 at [1.5, 2.25), −0.26 at ≥ 2.25; Ast the same shape: +6.63 → +4.40 → +0.69 → −0.03), where the rule requires the [1.5, 2.25) band to be at least 1.5× the [0, 0.75) band. Across integer rungs the gap is roughly level (Reb +0.45pp at 6+ rising to +0.89pp at 12+, a 2.00× ratio at the line; Ast +0.78 at 6+ *falling* to +0.38 at 12+).

No clears leg holds either (R_var is below the [0.95, 1.05] band rather than inside it; the iso-quantile gaps are far outside ±0.35pp; the z10 profile is anything but flat). So (b) as *specified* — a too-heavy tail reflecting left-tail dispersion into the right tail — is not indicted. But the measured pattern is coherent and worth naming precisely, because it is a close relative with the opposite sign: **heat peaks where the threshold sits just above the player's mean (z10 ∈ [0, 0.75), fair ≈ 23–50%), reverses to underprediction for players projected above the line (z10 < 0: Reb −3.94pp), and vanishes for deep long-shots (z10 ≥ 2.25).** Combined with R_var ≈ 0.80–0.86, that is the fingerprint of a family carrying **too much** dispersion around the threshold: too-wide curves push excess probability over the line for the large group projected just under it, and pull probability back under the line for players projected just over it. The ruling's (b) contemplated a too-heavy tail; the data shows a too-wide middle. Any fix keyed to "shrink the far tail" would miss where the heat actually lives.

### (a) Blend construction — CLEARED

The ruling's clears branch fires on the numbers alone: the market-only 10+ tails — each row's distribution re-anchored to the BettingPros consensus main line at the frame's own dispersion — run **hotter than the model's**: Reb +1.64pp (clears bar: ≥ +0.75pp), Ast +0.73pp (bar: ≥ +0.40pp), on all 12,818 rows. The model's own gaps on the same rows are +1.07 / +0.60. Whatever heat the served prices carry, the blend is not its source; blending toward this anchor would add heat, not remove it. The c-stratum indict test could not be run as specified because the object it stratifies does not exist in the frozen construction: the frame's marginal is the *unblended* model tail (see Data Ask 2). That absence is itself the answer to (a)'s premise for this frame.

### (d) Market-anchor asymmetry — CLEARED

Code audit first, as the ruling orders: the Form A projection path (`_nba_component`) consumes prior box-score rows, league context (dispersion, opponent factors — all box-score aggregates), role-redistribution boosts (disabled in the ship_noabs replay variant), player-tracking factors, and the minutes distribution. **No odds input of any kind exists in the path**, and one-sided Action Network milestone prices appear only in the downstream comparison panel, after the distributions are frozen. The ruling's code branch therefore clears (d) on its own. The numeric check corroborates for rebounds (quoted rows +1.06pp vs unquoted +1.08pp — no difference at all). For assists, quoted rows run hotter (+1.82pp vs +0.16pp overall); with ingestion ruled out by the audit, that difference reads as selection — AN posts milestone lines for high-usage players, the same high-μ population where the (b)-pattern heat concentrates — and the indict conjunction cannot fire without the code condition.

### (e) μ̂ shrinkage failure — NOT INDICTED (cleared for rebounds; unresolved for assists)

Calibration slopes on logit(P_fair): **Reb β̂ = 1.02** (inside the [0.97, 1.03] clears band), Ast β̂ = 0.85, Pts β̂ = 0.54 (control; the near-median points probabilities are far too spread as a stream, a separate observation). The indict rule also requires shrinkage to actually remove the gaps, and it removes nothing: shrinking μ̂ toward the player's trailing-10 mean at w ∈ {0.7, 0.8, 0.9} moves the Reb gap by at most +0.030pp and the Ast gap by at most +0.025pp — in the *wrong* direction (both gaps widen slightly; removal is −2.8% / −4.1% at w = 0.7 against a ≥ 40% requirement), and the decile profile (D0, D6–D8) is essentially unchanged. The reason is structural: the engine's μ̂ is already an exponentially-weighted mean of the same history the role prior is built from, so the "prior" and the estimate barely differ. Rebounds meets the full clears rule (slope in band *and* shrinkage immaterial). Assists meets neither rule: its slope says the served probabilities are modestly overconfident as a stream, but the prescribed remedy does not operate on the 10+ gap.

## What this means for the fix queue

- **Preference 2 (tail-specific Beta shrinkage post-layer): pre-register as the immediate bridge.** The ruling's execution order makes the boundary check plus this stratification the deciding input, and both point the same way: the defect is in the served marginals' shape around the threshold, which is exactly the layer Preference 2 operates on, with its design constraints (identity above P_fair 0.65 and below 0.02, fit only on this calibration frame under the ruling's temporal split, never on judgment panels) unchanged. One refinement the diagnostic adds for the pre-registration to consider: the hot region is widest at fair ≈ 23–50% (z10 ∈ [0, 0.75)) and changes sign above the line, so the layer's fitted shape should be checked against the z10 profile, not only the pooled gap.
- **Preference 1 (minutes-mixture rebuild): demote for this defect.** Its target mechanism is cleared as the heat's cause. It remains the candidate fix for the Decile-0 promotion-jump underpricing (a +0.80pp underprediction on the cheapest DD prices), which is real but separate and smaller.
- **Copula refit (Q5)** proceeds as the ruling specified once any recalibration is fit: re-estimate ρ on recalibrated marginals by fit-partition conditional MLE rather than reusing 0.416 / 0.439 / 0.256.
- **Divergence monitor (Q6)** transition rules are unaffected by this diagnostic; no monitor input changes until a recalibration actually ships.

## Outputs

`marginals-diagnostic-outputs/`: `verdicts.json` (machine-readable verdicts), `full_sample_gaps.csv`, `strata_gaps.csv`, `oracle_gaps.csv`, `oracle_by_decile.csv`, `b_dispersion_ratio.csv`, `b_iso_quantile.json`, `b_z10_bins.csv`, `b_rungs.csv`, `e_calibration_slopes.csv`, `e_shrunk_gaps.csv`, `e_shrunk_decile_profile.csv`, `a_market_inversion.csv`, `d_quoted_unquoted.csv`, `minutes_join_validation.json`, `analysis_frame.parquet` / `analysis_frame_full.parquet` (the joined frame with all derived columns), `run_diagnostic.py` (the full analysis, rerunnable). Fences held: measurement only — no production distributions, pricer tables, repo code, or schedulers were touched; nothing was fit on any judgment panel.
