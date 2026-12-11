# LAD-05: Milestone arm test: our NBA distributions vs Action Network one-sided milestone prices

Date: 2026-11-16. Analysis only; no production changes. Companion to LAD-04 (alt-rung +200 test on Novig two-sided ladders, `alt-rung-plus200-test-2026-11-16.md`), BNK-10 (`action-network-discovery-2026-11-16.md`) and BNK-11 (`action-network-backfill-build-2026-11-16.md`).

## Verdicts

**NO for every market.** Betting Yes on Action Network milestone prices wherever our production distribution's exceedance probability clears the raw price-implied probability by 3pp or more loses money in all four stats, at every individual book, in the focus band (+150 to +300) and across the full price range. The least-negative surface (best price across the five real books, focus band, 3pp gate) is still negative or indistinguishable from zero in every stat:

| Market (best-of-books, +150..+300, gate 3pp) | n | Realized hit | Mean predicted | Mean implied | ROI [95% CI] |
|---|---|---|---|---|---|
| Points | 2,864 | 0.318 | 0.482 | 0.325 | -2.5% [-8.3, +3.2] |
| Rebounds | 4,477 | 0.299 | 0.417 | 0.318 | -5.7% [-10.4, -1.2] |
| Threes | 1,962 | 0.311 | 0.408 | 0.321 | -3.1% [-9.8, +3.4] |
| Assists (control) | 2,917 | 0.284 | 0.416 | 0.319 | -12.1% [-16.7, -7.4] |

Per book, focus band, 3pp gate (ROI [CI], n):

| Book | Points | Rebounds | Threes | Assists |
|---|---|---|---|---|
| DraftKings | -15.1% [-20.4, -9.4], 2,633 | -14.0% [-18.7, -9.3], 3,561 | -9.4% [-17.3, -1.5], 1,265 | -20.9% [-26.1, -15.7], 2,287 |
| FanDuel | -15.0% [-24.0, -5.6], 974 | -2.6% [-12.5, +6.8], 938 | -12.7% [-24.4, +0.5], 553 | -1.4% [-13.3, +10.8], 475 |
| BetMGM | -16.5% [-26.1, -6.4], 794 | -18.7% [-29.9, -7.4], 639 | -23.1% [-35.7, -9.9], 429 | -21.9% [-36.3, -8.7], 385 |
| Caesars | -45.0% [-57.7, -31.2], 553 | -43.3% [-59.3, -25.3], 271 | -60.5% [-82.3, -33.9], 89 | -65.8% [-78.9, -50.9], 194 |
| bet365 | -9.4% [-15.7, -3.1], 2,275 | -4.7% [-11.5, +2.4], 1,668 | -6.7% [-14.2, +0.7], 1,348 | -11.1% [-18.5, -3.0], 1,154 |
| Consensus (reference only) | -14.7% [-20.1, -9.1], 2,811 | -13.3% [-18.0, -8.6], 3,787 | -12.1% [-19.8, -4.3], 1,359 | -21.8% [-26.9, -16.7], 2,444 |

The 5pp gate does not rescue any cell; in most cells it makes ROI worse (assists best-of-books -12.7%, rebounds best-of-books -7.7%), the same signature LAD-04 found on Novig: the rows where we disagree most with the price are the rows where we are most wrong. Full price range at best-of-books, 3pp gate: points -21.2% (n=20,741), rebounds -12.1% (n=24,519), threes -17.5% (n=11,438), assists -21.6% (n=15,152). The focus band is the kindest slice of a negative family, not a pocket inside it. Per-threshold cells (pooled real books, band, 3pp gate) are negative at every threshold with n >= 200, from points 10+ (-14.6%, n=3,100) to rebounds 5+ (-5.5%, n=1,500).

**The one least-negative cell, judged by the LAD-04 standard:** points at best-of-books in the narrow +180..+220 vicinity returns +3.1% [-5.8, +12.3] at the 3pp gate (n=911) on the cleaned frame. It does not meet even the paper-track watch bar that LAD-04's SOG cell met: its interval includes zero, and its season split flips sign (2024-25 slice of the band cell -9.5% [-17.4, -1.7], n=1,346; 2025-26 slice +3.7% [-4.7, +11.9], n=1,518). LAD-04's watch cell at least excluded zero. This one is recorded here so it is not rediscovered as new; it is not a promotion candidate and not a watch candidate.

**Control check:** assists, the market already known dead (NBA-05, RES-07), loses at or near the worst rate on every surface, as designed. The pipeline detects the dead market; the negative verdicts on the other three stats are not a pipeline artifact.

**What this closes and what it does not:** it closes the milestone arm of the alt-rung program. Our distributions do not beat retail one-sided milestone prices, on a second independent price source, with a second mechanism (below). It does not reopen LAD-04's accrued-ladder arm (FanDuel and Hard Rock two-sided alt ladders now banking daily via OddsAccum), which remains the cleaner test because those prices are two-sided and decision-time.

## The honest summary statistic: predicted vs realized vs the raw price

These are one-sided "N+ Yes" prices. There is no No side, so no de-vig is possible and nothing here is a two-sided ladder test. The right summary is predicted exceedance vs realized exceedance against the raw price (the BNK-10 framing). Across all 764,020 real-book milestone quotes in the analysis panel:

| Stat | Mean predicted | Realized | Mean price-implied | Implied minus realized |
|---|---|---|---|---|
| Points | 0.292 | 0.294 | 0.339 | +4.5pp |
| Rebounds | 0.348 | 0.336 | 0.387 | +5.1pp |
| Threes | 0.303 | 0.287 | 0.341 | +5.4pp |
| Assists | 0.300 | 0.286 | 0.337 | +5.1pp |

Two facts follow. First, our distribution is calibrated to about 1pp overall against realized exceedance; the raw milestone price embeds roughly 4.5 to 5.4pp more probability than the events realize. That gap is the total hurdle a Yes bettor faces: book margin on a one-sided price, plus whatever information the closing snapshot carries that a pre-game distribution does not. Second, the hurdle is largest exactly where the bets would be. By distance from the main line (pooled real books): at +1 rung the implied exceeds realized by 6 to 8pp, at +2 by 5 to 6pp, at +3 and beyond by 2 to 4pp, while our own overprediction at those distances is small (+1: -0.1 to +2.3pp; +2: -2.9 to +2.0pp; +3+: +0.3 to +2.7pp). Our tails on this panel are much closer to honest than in LAD-04's forward frame. The losses do not come from the average row; they come from the gated slice. In the +1/+2 region where our predicted exceedance exceeds 0.50, realized exceedance runs 6 to 16pp below prediction (points +16.4pp gap, n=5,251; rebounds +8.1pp, n=12,753; assists +9.1pp, n=10,034; threes +5.7pp, n=15,478). The edge gate selects precisely that region. This is the same winner's-curse mechanism as LAD-04, confirmed on an independent source with an independent failure accounting: on Novig it was rung overround loaded onto the over side; here it is a one-sided load of about 5pp plus a selection effect that concentrates our worst-calibrated rows.

Book notes: Caesars' catastrophic cells are composition, not corruption. Where DraftKings and Caesars quote the same player, game and threshold, realized hit rates are identical (verified directly on 7,700 to 11,100 matched rows per stat), but Caesars' band book sits deeper in the tail (mean distance 4.8 main-line units on points vs about 4.1 for other books) and its gated slice is the most adversely selected. bet365 is the least-bad real book in three of four stats; DraftKings, the deepest book, is significantly negative everywhere.

## Method

- **Prices.** Banked Action Network milestone partitions (BNK-11) at `Odds/actionnetwork_nba/{market}/{date}` in `concrete-crow-445205-m4-mlb-data`, all 49 milestone markets (points 10 thresholds, rebounds 16, assists 14, threes 9), books 15 (consensus), 30 (open), 68 DraftKings, 69 FanDuel, 75 BetMGM, 79 bet365, 123 Caesars. Window Jan 1, 2025 to Nov 16, 2026 (the verified real-book horizon from BNK-10). Boards are one closing-state snapshot per date with no timestamps; milestone rows are one-sided Yes prices and were treated as such throughout.
- **Distributions.** The production NBA distribution, replayed exactly as in the NBA-05 accelerated backtest: the Form A engine (NBA-05's `nba_engine_vs_market.py`, variant `ship_noabs`) over BettingPros consensus panels (at least 3 books), with each row's dispersion recovered by LAD-04's inversion of (mu, main line, p_over): negative binomial for rebounds, assists and threes; normal for points. Milestone exceedance is P(X >= T) from that recovered distribution. Outcomes are the same banked actuals the NBA-05 backtest graded against (player boxscore master joined through the EVM prop joiner).
- **Identity join.** AN player names resolved against the boxscore master per game date with matchup verification; ambiguous same-matchup repeats on adjacent dates (playoffs) resolved in priority order with the AN start_time UTC date decisive. 4.0% of quote rows failed resolution and were dropped.
- **Analysis panel.** 1,692,827 priced quote rows over 273 dates; after the points plausibility filter (below), 1,615,610 rows. ROI is flat-stake on American odds; gates require predicted minus implied >= 3pp or >= 5pp; intervals are date-cluster bootstrap (500 resamples over game dates). Best-of-books takes the highest American odds across the five real books per player, game and threshold; consensus (book 15) is reported as a reference column only, never as a bettable surface. Open (book 30) rows were used in the best-price construction for no cell; they are opening snapshots of the same books.
- **Points plausibility filter.** Plain-normal inversion is misspecified where production used the skew-mixture path: 20.2% of points rows recovered an implausible dispersion (sd/mu outside [0.15, 1.5]) and were excluded from the primary frame (77,217 rows). All negative-binomial stats recovered plausible dispersions on 100% of rows. Verdicts are unchanged on the unfiltered frame (the unfiltered points vicinity cell reads +6.1% instead of +3.1%; every band cell is within 1pp of its filtered value).

## Coverage

- **Dates.** 301 main-board game dates in the window. Core milestone thresholds are banked on 296 to 300 of them. Four single dates are missing from 20 or more milestone markets and are excluded from the panel by construction (absent partitions, never zero-filled): **2025-02-04, 2025-04-08, 2025-12-08, 2026-02-19**. The feared contiguous Feb 2026 gap from the shard b3 hang did not materialize in the partition listings: 2026-02-19 is the only missing date in that region for most non-points markets, and points milestones carry it. It is a one-date hole, not a block.
- **Extreme thresholds are sparse, not holed.** Assists 16+ is banked on 237 of 301 dates, threes 10+ on 222, threes 9+ on 272, assists 14+ on 288, rebounds 18+ on 291. The gaps are scattered single dates consistent with empty boards on light slates, not shard failure. Verdicts do not rest on these thresholds; the high-n thresholds drive every cell.
- **Panel losses, stated.** Of 2,532,820 in-window quote rows: 101,096 (4.0%) unresolved identity; 738,897 (29.2%) had no production distribution, which is structural: AN boards price many players who have no at-least-3-book BettingPros main-line consensus that date, plus the Oct 15 to Nov 16, 2026 tail beyond the BettingPros mirror (the 27 zero-panel dates are exactly that tail). The distribution frame itself: 126,252 consensus props in window, 117,281 joined to graded outcomes (losses: 7,222 void/DNP, 1,004 duplicate, 739 postgame quotes, 6 unresolved), 101,959 with a recovered dispersion.
- **Band population (cleaned frame, real books).** Quote rows priced +150 to +300: points 20,042; rebounds 32,140; assists 23,277; threes 27,930. DraftKings carries the deepest milestone book in the band; FanDuel and BetMGM band coverage is roughly a third of DraftKings'.

## Caveats

1. **Closing prices vs a pre-game distribution.** AN boards are closing-state snapshots; our distribution is a pre-game replay with no absence or injury information (the `noabs` variant, chosen to match NBA-05 and LAD-04). The closing price embeds late news our distribution never sees, so part of the measured 4.5 to 5.4pp hurdle is information timing rather than margin. This makes the test harsher than a decision-time test. It does not rescue the bet: LAD-04's decision-time frame on Novig found the same selection signature, the effect sizes here are large, and a bettor facing these prices live faces the same closing information disadvantage unless they bet milestones early, which this data cannot evaluate (no timestamps, no opener milestone series separated from the closing snapshot).
2. **Best-of-books is an upper bound.** It shops closing snapshots across five books as if all were simultaneously bettable at the quoted price, the same construction LAD-04 used for its best column. Real execution would do worse, not better.
3. **Replayed, not served, distributions.** The distributions are the production engine replayed over archived consensus panels (the NBA-05 substrate), not the served daily board; recovered dispersions run slightly tighter than LAD-04's served-archive recoveries (rebounds alpha median 0.106 vs 0.120). The calibration table above is the check that this does not drive the result: predicted vs realized is within about 1pp overall and within 3pp at every distance bucket.
4. **Points dispersion recovery.** As noted in Method, the points normal inversion fails on the skew-mixture subset; those rows are excluded, and the points verdict holds on both frames. A skew-aware recovery is the fix if points distributions are ever tested against prices again.
5. **No timestamps anywhere in the AN substrate.** Nothing in this test speaks to when during the day a milestone price was beatable. Any future milestone work needs a timestamped feed first; that is a banking decision, not an analysis gap this memo can close.

## Bottom line

The milestone arm is a NO, on decision-grade n, in all four stats, at all five books, in the focus band and the full range, under both gates. The mechanism is measured, not inferred: one-sided milestone prices carry an implied probability about 5pp above what the events realize, and gating on our exceedance selects the slice where our distribution is most overconfident. Combined with LAD-04, both alt-rung price surfaces available to us (Novig two-sided ladders, retail one-sided milestones) are now tested and closed. The remaining alt-rung surface is the two-sided retail ladder from FanDuel and Hard Rock that LAD-04 put on daily banking; its test waits for accrued n.

Artifacts: this memo; working files and full result tables in `~/workspace/milestone-arm-work/` (`panel_clean.parquet`, `results_clean.json`, `results.json`, `inventory.json`, stage scripts).
