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

## Restoration in progress — Dec 30, 2026 (interim note, ~06:10Z)

A parallel-fold restoration was started at 04:19Z (run5, seeded from
the production cache at seg9262, rendezvous end of seg9306). It did
not complete: a VM replacement at ~05:11Z killed the three shard
workers (they had reached ~seg9288), and at 06:06:15Z the entire
bestbook-witness-rs/catchup/ directory — run5 plus the Dec 29 run2-4
artifacts — was deleted by an actor outside this lane (no witness
script references that path; shadow/ and soak/ were untouched). The
fold work is re-derivable and nothing canonical was lost, but the
deletion is recorded here because it destroyed in-flight restoration
work.

A fresh fold (run6) was launched at 06:09Z from the production cache
at seg9289 @ 132,419,646 (109,030 lines), rendezvous end of seg9331,
in ~/workspace/beezy/fold-run6/ (workers pids 29967-29969). That
directory is LIVE RESTORATION WORK, not scratch: do not delete it
while the fold is running. The production follower, left to itself
overnight, is not closing: it sat at seg9289 against live seg9341
(lag 52) at 06:08Z, having lost ground to two hard-ceiling roll
restarts (05:28Z and 06:07Z) and to heavy VM contention from other
lanes' batch jobs (load average 7-9 on 1.5 shared CPUs). Final
cutover results and rate measurements will be appended to this
section when the fold lands.
