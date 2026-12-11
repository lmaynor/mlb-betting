# NBC pull: relaunch + watchdog — 2026-11-12 (23:02–23:08 CT)

## Answer to "NBC done?"
No. The pull stalled a second time. The 19:24 CT relaunch banked from 74 to 177 of 386 players, then all five shard drivers vanished around 20:20 CT with no failure lines in their logs — the VM/runtime-restart signature (background processes do not survive VM reboots). At 23:02 CT the counts were identical to the 20:21 CT check: 177/386 banked, 42,964 records, last progress writes 20:17–20:20 CT.

## Part 1 — Relaunch (done, verified by new banked rows)
Preflight at ~23:03 CT: no shard processes running; egress proxy healthy (HTTP 200 through hatch-egress-proxy:3128 to nbcsports.com). All five shards relaunched detached (nohup) from ~/workspace/beezy/nbcsports-evidence with the AGENTS.md recipe (~/workspace/.minutes-venv/bin/python; NBCSPORTS_PULL_ENABLED=1, GCS_BUCKET=concrete-crow-445205-m4-mlb-data, GOOGLE_CLOUD_PROJECT=concrete-crow-445205-m4, ADC = ~/.config/gcloud/legacy_credentials/lmaynor21@gmail.com/adc.json). Drivers: shard1 shards/run_pull_shard1.py (PID 3545), shard2 shards/run_pull_shard2.py (3584), shard3 run_pull_nbc_shard3.py (3580), shard4 run_pull_nbc_shard4.py (3583), shard5 run_pull_nbc_shard5.py (3582). Each resumed from its own progress file and confirmed its already-banked count in its log (shard4's log: "30 already banked in this shard").

Verification (standing rule — new banked rows, not process existence), baseline line/banked counts recorded before launch, checked 23:07:11 CT:
- Shard 1: +1 new banked — Jaden McDaniels
- Shard 2: +2 new banked — Jalen McDaniels, James Bouknight
- Shard 3: +3 new banked — Jaylen Nowell, Jeff Green, Joe Harris
- Shard 4: 0 new rows yet; driver alive and resumed cleanly, mid-first-player (progress file writes land per completed player)
- Shard 5: +2 new banked — Josh Green, Julian Strawther
(Progress rows carry no timestamp field; newness is proven against the pre-launch baseline counts, and progress-file mtimes for shards 1/2/3/5 were within 2 minutes of the 23:07 CT check.)

## State as of 23:07 CT
**185 of 386 players banked, 201 remaining.** All five drivers running.
- Shard 1: 25/71 banked, 46 remaining — progressing
- Shard 2: 28/70 banked, 42 remaining — progressing
- Shard 3: 32/70 banked, 38 remaining — progressing
- Shard 4: 30/70 banked, 40 remaining — running, first post-relaunch player not yet complete
- Shard 5: 35/70 banked, 35 remaining — progressing

## Part 2 — Watchdog cron (installed)
- **Cron id: `nbc-pull-watchdog`** — "NBC pull watchdog — relaunch stalled shards, report at 386/386". No NBC watchdog existed before (checked cron.list first).
- **Schedule:** every 15 minutes, America/Chicago (interval; first run ~23:19 CT Thu Nov 12, 2026). Effective timeout 1200s. Delivery target: side chat 54d72c3d-9a4f-4762-800b-0e91775f06fe.
- **Each tick it:** counts distinct status="banked" players across nbc_pull_progress.jsonl + shards/shard{1..5}_progress.jsonl; for each shard not fully banked whose progress file is >20 minutes stale, it first confirms no driver for that shard is already running, then checks the egress proxy once (curl through hatch-egress-proxy:3128 to nbcsports.com) — if the proxy is down it logs to ~/workspace/beezy/nbcsports-evidence/watchdog.log and waits for the next tick instead of relaunching; if the proxy is up it relaunches the stalled shard with the exact Part 1 recipe and logs the action to watchdog.log. Ticks where everything live is progressing end silently — no chat messages except completion.
- **Exact completion behavior:** when the distinct banked count reaches 386, the watchdog sends ONE completion message to side chat 54d72c3d-9a4f-4762-800b-0e91775f06fe with the final counts and the note that the closing step (merge the five shard ledgers into the shared corpus ledger and rebuild cross-player mention references) is now unblocked but NOT yet run; it logs completion to watchdog.log and then removes its own cron entry (`cron.remove` on nbc-pull-watchdog), so it cannot report twice.
- **Bounds:** the watchdog touches nothing but the five shard drivers, watchdog.log, the one completion message, and its own cron entry. It never edits progress/ledger files and never re-pulls a banked player (drivers skip banked players from their own progress files).

## Still open after the pull completes
The closing step — merging shard ledgers into the shared corpus ledger and rebuilding cross-player mention references — remains a separate, unrun step. The watchdog announces that it is unblocked; it does not perform it.
