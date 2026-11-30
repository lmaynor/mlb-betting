# MAK-02 latency fix build — Nov 26, 2026

**Branch:** feat/mak-02-gate-relaxation, one new commit on top of 576b855 (the live gate-relaxation release). Not pushed, no PR. The running live quoter was not touched.
**Files:** mlb/execution/kalshi/rfq_fill_test.py, scripts/kalshi_rfq_fill_test.py, tests/test_rfq_fill_test.py.

## Why

On Nov 26 the live quoter submitted 10 quotes: 8 failed HTTP 409 `rfq_closed`, 2 failed HTTP 400 `insufficient_balance`. The balance failure is solved separately (per-shard cash; $25 moved to the combo shard) and needed no code. The 409s are this build. Per Kalshi's RFQ guide, `rfq_closed` means the RFQ was deleted, expired, or already executed, and an open RFQ auto-closes only about 3 hours after creation — so the 409s are overwhelmingly requesters deleting their RFQs (app users editing or abandoning parlay slips; each edit spawns a fresh RFQ) while our quoter was still working through its serial evaluation queue.

## What the wire carries (creation time)

The RFQ payload carries **`created_ts` as an ISO-8601 UTC string** (for example `2026-11-26T03:58:52.036152Z`) on **both** sources: the `rfq_created` websocket payload and the REST RFQ object. Verified directly on the production tape (GCS chunks 035906_00001 and 000004_02061, spanning both recorder segments): present on 60 of 60 sampled RFQ payloads, in the raw payload and hoisted at record level. Receipt-minus-created on the recorder's partition ran about 0.5 to 4 seconds, so the field is fresh enough to order and measure by. `rfq_created_ts()` in the quoter module parses it (ISO string; a numeric epoch is also accepted defensively) and returns None on absence or garbage — never epoch 0.

## What was built

1. **Deleted-set pruning.** `FillTestQuoter` now keeps an in-memory set of RFQ ids learned from `rfq_deleted` stream events (noted in `on_rfq_deleted`, which previously only expired our own quotes). Two checks:
   - Before pricing: a created RFQ whose id is in the set is skipped with reason **REJ_RFQ_DELETED** (logged as an EVALUATION record, counted, never priced).
   - Immediately before `create_quote`: the set is re-checked; a deletion that arrived during pricing aborts the submission with outcome SKIPPED, reason **RFQ_DELETED_BEFORE_SUBMIT**, instead of POSTing into a known 409.
   The set is an insertion-ordered dict capped at **DELETED_RFQ_SET_MAX = 50,000 ids, FIFO eviction** (observed flow is ~4–8k RFQs/day in our partition, so the cap covers days of deletions while bounding memory on a multi-day run). An evicted id simply returns to the old behavior: evaluated, and the venue's 409 remains the backstop.
2. **Age telemetry.** Every QUOTED, SUBMIT_ERROR, and RFQ_DELETED_BEFORE_SUBMIT record now logs **`rfq_age_at_submit_sec`** (a fresh clock read at the submit point minus the parsed creation time; null when the payload carried no parseable creation time) and **`rfq_created_ts`** (the parsed epoch, or null). The SUBMIT_ERROR field is a deliberate small extension of the spec: failed submits are the population whose ages matter most, and without it their latency stays unmeasurable. The decision log's existing `ts` remains the quoter's local receipt/processing anchor.
3. **Newest-first intake.** The one place the intake assembles a batch — the runner's REST poll loop in scripts/kalshi_rfq_fill_test.py — now dispatches `sort_rfqs_newest_first(...)`: descending creation time, unknown-age RFQs last in original relative order (stable sort). The websocket path dispatches serially per message and has no batch to reorder; the intake loop and stream handling are otherwise unchanged.

## Invariants kept

- Pruning applies in both sizing modes (kelly and caps_only_test): a known-deleted RFQ is never submitted to, regardless of mode. Kelly-mode gate order, reasons, and outcomes are otherwise unchanged; the new records/fields are additive.
- All existing gates, caps, and the live-game blocker are untouched. Fail-closed throughout: if the deleted set or the creation timestamp is unavailable for an RFQ, it is evaluated and submitted exactly as before, with the venue's `rfq_closed` as the backstop.

## The replay question: how many of the 8 rfq_closed submissions were deletions we had already received?

**This cannot be answered from the available data, and no estimate is offered.** Two structural reasons, both verified:

- The recorder tape is a different delivery partition. Kalshi partitions RFQ delivery across the account's concurrent sessions (verified Nov 26: zero id overlap between the quoter's 1,043 evaluated ids and the tape). Re-checked for this build: none of the 10 submitted RFQ ids appears in the sampled evening tape chunks spanning the submission window (23:31Z–01:10Z), and the tape records only `run` / `rfq` / `followup` kinds — it does not record `rfq_deleted` events at all.
- The quoter's own decision log never recorded deletion receipts for RFQs it had not quoted (pre-fix `on_rfq_deleted` wrote no decision record), so there is no record of whether, or when, those 8 deletions reached us.

That observability gap is exactly what items 1–2 close going forward: from this build on, REJ_RFQ_DELETED and RFQ_DELETED_BEFORE_SUBMIT counts plus `rfq_age_at_submit_sec` on every submit make the split measurable live.

## Tests

- New targeted tests (6) in tests/test_rfq_fill_test.py: deleted id skipped before pricing (pricer call count stays 0; a non-deleted control still quotes); deletion delivered during pricing aborts the submit (no POST, no committed exposure, abort record carries the age); QUOTED records carry `rfq_age_at_submit_sec` (42.0s on a fixed clock) and null when the payload has no creation time; `rfq_created_ts` parsing (ISO, numeric, garbage, missing); newest-first ordering with unknown ages last and stable; deleted-set FIFO bound (cap 3 via monkeypatch: oldest evicted and evaluated again, newest still pruned).
- tests/test_rfq_fill_test.py: **31 passed** (25 pre-existing + 6 new).
- Full repo suite: **5,650 passed, 2 skipped, 0 failed** in 572s (CI venv ~/workspace/mod04d-fix/ci-venv; log /tmp/full_suite_latencyfix.log). Baseline at 576b855 was 5,644 passed / 2 skipped; the +6 is exactly the new tests.
