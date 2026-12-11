# Recorder fix v3 — results (`feat/recorder-intake-fix`)

Diagnosis reference: `~/workspace/beezy/recorder-memory-diagnosis-2026-11-28.md`.
All changes committed on branch `feat/recorder-intake-fix` on top of v2 (`ff95d7a`).
v2 intake queue sizes (`500`/shard, env-tunable), stale-at-intake drop (`>120s`), and `q_shed_fn` (`>1000` total depth) were kept unchanged.

## What each fix does

1. **Streaming previous-day tape finalize (`scripts/rfq_tape_finalize.py`)**
   - Replaced the day-wide `records` / `combos` / `legs` / `index` in-memory accumulation in `finalize_day` with line-by-line streaming (`_iter_blob_lines` using `blob.open("rb")` when available) and `_StreamingParquetSink` flushing in bounded batches (`FINALIZE_BATCH_SIZE = 10_000` rows) to local temp Parquet files.
   - Handles incremental schema widening/promotion across batches by stream-rewriting row-group by row-group, computes `day_summary.json` incrementally via `_SummaryAccumulator` when the raw sidecar is absent, streams `rfq_index.parquet` merge in bounded batches, and uploads from disk (`upload_from_filename` when supported).
   - Output artifact paths (`{prefix}_derived/dt={day}/combos.parquet`, `legs.parquet`, `leg_settlements.parquet`, `day_summary.json`, `index/rfq_index.parquet`) and schemas remain identical.

2. **Dedicated bounded follow-up executor (`scripts/kalshi_rfq_daemon.py`, `mlb/execution/kalshi/rfq_maker.py`)**
   - Added `BoundedExecutor` (`FOLLOWUP_EXECUTOR_WORKERS = 4`, `FOLLOWUP_QUEUE_MAXSIZE = 128`) for `RFQRecorder` 15s trade-tape follow-ups in record mode instead of submitting them to the 24-worker default executor shared with `IntakePipeline` (`asyncio.to_thread`).
   - When the follow-up executor is saturated, the follow-up is dropped instead of queued unboundedly and counted via `IntakePipeline.record_followup_dropped()` as `dropped_followup_full` (emitted in `RFQTape` `intake_counters` chunks and `format_heartbeat`).

3. **Eviction caps on unbounded accumulators (`mlb/execution/kalshi/rfq_maker.py`, `ev/kalshi_rfq_filter.py`)**
   - `RFQRecorder._seen`: evicts `rfq_id` on `rfq_deleted` and enforces FIFO cap `RECORDER_SEEN_CAP = 100_000` (with lock protection across shard threads).
   - `RFQRecorder._q_cache`: prunes expired `Q_TTL_SEC` (`5.0s`) entries on lookup and enforces FIFO cap `RECORDER_Q_CACHE_CAP = 5_000`.
   - `RFQTape._creator_ts` (and `_creator_flag_since`): prunes creators inactive beyond `TAPE_CREATOR_LOOKBACK_SEC = 1200.0` and enforces cap `TAPE_CREATOR_TS_CAP = 20_000`.
   - `RFQFilterState.seen_combos`: enforces FIFO cap `FILTER_SEEN_COMBOS_CAP = 50_000`.
   - `RFQFilterState.creator_ts`: prunes creators inactive beyond `SPAM_LOOKBACK_SEC` (`1200.0s`) and enforces cap `FILTER_CREATOR_TS_CAP = 20_000`.

## Verification (in `~/workspace/mod04d-fix/ci-venv`)

- **Targeted suites** (`tests/test_rfq_tape_v2.py`, `tests/test_kalshi_rfq_intake.py`, `tests/test_rfq_ingest_filter.py`, `tests/test_kalshi_rfq.py`, `tests/test_rfq_image_packaging.py`): **206 passed** in 6.93s (including new streaming finalize, follow-up executor saturation, and per-structure eviction tests).
- **Full suite** (`pytest tests/ -q`): **5648 passed, 2 skipped** in 1815.92s (0:30:15).
- **20k load check** (`PYTHONPATH=. ~/workspace/mod04d-fix/ci-venv/bin/python tests/test_kalshi_rfq_intake.py`):
  - `events_sent=20000`, `enqueued=2000`, `processed=2000`, `handler_calls=2000`
  - `dropped_preview_creates=9000`, `dropped_preview_deletes=9000`, `dropped_stale_creates=0`, `dropped_queue_full=0`, `dropped_followup_full=0`
  - `produce_sec=0.0174`, `drain_sec=1.404`
