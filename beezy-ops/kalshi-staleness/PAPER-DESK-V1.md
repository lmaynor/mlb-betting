# Staleness Paper Desk v1 — screener episodes graded as trades, split by first mover

Built Nov 29–30, 2026 under the owner's direction: "If we're pulling great live data we should trade on it." The screener (KALSHI-STALENESS-SCREENER.md) banks episodes where Kalshi's takeable price lags the BestBook sportsbook panel. This desk turns that bank into a P&L-shaped read: every tradeable episode becomes a paper trade, held to settlement, and the results are split by who moved first. Paper only: no orders, no account calls, ever. Grader: `paper_desk.py` in this folder.

## Pre-registered read (fixed before the first grading run)

**Hypothesis under test (Downs'):** episodes LED by a sportsbook are the profitable population to take — FanDuel-led especially, book-led generally — because a book moving first means Kalshi is stale against real information. Episodes led by an exchange (Kalshi itself, Polymarket, Novig repricing first) are no better than a normal bet: the "staleness" is the panel lagging the exchange, not Kalshi lagging the market.

**Entry rule:** at episode flag time, take Kalshi's side at the banked takeable price (`kalshi_price_open_c`; the screener banks no confirm-time price, and depth is banked at flag). Size = min($10, depth at flag) of notional, whole contracts.

**Tradeable cut (tier 1):** devigged peak gap ≥ 4.5c AND duration ≥ 3.0s AND depth at flag ≥ $250. Tier 2 reports the same read at depth ≥ $500. Every other episode is counted in the remainder funnel below, never silently dropped.

**Settlement:** held to the game's final, from our own banks only (ESPN events bank, cross-checked against the paper-desk summary; the NBA data layer does not yet cover Nov 29). Win/loss at the taken price net of the exact Kalshi taker fee on entry, using the executor's fee code verbatim (`fees.fee_total`: ceil(0.07 · C · P · (1−P)) to the cent, imported from `live-sniper-signals/nba/executor/fees.py`). Settlement itself carries no fee. Secondary column: mark-to-episode-close at `kalshi_price_close_c`, net of entry and exit fees — a mark, not a settlement, included because a staleness edge, if one exists, lives in the seconds after the flag rather than in the final score.

**Splits:** P&L, count, win rate, and average devigged peak gap by leader_class (pinnacle / fanduel / other_book / exchange_led / none), by steam vs non-steam inside each class, and pooled.

**Scope:** NBA live surface only. Pregame surfaces are excluded: the Nov 29 devig finding was that ~99% of pregame raw gaps are vig (2 of 389 episodes survive the devigged cut), so a pregame desk would grade noise.

## The bank and the funnel (Nov 29 evening replay bank, origin: replay)

2,629 NBA-live episodes banked (games: MIN @ SAC and LAC @ GSW; finals from the ESPN events bank, identical in the paper-desk summary: MIN 116 @ SAC 98, combined 214; LAC 103 @ GSW 105, combined 208).

| Funnel step | Episodes |
|---|---|
| Banked NBA-live episodes | 2,629 |
| No depth banked (remainder) | −1,504 |
| — of which no Kalshi ticker resolved (every spread episode) | 1,279 |
| — of which no tape coverage at flag | 225 |
| Depth < $250 | −356 |
| Devigged peak gap < 4.5c | −645 |
| Duration < 3.0s | −0 |
| **Tradeable, tier 1 (≥ $250)** | **124** |
| of which tier 2 (≥ $500) | 119 |

All 124 tradeable episodes graded; **0 ungraded**. Two structural facts fall out of the funnel. First, the tradeable surface at any depth cut is currently totals plus a single moneyline: spread episodes never carry depth because the screener resolves no Kalshi ticker for BestBook spread lines, so 1,279 spread episodes (49% of the bank) are untradeable-by-construction until that mapping exists. Second, the 124 trades are 123 totals in ONE game (MIN @ SAC) plus 1 moneyline (LAC @ GSW), and they reduce to **19 distinct (game, line, side) positions** re-fired repeatedly — the pooled numbers below are one game's total, sampled 123 times, not 123 independent bets.

## Results — tier 1 (depth ≥ $250), held to settlement

Pooled: **124 trades, 12 wins (9.7%), P&L −$962.11 on $1,224.12 staked (ROI −78.6%), −$7.76 per trade.** Mark-to-episode-close: −$224.73. Mean entry price 26.1c; mean devigged peak gap 6.67c.

| Leader class | n | Wins | Win rate | P&L | $/trade | Mark-to-close | Avg devig peak |
|---|---|---|---|---|---|---|---|
| pinnacle | 0 | — | — | — | — | — | — |
| fanduel | 5 | 0 | 0.0% | −$52.13 | −$10.43 | −$6.98 | 6.80c |
| other_book | 46 | 2 | 4.3% | −$410.91 | −$8.93 | −$81.45 | 7.07c |
| exchange_led | 68 | 9 | 13.2% | −$478.56 | −$7.04 | −$128.86 | 6.48c |
| none | 5 | 1 | 20.0% | −$20.51 | −$4.10 | −$7.44 | 5.47c |
| **pooled** | **124** | **12** | **9.7%** | **−$962.11** | **−$7.76** | **−$224.73** | **6.67c** |

Steam split inside each class ($/trade, settlement):

| Leader class | Steam n | Steam $/trade | Non-steam n | Non-steam $/trade |
|---|---|---|---|---|
| fanduel | 1 | −$10.58 | 4 | −$10.39 |
| other_book | 21 | −$10.31 | 25 | −$7.77 |
| exchange_led | 24 | −$8.69 | 44 | −$6.14 |
| none | 0 | — | 5 | −$4.10 |

By market: totals 123 trades, −$951.72; moneyline 1 trade, −$10.39.

## Results — tier 2 (depth ≥ $500)

Pooled: **119 trades, 12 wins (10.1%), P&L −$910.46, −$7.65 per trade**, mark-to-close −$216.52. By class: fanduel 5 / −$52.13 (−$10.43); other_book 46 / −$410.91 (−$8.93); exchange_led 63 / −$426.91 (−$6.78); none 5 / −$20.51 (−$4.10); pinnacle 0. The deeper cut changes nothing qualitatively.

## The honest read

Everything lost. Every leader class, every steam cell, both depth tiers, and even the gentler mark-to-episode-close column are negative. On this bank, the pre-registered ordering does not hold: the book-led classes Downs' hypothesis favors lost MORE per trade than the exchange-led class it dismisses (fanduel −$10.43 and other_book −$8.93 vs exchange_led −$7.04), and steam lost more than non-steam inside every class where both cells are populated. That is the opposite direction from the hypothesis, on a sample far too concentrated to settle anything: one game, one market, 19 distinct positions, FanDuel-led n = 5.

What tonight does establish, mechanically: the desk systematically bought the cheap side of a live total (mean entry 26c) in a game whose scoring ran away from both tails of the line distribution — the big clusters were unders at 202.5–208.5 (the game finished at 214; all lost) and overs at 216.5 and above (mostly lost). A stale price on a live total is usually stale because the game just moved; holding that ticket to settlement grades the game flow, not the staleness. The mark-to-close column makes the same point more kindly: even exiting when the episode closed, the average trade lost, so the flag-time gap was not there to be captured at the banked prices on this night.

Verdict for the hypothesis: **unproven, first night against it.** The desk now measures this nightly (below), and the read that matters is the accumulated ledger across many games and slates, where the classes populate independently. Nothing in tonight's bank supports taking these episodes live in any class.

## Running machinery

- **Ledger:** `~/workspace/beezy/kalshi-staleness/paper_ledger.jsonl` — one row per graded episode (entry, size, fee, class, steam, gaps, finals, settlement P&L, mark-to-close P&L, finals source). Tonight's 124 replay-bank rows are in it, stamped origin `replay`.
- **Daily grader:** `paper_desk.py --daily`, cron `kalshi-staleness-paper-grader`, daily 07:40 America/Chicago. It grades each night's origin `live` episodes that pass the cut and are not yet in the ledger, settling from the ESPN events bank (paper-desk summary as fallback). Episodes whose finals are not yet banked stay ungraded with reason `final_not_found` and are retried automatically the next morning; they are never estimated.
- **Hand checks:** two ledger rows were re-derived by hand against the finals and the fee formula and match to the cent (under 204.5 @ 22c × 45: −$10.45; under 222.5 @ 71c × 14: +$3.85).

## Caveats that travel with this desk

1. **Correlation:** episodes re-fire on the same line; treat nightly counts as episodes, not independent bets. Any future promotion read must cluster by (game, line, side).
2. **Entry price is the flag-time price.** The screener banks no confirm-time (flag + persistence) price; if Kalshi's price moves inside the 2.5s persistence window, this desk's fills are optimistic or pessimistic by that move, unknowable from the bank.
3. **Spreads are absent by construction** (no depth without a resolved Kalshi ticker), not by evidence. If the screener gains spread tickers, this desk grades them with no code change.
4. **Held-to-settlement is the harshest read** for a staleness signal; the mark-to-close column is the secondary, kinder read, and both are reported so neither can be cherry-picked later.
