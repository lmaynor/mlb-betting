# Witness Catch-Up and Quota Incident — 2026-12-29

Outcome in plain words: the workspace write quota that had locked the
BestBook witness out since the morning of Dec 29 is cleared, the witness
follower has closed its entire backlog and is tailing the live stream
(position key LIVE, segment lag 0, verified 17:55Z), and the BestBook v2
recorder flip gate (catch-up closed) is now MET. The flip itself was not
authorized and was not performed. No canonical tape was deleted at any
point in this lane.

## 1. The parallel fold is proven (inherited from the prior lane, re-verified where this lane relied on it)

1. Patched vs original binary replay of seg8700+8701 (537 MB, 2,416
   records, 59,286 emitted rows): byte-identical tapes.
2. Three-shard fold from a real 83,932-line cache over 3 segments vs an
   unsharded reference: per-line row subsequences byte-identical for
   every line in both tapes; totals exact (all 652,961 = 216,523 +
   213,179 + 223,259; NBA 227,190 = 76,864 + 73,175 + 77,151); zero
   partition violations; comparison on raw emitted rows including
   removed=true rows.
3. Merged cache per-line identical to the reference cache (84,999 lines;
   pos/live/seq/books all equal), after fixing a real bug where
   merge-caches initially dropped live/seq.
4. Production cutover 1: the follower loaded the merged cache (108,589
   lines at seg8779 end) and folded forward normally.

This lane added two more production cutovers on the same machinery
(rounds 3 and 4 below); both merged caches loaded cleanly in the
production follower (106,072 lines at seg8900 end; 134,067 lines at
seg8960 end) and the follower folded forward from each.

## 2. The quota incident and its resolution

State at lane start (~14:43Z): a touch test under ~/workspace/beezy
failed with EDQUOT while df showed 35 GB free. Four uncompressed tape
rolls totalling ~9.7 GB were piled up, plus ~0.8 GB of raw stream
segments whose gzip was blocked; the compression sweep could not free
space because writing a .gz needs free quota while the raw roll still
exists. The witness follower sat at seg8815 against live seg8940 (121
behind, as of 10:23Z).

Luc's decisions, Dec 29, 08:41 CT: (1) pause the recorder about 10
minutes so the sweep can compress the piled-up rolls and clear the
quota; (2) "Compress first, delete only if that fails." Read together:
pause + compress authorized; deleting canonical tape NOT authorized.

Resolution, in the order it happened:

- Re-derivable scratch deleted to bootstrap compression (standing
  Dec 27 rule): Dec 27 witness-validation output only, all under
  ~/workspace/beezy/bestbook-witness-rs/shadow/ — cachetest (249M),
  bench (1.3G), fixpass (4.0G), chain10 (3.7G), chain10f (1.9G),
  rank3 (1.9G), rankbase (1.1G). Total ≈ 14.15 GB. Contents verified
  re-derivable before deletion. No canonical tape, no stream segment,
  and no other lane's files were deleted.
- Rolls compressed and sha256-verified by tape_compress_sweep.py
  (SWEEP_OK lines in live/supervisor.log), biggest first, each roll
  byte-verified before its raw was removed: rolls 095505Z
  (3,043,196,928 → 254,306,171), NBA 102116Z (2,188,428,693 →
  164,639,198), 091756Z (2,234,690,348 → 188,419,712), 085120Z
  (2,267,581,113 → 186,653,824), NBA 145334Z (2,158,827,716 →
  163,118,275), 145557Z (2,153,660,040 → 178,530,034), 145201Z
  (2,216,052,663 → 181,501,614), 151350Z (2,163,731,049 →
  179,773,119). Rolls 144621Z and 150539Z were also compressed in the
  15:04–15:13Z window (their SWEEP_OK log appends were themselves lost
  to EDQUOT; the retention-total drop corroborates).
- Retention total across the two tape stores fell from
  120,337,624,840 bytes (14:54Z) to 116,205,629,230 (15:12Z), against
  the 275 GiB cap (TAPE_CAP_BYTES = 295,279,001,600).
- Final state (17:56Z): touch test passes; ZERO uncompressed rotated
  rolls in either store (only the live tape files themselves are
  uncompressed, as designed).

Honest unknown: the quota mechanism is not fully explained. df on
/home/hatch read 214G used / 35G avail at both 14:42Z and 15:06Z
despite ~28 GB of deletions and verified compressions in between.
Write failures clustered when follower + recorder + workers all wrote
at full rate; successes clustered in low-write windows. Durable
headroom is therefore not guaranteed while heavy emission runs; the
sweep and the retention cap are the standing enforcement, and the
touch test (not df) is the headroom check.

Production robustness finding: the follower's death mechanism under
quota is a stderr panic. A tape write fails under EDQUOT, the follower
tries to log the retry to stderr (redirected to follower.log on the
quota disk), and Rust panics with "failed printing to stderr: Disk
quota exceeded (os error 122)", killing the process; the supervisor
relaunches it from its last cache save. Catch-up workers in this lane
were run with stdout/stderr to /dev/null, which removes that death
vector; the production follower still has it.

## 3. Recorder holes (exact bounds)

The recorder (~/workspace/beezy/bestbook-eval/run_bestbook.sh supervisor
loop) was already dead when this lane began. The ~10-minute pause Luc
approved at 14:41Z in fact landed inside a hole that had already run
4 h 18 m: the recorder had died of the quota itself at 10:23Z, before
the decision. The compression window the pause was meant to create ran
14:44–15:15Z with the recorder restored at 14:46:52Z. All holes in
this incident:

- Hole 1 (quota death): disconnect 2026-12-29T10:23:03.337Z
  (feed-health log: OSError Errno 122 Disk quota exceeded; last segment
  roll seg8940 at 10:22:57Z; the open segment file held 2,754,842 B,
  lost) → reconnect 14:46:52.98Z (recorder_start 14:46:51.92Z,
  segment_index_init seg_idx 8941, hwm 8940; relaunched by a parallel
  lane). Duration 4 h 23 m 49.6 s. No segment numbers are missing; the
  lost coverage is the market activity in that wall-clock interval,
  which was never recorded.
- Hole 2 (VM replacement): disconnect 14:58:31.003Z (code 1006) →
  recorder_start 14:59:36.102Z, connected 14:59:37.606Z, seg_idx 8944.
  ≈ 67 seconds.
- Two EDQUOT micro-disconnects at 15:07:16.203Z and 15:07:54.297Z,
  each recovered by the loop's restart in under a minute.
- Hole 3 (VM replacement): recorder killed with the VM at ~16:44:49Z
  (no disconnect record) → this lane relaunched the loop;
  recorder_start 16:46:01.74Z, connected 16:46:02.65Z. ≈ 74 seconds.

VM replacements observed Dec 29: ~05:01, ~06:52, ~08:52, ~10:22,
~13:00, ~14:58, ~16:44 UTC. The witness unit file was wiped by the
16:44 replacement and restored by the guard (live/guard.log:
unit_installed + service_started, 16:46:46Z), the designed path.

## 4. Catch-up rounds run in this lane

Starting position: follower seg8815 vs live seg8940 (121 behind),
stalled on quota. Round 2's merged state in /tmp did not survive the
~13:00Z VM replacement, so the rounds below were seeded from the
production follower's own cache.

- Round 3 (seed: live cache at seg8830 @ 145,306,229, 14,870 lines;
  shards retained 5007 + 4884 + 4979 = 14,870): three workers folded
  to the rendezvous at end of seg8900 (all exited at pos seg8900 @
  269,027,864, records 4,246,411). Worker rate ≈ 1.4–1.5 segments/min
  each; follower solo ≈ 0.9 segments/min in the same window.
  merge-caches: 35,243 + 35,327 + 35,502 = 106,072 lines, zero
  collisions. Cutover 2 (16:33–16:37Z): worker tape slices past the
  follower's stop position (seg8868) appended to the production tapes
  (+9,264,126,843 B all-tape growth, of which 9,247,355,048 B was the
  dd appends and 16,771,795 B was follower emission during a
  guard-cron restart mid-append; NBA growth +6,535,037,387 B, of
  which 6,527,699,422 B was the dd appends and 7,337,965 B the same
  follower emission; the guard restarted the unit at
  16:36:25Z while appends were running, interleaving bounded duplicate
  rows for positions ≤ seg8868; duplication only, no gaps), merged
  cache installed, follower verified folding from seg8901.
- Round 4 (seed: the seg8900 merged cache, 106,072 lines): workers
  folded to end of seg8960 (all exited at pos seg8960 @ 269,152,247,
  records 4,282,882), surviving the 16:44Z VM replacement by relaunch
  from their own shard caches. merge-caches: 44,588 + 44,639 + 44,840
  = 134,067 lines, zero collisions. Cutover 3 (17:31–17:33Z): slices
  past the follower's stop position (seg8930 @ 232,231,144) appended
  byte-exact (+3,789,991,400 B all-tape; +2,242,331,823 B NBA), merged
  cache installed, follower verified loading it (134,067 lines) and
  folding from seg8961.
- Solo tail: the follower folded seg8961 → live edge uncontended and
  reached position key LIVE at ~17:54Z (live segment seg8986, records
  4,295,588, polls completing).

Final state (17:56Z): follower at the live edge, segment lag 0,
running the pristine production binary (md5
3fdccd2daafbc543c538913fabd4ee93, never modified; the shard patch
lives only in target-shard/). Recorder running (loop PID 1721,
recorder PID 1743). ops-232-witness.service active.

## 5. Flip gate

The BestBook v2 recorder flip was gated on the production witness
closing its catch-up. That gate is MET as of ~17:54Z, Dec 29, 2026:
the follower tails the live stream with zero segment lag. The flip
itself was not authorized in this lane and was not performed; it
remains Luc's call.
