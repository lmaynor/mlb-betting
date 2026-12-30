# Tape Policy Execution, Dec 30, 2026: the firehose is no longer banked

Luc's ruling (Dec 30, 2026, 09:39 CT): "I don't think we need to
store a lot of tape. For testing and analysis we need a little
bit we can probably drop records older than a minute. It's a
fire hose."

Executed the same day. **160,587,618,231 bytes of banked tape
deleted; the volume's available space went from 34.4 GB (at the
platform cap, writes failing) to 207.2 GB; the standing sweep
now enforces the rolling window instead of compress-and-keep.**

## Inventory before (Dec 30, ~15:40Z, one bounded listing pass)

| Store | Contents | Bytes |
|---|---|---|
| bestbook-eval (raw stream) | 716 segment files (702 .jsonl.gz, 13 raw .jsonl, 1 truncated .gz aside) | 23,606,247,332 |
| bestbook-eval tree total | segments + live stream file + caches + mappings | 24,054,321,152 |
| live-odds-measurement | 1,700 rotated rolls | 80,884,891,094 |
| live-odds-measurement | live tape bestbook_books.jsonl | 845,546,133 |
| live-sniper-signals/nba | 1,454 rotated rolls | 57,802,759,502 |
| live-sniper-signals/nba | live tape bestbook_books.jsonl | 272,388,225 |

The live segment at inventory time was seg9400 (follower
pos.json: LIVE, offset into bestbook_stream_seg9400); the
follower's board state cache (live/bestbook_state_cache.json,
rebuilt 15:41:53Z) carries pos LIVE / seg9400 and nothing older,
so no segment inside the keep window was a resume dependency.

## Follower state (step 2: verified, no kill needed)

The two-follower state the quota-recovery lane left had already
resolved before this run: a /proc scan found exactly one
bestbook-witness-rs process, the roll the orphan had been
appending to (20261230T112913Z) is a static .gz with a stable
size and mtime, and no process holds any tape file open besides
the one follower and the stream recorder. End state, checked
repeatedly through the run:

- Exactly one production follower on the old build, binary md5
  3fdccd2daafbc543c538913fabd4ee93.
- follower.pid accurate at every check (5512, then 8794 after
  the supervisor's own roll restart at 15:41:41Z).
- Position LIVE and advancing: records 4,424,315 to 4,424,376
  in 30 s across a segment cut (seg9401 to seg9402).
- The deploy rollback snapshot
  (bestbook-witness-rs/rollback-2026-12-30-deploy/,
  179,683,328 B) is intact and untouched.

## What was deleted (under the sweep flock, every file logged first)

Deletion ran under live/.sweep.lock so it could not race the
sweep; the per-file log is /tmp/tape_deletions_20261230.jsonl
for this run, and the standing machinery logs to
live/tape_retention_manifest.jsonl from here on.

- Rotated rolls, both stores: 3,153 files, 138,647,058,023 B.
  Every roll group older than the newest stamp per store, in
  every form (raw .jsonl, .jsonl.gz, truncated asides). The
  compression backlog raws were deleted outright; no writes
  were spent compressing anything.
- Stream segments: 660 files, 21,940,560,208 B. Every segment
  outside the keep set below.
- Total: 160,587,618,231 B (~149.6 GiB). Zero files skipped.

## What was kept, and why

- Live tapes (both stores) and the live stream file
  bestbook_stream.jsonl: the window itself, still being written.
- Newest rotated roll per store: live-odds-measurement
  20261230T154141Z.jsonl.gz (65,696,015 B, created by the
  supervisor's roll mid-run) and live-sniper-signals/nba
  20261230T152614Z.jsonl.gz (40,592,573 B).
- Newest two cut segments (one more than the machinery keeps,
  as a margin against a cut landing mid-run): seg9399.jsonl.gz
  (22,532,739 B) and seg9400.jsonl.gz (29,938,002 B).
- The one bounded test sample: the frozen Dec 29 peak-hour
  corpus, stream segments 9189-9243 in bestbook-eval, 55 files,
  1,643,154,385 B, plus its harness tree
  ~/workspace/beezy/hillclimb-follower/ (2,045,984,768 B
  whole-tree; the harness subdir alone lists 3,685,179,392 B
  because corpus files are hardlinked, counted once in the
  tree total).
- Untouched by design: journals, decision logs, CLV/state
  databases, the S2 runner's files, rulings, reports, the
  follower's board cache and state, the rollback snapshot.

## Machinery change (step 4)

- tape_retention_cap.py rewritten: it now enforces the rolling
  window (rolls: live file + newest stamp group per store;
  segments: live file + newest cut segment + corpus
  9189-9243). The 275 GiB cap (TAPE_CAP_BYTES) and the
  compress-first rule are gone. The fail-closed discipline is
  kept: manifest opens first, every deletion is manifest-logged
  and fsynced before the unlink, first failure stops the run
  loudly. A 900 s age guard protects any group whose newest
  file is still fresh (a writer may still be appending).
  enforce_cap() remains as a deprecated alias for
  enforce_window(), so existing callers (the sweep hook, the
  standalone daily run) execute the window instead of failing.
- tape_compress_sweep.py rewritten: same filename, CLI, lock
  and exit codes (live_supervisor.sh launches this path
  per-roll via systemd-run and periodically ~5 min); it now
  enforces the window through the retention module and
  compresses nothing. --one scopes enforcement to the rolled
  file's store or to the stream.
- live_supervisor.sh was NOT edited: it is a running bash loop
  and in-place edits are unsafe. It still launches the sweep
  per roll and periodically, which is all the new machinery
  needs; its roll-time transient unit name (ops232-gzip-*)
  and its header comments about compression are now stale
  names only.
- Proof it fires: three planted files with 2 h-old mtimes (a
  raw roll, a gz roll, segment seg1000) were deleted by a
  standalone sweep run at 15:46:47Z with manifest records
  written before each unlink; a fourth plant with a fresh
  mtime (old stamp) survived on the age guard and was removed
  by hand after the test. At 15:47:04Z the supervisor's own
  periodic sweep ran the new code and completed clean
  (deleted=0). All keepers verified on disk after both runs.

## Verification (step 5)

- Touch test under ~/workspace/beezy: passes.
- Bulk probe: 100 MiB write + fsync in a scratch path on the
  home volume succeeded; probe removed.
- statvfs available: 207,235,022,848 B (~207.2 GB), vs 34.40 GB
  in the Dec 30 diagnosis at the cap. (The diagnosis showed
  the cap itself is invisible to df; the estate now sits
  ~160 GB below the occupancy that was failing, and the
  window holds the firehose near ~1.8 GB, so tape can no
  longer refill the volume.)
- After totals: bestbook-eval 2,182,246,400 B;
  live-odds-measurement 232,996,864 B (live tape regrowing
  from the 15:41 roll); kept rolls + segments under retention
  accounting: 1,801,913,714 B.
- Runner view (TapeConsensus's own files): newest emitted row
  1.8 s old on both normalized tapes (8 MB tail samples,
  ~13,000 rows each); follower position LIVE.

## Other tape-like stores: listed, NOT deleted

Luc's ruling names the BestBook firehose. These stores sit
outside it and were left exactly as found:

- live-sniper-signals/nba/props_taker_desk/: 4,854,829,056 B
- live-sniper-signals/nba/data/: 2,780,377,088 B
- Kalshi NBA poller live files in live-sniper-signals/nba
  (nba_kalshi_books.jsonl, fastml, prop books): ~0.46 GB,
  current files still being written by their pollers
- mak02-participation/: 4,326,027,264 B;
  mak02-participation-s2/: 1,161,342,976 B (RFQ captures)
- bestbook-v2-parity/: 1,603,792,896 B (v2 parity capture)
- live-sniper-signals/gate-a-capture-2026-12-03-tnf/:
  83,169,280 B

## Standing tradeoffs and notes

- By design now: if the follower falls more than one cut
  segment behind (the Dec 29 failure shape), the unfolded gap
  is deleted before it can fold and the normalized tape jumps.
  That is the ruling's intent; a future gap of this shape is
  the policy working, not a new defect.
- The Jan 20 reads that planned to use banked rolls
  (OPS-223/225/226) no longer have that history. The ruling
  supersedes those plans for tape; flagged for the parent.
- The recorder still gzips each cut segment (wasted writes,
  harmless: the sweep deletes segments in either form).
  Changing the recorder was out of this run's scope.
