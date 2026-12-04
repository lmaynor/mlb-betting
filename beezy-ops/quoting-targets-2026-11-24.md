# Concrete quoting targets — Kalshi and Novig (2026-11-24)

Read-only analysis: banked AUT-13 probe data plus one live read-only Novig book snapshot. Nothing was quoted, ordered, or touched; the NOV-03 study window (closes Nov 28) is untouched. Sources cited per figure; gaps labeled, not estimated.

## The answer in plain language

**The best spread-capture targets are not the biggest markets — they are the wide ones.** On Kalshi, the three NBA prop families (rebounds, threes, points) carry 3–4c median spreads with real size behind them, and quoting one cent inside the touch there nets roughly **+0.4 to +0.9 cents per contract at the median, and +4.7 to +6.1 cents in the wide-spread moments that occur 26–46% of the time**. Kalshi's game lines — moneyline, spread, total — are the deepest books on either venue and are **structurally unquotable from inside**: their spreads sit at 1c in essentially every sample, so improving the touch by 1c on both sides crosses your own quote and loses ~0.5–0.9c per contract after the maker fee, in 79–100% of samples. On Novig, the picture inverts by market type: its **game lines are genuine, tight, deep books** (2.5–4c median spreads, 71–100% two-sided, $35–$300 of cost at the touch, zero maker fee), worth a thin but positive ~+0.25 to +2.0c per contract quoting 1c inside; while its prop books — including the study's NHL shots-on-goal family — are mostly **absent or placeholder-wide** (only 41% of pregame SOG markets are two-sided at all; the median two-sided SOG spread is 59c).

**The study's sliver fills are not explained by thin books at our price.** Where a two-sided SOG book exists on Novig tonight, the touch carries a median of ~24,000 contracts (~$75 of cost) — two hundred times our ~121-contract study quotes. What the snapshot shows instead: most SOG markets have no opposing side at all, books are pulled entirely once games start, and where two-sided books exist they are bimodal — either reasonably tight (29% at ≤10c) or ~59–66c seeded placeholders. A fill required a taker to arrive and cross to our price inside a ~15-minute quote lifetime in sparse pregame flow. The binding constraints are **presence and flow, not resting size**.

### Ranked target list

Net capture = quoting 1c inside the touch on each side, per filled contract marked to the prevailing mid, minus the venue maker fee (method in §3). Kalshi figures from the probe bank (Nov 22–24); Novig figures from tonight's snapshot (pull 2026-11-25T03:27:33Z) with Novig's zero maker fee.

| # | Target | Net capture / contract | Size at touch (median) | Presence |
|---|---|---|---|---|
| 1 | **Kalshi KXNBAREB** (NBA rebounds) | **+0.89c** median per sample (+0.60c at family medians); **+5.74c** in spread ≥5c moments (46% of samples); 48% of all samples net ≥1c | ask $15.84 / bid $5.70 | 59% two-sided |
| 2 | **Kalshi KXNBA3PT** (NBA threes) | **+0.41c** median; **+6.12c** in spread ≥5c moments (41%); 42% of samples net ≥1c | ask $39.00 / bid $7.02 | 52% two-sided |
| 3 | **Kalshi KXNBAPTS** (NBA points) — wide moments only | −0.29c median unconditional; **+4.74c** conditional on spread ≥5c (26% of samples) | ask $62.15 / bid $15.00 (deepest prop touch) | 77% two-sided (best coverage) |
| 4 | **Novig NBA MONEY** | **+2.0c** gross at the 6.0c median spread, zero maker fee (+ Maker Credit ~0.37c on live fills) | bid ~$187 / ask ~$252 of cost | 100% two-sided (n=26) |
| 5 | **Novig NBA SPREAD / TOTAL; NHL SPREAD / TOTAL / MONEY** | **+0.25 to +1.0c** at 2.5–4.0c median spreads, zero maker fee | $35–$300 of cost at the touch; depth within 3c runs to hundreds of thousands of contracts | 71–100% two-sided |
| 6 | **Novig NHL SOG** (study family, selective) | Study-proven +4.93c closing markout at 3–5c under consensus; tonight: quotable only where the book is real (29% of two-sided books at ≤10c spread) | ~$75 bid / ~$83 ask of cost where two-sided | **41% two-sided pregame** — the constraint |
| — | Kalshi KXNBATOTAL / KXNBASPREAD, wide moments only | −0.53c / −0.58c median unconditional (**structurally negative**); +1.8c / +1.4c in the rare spread ≥5c samples (138 / 37 samples) | ask $388 / $201 — the largest prop-adjacent size on Kalshi | 58–59% two-sided |
| — | Kalshi KXNBAGAME (moneyline) | **−0.86c median; negative in 100% of samples** — do not quote inside | ask $27,943 — deepest book measured, and unusable for inside capture | 62% two-sided, spread 1c in ~every sample |

## 1. Kalshi — probe bank analysis

Source: `gs://concrete-crow-445205-m4-mlb-data/Kalshi/probe/` (dt=2026-11-22/23/24), 58,975 in-window samples, 4,202 unique contracts, downloaded and parsed Nov 24, 2026. All spread/capture stats are over two-sided samples (best bid and best ask both present). Sizes are best-level only — the probe recorded nothing deeper (gap carried from the diagnosis memo).

### 1.1 Family scoreboard

| Series | Samples | Contracts | Two-sided share | Median spread | Spread ≥3c | Spread ≥5c | Median ask $ | Median bid $ | Median net c | Mean net c | Samples net ≥1c | Samples net <0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| KXNBAREB | 14,676 | 1,046 | 59.2% | **4c** | 62.9% | 46.1% | 15.84 | 5.70 | **+0.89** | +4.69 | 47.8% | 35.8% |
| KXNBA3PT | 14,825 | 1,039 | 52.1% | **3c** | 55.0% | 41.1% | 39.00 | 7.02 | **+0.41** | +3.62 | 42.3% | 43.8% |
| KXNBAPTS | 13,700 | 993 | **76.9%** | 2c | 41.6% | 26.1% | 62.15 | 15.00 | −0.29 | +2.10 | 27.7% | 57.1% |
| KXNBATOTAL | 7,228 | 526 | 57.6% | 1c | 19.2% | 3.3% | 387.67 | 234.77 | −0.53 | −0.30 | 4.3% | 78.7% |
| KXNBASPREAD | 8,056 | 564 | 58.7% | 1c | 14.0% | 0.8% | 200.50 | 148.00 | −0.58 | −0.43 | 1.3% | 85.1% |
| KXNBAGAME | 490 | 34 | 62.0% | 1c | 0.0% | 0.0% | 27,943.01 | 7,161.66 | −0.86 | −0.81 | 0.0% | **100%** |

Median net is the typical moment; mean net is far higher in the prop families because the spread distribution has a fat right tail (p75 spread: REB 12c, 3PT 11c, PTS 5c). A quoter who conditions on width harvests the tail; a quoter who is always in eats the median.

### 1.2 Conditional on width — where the capture actually is

Median net capture per contract, quoting 1c inside, restricted to two-sided samples at or above the stated spread (share of two-sided samples in parentheses):

| Series | Spread ≥3c (43.0%) | Spread ≥5c (28.0%) | Spread ≥8c (19.8%) |
|---|---|---|---|
| KXNBAREB | +2.70c (n=5,464) | +5.74c (n=4,006) | +10.63c (n=2,744) |
| KXNBA3PT | +3.76c (n=4,249) | +6.12c (n=3,169) | +8.28c (n=2,450) |
| KXNBAPTS | +2.13c (n=4,380) | +4.74c (n=2,755) | +7.59c (n=1,938) |
| KXNBATOTAL | +0.44c (n=799) | +1.82c (n=138) | +3.67c (n=25) |
| KXNBASPREAD | +0.44c (n=664) | +1.38c (n=37) | +2.60c (n=2) |

In spread ≥5c samples, 100% of prop-family samples net ≥1c. Breadth is real: across the two full probe days, 985 REB, 913 3PT, and 799 PTS contracts showed at least one ≥5c moment. Touch size in those wide moments is smaller than the family medians (median ask $8–$20 in ≥5c samples) — width and size trade off, as expected: the wide moments are the less-contested contracts.

### 1.3 Price bands within families (median net, two-sided samples)

Rebounds is positive at the median in every mid-price band from 0.20 to 0.80 (+1.56c to +1.64c) and +0.79c below 0.20. Threes is positive in the 0.20–0.40 band (+0.61c) and near zero at mid. Points is negative at the median in every band (−0.13c to −0.44c) — its case rests entirely on conditioning on width (§1.2), not on price level. Game spread/total bands are negative at the median everywhere (−0.22c to −0.93c) despite the largest touch sizes on the board ($100–$1,900 ask in mid bands).

### 1.4 Time-in-window coverage

Two-sided presence **decays toward tip** on Kalshi, pooled: 73.5% of samples two-sided at T−4h to T−3h, 70.8% at T−3h to T−2h, 60.6% at T−2h to T−1h, 35.0% at T−60 to T−30m, and only **10.7% at T−30 to T−15m**. Points holds up best (88–91% two-sided until the last hour, 11% in the final bucket). Median per-contract two-sided fraction across the window: PTS 0.80, all other families 0.53–0.60. Practical read: on Kalshi the quotable book is an early-window book; presence in the final half hour is mostly one-sided remnants.

### 1.5 Where Kalshi capture is structurally negative

Quoting 1c inside both sides of a 1c spread produces a crossed quote (your bid above your ask) — the "capture" is negative before fees, and the maker fee (max 0.44c) deepens it. That is the standing condition of KXNBAGAME (spread = 1c in ~every two-sided sample; net negative in 100% of samples) and the median condition of KXNBASPREAD and KXNBATOTAL (85% and 79% of samples negative). For reference, merely *joining* the touch (0c improvement) on game lines nets +0.14c (GAME), +0.42c (SPREAD), +0.47c (TOTAL) at the median before any queue-position or adverse-selection cost — a different strategy (queueing for the spread at the existing touch), not inside capture, and not scored here.

## 2. Novig — live book snapshot (read-only)

Source: Novig public catalog API (`/v3/public/catalog/*`, no key, production read-only), pulled **2026-11-25T03:27:33Z** via the repo client (`~/workspace/mlb-betting-aut10/ev/novig/client.py`), books at depth 10. NHL: 474 books pulled, 474 OK. NBA: 2,237 pulled, 1,785 OK, **452 returned 404 MARKET_NOT_FOUND** (concentrated in combo-prop types — points/rebounds/assists combos — and the *_PROTECTED variants; labeled gap in §4). Novig contract convention: a winning contract pays $0.01, so dollar cost at a price = qty × price × $0.01; all $ figures below use that. Two-sided/spread math treats outcome A's ask as the complement of outcome B's best bid, the structure in the repo's `Book` class. Sample design: soonest-starting markets per type — NHL SOG n=160 (tonight's started games plus the Nov 25 pregame slate), game lines near-complete (NHL MONEY n=30 of 30; NBA SPREAD n=387, TOTAL n=464).

### 2.1 NHL (tonight's snapshot)

| Market type | n | Any bids | Two-sided | Median spread (two-sided) | Median bid at touch | Median ask at touch |
|---|---|---|---|---|---|---|
| SHOTS_ON_GOAL | 160 | 40.6% | 19.4% | **59.0c** | 24,193 contracts / $75.00 | 16,666 / $83.00 |
| — SOG, pregame only (starts in 0–24h) | 76 | 85.5% | **40.8%** | 59.0c (p25 9c; 45% ≤20c; 29% ≤10c) | 24,193 / $75.00 | 16,666 / $83.00 |
| — SOG, already started | 84 | 0.0% | 0.0% | — (books pulled at start) | — | — |
| MONEY | 30 | 100% | **100%** | 3.2c | 7,153 / $34.90 | 10,403 / $63.38 |
| SPREAD | 80 | 96.2% | 75.0% | 2.5c | 126,830 / $216.00 | 92,817 / $300.63 |
| TOTAL | 80 | 97.5% | 83.8% | 2.5c | 61,942 / $250.00 | 53,761 / $219.57 |
| POINTS (player) | 60 | 91.7% | 65.0% | 9.0c | 20,000 / $84.00 | 12,500 / $75.00 |
| ASSISTS (player) | 60 | 85.0% | 60.0% | 6.5c | 20,000 / $58.00 | 36,266 / $89.94 |
| SAVES | 4 | 25.0% | 0.0% | — | — | — |

### 2.2 NBA (tonight's snapshot)

| Market type | n | Any bids | Two-sided | Median spread | Median bid at touch | Median ask at touch |
|---|---|---|---|---|---|---|
| MONEY | 26 | 100% | **100%** | 6.0c | 50,392 / $186.88 | 35,599 / $252.38 |
| SPREAD | 387 | 90.4% | 74.2% | 3.5c | 50,000 / $95.00 | 39,600 / $121.70 |
| TOTAL | 464 | 84.1% | 70.7% | 4.0c | 21,950 / $39.74 | 37,592 / $112.39 |
| TEAM_TOTAL | 60 | 93.3% | 70.0% | 5.0c | 3,230 / $15.00 | 3,196 / $16.11 |
| ASSISTS | 25 | 80.0% | 56.0% | 5.5c | 10,000 / $32.01 | 11,250 / $74.00 |
| THREE_POINTERS_MADE | 45 | 46.7% | 13.3% | 3.5c | 100,000 / $237.50 | 100,000 / $445.00 |
| POINTS | 57 | 50.9% | **1.8%** | 19.4c (n=1) | 10,000 / $1.60 | 5,000 / $10.50 |
| REBOUNDS | 6 usable | 83.3% | 50.0% | 33.0c | 20,000 / $48.00 | 12,500 / $109.00 |
| *_PROTECTED variants | ~180 sampled | **0.0%** | 0.0% | — (no resting books at all) | — | — |

Caveat on the NBA prop rows: the soonest-starting sample overweights tonight's already-started games (median −2.4h to start for POINTS), whose books are pulled or one-sided, so prop presence is understated relative to a pure pregame sample; the NHL SOG pregame cut above is the cleaner read. Game-line rows skew to upcoming games and are representative.

### 2.3 The sliver question, answered from the snapshot

The study filled 12.95 of 3,758 intended contracts (0.34%), ~0.42 contracts per filled order, quoting ~121 contracts per order at 3–5c under consensus in books with spread ≥8c. Tonight's snapshot says the resting book is not the constraint:

- **Size at our level is ample where a book exists.** Two-sided pregame SOG books carry a median 24,193 contracts at the bid touch (~$75 cost) and 16,666 at the ask — roughly 200× our quote size, at a single level (depth within 3c of the touch equals the touch size; these are one-level books).
- **Presence is the first constraint.** 59% of pregame SOG markets have no opposing side at all and 14.5% have no bids whatsoever; our one-sided bid was frequently the only order in the market, so a fill required a taker to arrive, in fee-free but sparse pregame flow, inside a ~15-minute TTL (the study's quotes died on stale-reference cancels at a median 14.4 minutes).
- **Where two-sided books exist, they are bimodal.** 29% of two-sided pregame SOG books are ≤10c wide — real markets. The median is dragged to 59c by seeded placeholder quotes (~66c at p75–p90). In a 59c-wide book, a consensus-minus-4c bid improves the touch by ~25c and still waits for flow; in a ≤10c book, the same bid sits 3–5c back of a real touch and is behind it in the queue.
- **Versus Kalshi:** Kalshi's prop touches are smaller in dollars (median ask $16–$62) but presence is systematic — 52–77% two-sided across ~1,000 contracts per family, refreshed all window. Novig's game-line books are deeper than Kalshi's prop books by an order of magnitude in contracts (seeded depth within 3c of the touch runs to hundreds of thousands of contracts on NHL/NBA spread and total), at tighter spreads than Novig's own props.

Conclusion: the sliver pattern is a **flow and presence** phenomenon — intermittent books, short quote lifetimes, and retail-sized arriving taker flow — not a resting-size phenomenon. Any Novig successor design should attack quote lifetime and market selection (quote where two-sided books actually exist) before price.

## 3. Method — capture math and fees

**Capture convention.** For a two-sided market with spread S (cents) and mid M: post bid at best_bid + 1c and ask at best_ask − 1c. A fill on one side, marked to the prevailing mid, captures S/2 − 1c gross. Net = S/2 − 1 − maker fee at M. (A completed round trip — buy at our bid, sell at our ask — captures exactly twice the per-fill figure: S − 2c − 2 fees.) Marking to mid is a convention, not a settlement: it assumes the mid is fair, which is the same assumption the NOV-03 markout measurement rests on, and it excludes adverse selection after the fill, which the study measured separately (drift −0.19pp at 3–6c offsets on Novig; unmeasured on Kalshi).

**Kalshi maker fee.** Per the fee schedule documented in `~/workspace/beezy/maker-diagnosis-2026-11-24.md` §4.2 (Kalshi's official schedule, effective Jul 7, 2026): maker fee = roundup(0.0175 × C × P × (1−P)) dollars, charged when a resting order executes. Per-contract approximation used here: **fee_c = 1.75 × P × (1−P) cents**, max **0.44c at P = 0.50** (0.31c at P = 0.225, 0.40c at P = 0.36). The schedule's roundup applies to the whole order's fee, so the per-contract figure is exact for large orders and slightly conservative for small ones. As a net-% check: REB's +0.89c median net at its 0.36 median mid is +2.7% of price; 3PT's +0.41c at 0.225 is +1.6%; the game lines' −0.86c at 0.485 is −1.9%.

**Novig maker economics.** Makers pay no fee and may earn a Maker Credit of 25% of the taker fee on live fills (≈ +0.37c/contract at study prices, per the diagnosis memo §4.1); pregame fills earn no credit. Novig net capture above is therefore the gross figure (spread/2 − 1c at the median spread) with no fee subtraction: NHL TOTAL/SPREAD +0.25c, NHL MONEY +0.6c, NBA TOTAL +1.0c, NBA SPREAD +0.75c, NBA MONEY +2.0c.

**A note on medians vs the diagnosis memo.** The diagnosis memo's §2.2 family table reports smaller median ask sizes (e.g., GAME $3,512, REB $2) computed over all samples with any ask; §1.1 here computes over two-sided samples only, which selects for liquid moments and yields larger medians (GAME $27,943, REB $15.84). Both are correct under their stated populations; the two-sided population is the one a quoter can actually trade against.

## 4. Gaps — what could not be pulled

- **Novig NBA combo-prop and *_PROTECTED books:** 452 of 2,237 NBA book pulls returned 404 MARKET_NOT_FOUND despite the markets appearing in the catalog (combo props: POINTS_REBOUNDS 40, PRA 45, etc.; PROTECTED variants also show zero resting bids where books did load). Whether these markets trade on a different book structure or the public endpoint simply doesn't serve them is not determinable from read-only pulls tonight.
- **Novig NBA prop presence is understated** by the soonest-start sample (tonight's started games included); a pregame-only NBA prop cut would need a second pull timed to a fresh slate.
- **Kalshi depth beyond the best level and queue position** do not exist in the probe bank (best-level sizes only) — capture math assumes our 1c improvement takes the touch, which holds for price priority but says nothing about how much size trades at the improved price.
- **Novig snapshot is one moment** (2026-11-25T03:27:33Z, after tonight's NHL/NBA starts); it cannot show how Novig books build through a pregame window the way the probe's 15-minute cadence shows Kalshi's. The SOG pregame cut is tomorrow's slate at ~T−20h, earlier than the study's typical quoting window.
- **ProphetX:** not in scope for this memo per the tasking; it remains the zero-book-data lane from the diagnosis.
