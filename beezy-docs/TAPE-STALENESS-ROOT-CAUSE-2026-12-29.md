# Tape Staleness Root Cause — the Lakers Game (HOULAL), Dec 29, 2026

Outcome in plain words: the live odds existed all night and our feed had
them. BestBook's own stream carried fresh Houston at Los Angeles prices
seconds old across more than a dozen books while the game was live. The
break is inside our own house: the Rust witness follower that turns the
raw stream into the tape the S2 runner reads fell about an hour behind
during the evening slate and, at peak volume, processes only at about
the speed the stream arrives, so the gap does not close until the slate
thins. The runner read that stale tape, computed honest ages of roughly
3,100 seconds and more on the Lakers legs, and correctly refused to
price them. Nothing about the venue, the books, or the runner's math is
the problem. The follower's throughput at peak is.

## The traced chain, link by link (measured Dec 30, ~04:05–04:11Z)

1. **Upstream BestBook feed: LIVE, not the break.** The recorder
   (bestbook_recorder.py, up since ~02:52Z) is segmenting normally
   (segment 9304 current at 04:11Z, a new ~269 MB segment roughly every
   2 minutes, feed health `live: true`). In the live segment's tail,
   HOU-LAL full-game moneyline prices were set 33–45 seconds before
   the read across mgm, px, bol, rebet, b105, kalshi, tsb, fliff,
   onyx, hr, dk, fan, novig and more. The marquee game was priced,
   live, in our own stream, the whole night.

2. **Witness follower: ALIVE but ~64 minutes behind. This is the
   break.** At 04:10Z the follower's position was segment 9262 of a
   live segment 9304 (supervisor seg_lag 39–41 all evening). Its
   emitted tape topped out at stream data stamped 03:06:29Z against a
   04:10:26Z wall clock. The freshest HOU-LAL full-game book_ts in the
   tape the runner reads was 03:07:33Z, age 3,818 s, and it was the
   same ~03:07:3xZ for every book at once (polymarket, px, novig,
   kalshi) — the uniform-cutoff signature of a follower position, not
   of books going quiet. Emit-stamp advance measured 03:01:22Z →
   03:06:29Z over ~5.3 wall minutes (~0.95x): at peak the follower
   runs at about stream rate, so a lag earned earlier just holds.
   Timeline of the lag: 0 at the Dec 29 catch-up close (17:57Z,
   verified), already at least 15 segments by 00:54Z as the evening
   slate built, 41 segments by 02:58Z. It bled during the peak
   overlap (full NBA slate plus bowls, NHL, CBB) and then held.

3. **Why it bleeds: restart churn on top of a thin throughput
   margin.** The supervisor restarts the follower at every tape roll,
   and the 2 GiB hard-ceiling roll (adopted Dec 27 for quota safety)
   fires on size alone. At firehose emit rates the follower produces
   2 GiB of tape roughly every 8 minutes, so between 02:54Z and
   04:05Z the supervisor started the follower 15 times. Every restart
   reloads a ~195 MB board cache and re-seeks; mid-poll the follower
   also rewrites that ~195 MB cache in full, 2–9 seconds per save,
   repeatedly (one save at 02:58Z left the mirrored cache 760 s old).
   Each cycle is survivable; stacked on a peak-rate stream they eat
   the follower's entire margin. The known EDQUOT stderr-panic defect
   is present in the follower log's history but is NOT tonight's
   cause: the write test passes, df is healthy, and no quota stall
   appears in tonight's trace.

4. **Runner read path: honest, no second defect.** consensus_tape.py
   reads ~/workspace/beezy/live-odds-measurement/bestbook_books.jsonl,
   the follower's all-sport tape. Keying is correct (rows carry
   ev=KXNBAGAME-26DEC29HOULAL, bb_event=nba:2026-12-29-HOU-LAL) and
   there is no recurrence of the YYMMMDD date defect in tonight's
   path: the dates parse, the event matches, the ages are real. The
   legs showed "zero books / no price source" because their only tape
   presence sat beyond the 1,800 s last-known bound or outside the
   emitted window — a consequence of the lag, not a keying bug. The
   runner's ~3,100 s sampled ages during the Lakers window are
   exactly what a tape running 50–64 minutes behind produces.

## Arm state (OPS-226), read-only finding

ops-226-runner.service is inactive/dead. The 03:45:08Z exit (status 2)
is the second kalshi_429 hard stop; per the activation lane's own
registry note it was not reset again and the arm waits on a read-budget
decision (report S2-CANARY-429-BLOCKER-2026-12-29.md). systemd's
03:45:23Z auto-restart and the clean 03:45:57Z and 04:00:02Z stops are
the activation lane's staged handling. This lane did not touch the
runner: the current down state is owned by that lane's staging and by
the recorded 429 blocker, not by anything in the tape chain.

## What was restored

Nothing was restarted, because the sanctioned remedy does not fit the
failure: the follower is alive and processing, and a restart would
cost it a full cache reload and re-seek and put it further behind.
Verified healthy instead: recorder live, follower advancing, writes
passing (no active quota incident), tape retention inside the cap.
The tape will close to live on its own as the slate thins overnight,
the same way it held lag 0 in lighter windows. The proven fast remedy
is the parallel-fold cutover used four times on Dec 29 (catchup
machinery, byte-identical folds, merged-cache cutovers); it was NOT
run tonight, deliberately: the arm is down under the activation lane
on the separate 429 blocker, so a live tape tonight would quote
nothing, and a cache cutover done ad hoc risks the follower state for
no live benefit. If Luc wants the tape live before tomorrow's slate
regardless, the fold is a dedicated lane, not a side action.

## Post-repair book ages, runner's own view

There is no repair to measure, and this report does not dress the
current numbers up as one: at 04:11Z the runner's view of the live
Lakers game is freshest book_ts 03:07:33Z, age ~3,818 s, against the
upstream feed's 33–45 s for the same lines. Until the follower closes
(or a fold cutover runs), any arm restarted onto this tape will keep
abstaining FV_MISSING on live-game legs no matter what the 429
read-budget decision is. The two blockers are independent and both
structural: the shared Kalshi read budget on the venue side, and
follower peak throughput on the tape side.

## Defects named (not built here)

- **DEFECT A — follower peak throughput.** During a full-slate
  firehose the follower processes at ~stream rate, so any disturbance
  becomes an hour-scale lag that cannot close until volume drops.
  Fix direction: incremental/delta board-cache persistence instead of
  full ~195 MB rewrites mid-poll, and/or the sharded fold as the
  standing live mode rather than an incident remedy.
- **DEFECT B — roll-restart churn.** The 2 GiB hard-ceiling tape roll
  restarts the follower; at peak emit rates that is a restart every
  ~8 minutes, each costing a full cache reload. Fix direction: roll
  the tape without restarting the follower (reopen on signal or
  external rotation), keeping the quota ceiling itself intact.
- **DEFECT C — EDQUOT stderr panic (already on record, still
  unfixed).** A tape write failure under quota can panic the follower
  through its own stderr. Not tonight's cause; named again so it is
  not lost.

## Records

- Traced event: KXNBAGAME-26DEC29HOULAL (Houston Rockets at Los
  Angeles Lakers, Dec 29, 2026).
- Evidence: bestbook_feed_health.log (recorder live), witness
  live/supervisor.log (seg_lag 41 at 02:58Z, 39 at 04:11Z; 15 follower
  starts 02:54–04:05Z), live/state.json (position seg9262 vs live
  seg9304 at 04:10Z), NBA tape tail (freshest HOULAL book_ts
  03:07:33Z), live segment 9304 tail (HOU-LAL prices 33–45 s old).
- OPS-226 registry step note appended in WORKSTREAMS.md.

## Restoration — Dec 30, 2026 (fold cutovers run5/run6; tape live again 08:20Z)

Outcome in plain words: the tape is current again. The production
follower loaded the run6 merged cache at 07:21Z, reached segment
lag 0 at 08:15:50Z, and at 08:19:51Z its newest emitted row was
1.9 seconds behind the stream's newest record. Through the S2
runner's own reader (TapeConsensus over the production tape), the
freshest book timestamps for tonight's slate at 08:20:35Z were
0.4–4.4 seconds old, against ~3,818 s for the live Lakers game at
the root-cause read. Getting there took two fold attempts, one
destroyed by events outside this lane, and the cutover itself
triggered a quota incident that killed the follower repeatedly
(Defect C, below) before it settled.

### How the restoration ran

- Run5 (04:19Z, seed = production cache at seg9262 @ 267,248,618,
  121,691 lines; rendezvous end of seg9306; workers in
  bestbook-witness-rs/catchup/run5): reached ~seg9288 by 05:11Z at
  ~0.55 segments/min per worker under heavy contention (other
  lanes' batch jobs; load average 7–9 on 1.5 shared CPUs). The
  production follower was SIGSTOP-frozen at 04:57Z (pos seg9274 @
  88,961,171) to give the workers CPU; a VM replacement at ~05:11Z
  killed all three workers anyway. Relaunched 05:39Z from their
  shard caches (seg9286–9288) toward a new rendezvous (end of
  seg9321), they were destroyed at 06:06:15Z when the entire
  bestbook-witness-rs/catchup/ directory — run5 plus the Dec 29
  run2–4 artifacts — was deleted by an actor outside this lane (no
  witness script references that path; shadow/ and soak/ were
  untouched). The fold work was re-derivable and nothing canonical
  was lost, but the deletion destroyed in-flight restoration work
  and is recorded here for that reason.
- Run6 (06:09Z, seed = production cache at seg9289 @ 132,419,646,
  109,030 lines; rendezvous end of seg9331; workers in
  ~/workspace/beezy/fold-run6/): folded 42 segments at ~0.61
  segments/min per worker, surviving a second VM replacement
  (~07:02Z) by relaunch from shard caches at seg9318 (lossless;
  the caches were current to the workers' last positions). All
  three workers exited at the rendezvous at 07:18Z, pos seg9331 @
  268,840,425, records 4,376,870, identical across shards.
  merge-caches: 35,237 + 35,509 + 35,102 = 105,848 lines, zero
  collisions, merged cache 161,067,116 bytes at the rendezvous pos.
- Cutover (07:19–07:21Z): production follower stopped at P =
  seg9313 @ 116,101,439 (records 4,371,423), well behind the
  rendezvous. Worker tape slices past P were appended byte-exact
  (final sizes matched the computed expectations to the byte):
  all-sport tape +5,813,249,663 B (to 6,748,946,871 B), NBA tape
  +4,064,211,442 B (to 4,816,376,814 B). Merged cache installed;
  unit restarted 07:21:15Z; follower verified loading the merged
  cache (105,848 lines) and folding from seg9332. The supervisor
  immediately hard-rolled both tapes (the appends had pushed them
  over the 2 GiB ceiling) — the standing design absorbing the
  jump, at the usual price of two roll restarts.
- Solo tail (07:21Z → 08:15:50Z): the follower folded the
  remaining ~21 segments itself and reached seg_lag 0 (supervisor
  TAPE_STATUS 08:15:50Z, cache_age 104 s), position key LIVE by
  08:18Z. Emit-stamp (stream-time) lag closed 5,784 s → 4,460 s →
  1,660 s → 480 s → ~2 s across 07:52–08:20Z.

### The quota incident the cutover triggered (Defect C, live)

The ~9.8 GB of appends landed on top of two large uncompressed
rolls (6.75 GB and 4.82 GB) awaiting compression. At 07:26:47Z a
sweep gzip failed with "Disk quota exceeded" and a spot touch test
failed EDQUOT at 07:31Z while df showed 33 GB free — the same
unexplained quota behavior as Dec 29. The follower then died
repeatedly by the Defect C mechanism, proven from its own log:
"thread 'main' panicked at stdio.rs:1209: failed printing to
stderr: Disk quota exceeded (os error 122)" (most recent instance:
pid 21031, ~07:48Z), with FOLLOWER_DOWN relaunches at 07:27:04,
07:29:24, 07:30:43, 07:31:28Z and intermittently until ~07:48Z.
Each relaunch resumed from a fresh cache (cache_age 11–104 s), so
the deaths cost minutes, not position. Incident handling followed
the standing rule: the spent run6 shard tapes (22,771,558,216 B,
re-derivable; their content was already appended into production)
were deleted at 07:32Z to open headroom — small files (caches,
checkpoints, state, this lane's scripts) were kept — and the touch
test passed immediately after and has passed since. The
compression sweep then drained the roll backlog itself: SWEEP_OK
at 07:42:07 (4.82 GB NBA roll), 08:07:36 (3.26 GB), 08:12:01
(3.99 GB, the roll whose first pass had failed verify), 08:18:08
(6.75 GB, freed 6,187,042,713 B). At 08:20Z the sweep was
compressing the last large roll (7.79 GB, begun 08:18:08Z) with
~21.8 GB of uncompressed rotations still on disk in total and
falling — above the 15 GB standing ceiling but actively draining
through the sanctioned machinery, not stalled. One pattern worth
the build lane's attention: two rolls failed their first verify
("verify_mismatch_after_compress"; one roll's mtime moved ~8
minutes after its roll) and passed on retry, which points at a
writer still holding the pre-roll tape inode during compression —
a roll/relaunch race, named here, not diagnosed further in this
lane.

### Rate measurement (task step 2)

Measured the root-cause lane's way: emit-stamp advance vs wall
clock on the production tape.

- Overnight (thin slate, post-cutover): 6.5x across 07:52–07:56Z
  and 4.5x across 07:56–08:09Z. The follower's byte throughput is
  roughly constant (~2.1–2.5 MB/s uncontended on this VM); what
  changes is the stream's creation rate, which overnight is a
  fraction of the follower's capacity.
- Peak (Dec 29, from the root-cause section): ~0.95x. The fold
  does not change the solo follower's peak throughput at all.
- Verdict for tomorrow's slate: left alone, the follower will
  again sit at ~0.95–1.0x through the peak, hold any disturbance
  (a roll restart, a quota flap, a VM replacement) as a standing
  lag, and starve live-game legs the same way it did on Dec 29.
  The fold must run on a schedule as the standing bridge until
  the structural fixes land: one fold launched before the slate
  (so the peak starts at lag 0) and repeat folds during the slate
  whenever the tape's emit-stamp age exceeds ~600 s. Trigger on
  emit-stamp age, not segment lag: overnight, thin segments span
  ~40 minutes of stream time each, so segment lag understates
  time lag by more than an order of magnitude exactly when the
  box looks quiet (tonight seg_lag read 15 while the tape was
  97 minutes behind in stream time). Cost per fold at tonight's
  rates: ~1–1.5 h of three-worker CPU on a shared 1.5-CPU box,
  plus ~10 GB of transient shard tape that must be deleted the
  moment its slices are appended (see the quota incident above).

### Spec: the smallest permanent build for Defects A and B (not built here)

Defect B first (smaller, and it removes the disturbance the
follower cannot recover from at peak):

- B1. Roll without restart. Teach the follower to rotate its own
  outputs: on reaching the roll size (or on a supervisor signal),
  it closes the current tape files, renames them to the standard
  rolled names, opens fresh files, and keeps folding from its
  in-memory board — no process restart, no cache reload, no
  re-emit window. The supervisor's roll duty shrinks to launching
  the compression sweep for the rolled names; the 2 GiB hard
  ceiling itself is unchanged. This is a small, single-binary
  change in the follower's output layer plus a supervisor
  simplification.
- Settling measurement for B: across one full peak slate, zero
  follower restarts attributable to rolls (supervisor log), tape
  rolls still occurring at the 2 GiB ceiling, and emit-stamp age
  p95 < 120 s across the slate.

Defect A (the throughput margin itself):

- A1. Incremental board-cache persistence. Replace the full
  ~160–230 MB cache rewrite on every save window (measured
  5.3–8.9 s per save tonight, mid-poll, repeatedly) with an
  append-only delta journal: each save appends only the lines
  changed since the last save (upserts and removals, with the
  position header), and a full snapshot is written only on a slow
  cadence (e.g. hourly) or at a fold rendezvous. Load = latest
  snapshot + journal replay. The cache format stays one JSON
  snapshot plus one JSONL journal, readable by the existing
  merge-caches path with the journal folded in.
- Settling measurement for A: cache-save wall time p95 < 0.5 s
  during a peak fold (vs 5.3–8.9 s tonight), and the solo
  follower sustaining an emit-stamp advance ≥ 1.25x the stream
  rate across a full peak slate, returning to seg_lag 0 within
  15 minutes after the peak hour with no fold running (vs ~0.95x
  and never, on Dec 29).

Defect C rides the same build (it fired six-plus times tonight
and is the follower's only death mechanism observed):

- C1. Non-panicking logging. Route the follower's stdout/stderr
  prints through a writer that swallows errors (or redirect
  stderr to a small file on a separate filesystem with rotation),
  so a failed print can never panic the process. Settling
  measurement: with the workspace quota forced full (or stderr
  writes fault-injected), the follower keeps folding and its
  position keeps advancing; zero stdio panics in follower.log
  across 7 consecutive days.

### Records

- Fold state kept: ~/workspace/beezy/fold-run6/ (shard caches,
  checkpoints, state files, merged_cache.json, slices.py,
  runner_view_check.py). Shard tapes were deleted in the quota
  incident (above); their slices are in the production tapes.
- bestbook-witness-rs/catchup/ (Dec 29 run2–4 and tonight's run5)
  was deleted externally at 06:06:15Z; see the run5 note above.
- Production binary untouched throughout (md5
  3fdccd2daafbc543c538913fabd4ee93); the shard patch lived only
  in target-shard/ and in the fold workers. The S2 runner service
  was not touched in this lane.
