# BestBook direct pull vs witness tape, live: NYK@PHX, Jan 1, 2027

## Bottom line

On a live game, pulling BestBook directly gave the runner nothing the tape path does not already have. At matched instants in the late fourth quarter and overtime, the freshest moneyline quote was a median of 2.3 seconds old by direct pull and 4.3 seconds old in the tape state; spread was 4.8 vs 8.6 seconds; the total was 70.8 vs 65.2 seconds, the medians in both paths dragged by alternate lines the books stop updating late in a game. Direct pull was materially fresher (over 30 seconds) in almost no matched pair, and the tape was materially fresher in about a quarter of pairs. BestBook itself re-publishes this game's prices every few seconds during live play (a median of 3 to 9 seconds between value changes per active price, thousands of changes per minute across the board), and both paths reflect that cadence almost immediately, because the REST board and the stream are the same feed.

So the factual basis of the live-game block is not changed by transport. The 193 to 407 second witness medians in tonight's earlier measurements were taken on pre-game and RFQ combo-leg populations across the slate, a different population from a live game's main markets. On the population measured here, both paths sit in single-digit seconds for moneyline and spread, far inside the 600 second staleness bound. What this test does not show is that direct pull freshens the legs S2 actually prices (combo and prop legs, mostly pre-game); it shows the opposite assumption, that the tape path was the stale one, is false for a live game's main markets.

## Method

Game: NYK@PHX (BestBook event nba:2026-12-31-NYK-PHX, tipped 02:10:39Z, still live at 04:54:09Z, a long game with overtime). Direct side: production's REST route, GET /v2/events/{id}/lines with the production key (Secret Manager, env only), polled continuously. Tape side: the v2 stream tail (bestbook_stream2.jsonl, recv_t-stamped) that the Rust witness follows, reconstructed into per-price state for this event, read every ~12 seconds. Age formula identical on both sides: read instant minus the freshest book stamp (book_ts, else since) per line; per-market figures are medians across that market's full-game lines. Material difference: over 30 seconds on the per-market median age.

Two measurement losses, stated plainly. A VM replacement at about 04:02Z destroyed the first sampling window (03:43 to 03:55Z, run in /tmp); two snapshot rows from it survive in the session record and are cited below. The first post-restart tape reader followed a rolled stream segment into deletion and froze (its state aged in exact lockstep with the clock); it was replaced by a roll-resilient reader at 04:34Z. The production witness follows segment rolls natively (its position file advanced through the roll), so the freeze was an artifact of this lane's reader, not of the tape path; all frozen-reader snapshots were excluded. The surviving paired windows are 04:03:38 to 04:38:37Z (direct, 1,004 polls) and 04:34 to 04:59Z (44 matched tape pairs), plus the closing direct window to 05:00Z.

## Direct pull: sustained cadence and cost

Target cadence 1.5s; sustained median inter-poll gap 2.01s (p90 2.71s, max 9.29s), bounded by the response time of the full lines payload (median round trip 1.88s for 2,444 lines, about 14,000 prices). Across all runs tonight, roughly 1,900 polls: zero errors, zero HTTP 429, zero throttling of any kind, consistent with Luc's statement that we have no rate limiting with BestBook. The full-board REST poll is heavy (about 1.9s of transfer and parse per call); a decision-time pull for a single event's lines is the same call that was measured here.

## Newest-quote ages, direct pull (full game, freshest book per line)

Window 04:03:38 to 04:38:37Z, 1,004 polls (third quarter through late fourth):

| Market | Median age of per-line median | Freshest line, median | Share of polls with median age at most 10s / 30s / 60s |
|---|---|---|---|
| Moneyline | 1.3s | 1.3s | 100% / 100% / 100% |
| Spread (all lines) | 2.1s | 0.9s | 99% / 100% / 100% |
| Total (all lines) | 67.4s | 0.9s | 7% / 24% / 46% |

The total's median is a tail effect: the board carries about 265 alternate total lines and the books stop updating most of them late in the game (median p90 across lines 887s), while the active total lines sit at about a second old. The same tail shape appears identically in the tape state, so it is a property of the board, not of either path.

## Matched pairs, tape vs direct (44 instants, 04:34 to 04:59Z)

| Market | Tape median age | Direct median age | Direct fresher by >30s | Tape fresher by >30s | Within 30s |
|---|---|---|---|---|---|
| Moneyline | 4.3s | 2.3s | 0 | 12 | 32 |
| Spread | 8.6s | 4.8s | 1 | 12 | 31 |
| Total | 65.2s | 70.8s | 3 | 13 | 28 |

The tape's edge in a quarter of pairs is what a push stream should do against a 2 second poll: changes land in the stream between REST polls. Early-window spot check from the lost first run, same pattern: at 03:45:18Z the tape state read moneyline 0.6s, spread median 7.6s, total median 25.8s, against direct snapshots at 03:43:54Z and 03:43:59Z of moneyline 1.7 to 2.0s, spread median 2.3 to 2.4s, total median 19.3 to 24.0s.

## BestBook's own live update cadence (direct change log, 35 minutes)

Value changes (prob or american actually moved) per minute across this game's board: totals about 5,060/min, spreads about 3,770/min, team totals about 3,112/min, player points about 2,290/min, with every prop family in the hundreds to thousands per minute. Median interval between value changes for a single active price: totals 3.3s, spreads 4.2s, moneyline 8.8s (p90 about 60s). Stamp-only refreshes (same price, new since/book_ts) add roughly another 40 to 90 percent on top, varying by market. During live play the source is not the bottleneck for main markets by two orders of magnitude against the witness medians quoted earlier tonight.

## What this settles and what it does not

Settled, for this game: (1) BestBook publishes live-game prices at second-scale cadence. (2) The tape path delivers that cadence to a reader within seconds on moneyline and spread; it is not running minutes behind on a live game's main markets. (3) Direct REST polling at the fastest sustainable cadence (about 2s, payload-bound) matches the tape, it does not beat it. (4) No rate limiting or throttling was encountered at sustained maximum polling.

Not settled: (1) One game, and a marquee one (close throughout, overtime); a low-attention live game's cadence may be slower at the source. (2) Nothing here measures the pre-game combo and prop legs the runner actually prices, where tonight's 193 to 407 second medians were recorded; those legs' staleness is a source-cadence and population question, and this test's transport comparison does not reach it. (3) The runner's own read of the witness state (as opposed to the stream the witness follows) was not separately timed; the witness position and freshness sidecar were current through the window, but a runner-side read lag, if any exists, sits downstream of everything measured here.

Raw logs: ~/workspace/beezy/bb-direct-live/ (snapshots.jsonl, changes.jsonl, tape2_snapshots.jsonl, poller scripts).
