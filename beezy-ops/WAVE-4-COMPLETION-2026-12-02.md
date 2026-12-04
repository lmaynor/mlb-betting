# Wave 4 Completion Report — Dec 2, 2026

All eight wave-4 builds are now complete and graded. The first coordinator finished MOD-17 (DDTD) and MOD-18 (TPS) and stalled on a memory gate; the remaining six were run to completion under the parent's revised resource rule (pairs at MemAvailable >= 1.5 GB, single lanes at 1.0 to 1.5 GB, nothing new below 1.0 GB; no running lane was ever killed for headroom). Every build carries its own report, kill-ledger row, and registry row. Nothing from wave 4 is served, wired, or armed.

## Verdicts at a glance

| Registry | Model | Verdict |
|---|---|---|
| MOD-17 | mod-ddtd-v1 (double/triple doubles) | PASS (probability-only; translation locked at w = 0) |
| MOD-18 | mod-tps-v1 (top scorer / first basket) | KILL |
| MOD-13 | mod-per-v1 (NBA 1Q/1H period lines) | PARTIAL |
| MOD-14 | mod-stl-v1 (steals) | PARTIAL |
| MOD-15 | mod-blk-v1 (blocks) | PARTIAL |
| MOD-16 | mod-tov-v1 (turnovers) | PASS (probability-only, accuracy-only grade) |
| NHL-12 | mod-nhl-pts-v1 (NHL points) | PARTIAL |
| NHL-13 | mod-nhl-blk-v1 (NHL blocked shots) | PARTIAL |

## The six completed in this run

**MOD-16 TOV — PASS (probability-only).** The cleanest fringe build of the wave. On 34,035 holdout player-games it clears every accuracy bar with room: pooled LL 0.4709, slope 1.006, ECE 0.0057, bias −0.57pp, dispersion IQR 0.242 against a 0.14 floor, kappa 1.000, and no era drift. The blend bar is ungradeable-on-price because no historical turnover price source exists anywhere in the banked data; that is declared, not counted, and follows the MOD-17 probability-only PASS precedent. An opponent defensive-disruption context term earned adoption on a fit-window win and confirmed on the holdout.

**MOD-15 BLK — PARTIAL.** All four probability bars pass decisively (ECE 0.0025, slope 0.997, bias −0.04pp, dispersion 0.233 vs a 0.16 floor) and the model beats the flat prior by the largest paired margin in the family (0.0965 ± 0.0042). It fails only the blend-weight bar: c* = 0.11 against the 0.15 floor, with P = 0.988, so the market already prices most of what the model knows. Zero-inflation was profiled and rejected on evidence (pi = 0.00); the opponent context term failed its adoption test honestly.

**MOD-14 STL — PARTIAL.** Three of five bars pass, including a decisive blend witness (c* = 0.26, P = 1.000; the blend beats consensus outright). It fails on bias (−1.65pp, a stable level drift present in both holdout seasons and in the raw model, so it is an era level shift, not a calibration artifact) and on the dispersion audit (IQR 0.134 vs the 0.14 floor; the honest spread repair at s = 0.50 compresses probabilities just under the floor). The measured base dispersion (alpha 0.025) rejected the ruling's 0.14 guess by 82 fit-LL points. Recommendation on record: shadow as a blend witness only.

**MOD-13 PER — PARTIAL.** Scope note: the on-disk brief defines MOD-PER-v1 as NBA first-quarter and first-half lines (the period-lines head), not a player family; it was built as briefed and the reconstruction is stated in its report. Pooled, the model beats proportional full-game scaling by +0.0055 ± 0.0013, clearing the 40 bps bar, but the entire gain is totals (Q1 +0.0177, 1H +0.0057); margins carry no edge, and every calibration bar fails. The lane also found banked sub-period prices in the BettingPros library and graded against them: the model loses to the devigged market on totals, and banked spreads are ungradeable (single-sided feed, inconsistent sign conventions).

**NHL-12 PTS — PARTIAL.** Population bars all pass on 96,591 holdout skater-games (ECE 0.0042, slope 0.989, bias +0.42pp), but the points-panel blend witness fails (c* = 0.04, P = 0.71) because the priced slice's slope compresses to 0.706; the assists panel passes its witness separately (c* = 0.22, P = 1.000). The owner-mandated standalone copula ablation is a statistical dead heat: shared-frailty vs independence paired differences are on the order of 1e-6 with every bootstrap interval containing zero and the fitted dependence at the grid floor in every fold. Residual goals-assists dependence lives in the means, not the joint tail. Translation to NHL goals stays locked (T-BAR-1 and T-BAR-3 fail; T-BAR-2 ungradeable because the threshold formula is truncated in the ruling as rendered).

**NHL-13 BLK — PARTIAL.** Four of five bars pass, including a strong blend witness on the 2026-only price frame (c* = 0.31, P = 0.992, n = 3,439; a genuine forward holdout). The one failure is bias (+1.60pp) with a named mechanical cause: the raw model passes every probability bar (bias +0.32pp), but the fit-window calibration intercepts do not transfer to the holdout. The calibrated model shipped per protocol rather than swapping after reading the holdout; the calibration-transfer fix is the named first upgrade. The EV/PK split was built leak-safely from prior-season PK-share priors with a measured PK multiplier of 2.0, below the ruling's 2.6 to 3.1 band. A frame defect worth an upstream fix: team abbreviations in the extraction frame (TB/LA/NJ/SJ) differ from the box master (TBL/LAK/NJD/SJS); the lane's alias map recovered 454 of the priced rows.

## Cross-cutting findings

- Priced-set slopes compress against population slopes in every priced family (STL 0.72 vs 0.98, BLK 0.75 vs 1.00, NHL-PTS 0.71 vs 0.99, NHL-BLK 0.43 vs 0.99). The priced population is a selected slice and grades harder; both numbers are now reported by convention.
- The extraction frames for steals and blocks share a defect: roughly 17% of rungs in each carry no player id or realized outcome. Worth one upstream extraction fix covering both.
- Two NHL lanes overshot the 600 MB memory target (832 MB and 910 MB peaks) on the shared box. No lane was harmed and the revised launch rule held, but the next NHL lane should chunk the skater frame merges.
- Recurring declared deviation across the NBA defensive families: the PBP channel splits in the briefs (bad-pass vs lost-ball steals, rim vs jumper blocks) cannot be built leak-safely because the banked PBP uses ESPN ids with zero overlap against duck02 ids and priors_v2 carries no channel split. A name bridge is the single named upgrade that unlocks all three.

## Files

Per-model reports: mod-per-v1/BUILD-REPORT.md, mod-stl-v1/BUILD-REPORT.md, mod-blk-v1/BUILD-REPORT.md, mod-tov-v1/BUILD-REPORT.md, mod-nhl-pts-v1/BUILD-REPORT.md, mod-nhl-blk-v1/BUILD-REPORT.md (plus mod-ddtd-v1 and mod-tps-v1 from the first coordinator). Registry rows MOD-13 through MOD-16 and NHL-12, NHL-13 added to WORKSTREAMS.md in this completion pass; MOD-17 and MOD-18 rows were already present. With wave 4 closed, all waves 1 to 4 are complete, which is the trigger condition for the backtest program in BACKTEST-PROGRAM-2026-12-02.md.
