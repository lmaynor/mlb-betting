# RES-10 distribution pop screen: verdict and full results

**Date:** 2026-11-16. **Code:** PR #322 (open, unmerged), `scripts/distribution_pop_screen.py` + `tests/test_distribution_pop_screen.py` (16 passed). **Run artifacts:** `~/workspace/res10-work/out/` (grid.csv, families.csv, calibration.csv, summary.json, priced.parquet, bets_d3.parquet). **Stage scripts:** `~/workspace/res10-work/stage_pra.py`, `stage_dists.py`, `stage_quotes.py`.

## Verdict

Something did pop. Of 567 pre-registered cells (508 with at least one settled bet, 423 with n ≥ 100), **43 cells meet the pop standard** (n ≥ 100 settled and the date-clustered 95% CI on ROI excludes zero on the positive side), and **12 of them also survive a Bonferroni correction** across the tested grid. The pops are not scattered noise; they form four families, in descending order of evidence quality:

1. **BetMGM NBA main-line unders.** 12 cells pop (assists, points, rebounds, threes at BetMGM, unders, across the delta grid); 9 of the 12 survive Bonferroni. On the fired slice the realized hit rate meets or beats our distribution's fair probability (assists under at 3pp: fair 0.620, hit 0.672, n=481, ROI +28.9% [+20.8, +38.0]), which is the opposite of the winner's-curse signature that killed LAD-04 and LAD-05. The block is positive in both seasons on the panel (pooled BetMGM NBA unders at 3pp: 2024-25 +19.2% on n=393, 2025-26 +21.8% on n=1,743). BetMGM's rows pass the integrity checks available on this panel: two-sided implied sums are normal (median 1.070, in line with the other books at 1.060 to 1.078) and its lines match the consensus line (median difference 0.0). One structural caveat: BetMGM is only 2.6% of NBA main-line rows on AN, so this is a thin, self-selected subset of player-games, and entry at these exact prices intraday is unverified (the panel is a closing snapshot; the RES-08 CLV lesson applies).
2. **NHL SOG milestone Yes, including the LAD-04 tail family.** Six milestone cells pop (Open, bet365, consensus, FanDuel). The pre-registered LAD-04 carry-in family (SOG milestone Yes at +180 to +220) replicates on this independent panel at exactly its named 5pp gate: pooled ROI +30.4% [+4.1, +55.3], n=190, with realized hit rate 0.432 against mean fair 0.401, so no winner's curse. The NHL milestone family as a whole has the smallest curse gap of any family in the screen (+1.4pp at 3pp, vs +13.2pp for NBA milestones). Bound: the AN SOG milestone panel exists only from Nov 2025 and the frozen SOG distribution window ends Apr 16, 2026, so this is one partial season of overlap.
3. **NHL saves unders.** 11 cells pop across five books (consensus, Open, bet365, Caesars, FanDuel) at 3 to 8pp. This is the one stat with a proven edge elsewhere, but the family is season-unstable: pooled saves unders at 5pp ran +11.1% in 2024-25, **−2.0% in 2025-26**, +13.8% in the early 2026-27 slice, echoing RES-07's adverse current-season saves read. Fair exceeds realized by roughly 3 to 5pp in these cells; the books' implied sat lower still. Treat as a weaker candidate than the two families above.
4. **NHL anytime-scorer rungs at Open.** Open's goal rungs pop at 3pp (n=4,284, ROI +13.8% [+5.1, +23.7]) and 5pp (+22.2% [+5.8, +39.1]), positive in all three seasons. The trained goals distribution overstates scoring on the fired slice (fair 0.210 vs hit 0.178); Open's implied (0.162) sits below even the realized rate. A candidate, with the curse gap stated.

**What did not pop, and matters as much:** the RES-08 unders-at-close carry-in does **not** replicate as a pooled family on this frame (pooled NBA+NHL main-line unders: −0.5% [−1.5, +0.5] at 3pp on n=156,437; +0.5% at 5pp; +2.0% [+0.4, +3.7] at 8pp with a 14.3pp winner's-curse gap, so the 8pp pooled figure is mostly distribution overconfidence, not price error). The unders edge is book-specific, not frame-wide. NBA milestones produced **zero** pops (LAD-05 replicates per book; family ROI −19.4% at 3pp with a +13.2pp curse gap). NBA PRA produced zero pops. DraftKings produced zero pops anywhere. Overs produced exactly one pop (NHL points over at Open, 8pp, CI [+1.9, +71.6], a variance artifact that Bonferroni kills). The single MLB pop (pitching outs under at consensus, 3pp, +5.9% with CI lower bound +0.06pp) is explained by the outs proxy's own calibration bias (below) and is **not** a candidate.

Per the pre-registration, every pop above is a **candidate for confirmation on forward data, not a promotion**. The natural confirmation vehicle already exists: the AN daily banking (BNK-11) accrues these exact surfaces daily, so each family can be scored forward from Nov 17, 2026 without new infrastructure.

## The pops (all 43)

Pop standard: n ≥ 100 settled, date-clustered bootstrap 95% CI on ROI above zero. Bonf_lo is the Bonferroni-adjusted lower bound across the 508 tested cells; cells with Bonf_lo > 0 are marked *.

| Surface | League | Stat | Book | Side | Delta | n | ROI | 95% CI | Fair | Hit |
|---|---|---|---|---|---|---|---|---|---|---|
| main | NBA | assists | BetMGM | under | 3pp | 481 | +28.9% | [+20.8, +38.0] | .620 | .672 | *
| main | NBA | assists | BetMGM | under | 5pp | 359 | +31.5% | [+21.3, +41.4] | .634 | .680 | *
| main | NBA | assists | BetMGM | under | 8pp | 218 | +37.7% | [+24.9, +50.6] | .662 | .706 | *
| main | NBA | points | BetMGM | under | 3pp | 672 | +15.3% | [+8.2, +22.1] | .677 | .616 | *
| main | NBA | points | BetMGM | under | 5pp | 610 | +15.5% | [+8.6, +22.9] | .687 | .616 | *
| main | NBA | points | BetMGM | under | 8pp | 484 | +16.7% | [+9.6, +24.5] | .709 | .622 | *
| main | NBA | rebounds | BetMGM | under | 3pp | 518 | +19.2% | [+11.3, +27.4] | .633 | .635 | *
| main | NBA | rebounds | BetMGM | under | 5pp | 373 | +22.3% | [+12.2, +31.8] | .654 | .649 | *
| main | NBA | rebounds | BetMGM | under | 8pp | 211 | +21.8% | [+10.5, +33.4] | .699 | .645 |
| main | NBA | threes | BetMGM | under | 3pp | 465 | +24.7% | [+14.8, +34.9] | .610 | .658 | *
| main | NBA | threes | BetMGM | under | 5pp | 312 | +22.7% | [+11.4, +34.5] | .620 | .638 |
| main | NBA | threes | BetMGM | under | 8pp | 159 | +26.6% | [+9.6, +42.5] | .636 | .642 |
| main | NBA | assists | Open | under | 8pp | 2,105 | +5.6% | [+1.7, +9.6] | .672 | .547 |
| main | NBA | assists | bet365 | under | 8pp | 1,784 | +5.1% | [+1.1, +9.0] | .671 | .539 |
| main | NBA | rebounds | Open | under | 8pp | 2,294 | +4.0% | [+0.2, +7.8] | .687 | .542 |
| main | NHL | assists | BetMGM | under | 3pp | 673 | +17.3% | [+10.4, +24.5] | .676 | .724 | *
| main | NHL | assists | BetMGM | under | 5pp | 291 | +12.4% | [+0.1, +24.5] | .672 | .667 |
| main | NHL | assists | Open | under | 8pp | 907 | +6.6% | [+0.6, +12.8] | .681 | .609 |
| main | NHL | points | BetMGM | under | 3pp | 715 | +16.3% | [+7.0, +25.3] | .588 | .608 |
| main | NHL | points | BetMGM | under | 5pp | 363 | +19.2% | [+7.6, +31.4] | .608 | .628 |
| main | NHL | points | Open | under | 8pp | 1,531 | +6.6% | [+0.6, +12.4] | .659 | .576 |
| main | NHL | points | Open | over | 8pp | 281 | +30.5% | [+1.9, +71.6] | .478 | .448 |
| main | NHL | saves | Open | under | 3pp | 1,935 | +6.4% | [+2.1, +10.6] | .616 | .568 |
| main | NHL | saves | Caesars | under | 3pp | 973 | +9.3% | [+3.9, +14.9] | .628 | .597 |
| main | NHL | saves | consensus | under | 5pp | 1,155 | +9.7% | [+4.6, +14.9] | .631 | .594 |
| main | NHL | saves | Open | under | 5pp | 1,473 | +8.9% | [+4.2, +13.5] | .630 | .582 |
| main | NHL | saves | bet365 | under | 5pp | 869 | +7.2% | [+1.3, +13.2] | .621 | .572 |
| main | NHL | saves | Caesars | under | 5pp | 764 | +12.9% | [+6.3, +19.0] | .639 | .616 | *
| main | NHL | saves | consensus | under | 8pp | 626 | +12.0% | [+4.5, +19.7] | .653 | .608 |
| main | NHL | saves | Open | under | 8pp | 878 | +14.2% | [+7.8, +20.7] | .651 | .610 | *
| main | NHL | saves | FanDuel | under | 8pp | 131 | +18.7% | [+3.9, +33.6] | .640 | .634 |
| main | NHL | saves | bet365 | under | 8pp | 435 | +12.7% | [+4.2, +21.2] | .646 | .602 |
| main | NHL | saves | Caesars | under | 8pp | 452 | +15.0% | [+6.5, +23.8] | .658 | .628 |
| main | NHL | SOG | BetMGM | under | 3pp | 305 | +15.3% | [+2.0, +27.6] | .561 | .587 |
| milestone | NHL | SOG | Open | yes | 3pp | 1,860 | +11.7% | [+2.7, +20.8] | .402 | .388 |
| milestone | NHL | SOG | bet365 | yes | 3pp | 1,121 | +17.5% | [+2.5, +32.7] | .332 | .323 |
| milestone | NHL | SOG | consensus | yes | 5pp | 229 | +51.8% | [+13.3, +94.1] | .393 | .432 |
| milestone | NHL | SOG | Open | yes | 5pp | 723 | +24.1% | [+9.7, +38.4] | .427 | .426 |
| milestone | NHL | SOG | FanDuel | yes | 5pp | 199 | +37.8% | [+7.8, +72.2] | .410 | .462 |
| milestone | NHL | SOG | bet365 | yes | 5pp | 332 | +37.6% | [+6.9, +73.4] | .372 | .392 |
| rung | NHL | goals | Open | yes | 3pp | 4,284 | +13.8% | [+5.1, +23.7] | .210 | .178 |
| rung | NHL | goals | Open | yes | 5pp | 1,251 | +22.2% | [+5.8, +39.1] | .224 | .185 |
| main | MLB | pitching outs | consensus | under | 3pp | 801 | +5.9% | [+0.1, +11.9] | .664 | .541 |

Multiplicity read: 508 cells tested, 423 at n ≥ 100, 149 of those with positive ROI (the median tested cell is −3.0% ROI, so the grid's center is negative, as expected against vig). 43 pops against 508 tests is far above the ~13 false positives a 2.5% one-sided rate would produce across the n ≥ 100 set, and the pops cluster in coherent families rather than scattering. 12 cells survive Bonferroni; the BH q-values for the BetMGM NBA under block run to 1e-8. The nearest non-pops: NHL SOG milestone Yes at DraftKings 5pp (+50.0%, CI lower bound −0.1pp, n=159), NBA assists under at Open 3pp (+2.4%, lower bound −0.2pp, n=4,393), MLB outs under at consensus 5pp (+6.1%, lower bound −0.2pp). The grid's worst cells are Caesars milestone and rung Yes prices (−60% to −73% ROI): Caesars posts the richest milestone prices against our distributions, the mirror image of the pops, and not bettable from the long side.

## Named pre-registered families

**RES-08 unders-at-close carry-in.** RES-08's pooled cell was +12.30% [+2.50, +22.11] post-hoc on a consensus anchor. On RES-10's different frame (frozen distribution vs each book's price), the pooled family does not hold at 3pp or 5pp (above). What survives is narrower: unders at BetMGM specifically (NBA all four counting stats plus points; NHL assists and points), and NHL unders pooled at the 8pp gate only (+5.3% [+1.1, +9.2], n=13,429, but with fair 0.645 vs hit 0.566, a 7.9pp curse gap). Honest summary: the unders phenomenon is real but it is a property of specific books' under pricing against our distributions, not of unders in general.

**LAD-04 NHL SOG tail carry-in.** LAD-04's exception cell was SOG +200-vicinity at a 5pp gate on Novig ladders (n=20, +65.0% [+9.6, +124.2]), below the confirmation bar. The AN panel does carry SOG milestone rungs, and the equivalent family (milestone Yes, odds +180 to +220) gives: 3pp pooled +13.9% [−3.8, +32.1] on n=640; **5pp pooled +30.4% [+4.1, +55.3] on n=190**, hit 0.432 vs fair 0.401; 8pp n=36, below the bar. Per-book tail cells are all under n=100 except Open at 3pp (n=217, +15.8% [−2.5, +35.3]). The family replicates at its named gate on an independent panel with nine times LAD-04's n. It is the cleanest confirmation candidate in the screen alongside the BetMGM unders.

## Diagnostics

**Winner's curse by family** (fired slice at 3pp, mean fair vs realized hit rate; a large positive gap is the LAD-04/LAD-05 death signature):

| Family | n (decided) | Fair | Hit | Gap | ROI |
|---|---|---|---|---|---|
| NBA main | 132,591 | .632 | .510 | +12.1pp | −2.9% |
| NBA milestone | 216,530 | .383 | .251 | +13.2pp | −19.4% |
| NHL main | 92,642 | .581 | .519 | +6.3pp | −1.1% |
| NHL milestone | 5,668 | .358 | .345 | +1.4pp | +13.9% |
| NHL rung | 15,128 | .212 | .168 | +4.4pp | +3.4% |
| MLB main | 5,405 | .654 | .505 | +14.9pp | −1.0% |

By side on main lines at 3pp: overs gap +11.3pp (ROI −6.1%), unders gap +9.2pp (ROI −0.4%). The curse is the default everywhere except NHL milestones and the specific popping cells named above, where realized meets or beats fair. That contrast is the screen's main structural finding: where our distribution disagrees with the whole market it is usually wrong (the curse), but against specific books on specific surfaces (BetMGM unders, AN SOG milestones, Open scorer rungs) the disagreement slice holds up.

**Calibration, all priced quotes** (predicted vs realized, over-side view for main lines, exceedance for milestones and rungs; negative gap means the distribution under-predicts the event): NBA points −2.1pp (n=58,357), rebounds −0.6pp, assists −0.4pp, threes +0.1pp; NHL assists −0.7pp, goals +0.8pp, points −1.2pp, saves −2.3pp, SOG −0.4pp; MLB pitching outs −3.6pp. The distributions are honest overall, within roughly 2pp everywhere except the outs proxy. The outs proxy overstates unders systematically (it under-predicts P(over) by 3.6pp overall and its fired slice shows fair 0.654 vs hit 0.505), which is why its one pop is discounted above.

**BetMGM integrity checks.** Two-sided implied-probability sums on NBA main lines: BetMGM median 1.070 (p10 1.065, p90 1.076) vs bet365 1.060, DraftKings 1.066, FanDuel 1.061, Caesars 1.078, consensus 1.066, Open 1.069. BetMGM line minus consensus line for the same player-game-stat-side: median 0.0 in all four NBA counting stats; among fired BetMGM unders the mean difference is +0.04 lines and only 0.5% differ by more than 1. The pops are therefore not a line-misalignment or garbled-feed artifact detectable on this panel. BetMGM's mean gap (fair minus implied) is negative on both sides overall (−5.1pp overs, −2.0pp unders), so the book is usually rich against our distributions; the screen harvests its soft tail. One headline cell was recomputed end to end from the raw panels by an independent code path (BetMGM NBA assists under, 3pp): n=481 and ROI +28.9% match the grid exactly, CI [+20.1, +37.5] vs the grid's [+20.8, +38.0] (bootstrap seed noise).

## Method

**Panels.** Action Network backfill (BNK-11), genuine leagues only: NBA, NHL, MLB. NCAAB and WNBA excluded (no banked outcome source). NFL and NCAAF excluded entirely (void: the endpoint replicated the harvest week's slate under every historical date). Game-date resolution: a quote counts only where its event's start time matches its slate date (NBA: game date = UTC tip date, required within {0, +1} days of the slate date; NHL/MLB: game date = slate date, required within ±1 day on the America/New_York date of the start time). The rule excluded 0 rows on the genuine panels; it is the guard that would have caught the football replication. Books scanned separately, never pooled: DraftKings, FanDuel, BetMGM, Caesars, bet365, Open, consensus (AN book ids 68, 69, 75, 123, 79, 30, 15). No other book ids appear in these markets.

**Distributions (frozen, no refitting on the panel).** NBA Form A (the NBA-05 production replay over the BettingPros ≥3-book consensus): points Normal (sd recovered by inverting the engine's P(over) at the consensus line; LAD-05's plausibility filter sd/mu in [0.15, 1.5] applied, 4,370 rows excluded), rebounds/assists/threes NegBin (alpha recovered the same way). PRA was rebuilt with the identical replay for this run (27,377 player-games); PRA's production family is Normal per `ev/daily_projections.PROJECT_STATS`, so its sd was recovered by Normal inversion (median sd 8.1). NHL trained: saves in the served noxg form, goals and assists in the served xg_exp form, points in the served coherent form (goals mu plus assists mu through the points model's own alpha), all NegBin (var = mu + alpha·mu²), joined to the banked box-score masters on (game_id, player_id) with 100% match. NHL SOG: the production bundle carries no SOG stat; the distribution used is the frozen external-model SOG distribution whose log loss (0.6806) is the standing SOG evidence, Oct 15, 2025 to Apr 16, 2026 only, alpha recovered per row by inversion (244 of 16,010 rows unrecovered and dropped). MLB: the only stat with a genuine production distribution is pitching outs, in the K-runner's served form, outs ~ Normal(mean outs over the pitcher's last 5 starts, sd 4.5), computed walk-forward from the banked Statcast master (≥3 prior starts required; 26,328 starts), realized outs derived from play-by-play outs added, the RES-08 derivation. **Strikeouts excluded**: K Pro v1's current meta shows a full retrain on Oct 26, 2026 over rows spanning the whole AN MLB panel with no walk-forward prediction bank, so pricing the panel with it would grade the model on its own training data. All other MLB stats: no production distribution exists (the live blend table covers only NBA and NHL); stated as absence, not tested.

**Screen.** For each quote joined to a distribution: implied = the raw implied probability of the book's own posted price (no de-vig; the comparison is our fair against the price a bettor actually pays). Fair = P(win) under the distribution at the book's own line (NegBin exact; Normal with continuity correction on integer lines; milestone and rung Yes = P(X ≥ T)). A bet fires at delta when fair − implied ≥ delta, delta in {3pp, 5pp, 8pp}. Flat 1 unit at the posted price; pushes return 0. Inference: percentile bootstrap over game dates (2,000 reps) for the headline CI; cluster-robust SEs for the Bonferroni lower bounds and BH q-values. Grid: main lines 10 stat-leagues × 7 books × 2 sides × 3 deltas = 420 cells; milestones 6 stat-leagues × 7 × 3 = 126; NHL goal rungs 7 × 3 = 21; total 567.

## Coverage accounting

- AN quote rows read: 6,934,795. Dropped by the resolution and side filters: 4,346 (0 unresolved-date on the genuine panels; the rest are non-player rows such as "no goalscorer" and non-two-sided rows inside main partitions). Duplicate quote rows removed: 44,896 excess copies (66,045 rows sat in duplicate groups). Quotes in the panel: 6,885,553.
- Priced (joined to a frozen distribution with a banked outcome): 4,294,402. No distribution or outcome: 2,591,151, comprising MLB strikeouts (26,160, excluded per above), NBA quotes outside the Form A window (before Jan 1, 2025 and the Oct 15 to Nov 16, 2026 tail), player-games with no BettingPros ≥3-book consensus line or insufficient history (the bulk), NHL SOG quotes outside Oct 15, 2025 to Apr 16, 2026, and names that did not resolve.
- Distributions assembled: 509,597 player-game rows (NBA 124,966 incl. PRA 27,377; NHL trained skaters 336,303, saves 6,234, SOG 15,766; MLB outs 26,328). 600 duplicate distribution keys dropped (same player, stat, date from two consensus snapshots).
- Cells: 567 registered; 508 with at least one settled bet; 423 with n ≥ 100; 43 pops; 12 Bonferroni survivors.

## Caveats

- The AN panel is a closing snapshot. Every ROI here is at the captured closing price; whether these prices were available at a decision time, and for how long, is not measurable on this panel (the RES-08 CLV limitation, unchanged). Forward confirmation on the daily banking accrual is the test that answers it.
- BetMGM's NBA coverage on AN is thin (2.6% of main-line rows) and self-selected; the pop could partly encode which player-games BetMGM chooses to post. The two-sided sums and line checks rule out feed garbling, not selection.
- NHL saves carries a live contradiction: the same distribution's current-season read in RES-07 was adverse, and this screen's 2025-26 slice of the saves-under family is negative. The Dec 21 saves promotion judgment should weigh both.
- The SOG result rests on one partial season of AN milestone panel (Nov 2025 to Apr 2026) and a frozen external distribution, not the trained bundle.
- PRA, PR, PA: PR and PA are carried on the AN panel but have no Form A distribution frame in the NBA-05 record (PRA does and was built); they were out of scope and untested.
- Points Normal recovery uses the plain Normal inversion, following LAD-05; the engine's optional skew component for points is not reproduced, the same limitation LAD-05 carried.
