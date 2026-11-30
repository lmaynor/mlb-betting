# NBC Sports prose pull — shard relaunch, Nov 12, 2026 (evening)

## Bottom line

The 5-way sharded pull that died at ~11:33 CT today (VM egress proxy outage, not an NBC block) has been relaunched and is banking again. Verified by the standing rule: new "banked" rows landed in shard progress files after relaunch, in two shards within the first minutes. All five shard drivers are running and resuming from their own progress, so no already-banked player is being re-pulled.

## What happened earlier

All five shards stopped at ~11:33 CT. Shards 3 and 5 logs end with "ABORT: 5 consecutive player failures" from ProxyError (hatch-egress-proxy connection refused); the other three died in the same window. Before this relaunch: 70 distinct players banked of the 386 target (35 by the original single driver, 35 across the shards), 17,952 records.

## Relaunch

- Launched ~19:24–19:25 CT, Nov 12, 2026, with the working recipe (`.minutes-venv` interpreter, evidence dir as cwd, `NBCSPORTS_PULL_ENABLED=1`, GCS bucket/project/ADC env). Proxy checked healthy immediately before launch (HTTP 200 from nbcsports.com through the proxy in ~1.3s).
- Drivers run detached (nohup); they survive this session but not a VM reboot, which is accepted and known.
- Resume behavior confirmed from the driver code before launching, not assumed: each driver builds its skip set from its own shard progress file using only rows with status "banked," so players whose earlier attempts failed (including the 10 proxy-failure rows in shards 3 and 5) are retried, and each driver reloads its own ledger checkpoint. Every driver's startup log confirmed the right resume count (7 / 4 / 11 / 6 / 7 already banked).

## Verification (new banked rows, not process existence)

- Shard 2: Cedi Osman banked (168 records), progress file updated 19:27:27 CT; then Christian Braun (54 records).
- Shard 1: Collin Sexton banked (357 records), first observed 19:29 CT; one more shard-1 player banked during the final snapshot.
- Shards 3, 4, 5: running, no new banked row yet at the snapshot (mid-player; no failures or aborts in their logs since relaunch).

## Per-shard state at 19:29 CT

| Shard | List | Banked before | Banked now | Remaining | Driver PID |
|---|---|---|---|---|---|
| 1 | 71 | 7 | 9 | 62 | 9308 |
| 2 | 70 | 4 | 6 | 64 | 9349 |
| 3 | 70 | 11 | 11 | 59 | 9353 |
| 4 | 70 | 6 | 6 | 64 | 9355 |
| 5 | 70 | 7 | 7 | 63 | 9358 |
| Main driver (done earlier) | — | 35 | 35 | — | — |
| **Total** | **351 shard + 35 main** | **70** | **74** | **312 of 386** | |

Total records banked: 18,560 (was 17,952 before relaunch).

## Still open (not done here, by design)

Once all 386 players are banked, the closing step remains: merge the five shard ledgers into the shared corpus ledger and rebuild cross-player mention references. That step waits for a complete pull and was not started. Until then, if the VM reboots, the shards will need another relaunch of exactly this kind; each relaunch resumes cleanly from banked progress.
