# Novig as the venue for our prop betting: the assembled analysis

Date: 2026-11-12. Scope: banked data only. No new paid data, no live betting. Every figure cites the artifact it came from; computed artifacts for this analysis are banked at `~/workspace/beezy/novig-analysis-work/`.

## Answer first

**Yes: on our own data, Novig is a good venue for our prop betting, and it is the best venue we have measured. The constraint is not the venue. It is that we have never actually filled an order on it, and our NFL signal rarely finds anything there worth taking.**

The case, in order of strength:

1. **NHL shots on goal is the proven fit.** Novig posts a two-sided quote on 80.0% of main-line SOG prop-days in the banked 2025-26 archive, and in the one positive strategy study we own, Novig was the single largest best-price source: 527 of 1,653 gated bets (31.9%), ahead of FanDuel at 316. That study's blended gate returned +5.1% ROI. No other book comes close on either measure. (Sources: `~/workspace/beezy/sog-work/bp/`, `~/workspace/beezy/sog-replication-2026-11-11.md`, re-counted from `~/workspace/beezy/sog-work/firstpass_matched.csv`.)
2. **NFL, the executor's sport, works in the 2026 regime.** On contested props (at least 3 books quoting two-sided), Novig covers 84% of receptions and 90% of passing-touchdown props, and roughly half of the yardage props. Where it is present in 2026, it is best-or-tied on 45% of receptions sides and 74 to 83% of yardage sides. Its listed two-sided overround in 2026 is 1.5 to 2.2%, about a third of the retail books' 5.7 to 6.0% (DraftKings) and 6.1 to 7.0% (FanDuel). Pregame fees are $0. (Source: BettingPros NFL archive in GCS, computed in `~/workspace/beezy/novig-analysis-work/bp_metrics_nfl.csv`.)
3. **NBA is partial.** Points, rebounds and threes are covered at 47 to 67% of prop-days (63 to 80% on contested props). Assists are absent entirely in the banked panel, and points/rebounds/assists combos sit at 0.9%. (Source: `~/workspace/beezy/novig-analysis-work/bp_metrics_nba.csv`.)
4. **Executability is unproven, and that is the honest headline risk.** Every fill in our records (19 of them) is a locally simulated shadow fill. The real paper executor has run twice (Nov 11 and Nov 12) and placed zero orders, because its EV gate found nothing to take: across 2,447 graded NFL candidates, Novig's ask sat 3pp or more below consensus fair only 0.8% of the time. We have no genuine evidence about depth at the ask, partial fills, or whether a displayed price survives to execution. The scheduled paper runs that just turned on are the instrument that closes exactly this gap. (Source: `gs://concrete-crow-445205-m4-mlb-data/Novig/shadow_ledger/`, aggregated in `~/workspace/beezy/novig-analysis-work/ledger_and_study_aggregates.json`; `~/workspace/beezy/novig-paper-executor-2026-11-11.md`.)

**Recommendation embedded in the data:** keep Novig as the primary execution venue for the prop program. Route NHL SOG and saves measurement there first (coverage and price quality are both proven), keep the NFL executor running on its shipped gate (the venue is ready; the signal is the scarce part), and treat NBA as opportunistic until assists/combo coverage is confirmed against Novig's live catalog rather than BettingPros' panel.

## 1. Coverage

Method: a prop-day counts as covered when Novig lists both sides (over and under) at the main line. The denominator is prop-days where at least one book or exchange in the panel quotes two-sided. "Contested" restricts the denominator to prop-days with at least 3 two-sided books, which removes the long tail of players only one DFS-style book lists. BettingPros panel composition varies by stat, so cross-stat comparisons carry that caveat. All figures from the banked BettingPros archives (`gs://concrete-crow-445205-m4-mlb-data/Odds/bettingpros_{nfl,nba,nhl}/`), computed in `~/workspace/beezy/novig-analysis-work/bp_metrics_*.csv` unless noted.

### NFL (the executor's universe)

2026 season to Oct 13, main lines:

| Stat | Prop-days | Novig coverage (all) | Novig coverage (contested) | Also on Novig when DraftKings lists it |
|---|---|---|---|---|
| Receptions | 1,475 | 66.0% | 84.3% | 89.3% |
| Passing TDs | 187 | 85.6% | 90.5% | 92.2% |
| Receiving yards | 4,425 | 22.1% | 47.5% | 40.5% |
| Rushing yards | 1,922 | 24.5% | 49.4% | 52.1% |
| Passing yards | 1,026 | 15.5% | 37.9% | 27.7% |

The pattern is consistent: Novig covers the props the market contests and skips much of the long tail. Yardage coverage is the weak spot, roughly half of contested props. Secondary stats split sharply: in the 2025 panel Novig covered interceptions at 70.0% and passing TDs at 86.1%, but in the 2026 panel it shows 0% for rushing attempts, passing attempts, passing completions and interceptions, where DraftKings still lists 27 to 56%. Whether that is Novig dropping those markets or BettingPros' 2026 panel changing is not decidable from the archive; Novig's live catalog is the deciding read (gap list, item 9). Anytime touchdown scorer, a multi-outcome market, shows Novig present on 100% of 2026 event-days in the panel (16 of 16) versus 0% in 2025.

The 2025 NFL panel tells a different, worse story (coverage similar, but see Section 2 for the price regime change), so 2026 is the operative read for a venue decision today.

**Observed live nights.** The Nov 11 executor run loaded 3,856 priced legs from Novig's production book and 3,840 from the paper host for the same slate, 99.6% catalog parity between the two hosts (`~/workspace/beezy/novig-paper-executor-2026-11-11.md`). The shadow ledger holds 4,911 graded decisions over 7 days (Oct 12; Nov 5, 7, 8, 9, 11, 12), by stat: receptions 2,225, receiving yards 1,680, rushing yards 722, passing TDs 166, passing yards 118 (`Novig/shadow_ledger/`, aggregates in `~/workspace/beezy/novig-analysis-work/ledger_and_study_aggregates.json`).

**Outcomes per market.** Each Novig line is a binary market: 2 outcomes (over/under, or yes/no). On main-line markets Novig is two-sided 99.9% of the time where it lists at all (NHL SOG: 18,403 of 18,417 listed markets; `~/workspace/beezy/sog-work/bp/`). BettingPros carries one line per player, but Novig's live book carries ladders: the Nov 11 alt-ladder audit counted 1,732 Novig NBA ladders with 6,343 rungs (about 3.7 lines per player-market, each rung two-sided), and in the EVSweep raw files for 2026-10-22, Novig posted multi-rung two-sided ladders on 90 of 90 receiving-yards/receptions player instances and 42 of 42 rushing-yards instances (`~/workspace/beezy/alt-ladder-audit-2026-11-11.md`).

### NHL

Shots on goal, 2025-26 archive (198 daily files, 2025-10-01 to 2026-04-16, `~/workspace/beezy/sog-work/bp/`): 23,019 prop-days with at least one two-sided book; Novig two-sided on 18,403, **80.0% coverage**, in the same band as the top retail books (Hard Rock 84.1%, Caesars 83.0%, BetMGM 82.0%, DraftKings 81.7%) and well ahead of FanDuel (63.1%) and ProphetX (10.6%). One conflicting live observation: our own odds board on Nov 11, 2026 carried 99 SOG rows and Novig was two-sided on only 38 of them (38%), against ESPN BET 91 and Hard Rock 90 (`~/workspace/beezy/sog-replication-2026-11-11.md`). The archive says 80% over a season; the one live board says 38% that night. Timing of the board capture is the likely explanation, but the discrepancy is unresolved in our records and is on the gap list.

Other NHL stats, 2025-26 (`bp_metrics_nhl.csv`): assists coverage 86.8% (20,443 prop-days), points 72.3%, **saves 63.1% overall and 78.9% on contested props** (saves is our one live NHL trained signal), goals 34.5%, blocked shots 0.0% (Novig never appears; DraftKings covers 88.9%).

### NBA

2025-26 (`bp_metrics_nba.csv`): points coverage 46.7% (63.3% contested), rebounds 59.3% (70.1%), threes 67.1% (79.6%), **assists 0.0%** across 24,967 prop-days, points/rebounds/assists combos 0.9% (321 prop-days). Where Novig does list, it overlaps the majors strongly: of DraftKings-listed props, Novig also lists 70.5% of points, 80.2% of rebounds and 87.7% of threes.

## 2. Price quality

### The SOG finding, re-verified

The Nov 10-11 study's claim reproduces exactly from its artifact. Rebuilding the gate from `~/workspace/beezy/sog-work/firstpass_matched.csv` (blend fair vs best available price, bet the side with a 3 to 12pp gap) gives n = 1,653 gated bets, and the best-price source counts are Novig 527, FanDuel 316, theScore Bet 180, SugarHouse 125, DraftKings 110, BetRivers 109, Hard Rock 104, ProphetX 66: Novig is the largest source at 31.9% of gated bets, as reported in `~/workspace/beezy/sog-replication-2026-11-11.md`.

Extension to all 16,010 matched SOG props (not just the gated subset): Novig holds the best price on at least one side of 5,936 props, **37.1%** (best over on 21.3%, best under on 18.3%). On sharpness, the study's per-book log loss has Novig at 0.6826 against a panel range of 0.6815 (theScore) to 0.6834 (Fliff), and against the one true sharp reference in our banked data, Pinnacle's SOG close at 0.6823: Novig prices are effectively as sharp as Pinnacle's close on this market, with a mean fair bias of −0.08pp (it prices overs slightly cheap versus consensus). No Pinnacle prop panel is banked for NFL or NBA anywhere in our stack, so for those sports the de-vigged consensus is the sharp reference; that is a data limit, stated plainly.

### NFL: the 2026 regime is a different book from 2025

From the BettingPros archive (`bp_metrics_nfl.csv`), Novig's median two-sided overround and best-or-tied rate where present, main lines:

| Stat | 2025 hold | 2025 best/tied where present | 2026 hold | 2026 best/tied where present |
|---|---|---|---|---|
| Receptions | 8.2% | 9.3% | 1.5% | 45.2% |
| Receiving yards | 8.3% | 23.5% | 2.0% | 75.8% |
| Rushing yards | 8.3% | 25.6% | 2.0% | 73.6% |
| Passing yards | 8.7% | 36.5% | 2.1% | 82.5% |
| Passing TDs | 6.8% | 11.2% | 2.2% | 32.1% |

Retail comparison for 2026: FanDuel hold medians 6.1 to 7.0%, DraftKings 5.7 to 6.0% on the same stats. In 2025 Novig's listed prices looked retail (holds at or above the retail books, rarely best). In 2026 they look like an exchange: about a third of the retail overround, and best-or-tied on most yardage sides it lists. Whether the break is Novig's book changing or BettingPros' Novig feed changing cannot be separated from the archive alone; the live-book evidence below points the same direction as 2026.

A second, independent measurement from our own live snapshots agrees: the alt-ladder audit measured Novig's NBA ladder main-rung overround at ~2.0pp in Oct 15 to Nov 1, 2026 snapshots, rising to 8 to 9pp on alt rungs (`~/workspace/beezy/alt-ladder-audit-2026-11-11.md`).

### What our own trading system saw at decision time

Across the 2,447 shadow-ledger decisions where an EV grade was computed (NFL, Oct 12 to Nov 12), Novig's ask versus the de-vigged consensus fair for the side being evaluated: median gap +0.14pp in our favor, mean +0.23pp, ask below fair 55.5% of the time. The distribution is the story: 39.5% of candidates had the ask above fair, 36.1% were 0 to 1pp below, 23.6% were 1 to 3pp below, and only **0.8% were 3pp or more below** (0.1% at 6pp+). Novig's ask is usually at fair. The exploitable tail exists but is thin, which is exactly why the executor's 3% net-EV gate fired zero times in its two real runs. (`Novig/shadow_ledger/` aggregates.)

### Hold summary, with the caveat that matters

Novig's listed two-sided overround in the BettingPros archive is sport- and era-dependent: NFL 2026 ~1.5 to 2.2%; NHL and NBA 2025-26 ~5.4 to 6.8%, i.e. retail-like (SOG median 6.7%, saves 6.8%, NBA points 5.4%, rebounds 6.0%, threes 5.9%). An exchange's two-sided overround overstates the cost of taking one side, because the two sides are posted by different participants; the operative number for a taker is the ask against fair, measured above (median 0.14pp through fair at NFL decision times), plus the fee, which pregame is zero (Section 4). NHL and NBA snapshot best-or-tied rates where Novig is present: SOG 23.8% at BettingPros snapshot times, saves 25.3%, assists 44.9%, points 38.8%; NBA points 39.4%, rebounds 34.0%, threes 29.2% (`bp_metrics_*.csv`, `~/workspace/beezy/sog-work/bp/`).

## 3. Executability reality check

**Fill evidence: there is none, and we say so plainly.** The shadow ledger contains 19 orders and 19 fills across 7 days, and every one carries `raw_json: {"simulated": true}` with paper order ids generated locally. They are the shadow executor grading itself against Novig's book, not fills on Novig's paper venue. Sizes were 5 to 16 contracts ($1 payout each) at prices 0.36 to 0.53, all at fee 0.0. The genuine paper executor (subaccount ev-props-gcp, $1,000 paper) has placed **zero** orders in its two runs: Nov 11 considered 13 plans, all rejected REJ_EV_LOW; the Nov 12 ledger chunk shows 32 decisions, all REJ_EV_LOW. The shadow CLV gate's own verdict file stands at 7 graded bets with only 2 usable closes, against a promotion bar of n = 250 with a positive lower confidence bound (`Novig/shadow_ledger/_verdicts/latest.json`). Nothing in our records establishes that a displayed Novig price can be filled, at any size.

**Depth.** Decision rows do not record the quantity resting at the ask, so our banked data contains no depth distribution. The only depth-adjacent signals: 6 decisions rejected REJ_SIZE_TOO_SMALL and, on Oct 12 only, 2,464 of 2,501 decisions rejected REJ_BOOK_ILLIQUID (98.5% that day, 0 on every November day). The October illiquidity wall did not recur; whether it was a thin opening book or a gate configuration artifact is not decidable from the ledger.

**The book is wide even when its ask is sharp.** The yes-side spread (ask minus bid) recorded at decision time: median 0.26 on Oct 12 and **0.445 in November** (25th percentile 0.335; only 6.1% of November decisions saw a spread of 0.10 or less). Novig's NFL prop book is effectively one-sided for a taker: a competitive offer to buy (posted by participants on the complement side) and a bid far behind. Crossing is cheap when the ask is the stale side; posting into that spread is a different, untested business (Section 5).

**Staleness.** Our records do not contain a quote-lifetime time series for Novig, and the shadow's lag classifier never had lookback data (lag_class is None or UNKNOWN on all 4,911 decisions), so we cannot state a median "minutes unchanged" figure. What banked evidence exists points to live, re-pricing quotes rather than frozen ones: across 941 Novig (player, market, rung) combinations repeating in at least 3 snapshots, the median within-rung deviation standard deviation was 2.2pp with a median range of 4.7pp, i.e. Novig's deviations move between snapshots (`~/workspace/beezy/alt-ladder-audit-2026-11-11.md`). The same audit is the caution: the large apparent deviations in the settled archive are dominated by stale openers (83 to 94% of flagged off-main quotes are a book still sitting on its opening line), and Novig's ladders carry grid junk (rungs quoted at −99900, repeated plateau prices) that any consumer must filter. Decision-time book snapshots in the ledger were fresh (median book age 0.7 seconds), but that measures our fetch, not the quote's age.

## 4. Economics

**Verified fee terms** (Nov 11 research, as implemented and smoke-verified in `~/workspace/mlb-betting-nbc/ev/novig/client.py`, `exec.py`, `liability.py`):

- Pregame taker fee on our prop markets is **$0**. Novig's markets carry a fee object (`fee.charged`, `fee.coefficient`); for WHEN_LIVE markets the taker fee is charged only in play, and the executor runs pregame at fee multiplier 0.0. The clv gate's roadmap rule is written on exactly this basis: a slice may be routed to automated execution on a 0%-fee pre-game venue.
- In play, the taker fee formula is coefficient × P × (1−P) per contract (in cents), with the coefficient set per market. **Our banked records do not carry a single coefficient value for prop markets, so no in-play fee number is stated here.** It does not affect the pregame prop program.
- Maker side: no maker fee appears anywhere in Novig's API fee model as we integrated it, and the independent exchange-review essay we reviewed on Nov 11 reports its author's only quantified profit on zero-maker-fee Novig (`~/workspace/beezy/substack-ianbtc777-review-2026-11-11.md`). That supports, but does not by itself prove, a $0 maker fee; we state it as the working term our own integration assumes, not as a published schedule. We do not invent a maker fee schedule beyond this.
- Mechanical terms that matter for execution: order POSTs have **no idempotency** (reconcile by clientId before any resend), the location check passed from us-central1 (no 451 on the paper host), and production remains refused in code until separately enabled (`~/workspace/beezy/novig-paper-smoke-2026-11-11.md`, `~/workspace/beezy/novig-paper-executor-2026-11-11.md`).

**What the $0 fee is worth, on the SOG study's numbers.** The gated study made 1,653 unit bets at best prices for +5.1% ROI, +84.3 units total; 527 of those bets (31.9%) were priced at Novig (`~/workspace/beezy/sog-replication-2026-11-11.md`, `firstpass_matched.csv`).

- Versus Kalshi-style taker fees: at a 0.07 coefficient and a near-even-money price (P ≈ 0.5), the taker fee is 3.5% of stake. Charged on the 527 Novig-sourced unit bets, that is ≈ 18.4 units, about **22% of the strategy's entire profit**, handed back as commission. On Novig pregame it is $0.
- Versus ProphetX (2% of net winnings, the other exchange in our panel): the Novig-sourced bets' pro-rata profit is ≈ 26.9 units, so the fee would be ≈ 0.54 units. Small, but nonzero, and it scales with winnings rather than volume.
- Versus retail books there is no fee line to compare; the cost is inside the price. That comparison is already counted in Section 2: best-price shopping is where the retail margin is avoided, and Novig supplied the best price more often than any retail book. The fee point is separate and additive: on Novig, none of the captured price edge is taxed a second time.

Structural point, labeled as such rather than measured: an exchange does not limit winning accounts the way retail books do, which was Luc's stated reason for the Novig path. Our records contain no limiting events either way; nothing to measure yet.

## 5. The gap list: what only live paper fills will teach

1. **Fill rate at the quoted ask.** Does the displayed ask survive from snapshot to POST, and what is the realized slippage distribution? No genuine order has ever been sent; the 19 fills on file are local simulations.
2. **Depth at the ask.** Contracts available at the best level and through the ladder at our intended sizes. Decision rows never recorded resting quantity; shadow simulations assumed 5 to 16 contracts.
3. **Partial fills and rejection behavior.** Novig POSTs have no idempotency, so retry semantics are reconcile-by-clientId; how partial fills and rejects actually present is unobserved.
4. **Whether the tradeable tail exists at fillable moments.** The gate wants a 3pp+ gap; snapshots showed that in 0.8% of NFL candidates. Fills plus their closing-line value on real orders (the verdict gate needs n = 250 with usable closes; we have 2) decide whether that tail is money or mirage.
5. **Paper-vs-production book parity over time.** One night showed 3,840 vs 3,856 legs (99.6%). A series, not a point, is needed before paper fills are read as production evidence.
6. **The live-board coverage discrepancy.** NHL SOG: 80.0% two-sided over the 2025-26 archive versus 38% on our Nov 11, 2026 live board. Banking the paper runs' nightly catalog reads resolves which is typical.
7. **NBA assists and NHL blocked shots.** Both are 0% for Novig in the BettingPros panel. Only Novig's live catalog read says whether the venue lacks them or the panel does. The executor is NFL-only today, so nothing in the current pipeline even looks.
8. **Maker reality, if we ever post.** The book's median spread is 0.445 in November: posting inside it is where the money would be, and fill rates, queue position and adverse selection for posted prop orders are completely unmeasured. Our records verify posting mechanics were never exercised on Novig.
9. **In-play fee coefficients and settlement behavior.** The per-market fee coefficient (charged WHEN_LIVE) and Novig's actual settlement/void handling on props (DNP, postponements) exist in no banked record. Pregame-only operation makes both low priority, but they are unknowns, not zeros.
10. **Intraday gap timing.** The executor evaluates at fixed windows. When Novig's ask goes stale relative to consensus news during a day, and for how long, is exactly what the scheduled runs' decision stream will accumulate; today we have 7 days of it and no fills to show.

## Sources

- Shadow/executor ledger: `gs://concrete-crow-445205-m4-mlb-data/Novig/shadow_ledger/` (205 chunks + `_verdicts/latest.json`); aggregates banked at `~/workspace/beezy/novig-analysis-work/ledger_and_study_aggregates.json`.
- BettingPros archives: `gs://concrete-crow-445205-m4-mlb-data/Odds/bettingpros_nfl/`, `bettingpros_nba/`, `bettingpros_nhl/`; computed tables at `~/workspace/beezy/novig-analysis-work/bp_metrics_nfl.csv`, `bp_metrics_nba.csv`, `bp_metrics_nhl.csv` (script `bp_metrics.py` alongside).
- SOG study: `~/workspace/beezy/sog-replication-2026-11-11.md` and `~/workspace/beezy/sog-work/` (`firstpass_matched.csv`, `bp/` archive parquets).
- Alt-ladder audit: `~/workspace/beezy/alt-ladder-audit-2026-11-11.md`.
- Novig integration and runs: `~/workspace/beezy/novig-paper-smoke-2026-11-11.md`, `~/workspace/beezy/novig-paper-executor-2026-11-11.md`, code at `~/workspace/mlb-betting-nbc/ev/novig/`.
- External witness on maker fees: `~/workspace/beezy/substack-ianbtc777-review-2026-11-11.md`.
