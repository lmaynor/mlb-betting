# Kalshi Tape Recorder Watchdog

Standalone watchdog for monitoring the Kalshi RFQ tape recorder (`kalshi-recorder-1` in `us-central1-a`, project `concrete-crow-445205-m4`) by checking whether fresh `.jsonl` chunks are landing in Google Cloud Storage.

## What It Does

On each run, `watchdog.py`:

1. Lists the current UTC date folder and previous UTC date folder under:
   `gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/production/<UTC-date>/`
   using `~/google-cloud-sdk/bin/gcloud storage ls -l`.
2. Considers only `.jsonl` objects (ignoring `day_summary.json` and any other files) and picks the newest upload timestamp across both folders.
3. If both folder listings fail or produce no parseable `.jsonl` chunks, prints one line beginning with `WATCHDOG_ERROR` and exits with code `2`. It **never** reboots on a failed read.
4. If the newest chunk is at or below `STALL_SECONDS`, updates `state.json` (`last_seen_chunk_ts`, clears `stall_since_ts`), prints nothing, and exits `0`.
5. If the newest chunk is older than `STALL_SECONDS`, sleeps `RECHECK_WAIT_SECONDS` and re-reads. If healthy on re-read, updates `state.json`, prints nothing, and exits `0`.
6. On a confirmed stall, updates `state.json` (`stall_since_ts`, `last_alert_ts`, `last_seen_chunk_ts`) and prints a plain-language alert with both UTC and `America/Chicago` timestamps.
7. If `AUTO_REBOOT` is `True` and no reboot has occurred within `REBOOT_COOLDOWN_SECONDS`, issues a Compute Engine REST API reset (`POST .../instances/kalshi-recorder-1/reset`) using an access token from `~/google-cloud-sdk/bin/gcloud auth print-access-token`, then polls every 60 seconds up to `RECOVERY_WAIT_SECONDS` for a newer `.jsonl` chunk and prints either a recovery summary or a human-escalation notice.

State is stored atomically (temp file + rename) in `state.json` alongside `watchdog.py`.

## Thresholds & Configuration

Defined at the top of `watchdog.py`:

- `AUTO_REBOOT = True` — set to `False` to alert only without issuing VM resets.
- `STALL_SECONDS = 600` (10 minutes) — age above which a chunk is considered stale.
- `RECHECK_WAIT_SECONDS = 180` (3 minutes) — confirmation wait before declaring a stall.
- `REBOOT_COOLDOWN_SECONDS = 3600` (60 minutes) — minimum time between automated resets.
- `RECOVERY_WAIT_SECONDS = 600` (10 minutes) — post-reset polling window (every 60s).

### Flipping `AUTO_REBOOT`

Edit the top of `watchdog.py`:

```python
AUTO_REBOOT = False  # Alert only; disable automated VM resets
```

Set it back to `True` to re-enable automatic resets.

## Invocation

- **Normal watchdog run** (intended to be invoked every 10 minutes by an external scheduler; produces stdout only on errors or confirmed stalls):

  ```bash
  python3 /home/hatch/workspace/beezy/recorder-watchdog/watchdog.py
  ```

- **Read-only selftest** (checks GCS and prints newest chunk name, upload time, and age in seconds; writes no state, does not sleep, and never triggers a reboot):

  ```bash
  python3 /home/hatch/workspace/beezy/recorder-watchdog/watchdog.py --selftest
  ```

- **Unit tests** (stdlib `unittest`, no network required):

  ```bash
  python3 -m unittest
  ```
