# Follower Deploy, Dec 30, 2026: deployed, failed verification on a store-resume wedge, rolled back

## Verdict in plain words

The hill-climb follower build was deployed as the production BestBook witness follower at 10:30 UTC. It ran cleanly for about 26 minutes from a legacy-cache migration start. An external runtime restart then killed the service, and on its first production start that loaded an existing base+delta board store, the new follower wedged after exactly one poll and never polled again. That is a verification failure, so the deploy was rolled back at about 11:01 UTC. Production is back on the old build (binary md5 verified), the tape is live on the old build, and the code chain is pushed to GitHub.

The new build must not be redeployed until the store-resume wedge is fixed and proven at live scale. Any re-arm lane must treat the tape as live on the OLD build, not as verified on the new build.

A separate disk-quota incident (a pre-existing estate condition, Dec 27 to 29 pattern) bit during the rollback window and degraded the old build's tape emission for a stretch: the old follower restart-cycled on failed writes while the compression sweep waited for a low-write window to retire two uncompressed rolls totalling 2.42 GB. Details in the quota section below.

## The defect found (new, owed a fix)

- Symptom: after loading an existing base+delta store in production ("board store loaded: 114722 lines (+5283 delta)"), the follower completed exactly one poll (+19 records), then stopped forever. Tape bytes froze on both tapes, position froze at seg9387 offset 136,090,273, records 4,417,623, emitted counter froze at 3,721.
- Process state at the wedge: both threads parked in futex_do_wait, about 5 s of CPU in 2:03 elapsed, and the process held NO open stream-segment file descriptor (open files were only the two output tapes and witness_status.bin). The poll thread never opened the next segment read.
- Scope: the legacy-migration start path ran fine for about 26 minutes and 774 polls. Only the store-resume start path wedged. Acceptance case 1.2 (restart consistency on the store) passed in the lab harness, so this is a live-conditions escape: first resume at full live scale (114,722-line board, 5,283-row delta).
- Evidence preserved at ~/workspace/beezy/follower-deploy/wedge-evidence-2026-12-30/ (state, position, follower log tail, thread dump).
- Owed before any redeploy: a root-cause fix in the store-resume path, plus a store-resume acceptance case run at live scale (full board, multi-thousand-row delta) in the harness, plus a production start that loads an existing store and polls continuously for at least 30 minutes.

## Pre-flight state (10:27 to 10:30 UTC, all green)

- Workspace write test passed. Uncompressed tape inside standing ceilings: live tapes 294 MB (all) and 199 MB (NBA); rotated uncompressed rolls 1.35 GB and 0.80 GB, total about 2.15 GB (ceilings: 10 GB single, 15 GB total). Retention total 141,571,735,246 B against the 295,279,001,600 B cap.
- Production binary md5 3fdccd2daafbc543c538913fabd4ee93, as expected. Service: systemd unit ops-232-witness (Restart=always), supervisor live_supervisor.sh, guard cron reinstalling and starting the unit every 5 minutes.
- Position LIVE on seg9383, seg_lag 0, newest tape row age about 1.1 s, board 114,340 lines, legacy JSON cache 178,081,998 B.
- Anomaly noted: two old-build followers were running. The pidfile follower (pid 17559) was healthy; an orphan (pid 17113, started 10:14:06 UTC) held write handles on the two rotated roll files and kept appending to them, which is why the 10:16 UTC compression of the 1.35 GB roll failed its sha256 verify. The cutover's cgroup stop killed both.

## Build

- Source: hill-climb worktree ~/workspace/beezy/hillclimb-follower/worktree, HEAD c939f2256accd94b06f9301398b0dae566667e93, clean except untracked target/.
- Release binary rebuilt from that tip during this deploy: sha256 3b745d2f66b65fceaa556dc4ceecfcfc5fe323d9d129c391887c7262e0e39b72, md5 e13d8e4e68a36ab99794688a00a83c76, byte-identical to the worktree's previously built binary (the one the replay predicate passed on).
- The worktree supervisor script is identical to the Build 1 branch's; its tape_compress_sweep.py is identical to production's and was not installed (no change needed).
- Chain (8 commits): d8b8cc0 baseline (production source as of Dec 29) -> c37af33 brief -> d1e2ce8 in-process roll -> 17a79d9 base+delta store -> ddd7ebf 2-thread pipeline -> d0d4807 EDQUOT resilience -> f536152 instrumentation -> c939f22 sync-drop.

## Cutover (10:30:51 UTC)

- Stopped the unit; the cgroup stop took the supervisor and both old followers.
- Rollback snapshot taken from the quiescent state at ~/workspace/beezy/bestbook-witness-rs/rollback-2026-12-30-deploy/: production binary (md5 3fdccd2d verified in the snapshot), live_supervisor.sh, bestbook_state_cache.json (178,340,646 B), pos.json (LIVE, seg9384, offset 18,021,085, records 4,414,497), state.json.
- Installed the new binary and the new supervisor by atomic rename; started the unit. Supervisor pid 20449, follower pid 20457. The new follower loaded the legacy cache (114,340 lines), migrated to a base+delta store (live/bestbook_board.base 16,016,185 B plus delta), compacted once inside the first minute, position LIVE on seg9384, polling about every 2 s. Rolls are in-process in this build; no supervisor restart-on-roll occurred during its tenure.

## Verification window 1: new build, migration start (10:32 to 10:56 UTC)

Proof monitor sampled every 30 s (log: ~/workspace/beezy/follower-deploy-proof-2026-12-30.jsonl; monitor script kept at ~/workspace/beezy/follower-deploy/proof_monitor.py):

- 51 samples on follower pid 20457. Tape head age (now minus newest ingest_ts at the tape head): all-tape median 1.55 s, p95 2.35 s, max 67.44 s (the max is a single early sample); NBA median 1.57 s, p95 2.37 s, max 67.46 s.
- Runner's own read path (TapeConsensus over live-odds-measurement/bestbook_books.jsonl, 320 MB warm tail): 508 tickers warmed, newest row age 0.91 s. Freshest-book age per ticker across all warmed tickers: median 132 s, p95 778 s (thin early-morning slate; includes tickers with no live event, so treat as an upper bound, not the live-slate figure).
- Follower RSS 706 to 750 MB across the window. Note: this is above the 450 MB replay bar from the spec. The live board is 114k lines against the replay harness's smaller board, and the old build's live RSS was never recorded before the deploy, so there is no same-conditions baseline. Recorded as an open measurement gap, not a pass.
- Zero degraded episodes, zero dropped records in the window.

## External unit kill and verification window 2: store-resume start (about 10:56 to 11:00 UTC)

- At about 10:56 UTC an external runtime/VM restart killed the whole unit (the agent's own background processes died at the same moment; the follower log ends cleanly at poll 774, no panic, no degraded episode).
- The guard cron restored the unit at 10:58:20 UTC (guard.log: unit_installed, service_started; the /etc unit file had been wiped, the documented failure mode).
- The restarted follower (pid 1887) loaded the base+delta store in production and resumed at the last committed delta position (seg9387 offset 131,462,905, records 4,417,604): the case-1.2 resume semantics worked. Then it wedged after one poll, as described in the defect section. Head ages grew past 216 s with the process alive. Verification failed on this window.

## Rollback (about 11:01 UTC, confirmed)

- Stopped the unit cleanly. Verified the live JSON cache was untouched by the new build: md5 4046a6d684ce4ad53c66ab297d1f473c, byte-identical to the snapshot (the new build never wrote the legacy cache).
- Restored the production binary (md5 3fdccd2daafbc543c538913fabd4ee93 verified in place), the old live_supervisor.sh, and the snapshot pos.json and state.json. The new build's bestbook_board.base, bestbook_board.delta, and witness_status.bin in live/ were left in place; the old binary ignores them and they are wedge evidence.
- Restarted the unit: supervisor pid 2676, old follower pid 2684 at 11:01:07 UTC. The old supervisor's restart-on-roll then fired twice as designed (both tapes had grown past the old 512 MB roll threshold during the new build's tenure): rolls at 11:02:42 and 11:02:58 UTC, fresh followers 3093 and 3162.
- Post-rollback read path (TapeConsensus, about 11:11 UTC): newest row age 35.87 s and closing, 330 tickers in the warm tail, position LIVE. Binary md5 re-verified at 3fdccd2daafbc543c538913fabd4ee93 after the rollback.

## Quota incident during the rollback window (estate-owned)

- From about 11:03 UTC, writes across the workspace began failing with EDQUOT (supervisor log writes failing, cache saves failing, gzip of rolls failing mid-write). The touch test failed and passed intermittently; sustained writes (a ~120 MB gzip) failed while small writes sometimes passed. This matches the Dec 27 to 29 findings: the quota is burst-sensitive and its mechanism is not fully explained by free disk space.
- Effect: the old follower restart-cycled on failed writes (its known EDQUOT death loop: write fails, cache save fails, supervisor stale-restarts it; each incarnation completed polls and advanced the position in bursts). Tape head age reached 168 s at 11:14 UTC. The tape stayed live but degraded until headroom recovered.
- Bootstrap actions taken by this lane, all re-derivable or twin-verified data only: deleted the two cargo target/ trees from the build worktrees; deleted the fold-run6 acceptance slices (about 215 MB); deleted three raw stream-segment files (seg9354, seg9358, seg9375) whose verified .gz twins remain on disk (about 800 MB). Two canonical rolls were retired by verified compression during the window (1.35 GB and 0.80 GB). Two rolls remain uncompressed for the standing sweep cascade: live-odds-measurement 20261230T110242Z (1.44 GB) and NBA 20261230T110258Z (0.98 GB). No canonical data was deleted; per Luc's Dec 29 ruling, deleting canonical rolls uncompressed is his tap.
- Flag for the parent: this is the fourth straight day of quota incidents. The deploy window's catch-up emission (about 1.9 GB of tape in 30 minutes) added pressure, but the incident pattern predates the deploy.

## GitHub push (step 6, completed before the wedge)

- Route: Git Data API via the custom.github connector helper, commits recreated parent-first, ref created only after every recreated SHA matched the local SHA exactly. API access proven first (GET /user 200, login lmaynor); the target ref did not exist (404).
- Result: 8 commits uploaded, all SHAs matching. Branch beezy-ops/ops-232-hillclimb in lmaynor/mlb-betting created at c939f2256accd94b06f9301398b0dae566667e93. Read-back verified (ref GET 200 with that SHA; tip commit readable, parent f5361528c). Tree at tip: 32 files, code and docs only; the largest blob is reference/bestbook_mapping.json (3,281,763 B), a reference fixture committed in the baseline snapshot. No tapes or data were pushed.

## What is owed now

1. Store-resume wedge: root-cause fix plus a live-scale store-resume acceptance case, before any redeploy of this chain. The migration-start path is proven in production (26 minutes, head-age p95 2.35 s); the store-resume path is not.
2. A same-conditions RSS baseline for the follower (old build live RSS was never recorded; the new build ran 706 to 750 MB in production).
3. Quota: the two uncompressed rolls (2.42 GB) retire when the sweep gets a low-write window; if the incident persists into the morning, it needs Luc's tap on the Dec 29 pattern (delete re-derivable data at scale).
4. The real production proof on the new build (a full evening slate) never ran. The first-window numbers above are the honest extent of the new build's production evidence.

## Assets

- Rollback snapshot: ~/workspace/beezy/bestbook-witness-rs/rollback-2026-12-30-deploy/
- Wedge evidence: ~/workspace/beezy/follower-deploy/wedge-evidence-2026-12-30/
- Proof log: ~/workspace/beezy/follower-deploy-proof-2026-12-30.jsonl (10:32 to 11:03 UTC; the monitor itself was killed by the runtime restart and later by the quota incident)
- Deploy tooling and probe: ~/workspace/beezy/follower-deploy/
- Pushed branch: beezy-ops/ops-232-hillclimb at c939f2256accd94b06f9301398b0dae566667e93 in lmaynor/mlb-betting
