# Fuzzy-odds soundness demonstration (OPS-226, S2 re-aim)

Date: Dec 29, 2026. Lane: read-only settling measurement for Astra objection D3
(ruling: astra-rulings/2026-12-29-s2-volume-reaaim-ASTRA-RULING.md). Ordered by
Luc, Dec 29, 2026, 1:54 PM CT: "Can you demonstrate the fuzzy odds are sound in
logic?" Nothing in the live runner was changed by this lane.

## Bottom line

The fuzzy-odds logic is NOT demonstrated sound at the preregistered bar, for
any approximation class, any age bound, in ordinary windows or in news
windows. The typical (median) approximation error is small, and there is no
systematic bias worth naming. The problem is the tails: even in ordinary
windows, at the shortest ages the policy uses, the 95th-percentile error on a
last-known anchor is about 2.0c on game lines and 2.7c on prop lines, against a
bar of 0.5c (half the 1.0c margin floor). Roughly a quarter to a half of
last-known instances carry an error larger than 1.0c, the entire margin floor.
Model-implied anchors are off the contemporaneous market reference by a median
of 12 to 15c. In the live replay, every one of the 14 post-re-aim quotes
depended on at least one approximated leg; under exact-only pricing the quote
count is zero. One of the 14 quotes is proven, on paired tape evidence, to
have cleared its margin only because an approximated leg was mispriced by more
than the margin itself.

## The claim under test

Pricing a leg off an approximated anchor (midpoint bracket, last-known anchor
within 1,800 s, or model-implied anchor) instead of the exact contemporaneous
anchor loses negligible expectancy versus exact pricing, because the
approximation error is small relative to the margin demanded (the 1.0c
after-fee floor; the brief's sampled live quotes cleared at 1.67c to 1.97c
after fee).

## The bar (preregistered in the lane brief; verdict follows it mechanically)

A class/age cell is DEMONSTRATED SOUND for live use if, in ordinary windows:
p95 absolute error at most 0.5c AND p99 at most 1.0c AND absolute mean signed
error at most 0.25c. News windows are graded separately and are inside the
claim only if they pass the same bar. The verdict is stated per class with its
age bound, never as a blanket yes.

## Method

Two independent measurement stages, both on our own data.

Stage 1, tape reconstruction (decisive n). The Dec 29, 2026 BestBook tape
(rolls from 17:05Z plus the live segment; 34,395,994 rows scanned, 8,959,117
kept after filtering) was rebuilt into the runner's own anchor definition:
leave-Kalshi-out, de-vigged cross-book consensus fair values in 60-second
buckets, full-game totals/spreads/team totals and the four prop families the
runner prices (points, rebounds, assists, threes), main (modal) lines
identified per event/market/subject. That produced 7,765 fair-value series.
On those series the approximation opportunities were reconstructed directly:
for last-known, the error of carrying the fair value from age A (60 s to
1,800 s, bucketed 0-300 / 300-900 / 900-1,800) to time t is
fair(t-A) minus fair(t), in cents, evaluated at every bucket where both exist.
For midpoint brackets, the error is the average of the two bracketing
half-point lines' fair values minus the demanded line's own fair value, at
every bucket where all three exist. Window split: a scope (event for game
lines, event+player for props) is in a news window for 15 minutes after any
line in scope moves at least 5c within 5 minutes (the drift study's jump
proxy). Two variants are reported: loose (any line in scope, including
alternates) and strict (main lines only). Because both stages use the same
reconstructed series for the approximated and the exact value, any constant
definitional offset in the reconstruction cancels inside each pair.

Stage 2, journal pairing and decision replay. The post-re-aim decision
journal (window 2026-12-29 19:14:59Z to 20:03:44Z, 3,178 decisions, 9,635
legs; the window ends at the extraction max, before any later runner restart)
was paired leg by leg against the Stage 1 series: last-known game legs
against the ticker-keyed fair series or the runner's own ticker-to-identity
key candidates, last-known prop legs against the contemporaneous fair value
of the leg's anchor line at decision time, model-implied legs against the
leg's journaled contemporaneous witness price, midpoint legs against the
demanded line's fair value. The replay recomputed every QUOTE decision's
margin after fee with the verified maker fee function
(ceil to the centicent of 0.035 x p x (1-p)) and compared the live fuzzy
policy against exact-only pricing (a basket quotes only if every leg is
exact).

Fidelity note (why Stage 1 is primary). The journal's own stored prices do
not reproduce exactly from a tape reconstruction: on direct 2-book legs,
where no approximation is involved, the journaled price differs from the
reconstructed contemporaneous fair by a median of 1.59c (n=394), and on
last-known legs the journaled anchor differs from the reconstructed anchor
by a median of 0.74c (n=857). The runner prices off its live in-memory tape
state, which a 60-second-bucket reconstruction only approximates. Stage 2
paired errors therefore carry reconstruction noise of the same order as the
effect for game legs, and Stage 2 is used as corroboration and for the
replay (which needs only journaled quantities). Stage 1 is internally
paired and carries no such noise; it is also consistent with the independent
drift study banked in the re-aim report (game ordinary 5-minute drift p95
3.1c there, 2.0c here on main lines only; prop ordinary 5-minute p95 2.9c
there, 2.7c here).

## Results 1: last-known anchor error (Stage 1, main lines, loose news variant)

Ordinary windows:

| Cell | n | mean signed | median abs | p90 | p95 | p99 | max | share >0.5c | share >1.0c | share >1.67c |
|---|---|---|---|---|---|---|---|---|---|---|
| game 0-300 s | 6,525 | -0.02c | 0.48c | 1.52c | 1.98c | 3.03c | 4.4c | 47.8% | 22.7% | 7.8% |
| game 300-900 s | 11,423 | +0.02c | 0.49c | 1.60c | 2.05c | 3.06c | 15.7c | 48.9% | 24.7% | 8.9% |
| game 900-1,800 s | 17,260 | +0.02c | 0.56c | 1.80c | 2.35c | 3.51c | 45.5c | 52.8% | 28.7% | 12.0% |
| prop 0-300 s | 13,012 | +0.03c | 0.76c | 2.11c | 2.67c | 3.92c | 5.0c | 63.1% | 39.0% | 17.5% |
| prop 300-900 s | 20,396 | +0.00c | 0.88c | 2.40c | 3.05c | 4.64c | 36.1c | 67.6% | 44.8% | 22.5% |
| prop 900-1,800 s | 31,143 | -0.15c | 0.96c | 2.76c | 3.73c | 9.71c | 23.9c | 70.6% | 48.6% | 26.1% |

News windows (loose variant):

| Cell | n | mean signed | median abs | p95 | p99 | share >1.67c |
|---|---|---|---|---|---|---|
| game 0-300 s | 12,660 | +0.03c | 0.67c | 2.99c | 6.80c | 16.2% |
| game 300-900 s | 22,036 | +0.06c | 0.78c | 3.35c | 7.04c | 21.6% |
| game 900-1,800 s | 28,664 | +0.12c | 0.91c | 3.89c | 6.70c | 27.2% |
| prop 0-300 s | 261,469 | -0.00c | 1.09c | 11.22c | 20.89c | 37.1% |
| prop 300-900 s | 451,951 | -0.06c | 1.35c | 14.05c | 24.87c | 43.5% |
| prop 900-1,800 s | 607,933 | -0.03c | 1.47c | 14.90c | 26.85c | 46.2% |

Strict news variant (main lines only trigger the window): same verdict
everywhere. Ordinary p95 values are 2.32c / 2.62c / 3.09c (game) and 2.71c /
3.13c / 4.56c (prop); news prop p95 values are 12.34c / 15.09c / 15.94c. The
loose proxy does over-trigger on props (news n is 20x the ordinary n), but
the strict variant's news cells are as bad or worse, so the conclusion does
not rest on the proxy.

Age is not the binding problem. Recomputed at a single exact age of 60 s
(main lines, ordinary windows): game p95 1.79c, p99 2.95c, 49.2% of instances
above 0.5c; prop p95 2.48c, p99 3.63c. At 120 s and 180 s the numbers are
materially the same. Ordinary market movement between prints, by itself,
already exceeds the bar at the shortest age the policy ever uses; longer
ages widen the tails further (prop 900-1,800 s ordinary p99 9.71c). No age
bound inside 60 to 1,800 s passes.

The bias prong passes everywhere in Stage 1: every last-known cell's
absolute mean signed error is at most 0.24c. The error is symmetric noise
around the exact anchor, not a systematic over- or under-price. The failure
is entirely in the dispersion prongs (p95, p99).

## Results 2: midpoint bracket error (Stage 1)

Ordinary windows, all game spread/total lines (loose variant): n=3,058,
mean signed +0.04c, median abs 0.37c, p95 2.60c, p99 3.98c, share >1.0c
21.4%. By market: totals n=1,681, p95 2.02c, p99 3.79c; spreads n=1,377,
p95 2.90c, p99 4.36c. News windows: p95 2.67c to 3.24c, p99 up to 9.38c.
On the main-line subset (n=47 to 199 per variant) the construction also
carries a systematic bias: mean signed error -0.65c to -0.82c in the loose
variant (the bracket average sits below the demanded line's own fair value,
the expected curvature effect around key numbers), which by itself fails
the 0.25c bias prong; p95 there is 3.25c to 4.14c. Journal pairing
(Stage 2) agrees in direction on small n: ordinary paired midpoint legs
(n=9 loose, 19 strict) show median abs 0.66c to 0.78c and p95 2.47c to
10.48c.

## Results 3: model-implied anchor error (Stage 2, vs contemporaneous witness)

The paired reference for a model-implied leg is the leg's own journaled
witness price (the contemporaneous multi-book market reference the runner
recorded next to the model price). Error = model price minus witness, cents.

| Cell | n | mean signed | median abs | p95 | p99 | share >1.67c |
|---|---|---|---|---|---|
| ordinary, loose | 73 | +9.88c | 12.33c | 12.92c | 18.65c | 100% |
| ordinary, strict | 92 | +5.90c | 12.33c | 24.97c | 31.05c | 100% |
| news, loose | 119 | -0.01c | 15.31c | 31.93c | 33.74c | 95.8% |
| news, strict | 100 | +1.78c | 15.18c | 32.74c | 34.66c | 95.0% |

99 to 100% of model-implied instances differ from the contemporaneous
market reference by more than 0.5c; 95 to 100% by more than the entire
realized margin band. One interpretive caution: this class by design
substitutes the model's own fair value for the market anchor, so the
"error" here is model-vs-market disagreement, not staleness. Under the
claim as stated, though, the comparison is the right one: the claim is
that swapping the exact anchor for the approximation loses negligible
expectancy, and a 12 to 15c median disagreement is not negligible against
a 1.0c floor by any reading. Whether the model or the market is right on
those legs is a model-quality question this lane does not grade; what is
demonstrated is that the class is not an approximation of the anchor at
all. (205 of 397 model-implied legs in the window had no witness recorded
and could not be paired; the runner journals no contemporaneous reference
for them.)

## Results 4: journal-paired last-known (Stage 2, corroboration)

Paired against the Stage 1 series at decision time: last-known game legs,
ordinary windows, median abs 0.63c, p95 2.44c to 2.56c (n=422 loose, 679
strict); news p95 2.40c to 2.56c. Last-known prop legs (error of the
journaled anchor price against the contemporaneous fair of the anchor
line): ordinary median abs 0.14c to 0.22c, p95 1.60c to 2.33c (n=52 to 75,
small); news p95 13.50c to 15.31c (n=101 to 124). Same shape as Stage 1:
ordinary tails several times the floor, news prop tails an order of
magnitude larger. A supporting observation: even legs the journal classes
as exact anchored props carry a median journaled anchor age of 423 s
(n=1,183), so the live system's "exact" prop anchors are themselves
minutes old at decision time; the exact/fuzzy line in the live journal is
blurrier than the policy names suggest.

## Results 5: decision replay (Stage 2)

Window: 3,178 decisions, 9,635 legs. Leg basis mix: exact 5,162 (53.6%),
last-known anchor 4,017 (41.7%), model-implied 397 (4.1%), midpoint 59
(0.6%). Decisions containing at least one approximated leg: 1,517 of 3,178
(47.7%).

Quotes: the live fuzzy policy produced 14 QUOTE decisions. Exact-only
pricing produces 0: all 14 quotes contain at least one last-known leg, so
every quote the re-aim has ever produced is approximation-dependent. The
set of baskets priced under both policies is exactly the all-exact
baskets, where the basket FV difference is zero by construction; there is
no shared quoted basket on which the two policies disagree by a little.
The policies do not differ at the margin on shared flow; they differ on
whether this flow is priced at all.

Margins after fee on the 14 quotes, recomputed with the verified fee
function: 1.97, 1.97, 1.67, 1.82, 1.76, 1.22, 1.33, 1.62, 1.94, 1.68, 1.70,
1.70, 1.77, 1.63 cents. Two quotes (1.22c and 1.33c) sit below the 1.67c
to 1.97c band sampled in the lane brief.

Paired-error check on the quotes: 7 of the 14 quotes depend only on
approximated legs whose error could not be paired from the tape (mostly
moneyline legs on CHI-ATL and ORL-CHA, where the ticker-keyed series had
no contemporaneous exact reference; the absence of a checkable reference
is itself part of the finding). Of the 7 quotes with at least one paired
approximated leg, exactly 1 depended on a leg whose paired error exceeded
the margin the quote cleared by: the 19:46:36Z quote (margin 1.22c)
carried a midpoint-bracket leg on KXNBASPREAD-26DEC29PHISAC-PHI17 priced
2.05c below the line's contemporaneous exact fair value, which overstates
the basket's NO fair value by about that amount; at exact pricing that
basket does not clear the 1.0c floor. The remaining paired quote legs
showed errors of 0.00c to 0.94c against margins of 1.67c to 1.97c.

ESPN-block shadow audit (same window): 1,652 decisions blocked by the
180 s ESPN snapshot gate were shadow-priced by the runner; 70 would have
quoted under the fuzzy policy, of which 67 were approximation-dependent
and only 3 exact-only. The approximation dependence of the quote flow is
not an artifact of the small transmitted sample; it is the shape of the
whole quotable flow.

## Expectancy translation

Against the margin actually demanded (1.0c floor; realized margins 1.22c
to 1.97c), Stage 1 shares of instances whose absolute error exceeds the
quote's entire margin: last-known game legs in ordinary windows exceed
1.0c in 22.7% to 28.7% of instances and exceed 1.67c in 7.8% to 12.0%;
last-known prop legs in ordinary windows exceed 1.0c in 39.0% to 48.6%
and exceed 1.67c in 17.5% to 26.1%; last-known prop legs in news windows
exceed even 1.97c in roughly 35% to 46% of instances (share >1.67c is
37.1% to 46.2%). Because the signed error is near-unbiased, the expectancy
loss does not arrive as a steady leak; it arrives as variance the margin
cannot absorb, concentrated in exactly the instances where the stale
anchor disagrees with the live market, which is also where a counterparty
is most likely to accept the quote (adverse selection). A 1.0c to 2.0c
margin cannot carry a noise term whose p95 is 2.0c to 3.7c in ordinary
windows. For the bar to pass at p95 with the same half-margin rule, the
demanded margin would need to be roughly 4c or more on game legs and
5.5c or more on prop legs in ordinary windows at short ages, and no
plausible floor covers news-window props (p95 11c to 16c).

## Verdict per class (mechanical, against the preregistered bar)

- Last-known anchor: NOT DEMONSTRATED SOUND at any age. Best cell (game
  lines, 0-300 s, ordinary): p95 1.98c against a 0.5c bar, p99 3.03c
  against a 1.0c bar; bias prong passes (-0.02c). Prop cells are worse at
  every age. News windows fail by more. Shortening the 1,800 s bound does
  not rescue the class: at exactly 60 s of age the game-line ordinary p95
  is still 1.79c.
- Midpoint bracket: NOT DEMONSTRATED SOUND. Ordinary p95 2.02c (totals)
  to 2.90c (spreads) against the 0.5c bar; the main-line subset also
  fails the bias prong (mean signed -0.65c to -0.82c).
- Model-implied anchor: NOT DEMONSTRATED SOUND, by the widest margin of
  the three classes. Median absolute disagreement with the contemporaneous
  market reference is 12.33c to 15.31c; 95 to 100% of instances exceed the
  realized margin band.
- News windows: no class is inside the claim. Game-line news windows are
  only modestly worse than ordinary (p95 3.0c to 3.9c); prop news windows
  are five to six times worse than prop ordinary windows (p95 11.2c to
  14.9c loose, 12.3c to 15.9c strict).

## What the data says against each side

Against Luc's claim: the premise that approximation error is small
relative to the margin holds only for medians. The re-aim's own drift
study sized the 1,800 s bound off ordinary medians (0.5c to 1.1c), and
those medians reproduce here (0.48c to 0.96c). But a 1.0c floor is not
defended by a median; it is defended by the tail, and the tail at every
age is 2c to 4c in ordinary windows. Also, two of the 14 live quotes
cleared at 1.22c and 1.33c, below the 1.67c floor of the band the claim
cites, and one of those two is the quote proven to depend on a leg
mispriced by more than its margin.

Against Astra's objection, in part: the objection's mechanism is borne
out for props and for tails generally, but two of its implications are
not. First, there is no systematic bias: signed errors average within
0.24c of zero in every Stage 1 cell, so the policy is not steadily
mispricing in one direction; the loss channel is variance and adverse
selection, not drift. Second, game-line news windows are not
catastrophically worse than game-line ordinary windows on this slate
(p95 3.0c to 3.9c vs 2.0c to 2.4c); the news-window catastrophe is a prop
phenomenon (p95 11c to 16c). A class-by-class remedy could in principle
treat game legs and prop legs differently; the bar as preregistered
passes neither.

## Limits of this demonstration

Zero fills exist. The first transmitted quote was rejected on account
balance and venue-confirmed sends remain zero, so this tests the pricing
logic against anchors and decisions, not realized P&L, fill rates, or
adverse selection on actual fills. Fills would add the one measurement
this lane cannot reconstruct: whether counterparties accept precisely
the quotes whose approximated legs are wrong against us (leg-level CLV
on fills), which is the channel through which the measured error
dispersion would convert into money. Also: Stage 1 covers one slate day
(Dec 29, 2026, 17:05Z to 20:15Z, 9 NBA games) at 60-second bucket
granularity; sub-minute error structure is not resolved. Stage 2's
journal pairing carries reconstruction noise (median 0.74c to 1.59c on
control legs) and is corroboration, not the decisive evidence. Half the
live quotes (7 of 14) rested on approximated legs with no contemporaneous
exact reference in the tape at all, so their error is unknowable from our
own records; the verdict does not need them, but a future demonstration
on a slate with fuller moneyline coverage could pair them.

## Artifacts

Analysis code and full per-cell results: ~/workspace/beezy/
fuzzy-odds-analysis/ (tape_recon.py, journal_stage.py, results_tape.json,
results_journal.json, series.pkl). Registry: OPS-226 step note in
~/workspace/beezy/WORKSTREAMS.md.
