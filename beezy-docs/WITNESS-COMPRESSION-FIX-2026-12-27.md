# Witness compression and roll fix (OPS-232), 2026-12-27

Luc adopted all three recommendations from the Mac Sonnet worker's
diagnosis (ROLL-COMPRESSION-DIAGNOSIS-2026-12-27.md, branch
beezy-ops/sonnet-roll-compression-rootcause) on Dec 27, 2026 at
21:02 CT. This lane implemented them in
~/workspace/beezy/bestbook-witness-rs/. The Rust follower was NOT
changed; every fix is supervisor-side or in the new sweep script,
as the adopted policy preferred.

## What was wrong (confirmed on the VM, not just from code)

- The roll was the only path to compression, and its gates could
  stay shut forever: the fresh-cache gate applied at every size,
  so the "4 GiB ceiling" was not a ceiling. Tonight the live odds
  tape reached 10 GB under repeated ROLL_DEFERRED at cache_age
  ~2,500 s before a roll fired; the Dec 27 files reached 66 GB and
  39.7 GB the same way.
- When gzip did run, it was a `nohup gzip &` child of the witness
  unit (KillMode=control-group): unit restarts killed it mid-file,
  nothing checked its exit status, and nothing re-compressed the
  orphans. roll.log holds two "Disk quota exceeded" gzip deaths
  from tonight alone.
- **Every legacy rotation's .gz twin that the sweep has checked so
  far was truncated.** All 11 small odds rotations and all 4 small
  sniper rotations carried a .gz twin; every one failed the
  byte-for-byte verification. The standing warning stands proven:
  those .jsonl files were the only complete copies. The sweep
  preserved each bad twin under a `.truncated-<stamp>` name
  (bytes kept, nothing deleted) and compressed fresh.
- The catch-up signal was the follower's state.json key, which
  reads "LIVE" from the moment of a restart (write_state runs
  before the first poll folds anything; diagnosis addendum 1).
  At deploy time the follower was ~193 segments behind while its
  state claimed LIVE.

## What changed

### 1. tape_compress_sweep.py (new): compression independent of the roll

- Scans both tape stores for rotated `bestbook_books.jsonl.<stamp>.jsonl`
  files older than 5 minutes, ascending size, one at a time,
  flock-serialized.
- Per file: sha256 the original; if a .gz twin exists, verify it
  by full decompress + hash compare. Verified twin -> delete the
  .jsonl, log SWEEP_OK_EXISTING. Failed twin -> rename it aside to
  `.truncated-<stamp>` (preserved), compress fresh, verify the new
  copy the same way, move it into the canonical .gz name, only
  then delete the .jsonl, log SWEEP_OK.
- No twin: compress to `.gz.part`, verify, rename, delete, log.
- Any failure (compress, verify, low free space under 2 GiB)
  logs SWEEP_FAIL / GZIP_FAIL to supervisor.log and stops the run.
  Nothing fails silently.
- Runs only as a systemd-run transient unit (per-roll and
  periodic launches from the supervisor, plus the manual relief
  run), i.e. outside the witness unit's control group, so a
  witness restart cannot kill it. Compression is gzip -1.

Synthetic proof before any production file was touched: three
seeded cases in a scratch store (no twin; good twin; truncated
twin) all behaved per policy, and the low-free-space refusal
(F7) fired correctly when the scratch store sat on the small
/tmp tmpfs.

### 2. live_supervisor.sh: hard ceiling, real catch-up signal, sweep wiring

- HARD_ROLL_BYTES is now 2 GiB and is checked FIRST in
  maybe_roll: at 2 GiB the tape rolls on size alone, regardless
  of cache age or catch-up state (log line ROLL_DUE_HARDCEILING).
- caught_up is computed from pos.json by a new seg_lag() helper:
  live_seg number minus the position key's segment number
  (-1/unparseable counts as not caught up). It drives both the
  roll suppression and the stale-output limit (180 s only at lag
  0; 7200 s while behind). The state.json "LIVE" grep is gone
  from both places.
- maybe_roll evaluates BOTH tapes per pass (the old early
  `return`s are `continue`s); only an actual roll returns.
- roll_one no longer starts `nohup gzip &`. It launches the sweep
  for the rolled file as a systemd-run transient unit
  (ops232-gzip-<stamp>); a launch failure logs GZIP_ALERT and the
  periodic sweep retries the file.
- Every ~5 min the supervisor launches the periodic sweep
  (ops232-tape-sweep) if none is active; every ~10 min it logs
  TAPE_STATUS with both tape sizes, seg_lag, and cache_age.
- No Rust change was needed, so no rebuilt binary is staged and
  nothing awaits a deploy decision on that front.

Function-level proof: a harness sourced the new supervisor's
functions verbatim (process control stubbed) and exercised
maybe_roll: seg_lag returned 196 / 0 / 0 / -1 for behind / equal /
LIVE-key / missing pos.json; a 2.2 GiB tape with lag 196 and a
stale cache rolled via ROLL_DUE_HARDCEILING; two 600 MB tapes
with lag 196 were BOTH logged ROLL_SUPPRESSED_CATCHUP (no early
return); lag 0 with a stale cache deferred; lag 0 with a fresh
cache rolled normally.

### 3. Deploy (done, verified live)

The new supervisor was written to live_supervisor.sh.new and
moved over the old file atomically (a running bash reads its
script by offset; an in-place rewrite could corrupt it), the old
copy kept as live_supervisor.sh.pre-20261227-fix, and
ops-232-witness was restarted at 2026-12-28T03:09Z. Before:
pos seg8457, live seg8650. Within seconds the new supervisor
fired a REAL hard-ceiling roll on the production odds tape:
`ROLL_DUE_HARDCEILING ... size=2527716768 seg_lag=193
cache_age=259s` at 03:09:24Z, rolled it, relaunched the follower
(pid 74342). The new follower's emitted count advanced
97,279 -> 313,530 in 30 s and its position advanced; the service
stayed active. ROLL_SUPPRESSED_CATCHUP lines now carry the
pos.json seg_lag (201-202 in the samples).

A VM replacement at ~03:11Z (uptime reset; the runtime does
this) killed the first relief sweep mid-file and restarted the
witness at 03:12:15Z via the guard path; the NEW supervisor came
up with it (its seg_lag log lines are in the log from 03:13Z),
and the follower was emitting normally (719,708 and advancing at
03:14Z). The relief sweep was relaunched and resumed where it
had stopped; the interrupted file completed and verified.

## Immediate relief run

Launched supervised (systemd-run unit ops232-tape-sweep-relief)
over the full backlog: 19 rotations at launch (odds: 11 small
~540 MB, the 39.7 GB and 66.0 GB Dec 27-28 rotations, the
10.0 GB 025317Z rotation; sniper: 4 small ~540 MB and the
5.3 GB 025334Z rotation), plus a 20th, the 2.5 GB rotation the
hard-ceiling roll produced during this lane.

Outcome: **15 rotations completed, 7.52 GB freed; the remaining 5
are blocked on the per-user disk quota, stated exactly below.**

- Completed: all 11 small odds rotations and all 4 small sniper
  rotations (~540 MB each), each compressed, verified
  byte-for-byte, and retired. Every one of the 13 that carried a
  pre-existing .gz twin had a truncated twin (13 SWEEP_TWIN_BAD
  events, zero twins verified). df free space is flat (~35 GB)
  despite the 7.52 GB freed because the live tapes grew by a
  comparable amount in the same window (catch-up re-emission).
- Blocked, in the sweep's queue order: odds 030925Z (2.53 GB),
  sniper 025334Z (5.27 GB), odds 025317Z (10.05 GB), odds
  220141Z (39.73 GB), odds 021121Z (66.04 GB); ~124 GB
  uncompressed in total. The sweep reached the first of them at
  03:20:40Z and gzip died writing its ~215 MB output:
  `GZIP_FAIL ... gzip: stdout: Disk quota exceeded` (03:22:00Z).
  The supervisor's periodic sweep retried at 03:23:04Z and hit
  the same wall (03:24:00Z). Both stops were loud in
  supervisor.log and every original is intact. The device has
  35 GB free; the binding limit is the per-user quota, whose
  headroom tonight measures between ~53 MB (the largest .gz the
  sweep wrote successfully) and ~215 MB (the write that failed).
- The queue is self-rescuing once headroom appears: the periodic
  sweep retries every ~5 min, and each success frees roughly
  12x its .gz size, so clearing the 2.53 GB file funds the
  5.27 GB file's output, and so on up the queue. What creates
  the headroom is outside this lane: the retention cron, or
  Luc's open call on a quota raise / retention rule.

## What is NOT proven

- Catch-up itself: the follower is still ~200 segments behind
  (seg8456 vs live seg8657 at 03:14Z) and closing slowly. This
  lane fixed the signal and the gates, not the follower's fold
  rate; item 2's question (whether catch-up ever closed) is
  answered for tonight: it did not, and the fallback stance Luc
  adopted (keep the Python fallback armed until a check shows
  the follower on the live segment) stands.
- The 03:09Z hard-ceiling roll's own compression unit logged
  SWEEP_SKIP (relief sweep held the flock); the relief sweep
  later reached that rotation itself and was quota-blocked on
  it (see the relief section). It remains queued, not lost.
- Both live tapes sat just under the 2 GiB ceiling at the last
  check (odds 2,012,799,762 bytes; sniper 2,141,905,027 bytes,
  ~5 MB under) and will hard-roll on size alone when they cross;
  their rotations join the same quota-blocked sweep queue.
- gzip -1 was chosen for relief speed; its files run ~10-15%
  larger than the old default-level output. The verified content
  is identical either way (the verification is on decompressed
  bytes).
- The truncated twins preserved as `.truncated-<stamp>` still
  occupy ~0.5 GB in aggregate. They are partial copies of tapes
  whose complete copies now exist as verified .gz; removing them
  is a human call under the tape-safety rule, not this lane's.

## Addendum, Dec 27, 2026: Luc's "do both" executed (21:27 CT)

Luc approved both priming moves: delete the redundant truncated
twins, and raise the quota if a mechanism on this machine
supports it. Both were carried out the same night (Dec 28,
03:29-03:49Z). Outcome first: the twins are deleted, the sweep
chain is running on its own and has retired the first of the
five blocked rotations; the quota is platform-set and cannot be
read or raised from inside this VM.

### Twin deletion (03:29Z)

14 files, 232,269,572 bytes in total (this report's ~0.5 GB
aggregate above was an overestimate). 13 carry tonight's
`.truncated-<stamp>` names from SWEEP_TWIN_BAD events; the 14th
is the older `.truncated-bak` on the Dec 6 rotation, a pre-sweep
artifact. Each file was deleted only after its rotation's
canonical .gz was confirmed present at exactly the byte size in
the sweep's SWEEP_OK completion record for that rotation; all
14 matched. The files (store, rotation stamp, twin bytes):

- live-odds-measurement: 20261206T220907Z 22,253,020;
  20261219T183304Z 12,903,165; 20261220T234356Z 7,397,857;
  20261221T023555Z 19,794,182; 20261221T042920Z 0;
  20261223T025637Z 4,701,624; 20261223T054940Z 22,884,546;
  20261224T015112Z 29,311,178; 20261226T234115Z 7,675,822;
  20261227T041717Z 20,447,232.
- live-sniper-signals/nba: 20261203T013420Z 21,655,621;
  20261218T134707Z 13,991,068; 20261221T023555Z 18,321,265;
  20261227T041407Z 30,932,992.

Nothing else was deleted. No twin lacked a verified canonical
copy, so no file was held back.

### The chain, after the deletion

- 03:30:46Z: a roll-triggered attempt on the fresh 032937Z
  rotation still died on quota; headroom had not yet recovered.
- 03:33-03:34Z: a direct probe (incompressible writes into the
  odds store, removed immediately after) wrote 1,090,936,832
  bytes before EDQUOT, so headroom at that moment was about
  1.04 GiB, far above the 53-215 MB band measured during the
  relief run. Headroom on this box moves with platform-side
  state that is not visible from inside the VM. The probe
  overlapped the 03:33:39Z sweep run, which stopped on its
  first file with no gzip error logged; the probe plausibly
  starved that one attempt. The next run needed no help.
- The 03:39:15Z run, back to back: sniper 032545Z SWEEP_OK
  03:42:10Z (gz 178,772,229; freed 1,976,445,357); odds
  032937Z SWEEP_OK 03:45:04Z (gz 192,441,796; freed
  1,978,776,879); odds 030925Z SWEEP_OK 03:48:40Z (gz
  222,770,038; freed 2,304,946,730). 030925Z was the first of
  the five blocked rotations; it was compressed, verified, and
  retired by the sweep's own path, never by hand. The sweep
  began sniper 025334Z (5,267,194,453 bytes) at 03:48:43Z.
- Remaining queue at this writing: sniper 025334Z (in
  progress), odds 025317Z (10,048,076,720), odds 220141Z
  (39,729,122,415), odds 021121Z (66,042,647,924), plus new
  rotations as they roll. Each retirement frees about 12x the
  next file's output need, so the chain self-funds to the end
  of the backlog.
- Space: start of this addendum's work, df 214G used / 35G
  avail (87%), stores 174G + 53G; after the three completions,
  df 213G used / 35G avail (86%), stores 173G + 52G. The small
  net movement is the live tapes and stream writing against
  the frees; the sweep's own freed counters for the three
  files total 6,260,168,966 bytes, plus the twins' 232,269,572.

### Quota verdict: platform-set, not raisable from inside

- No quota tooling exists on this VM (`quota`, `repquota`, and
  `btrfs` are all absent), no qgroup data is exposed under
  /sys/fs/btrfs, and no hatch or runtime config on the box
  mentions a quota.
- /home/hatch is a btrfs subvolume (subvolid 257,
  subvol=/home/hatch) on the platform's /dev/mapper/rv
  (250 GB device, ~35 GB free throughout), mounted
  compress-force=zstd:3 with no usrquota or project-quota
  mount options. The tape files are root-owned and the EDQUOT
  failures hit root's own writes, so classic Linux user quotas
  are not the mechanism.
- The behavior (a hard EDQUOT at a small, fluctuating headroom
  far below device-free space) is consistent with a btrfs
  qgroup limit placed on the home subvolume by the platform
  that owns the subvolume layout. It cannot be read, let alone
  raised, from inside the VM with the tooling present, and no
  platform-fighting workaround was attempted.
- Luc's realistic levers: the retention rule (his open call
  from Dec 25), a larger home allocation from the platform
  side, or nothing further for this backlog, since the sweep
  chain now self-funds through it.
