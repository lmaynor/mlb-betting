# OPS-226 core diagnosis — 2027-01-01

Plain language first. The two journal numbers that disagreed are not measuring
the same thing, and the production one is the small one. The 0.0076 ms figure
is the actual journal enqueue: handing a record to the journal's writer thread.
Measured again today on the exact journal configuration production runs, it is
p95 0.004 ms with every record written and none lost, so Astra's settling
standard for the production journal (enqueue p95 at or under 10 ms, no lost
records, reconciliation unchanged) is already met, by a factor of roughly
2,500. The 101–172 ms figure is not an enqueue at all. It is a wall-clock span
in the shadow core that brackets the whole commit tail (an ESPN snapshot event,
two journal reads, a CLV store write, and the funnel finish) and, in the replay
environment, mostly measured the core's main process waiting to be scheduled on
an oversubscribed box. The same inflation appears in every other main-process
span in those runs. There is no production journal defect here. What does need
fixing is the mislabeled budget line itself, because a gate reading "journal
enqueue FAIL" from that span would be a corrupted gate.

On the core assembly loop: the time sits in leg building. Pricing math is
sub-millisecond to ~1.4 ms at the median. The expensive frames are the ones
whose legs touch tickers the snapshot has not joined yet; first-touch join
resolution is the tail (p95 104–128 ms, worst ~420 ms on a warm tape, seconds
cold). Everything else in assembly is small change. Two asymmetries worth
naming: the shadow core writes its funnel singles synchronously where
production enqueues them, and the shadow core rebuilds its component index
from the journal on every assembled frame (measured immaterial today, latent
as quote counts grow). Diagnosis only: no live code was changed, nothing was
restarted, the live arm was not touched. Money state unchanged (realized
$2.20, automated $0, fills 0).

---

## Subject 1 — the journal discrepancy, reconciled

### What the 0.0076 ms measures (the WS2 harness number)

`AsyncEventJournal._enqueue_record` (`journal_async.py:323–335`): the time to
`put_nowait` one funnel record op onto the journal's single-writer queue,
taken around the call with `perf_counter`, kept in the journal's own latency
deque. The WS2 replay measured this over 10,692 record ops: p95 0.0076 ms,
10,692 enqueued, 10,692 written, 0 fallbacks, conservation discrepancy 0.

Production runs exactly this operation. `s2_runner.py:4221` builds the
production journal as `AsyncEventJournal(async_events=True,
async_records=True)`, so every funnel claim and outcome on the live decision
path goes through `_enqueue_record`.

**Reproduction today** (scratch driver, production-configured journal, 407
recorded RFQ ids, claim + outcome each): 814 ops enqueued, 814 written,
0 fallbacks, flush clean; enqueue latency p50 0.002 ms, **p95 0.003–0.004 ms**,
max 3.0 ms. The funnel store's own async wrapper (`FunnelWriter._enqueue`,
`funnel.py:543`, same `put_nowait` shape) measured p50 0.005 ms in both
driver runs. Three independent measurements of the enqueue operation agree:
0.0076, 0.004, 0.005 ms at p95/p50 scale. None is within three orders of
magnitude of 101 ms.

### What the 101–172 ms measures (the replay "Stage 6" number)

`shadow_tools/stage_budgets.py:252` computes Stage 6 as
`t_journal_enqueued − t_committed` from the stage-metric rows written by
`core_runtime._commit_one`. The stamps are at `core_runtime.py:1222`
(`t_committed`, taken immediately after `engine.commit_evaluation` returns)
and `core_runtime.py:1278` (`t_journal_enqueued`, taken after the commit
tail). Between the stamps, in order:

1. `runner._journal_espn_snapshot` — one async `journal.event(...)` enqueue.
2. `runner._check_429` — an attribute read on the transport; ~0.003 ms traced.
3. The CLV block: `journal.quote_for_rfq` (synchronous SQLite read), and when
   a quote row exists `journal.decision_for_rfq` plus
   `clv_store.update_print_send`; otherwise `clv_store.void_print` after the
   block.
4. A second `journal.quote_for_rfq` read.
5. `runner._funnel_finish` — funnel bookkeeping ending in `FunnelWriter`
   enqueues.

Two facts follow from the code alone. First, **no enqueue of the decision
record sits inside this span**: the decision's own journal write
(`record_decision`, synchronous by design) happens inside
`engine.commit_evaluation`, *before* `t_committed` is stamped. The span
contains only an event enqueue, two reads, a CLV write, and funnel enqueues.
Second, the span is exactly 0.00 ms on every early-exit row in every replay
run, because the early-exit path sets both stamps to the same instant
(`core_runtime.py:1363–1364`). A journal enqueue cost could not be zero on
343 of 407 frames and ~100 ms on the rest; a span that brackets real work
only on pool-committed rows behaves exactly like that.

### Traced decomposition (today, in-process, same 407 recorded RFQs)

A scratch driver drove the live worktree's `S2CoreRuntime` over the same
recorded window the evidence replay used (frozen tape, identical ESPN
snapshot, shadow state), with timers wrapped around every sub-call inside
both spans, in serial and in pool+poller configurations. On warm state the
Stage 6 span itself read **p50 0.19–0.23 ms, p95 2.4–3.5 ms**, and the
wrapped sub-calls account for it: ESPN snapshot ~0.02 ms, 429 check
~0.003 ms, `quote_for_rfq` ×2 ~0.03 ms, `void_print` ~0.06–0.08 ms,
`_funnel_finish` ~0.05 ms, enqueues ~0.005 ms each. The commit tail's own
execution is roughly two-tenths of a millisecond per frame.

The replay runs read p50 57–100 ms and p95 102–172 ms on the same span. The
difference is the environment the span was taken in, and the evidence is that
*every* main-process wall-clock span in those runs is stretched the same way:
assembly (Subject 2) read p50 176–236 ms in the replay against p50 3–6 ms
warm in-process; the inflation is uniform across halves of each run and
across runs, and the runs shared the box with all live lanes at load averages
of 2–10 (3.5–5.4 during today's driver runs, which still produced occasional
single-call stalls of 60–70 ms at random call sites — journal reads, CLV
writes, enqueues alike). A wall-clock span across a bundle of synchronous
calls on this box measures main-process scheduling latency under load. That
is a real operational quantity, and if the Rust core is cut over it becomes
production-relevant as commit-tail latency; it is not a journal enqueue
measurement, and it indicts no journal code. No journal record was lost in
any run on either path (WS2: 10,692/10,692, conservation 0; replay runs:
journals reader-clean, conservation exact; today: 814/814, 0 fallbacks).

### Production verdict against Astra's settling standard

- Enqueue p95 ≤ 10 ms on the identified production path: **met**, p95
  0.004 ms today on the production configuration, 0.0076 ms in WS2's live
  replay. 
...[truncated 8297 chars]