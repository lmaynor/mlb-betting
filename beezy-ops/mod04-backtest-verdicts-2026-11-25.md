# MOD-04 point-in-time backtest verdicts — Nov 25, 2026

Luc's direction (Nov 25, 2026, 10:55 CT): "We should be able to back test though / Or point in time forward test." He was right. Every in-scope family except DD/TD had untouched archive deep enough for a real point-in-time backtest, and the backtests have already settled several questions the 28-day forward windows were going to spend a month asking. Three candidate families are dead on evidence, two design questions are decided, and the rest split between genuinely promising and well-calibrated-but-still-behind. No pre-registered gate was changed by this program; the forward windows remain the registered deciders except where a pre-registered clause (the dispersion kill clause, the blocks ablation rule, the NHL split rule) fired on its own terms.

Method, one paragraph: features came only from each cluster's own leak-proof pre-game feature store, folds are expanding monthly windows where every fit uses data strictly before the scored month, and grading is against each cluster's pre-registered bars (slope in [0.75, 1.33], ECE at or below 0.030 to 0.035 by cluster, paired log-loss and Brier wins on identical rows). Market grading uses BettingPros consensus lines. Per-lane detail: ~/workspace/mod04-backtests/{a,c,d,g}/ (results.json + SUMMARY.md in each).

## Inventory correction that made this possible

The fringe verification memo recorded that no market line history exists for NBA steals, blocks, or NHL blocked shots. That is wrong as of today. The BettingPros library in GCS (the BNK-13 backfill) holds daily per-player line parquets for every in-scope family: NBA families from Oct 1, 2021 (1,421 files each), NHL families from Oct 1, 2022 (1,148 files each), running through Nov 24, 2026, with per-book odds and consensus rows. Two lanes independently caught a second trap: the box-score masters date games by UTC tip date while BettingPros dates by ET slate date, so naive date joins mispaired rows and materially misstated market comparisons; all joins below use the corrected convention. Net inventory by family:

| Family | Backtest class | Untouched span graded | n (market-joined) |
|---|---|---|---|
| NBA steals (a) | Full, market-referenced | Oct–Nov 2026 folds + Oct–Nov 2025 partial | 3,413 (+4,692 partial) |
| NBA blocks (a) | Full, market-referenced | Oct–Nov 2026 folds | 1,533 |
| NHL blocked shots (a) | Full, market-referenced (thin panel) | Oct–Nov 2026 folds | 633 (4.7% of OOF rows) |
| NBA assists (c) | Full, market-referenced | Oct–Nov 2026 folds | 2,517 |
| NHL assists (c) | Full, market-referenced | Oct–Nov 2026 folds | 8,310 |
| NBA points (d) | Sanity class only (proving shot is forward-only by registration) | 9 folds, Oct 2025–Nov 2026 | 23,794 |
| NBA threes (d) | Full, partial span | 5 folds, Nov 2025–Mar 2026 | 14,301 |
| NHL goals (d) | Full, market-referenced | 6 folds, Nov 2025–Nov 2026 | 43,303 |
| NHL points (d) | Full, market-referenced | 5 folds, Nov 2025–Nov 2026 | 20,451 |
| NBA combos PR/PA/PRA/RA (g) | Split-half PIT (fit Nov 2–12, score Nov 13–24) | Nov 13–24, 2026 | 945–1,050 per family |
| DD/TD (g) | Forward-only for the gate; research grades exist | n/a | 1,067 player-games (research) |

Two spans are still extending: Cluster (a)'s full 2025-26 fold chain and Cluster (c)'s 2025-10 to 2026-06 fold queue are running detached and resumable; their tables extend when the folds land. Cluster (d)'s threes folds for fall 2026 did not complete (each threes fold costs about 2,500 seconds on this VM).

## (i) Decided now, kill or clear

**NBA assists (c): dead.** The creation-by-conversion candidate fails every priced-row bar, decisively. Slope 0.093 pooled (0.420 on November only), ECE 0.114, paired log-loss versus the market +0.0799 (z +5.46), versus the serving blend +0.0401 (z +4.56). The unified GBDT ablation fails the same way, so the defect is the probability tail at real lines, not the creation/conversion split. The C4 skip condition also fails on backtest evidence (advisory only; its registered read is forward): banked features alone do not reach slope [0.85, 1.15] with the required market log-loss gain, so the Passing API data build remains the path if this family is pursued at all. A forward window would have to reverse a z above 5 deficit to save this candidate generation.

**NBA combos, all four families (g): dead as built.** Split-half PIT grades (research class, because the G1 gate excludes the whole population; see below): slopes 0.03 (PR), −0.04 (PA), 0.07 (PRA), 0.16 (RA); ECE 0.063 to 0.093 against a bar of under 0.03; paired log-loss deficits to the market constructs of +0.021 to +0.034 (z +2.0 to +3.3). This is the second joint construction to fail identically over the same marginals (MOD-03's moment-matched candidate was the first). The dependence layer is not the problem: the copula beats independence by +0.002 to +0.012 log-loss, an order of magnitude below the deficit. The marginals are the problem, and G1 says so mechanically: on the split-half fit window every archetype cell fails the 0.035 ECE gate, so 1,149 of 1,149 scored player-games are G1-excluded and the forward window has not started and cannot start until the constituent marginals from clusters (b), (c), and (d) pass G1. Student-t re-check: tail gain +0.0001 against the +0.0020 adoption trigger, not adopted, same as Nov 24.

**NHL goals (d): dead.** The covariate-dispersion upgrade grades slope 1.82, ECE 0.068, paired log-loss versus market +0.0200 (z +34.4) on 43,303 rows, and loses to the trained model already serving on the board subset (+0.0208, z +10.2). Whatever the forward window returns, this candidate is worse than what serves today.

**NHL dispersion kill clause (d): fired.** Covariate dispersion alpha(x) barely varies (standard deviation about 0.003) and still scores worse than fixed dispersion on identical rows: goals paired log-loss +0.0015 (z +25.4), Brier +0.00048 (z +19.9); points +0.00005 (z +1.73). Per the pre-registered clause, revert to fixed dispersion in both NHL heads.

**Blocks ablation (a): decided.** Hurdle-NB gain over plain NB is −0.0145 for blocks (and −0.0502 for steals), at or below zero, so per the ruling's own change-my-mind term the blocks head ships plain NB. The trainer's fold selection already picked plain NB for both heads.

**NHL assists split (c): cleared, adopt split.** The primary/secondary split beats the unified model on walk-forward count log-loss by −0.00165 (z −3.15) across 13,572 out-of-fold rows, extending the build sanity (−0.00326 on 1,403 rows) to significance. Under the pre-registered comparison rule the split is adopted. This decides the architecture question only; the family's gate question is in section (ii).

**NBA threes (d): fails on the span graded.** Slope 0.654, ECE 0.0301 (a marginal miss), paired log-loss versus market +0.0065 (z +4.37) on 14,301 rows across five monthly folds. The Beta-Binomial choice over direct NegBin was confirmed in every fold. Caveat: the graded span is Nov 2025 to Mar 2026; the fall 2026 folds did not complete, so this is a decisive failure on a large span that is not the most recent one.

**NBA points (d), sanity class only:** slope 0.014, ECE 0.160, paired log-loss versus market +0.0883 (z +31.5) on 23,794 rows. The structural candidate shows the same no-signal signature as the served model and the MOD-03 candidate before it. By pre-registration this neither passes nor fails the proving shot, which judges only the forward holdout. It is recorded here because Luc should know the shot's backtest support is nil.

## (ii) Supportive or mixed; the forward window still runs

**NBA steals (a): the strongest (a) family.** Calibration passes where the population is large: slope 0.967 and ECE 0.024 on 3,413 BettingPros-joined rows, slope 1.14 and ECE 0.033 on the full board window. Count log-loss beats the trailing-prior baseline significantly on the long partial span (paired z +4.61). Against the market it is a tie (ΔLL +0.0027, z +1.02); against the serving blend the wins are nominal and never significant (Nov 16–24: ΔLL −0.0052, z −0.93). The bar asks for paired wins; backtest says calibrated and competitive, not yet winning. Forward window decides.

**NHL blocked shots (a): promising, thin where it counts.** Best count result in the program: log-loss edge over the prior baseline at z +4.11 on 13,447 out-of-fold rows, and the only family nominally ahead of the market on joined rows (ΔLL −0.0067, z −0.88). But books post these lines for a small skater subset (633 joined rows, 4.7% of OOF), and on the board population (244 rows full window, 79 in the holdout slice) slope misses both ways (0.646 full, 1.655 holdout) and ECE sits just over the bar (0.039 to 0.041). The forward window banks exactly the priced subset that is thin here, so it remains the decider.

**NHL assists (c): calibrated, still behind.** With the split adopted: pooled slope 1.111 and ECE 0.016 pass the calibration bars, and the board-window slope is 0.996. But paired scores trail both the market (+0.0047, z +3.30) and the serving blend (+0.0078, z +4.13; Nov 16–24 +0.0093, z +2.86, with late-window ECE 0.039 also missing). A well-calibrated model that still loses paired comparisons does not clear the gate on backtest. Forward window decides.

**NHL points (d): same shape.** Slope 1.093 and ECE 0.011 pass; paired log-loss trails the market (+0.0066, z +8.46) and the blend (+0.0093, z +5.56). Forward window decides.

**NBA blocks (a): negative-leaning.** Slope passes (0.776 market-joined, in band), ECE passes on the market population (0.025) but misses on the board holdout slice (0.058). Paired comparisons against the blend are losses in both windows, though not significant (+0.0068, z +1.10 full; +0.0064, z +0.56 holdout), and the count edge over the prior baseline is the weakest in the cluster (z +1.33). Not a decisive kill, but the forward window starts with the evidence against it.

## (iii) Recommendations for Luc (not enacted)

1. **NHL assists (c):** the calibration prongs of its gate are already answered on 13,572 out-of-fold rows. If Luc wants the time back, the forward window for this family could be shortened to a paired-win-only read at n ≥ 500 banked rows without the 28-day minimum. Honest caveat: the paired deficits (z +2.9 to +4.1 against it) mean a shortened gate would most likely return "not yet" sooner, not a pass.
2. **Steals and NHL blocked shots (a):** same logic, weaker case. Both have significant count-level edges and in-band calibration on large populations; the only open prong is a significant paired win over the blend. Judging at the n ≥ 500 banked mark without the full 28 days is defensible for steals (which banks fast); blocked shots banks about 11 rows a day, so its 28 days bind before n does and shortening buys nothing there.
3. **No shortening recommended** for NBA assists (dead on backtest), combos (the window cannot start until marginals pass G1; the fix is marginal quality, not time), NHL goals (dead), NBA threes (fails on the graded span), or NBA points (the proving shot is forward-only under Luc's own registered terms; changing that is his call alone, and the sanity evidence says the shot has no backtest support).
4. **Program stop rule (k), flagged for awareness only:** the rule judges the first two gated clusters on forward evidence and is not triggered by backtests. For the record, backtest evidence for Cluster (a) shows no family with a significant paired win over the blend on any population graded, and Cluster (b)'s backtest remains blocked on its missing expected-goals inputs in the other lane. If Luc wants the stop rule evaluated on backtest evidence, that is a rule change for him to make.

## What still genuinely needs forward banking

Every family's registered gate, unchanged. Specifically: combos cannot start until validated marginals from (b), (c), or (d) pass the G1 ECE gate; DD/TD has zero banked rows and its gate counts from banked rows, not the 1,067 player-game research grades above (DD slope 1.14, ECE 0.030; TD slope 1.34, ECE 0.007 — calibrated in level, not gate evidence); NBA points' proving shot exists only in the forward window; and the four families in section (ii) need the forward window to answer the one question backtests left open, whether paired wins over the serving blend appear at significance on untouched future rows.

Records: per-lane results and summaries in ~/workspace/mod04-backtests/{a,c,d,g}/; program log entry and MOD-04 registry update filed Nov 25, 2026.
