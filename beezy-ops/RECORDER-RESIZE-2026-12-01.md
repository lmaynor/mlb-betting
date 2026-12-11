# Recorder VM Resize — kalshi-recorder-1 (Dec 1, 2026)

**Result: DONE and proven.** kalshi-recorder-1 went from e2-micro (1 GB) to e2-small (2 GB), same disk, same startup script, same service account, nothing else changed. Tape banking resumed on the resized box; total banking gap was 9 minutes 25 seconds.

Owner approval: Luc, Dec 1, 14:54 CT ("Resize the recorder box now").

## Before / after

| | Before | After |
|---|---|---|
| Machine type | e2-micro (1 GB) | e2-small (2 GB) |
| Zone | us-central1-a | us-central1-a (unchanged) |
| Status at check | RUNNING | RUNNING |

## Timeline (all UTC, Dec 1)

- **20:55:26Z pre-check:** instance RUNNING, e2-micro. Banking healthy: newest GCS chunk `205541_00041.jsonl` uploaded 20:55:45Z, seconds old. Resize started from a known-good state.
- **20:56:36Z** `gcloud compute instances stop` issued. It failed through the egress proxy with the known HTTP 411 ("POST requests require a Content-length header") and the pipeline masked the failure with exit code 0. Verified NOT stopped: describe still showed RUNNING and no stop operation existed in the operations list.
- **20:57:02Z** stop re-issued as a raw REST POST with a dummy `{}` body (the Nov 26 proven route). Operation `operation-1796158624785` created; stop operation DONE, instance TERMINATED at **20:58:24Z**.
- **20:58:42Z** machine type set. The gcloud `set-machine-type` output again carried 411 noise, but the operations list shows `setMachineType` DONE at 20:58:43Z and describe confirmed `e2-small` while TERMINATED. Ground truth was the operations list + describe, not the command output.
- **20:58:58Z** start issued as a raw REST POST with `{}` body. Start operation DONE; instance RUNNING at **20:59:09Z**, describe confirms e2-small + RUNNING.
- **21:05:10Z** first post-resize tape chunk landed: `210510_00001.jsonl`, followed by `210526_00002.jsonl` (21:05:26Z) and `210541_00003.jsonl` (21:05:41Z). Banking cadence (~15 s) fully resumed. The recorder's chunk counter restarted at 00001 after the boot, as expected.

## Downtime window

- Last pre-stop chunk: 20:55:45Z. First post-resize chunk: 21:05:10Z. **Banking gap: 9 min 25 s.**
- Instance TERMINATED to RUNNING: 45 seconds (20:58:24Z to 20:59:09Z). The remaining ~6 minutes was the box booting and its startup script + systemd bringing the recorder back, with no intervention from here (SSH to this box is locked-root by design; it heals via startup script, and it did).
- One buffered chunk (content timestamp 20:57:28Z, uploaded 20:57:30Z) flushed during the shutdown; it is not counted as post-resize proof.
- The watchdog cron noticing this brief pause is expected behavior, not a failure.

## Control-plane quirks hit, and how each was verified around

1. **`gcloud compute instances stop` silently failed** with the known 411 empty-body proxy error and a success exit code. Detected by describe + operations list (still RUNNING, no stop operation), fixed by REST POST with a `{}` body, verified by the stop operation reaching DONE and describe reading TERMINATED.
2. **`gcloud compute instances set-machine-type` printed the same 411 noise** but had in fact succeeded. Trusted only after the operations list showed `setMachineType` DONE and describe read `e2-small`.
3. **Start** was sent via REST POST `{}` from the outset (the proven route) and verified via the start operation DONE + describe RUNNING.
4. **GCS listings from this VM are slow** (~25–65 s per listing through the proxy); chunk polling used that cadence and no conclusion was drawn from any single slow listing.

## Why

The Nov 30 efficiency audit found this box's recorder container at 507/512 MiB with the host swapping on 1 GB RAM, and the recorder stalled tape banking twice in two days for ~21 hours each time (watchdog reboots recovered it both times). The e2-small doubles the box's memory for roughly $7/month more and removes the memory wall the stalls came from. Whether the stall pattern is actually dead can only be judged over the coming days of banking; the watchdog remains the tripwire.
