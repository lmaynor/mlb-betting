Provenance: Gemini web UI, 'Neon Consult Pack' conversation, model Neon High, thinking level High, 'Beezy.FYI' NotebookLM notebook attached; consult run Dec 28, 2026, 01:40-01:44 CT; pack: beezy-docs/retro/neon-queue/2026-12-27-mod13-neon-pack.md.

---

Neon Design Review Ruling: MOD-13 (mod-per-v1, NBA First-Quarter & First-Half Period Lines)

Date: December 28, 2026

Registry target: MOD-13 (mod-per-v1 / MOD-PER-v1; OWED-BOTH on Dec 18 backfill, comb landed Dec 27 on beezy-ops/sonnet-comb-mod13, Neon half ruled here)

Non-authorization notice: This ruling closes the owed Neon design review for MOD-13. Nothing in this ruling authorizes a serving change, weight change, flag flip, deploy, scheduler change, new build, re-grade, scraping source, or order. The family stays unserved.

Question 1: Which Grade Governs the Row, and Does the Row Get Amended?

Ruling: OPS-39 (DEAD-ON-PRICE) governs as the verdict of record for MOD-13, superseding the Dec 2 PARTIAL label. YES, the MOD-13 row must be amended to cite OPS-39 (and fix the row's other factual omissions) before this ruling closes the row.

Why the market grade governs over proportional full-game scaling:

1. Proportional full-game scaling (prior / 4, prior / 2) is an internal floor to prove a sub-period model is not trivial; it is never the benchmark of record once closing market prices exist. Beating proportional scaling on discrete totals (+0.0177 Q1, +0.0057 1H) while losing decisively to the multi-book closing market (-0.03662 +/- 0.00794, z = -4.6, ECE 0.1180 vs consensus 0.0263, slope -0.305, negative blend at every w in [0.15, 0.40], paper ROI -10.49% best / -11.82% median on 939 fires) proves only that the proportional baseline is far worse than the market, not that MOD-13 has pricing value.

2. Even before OPS-39, the Dec 2 PARTIAL verdict was internally invalid: Illegal scoring-rule pool: The row's "+0.0055 (40 bps bar passes pooled)" headline averages binary log-loss for margins (~0.66-0.68 nats) with discrete integer log-loss for totals (~3.54-3.93 nats). Those two scales are mathematically incommensurable; the discrete total entropy scale is roughly 5x larger than binary entropy, so averaging them is invalid. Calibration collapse: 9 of 13 flags failed, including every ECE bar across all four slices (0.0253 to 0.0432 vs < 0.025), and totals over-surface slopes exploded to 3.65 and 4.09 even on the synthetic line. Build's own price witness already failed: price_witness.json showed Q1 totals worse than closing consensus by 0.0277 (n = 689) and 1H totals worse by 0.0462 (n = 681).

Required amendments to the MOD-13 row (in both beezy-docs/WORKSTREAMS.md and beezy-ops/WORKSTREAMS.md) before flipping to OK:

1. Mark the Dec 2 PARTIAL block [SUPERSEDED BY OPS-39 Dec 3: DEAD-ON-PRICE] and promote DEAD-ON-PRICE as the governing status.
2. Cite OPS-39 (beezy-ops/backtest-program/BACKTEST-REPORT.md section nba_periods, lanes/nba_results.json, lanes/nba_kill_rows.json) with headline numbers (totals -0.03662 +/- 0.00794, ECE 0.1180, slope -0.305, bias -4.50pp, ROI -10.49%/-11.82%, blend negative; margins -0.00077 +/- 0.00151 vs scaling, bias +2.03pp, ungradeable on price).
3. Add explicit disclosure notes for (a) the pooled +0.0055 mixing binary and discrete log-loss, and (b) the ESPN PBP label defect (50.0% exact end-of-Q3 agreement with the NBA feed).
4. Cite the landed comb (beezy-docs/research_notes/mod13-comb/REPORT.md) and this ruling (beezy-docs/argon-rulings/2026-12-28-mod13-nba-periods-NEON-RULING.md).

Question 2: Disposition of Each Half (Totals & Margins) and Row Closure vs. Unbuilt Scope

Ruling: CLOSE BOTH HALVES AND CLOSE MOD-13 COMPLETELY as DEAD-ON-PRICE / CLOSED. Do NOT keep MOD-13 open for CBB, the three unbuilt features, a spread price witness, or a label repair.

1. Totals (Q1 and 1H): CLOSED / KILLED (DEAD-ON-PRICE, final). Both the build's own 1-book price witness (-0.0277 Q1, -0.0462 1H) and OPS-39's strict K >= 3 POWER-devig frame (-0.03662, 95% CI [-0.05179, -0.02076], slope -0.305, negative blend everywhere, paper ROI -10.49% / -11.82%) establish a decisive failure against the market. Nothing further is owed on v1 totals.

2. Margins (Q1 and 1H): CLOSED / KILLED (DEAD-ON-BASELINE / UNGRADEABLE-ON-PRICE, final). Margins failed to beat even the naive proportional-scaling baseline in both grades (build: -0.0022 Q1, +0.0007 1H; OPS-39: -0.00077 +/- 0.00151, bias +2.03pp failing 1.25pp, blend LB not above zero). Do NOT pull a spread price witness (Comb Borrow 4 / Action Network) or run a ToS check to price-grade v1 margins. A model that cannot beat full_game_margin / 4 and / 2 cannot rescue itself against closing spreads. Accurate record caveat: Record the margin kill strictly as "killed on v1; no edge over proportional scaling under noisy ESPN PBP period labels (50.0% end-of-Q3 exact match), and ungradeable on spread prices due to single-sided/inconsistent-sign banked feeds" (do not overclaim that clean NBA sub-period margins are impossible in principle).

3. Unbuilt RUL-20261201-C Market 17 scope does NOT keep MOD-13 open: CBB period lines: Permanently out of scope (CBB game markets are closed under RUL-20261202-H and Luc's Dec 18 MOD-66 Option A decision). Three unbuilt NBA features (coach Q1 substitution timing, team Q1 starting-five net rating, opening-script pace) and isotonic coherence calibration: these are structural architectural inputs for a new, separately registered MOD-PER-v2 row if Luc ever decides NBA sub-periods warrant engineering spend, not open work items under MOD-13.

Question 3: Governing Surface, Governing Bar, and Disposition of Comb Borrows 1 & 2

Ruling: REJECT preregistering a repair of MOD-13 v1 (Comb Borrows 1 & 2). If a brand-new MOD-PER-v2 is ever opened, retire the synthetic over-line surface and amend RUL-20261201-C Market 17 to the single market-line bar below (which explicitly requires beating or adding verified blend uplift to the closing market).

1. Why Comb Borrows 1 & 2 are NOT worth preregistering as a v1 repair: Tuning residual-SD dispersion (Borrow 1) or refitting Platt calibration on a validation split (Borrow 2) cannot fix a model that sits -366 bps behind closing totals with a negative calibration slope (-0.305) at market lines and a -0.757 / -0.945 point mean under-prediction. Even the comb's own public peer (edge-quant) tested tuning 1H scale and sigma in a nested walk-forward (n = 2,277) and got a clean null. A model built solely from full-game T1 priors plus shrunken team home/away adjustments lacks the sub-period information (starting-five net rating, Q1 rotation timing, opening pace) needed to compete with closing period markets.

2. Routing all four comb borrows: Borrow 1 (nested walk-forward + ship gate) and Borrow 2 (validation-block calibration scored once on holdout): ADOPT AS PROCESS STANDARDS for any future MOD-PER-v2; do NOT run them on MOD-13 v1. Borrow 3 (1H actual share / close share / SD sanity check): OPTIONAL diagnostic bundled into Step 0 if MOD-PER-v2 is ever opened; not owed on MOD-13. Borrow 4 (Action Network 1H witness + ToS check): REJECT / DEFER. Do not run ToS checks or build an Action Network pull until (a) MOD-PER-v2 is actually opened, and (b) the existing banked BettingPros CORE Q1/1H rows (~125k-137k rows per market per BACKTEST-PREP-2026-12-02.md) are audited for usable two-sided pricing and line-sign consistency.

3. Single governing surface and bar for any future MOD-PER-v2 (amending and superseding RUL-20261201-C Market 17): Governing surface: Posted multi-book closing market lines (K >= 3 books, POWER-devig consensus, binary cover/over probability), evaluated separately per slice (Q1 total, 1H total, Q1 spread, 1H spread). Permanently retire the synthetic over-line surface (floor(prior expected total / divisor)). It creates artificial calibration slopes (3.65-4.09) unrelated to tradable prices. Demote discrete integer total LL and proportional full-game scaling to a Stage 0 sanity floor only, evaluated per slice and never pooled across binary and discrete scales. Single binding bar (must pass ALL prongs on a slice to unlock that slice):

a. Stage 0 (Sanity floor vs. proportional scaling, separate per slice): Positive paired gain over proportional full-game scaling on that slice (binary LL for spreads; discrete LL for totals).

b. Prong 1 (Calibration at real closing market lines, K >= 3 POWER-devig consensus): Logistic calibration slope b_cal in [0.85, 1.15] (harmonized from Market 17's [0.90, 1.10] to the program's game-line calibration band). Absolute level bias |p-bar_model - y-bar| <= 1.25pp. Debiased ECE (dECE) <= 0.025, AND raw ECE(p_model) <= ECE(p_mkt) + 0.005 on identical rows. (Replaces raw ECE < 0.025 directly, which failed even the closing market consensus at 0.0263 on n = 1,347 due to finite-sample binning floor.)

c. Prong 2 (Market value-add, "beat or improve the market" IS required): Evaluated on n >= 2,000 priced games (or >= 1,000 in a single untouched forward season), either: Standalone paired binary LL beats closing consensus (ΔLL > 0, clearing the Q5 Holm-Bonferroni hurdle), OR Tier-2 blend uplift into closing consensus clears the Q5 Holm-Bonferroni bootstrap LB > 0 across every w in [0.15, 0.40] (with dev-frozen blend weight c_f >= 0.05).

d. Prong 3 (Executable gate before any live or shadow capital): Positive flat-stake ROI at actual timestamped two-sided open/executable quotes (not closing quotes), followed by >= 7 verified live-venue shadow slates with mean CLV >= +1.5c (95% date-clustered LB > 0).

Question 4: Label Source (50.0% End-of-Q3 ESPN PBP Exact Agreement)

Ruling: REJECT ESPN PBP as the label source of record for NBA sub-period lines. Official NBA box-score linescores must replace ESPN PBP, and a direct Q1 and 1H label audit is a HARD PREREQUISITE before any re-grade or MOD-PER-v2 build.

Why ESPN PBP is disqualified: A truth source that matches official NBA cumulative scores in only 50.0% of games by end of Q3 (off by > 2 combined points in 10.1% of games and > 6 points in 1.7%) corrupts binary Over/Under and spread settlement labels at the exact 1-to-2-point boundary where market outcomes flip. No calibration slope, ECE, or paired log-loss on period spreads or totals can be trusted on 50%-exact labels.

Record of record replacement: Use official NBA quarter-by-quarter box-score linescores (PTS_QTR1, PTS_QTR2, PTS_QTR3, PTS_QTR4, OT) from the official NBA Stats / cdnnba feed already present in the program's NBA data layer, enforcing 100.0% exact identity Q1 + Q2 + Q3 + Q4 + OT == official_final_score and 1H == Q1 + Q2.

Mandatory direct Q1 and 1H audit gate (Step 0 for any future v2, NOT run to salvage v1): Before any future re-grade or MOD-PER-v2 begins, run a direct reconciliation audit on Q1 and 1H scores specifically (not end-of-Q3 proxy), requiring: >= 99.5% exact score match between the period-label table and official NBA box-score linescores on both Q1 and 1H individually. <= 0.5% unmatched or dropped games on the game-ID crosswalk (improving on MOD-13's 2.0% drop rate of 105/5,255 games). Explicit audit of BettingPros CORE Q1/1H spread line-sign conventions against those verified official Q1/1H margins before any spread pricing grade is attempted.

Question 5: Window, Multiplicity, and Seal

Ruling: The 2024-25 season is permanently spent; 2025-26 is tainted on outcomes and permitted ONLY as a frozen offline pre-freeze price check (never as certification); 2026-27 NBA sub-period prices and outcomes are SEALED effective immediately for any future MOD-PER-v2.

1. Evaluation window discipline: 2024-25 (>= 2024-10-01 first season): SPENT. Scored twice (MOD-13 outcomes + price_witness.json, and OPS-39 K >= 3 prices). Moves strictly into the development/validation pool (specifically serving as the out-of-time calibration validation block under Comb Borrow 2 if a v2 is ever built). 2025-26 (second season of MOD-13's 2,359-game holdout): TAINTED ON OUTCOMES, NOT A CERTIFICATION HOLDOUT. Although 2025-26 period prices have not yet been pulled or graded on git, MOD-13 already scored 2025-26 outcomes inside its holdout metrics (mean error, ECE, LL). Therefore, if a future MOD-PER-v2 is built strictly on <= 2024-25 (zero fit or tuning on 2025-26), 2025-26 banked prices from BACKTEST-PREP may be used once as an offline Stage A pre-freeze qualification screen, never as final certification. Certification window (Stage B): Full certification requires a strictly untouched forward window (2026-27 post-freeze games once pre-tip predictions and BestBook period closes/openers are banking append-only, or 2027-28 if MOD-PER-v2 is not registered until after the 2026-27 season).

2. Multiplicity penalty and upfront variant count: On MOD-13 v1 (closed): No retroactive penalty calculation is owed because v1 failed cleanly. Record the complete disclosed choice set on the row/report (1 built model, 2 residual families tested on fit window, 19-point residual-SD grid [0.80..1.25], 5-fold OOF Platt, fixed K = 40 with provenance unrecorded). On any future MOD-PER-v2 (declared up front in a SHA-256 hashed SCORECARD.json before Stage A/B scoring): a. Retire "any 1 of 4 slices = PARTIAL". Evaluate each slice (Q1 total, 1H total, Q1 spread, 1H spread) independently, applying Holm-Bonferroni across M = 4 slices on Prong 2 (market value-add): the strongest slice must clear one-sided alpha/4 = 0.0125 (z_date_cluster >= +2.24 on standalone paired LL, or 97.5% two-sided bootstrap LB > 0 on blend uplift across [0.15, 0.40]). If K > 1 candidate architectures enter the holdout simultaneously, adjust across all 4 x K slice-candidate tests (alpha/(4K)). b. Mandatory variant ledger: Log every fit-window choice attempted (shrinkage constant K, feature ablations, distribution families, dispersion grids, and discarded variants) in a committed variant table (adopting MOD-11 Comb Borrow 3 / MOD-13 Comb Borrow 1). Unexplained fixed constants (such as v1's K = 40) fail design review.

3. Seal directive: YES. Seal 2026-27 NBA Q1 and 1H period prices and outcomes for the MOD-PER family. Do not pull, inspect, or run diagnostic grades on 2026-27 NBA sub-period data for MOD-13. Keep 2026-27 untouched until either (a) a frozen MOD-PER-v2 commit + hashed SCORECARD.json opens it once, or (b) the family is permanently archived.

Registry Filing Note

File this ruling at beezy-docs/argon-rulings/2026-12-28-mod13-nba-periods-NEON-RULING.md, apply the Question 1 amendments to the MOD-13 row in WORKSTREAMS.md (including the OPS-39 DEAD-ON-PRICE supersession, the comb pointer to beezy-docs/research_notes/mod13-comb/REPORT.md, and this ruling citation), and close MOD-13 as DEAD-ON-PRICE / CLOSED.
