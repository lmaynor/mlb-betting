# RES-07: Uniform Promotion Audit on the Soft-Line Frame

**Date:** November 16, 2026
**Question (Luc, Nov 16):** Are we able to promote any more models? Did we check the confidence of them and run profitability analysis on the softest line?
**Answer:** No candidate is promote-ready today. One candidate, NHL saves, meets its own gate's terms on pooled banked history and stays on track for its dated December 21 decision, but the same frame shows its current-season log loss has gone negative and its blend calibration fails the ECE doctrine in every window, so the December judgment now has two adverse facts it did not have before. Everything else fails on money at the median book, on calibration, or on both. The negative controls (NBA assists, NBA PRA) fail on the governing columns as they should, and the audit documents exactly how the softest-price column alone would have waved them through, which is why it is never the governing column.

## Verdict table

One frame for every candidate: production-form blend vs the multi-book BettingPros consensus on the same lines; ECE against the 0.015 doctrine; ROI on the house ROI5 selection (model-vs-consensus gap of at least 5pp, flat stakes) priced at the best quoted price in the panel (softest line) and at the median book on the same selections; date-cluster bootstrap CIs, 1,000 reps. Primary window is the 2025 season (2025-26) unless the candidate's gate reads pooled history. Full per-window numbers are in the sections below and in `res07-work/out/results.json`.

| Candidate | n (props) | LL gain of blend vs consensus | ECE (blend) | Softest-line ROI5 [95% CI] (bets) | Median-book ROI5 | Verdict |
|---|---|---|---|---|---|---|
| NHL saves, trained (pooled, gate basis) | 5,329 | +0.0032 | 0.026 ✗ | +5.4% [+1.3, +9.1] (2,424) | +3.3% | **GATE-DATED, Dec 21** |
| NHL saves, trained (2025 season only) | 2,729 | −0.0005 | 0.033 ✗ | −2.8% [−9.1, +3.4] (887) | −5.2% | current-season read fails |
| NHL SOG, public-model frozen blend | 16,010 | +0.0009 | 0.008 ✓ | +2.5% [−0.7, +5.6] (3,879) | −0.4% | **NO** |
| NBA rebounds | 19,051 | +0.0008 | 0.012 ✓ | +4.3% [+2.2, +6.9] (11,728) | −2.2% | **NO** |
| NBA threes | 15,812 | +0.0006 | 0.020 ✗ | +3.4% [+1.2, +5.5] (8,070) | −1.0% | **NO** |
| NBA points | 19,485 | +0.0000 | 0.009 ✓ | −1.0% [−2.6, +0.5] (13,445) | −5.2% | **NO** |
| NHL goals, trained | 46,520 | +0.0013 | 0.011 ✓ | −0.8% [−3.8, +2.5] (3,300) | −3.5% | **NO** |
| NHL assists, trained | 23,812 | +0.0003 | 0.009 ✓ | −1.5% [−4.1, +1.2] (6,368) | −3.4% | **NO** |
| NHL points, trained (coherent) | 21,415 | +0.0000 | 0.013 ✓ | −2.9% [−6.1, +0.3] (5,775) | −5.1% | **NO** |
| NBA assists (negative control) | 16,186 | +0.0003 | 0.011 ✓ | +3.6% [+1.3, +6.0] (9,862) | −2.9% | **NO** |
| NBA PRA (negative control) | 15,970 | +0.0000 | 0.011 ✓ | −2.6% [−4.3, −0.7] (10,410) | −5.2% | **NO** |
| NFL props | not run | — | — | — | — | **SKIPPED** (reason below) |

Read against the uniform RES-01 screen (blend weight c at least 0.25 AND median-book ROI5 at least +3%): only pooled saves passes both halves (c refit +0.63; median ROI5 +3.3%), and it still fails the ECE doctrine and the current-season read. No other candidate passes either half outright except NHL goals on c alone (+0.37, with negative ROI everywhere).

## NHL saves (trained model, served noxg form)

**Verdict: GATE-DATED, decision December 21, 2026. Do not promote early.**

- Own gate: promote iff LL gain at least +0.0020 and ROI above 0 at n=400, judged on the November 24 offline holdout. This audit is the soft-line companion to that holdout, not a replacement. On the pooled banked frame (Oct 2024 to Oct 2026, n=5,329 scored props) the gate's terms are met: LL gain +0.0032, ROI5 at the best price +5.4% [+1.3, +9.1] on 2,424 bets, ROI5 at the median book +3.3%, blend c refit +0.63 (t 5.8). This replicates the November 1 study's direction (c +0.75, ROI5 +7.2%) on a stricter consensus.
- Two adverse facts the December judgment must weigh. First, the 2025 season (2025-26) read has deteriorated: LL gain −0.0005, c refit +0.15 (t 0.8, not significant), ROI5 −2.8% at best and −5.2% at median. The pooled pass is carried by the 2024 season (LL gain +0.0070, ROI5 median +8.3%). The study's regime warning (ROI by season +12.2% / −1.5%) is confirmed and now extends to log loss, not just ROI.
- Second, calibration: blend ECE is 0.026 pooled, 0.033 in 2025, 0.041 in 2024, against the 0.015 doctrine. The blend's probabilities are not calibrated in any window even where they make money. Selections are 93 to 100% unders, so this is a one-sided book whose stated probabilities overstate their own accuracy.
- Method: walk-forward preds from `nhl/props/eval_serving.py` (quarterly refits, past data only), served variant noxg, blend weight 0.35 (production trained weight; fit on overlapping history, flagged in the method notes). Prices: BettingPros NHL daily archive, closing snapshots. Population note: the frame's consensus (at least 3 two-sided real books at the modal line) scores 5,329 props where the November study scored 7,350 on a looser consensus; the stricter population attenuates but does not reverse the signal.

## NHL SOG (public-model form plus our blend)

**Verdict: NO under the uniform standard.**

- The audited form is the one that exists in the banked record: the verified external model's frozen probabilities blended onto our BettingPros consensus (the production trained bundle has no SOG stat; the board-engine SOG form is unmeasured and was not audited). n=16,010 props, 2025-26.
- Confidence is genuinely good: LL gain +0.0009 for the frozen blend (LL 0.6806 vs consensus 0.6815, matching the November 11 replication exactly), ECE 0.0084, c refit +0.51 (t 5.7). The live-weight (0.30) c-only form is nearly identical (LL gain +0.0008, ECE 0.0095).
- Money is the failure. On the ROI5 selection the median book returns −0.4%; on the production-shaped task selections, the frozen blend at the 3pp gap band returns +5.3% [+0.2, +10.7] at the single best quote (replicating the replication's +5.1%) and −1.2% at the median book. The edge exists only at the best closing quote in a once-daily snapshot. That is a real soft-line fact and it is not a promotion case: at the price a bettor can actually get across the market (the median book), every selection set loses money, far under the +3% screen.
- Blind references at best price: over −4.0%, under −3.0%, so the panel's best quotes are not free money in general; the selection is doing work, just not enough to survive median pricing.

## NBA Tier 1: points, rebounds, threes

**Verdict: NO for all three. The December 15 confluence judgment (n=75 forward officials) is unaffected as a forward check, but this frame gives it no banked support.**

Common method: engine replayed walk-forward over the BettingPros NBA archive with the production no-absence form (`p_ship_noabs`; the oracle absence-aware form is not the production form and was not used), live blend weights (points 0.06, rebounds 0.14, threes 0.07; fit on this same history in the November 1 study, so the weight is in-sample and the c refit is the honest signal), consensus of at least 3 two-sided real books at the modal line, outcomes from the banked box-score master. Windows: 2025 season primary, 2024 secondary, pooled 2024+2025.

- **Points.** The model adds nothing: LL gain +0.0000 (2025) and −0.0001 (pooled), c refit +0.01 (t 0.8) and −0.00 pooled. ECE passes (0.009). ROI5 −1.0% at best, −5.2% at median (CI entirely negative). Consistent with the forward officials audit (−9.5%, n=229). NO on every column.
- **Rebounds.** The strongest NBA candidate and still a NO. Real but small information: LL gain +0.0008, c refit +0.13 (t 4.7), ECE 0.012 passes. ROI5 +4.3% [+2.2, +6.9] at the best price but −2.2% at the median book (CI entirely negative), against the +3% median screen. One genuine soft-line lead: restricting the production-shaped task selection to bets whose best quote was stamped before tip keeps ROI at +22.3% (n=568, pooled), positive in every quote-age bucket. That subset is not decision-grade evidence (it conditions on the winning book's stamp, and the officials forward audit at served prices returned −7.2%), but rebounds is the first retest candidate if a true intraday decision-time panel is ever banked for NBA.
- **Threes.** c refit +0.23 (t 5.0) in 2025, the largest in the NBA set, but pooled +0.16, LL gain only +0.0006, and ECE fails the doctrine (0.020 in 2025, 0.016 pooled). ROI5 +3.4% at best, −1.0% at median. NO: sub-threshold weight, failed calibration, negative median money.

## NHL trained skaters: goals, assists, points

**Verdict: NO on this frame for all three. Their formal gate remains the NHL-04 D4 shadow cohort judged December 28 at n=150; the frame says the cohort would have to contradict tens of thousands of banked props to change the answer.**

- Method: walk-forward preds from `eval_serving.py`, served variants xg_exp for goals and assists; points in its served coherent form (goals mu plus assists mu through the points model's own alpha), blend weights 0.37 / 0.34 / 0.175 (fit on overlapping history, flagged). xG tables rebuilt walk-forward from the banked shot files.
- **Goals.** c refit +0.37 (t 5.7) pooled, ECE 0.011 passes, LL gain +0.0013. ROI5 −1.8% at best and −4.4% at median pooled; primary season −0.8% / −3.5%. Information, not money, replicating November. Coverage caveat: the banked BettingPros goals archive starts March 14, 2025, so there is no full second season; the 2024 window is a March-April stub (n=2,871) and the pooled read is effectively one full season plus Oct 2026.
- **Assists.** c refit +0.26 (t 4.6) pooled but +0.18 in the primary season; the model's own LL is worse than the market's in the eval scoring (0.6220 vs 0.6200) and the blend's LL gain is +0.0006. ROI5 −0.7% at best, −2.3% at median pooled. A small production-shaped task subset (n=140) shows +9.3% at the median book, but on 0.3% of props with a CI that crosses zero; the ROI5 read on 14,383 bets governs. NO.
- **Points (coherent).** c refit +0.16 (t 2.8), under the 0.25 screen; LL gain +0.0001; ROI5 −2.2% at best with the CI entirely negative [−4.1, −0.1], −4.0% at median. The weakest skater. NO.

## Negative controls: NBA assists and NBA PRA

**Verdict: NO for both, and the frame kills them on the governing columns, as required.**

- Assists: LL gain +0.0003, c refit +0.12, ROI5 median −2.9% (2025) and −4.4% (pooled), task-selection median ROI −15.9%. PRA: LL gain 0.0000, c refit +0.02, ROI5 −2.6% at best and −5.2% at median, both CIs negative. Both are consistent with their forward officials records (−18.8% and −26.5%).
- The controls earn their keep in the cross-cutting section below: on the softest-price column alone, assists would have looked like the best candidate in the entire audit (+47.9%). Any future audit that governs on best price will promote the controls. That is the frame working as designed.
- Side note: assists has 0.0% Novig two-sided coverage in the BettingPros panel (24,967 prop-days), so no sharp-reference read exists for it; the soft benchmark governs, as briefed.

## NFL props: skipped, with reason

Production NFL player-prop probability is the market itself (officials blend weight c = 0 by design, and no NFL stat is official-eligible), so there is no production-form model candidate to audit. The only nonzero-c NFL form, the hierarchical engine (rush yards c +0.25), is gated out of the served board and is exactly what NFL-02's scheduled November 24 holdout judges; running it here would duplicate that holdout on overlapping data. EVSweep NFL board archives exist only on game days from October 18, 2026, which is a forward-shadow panel, not a banked decision-time history for this frame. Skipped per the brief's condition.

## Cross-cutting findings

1. **The softest-price column has two documented failure modes, and both fired in this audit.** (a) Stamp contamination (NBA): the BettingPros day file carries each book's last quote, and 55 to 83% of the production-shaped task selections' "best" quotes are stamped at or after the scheduled start (the freeze/close stamp window and beyond). Points is the clean case: headline task ROI +34.6% pooled collapses to −3.4% (n=105) when the best quote is required to be stamped before tip. (b) Order-statistic inflation (everywhere): selecting on the gap between the blend and the single most deviant of roughly 15 books manufactures positive best-price ROI even for the negative controls (assists task ROI +47.9% at best, −15.9% at median; PRA is the exception that stays near zero). The median-book column is robust to both failure modes, which is why the RES-01 screen is written on it. Report best price, govern on median.
2. **The production EV cap is not the binding gate anywhere.** Capping task selections at +10% blended EV (the PRD-04 MAX_BLEND_EV rule) nearly empties every set (SOG n=2 at the live weight, saves n=0 to 3, skaters n=2 to 32, because a 5pp probability gap implies roughly +10% EV by construction). The officials stack's binding constraints are its score and confluence layers, not the EV cap. Worth knowing before anyone tunes the cap.
3. **Calibration and money disagree in both directions.** Saves makes money pooled with failed calibration (ECE 0.026 to 0.041); SOG is well calibrated (0.008) with no median-book money. ECE and ROI are separate gates and neither substitutes for the other.
4. **Populations differ from the November studies, deliberately.** The frame's consensus (at least 3 two-sided real books at the modal line, one construction for all candidates) scores fewer props than several original studies (saves 5,329 vs 7,350). Where the frame and a study disagree in magnitude, the frame's number governs for promotion purposes because it is the same yardstick for every candidate; directions replicated in all ten cases.
5. **No sharp reference exists in the banked panels.** BettingPros carries no Pinnacle or Novig two-sided lines for these markets (NBA assists Novig coverage is literally 0.0%), so the brief's secondary sharp-reference LL line is omitted per candidate rather than estimated. The soft consensus benchmark governs throughout, per the November 11 doctrine.

## Method notes

- **Frame.** Per candidate: log loss of the production-form blend vs the multi-book consensus on identical lines; ECE of the blend in 10 equal-frequency bins against the 0.015 doctrine (consensus ECE tracked alongside, 0.008 to 0.013 in these panels); blend c refit by game-clustered score test; ROI5 (house rule: model side where model-minus-consensus is at least 5pp) and task selections (side with the larger blend-minus-implied gap at the best price, kept at 5pp, 3pp secondary) priced at the best quoted price and at the median book from the same snapshot; CIs by date-cluster bootstrap, 1,000 reps, seed 7. Blind over/under at best price reported per candidate as regime references (all between −14% and +4%; no panel is blindly beatable).
- **Sources.** BettingPros daily archives banked in GCS (`Odds/bettingpros_nhl/{saves,goals,assists,points,shots}`, `Odds/bettingpros_nba/{points,rebounds,assists,threes,points-assists-rebounds}`), closing snapshots: each book's last quote in the day file, stamps clustering at the freeze. NBA outcomes and engine history: `NBA/player_boxscores_master.csv`; NHL outcomes and frames: the banked NHL masters plus shot files 2023-2026. SOG model probabilities: the external model's committed lines file, population from the November 11 replication (16,010 matched props). No DEC-08 or OddsAccum intraday panel exists in the bank for these markets, so the BP closing snapshot is the decision-time panel for every candidate; that limitation is finding 1 above.
- **Walk-forward discipline.** NHL trained preds and NBA engine probs are walk-forward (quarterly or per-game refits on past data only); xG tables are out-of-season walk-forward values. Two flagged exceptions, stated rather than hidden: the NBA live blend weights and the NHL trained blend weights were fit on history that overlaps this evaluation window (the November 1 studies), so blend-level reads are in-sample for the weight; the c refits, which re-estimate the weight on the same data, are the conservative signal and are what the verdicts rest on. The SOG frozen weights were fit on external data through October 2025 and transferred, the same caveat the November 11 replication carried.
- **Runs.** All numbers come from runs executed November 16, 2026 in `~/workspace/beezy/res07-work/` (frame.py, assemble.py, nhl_median_panel.py, sog_panel.py, nba_diag.py, nba_diag2.py; harness outputs under `out/`, full metrics in `out/results.json`). The NBA harness's own report render did not complete after a VM restart; its priced and extras outputs were banked and complete, and every NBA number here was computed from them by the frame, not taken from the harness report. One infrastructure note: the xG rebuild and the first NBA replay were interrupted by a VM restart and rerun from banked checkpoints; no number in this memo comes from an interrupted run.
- **What this audit does not do.** No production changes, no flag changes, no merges. The dated gates keep their own evidence: November 24 saves holdout and NHL-05 SOG cohort, December 15 NBA confluence, December 21 saves decision, December 28 skater cohort. This memo is the common-yardstick companion to those judgments.

*RES-07 promotion-audit-softline. Registry: ~/workspace/beezy/WORKSTREAMS.md. Working files: ~/workspace/beezy/res07-work/.*
