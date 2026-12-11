# Projexions NBA discriminating tests — results

Run Nov 27, 2026, on Luc's approval. Tests designed in
`projexions-reverse-engineering-2026-11-27.md` section 4. Question: does Mani's
published NBA record (811 bets, 409-374-28, +26.72u, +3.4% ROI) reflect
projection edge that survives consensus pricing (H1), or is it mostly venue
shopping on soft exchange prices (H2)?

## Data and method

**His log.** The full pick table from https://projexions.io/plays/results/nba-props
(crawled copy dated 2026-11-27 02:42 UTC) was transcribed row by row into
`projexions-nba-log-2026-11-27.csv`: 811 picks over 28 slates, Oct 22 to
Nov 19, 2026, each with date, market (assists / threes made), player, side,
line, his taken odds, result, published units, venue, and the graded actual.
Transcription was validated three ways against the page itself before any
computation: (1) per-day bet counts, W-L-P, and units reproduce the page's
day-by-day table on all 28 days (max deviation 0.004u, from his per-row
rounding); (2) units recomputed from odds + result match the published units
column on all 811 rows; (3) results recomputed from actual vs line match the
published results on every row that carries an actual. The transcription is
exact. Conventions follow his tracker: flat 1u stakes, pushes and the one DNP
void refunded (783.0u risked), so ROI = units / non-push bets.

**Consensus source (Test 2).** The banked BettingPros NBA props library
(BNK-13), pulled from `gs://concrete-crow-445205-m4-mlb-data/Odds/bettingpros_nba/{assists,threes}/`
for the 28 slate dates (the res07-work local copy ends Oct 14, 2026 and does
not cover the window). For each pick: same player (name-normalized), same
date file, exact same line, same side; consensus price = median across
sportsbooks (`book_kind = 'book'` rows only; exchanges, DFS, and
BettingPros' own Consensus row excluded), one price per book (last update),
**computed as a median in decimal-odds space** — a median in American-odds
space is not a price (the middle pair −103/+100 "averages" to −1.5). The
computed median tracks BettingPros' own Consensus row closely (median abs
difference 0.0055 in decimal across 10,752 player-line-sides).

**The bank's prices are closing prices, labeled as such.** Book rows'
`updated` timestamps land a median of 42 seconds after the scheduled tip
(86% within ±2 minutes). So Test 2 regrades his intraday taken prices against
the closing consensus. That is the discriminating comparison the test design
called for, and the timing gap is itself one of the findings (see
confounders).

**Regrade rule.** His result stands (same line, so the outcome is identical);
only the price changes. Wins pay at the consensus price, losses −1u, pushes
0u. Picks whose exact line no book carried at close are excluded and counted,
never moved to a neighboring line. 16 of 811 picks (2.0%) were excluded this
way: 11 assists, 5 threes — mostly alt lines the books had moved off by close
(e.g. Curry under 4.5 threes on Oct 26, when the closing main was 3.5) plus a
few short-priced mains whose line moved (Barrett under 2.5 on Nov 11).

## Test 1 — his record at his prices, split by market and venue group

| Segment | n | Record | Win rate | Units | Risked | ROI |
|---|---|---|---|---|---|---|
| Pooled | 811 | 409-374-28 | 52.2% | +26.72 | 783 | **+3.41%** |
| Assists, all venues | 394 | 197-182-15 | 52.0% | +27.62 | 379 | **+7.29%** |
| Assists, exchanges | 137 | 68-60-9 | 53.1% | +18.53 | 128 | +14.48% |
| Assists, sportsbooks | 257 | 129-122-6 | 51.4% | +9.09 | 251 | +3.62% |
| Threes, all venues | 417 | 212-192-13 | 52.5% | −0.90 | 404 | **−0.22%** |
| Threes, exchanges | 133 | 66-62-5 | 51.6% | +2.19 | 128 | +1.71% |
| Threes, sportsbooks | 284 | 146-130-8 | 52.9% | −3.09 | 276 | −1.12% |

Exchanges = Polymarket, Novig, Prophet X (270 picks, 33.3% of the log).
Sportsbooks = DraftKings, FanDuel, BetMGM, BetRivers, Caesars, Fanatics,
BetOnline, Fliff.

Findings: the pooled +3.4% is entirely an assists result. Threes are flat to
negative **even at his own shopped prices** (−0.22% overall; −1.12% at
sportsbook venues). Assists earn at both venue groups, but the exchange slice
earns four times the sportsbook rate (+14.5% vs +3.6%). Per venue, the
standouts are Polymarket (+14.2%, n=119) and, on the book side, BetRivers
(+10.2%, n=98) and DraftKings (+8.5%, n=145) against BetMGM (−6.6%, n=153)
and FanDuel (−1.0%, n=105) — the venue split is not a clean
exchange-vs-book story at his prices; price quality varies by book too.

## Test 2 — the same picks regraded at closing consensus prices

Coverage: 795 of 811 picks regraded (98.0%): assists 383/394 (97.2%), threes
412/417 (98.8%). Median 8 books behind each consensus price. His ROI below is
recomputed on the matched subset only, so each pair is apples to apples.

| Segment | n regraded | His ROI (subset) | Consensus ROI | Shopping premium |
|---|---|---|---|---|
| Pooled | 795 | +2.83% | **−4.82%** | +7.66 pp |
| Assists | 383 | +6.66% | **−1.88%** | +8.54 pp |
| Assists, exchanges | 131 | +13.44% | +1.96% | +11.48 pp |
| Assists, sportsbooks | 252 | +3.30% | −3.78% | +7.08 pp |
| Threes | 412 | −0.69% | **−7.53%** | +6.84 pp |
| Threes, exchanges | 132 | +2.51% | −6.20% | +8.71 pp |
| Threes, sportsbooks | 280 | −2.19% | −8.16% | +5.97 pp |

Findings: regrading at closing consensus turns **both** markets negative.
Assists fall from +6.7% to −1.9%; threes, already negative at his prices,
fall to −7.5%. The shopping premium is large everywhere (6.0 to 11.5 pp)
and is **not** confined to exchange picks: his sportsbook-venue picks carry
a 6–7 pp premium too, because the premium measures his taken price against
the closing median, and he takes prices intraday at whichever venue is soft
at that moment (the two slates his log timestamp show a 17:00 UTC snapshot,
hours before tip). A cross-check against his own venue's closing price in
the bank (387 picks where it exists) shows his logged price strictly better
than his own venue's close 59.4% of the time, median implied-probability gap
about 1.0 pp in his favor — his prices are intraday prices, not closes, even
at the venue he names.

## Verdict per market

**Assists: H2, with a residual.** The published +7.3% does not survive
consensus pricing: at the closing median it is −1.9%, and the exchange slice
that drives the headline (+14.5% at his prices) compresses to +2.0%. The
residual worth naming: the exchange-venue assists subset stays slightly
positive even at consensus (+2.0%, n=131), and his assists win rate (52.0%)
at mostly pick'em-or-shorter prices is not nothing. But on the
discriminating question — edge that survives consensus pricing — assists
fail it. The record is mostly price basis: soft intraday and exchange
prices, harvested at scale.

**Threes: H2 outright, and weaker than that.** Threes do not make money even
at his own prices (−0.2%), and at consensus they lose 7.5%. There is no
threes edge to explain; the pooled site headline survives on assists alone.
This also undercuts the reverse-engineering memo's tentative suggestion of
threes as his stronger market for a controlled test of our own — on his own
log, assists are the only market with anything to test.

**Pooled:** H2. His projections may still rank players well (his "good to"
floors imply a real distribution underneath), but as a betting record the
+3.4% is a price-basis artifact relative to the closing market: same picks,
same outcomes, consensus prices, and the record is −4.8%.

## Confounders, stated plainly

1. **Closing vs intraday timing.** Test 2 compares his intraday taken
   prices to closing consensus. Beating the close is a real and monetizable
   thing (it is CLV), so "the record is price basis" is not the same as
   "the record is fake." What Test 2 rules out is the stronger claim that
   his projections beat the market's own final prices. What it cannot rule
   out is that he systematically buys early soft prices that later harden —
   which is a shopping/timing skill, not a projection edge, and it is
   exactly H2 as posed.
2. **Self-tracked log.** Prices are as he published them; there is no
   independent fill record. The own-venue cross-check cuts both ways: his
   prices match his venue's closing row exactly in some cases (e.g. Mobley
   over 0.5 threes at Novig −147, identical in the bank) and are better than
   his venue's close 59% of the time, which is consistent with honest
   intraday logging and equally consistent with best-print selection after
   the fact. The log cannot distinguish those, and neither can we.
3. **Coverage.** 98.0% regraded; the 16 exclusions are alt/moved lines and
   skew slightly toward his exchange picks (6 of 16). Including them at
   approximated lines was prohibited by design; their results at his prices
   were +4.98u of his +26.72u, so the excluded slice was profitable for him
   and the verdict is scoped to the covered 795. Even crediting all 16 at
   his prices, the consensus-graded pooled ROI stays negative.
4. **Sample size.** 383–412 graded picks per market. The ROI gaps (8.5 pp
   and 6.8 pp) are large relative to the per-bet variance of ~1u stakes,
   but a single 28-slate month is one regime; early-season NBA props are
   the softest market of the year, which cuts in his favor and still
   produces these numbers.
5. **Consensus construction.** Cross-book median of closing prices,
   sportsbooks only. Using BettingPros' own Consensus row instead moves
   nothing materially (the two agree to ~0.5 pp of implied probability at
   the median). Including exchange prices in the "consensus" would soften
   the premium somewhat by construction; the test as designed prices the
   record against the mainstream book market.

## Files

- `projexions-nba-log-2026-11-27.csv` — the transcribed 811-pick log (validated).
- `projexions-nba-regrade-2026-11-27.csv` — per-pick consensus price and regrade.
- `projexions-test2-regrade.py` — the regrade script.
- `projexions-test-data/{assists,threes}/` — the 56 banked BettingPros
  parquets used (BNK-13, via GCS).
