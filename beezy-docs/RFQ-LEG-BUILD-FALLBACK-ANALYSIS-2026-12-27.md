# RFQ leg-build failures: which markets fail, and can odds we already hold price them

Dec 27, 2026. Read-only analysis. Population: OPS-226 (S2) decisions and retained
funnel rows, Dec 26 19:17Z to Dec 28 ~01:15Z (the last 48 hours, which is also S2's
whole life), with OPS-223 (control) as a cross-check. This supersedes the Dec 26
mapping-gap inventory where the two disagree: that inventory predates the keying
join's live effect, and its recovery figures were labelled upper bounds.

## Plain language first

S2 has made 305,139 decisions in 48 hours and about three in four of them (an
estimated 230,500) died because at least one leg of the basket could not be priced.
The legs that fail are not random. Ranked by share of the 653,566 unpriced legs in
the retained records:

1. **Ordinary player props (points, rebounds, assists, threes, and the rest): 65.7%
   of unpriced legs.** Kalshi asks for a whole ladder of strikes per player; the
   books post one main line per player, and the exchanges post extra rungs only
   thinly. At the second a given RFQ is decided, the exact line usually has fewer
   than two usable books, or no book at all.
2. **PROT prop legs: 23.4%.** These are refused on purpose by the keying join
   because nobody had defined what the variant changes. That definition now
   exists, from the venue's own rules (below): a PROT contract is the plain
   contract plus an injury-exit protection clause. It is priceable, but not by
   pretending it is identical to the plain contract.
3. **Markets the BestBook tape does not carry at all (first-half and first-quarter
   winners, race-to-10, precise totals): 2.6%.** No held live source prices them.
4. **Moneyline legs for games already tipped or finished, or with too few live
   books: 2.2%.** Mostly not worth recovering; the timing gate would refuse most
   of these baskets anyway.
5. **Exact-strike game markets (spreads 2.0%, team totals 1.6%, period totals
   1.4%, full-game totals 1.1%): about 6.1% combined.** This is the class Luc's
   midpoint ruling addresses. The raw material for his construction is often on
   the tape, but thinner than the headline suggests (measured below).

Can we fall back on odds we already hold? Mostly no, and the exceptions are
specific. The BettingPros library holds these markets only as next-day closing
snapshots, so it cannot price a live leg; it proved useful here to show which
lines ever existed. ParlayAPI holds no usable bank for these markets and is not
assigned to them. Kalshi's own prices sit on our tape already and are excluded
from the consensus on purpose, because a fair built from the venue's own price is
not an independent fair to quote back to that venue. The one real fallback is
inside the BestBook tape itself: adjacent lines the exchanges already post. For
totals and spreads those adjacent lines exist often enough to matter. For player
props they mostly do not exist in the form the construction needs.

Luc's midpoint rule was tested against the market's own integer lines wherever a
check exists. It holds up well: across 93 integer-line cases on the live tape
(Dec 26 pregame), the midpoint of the two bracketing half lines missed the actual
integer line's de-vigged price by 0.73 probability points on average (median
error +0.09 points); across BettingPros closing data the miss was 0.35 points
(NBA totals, 10 cases) and 0.39 points (NFL totals, 24 cases). The error is
bounded by half the gap between the brackets, and that gap is the market's own
estimate of the exact-hit probability: median 2.3 points on NBA totals and
spreads, up to 7.3 points on an NBA spread. That gap is exactly why Luc's
key-number exception exists, and the pack for Neon carries the numbers.

## Denominators and two measurement warnings

- Journal (authoritative for decisions): 305,139 S2 decisions in the window.
  `S2_LEG_BUILD_FAILED` 184,502 (60.5%); `S2_ABSTAIN_BOOK_COUNT` 90,809 (29.8%);
  everything else 29,828 (9.8%), including 15 QUOTE decisions.
- **The BOOK_COUNT reason is a mixed bucket, proven from the code**
  (`s2_runner.py`, `_build_leg_inputs_partial` caller): when leg build is
  incomplete, the reason recorded is BOOK_COUNT if any *built* leg is thin, and
  LEG_BUILD_FAILED only when every built leg has enough books. So the true
  missing-leg population is LEG_BUILD_FAILED plus the missing-leg slice of
  BOOK_COUNT. In the retained rows that slice is 9,772 of 19,272 BOOK_COUNT
  baskets (50.7%); the other 49.3% are baskets whose legs all priced but at too
  few books. Applied to the journal: an estimated 230,500 decisions (75.5%,
  about 115,300/day) carried at least one unpriced leg. Label: estimate.
- Leg-level detail comes from the retained funnel rows (89,727 rows in the
  window; retention is roughly proportional across reasons: 22.7% of
  LEG_BUILD_FAILED and 21.2% of BOOK_COUNT decisions are retained). The funnel's
  per-leg game key was validated as a decision-time price indicator: across
  28,347 retained baskets that fully built, exactly 0 legs show a null key, and
  no funnel-null leg appears priced in any journal record.
- The Dec 26 alias residue is closed: the 1,156 retained baskets that built
  every leg but failed at the build stage are all timestamped Dec 26
  19:18-23:40Z, before the alias fix; none are current.
- Control cross-check (OPS-223): 866,003 funnel RFQs in 48h, 206,409 (23.8%)
  with at least one unmapped leg; those never reach its journal. A 40,000-basket
  sample of its unmapped legs has the same shape as S2's (points 33.9%, threes
  14.3%, rebounds 14.2%, assists 13.2%, PROT families about 11%, spreads 1.9%).

## 1. Failure breakdown by market

Unpriced legs in retained missing-leg baskets (n = 653,566 legs in 50,744
baskets; a basket contributes several legs):

| Rank | Class | Unpriced legs | Share | What it is |
|---|---|---|---|---|
| 1 | Player props, plain series | 429,613 | 65.7% | PTS 207,066; REB 81,750; 3PT 67,985; AST 54,004; PRA 9,360; STL/BLK/2D/3D/STOCK and combos the rest |
| 2 | Player props, PROT series | 152,829 | 23.4% | PTS-PROT 78,274; REB-PROT 28,475; 3PT-PROT 20,197; AST-PROT 19,534; PRA-PROT and smaller families the rest |
| 3 | No tape class at all | 16,904 | 2.6% | RACE 12,911; 1H winners 2,650; 1Q winners 1,279; TOTALPRECISE 64 |
| 4 | Moneyline (GAME) | 14,400 | 2.2% | Post-tip/final removals and thin live books |
| 5 | Spreads | 13,350 | 2.0% | Exact integer strike not keyed at 2+ books |
| 6 | Team totals | 10,583 | 1.6% | Same exact-strike shape |
| 7 | Period totals and period spreads | 9,040 | 1.4% | 1HTOTAL 4,329; 1QTOTAL 3,078; 1HSPREAD 916; 1QSPREAD 717 |
| 8 | Full-game totals | 6,847 | 1.0% | Exact integer strike not keyed at 2+ books |

Basket-level view (which class alone kills the basket; retained missing-leg
baskets, n = 50,744): plain props alone 47.8%; PROT alone 15.4%; props + PROT
6.1%; moneyline alone 5.5%; spreads alone 3.2%; no-tape-class alone 3.1%; all
exact-strike classes alone about 5.9% combined; the rest are mixes.

Why plain prop legs fail, with the mechanism named: the join keys a prop leg
only when the exact book line (Kalshi strike minus 0.5) exists on the tape with
at least two valid two-sided books at decision time. The join build's own
snapshot replay measured the two failure modes: of 1,525 identity claims, 449
produced a working leg and 1,076 failed the book rules (fewer than two valid
books, removed rows, pair-sum out of range); and the bulk of its 1,709 unmatched
attempts were ladder strikes with no tape rows at all. A pregame tape slice
(Dec 26, 20:17-20:27Z, all 8 games) shows why: for player points, a star's main
line is deep (Brandon Miller 22.5 at 15 books) but the other ladder rungs are
exchange-only and thin (19.5 at 4 books, 24.5 at 3, 29.5 at 4), and most players
have one line with any depth at all. Ambiguous name codes (the Thompson-twin
case) measured zero occurrences on the join snapshot; they are not the problem.

## 2. Fallback coverage tests, per class and source

Sample sizes: BettingPros tests use the Dec 26 closing files against sampled
failed tickers from Dec 26 games (totals 100, spreads 60, points 47, rebounds 48,
assists 47, threes 49). Tape tests use the Dec 26 20:17-20:27Z pregame segment
(all 8 games; latest row per book and side) against all 229 demanded failed
total strikes and all 257 demanded failed spread strikes for Dec 26. Staleness
is stated per source.

### BestBook tape, adjacent lines (the only live fallback with raw material)

Demanded failed strikes, Dec 26, measured in the pregame window. Caveat: this
window is one 10-minute slice; strikes marked "direct at 2+ books" had the line
in this window but failed at other decision times, so the window overstates
availability at any given second. It is used to show what exists, not what any
single decision saw.

| | Direct line, 2+ books (state differs by time) | Direct line, exactly 1 book | No direct line, both brackets at 1+ book | One bracket only | Nothing on tape |
|---|---|---|---|---|---|
| Totals (229 strikes) | 78 (34%) | 74 (32%) | 7 (3%) | 11 (5%) | 59 (26%) |
| Spreads (257 strikes) | 80 (31%) | 47 (18%) | 11 (4%) | 22 (9%) | 97 (38%) |

No demanded strike in this window had both brackets at 2+ books with the direct
line absent; brackets at 1+ book each are the realistic raw material, and they
come mostly from the exchanges. For props the adjacent lines the construction
needs (one point either side of the missing line) generally do not exist: rungs
sit about 5 points apart (Miller: 19.5 / 22.5 / 24.5 / 29.5), so a midpoint
between rungs is a distributional interpolation, not Luc's bracket construction.

### BettingPros library (historical only; files land the next day)

At decision time this source is one to two days stale for the current slate, so
it prices nothing live. As an existence test on Dec 26 closings it shows the
lines mostly never existed at the books BP tracks either: totals, 3 of 100
sampled failed strikes had the needed line at 2+ books and 1 more had both
brackets; spreads, 3 of 60 at 2+ books and 2 at 1 book; props, the needed line at
2+ books for 5 of 47 points, 3 of 48 rebounds, 10 of 47 assists, 11 of 49
threes, with the player present but the line absent in about half the remaining
cases and the player absent from BP entirely in about 40% (a figure inflated by
name-code mismatches on suffixed and position-tagged names; treat it as an upper
bound on absence). BP does carry the no-tape-class markets historically
(race-to-10: 48 rows across all 8 Dec 26 games; first-half and first-quarter
winner series: 312 and 272 rows), which proves those markets exist at books,
just not on our live tape.

### ParlayAPI

No held bank covers these markets. Its standing assignments are first-basket
micro-markets and a short list of gap stat families; its copies of BestBook
primary markets are on record as filler, not a price layer (FEED-SOURCES, Dec 7).
It is not a fallback for RFQ legs without a new assignment and new banking.

### Kalshi's own data

Two forms, neither usable as the fair. Kalshi's own book rows are already on the
BestBook tape and are excluded from the consensus by design: pricing a leg from
the venue's own price and quoting it back to the same venue is circular, and the
program's doctrine is leave-Kalshi-out. The banked Kalshi recorder tape holds
the RFQ stream itself, not order books for these markets. There is no
independent Kalshi-side price to fall back on.

### Panel store

The panel-fair store is built from the same BestBook tape. It holds no price the
tape does not hold, so it adds nothing for a leg the tape cannot key.

## 3. The exact-strike class and Luc's midpoint rule

**Venue settlement fact (from Kalshi's own market records, read Dec 27).**
`KXNBATOTAL-26DEC26DETCHI-223` carries floor_strike 222.5, subtitle "Over 222.5
points", and rules_primary: "If over 222.5 total points are scored in the
Detroit vs Chicago Pro Basketball game originally scheduled for Dec 26, 2026,
then the market resolves to Yes." `KXNBASPREAD-26DEC26CHAATL-ATL6` carries
floor_strike 5.5 and resolves Yes if Atlanta wins by more than 5.5 points. So
the integer strike N is exactly the book line N - 0.5 contract: a total or
margin landing exactly on N is a Yes win, and the binary contract has no push.
The fair the leg needs is P(over N - 0.5), identically the direct line when it
exists.

**Luc's rule (Dec 27, 19:14-19:15 CT, verbatim in the Neon pack):** take the
midpoint of the two bracketing half lines as the fair for the integer strike,
except at football key numbers (3, 4, 7, 10 named), where a way to price it
exists too. In the arithmetic of the venue fact: when the direct line N - 0.5
is missing but N - 1.5 and N + 0.5 are priced, the midpoint of those two
brackets misses P(over N - 0.5) by (P(exactly N - 1) - P(exactly N)) / 2. On a
smooth part of the distribution the two point masses are near equal and the
midpoint is nearly exact; where the mass at N spikes (a key number), the
midpoint is off by about half the spike's excess. The gap between the brackets
is the market's own estimate of P(exactly N - 1) + P(exactly N), which is what
bounds the error and what any correction has to split.

**Validation, wherever a book posts the integer line itself:**

| Data | Cases | Midpoint error vs the integer line's own de-vigged price |
|---|---|---|
| Live tape ladders, NBA totals + spreads, Dec 26 pregame segment | 93 | mean +0.03 pts, median +0.09 pts, mean absolute 0.73 pts, 90th percentile 1.76 pts |
| BettingPros closings, NBA totals (Dec 19, 22, 26) | 10 | mean absolute 0.35 pts |
| BettingPros closings, NFL totals (Dec 6, 13, 20) | 24 | mean absolute 0.39 pts |

**Gap sizes (the market's exact-hit mass estimate):** NBA totals and spreads on
the tape: median gap 2.3 probability points, 90th percentile 5.0, max 7.3 (a
POR@WAS spread). NFL totals at close: median 2.4 points, largest at totals 37
(3.5 points) and 43 (3.3 points). One in-game NFL spread ladder (TEN@LV,
Dec 27) showed its largest gap at the 3 line (10.6 points) but that ladder is
non-simultaneous and noisy; it is cited in the pack as suggestive, not as
measurement. The honest summary: in the NBA markets S2 actually trades, gaps
are small and the midpoint's worst-case bias (half the local mass asymmetry) is
usually under a point; the key-number problem is real but it is primarily a
football-spread problem, and S2 trades no football today.

**The PROT definition (from the venue, read Dec 27).** The PROT market
`KXNBAPTSPROT-26DEC26DETCHI-DETKHUERTERSF-15` has rules_primary word-for-word
identical to its plain twin. Its rules_secondary differs, and that is the whole
variant: "This Contract is designated as protected. If the individual player
enters the game during the first half of the game but does not enter the game
after the conclusion of the first half, including any overtime period, this
Contract resolves to the fair price prior to the opening tip of the game
unless the player records the required number of points, in which case this
Contract settles based on actual statistics." So the join's refusal was correct
on the merits: PROT is not the plain contract. It is the plain contract plus a
contingency that pays the pre-tip fair price instead of No when a player plays
the first half, never returns, and has not hit the threshold. Pricing it needs
that contingency valued, which is a modeling question, now a well-posed one.

## 4. Verdicts per class

**(i) Priceable today from held data, no new modeling:**
- Nothing new at scale. The legs that price today already price. The one
  data-side gap with a mechanical fix is timing/state freshness (a third of
  demanded strikes show 2+ books in a pregame window yet failed at their
  decision seconds), which belongs to the witness-lag problem, not to a
  fallback source.

**(ii) Priceable only with a modeling step (Neon questions, pack filed):**
- Exact-strike totals, spreads, team totals, period totals, via Luc's midpoint
  construction where both brackets exist on the tape, with the key-number
  correction and threshold as the open questions. Raw material measured above:
  brackets at 1+ book each for 3-4% of demanded strikes in the pregame window,
  plus a much larger population (32% of totals, 18% of spreads) where the
  direct line exists at exactly 1 book and the construction would have to
  stand in for the second book, which is a book-count-standard question for
  Neon, not a data fact.
- PROT props, via the plain twin's fair plus a valued protection contingency
  (the contingency's payout is the pre-tip fair price itself; the pack shows
  the algebra). The venue definition is now on record, so this is a pricing
  question, not a research block.
- Plain props at off-main strikes, only via a player-distribution model that
  turns the main line (and the sparse exchange rungs) into prices at other
  strikes. This is the largest class and the largest modeling step; the pack
  asks whether it is worth building at all, given the executable-line standard.

**(iii) Genuinely unpriceable from held data:**
- First-half and first-quarter winners, race-to-10, precise totals: no live
  carrier we hold posts them (the tape carries no such rows; BettingPros has
  them only as next-day history). Dead until a feed carries them live.
- Ladder strikes far from any posted line (26% of demanded total strikes and
  38% of demanded spread strikes had nothing on the tape in the pregame
  window, and the far tail of the prop ladder is the same shape): no book
  posts anything near them. No construction honestly reaches them.
- Moneyline legs for tipped or finished games: correctly dead; the timing
  gate would refuse the baskets regardless.

## 5. Sizing: what recovery would be worth

Journal scale: about 115,300 decisions/day carry at least one unpriced leg
(estimate, method above). Applying the retained basket signatures (estimates;
a basket that clears leg build still faces book-count, band, timing, and cap
gates, so these are leg-build clearances, not quotes):

| Recovery | Baskets/day clearing leg build (estimate) | Basis |
|---|---|---|
| PROT priced (contingency model) | about 17,700 | PROT is the sole missing class in 15.4% of missing-leg baskets; a further 6.1% (about 7,000/day) also need plain props solved |
| Exact-strike midpoint (all strike classes) | up to about 6,800 ceiling; about 2,000 at measured bracket availability | Strike classes are the sole missing class in about 5.9% of missing-leg baskets; the pregame window shows both-brackets or 1-book-direct raw material for roughly a third of demanded strikes |
| Plain props via distribution model | up to about 55,100 ceiling | Plain props are the sole missing class in 47.8% of missing-leg baskets; no measured availability discount exists because the model itself is the open question |
| No-tape-class markets | 0 from held data | Would need a new live feed; about 3,600/day baskets are blocked solely by these legs |

## Caveats

- The pregame tape window is one 10-minute slice of one slate; bracket and
  ladder figures are that window's, stated wherever used. A full-day ladder
  census would tighten them and is the natural follow-up measurement if Neon
  takes up the midpoint question.
- BettingPros figures are closing snapshots, used as existence and validation
  evidence only, never as live prices.
- A replay of sampled failed tickers against a freshly warmed tape reader was
  attempted and discarded: the live segment's current state is the Rust
  witness's catch-up position, hours behind the runners' accumulated state, so
  its per-ticker verdicts do not describe decision time. The funnel and journal
  records used instead are the runners' own.
- Scratch and intermediate files: ~/workspace/beezy/rfq-fallback-scratch/
  (segment ladder extraction, integer-line cases, analysis scripts).
