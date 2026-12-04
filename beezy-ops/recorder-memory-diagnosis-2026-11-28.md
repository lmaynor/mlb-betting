# Recorder memory diagnosis — 2026-11-28

## Plain-language verdict

The intake queues were never the main memory term, in either iteration. Four
other things eat the 512MB, and they stack:

1. **The previous-day tape finalize that runs at every startup is the acute
   killer.** Before it prices anything, the daemon launches a background task
   that loads *the entire previous day's tape* into RAM as parsed Python
   objects to build the derived Parquet layer. Yesterday's tape is 316.7MB of
   JSONL (Nov 27; Nov 26 was 357.0MB). Measured on a real chunk, parsed
   records expand **5.7×** over the JSONL bytes, so a full day's load is
   roughly **1.8GB of Python objects** — inside a 512MB container. It can
   never finish; it pins the container at the cap within minutes of startup
   and the host swap-thrashes everything else to a standstill. This runs on
   *every* start, in both intake versions, which is why v1 and v2 died the
   same way at the same age.
   Fix: stream the finalize chunk-by-chunk (never accumulate the day), or
   move it off the recorder host into its own job, or drop it from the
   recorder's startup path entirely.

2. **The follow-up trade-tape work starves the classification workers of
   threads.** Every recorded RFQ schedules a follow-up 15s later (public
   trade-tape pull; for combos, up to 10 paged `/markets` lookups first).
   Those follow-ups run on the *same* 24-thread default executor as the
   intake workers' classification. Once follow-ups saturate the pool,
   classification stops dead even though the stream is healthy. Reproduced
   locally: `processed` froze at 11,103 at ~20s (15s after the first
   records, exactly when the first follow-ups fired) and never recovered,
   while the stream kept offering ~290k msgs/min and the queues sat full.
   This is the "workers stop processing, banking stalls" half of the
   symptom, and it is a thread problem, not a memory problem.
   Fix: a separate bounded executor (or a bounded, sheddable queue) for
   follow-ups, so REST follow-up work can never capture classification
   threads.

3. **The idle baseline is already ~225MB before a single message arrives.**
   Imports alone are ~115MB RSS: the daemon's fair-book path pulls in
   pandas and scipy (`ev/daily_projections.py:75-76`) plus the rest of the
   `ev` graph just to build prop indices. Building the prop indices at
   startup (downloading and parsing the banked prop events for three
   sports) steps RSS from ~115MB to ~218MB; the banked game legs take it to
   ~225MB. That leaves under 300MB of headroom in the container for
   everything else, on a host that has only ~1GB total.
   Fix: slim/lazy imports on the recorder path, or accept the baseline and
   size for it (below).

4. **The 60-second fair-book reload re-runs the ~100MB index build while
   the old indices are still attached**, so the parse working set stacks on
   top of the running process every minute (the same step measured at
   startup: +103MB RSS to build indices that end up holding 2,242
   player-stat entries). On the VM this transient lands on top of items
   1–3 every 60s.
   Fix: lengthen the props reload cadence, or stream the index build.

Plus a set of slow, unbounded accumulators that matter over the daemon's
23.7-hour run (none of them explains the 3-minute pin, all of them grow
forever): the recorder's seen-RFQ set, the filter's seen-combo map, and
the per-creator timestamp dicts (details with file/line in the audit
table). And the structural note: even with the finalize fixed, baseline
~225MB + reload transients + flow working set is a bad fit for a 512MB
container on a 1GB host; a 1GB container limit or an e2-small is the cheap
structural fix.

The v2 queue change did work as designed, it just was not aimed at the
real terms: locally the 8×500 queues sat pinned at 4,000 messages ≈ 11MB
of parsed JSON while RSS plateaued — the queues are a rounding error now.
In v1 the 8×50,000 queues *were* a first-order term (88,848 enqueued in
the deploy verification ≈ 115MB+ of stockpiled message dicts), which is
why v1 looked queue-shaped; v2 removed that term and the finalize +
baseline + reload stack underneath was still enough to pin the box.

## Evidence

### Method

- Local replica of the daemon's record-mode wiring (same `FeedState`
  refreshes, `KalshiRFQPricer`, `RFQRecorder`, `IntakePipeline`,
  `KalshiRFQStream`, 5s REST poll, 24-thread executor) run on this VM
  against the live production-readonly stream with the production key pair
  from Secret Manager. Read-only throughout: stream subscribe + public
  GETs; `RFQReadOnlyClient` has no quote methods. Two runs: Run T with
  tracemalloc (25 frames) for allocation attribution, Run A without
  tracemalloc for a trustworthy RSS series. Scratch:
  `~/workspace/.probe/mem_probe.py`, `mem_probe2.py`, logs alongside.
- Finalize sizing: day-chunk inventory via `gcloud storage ls -l`, plus a
  parse-expansion measurement on a real banked chunk
  (`~/workspace/.probe/chunks_v4/054908_00001.jsonl`, 39.3MB).
- Static audit of `scripts/kalshi_rfq_daemon.py`,
  `mlb/execution/kalshi/rfq_maker.py`, `ev/kalshi_rfq_pricer.py`,
  `ev/kalshi_rfq_props.py`, `ev/kalshi_rfq_filter.py`,
  `scripts/rfq_tape_finalize.py` at commit `097ef3c`.

### Run A (no tracemalloc): RSS and census

Baseline ladder: bare interpreter 20.0MB → after daemon import graph
115.2MB → after props refresh 217.9MB → after banked legs (685 rows)
225.0MB. Book at census: 685 legs; prop indices nfl 784 / nba 242 /
nhl 1,216 player-stat entries; `props_rows` 0 (sweep file empty at
midnight, as on the VM overnight).

Flow (connect ≈ t+0):

| t | RSS MB | enqueued | processed | dropped_queue_full | preview_ids | recorder._seen | filter seen_combos |
|---|--------|----------|-----------|--------------------|-------------|----------------|--------------------|
| +10s | 245.2 | 6,158 | 5,155 | 557 | 1,509 | 2,122 | 1,839 |
| +20s | 271.6 | 15,103 | 11,095 | 14,281 | 5,527 | 4,596 | 3,671 |
| +30s | 297.1 | 15,111 | **11,103** | 59,921 | 10,505 | 4,601 | 3,672 |
| +40s | 302.8 (peak) | 15,111 | 11,103 | 82,921 | 11,234 | 4,601 | 3,672 |
| +100s | 231.8 | 15,111 | 11,103 | 215,236 | 13,930 | 4,601 | 3,672 |
| +240s (final) | 232.6 | 15,111 | 11,111 | 559,941 | 18,205 | 4,601 | 3,672 |

Read: queues pin at 4,000 (500×8) from +20s and stay there; `processed`
freezes at 11,103 from +30s (first follow-ups fire at first-record +15s)
and gains 8 in the next 210s — executor starvation, item 2 above. RSS
*falls* back to ~233MB and plateaus once processing stops: with a
functioning classification path the working set would sit higher, and on
the 1-vCPU VM everything is slower and stacks longer. `_preview_ids`
keeps growing producer-side at ~270/10s toward its 250,000 cap.

### Run T (tracemalloc): where the retained bytes live

Snapshots at imports (S0), after startup loads (S1), connect+25s (S2).
Caveat: tracemalloc's own 25-frame bookkeeping inflates absolute RSS
(S1 read 565.6MB here vs 225.0MB in Run A for the same phase); the
*attribution* is the useful part.

- S1 top retained sites are the import graph itself:
  `importlib._bootstrap_external` 37.7MB / 239k blocks (bytecode of the
  `ev` + scientific stack), `importlib._bootstrap` 10.0MB — the traced
  face of the ~115MB import baseline.
- S1→S2 growth is dominated by one site: `json/decoder.py:353`
  **+10.68MB across +146,936 blocks** — the parsed stream messages held
  in the intake queues (4,000) and in flight. Everything else in the
  interval is under 0.5MB: daemon `enqueue` tuples
  (`kalshi_rfq_daemon.py:358`) 0.28MB, preview-id inserts
  (`kalshi_rfq_daemon.py:373`) 0.25MB, `parse_rfq`
  (`kalshi_rfq_pricer.py:510`) 0.17MB, tape creator state
  (`rfq_maker.py:637`) 0.09MB, filter spam state
  (`kalshi_rfq_filter.py:412`) 0.09MB. At v2 queue sizes the flow's
  retained footprint is ~11MB total — confirming the queues are not the
  term anymore.

### Finalize sizing (item 1)

- `gcloud storage ls -l` on the production tape prefix: **2026-11-27 =
  3,599 chunks / 316.7MB; 2026-11-26 = 4,278 chunks / 357.0MB.**
- Parse-expansion micro-measurement (finalize's own load loop shape:
  decode, splitlines, `json.loads`, accumulate `(record, key, line_no)`
  tuples): a 39.3MB chunk → 10,936 records → **+226MB RSS (5.7×)**.
  Extrapolated full-day load: **~1.8GB** for the `records` list alone,
  before `finalize_day` builds the combos/legs row lists and pyarrow
  tables on top of it.
- Code: `scripts/kalshi_rfq_daemon.py:534-547` launches
  `_finalize_prev_day()` fire-and-forget at every record-mode startup;
  `scripts/rfq_tape_finalize.py:324-336` accumulates every record of the
  day in one list. A full finalize-load replication was started but the
  proxy download of 3,599 chunks was too slow to finish in the session;
  the per-chunk expansion factor × the day size is the estimate above,
  and the direction is not in doubt: the load exceeds the container cap
  several times over.

### Static audit: every accumulating structure

| Structure | Where | Bound / eviction | Size behaviour |
|---|---|---|---|
| Previous-day finalize `records` list | `scripts/rfq_tape_finalize.py:324` (launched `scripts/kalshi_rfq_daemon.py:534`) | None — whole day in RAM | ~5.7× day JSONL; ~1.8GB for Nov 27. **Acute.** |
| Follow-up closures on the shared default executor | `scripts/kalshi_rfq_daemon.py:554-556` (schedule), `mlb/execution/kalshi/rfq_maker.py:1057` (`_followup`), `:1013` (`_combo_trade_tickers`, ≤10 pages × 200 markets) | Unbounded queue of pending `run_in_executor` work | Captures all 24 threads ~15s in; classification halts. Thread starvation, not bytes. |
| Prop indices rebuild transient | `ev/kalshi_rfq_props.py:253` (`load_all_prop_indices`), daemon reload every 60s (`kalshi_rfq_daemon.py:554`) | Old indices stay attached during build | +~103MB working set per rebuild (measured at startup). |
| Fair book legs | `ev/kalshi_rfq_pricer.py:407` (`load_rows` → full rebuild + swap) | Rebuilt per refresh | 685 legs here; small today, rebuild doubles it transiently. |
| Intake `_preview_ids` | `scripts/kalshi_rfq_daemon.py:373` | Capped 250,000 (FIFO) | ~230B/entry → ~57MB at cap; fills in ~2.5h at midnight producer rates. |
| Recorder `_seen` RFQ ids | `mlb/execution/kalshi/rfq_maker.py:996,1050` | **Never evicted** | +4,601 in 20s of local processing; ~10MB/day at the VM's healthy-era 72/min, ~100MB/day if classification ever runs at 700/min. Whole-run lifetime (≤23.7h). |
| Filter `seen_combos` | `ev/kalshi_rfq_filter.py:318,551-556` | **Never evicted** | ~0.8 entries per recorded RFQ; tuple key (creator, 64-char combo hash) + value ≈ 350-400B/entry. |
| Tape + filter creator timestamp deques | `mlb/execution/kalshi/rfq_maker.py:637` (`_creator_state`), `ev/kalshi_rfq_filter.py:412` | Deque contents pruned to 20 min **only when that creator recurs**; dict keys never removed | 2,731 creator keys in 20s of processing; keys accumulate for the whole run. |
| Book `_dyn` resolution cache | `ev/kalshi_rfq_pricer.py:411-430` | Cleared only when prop indices are re-attached (each props reload) | 2,710 entries in this run; bounded by distinct tickers per reload interval. Misses are cached too. |
| Recorder `_q_cache` | `mlb/execution/kalshi/rfq_maker.py:1001,1027` | TTL 5s governs reuse; **entries never evicted** | Bounded by distinct leg tickers (150 here); small. |
| Tape `_buf` (storage mode) | `mlb/execution/kalshi/rfq_maker.py:760-790` (`flush`) | Flushed every 30s; on write failure the lines are put back and keep accumulating | Unbounded while GCS writes fail or crawl; on the VM this is the live mode (locally the tape is file-mode, so not in the runs above). |
| Intake queues (v2) | `scripts/kalshi_rfq_daemon.py:301` | 8 × 500 | 4,000 msgs ≈ 11MB retained. **Not a term.** (v1: 8 × 50,000 — was a term.) |
| Day-summary accumulators | `mlb/execution/kalshi/rfq_maker.py:649+` (`_account`) | Per-day counters + top-20 creators | Small; `creator_counts` dict grows per creator per day, same order as creator dicts above. |

### What was not measured

- The VM's tape is GCS-backed; the local runs used file-mode tape, so
  the `_buf` retention path and GCS upload payloads are audited from
  code, not measured.
- No reload cycle ran inside the 250s local window (the replica wired
  the startup refreshes only); the reload transient is sized from the
  identical startup step.
- RSS figures are this VM's (6GB, shared CPU, Python 3.12 venv); the
  container is Python 3.11-slim with the same requirements. Absolute
  numbers will differ somewhat on the host; the ordering and the
  finalize arithmetic will not.
