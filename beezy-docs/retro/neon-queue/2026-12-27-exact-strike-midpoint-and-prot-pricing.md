# Neon consult pack: exact-strike pricing (Luc's midpoint rule), the key-number correction, and the PROT prop variant

Date: Dec 27, 2026. Source analysis: ~/workspace/beezy/RFQ-LEG-BUILD-FALLBACK-ANALYSIS-2026-12-27.md
Decision this unblocks: whether S2 (OPS-226) and the control (OPS-223) may price
RFQ legs whose exact Kalshi strike has no two-book direct line, using (a) Luc's
midpoint construction on bracketing book lines, and (b) a contingency adjustment
for the PROT prop series. Nothing is built until this is ruled on and Luc says go.

## Luc's ruling, verbatim (Dec 27, 2026, 19:12-19:15 CT, three messages)

- "Can we not fallback on odds we have? Which markets are failing. Do data analysis"
- "We should take the midpoint of the 0.5 lines"
- "Unless it's a football number like 3/4/7/10"
- "But there's a way to price that too."

## Verified state (all measured Dec 27, 2026; denominators in the source analysis)

S2 (OPS-226) made 305,139 decisions in its first 48 hours; an estimated 230,500
(75.5%, about 115,300/day) carried at least one leg that could not be priced.
Unpriced legs by class (653,566 legs in retained records): plain player props
65.7%, PROT props 23.4%, markets the tape does not carry (1H/1Q winners,
race-to-10, precise totals) 2.6%, moneyline post-tip/thin 2.2%, spreads 2.0%,
team totals 1.6%, period totals/spreads 1.4%, full-game totals 1.0%.

## Fact 1: what the Kalshi integer strike is (venue terms, read from Kalshi's API Dec 27)

Market `KXNBATOTAL-26DEC26DETCHI-223`: floor_strike 222.5, subtitle "Over 222.5
points", rules_primary: "If over 222.5 total points are scored in the Detroit vs
Chicago Pro Basketball game originally scheduled for Dec 26, 2026, then the
market resolves to Yes."
Market `KXNBASPREAD-26DEC26CHAATL-ATL6`: floor_strike 5.5, subtitle "Atlanta
wins by over 5.5 points", resolves Yes if Atlanta wins by more than 5.5 points.
Market `KXNBAPTS-26DEC26DETCHI-DETKHUERTERSF-15`: floor_strike 14.5, "15+
points", resolves Yes on 15 or more.

So strike N is exactly the book line N - 0.5 contract. Landing exactly on N is a
Yes win; the binary contract has no push. The fair a leg needs is
P(over N - 0.5). The keying join already prices the leg when that line exists on
the BestBook tape with 2+ valid books; this pack is only about when it does not.

## Fact 2: the arithmetic of Luc's construction

When line N - 0.5 is missing but N - 1.5 and N + 0.5 are priced:
- P(over N - 1.5) = P(X >= N) + P(X = N - 1)
- P(over N + 0.5) = P(X >= N) - P(X = N)
- Midpoint = P(X >= N) + [P(X = N - 1) - P(X = N)] / 2
- Bracket gap = P(X = N - 1) + P(X = N), the market's own estimate of the two
  point masses.
The midpoint is exact when the two adjacent point masses are equal. It errs by
half their difference, so the gap bounds the possible error, and at a key number
(where P(X = N) spikes) the midpoint understates P(X >= N) by roughly half the
spike's excess over its neighbor. A gap correction needs a rule for splitting
the gap between the two masses; that split is the design question, not a data
lookup.

## Fact 3: validation of the midpoint against the market's own integer lines

Where a book posts the integer line itself alongside both bracketing halves,
the integer line's de-vigged price is the check (its own price embeds the push
at that line, which is the same B + gap/2 form):

| Data | Cases | Midpoint minus actual: mean | Mean absolute error | 90th pct abs error |
|---|---|---|---|---|
| Live BestBook tape ladders, NBA totals + spreads, Dec 26 pregame segment (20:17-20:27Z) | 93 | +0.0003 | 0.0073 | 0.0176 |
| BettingPros closings, NBA totals (Dec 19, 22, 26) | 10 | n/a | 0.0035 | 0.0082 |
| BettingPros closings, NFL totals (Dec 6, 13, 20) | 24 | n/a | 0.0039 | 0.0076 |

Example rows (tape, POR@WAS total, consensus de-vigged probs): line 227.0
prices 0.562, midpoint of 226.5/227.5 is 0.547, error +0.016, gap 0.061; line
229.0 prices 0.430, midpoint 0.441, error -0.011, gap 0.050; line 230.0 prices
0.372, midpoint 0.388, error -0.016, gap 0.057. (POR@WAS spread, WAS -12.0:
prices 0.539, midpoint 0.528, gap 0.063.)

Gap sizes (market-implied exact-hit mass, both point masses summed): NBA totals
and spreads on the tape, median 0.023, 90th percentile 0.050, max 0.073. NFL
totals at close, median 0.024, largest at total 37 (0.035) and 43 (0.033). One
in-game NFL spread ladder (TEN@LV, Dec 27, non-simultaneous rows, noisy) showed
its largest gap at the 3 line (0.106); cited as suggestive only. No clean
pregame NFL spread ladder measurement exists in our held data yet; producing
one is a measurement the ruling may want to commission before setting a
football threshold.

## Fact 4: raw material on the tape (Dec 26 pregame window, all 8 NBA games)

Demanded strikes that failed leg build that day (229 totals, 257 spreads),
classified by what the tape held in the window. Caveat: one 10-minute slice;
"direct at 2+ books" strikes failed at other decision times, so this shows
existence, not per-second availability.

- Totals: direct line at 2+ books 34%, at exactly 1 book 32%, no direct line but
  both brackets at 1+ book 3%, one bracket only 5%, nothing 26%. No strike had
  both brackets at 2+ books with the direct line absent.
- Spreads: direct at 2+ books 31%, at exactly 1 book 18%, both brackets at 1+
  book 4%, one bracket only 9%, nothing 38%.
- Player props: adjacent lines one point either side generally do not exist.
  Exchange ladders run about 5 points apart (Brandon Miller points: main 22.5
  at 15 books; 19.5 at 4; 24.5 at 3; 29.5 at 4). A midpoint across a 5-point gap
  is a distributional interpolation, not the bracket construction above.

Concrete dead case: `KXNBATOTAL-26DEC26DETCHI-223` in the same window: the tape
held DET@CHI total lines 221.5 (1 book) and then nothing until 229.5 (1 book).
No construction reaches this strike from held data.

## Fact 5: the PROT variant is now defined (venue rules, read Dec 27)

`KXNBAPTSPROT-26DEC26DETCHI-DETKHUERTERSF-15` rules_primary is word-for-word
identical to the plain twin's. Its rules_secondary: "Important Information: This
Contract is designated as protected. If the individual player enters the game
during the first half of the game but does not enter the game after the
conclusion of the first half, including any overtime period, this Contract
resolves to the fair price prior to the opening tip of the game unless the
player records the required number of points, in which case this Contract
settles based on actual statistics. If the player enters the game after the
conclusion of the first half, this Contract settles based on actual statistics,
regardless of first-half participation."
The plain twin's rules_secondary instead covers only the never-plays case
(settles to a fair price), which the PROT text's structure also handles
differently in the played-first-half-only branch.
Algebra: let F be the plain fair (pre-tip), and C the event that the player
plays in the first half, does not return after halftime, and has not reached
the threshold. PROT fair = F + P(C) x (F_pretip - 0) on the No side's view; for
the Yes leg, PROT fair = F + P(C) x F_pretip - P(C) x F_hit|C, where the last
term is zero when the threshold is unmet in C by construction of C, so
PROT fair (Yes) = F + P(C) x F_pretip, with F_pretip approximately F itself at
the pregame decision point. The adjustment is therefore roughly P(C) x F,
self-referential only through F, and P(C) is a player-rotation quantity (large
for bench players with spotty second-half minutes, small for starters). PROT
legs are 23.4% of all unpriced legs and the sole blocker in 15.4% of
missing-leg baskets (about 17,700 baskets/day).

## Questions for Neon

1. ADOPT THE MIDPOINT AS DEFAULT? For totals, spreads, team totals, and period
   totals: when the direct line (strike minus 0.5) has fewer than 2 valid
   books but both bracketing lines (strike minus 1.5, strike plus 0.5) are
   priced on the tape, may the leg be priced at the midpoint of the two
   brackets' de-vigged consensus probs? Validation: mean absolute error 0.0073
   on 93 live-tape cases, 0.0035-0.0039 on closing data.
2. BOOK-COUNT STANDARD FOR A CONSTRUCTED PRICE: the measured brackets usually
   rest on 1+ book per side, not 2+. Does a constructed leg need 2+ books on
   each bracket, 2+ across the two brackets combined, or is 1+ per side
   acceptable given the construction is an average of two real lines? Related:
   when the direct line exists at exactly 1 book (32% of demanded total
   strikes, 18% of spreads), may the midpoint of the brackets corroborate or
   replace that single book's price, and under what rule?
3. KEY-NUMBER CORRECTION: adopt a gap-based correction at strikes where the
   exact-hit mass is large? Sub-questions: (a) the trigger: a measured bracket
   gap threshold (candidate: gap above 0.04?), a fixed list per sport (football
   3, 4, 7, 10 for margins; which totals?), or a per-strike historical landing
   frequency? (b) the split: how is the gap divided between P(X = N - 1) and
   P(X = N)? Candidates: historical landing-mass ratio at that strike,
   neighboring-gap interpolation, or the conservative choice of assigning the
   whole asymmetry against us. (c) S2 trades NBA only today, where measured
   gaps are small (median 0.023): does the correction bind at all in the NBA,
   or is the midpoint alone within tolerance there?
4. SCOPE: does the construction extend to (a) team totals and period totals
   (same arithmetic, thinner ladders), (b) player props, where the adjacent
   rungs are about 5 points apart and a midpoint is a distributional
   interpolation rather than a bracket identity? If props need a distribution
   model instead (main line plus rung shape into a per-player stat
   distribution), is that build worth its size, given it addresses the largest
   class (plain props are the sole blocker in 47.8% of missing-leg baskets,
   about 55,100/day) but every price it makes rests on a fitted distribution
   rather than a posted line?
5. PROT PRICING: given Fact 5, may PROT legs be priced as the plain twin's
   fair plus the contingency adjustment (roughly P(C) x F)? What may P(C) be
   in a first version: a flat per-league constant, a starter/bench split, or a
   per-player rotation estimate? Is there a P(C) ceiling above which a PROT
   leg must stay unpriced? Note the contingency pays the pre-tip fair price,
   so a filled PROT quote's settlement in that branch is fractional, not
   binary; does the basket fair math (which assumes binary legs) tolerate
   that, or must PROT legs be confined to baskets where the branch is priced
   into the leg fair only?
6. GUARDRAILS: for any constructed leg, what staleness bound applies to the
   bracket lines (the existing leg staleness rule is 1 number per leg), and
   must a constructed price be flagged in the journal so the Jan 20 read can
   separate constructed-leg fills from direct-leg fills?

## What is NOT being asked

No ruling is requested on the no-tape-class markets (1H/1Q winners, race,
precise totals): no held live source carries them, and the analysis marks them
dead until a feed does. No ruling is requested on pricing from Kalshi's own
tape rows (excluded by the leave-Kalshi-out doctrine) or from BettingPros
closings (next-day data). The send path and the baskets that survive all gates
are a separate lane's subject and are not covered here.

## ADDENDUM, Dec 27, 2026: Luc's prop-pricing ruling (the worth-it question is answered; the construction is what is now asked)

Appended Dec 27, 2026. The pack above is unchanged, including Question 4(b),
which asked whether a distribution model for plain props is worth building.
That question is superseded by Luc's ruling below: it is answered yes. What
remains for Neon is the construction.

### Luc's ruling, verbatim (Dec 27, 2026, 20:02 CT)

"That's the whole point of generating our own fair value. We should be able to
price these RFQs between a blend of our model and the main line -- which would
inform ALT"

### The question in its new form

Not whether to price Kalshi prop ladder strikes from our own fair value, but
how. The construction put to Neon: for each player-stat market, take our own
model's count distribution for that player (the sanctioned prop models behind
the existing desks), calibrate or blend it against the book's main line for
the same player (the main line is the market anchor; our distribution
supplies the shape across strikes), and read every ladder strike's fair off
the blended distribution. Plain props are 65.7% of all unpriced legs and the
sole blocker in 47.8% of missing-leg baskets (about 55,100/day, from the
source analysis). Neon is asked to rule on the mechanics:

(a) THE ANCHORING METHOD. Candidates: (i) shift the model's distribution so
its main-line probability matches the de-vigged main line, then read all
strikes off the shifted distribution; (ii) blend probabilities strike by
strike between the model's distribution and a market-implied shape built
from the main line plus whatever sparse exchange rungs exist; (iii) another
construction Neon prefers. Whichever is ruled, state the reason, and state
what happens to the model's own level information when the anchor and the
model disagree at the main line itself (does the anchor win outright at the
main line, with the model supplying only shape, or does the main-line strike
also get a blend?).

(b) WHICH FAMILIES ARE SANCTIONED FOR THIS USE, per stat, on their existing
holdout record (summarized honestly below from WORKSTREAMS.md and the grade
reports on disk; Neon is asked to confirm, demote, or condition each):
- Rebounds (81,750 unpriced legs): MOD-REB-v2 (MOD-08) is the strongest
  record in the program: first model to clear every Tier-2 bar on both
  folds, standalone paired log-loss tie with the incumbent STACK+E
  (n=15,035) with better calibration, blend uplift at every weight in
  [0.15, 0.40] (c* 0.22-0.24 against consensus). Caveat on record: its raw
  probabilities must never be consumed raw (Beta calibration, b about
  0.31-0.33, is part of the model). The Dec 11 executable-price family
  backtest (OPS-193) found no standalone rebounds edge at takeable prices
  (-0.70%, interval straddling zero), so the sanction asked for is as a
  calibrated distribution source for RFQ fairs, not as a proven taker edge.
- Assists (54,004 legs): MOD-AST-v2 (MOD-09) passes every Tier-2 bar as a
  calibrated model and earns a 0.15-0.25 shadow blend weight (c* = 0.21);
  it does not beat consensus head-on. The thick successor MOD-52 graded
  BELOW BAR on its frozen holdout (loses standalone, its frozen blend weight
  only ties the market), so MOD-AST-v2, not MOD-52, is the candidate.
  OPS-193 rates assists a LEAD only (+1.26%, interval straddling zero).
- Made threes (67,985 legs): MOD-3PM-v2 (MOD-10) passes every Tier-2 bar as
  a calibrated model, c* = 0.26, does not beat consensus head-on; and
  threes is the one family with a CLAIM at executable prices in OPS-193
  under the calibrated mod-ast-3pm-v2 (EV +4.58%, interval [+3.15, +5.96],
  n=24,761). The thick successor MOD-43 is NOT GRADED (its holdout grade
  was blocked by a player-ID crosswalk defect), so it is not a candidate
  until graded.
- Points (207,066 legs, the largest class): the weakest record of the four.
  The incumbent blend carries NBA points at LEVEL-ONLY under MOD-02's
  demotions. The thick candidate MOD-46 graded BELOW BAR decisively on its
  paired holdout (log-loss diff +0.0246 with the interval entirely against
  it, calibration slope 0.179, ECE 0.0807; the incumbent stays the points
  model of record). OPS-193's points screen passes mechanically but is
  rated a LEAD, not a claim, because its apparent edge concentrates in the
  band where the model is miscalibrated. Question for Neon: is the
  incumbent's distribution, anchored hard to the main line, good enough to
  price points ladder strikes, or does points stay unpriced (or
  anchor-only, model shape distrusted) until a points model earns a
  better record?
- Combos (PRA 9,360 plain legs, plus PR/PA/RA families and their PROT
  twins): MOD-02 carries combo weights at 0 until MOD-03's joint model
  earns weight back; OPS-193 found nothing in PRA (+0.07%, wide interval),
  with edges structurally tiny under the current 0.4 blend toward
  consensus. Sanctioning combos requires the joint distribution, not three
  marginals; Neon is asked whether combos are in scope at all in a first
  version.
- Steals, blocks, stocks and the small families (the remainder of the
  429,613 plain legs): blocks graded nothing there with the interval
  entirely below zero in OPS-193 (-2.86%); steals a LEAD on an unders-only
  shard only. No distribution model of record exists for these as RFQ
  fairs. Neon is asked whether they stay unpriced in a first version.

(c) THE TAIL GUARD. How far from the main line may a strike be priced off
the blended distribution before the tail is too thin to trust? The rungs
Kalshi demands run far out (see the examples: a points main line at 22.5
with demanded strikes whose fairs sit near 0.08-0.21). State the guard in
probability terms, in strike-distance terms, or both, and state how it
interacts with the standing taker-funnel tail guard (0.15 to 0.85): does a
ladder strike whose blended fair falls outside 0.15-0.85 stay unpriced for
RFQ quoting too, or does the maker context (we quote our fair; the
requester chooses) justify a wider band with a different protection (for
example a per-strike distance cap from the anchor instead)?

(d) ANCHOR VALIDITY. The main line is the anchor, so its conditions bind
the whole ladder: how many books must post the main line (the join's
standing rule is 2+ valid two-sided books; the examples show main lines at
4 to 16 books, but also players whose deepest line is a single book), how
fresh must it be at decision time, and what happens when the main line
itself is missing, which is the case for some ladder-only players (the
tape carries an exchange rung or two and no book main line at all). Is a
single deep exchange ladder (for example Novig's own rungs) an acceptable
anchor substitute, or do anchorless players stay unpriced?

### Concrete examples (real failed legs, Dec 26, 2026 pregame tape window, from the source analysis and its scratch)

Example 1, points, deep anchor, thin ladder. Brandon Miller, CHA@ATL,
Dec 26. Books' main line: 22.5 points at 15 books, over prob about
0.49-0.51 across them. The ladder around it on the same tape: 19.5 at 4
books (Novig, ProphetX, Polymarket, Bovada), 20.5 and 21.5 and 23.5 at
Bovada only, 24.5 at 3 books, 29.5 at 4 exchange books (over prob about
0.21), 34.5 at Polymarket only (0.085). Every Kalshi strike demanding the
20.5, 21.5, 23.5, or 34.5 lines failed the 2-valid-book rule; the blended
distribution would have priced all of them off the 22.5 anchor. Model
fair at the main line: no served per-player model fair for this
player-game is banked in the analysis record; the points family's record
is the weak one summarized in (b), which is why this example is the hard
case for the sanction question, not a showcase.

Example 2, points, the exact strike Kalshi named. Kevin Huerter, DET@CHI,
Dec 26: Kalshi demanded strike 15 (KXNBAPTS-26DEC26DETCHI-DETKHUERTERSF-15,
floor 14.5), and its PROT twin. The tape's main line was 9.5 at 4 books
(over prob about 0.475-0.49); 8.5 at Novig only; the demanded 14.5 line
existed at exactly one exchange (NovigP, over prob 0.201) and 19.5 at
NovigP only (0.075). The demanded strike therefore failed, 5 points above
the anchor, in the region where the tail-guard question in (c) bites.
Under the construction, the 14.5 fair would come from the model's shape
anchored at 9.5, checked against the single exchange print at 0.201 as a
witness. Neon is asked whether a lone exchange rung may serve as that
kind of shape check, and what disagreement between the blended shape and
the rung does (veto, shrink, or ignore).

Example 3, assists, sanctioned-candidate family. Brandon Miller, CHA@ATL,
Dec 26, assists: main line 3.5 at 16 books (over prob about 0.48-0.50);
1.5 at Polymarket only, 2.5 and 4.5 at Bovada only, 5.5 at 3 exchanges
(about 0.17), 7.5 at 2 exchanges (about 0.06-0.07). MOD-AST-v2's record
(see (b)) makes assists a plausible first family; the demanded 5.5 and
7.5 strikes sit at fairs of about 0.17 and 0.065, the second one outside
the 0.15-0.85 funnel band, which is the concrete form of question (c).

### The ALT consequence (Luc's words: "which would inform ALT")

The same blended distribution prices alternate lines generally, not only
Kalshi ladder strikes: any ALT rung at any book is the same object (a
strike away from the main line, priced off a distribution anchored at that
line). The program has a live ALT record to reckon with: LAD-04's alt-rung
test (Nov 16, 2026) returned NO for every stat when raw model distributions
priced +200 rungs (rebounds pooled -14.0% with tail overprediction +7.1pp;
points -10.9%; threes -0.5%), which is evidence about unanchored model
tails, and the anchored construction here is a different object. Neon is
asked: is the construction ruled for RFQ prop legs the same construction
that should price ALT lines elsewhere in the program, or do the two uses
need different guards, and why? Points to address: the RFQ use quotes our
fair into a request (the requester decides), while the ALT taker use pays
a posted price (we decide, at the executable-line standard); and whether
the anchor discipline that the RFQ construction imposes retroactively
changes how the LAD-04 result should be read.

### What is NOT being asked in this addendum

No build is authorized by the ruling alone; the construction ships only
after Neon's ruling and Luc's go. No change to Questions 1-3, 5, and 6 of
the pack above is requested by this addendum; they stand as written.
