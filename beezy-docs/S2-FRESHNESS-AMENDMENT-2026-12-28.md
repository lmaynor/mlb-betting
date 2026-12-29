# S2 send-freshness guard re-scoped to snapshot data age at send

**Date:** Dec 28, 2026 (work completed Dec 28, 2026, ~10:40 PM CT)
**Authority:** Luc's explicit decision, Dec 28, 2026, 10:20 PM CT ("Re-scope the guard to snapshot age at send, keep it tight")
**Arm:** OPS-226 S2 only. OPS-223 (control) and OPS-225 (S1) untouched.
**Code:** branch beezy-ops/ops-223-mak02-nearfair-participation-live, commit 8781c909 (pushed via the Git Data API, SHA recreated identically, ref read back). Package beezy-ops/mak02-participation: s2_config.py, s2_engine.py, s2_runner.py (comment only), tests/test_s2_freshness_confirm.py.

## Outcome in plain words

S2 has sent zero quotes in its life because its send-freshness guard measured the wrong thing: the time between assembling the pricing snapshot and transmitting the quote, bounded at 250 ms, when the engine's own decide, persist, and reserve path takes 289 ms to 2.2 s. The guard passed 0 of the 15 quote intents that ever reached it. As of tonight the guard measures the age of the data the quote was priced from, at the moment of transmission, bounded at 500 seconds. Every other S2 term is exactly as frozen. The fix is live on ops-226-runner.

## Old semantics

- `SNAPSHOT_TO_TRANSMISSION_MAX_MS = 250.0` (s2_config.py), enforced twice: in `S2Engine.process_rfq` at the send boundary and again in `S2TransportGuard.send_quote`.
- The measured quantity was `send_time - snapshot_ts`, where `snapshot_ts` is a wall-clock stamp taken in s2_runner at handler entry, when the pricing snapshot is assembled. It is our own compute and bookkeeping latency, not the age of any market data.
- Lifetime record (journal, ~/workspace/beezy/mak02-participation-s2/journal.sqlite3): 15 quote intents, 15 `s2_send_freshness_aborted`, 0 `s2_send_freshness_ok`, 0 quotes sent. Post-Dec-26-fix latencies 288.71 ms to 2,205.45 ms; every one over the bound. Diagnosis: S2-NO-QUOTE-TRACE-2026-12-27.md.

## New semantics

At the moment of transmission, the guard computes the age of the pricing snapshot's data:

- Each leg reaching the engine carries `source_ts`. On the quote path this is the leg's conservative stamp from `S2Runner._qualify_constituents`: the tape row field `t` of that leg's OLDEST qualifying constituent price. Per gate-audit row 31, tape `t` is the WITNESS RECEIVE TIME (when our BestBook witness received the price), not the book's own quote time. The book-side fields (`quote_ts`, `book_ts`) exist on tape rows but nothing in mak02-participation reads them, and a price's book-side age is everywhere at least its receive age, so no tighter honest stamp is available to this guard. The measurement is named for what it is everywhere it appears: snapshot data age, from witness receive stamps.
- The snapshot's data stamp is `snapshot_data_ts = max(leg.source_ts)` over the quote's legs: the newest of the legs' oldest-constituent receive stamps. Its age at send is `send_time - snapshot_data_ts`.
- The guard aborts the send when that age exceeds **500.0 s** (`SNAPSHOT_DATA_MAX_AGE_S`), when it is negative or non-finite, or when the quote carries no leg stamps (fail-closed). The abort reason name is unchanged: `S2_SEND_FRESHNESS_ABORTED`, with journal detail `snapshot_data_age_<age>s` (or `snapshot_data_age_unknown`).
- Enforcement is in both places the old guard sat: `S2Engine.process_rfq` (prong order: quotes stop, then snapshot data age, then the per-leg age prong) and `S2TransportGuard.send_quote` (which derives the same stamp from the constituent timestamps it already receives; the `snapshot_ts` argument is still accepted and forwarded but is no longer a freshness input).
- The per-leg staleness prong is unchanged: every leg's own stamp must be at most 600 s old at send (`MAX_LEG_STALENESS_S`). The two guards are distinct: the per-leg prong catches one dead leg; the snapshot-age prong catches the whole board going quiet (every leg's oldest constituent old at once) 100 s earlier.
- Every send decision now journals the measurement: `s2_send_freshness_ok` and `s2_send_freshness_aborted` events carry `snapshot_data_ts`, `snapshot_data_age_s`, and `snapshot_data_max_age_s`, alongside the existing `decision_to_send_ms` and `oldest_constituent_age_s`. The Jan 20 read can audit the new measure from tonight forward.

## The bound and its evidence

Measured from the live journal (read-only, Dec 28, 2026) over the only population that can ever reach this guard, the 15 historical quote intents. My reconstruction of both candidate measures from the journaled legs matches the journaled `oldest_constituent_age_s` to the centisecond on all 15.

- Age of the stalest leg's stamp at send (min over legs): 217.1 s min, 468.6 median, 599.1 max. Unusable as the snapshot measure: it is already what the per-leg 600 s prong bounds, and any bound below ~600 s on it strangles observed normal flow (a 300 s bound would have aborted 13 of the 15).
- Age of the snapshot data stamp at send (max over legs, the adopted measure): **135.2 s min, 226.2 p25, 287.8 median, 400.2 p75, 440.8 p90, 450.5 max** (n = 15).
- The broader Dec 27 flow (86,790 decisions with at least two stamped legs) is not the send population and is not used for the bound: it is dominated by baskets that died at book count or the decide-time staleness check, with ages in the thousands of seconds.
- Bound choice: 500.0 s is the tightest round bound that (a) passes all 15 observed sends, with 49.5 s (11%) headroom over the observed maximum; (b) is strictly tighter than the 600 s per-leg cap, so the guard is a real second guard and not a duplicate; (c) still aborts decisively on a genuinely stalled feed: during the Dec 28 witness outage the same measure on live flow ran to ~84,000-95,000 s. A tighter bound (e.g. 480 s) was rejected: with n = 15 the observed maximum is a weak tail estimate, and a bound set inside sampling noise of the maximum would recreate the original defect, a guard that strangles normal flow, in a new unit.
- Stated plainly, per the guard's limits: no data timestamp the tape carries supports a tight bound in seconds for this flow. The prices S2 quotes from are prop-heavy baskets whose freshest received constituent is normally 2 to 8 minutes old at send. 500 s is tight relative to that reality, not to an imagined one.

## What did not change

- Every other frozen S2 term: $500 envelope, $25 per-quote cap, $200 concurrent, $100 per game, -$50 daily stop, -$100 intraday brake, 10 fills/day, primary band 0.603-0.90, window 10-840 min, 10 s TTL, quotes stop Jan 17, 2027.
- The 180 s ESPN snapshot-age abstain (gates 32/43, landed earlier tonight) and the 600 s per-leg staleness checks at decide and send.
- OPS-223's six frozen files are byte-identical (git diff empty; manifest.py verify = True). No manifest re-freeze was needed: nothing the OPS-223 manifest covers changed, and this amendment touches no OPS-223 code path (S2TransportGuard is S2-only; the control's mention of it is a comment in runner.py).

## Tests

- New traced cases in tests/test_s2_freshness_confirm.py, all through the real send path with a recording transport:
  - A quote assembled 5 s before send (the old guard's certain abort) with a newest leg stamp 120 s old SENDS; the ok event journals snapshot_data_age_s = 120 and the 500 s bound.
  - A quote whose legs are stamped 550 s and 580 s (each inside the 600 s leg bound, so only the new prong can fire) with zero assembly latency ABORTS before the transport call: zero sends, quote UNSENT, reservation released, abort event detail `snapshot_data_age_550.000s`.
  - Transport-guard unit cases: stale snapshot data raises S2SendFreshnessError with the base transport uncalled; an hour-old assembly stamp with fresh constituents passes; empty constituent timestamps raise.
  - The pre-existing leg-crossing-600 s test passes unchanged (its abort now provably comes from the leg prong).
  - The old test encoding the 250 ms semantics (test_snapshot_latency_over_250ms_at_send_aborts_unsent) was deleted; it tested the amended-away behavior.
- Full package suite: 424 passed (baseline 420 before the change; +5 new tests, -1 deleted old-semantics test). The gates 32/43 tests are inside that count and pass (targeted re-run of both files: 15 passed).
- Code was written by agy from a written brief (OPS-226-S2-FRESHNESS-AMENDMENT-BRIEF-2026-12-28.md) and reviewed line by line before landing.

## Live deployment verification

- ops-226-runner restarted onto commit 8781c909 at Dec 29, 2026, 04:38:49 UTC (new MainPID 17470; process cwd is the package tree carrying the amended code). Pre-restart state was clean: armed, not killed, all 15 journal quotes in `unsent`, nothing resting at the venue.
- Post-restart: runner_status.json mode "armed", killed false, probe_pending false; decisions advancing (582,998 before restart to 583,377 within ~3 minutes); journal decision and espn_snapshot events flowing at 04:41 UTC; zero tracebacks or exceptions in the service journal since the restart (the error log shows only the pre-existing Kalshi stream keepalive reconnects).
- No basket reached the send path during the verification window, so no live `s2_send_freshness_*` event exists yet under the new semantics. Tape coverage is still recovering tonight (the witness is folding its backlog), which is why quote intents are not occurring. **The send-path proof is the traced test set above, not a live send.** The first live quote intent will journal the new fields and is the remaining live proof, expected once coverage recovers and a basket passes every gate.

## Records

- This note; the OPS-226 registry row step note in WORKSTREAMS.md; gate-audit-map row 15 (send path: transport guard freshness) updated on the docs branch to the new semantics, superseding its Dec 26 "250 ms assembly-to-transmission" claim for S2 (the control's row 42 is unchanged and still corrupt as recorded; it was not in scope).
- Gate-audit row 31's open settling test (replay with quote_ts in place of t) is unaffected and still open; this amendment does not claim quote-age measurement anywhere.
