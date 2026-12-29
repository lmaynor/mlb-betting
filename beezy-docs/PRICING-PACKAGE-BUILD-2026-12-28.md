# OPS-226 Pricing Package Build (Dec 28, 2026)

Luc's order, Dec 28, 2026, 11:42 PM CT: "Build the full Neon pricing package now."
Spec: the Dec 27, 2026 Neon ruling verbatim,
argon-rulings/2026-12-27-exact-strike-prot-anchored-ladder-NEON-RULING.md,
with its pack at retro/neon-queue/2026-12-27-exact-strike-midpoint-and-prot-pricing.md
and the source analysis at RFQ-LEG-BUILD-FALLBACK-ANALYSIS-2026-12-27.md.

## Outcome in plain words

The game-market midpoint construction is built, tested, pushed, and live on
the S2 runner. It prices totals, spreads, team totals, and period markets
whose exact strike the tape covers thinly, by averaging the de-vigged
consensus of the two bracketing half-point lines, under every guard the
ruling named. This is the path that addresses the funnel's biggest measured
loss: 87.2% of combo RFQs carried a leg the tape could not price (Dec 24
census), and 99% of LEG_BUILD_FAILED rows show zero tape coverage.

Two parts of the ruling are NOT in this deploy, held on evidence, not
dropped:

1. Anchored prop pricing (Rebounds, Assists, Made Threes) is held because
   the ruling's sanctioned distribution sources do not exist as served
   artifacts. The ruling sanctions MOD-REB-v2 (Beta calibration
   b ≈ 0.31–0.33, never raw), MOD-AST-v2 (not MOD-52), and MOD-3PM-v2
   (not MOD-43). Those models exist only as Dec 2, 2026 offline grade
   artifacts (~/workspace/beezy/mod-reb-v2/ and
   ~/workspace/beezy/mod-ast-3pm-v2/: build code, fitted_params.json,
   graded parquets). There is no serving entry point and no forward
   runner. What GCS EVSweep/nba_props/ actually serves is the incumbent
   hier_v1 generator's output (latest.json, odds_board_latest.json,
   projections_latest.json, still updating), whose rows carry a one-line
   p_over_model, proj_mean, p10/p90, and usage_proj: no full PMFs, no
   sanctioned-model distributions, no starter flags, no injury tags.
   Substituting hier_v1 would contradict the ruling's explicit model
   choices, so nothing was substituted. Unblocking step: a separate lane
   that builds and verifies a serving generator for the three v2 models.

2. PROT is held for a different reason. The venue rules check the ruling
   required is done, and the rules CONFIRM the ruling's construction; there
   is no contradiction. The pack's Fact 5 quotes the KXNBAPTSPROT
   rules_secondary text verbatim (read from Kalshi's API Dec 27): the
   rules_primary is identical to the plain twin; in event C (player enters
   in the first half, does not return after halftime including OT,
   threshold not hit) the contract resolves to the pre-tip fair price;
   entering only after halftime settles on actual stats; the plain twin's
   rules_secondary covers only the never-plays case. The Nov 28
   kalshi-singles-study verdicts corroborate ("PROT twins settle to
   pre-tip fair on first-half-only play"). The catalog cache
   (bestbook-eval/kalshi_catalog_cache.json) holds only
   {ev, floor_strike, tk} and carries no rules text, so the pack's API
   read is the rules evidence of record. What is missing is decision-time
   inputs: the ruling's formula F_PROT,Yes = F·(1 + P(C)) needs the
   player's starter/bench class, minutes class, and any
   questionable/minutes-restriction/injury-return tag, and the runner has
   no source for any of them (its ESPN snapshot carries game state and
   start times only). Measured P(C) values on record: starters 1.60%
   (price 0.018), bench 20+ minutes 2.88% (price 0.032), bench under
   12 minutes 15.43%, which is over the ruling's hard 0.08 ceiling, so
   that class never prices under PROT. The bench 12–20 minute class is
   unmeasured, a second gap. Unblocking step: a class/tag source wired
   into the runner, then PROT ships under the ruling's terms, including
   the exclusion of PROT legs from same-game baskets carrying a
   teammate's usage/minutes/points prop or a team total.

No S2 term changed: envelope $500, $25 per quote, $200 concurrent,
$100 per game, $50 daily stop, 10 fills per day, window, TTL, and the
Jan 17, 2027 quote stop are untouched. OPS-223 and OPS-225 untouched; the
OPS-223 frozen six files are byte-identical (none appears in this
commit's diff). Every constructed price still flows through all standing
S2 gates: band [0.603, 0.90], timing, quantity, caps, the freshness guard
as re-scoped tonight, and the snapshot-age checks from the gates 32/43
fix.

## What shipped: the midpoint construction

Trigger: the demanded line (strike − 0.5) has fewer than 2 valid
two-sided books, and both bracketing lines (strike − 1.5 and
strike + 0.5) are priced on the tape. The constructed probability is the
average of the two brackets' de-vigged consensus probabilities; each
bracket's consensus is the median of its per-book fairs, the package's
standing convention.

Book standard (ruling Q2): 1+ valid two-sided book per bracket. A
per-book bracket pair whose implied probabilities sum above 1.085 is
excluded. Brackets from 2+ distinct books journal as midpoint_bracket;
both brackets from the same single book are allowed and journal as
midpoint_single_book_bracket. A direct line with exactly 1 valid book
plus brackets: if the direct price is within 0.015 of the midpoint, the
direct price is used and journaled as direct_1book_corroborated;
otherwise the leg is rejected fail-closed. A 1-book direct line with no
brackets stays unpriced.

One design point needs to be visible: the ruling's Q2 standard displaces
S2's generic 3-book minimum for constructed legs only. decide_s2's
book-count gate would otherwise reject the ruling's core recovery case
(1 book per bracket, 2 distinct) and make the single-book sub-tier dead
on arrival. Constructed legs (price_source in {direct_1book_corroborated,
midpoint_bracket, midpoint_single_book_bracket}) are exempt from
min_books_per_leg in decide_s2 because their book standard is enforced
at construction time inside construct_price; the journal keeps the true
n_books, never inflated. Direct legs keep the standing rule unchanged,
and a missing count still fails closed for every leg. The runner's
incomplete-basket reason pick was adjusted the same way, so a complete
constructed leg cannot mislabel a mixed basket's abstain as BOOK_COUNT.

Guards, all fail-closed: monotonicity (require P(over N−1.5) >
P(over N+0.5)); NBA gap circuit breaker (bracket gap above 0.075 on
totals and spreads rejects the constructed price; no key-number
correction in NBA v1; the football key-number split is pre-registered
spec only and football is not in scope); constructed staleness equals
the older bracket's age under the standing 600 s per-leg limit
(MAX_LEG_STALENESS_S); bracket synchronization within 120 s;
key_number_flag journaled when the bracket gap exceeds 0.045 (the
ruling's general trigger; monitoring only, no pricing effect in NBA v1).

Coverage of market classes: full-game totals read the demanded
KXNBATOTAL ticker and its strike ±1 tickers from the witness-keyed
store; keyed classes (spread full/1H/1Q, team total full, total 1H/1Q)
resolve brackets through the consensus-tape identity key, shifting the
line in threshold space (totals and team totals: line ∓ 1; spreads: the
key line is −floor, so the low bracket is line + 1 and the high bracket
is line − 1). Bracket lookups are read-only; they never claim or poison
an identity key. Constructed legs require an established game identity
and ESPN pregame state, same as the direct path. Strict-direct legs now
journal price_source = direct_2book; partial and unpriced legs leave
price_source empty. Every priced leg journals price_source,
bracket_gap, max_bracket_age_sec, bracket_sync_delta_sec, and
key_number_flag in legs_json, so the Jan 20 read can separate the
package's flow from the old path's.

## Ruling ambiguities found and how they were handled

1. De-vig method. The ruling text says "Power/log de-vig (matching the
   standing two-way de-vig standard)", but the ruling's own evidence
   base (rfq-fallback-scratch/seg_slice.py) and this package's standing
   method (consensus_tape.py) both de-vig proportionally,
   fair = p_yes / (p_yes + p_no). Implemented proportional; the
   discrepancy is documented in pricing_construction.py's docstring.
   Flagged here as a ruling-text inconsistency resolved in favor of the
   evidence base.

2. Period spreads. The ruling's Q4(a) extends the identical construction
   to team totals and period totals; period spreads were included under
   the spread construction (same keyed identity machinery, same guards).
   This is an interpretation, recorded here rather than silently
   widened.

3. Book-count displacement (above). The ruling's Q2 is itself a
   book-count standard for constructed prices; the generic gate was
   adjusted for constructed legs only, with the reasoning recorded in
   code comments and here.

## Verification

Full package suite: 451 passed (baseline 424 entering this build, +27
new pricing tests). The gates 32/43 tests and the freshness tests are
inside the pass count; a targeted re-run of test_pricing_construction.py,
test_g32_g43_espn_snapshot_age.py, and test_s2_freshness_confirm.py
passed 42. Traced cases cover: full-game total midpoint via tickers,
keyed spread sign mapping, 1H total, team total, single-book brackets,
corroboration pass and fail, 1-book direct with no brackets unpriced,
monotonicity violation, gap reject, sync reject, stale bracket book
excluded, overround bracket book excluded, strict precedence at 3 books,
no construction at 2 direct books, runner-level QUOTE with journaled
tags, ineligible classes (props, moneyline, PROT, ambiguous), bb_event
disagreement fail-closed, constructed leg without ESPN state falls
through, 1+1 midpoint leg reaching QUOTE at n_books=2, single-book
bracket leg reaching QUOTE at n_books=1, corroborated leg reaching
QUOTE at n_books=2, direct leg at n_books=2 still abstaining
BOOK_COUNT, constructed leg with a missing count still abstaining, and
the mixed-basket reason pick. Traced cases for the anchored and PROT
paths do not exist because those paths were held, above.

Repricing of the 15 historical quote intents (read-only against
~/workspace/beezy/mak02-participation-s2/journal.sqlite3): all 15 QUOTE
decisions' 37 legs (30 KXNBAGAME moneyline, 7 KXNBATOTAL) were
strict-direct with n_books 3–8, so every intent reprices identically
under the new package and band outcomes are unchanged. The package only
adds paths where the old build failed. Method caveat: decision-time
tape constituents are not retained per decision, so this is
path-identity on the journal record, not a tape replay.

## Code and deploy

Code commit ffc077dd60e651b4de9e824c22aed4d11afcdbc0 on branch
beezy-ops/ops-223-mak02-nearfair-participation-live, pushed through the
GitHub Git Data API with every blob, the tree, and the commit SHA
recreated identically and the ref read back at ffc077dd. Files:
consensus_tape.py (+65, additive read-only accessors and
construction_plan), new pricing_construction.py, s2_decide.py (journal
fields, constructed-leg book-count standard), s2_runner.py
(construction wired into _build_leg_inputs_partial, reason pick), new
tests/test_pricing_construction.py. s2_config.py untouched; OPS-223
frozen six untouched.

Deployed by restarting ops-226-runner on the pushed code:
Dec 29, 2026, 06:08:53 UTC, new MainPID 17763, ActiveState active,
NRestarts 0. runner_status.json reads mode armed, killed false.
Decisions advancing: journal count 589,223 just before the restart,
589,460 within minutes after, all recent decisions S2_LEG_BUILD_FAILED.
That is the expected picture while tape coverage is still recovering
(the Rust witness is folding its backlog from the Dec 28 outage), so no
priced leg has reached the journal under the new code yet; price_source
journaling on live-shaped flow is proven by the runner-level tests.
journalctl shows no exceptions since the restart; runner_error.log
shows only the pre-existing transient ESPN poll IncompleteRead noise.
The first live constructed price is still pending coverage recovery.

Coder: agy (two passes from written briefs). Review: line-by-line diff
review by the coordinating lane; the book-count blocker agy flagged in
its first pass was resolved by the second brief, not worked around.
