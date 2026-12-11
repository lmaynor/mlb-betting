# Quoter wedge fix: completion note (Nov 28, 2026)

Status: FIXED, DEPLOYED, VERIFIED LIVE.

## Incident
Nov 28, 2026, 6:47:32 PM CT: the fill-test quoter's evaluation path froze
(decision log silent, session evaluations stuck at 94,705) while asyncio
housekeeping kept running. External acceptance watch caught it at 7:06 PM.
Luc approved a restart with a root-cause fix ("Yes but fix root cause not
symptom", then "Fix it"). Restart at 7:24 PM recovered the old build;
the fixed build replaced it the same evening.

## Root cause (class, evidence-bounded)
Every evaluation began with two uncached GCS existence probes for the
ENABLE/STOP flags, through mlb_core.storage.exists(), which passed NO
timeout to Blob.exists() and built a fresh storage client per call. A
stalled flag read parks an evaluation worker before it writes any record;
at flow rates all four workers park in seconds, the decision log goes
silent, and the process looks alive. The exact parked call was not captured
(no stack tooling on the host); the fix removes the hazard class and adds
self-liveness rather than betting on one line. Full analysis:
~/workspace/beezy/quoter-wedge-root-cause-2026-11-28.md.

Note: the agy lane originally dispatched for this fix died at launch on a
Gemini quota error (7:36 PM); Iggy built the fix directly.

## Change
Commit a02a536 on branch feat/mak-02-quoter-wedge-guard (worktree
~/workspace/mlb-betting-combined, based on feat/mak-02-combined-deploy
16cb867), unmerged:
- GcsFlagSource caches reads (20s success / 5s failure, fail-closed
  semantics unchanged).
- mlb_core.storage.exists() passes a 10s timeout.
- DecisionLog liveness counters; FillTestQuoter.liveness_stats().
- Runner LivenessWatchdog: pending work + no completed evaluation in
  600s -> flush + exit(3); unit Restart=on-failure recovers; quiet
  markets never trip it.
- 60s sweep writes a HEARTBEAT decision record with liveness stats.
- No caps, filter, pricing, TTL, or trading behavior changed.

Tests: 214 passed across tests/test_rfq_fill_test.py,
tests/test_storage_exists_timeout.py, tests/test_kalshi_rfq.py
(baseline 208; 6 new tests pin the cache, the timeout, the counters,
and the watchdog fire/no-fire matrix).

## Deploy + live verification (Nov 28, 2026 evening)
- deploy.sh a02a536 from the combined worktree: release
  a02a5360c917f3f94e89f357906bd388e21c5c98 installed, smoke-checked,
  `current` flipped; unit left stopped/disabled by the installer.
- `systemctl enable --now kalshi-quoter` at ~7:57 PM CT.
- Verified on the host: service active on the new release; SESSION_START
  with balance $271.3163, enabled true, stopped false, hydration clean
  (0 open quotes); HEARTBEAT records present and advancing
  (evaluations_completed 9,049 -> 10,249 across one minute); fresh
  EVALUATION records at the tail. Still 0 acceptances all-time; the
  acceptance watch remains on its 20-minute cadence.
