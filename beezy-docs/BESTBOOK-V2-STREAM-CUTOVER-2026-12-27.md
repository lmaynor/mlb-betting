# BestBook v2, Lane 2 of 2: the stream and the witnesses (OPS-235)

Date: Dec 27-28, 2026. Luc's decision (Dec 27, 20:02 CT): "Upgrade
everything, consumers learn native v2 (Option B)."

## Bottom line

The stream is NOT on v2 yet. Everything needed for the flip is
built, proven, and in place, and the flip itself is a ten-minute
recorder swap that should be run when the production witness
finishes the catch-up it has been fighting all night (about 210
segments behind at 04:02Z, Dec 28; the reasons it kept losing
ground are in the incident section, and the two defects behind
them are fixed). Flipping mid-catch-up was not forced: the task's
own terms call a prepared-but-unexecuted cutover with the timing
stated a success of this lane, and the fallback cost of a bad
flip grows with every hour of un-folded backlog.

What is live now:

- The Rust witness is dual-shape in production. It reads the v1
  series and the v2 series natively, in order (v1 segments, the
  v1 tail, v2 segments, the v2 tail), and it derives the fields
  v2 drops (decimal = 1/prob; american from prob on exchange
  prices) the way the tape's own consumers require.
- The production v2 recorder exists (bestbook-eval/
  bestbook_recorder_v2.py + run_bestbook_v2.sh), supervised the
  same way as the v1 recorder, banking a new series
  (bestbook_stream2_segNNNNNN.jsonl) with its own INV-01
  high-water mark (integrity-layer/state/
  recorder_seg_hwm_v2.json), so the two series can never collide
  or renumber each other.
- The OPS-62 witness coverage guard (INV-11) is v2-aware: a
  witness position in the v2 series measures lag against the v2
  tail and the v2 health log, and the raw-age check reads the
  fresher of the two tails. Without this, the guard would have
  paged a false stale-feed trip forever after the flip while its
  writer-lag leg silently went blind.
- The fallback is written and real: live/
  fallback_to_v1_recorder.sh (stop the v2 recorder, restore the
  fleet registry entry, reset the witness to fold the v1
  recorder's fresh connect snapshots, restart both). The Python
  witness is stood down as a witness fallback under Option B:
  it cannot parse v2 update prices, and its fallback script now
  says so at the top. The fallback pair is (v1 recorder restart
  + dual-shape Rust witness). A full-stack revert (v1 recorder +
  Python witness) stays possible because the v1 series remains
  on disk, frozen, if the v1 recorder is ever stopped for good.

## Parity numbers

V1 regression (the updated witness must not change v1 output):
replaying segment bestbook_stream_seg8474.jsonl.gz (188 records,
the five league connect snapshots plus updates, 269 MB) through
the pre-change binary and the dual-shape binary produced
byte-identical tapes: 204,619 all-league rows and 82,001 NBA
rows, cmp clean on both files. The later robustness build
(write-retry, below) re-ran the same segment with identical
counts (204,619 / 82,001) and a self-determinism byte check.

Cross-format replay (the step-1 proof): the banked v2 shadow
minutes (Dec 27, 23:03:40Z to 23:38:25Z) replayed through the
updated witness, against the v1 production segments over the
same window (from the 22:16:35Z connect) replayed through the
same witness, final boards reconciled as of the v2 side's last
change (23:28:41Z; the v2 replay was stopped ~10 minutes early
by the runtime restart, see incidents):

Both boards are true board states (the v1 side from the
witness's own board cache after folding seg8472 to seg8515, the
v2 side from its replay tape with removal rows dropped: a
removal row is a tombstone, not a live price, and the first
extraction kept 153,048 of them as phantom live keys; that
artifact, not the witness or the feed, produced the first
comparison's apparent divergence, and the corrected numbers
below are the lane's result).

- Common keys: 519,010. Probabilities identical on 456,316
  (87.9%), within 0.0001 on 8 more, beyond on 62,686 (12.1%).
  The beyond class was sample-classified against the v1 fold
  tape (300 of 300 sampled keys): every one is a v1-side price
  change in the ~90 seconds after the v2 replay stopped
  (23:28:41Z cutoff vs the v1 fold's 23:30:11Z end, at peak
  evening flow). Zero genuine probability divergences in the
  sample.
- v2-only keys: 19,640. Circa (687) and PropBuilder (9,370)
  are the expected v2-only books. Of the remaining 9,583, a
  200-key sample classifies 93.5% as prices removed on the v1
  side in the same post-cutoff 90 seconds, 5.5% as snapshot
  line-universe differences (lines the v2 snapshot carried
  that the v1 board never held during the window; examples:
  NHL player_goals props for Vasily Podkolzin and Philip
  Tomasino, CFB ARIZ-DUKE player props for Giovanni
  Richardson), and 1% (2 sampled keys, named in the working
  papers) as removed inside the window on v1 with no v2-side
  removal found; the traced re-add pattern (below) is the
  likely mechanism, and the class is at most ~100 keys.
- v1-only keys: 7,757, the board-age churn class (the v1 board
  carried 47 more minutes of history into the window).
- Traced proof on individual keys: for three keys traced
  through both raw banks (Devin Vassell assists 3.5 and 7.5,
  Dylan Harper assists 1.5, all fd), the v1 and v2 feeds carry
  the same updates and the same removals within ~100 ms of
  each other, including remove/re-add cycles; a fourth key
  (Ryan Kalkbrenner points 21.5, stake) was traced through the
  v2 replay output itself: applied at the snapshot
  (23:03:41Z, 0.1361) and removed at 23:09:14Z with the
  removal row emitted, matching the v2 bank's removed_prices
  entry to the millisecond.
- quote_ts (book_ts), fee and size differ on many common keys,
  as expected: each side's last genuine change for a standing
  price lands at a different instant on two sockets, and the
  end-time gap moves them further. No identity field
  (event, market, selection) differed anywhere.

Live shadow parity (the step-4 proof): the production v2
recorder file run from a shadow directory for 20 minutes
against the live feed (socket 2 of 3), its bank replayed through
the updated witness, against the v1 recorder's connect segments
from 03:12Z replayed the same way:

The production v2 recorder file ran unmodified (only its
directory differed) for 20 minutes (04:32:21Z to 04:52:22Z,
Dec 28), banking 120,898,485 bytes with live=true throughout
and heartbeats every 15 s carrying all five exchanges in the
books map. Its bank replayed through the updated witness:
2,641 records, 554,599 rows emitted, zero parse skips, final
board 246,685 live keys across 28 books including Circa (345
keys) and PropBuilder (4,127 keys), and the witness's state
carried the heartbeat books map for all five exchanges.
Against the v1 side (the 03:12Z connect's segments folded the
same way; the v1 fold ran ~25 minutes past the shadow's end,
through a live slate): 240,482 common keys, probabilities
identical on 188,220 (78.3%); the beyond-tolerance class
(52,239) is the same end-time-gap mechanism proven on the
main pair, with diffs overwhelmingly at or below 0.012 and
the tail made of game-settlement flips inside the gap.
v2-only keys 6,203 (PropBuilder 4,127 + Circa 345 expected;
residual ~1,731 of post-gap removals and connect-era churn);
v1-only 14,832 (the v1 board's extra 100 minutes of history
and 25 minutes of flow).

Unit tests: 25 cargo tests pass, including five new ones on
captured v2 messages (prices-object parsing with line injection,
decimal/american derivation incl. the prob 0.21 case, embedded
line prices taking the owning line id, v1 prices with a line key
never derived, heartbeat books merge into board state) and the
dual-series tape ordering test.

Derivation accuracy, measured against BestBook's own v1 values
on 812,945 exchange prices sampled from the live bank: derived
american is exact on 99.35% and off by exactly 1 on 0.65%
(BestBook computes from fuller-precision prob than it prints);
never off by more. Decimal is exactly 1/prob of the printed
prob, deterministic within the v2 series, so price identity
comparisons stay consistent inside the series.

## Staleness semantics (step 2 inventory)

Under v2, stamp-only refreshes stop, so a standing price's
book_ts ages. Every reader of book_ts age in the witness and
tape path was inventoried:

- The Rust witness itself: book_ts is used only as the emitted
  row's quote_ts, never as a liveness signal. No change needed.
- The witness supervisor (live_supervisor.sh): liveness is
  state.json mtime plus the pos key; its caught-up test now
  accepts LIVE2 as well as LIVE (both greps updated), so after
  the flip the 180 s stale limit and tape rolls behave the same
  as on v1.
- The OPS-62 coverage guard (INV-11): read the v1 tail's mtime
  and the v1 health log only; fixed to be series-aware (above).
- The state shim (live/write_state_shim.py) and the props taker
  desk's witness reader: both consume the shim state's pos + ts
  (a write-freshness signal), not book_ts. No change needed.
- The v2 heartbeat's books map (each exchange's newest book_ts)
  is banked by the witness into state.json ("books") and into
  the sidecar live/bestbook_books_freshness.json whenever the
  map is non-empty, so any future consumer that needs per-
  exchange freshness has the v2-correct source. On a v1-only
  board the map stays empty and the sidecar absent, which is
  itself the signal that no v2 heartbeat has been seen.
- Consumer-side quote_ts age reads outside the witness tree
  (the RFQ runners' leg-age bound is the known one) are NOT
  changed by this lane; they are flagged here by name as the
  known stale-signal risk Luc's freshness decision already
  covers: under v2 a standing price's quote_ts ages while the
  price stands, so any bound tuned on v1 stamp-refresh behavior
  will read v2 legs as staler than they are.

## Incidents during the lane (all Dec 27-28 night)

1. The production witness was livelocked when the lane started
   (the Dec 27 cutover's follower killed every ~183 s by the
   supervisor's stale check, re-folding the same ~37 GB backlog
   each time). Fixed with mid-poll checkpoints in the follower
   (state written every ~20 s of fold, board cache every ~180 s
   after tonight's cadence cut) and by recovering from the
   22:01Z board cache, whose position matched the stuck position
   exactly.
2. Disk quota (EDQUOT) wall: the livelock's duplicate
   re-emission (101 GB of rolled tape) plus normal growth put
   the tree at its quota; writes then failed in bursts. At
   02:32:50Z the v1 recorder died on a quota write (feed gap
   02:32:50Z to ~02:39:30Z; the reconnect's snapshots restored
   the board, the gap is update history only). The 35 GB NBA
   duplicate roll was deleted (its content is reproducible from
   the banked stream segments; replay determinism was proven
   byte-for-byte the same night). The 66 GB all-league duplicate
   roll is still uncompressed on disk: two gzip attempts died on
   the same quota wall, and the partial .gz was removed. Named
   as an open item below.
3. gcloud was broken by the VM replacement (~02:16Z): 1,188
   files were missing from ~/google-cloud-sdk (including
   generated_clients/apis/apis_map.py), so every Secret Manager
   read failed and the recorder supervisor could not restart the
   recorder. Repaired by restoring exactly the missing files
   from the official 592.0.0 tarball (the installed version);
   no existing file was overwritten. gcloud --version and the
   secret read verified after the restore.
4. The dual-shape binary reached production earlier than
   planned: it was built into the shared target/release path,
   and a supervisor restart during the quota crash loop picked
   it up. It has run the production fold since ~02:29Z with
   zero parse skips; the v1 byte-parity regression above is the
   proof it changed nothing on the v1 series.
5. The follower crash loop's mechanism, found and fixed: a tape
   write that hit the quota panicked the follower (witness.rs
   used .expect() on writes), and every restart rewound the
   fold to the last board-cache save. Fixes shipped in the
   witness: tape writes and flushes retry transient failures
   for ~60 s instead of panicking, and the mid-poll board-cache
   cadence went from 600 s to 180 s so a restart loses at most
   ~3 minutes of fold. Deployed by unit restart at ~04:01Z with
   the supervisor's LIVE2 grep fix.
6. A runtime service restart at ~03:10Z killed the v2 replay
   ~10 minutes before its window ended and bounced the v1
   recorder for ~1 minute (watchdog relaunched it; snapshots at
   03:12Z). The parity comparison was therefore made as of
   23:28:41Z instead of 23:38:25Z, with the v1 side's
   post-cutoff changes excluded as a named class.
7. The v1 recorder died a second time at 04:29:58Z, on a quota
   write inside its own health log, and a later runtime restart
   took its supervisor with it; nothing relaunched it. This
   lane relaunched the supervisor the registry way at ~05:11Z
   (recorder live within the minute, snapshots banked). Feed
   gaps: ~2.5 min at 05:09-05:11Z, plus the 04:29-04:3x stretch
   until the watchdog's relaunch landed. Separately, six stream
   segments existed in both plain and gzipped form with ALL SIX
   .gz files truncated (the recorder's gzip threads orphaned by
   the night's process deaths): seg8000, seg8637, seg8642,
   seg8644, seg8649, seg8660. The witness reads the .gz form
   when both exist and would have wedged on seg8660's
   incomplete deflate stream when its catch-up arrived there.
   The six truncated .gz files were deleted; the plain files
   are complete and authoritative (seg8660's tail verified
   byte-clean). A re-sweep of the seg84xx-seg86xx .gz files was
   running at report time (the first sweep's output was lost
   with a /tmp wipe); its result lands in the lane's working
   papers at bestbook-v2-parity/gz_sweep.txt, and any further
   truncated archive it names should be deleted the same way
   (the plain sibling, where one exists, is authoritative;
   a truncated lone .gz would be a data-loss item).
8. Long witness folds died silently three times during the
   parity work (twice at a mid-poll board-cache save, which
   logs a save failure and then the process is gone; the
   working hypothesis is memory pressure at the 157 MB cache
   serialization alongside the production follower). The
   production follower, which saves the same cache on the
   180 s cadence, has not died this way since the write-retry
   deploy; the pattern is named here because a fold that
   cannot finish a cache save cannot be trusted to resume
   warm, and the parent may want the cache save made
   incremental or the failure made loud.

## The flip, when the parent or Luc calls it

Preconditions: production follower within a few segments of the
live edge (state.json pos on the newest v1 segment or LIVE),
shadow parity clean (above), disk headroom above ~15 GB.

1. Restart the witness unit once (already done for the
   robustness build; the dual-shape binary is live).
2. Back up fleet/registry.json to registry.json.bak-ops235.
3. Stop the v1 recorder: create bestbook-eval/BESTBOOK_DONE is
   NOT the mechanism (the supervisor removes it at start); kill
   the run_bestbook.sh supervisor first, then its python child,
   so the loop cannot relaunch it.
4. Start the v2 supervisor the registry way:
   cd bestbook-eval && setsid nohup bash run_bestbook_v2.sh.
5. Repoint the registry's bestbook-recorder entry: launch to
   run_bestbook_v2.sh, match pattern to bestbook_recorder_v2.py,
   proof path to bestbook_feed_health_v2.log.
6. Verify for the first stretch: v2 health log live=true and
   heartbeats carrying the books map; the follower's pos
   crossing from the v1 tail (LIVE) to v2 segments to LIVE2;
   Circa and PropBuilder rows appearing on the tapes; the
   coverage guard quiet; the witness lag shrinking.

Fallback: live/fallback_to_v1_recorder.sh, triggers and
authority named in its header.

## Open items left by name

- The recorder flip itself: prepared, unexecuted, waiting on
  the witness catch-up (see bottom line).
- The 66 GB uncompressed duplicate tape roll
  (live-odds-measurement/bestbook_books.jsonl.20261228T021121Z
  .jsonl): compress or delete when the quota allows; it is a
  livelock duplicate of banked segments, not unique data.
- The integrity test suite was already red before this lane
  (baseline 4 failures + 15 errors on the Dec 27 backup of the
  guard file; with this lane's guard edit, 3 failures + 15
  errors, no new failures; the errors are pre-existing fixture
  problems in unrelated test classes).
- The witness's books sidecar has no consumer yet; it is the
  v2-correct freshness source when one is built.
- The RFQ leg-age bound under v2 stamp aging (above) is the
  parent's and Luc's freshness decision, not this lane's.
