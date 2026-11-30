# Quoter wedge, Nov 28, 2026: root cause and fix

## What happened

At 6:47:32 PM CT on Nov 28, 2026 the fill-test quoter on kalshi-quoter-1
stopped writing decision records. The process stayed alive, the systemd unit
stayed "active", and the asyncio housekeeping kept working: prop-index
refreshes, game-leg banking, the TTL sweep, and the open-quote reconcile all
kept logging, and the reconcile eventually released the 6 quotes that had
been stuck past their TTL (7:21-7:24 PM). Only the evaluation path was dead.
Session evaluations froze at 94,705. The external acceptance watch caught it
at 7:06 PM; Luc approved a restart with a root-cause fix at ~7:20 PM; the
restart at 7:24 PM recovered cleanly (new SESSION_START, balance $271.3163,
evaluations flowing, 9,120 evaluations in the first 28 minutes).

Zero quotes were accepted during the wedge and no money moved. The cost was
~37 minutes of Saturday-evening quoting.

## Mechanism (what the evidence supports, and what it does not)

The frozen state had a specific shape: every evaluation worker stopped
BEFORE writing any decision record, while threads that do not touch the top
of the evaluation path kept running. In the deployed code
(scripts/kalshi_rfq_fill_test.py + mlb/execution/kalshi/rfq_fill_test.py at
16cb867), the first thing _evaluate_rfq_created does, before any record is
written, is read the ENABLE/STOP flags. That read was an unbounded blocking
hazard, twice over:

1. GcsFlagSource.flags() issued two GCS existence probes on EVERY
   evaluation, uncached, at the top of the path.
2. mlb_core.storage.exists() called Blob.exists() with NO timeout, through
   a helper that builds a brand-new storage client on every call.

A stalled flag read (a hung connection or a stalled client/token setup
against a sick store) parks a worker indefinitely; four workers park in
seconds at Saturday flow rates, and because the read precedes every decision
record, the log goes silent while everything else in the process looks
healthy. The venue stream's repeated keepalive-ping-timeout drops in the
journal are consistent with a process under distress that evening but are
NOT load-bearing for this conclusion, and this memo does not claim them as
the cause.

What cannot be claimed: the exact parked call was not captured (no stack
dump was taken before the restart; py-spy/pip are unavailable on the host).
The fix therefore eliminates the hazard CLASS on the evaluation path and
adds self-liveness, rather than betting on one line:

## The fix (commit a02a536, branch feat/mak-02-quoter-wedge-guard)

1. Cached flag reads. GcsFlagSource now serves a successful read from cache
   for 20s and a failed read (still fail-closed, identical semantics) for
   5s. Flag probes drop from 2 per evaluation to at most 2 per 20s, and an
   outage cannot become a per-evaluation retry storm.
2. Bounded storage probe. mlb_core.storage.exists() passes a 10s timeout
   to Blob.exists(). A stalled connection now becomes an error in seconds,
   never an indefinite park.
3. Liveness counters. DecisionLog tracks records_written / last_record_ts;
   FillTestQuoter.liveness_stats() exposes pending evaluations, completed
   evaluations, and the last completion time.
4. Liveness watchdog. The runner starts a watchdog thread (immune to
   event-loop starvation): if evaluations are pending but none has
   completed in 600s, it flushes the decision log and exits the process
   with code 3. The unit already carries Restart=on-failure (RestartSec
   10), so the quoter returns clean and startup hydration reconciles any
   open quotes. A quiet market never trips it: with nothing pending,
   silence is legitimate.
5. Heartbeat. The existing 60s sweep now writes a HEARTBEAT decision
   record carrying the liveness stats, so the next stall of any kind is
   diagnosable from the decision log itself, and the external watch can
   key on evaluation progress rather than inference.

No caps, filter, pricing, TTL, or trading behavior changed.

## Tests

- test_gcs_flag_source_caches_reads: one probe pair per TTL window; a STOP
  appearing is picked up on the first refresh after the TTL.
- test_gcs_flag_source_error_fails_closed_and_caches_briefly: error still
  fails closed; the failure is cached for the error TTL; probes resume after.
- test_storage_exists_passes_timeout: exists() passes a bounded (<=30s)
  timeout to the GCS probe.
- test_decision_log_liveness_counters, test_pool_liveness_stats_advance:
  counters move as records are written and evaluations complete.
- test_liveness_watchdog_fires_only_on_pending_and_stale: fires only when
  work is pending AND stale; quiet market, fresh progress, and disarmed
  states never fire.
- Suite: tests/test_rfq_fill_test.py + tests/test_storage_exists_timeout.py
  + tests/test_kalshi_rfq.py = 214 passed (baseline 208 before the change).

## Deploy

Deployed to kalshi-quoter-1 with the quoter-host procedure
(deploy.sh a02a536 from the mlb-betting-combined worktree; the installer
stops the unit, installs into releases/<sha>, flips `current`, leaves the
unit stopped/disabled), then `systemctl enable --now kalshi-quoter`.

Verification: see the fix note (~/workspace/beezy/quoter-wedge-fix-note.md),
which records the post-deploy SESSION_START, evaluation flow, and the first
HEARTBEAT records from the live host.

## Still open (deliberately not in this fix)

- A per-evaluation hard deadline: Python threads cannot be killed safely;
  the process-level watchdog is the enforceable bound. If a future wedge
  shows pricing itself (not an external read) parking workers, the watchdog
  still caps the outage at ~10 minutes.
- py-spy on the quoter host would let the next incident capture a live
  stack before any restart. Worth adding to the host image at the next
  maintenance window; not required for this fix to hold.
