# Build brief: Kalshi tape recorder watchdog

Build a standalone watchdog in THIS directory (`~/workspace/beezy/recorder-watchdog/`).
An external scheduler will run it every 10 minutes from this VM. It judges the
Kalshi RFQ tape recorder purely by whether new tape chunks are landing in GCS,
and (when enabled) recovers it by rebooting its VM. Stdlib Python 3 only, plus
subprocess calls to gcloud/curl. No new dependencies. No git commits.

## Files to produce
- `watchdog.py` — the watchdog (single file).
- `test_watchdog.py` — stdlib `unittest` tests for the pure decision logic.
- `README.md` — what it does, thresholds, how to flip AUTO_REBOOT, how it is invoked.
Do not create any scheduler/cron. Do not execute the reboot path during the build.

## Fixed facts (use exactly these)
- Bucket prefix: `gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/production/<UTC-date>/`
  where `<UTC-date>` is `YYYY-MM-DD`. Chunk objects are named `HHMMSS_NNNNN.jsonl`.
  Only `.jsonl` objects count (ignore `day_summary.json` and anything else).
  An object's upload/creation time is its banking timestamp.
- Normal banking cadence: a new chunk every ~15-60 seconds, around the clock.
- Recorder instance: `kalshi-recorder-1`, zone `us-central1-a`, project
  `concrete-crow-445205-m4`.
- Recovery action: HTTP POST to
  `https://compute.googleapis.com/compute/v1/projects/concrete-crow-445205-m4/zones/us-central1-a/instances/kalshi-recorder-1/reset`
  with header `Authorization: Bearer <token>` (token from
  `~/google-cloud-sdk/bin/gcloud auth print-access-token`) and JSON body `{}`.
  Do NOT use `gcloud compute instances reset` (it fails from this VM).
  A healthy recovery banks its first new chunk within ~6-10 minutes of a reset.
- gcloud binary: `~/google-cloud-sdk/bin/gcloud`. Use `gcloud storage ls -l`
  for listings.

## Behavior of one run of watchdog.py
Config constants at the top of the file: `AUTO_REBOOT = True`,
`STALL_SECONDS = 600`, `RECHECK_WAIT_SECONDS = 180`,
`REBOOT_COOLDOWN_SECONDS = 3600`, `RECOVERY_WAIT_SECONDS = 600`.

State lives in `state.json` in the script's own directory (create if absent):
`last_seen_chunk_ts`, `last_alert_ts`, `last_reboot_ts`, `stall_since_ts`
(epoch floats or null). Writes must be atomic (write temp file, rename).

1. Determine the newest chunk upload time across the current UTC date folder
   AND the previous UTC date folder (midnight rollover); take the max.
2. If the listing fails for both folders (command error / unparseable):
   print one line starting `WATCHDOG_ERROR` describing it, exit code 2.
   NEVER reboot on a failed read.
3. If newest chunk age <= STALL_SECONDS: healthy. Update state
   (`last_seen_chunk_ts`, clear `stall_since_ts`), print NOTHING, exit 0.
   Silence is the healthy output; the scheduler relays stdout only when
   non-empty.
4. If age > STALL_SECONDS: wait RECHECK_WAIT_SECONDS inside the run, re-read.
   If now healthy, behave as step 3 (print nothing, exit 0).
5. If still stale: confirmed stall. Record `stall_since_ts` (first stale
   detection time if not already set) and `last_alert_ts`. Print an alert
   block in plain language: the recorder has stopped banking tape, when the
   last chunk landed (UTC and America/Chicago), and how long the gap is.
   Then:
   - If AUTO_REBOOT is on AND (no `last_reboot_ts` OR at least
     REBOOT_COOLDOWN_SECONDS since it): issue the REST reset described above,
     set `last_reboot_ts`, then poll every 60s up to RECOVERY_WAIT_SECONDS for
     a chunk newer than the last pre-stall chunk. On success append a recovery
     line: reboot issued, banking resumed, total gap duration. On timeout
     append an escalation line: reboot issued but banking has NOT resumed
     within 10 minutes, a human needs to look.
   - If AUTO_REBOOT is off, or the cooldown is active: print the alert only,
     noting why no reboot was attempted.
6. Exit 0 after a handled stall (alert and/or reboot). Exit 2 only for the
   failed-read case in step 2.

CLI: `watchdog.py --selftest` runs ONLY the read path: prints the newest
chunk name, its upload time, and its age in seconds; no state writes, no
sleeps, no reboot logic. Default run (no args) is the full behavior above.

## Design for testability
Structure the decision logic as pure functions with the listing results and
the current time injected (e.g. `newest_chunk(records)`, `is_stale(age)`,
`reboot_allowed(now, last_reboot_ts)`), so the tests need no network.
Tests must cover: newest-chunk selection across two day folders, ignoring
non-.jsonl objects, stale vs healthy boundary at STALL_SECONDS, reboot
cooldown gating (allowed at exactly the cooldown, blocked inside it),
failed-read never reboots. All tests must pass with `python3 -m unittest`.

## Tone of printed output
Plain language, written for the machine's owner, timestamps in both UTC and
America/Chicago. No internal codenames. Example shape (not literal):
"Tape recorder stopped banking. Last chunk landed 8:04 PM CT (02:04 UTC),
14 minutes ago. Reboot issued at 8:19 PM CT. Banking resumed 8:26 PM CT.
Total gap 22 minutes."
