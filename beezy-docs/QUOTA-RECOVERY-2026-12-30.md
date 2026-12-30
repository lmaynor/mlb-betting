# Quota Recovery, Dec 30, 2026: small writes restored, bulk writes still failing; stopped per the standing rule

Run Dec 30, 2026, ~11:25-11:40 UTC, under the Dec 27 standing rule (AGENTS.md): touch test is the check, no du sweeps, delete least-important re-derivable material first, compress biggest rolls with byte-for-byte verification before any raw is removed, stop and report plainly if writes still fail.

## State proven at entry

- Trigger: a parent memory append failed with "Disk quota exceeded" at ~11:25Z.
- Touch test under ~/workspace/beezy: FAILED at entry ("Disk quota exceeded") while df showed 33G free (250G disk, 214G used). Fourth straight day of this incident pattern (Dec 27, 28, 29, 30).
- This incident is NOT the uncompressed-ceiling class. Uncompressed rotated tape found:
  - Witness rolls: 1,442,275,689 B (live-odds-measurement, 20261230T110242Z) and 978,579,399 B (live-sniper-signals/nba, 20261230T110258Z), total 2.42 GB. A third roll (20261230T112913Z) was created mid-incident at 1,149,893,346 B.
  - Stream segments: 11 raw .jsonl segments in bestbook-eval totalling 2,973,312,225 B, every one carrying a truncated, unverified .gz twin (2-21 MB against ~270 MB raw; the killed-gzip pattern the sweep doc warns about). Those raws are the only good copies.
  - Total uncompressed rotated: about 6.6 GB. No single roll over 10 GB; total under the 15 GB ceiling. Retention total 141,762,209,135 B against the 295,279,001,600 B cap. Every standing ceiling is satisfied, and writes still fail at bulk scale. The quota mechanism remains unexplained; df is not the check, as recorded Dec 29.

## Deleted (all re-derivable, about 666 MB total)

- bestbook-witness-rs/target (about 1.3 MB) and target-shard (36 MB): cargo build trees. See the self-inflicted incident below before treating target/ as safe to delete.
- rfq-ingress-rs/target, tape-readback-rs/target, tape-scanner-rs/target (inside parents totalling 198 MB, 91 MB, 42 MB): cargo build trees. No process references any of them (checked by pgrep after deletion).
- Scratch and derived-output dirs: rfq-fallback-scratch 151 MB, tape-join-work 143 MB, td-debug-scratch 2.0 MB, wave3-scratch 36 KB.

## Self-inflicted incident inside this recovery (owned, repaired)

Deleting bestbook-witness-rs/target removed the LIVE production follower binary: live_supervisor.sh launches $PROJ/target/release/bestbook-witness-rs, and the rollback at 11:01Z (FOLLOWER-DEPLOY-2026-12-30.md) had installed the production binary at exactly that path. The supervisor's relaunch loop failed with "No such file or directory" from 11:27:24Z to 11:28:09Z. Repair: restored the binary from rollback-2026-12-30-deploy/bestbook-witness-rs.prod and verified it in place, md5 3fdccd2daafbc543c538913fabd4ee93, the documented production build. One follower process (pid 8171) had survived on the deleted inode and kept polling; the supervisor has since launched a second follower (pid 8906) from the restored path, and the log shows poll 34 advancing on seg9392. Two anomalies are handed to the parent as live-service state, not fixed here: follower.pid does not name a live pid, and two followers are running, with the 20261230T112913Z roll still being appended to (1,149,893,346 B at sweep time, 1,167,802,478 B at last check), the same orphan-append anomaly the deploy lane documented at 10:16Z. That roll cannot pass compression verification while it grows. Lesson, restating the Dec 29 rule the hard way: a build tree that contains the live binary's path is not stale, whatever the brief assumes; check the supervisor's BIN path before deleting any target tree.

## Compressions attempted: none completed

- Stream segment seg8918: gzip failed with EDQUOT after under 30 MB written. Raw intact; its truncated twin was renamed aside to .gz.truncated-20261230T112729Z with bytes preserved, per the sweep's twin rule; no raw was deleted.
- The estate sweep (tape_compress_sweep.py) failed on quota twice in the same window, on its own runs: SWEEP_STOP 11:22:50Z on the 0.98 GB NBA roll and SWEEP_STOP 11:29:32Z on the 1.15 GB all-tape roll. A third invocation from this lane was correctly refused (exit 4, another sweep held the lock).
- Compression backlog standing: witness rolls 2.42 GB (plus the growing 1.17 GB roll) and 11 stream segments 2.97 GB, all awaiting a window in which bulk writes pass.

## End state

- Touch test at exit: PASS. Small writes work (this report, logs, tape appends, a 1.3 MB binary restore all landed during the run).
- Bulk writes (about 30 MB and up) FAIL with EDQUOT. Writes are therefore NOT durably restored: any lane that writes at gzip, cache-save, or segment scale can still hit the wall, and the live services write at that scale continuously.
- Per the standing rule, this lane stopped here: nothing canonical and nothing uncompressed-unverified was deleted, and no further deletions were improvised to chase headroom.
- What would actually close this incident class: a diagnosis of the quota mechanism itself (totals sit under every cap we track while bulk writes fail; the failures cluster after heavy write windows), or a standing low-write window in which the sweep can retire the 5.4 GB compression backlog. Both are parent decisions, not recovery-lane improvisation.
