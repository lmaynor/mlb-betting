# Lakers pilot post mortem: LAL@NOP, Dec 31, 2026 (OPS-226 single-game pilot)

## Plain language first

**What was tested.** One game, watched end to end at full detail: every Kalshi request for a quote (RFQ) that touched the Lakers at New Orleans game on the Dec 31, 2026 slate, what the S2 arm did with each one and why, whether the game's own prices were covered well enough to quote against, and a separate $5 taker test on the same game under the Dec 29 terms. The reusable harness Luc ordered (one GAME_ID variable, per-leg and per-basket diagnostics) ran the watch. Luc stopped the pilot at 9:26 PM CT with the game about over; the lane was closed before writing its report, so this post mortem is assembled from its trace artifacts.

**What happened.** The game was overtaken by the night's central event. The arm sent its first quote ever at 6:23 PM CT, before the Lakers tipped, on a basket that had nothing to do with this game (Miami at Oklahoma City plus New York at Phoenix moneylines). The venue's read-back count breached the local bound, the engine deleted the quote and integrity-killed the arm in the same second (diagnosis: OPS-226-READBACK-BREACH-DIAGNOSIS-2026-12-31.md). The arm stayed dead through the 7:00 PM CT tip and the game's first 55 minutes, then restarted at 7:55 PM CT on the corrected bound at the $5 canary (Step 0: OPS-226-STEP0-RESTART-2026-12-31.md) and ran to the end of the trace at 9:30 PM CT.

On the game itself: 5,539 unique quote requests touched a Lakers leg. Zero became quotes. The game's own prices were covered and fresh all night, which is the opposite of the Dec 29 Lakers failure. Baskets died on their partner legs, on the $5 canary cap, and, after the restart, on the timing guard because the game was already live. The taker test placed no order: its live attempt swept 143 markets on the game, found nothing priced in its band, and stopped rather than chase, exactly as its terms require.

**What it means.** The binding problem for this game was never the game's prices. It was, in order: the kill (which removed the only quotable window, pre-tip and the first hour), the canary cap (which stopped all 48 baskets that reached it, every one before the kill), and the live-game timing guard (which made a quote on this game impossible after the restart no matter how good coverage was). Money state is unchanged by the pilot: no quote on the game, no taker order, $0 moved. Realized profit remains $2.20 all-time; automated realized $0; fills 0.

## 1. Coverage: how much Lakers flow arrived, and what happened to it

Population: unique RFQs in the arm's funnel and journal stores whose baskets contain at least one leg on LAL@NOP (game leg or player prop leg), traced 22:00Z Dec 31 to 03:30Z Jan 1 (4:00 PM to 9:30 PM CT). 12,881 candidate records in diagnostics.jsonl dedupe to 5,539 unique RFQs; 2,579 of them carry a Lakers game leg (moneyline, spread, or total), the rest touch the game through prop legs. Split by arm state at arrival (first_seen):

| Phase | Arrivals (unique RFQs) | Decided | Fast-abstained | Priced (fair value computed) | Quotes |
|---|---|---|---|---|---|
| A. Pre-kill (22:00Z to 00:23:09Z) | 4,058 | 250 | 3,808 | 247 | 0 |
| B. Killed (00:23:09Z to 01:55:41Z) | 58 | 50 | 7 (+1 ABSTAIN) | 4, all then STOP_KILLED | 0 |
| C. Post-restart (01:55:41Z to 03:30Z) | 1,423 | 69 | 1,354 | 101 | 0 |
| Total | 5,539 | 369 | 5,169 (+1) | 352 | 0 |

Phase B needs one qualification: all 58 arrivals in it landed between 00:24:01Z and 00:59:13Z, while the killed process still journaled intake. From about 01:02Z to the 01:55:41Z restart there was no runner process at all, so the arm recorded nothing for 53 minutes spanning the tip and the game's first 55 minutes. The pilot's own status records document that dead window and the guard's roughly 5-minute killed-recovery loop (each cycle: same result, cancel_pending=1, unresolved exposure $0.9975, exit). The funnel trace is blind inside the dead window by construction, because the harness reads the arm's stores.

Dominant stop reasons, by phase (unique RFQs):

- Phase A: FV_MISSING 3,598 (88.7% of arrivals), ESPN_SNAPSHOT_STALE 197, STALE_INPUT 106, PER_QUOTE_CAP 48, TIMING 33, SAME_GAME 25, QUANTITY_OUT_OF_RANGE 20, OUT_OF_BAND 20, BOOK_COUNT 10, SLATE 1.
- Phase B: FV_MISSING 48, STOP_KILLED 9, BOOK_COUNT 1.
- Phase C: FV_MISSING 1,315 (92.4%), TIMING 36, SAME_GAME 36, QUANTITY_OUT_OF_RANGE 28, ESPN_SNAPSHOT_STALE 7, BOOK_COUNT 1.

Two grain limits in the artifacts: the pilot trace starts at screened candidates, so the slate's intake-level shed and eviction counts (Step 1's subject) have no per-game split in these artifacts; and duplicate candidate records across repeated trace runs mean any count taken from the raw file without deduping by RFQ id overstates flow (this post mortem dedupes throughout).

## 2. Leg priceability for this game, and the Dec 29 comparison

Tape coverage verdict (coverage.json, checked 00:33:29Z, pre-tip): covered = true. 5,905 tape rows for the event, 1,628 distinct market keys, 220 full-game game-leg keys. Worst freshest quote age across all keys 991.4s; worst among game legs 628.1s; the bound is 1,800s and zero keys sat beyond it. The moneyline carried 11 books on the NO side and 10 on the YES side.

Decision-leg records (34,259 leg records slate-wide; 7,799 of them Lakers legs): every recorded Lakers leg carried a consensus probability (p_cons_yes present on 7,799 of 7,799). Price sources for Lakers legs: direct_2book 5,439 (69.7%), lastknown_tape 1,432 (18.4%), source unlabeled 838 (10.7%), direct_1book_corroborated 74, midpoint_bracket 16. Moneyline legs alone (4,899): median 20 books, zero legs with zero books, oldest-book age median 460s and max 1,800s (at the bound, never beyond). Across all Lakers legs the median book count is 8, and 3.1% of legs (props) show zero books while still carrying a consensus price.

FV_MISSING is still the headline reason (4,961 of 5,539 unique touching RFQs, 89.6%), but its location moved. Attributing it from the emitted leg records: in zero of the 4,961 was the Lakers leg the one missing a consensus price; in 1,415 a partner leg in the basket demonstrably lacked one; in the remaining 3,546 the emitted leg records show no leg missing a price, so the fast screen's failing input is not identifiable from the trace (a harness gap, section 5). Slate-wide, 33.8% of all leg records lack a consensus price, so partner-leg absence is plentiful; the Lakers leg was never the hole tonight.

**Dec 29 comparison verdict: different failure.** On Dec 29 (HOU@LAL focused run, postmortem in ~/memory/topics/beezy-maker-rfq-dec29-30.md) the game's own legs were never priceable: in 61 of 64 FV_MISSING Lakers baskets a game leg had a consensus probability but zero books and no price source, the freshest quotes the runner could see were about 3,100s old against the 1,800s bound, no Lakers basket ever reached the margin test, and the root cause was the witness follower running about 64 minutes behind the stream. Tonight none of that held: the tape verdict was covered, game-leg quotes were at most 628s old, moneylines carried a median of 20 books, every recorded Lakers leg was priced, and 352 Lakers-touching baskets reached pricing, 48 of them all the way to the cap stage. FV_MISSING kept the same reason code but changed its meaning: on Dec 29 it meant "this game's legs are invisible"; tonight it means "some other leg in the basket is."

## 3. The send, and Lakers flow at the cap stage

The night's only send was not a Lakers basket. kill_forensics.json is explicit (lakers_game_involved: false): a 2-leg cross-game combo, MIA@OKC and NYK@PHX moneylines, NO at 0.69, $1.00 target cost, decided 00:21:16Z (about 39 minutes before the Lakers tip), POST returned 201 at 00:23:10Z, read-back showed 3.07 contracts against the 1.43 bound, DELETE returned 200 one second later, and the integrity halt tripped in the same second. Worst case was $2.1413, inside the $5 canary; the canary's reserve-match condition is what failed (predicted 1.43 contracts, venue 3.07). Zero executions.

Lakers-touching candidates did reach the cap stage: 48 unique baskets, all in Phase A (pre-kill), all priced, with fair NO values from 0.66 to 0.90 and quote prices from 0.64 to 0.88. Every one stopped at S2_ABSTAIN_PER_QUOTE_CAP, the $5 canary bound. Their Lakers legs were real, priced markets: the moneyline (direct_2book), full-game spreads (direct_2book, midpoint bracket, 1-book corroborated, last-known), a first-half spread (last-known), and one player 3-point prop leg (Quentin Grimes, direct_2book), which is direct evidence that at least some prop legs priced tonight. These 48 are the game's would-be quotes at the $25 standing bound, subject to the send-path guards that were never exercised for them.

Post-restart, no Lakers-touching candidate reached the cap stage at all. The 101 priced Phase C candidates stopped at TIMING (36), SAME_GAME (36), or QUANTITY_OUT_OF_RANGE (27), plus one FV_MISSING and one BOOK_COUNT. Every Lakers leg in the priced TIMING group carries game_status "in": the timing guard refuses these baskets once the game is live. As configured, a post-tip restart cannot produce a quote on that game.

## 4. The $5 taker test, exactly as recorded

Terms (taker_test.py, Luc's Dec 29 terms): one order, $5 max, YES ask in the 29c to 37c band (about +170 to +240) on a market of this game, funded from Kalshi shard 3 ($25), known addresses only, stop rather than chase if the band is empty. The diagnostics log holds three attempts; no order was placed in any of them.

1. **00:38:35Z, dry run: STOPPED_ERROR in 14 seconds.** "TypeError: BrokerClient.report() takes from 4 to 5 positional arguments but 6 were given." It died on a broker-call signature mismatch before reading any market. This is the only record in taker_test.json.
2. **00:38:59Z, dry run: STOPPED_BAND_EMPTY.** Balances read fine (shard 3 = $25.00, funding gate passed). It checked the totals event only (KXNBATOTAL-26DEC31LALNOP, 29 markets): no YES ask in 29c..37c; stopped rather than chase.
3. **01:02:34Z, live (dry_run = false): STOPPED_BAND_EMPTY.** Just after the tip, it swept all seven known series for the game (game 2 markets, spread 33, total 29, team total 38, first-half spread 19, first-half total 19, first-half game 3; 143 markets total), in_band_candidates empty: no market on the game with a YES ask in 29c..37c; stopped rather than chase. Had a candidate existed, this attempt would have placed the order.

What the artifacts cannot say: whether a price in the band existed at any other moment of the game. The test took snapshots at 00:38Z (totals only, pre-tip) and 01:02Z (full sweep, just after tip) and did not monitor continuously, so a band price appearing later in the game would not appear in these records. One artifact defect matters here: taker_test.json contains only attempt 1, because the early-return outcomes (band empty, funding gate) emit to diagnostics.jsonl but never write the file. Anyone reading the standalone file alone would conclude the test only ever errored; the live attempt exists only in the diagnostics log. Attempt 2's record shape (totals-only fields) also does not match the shipped taker_test.py, which sweeps all seven series; the artifacts do not say which variant ran attempt 2.

## 5. Harness verdict

The harness ran as specified in its main lines. pilot.py is parameterized by the single GAME_ID variable against a game registry (date, teams, ESPN event id 401910232, Kalshi event and ticker stem, BestBook event key), is read-only against the arm's stores, and produced the ordered grain: per-candidate records with arrival and receive timestamps, venue age at arrival, intake-to-eval time, decision latency, exact reason codes, and quote joins; per-leg records (34,259) with ticker, side, game key, consensus price, price source, book count, oldest and newest book ages, anchor and witness fields, freshness rule, and prop refusal fields; a coverage subcommand that judges every tape key for the event against the 1,800s bound; arm status snapshots; and self-written event records for the kill, the recovery loop, and the restart. The taker test is a separate, explicitly invoked step carrying the Dec 29 terms in code.

Defects and gaps to fix before the next game's run:

1. **taker_test.json is stale by construction** (section 4): early-return outcomes never write it. The file should be written on every exit path, or struck as an artifact and read only from diagnostics.
2. **The first taker attempt died on an unexercised code path** (broker report signature). The broker wrapper should be smoke-tested before the game window, not during it.
3. **FV_MISSING is not attributable at screen grain.** In 3,546 of 4,961 FV_MISSING candidates, the emitted leg records show no leg missing a price; the fast screen's failing leg and missing input are not journaled into the trace. Next run needs the screen-stage leg verdict (which leg, which input) emitted per candidate.
4. **Dead-arm blindness.** The trace reads the arm's stores, so a dead arm produces a silent funnel (01:02Z to 01:55Z here). Only the harness's own status records mark the gap; there is no venue-side arrival count for the dead window.
5. **Coverage verdict instability.** The first coverage run (00:32:14Z) returned covered = false with a worst freshest age of 4,615.2s; a second run 79 seconds later returned covered = true with 628.1s. The subcommand reads a 150 MB byte tail of the tape file, so the verdict depends on where the cut lands. Both verdicts sit in the log unflagged. Next run: read a time-bounded slice and mark superseded verdicts.
6. **Duplicate leg rows.** Several cap-stage baskets list the same Lakers ticker twice in one basket's leg records. The artifacts do not establish whether the venue basket genuinely repeats the leg or the decision record duplicates it; worth a traced check before the grain is trusted for leg counting.
7. **Cross-run re-emission.** Repeated trace runs re-emit candidates (12,881 records, 5,539 unique RFQs). The per-run funnel summaries are internally consistent, but the raw file invites double counting; a dedupe note or an upsert key belongs in the harness.

## 6. Reconciliation with the slate-wide view (settling measurement, Steps 1 and 2c)

Agreement: zero quotes on Lakers-touching flow in both views; the slate's only send was the MIA@OKC + NYK@PHX combo with no Lakers leg; FV_MISSING dominates both views; pricing flow concentrated late in the pre-midnight hours, peaking in the 00:00Z hour (pilot priced-by-arrival-hour: 22:00Z 56, 23:00Z 66, 00:00Z 129, of 352 total).

Difference, and why it is definitional rather than contradictory: Step 2c counts 86 pricing-reached decisions slate-wide in 20:00Z to 01:00Z, 81 of them in the 00:00Z hour, all cross-game game-leg combos of LAL@NOP, MIA@OKC, NYK@PHX. The pilot counts 210 unique Lakers-touching candidates with a fair value in that same window (352 across its full trace). The pilot's "priced" is broader on three documented dimensions: it counts a fair value present on either the decision record or the funnel row (including screen-stage pricing the gate scorer does not count as reaching candidate pricing); its population is any basket containing a Lakers leg, prop legs included, where the scorer's 86 are game-leg combos; and it stamps by arrival time where the scorer renders by decision time, which, on a night when candidate receipt-to-decision p95 measured about 299 seconds (Step 1), shifts flow across the hour boundary and flattens the pilot's concentration relative to the scorer's. The residual gap beyond those three dimensions is not fully resolvable from the artifacts. On outcomes the two views are identical: of everything either count includes, exactly one basket became a send, and it contained no Lakers leg.

## 7. What this game proves, and what it does not

It proves:

- The tape-coverage failure that zeroed the Dec 29 Lakers run is fixed for a marquee game: this game's legs were covered, fresh (worst game-leg quote 628s against an 1,800s bound), and priced all night.
- Lakers-touching flow can travel the whole funnel to the cap stage: 352 baskets priced, 48 reached the cap. The path from arrival to would-be quote is exercised end to end except the send itself.
- The $5 canary cap, not pricing and not coverage, was the binding stop for this game's best baskets before the kill.
- As configured, S2 cannot quote a game that is already live: after the restart, every priced candidate on this game died at the timing guard (or same-game / quantity), so a post-tip restart yields zero possible quotes on that game regardless of coverage.
- The kill cost the game its only quotable window: all 48 cap-stage baskets arrived before 00:23:09Z, and the arm was dead from then until 01:55:41Z, 55 minutes after the tip.

It does not prove:

- That any Lakers basket would have filled. No quote on the game was ever sent; fills remain unobserved anywhere in S2 (0 all-time).
- That the 48 cap abstains would have sent cleanly at the $25 bound. Send freshness, venue survival, and the read-back were never exercised for them, and the one send that did happen that night breached its (old) bound.
- Anything about prop-leg pricing at scale. Individual prop legs priced (the Grimes 3-point leg reached the cap inside a basket), but prop-carrying baskets still died overwhelmingly at FV_MISSING through partner legs, and the screen-stage attribution gap (section 5) hides which input failed in most of them.
- That coverage holds for a non-marquee game or at full-slate peak. This is one game, deliberately chosen; Step 1's slate-wide shed (72.51%) and eviction (86.86%) numbers stand untouched by it.

## Sources

- ~/workspace/beezy/single-game-pilot/runs/nba-2026-12-31-LAL-NOP/coverage.json (checked 00:33:29Z)
- ~/workspace/beezy/single-game-pilot/runs/nba-2026-12-31-LAL-NOP/diagnostics.jsonl (47,165 records; counts here deduped by RFQ id)
- ~/workspace/beezy/single-game-pilot/runs/nba-2026-12-31-LAL-NOP/taker_test.json and the three taker_test records in diagnostics.jsonl
- ~/workspace/beezy/single-game-pilot/runs/nba-2026-12-31-LAL-NOP/kill_forensics.json
- ~/workspace/beezy/single-game-pilot/pilot.py and taker_test.py
- ~/workspace/beezy/OPS-226-READBACK-BREACH-DIAGNOSIS-2026-12-31.md; ~/workspace/beezy/OPS-226-STEP0-RESTART-2026-12-31.md; ~/workspace/beezy/S2-FUNNEL-FIX-2026-12-31.md; ~/workspace/beezy/OPS-226-STEP1-PLUMBING-AUDIT-2026-12-31.md; ~/workspace/beezy/OPS-226-STEP2C-BAND-REPLAY-2027-01-01.md
- Dec 29 baseline: ~/memory/topics/beezy-maker-rfq-dec29-30.md (HOU@LAL focused run and holistic Lakers slice)
