# Beta tail-shrink bridge — fit results (Nov 19, 2026)

Executed under: `marginals-beta-bridge-preregistration-2026-11-19.md` (registered Nov 19, 2026; fit run at Luc's go-ahead the same day). Diagnostic basis: `marginals-diagnostic-results-2026-11-19.md`; ruling: RUL-20261119-milestone-marginals-verbatim.md. Outputs: `~/workspace/beezy/marginals-beta-bridge-outputs/` (`run_bridge_fit.py`, `verify_recompute.py`, `fitted_params.json`, `holdout_metrics.json`, `holdout_band_table.csv`, `holdout_decile_table.csv`, `holdout_frame.parquet`, `fit_frame.parquet`, `frame_validation.json`, `verification.json`).

## The verdict in plain words

**The bridge fails its pre-registered test and is rejected as registered. Nothing ships; no production price changes.**

What was done: a small correction layer was fitted on the 10+ rebounds and assists prices, band by band according to how far each player's projection sits from the 10 line. It was fitted only on 2025 games (8,506 player-games) and judged only on games from January 1 to June 14, 2026 (4,312 player-games) that the fit never saw.

The correction genuinely helped. On the unseen holdout, rebounds overpricing fell from +1.83 to +0.79 points of probability and assists went from +0.65 to −0.09, essentially calibrated. The double-double calibration error more than halved, from 0.0251 to 0.0123, which is under the 0.015 ceiling we hold ourselves to. The three worst double-double price bands cut their errors by roughly 58 to 61 percent. Every accuracy score (log-loss) improved, for rebounds, for assists, and for the double-double joint, and triple-double prices improved as a side effect.

But the pre-registration's rule is all-or-nothing, and two of the five graded bars failed. The pooled rebounds bar allowed at most +0.50 points of remaining overpricing; the layer left +0.79. And the per-band shape check, which requires each band's remaining error to fall to at most half of that band's full-frame measured error, failed in four of nine judged bands. Three of those misses are bands where the early-2026 holdout simply ran hotter than the full-frame average the bars were anchored to, so a correction sized on 2025 data cut the holdout's heat roughly in half where the bar demanded half of a smaller number. The fourth is the assists band just below the deep tail: on 2025 data that band was already nearly calibrated, so its fitted correction barely moves, but the holdout ran hot there (+1.51 before, +1.27 after, against a 0.34 bar). The rebounds above-the-line band also overshot: the fit added probability there, as designed for a band that was underpriced, but on the holdout that pushed it from −2.46 to +2.13 against a 1.97 bar, a miss by about a sixth of a point.

Per the pre-registration, a failure means no retuning and no second attempt under the same document. The layer is not adopted, the divergence monitor does not transition to recalibrated prices, and the copula correlation re-estimation does not proceed, because both were gated on a pass. Double-double and triple-double prices keep the current marginals and the current linkage. Whether a revised attempt is worth a new pre-registration (different banding, a fit window closer to the judged period, or differently anchored shape bars) is Luc's call; this run cannot morph into one.

## Frame and split actually used

- Frame rebuilt from `res10-work/dists.parquet` exactly as the diagnostic built it: **12,818 player-games**, 2025-01-02 through 2026-06-14. Reproduction checks: full-frame marginals match RES-15 to under 1e-9 (Points fair 57.72% vs realized 58.30%; Rebounds 9.87% vs 8.80%; Assists 2.88% vs 2.28%); full-frame z10 band gaps match the diagnostic's `b_z10_bins.csv` to under 1e-16 pp; full-frame DD construction matches RES-15's calibration table to under 7e-6 (copula population 12,681; DD fair 10.42% vs realized 8.87%).
- Fit partition: **8,506 rows** (dates 2025-01-02 to 2025-12-31). Holdout: **4,312 rows** (2026-01-01 to 2026-06-14). Fit-partition band counts match the pre-registration's §2 table exactly (Reb 496 / 846 / 1,278 / 1,640; Ast 49 / 208 / 588 / 844). DD evaluation population inside the holdout: **4,289 rows** (RES-15 construction: max pre-layer marginal ≥ 0.005).

## The fitted layer

Per (stat, z10 band), P′(10+) = F_Beta(P_fair; a, b), parameters by Bernoulli maximum likelihood on the fit partition only, a and b bounded to [0.05, 50]. All seven registered FIT bands converged and were fitted; no band needed the non-convergence or minimum-size fallback. The three identity bands are identity by registration, not by fallback.

| Stat | z10 band | Status | Fit n | a | b | Fit NLL | NLL at identity |
|---|---|---|---|---|---|---|---|
| Rebounds | < 0 | fitted | 496 | 0.424 | 0.560 | 322.25 | 325.45 |
| Rebounds | [0, 0.75) | fitted | 846 | 1.316 | 1.197 | 470.27 | 476.42 |
| Rebounds | [0.75, 1.5) | fitted | 1,278 | 1.121 | 1.014 | 419.97 | 424.29 |
| Rebounds | [1.5, 2.25) | fitted | 1,640 | 1.772 | 4.151 | 264.04 | 266.95 |
| Rebounds | ≥ 2.25 | identity (registered) | 4,246 | — | — | — | — |
| Assists | < 0 | identity (registered; known uncorrected cell) | 49 | — | — | — | — |
| Assists | [0, 0.75) | fitted | 208 | 0.673 | 0.383 | 108.92 | 112.09 |
| Assists | [0.75, 1.5) | fitted | 588 | 0.897 | 0.473 | 164.60 | 171.40 |
| Assists | [1.5, 2.25) | fitted | 844 | 0.841 | 0.550 | 153.43 | 153.53 |
| Assists | ≥ 2.25 | identity (registered) | 6,817 | — | — | — | — |

Note the assists [1.5, 2.25) fit: its likelihood gain over identity is only 0.10 NLL on 844 rows, i.e. the 2025 data said that band needed almost no correction. That becomes decisive in B5 below.

## Bar-by-bar results (all on the holdout, pre vs post, same rows)

| Bar | Requirement | Result | Verdict |
|---|---|---|---|
| B1 pooled gaps | Reb post \|gap\| ≤ 0.50pp; Ast ≤ 0.30pp; both strictly improved | Reb +1.83 → **+0.79pp** (improved, bar missed by 0.29pp); Ast +0.65 → **−0.09pp** (passes) | **FAIL** (rebounds) |
| B2 DD ECE | Post ≤ 0.015 and improved | 0.02514 → **0.01232** | PASS |
| B3 DD deciles | D6/D7/D8 each cut ≥ 40%; D0 not worsened > 0.50pp; no decile \|gap\| up > 1.00pp | D6 +3.49 → +1.47 (−57.8%); D7 +5.49 → +2.23 (−59.3%); D8 +7.49 → +2.89 (−61.4%); D0 −1.057 → −1.057 (\|gap\| change +0.0003pp); largest \|gap\| increase anywhere: D3, +0.31pp | PASS |
| B4 log-loss | Post < pre for Reb, Ast, and DD | Reb 0.20155 → 0.19857; Ast 0.08761 → 0.08670; DD 0.22985 → 0.22582 | PASS |
| B5 z10 profile | Every fitted band: post \|gap\| ≤ 50% of its full-frame gap (peak band also ≤ 2.00pp); identity deep-tail bands ≤ 0.75pp (Reb) / 0.50pp (Ast) | 5 of 9 judged bands pass; 4 fail (table below) | **FAIL** |
| B6 points control | Points gap identical pre/post | −0.94pp both (layer never touches points) | VALID |

Pooled DD on the holdout population: +2.25pp → +0.90pp. Triple-double (reported, not a bar): pooled gap +0.217 → +0.062pp; log-loss 0.01835 → 0.01787. Context: the holdout period ran hotter than the full frame overall (pre-layer pooled DD gap +2.25pp on the holdout vs +1.55pp full-frame; pre-layer holdout ECE 0.0251 vs 0.0187 full-frame).

### B5 detail — holdout band table (gaps in pp)

| Stat | Band | Holdout n | Pre | Post | Full-frame gap | Bar | Verdict |
|---|---|---|---|---|---|---|---|
| Rebounds | < 0 | 204 | −2.46 | **+2.13** | −3.94 | ≤ 1.97 | FAIL (by 0.16) |
| Rebounds | [0, 0.75) | 493 | +6.11 | +0.82 | +5.62 | ≤ 2.00 | PASS |
| Rebounds | [0.75, 1.5) | 765 | +5.50 | **+2.89** | +3.72 | ≤ 1.86 | FAIL (by 1.03) |
| Rebounds | [1.5, 2.25) | 933 | +1.62 | **+0.74** | +1.16 | ≤ 0.58 | FAIL (by 0.16) |
| Rebounds | ≥ 2.25 (identity) | 1,917 | −0.17 | −0.17 | −0.26 | ≤ 0.75 | PASS |
| Assists | < 0 (identity, no bar) | 25 | −1.24 | −1.24 | +5.88 | reported only | — |
| Assists | [0, 0.75) | 176 | +5.68 | −1.74 | +6.63 | ≤ 2.00 | PASS |
| Assists | [0.75, 1.5) | 361 | +3.80 | −1.08 | +4.40 | ≤ 2.20 | PASS |
| Assists | [1.5, 2.25) | 465 | +1.51 | **+1.27** | +0.69 | ≤ 0.34 | FAIL (by 0.93) |
| Assists | ≥ 2.25 (identity) | 3,285 | −0.08 | −0.08 | −0.03 | ≤ 0.50 | PASS |

The unbarred assists above-line cell is worth one line: on the holdout it ran *cold* (−1.24pp, n=25), the opposite sign from its full-frame +5.88pp on 74 rows. Thin and unstable in both directions, which is what the pre-registration said when it excluded it.

### DD decile table (holdout, gaps in pp)

| Decile | n | Fair pre | Fair post | Realized | Gap pre | Gap post |
|---|---|---|---|---|---|---|
| D0 | 429 | 0.11% | 0.11% | 1.17% | −1.06 | −1.06 |
| D1 | 429 | 0.55% | 0.54% | 0.70% | −0.15 | −0.16 |
| D2 | 429 | 1.32% | 1.30% | 1.40% | −0.08 | −0.10 |
| D3 | 429 | 2.51% | 2.20% | 2.56% | −0.05 | −0.36 |
| D4 | 429 | 4.31% | 3.64% | 3.50% | +0.81 | +0.15 |
| D5 | 428 | 6.71% | 5.95% | 3.27% | +3.44 | +2.68 |
| D6 | 429 | 9.78% | 7.77% | 6.29% | +3.49 | +1.47 |
| D7 | 429 | 14.81% | 11.56% | 9.32% | +5.49 | +2.23 |
| D8 | 429 | 23.57% | 18.97% | 16.08% | +7.49 | +2.89 |
| D9 | 429 | 45.50% | 43.64% | 42.42% | +3.08 | +1.22 |

## Verification

An independent recomputation pass (`verify_recompute.py`, separate code path: merge-built frame, marginals from `scipy.stats.nbinom` survival functions directly, layer applied via `scipy.stats.beta.cdf`, DD joints via `scipy.stats.multivariate_normal.cdf` inclusion-exclusion instead of the Owen's-T/quadrature code) reproduced every headline number: per-stat gaps and log-losses agree to ~1e-16, DD quantities to within 2.5e-5 pp, every bar's pass/fail agrees including B5 band by band, and the verdict agrees (FAIL). The fit itself was checked independently: the reported (a, b) reproduce their fit-partition likelihoods exactly, beat all ±10% parameter perturbations, and beat the best cell of a 25×25 coarse grid in every fitted band. Two robustness cross-checks: DD log-loss also improves on all 4,312 holdout rows (0.23065 → 0.22665), not just the DD population; and DD ECE under the alternative decile assignment (full-frame decile boundaries) also passes B2's shape (0.02400 → 0.01185), so B2's pass does not hinge on the decile convention. Conventions used, stated once: DD deciles are qcut bins of the pre-layer DD fair within the holdout DD population, fixed across pre/post; log-loss clips probabilities to [1e-15, 1−1e-15]; the DD composition uses the existing measured correlations (0.416 / 0.439 / 0.256) unchanged, per the pre-registration — no ρ was re-estimated in this run, and no production code, table, or configuration was touched.

## What happens next

Nothing, automatically. The bridge is rejected as registered, so adoption is off the table for this layer; the Q6 monitor transition and the Q5 copula ρ re-estimation, both sequenced behind a pass plus Luc's adoption approval, do not proceed. If Luc wants another attempt, it needs a new pre-registration written with this run's evidence in hand (the honest candidates are a fit window that reaches closer to the judged period, and shape bars anchored to the judged period's own pre-layer gaps rather than full-frame averages), and his approval before anything is fit.
