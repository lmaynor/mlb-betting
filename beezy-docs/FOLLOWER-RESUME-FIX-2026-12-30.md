# Follower Resume Fix, Dec 30, 2026: reproduction cleared the build, heartbeat added, redeployed and proven in production

## Verdict in plain words

The follower build that was rolled back on Dec 30 morning (hill-climb
tip c939f22) is not defective. Run against the exact store it wedged
on, under both the live-stream and the dead-stream production
conditions, it polls correctly in every phase. The rollback was a
misread: the recorder's stream had died in the same runtime restart,
and the follower was sitting correctly idle at end-of-stream with no
way to prove it was alive, because its state file carries no
heartbeat. That one defect is now fixed (state.json gains a per-poll
heartbeat), the fix passed the live-scale acceptance case and the
frozen throughput harness with tape output byte-identical to the
pre-fix build, and the fixed build was redeployed to production on
Dec 30, 17:01Z. A runtime replacement that evening then forced the
store-resume start in production for real, and the resumed follower
was verified polling continuously for over 30 minutes. The
production proof gate the deploy lane set is discharged.

## Reproduction (the arbiter, run before any fix)

Binary: a fresh build of c939f22 in a clean worktree, sha256
3b745d2f66b65fceaa556dc4ceecfcfc5fe323d9d129c391887c7262e0e39b72,
byte-identical to the binary the Dec 30 deploy used. Store: the
exact wedge store copied out of production live/ (base 16,442,339 B
+ delta 35,724,037 B; 114,722 lines, committed pos LIVE /
seg9387 / offset 131,462,905 / records 4,417,604). Stream: synthetic
directory holding real corpus records at the wedge offsets (the
original seg9387 bytes were deleted by the Dec 30 tape-policy
execution; the store, the position, and the stream mechanics are the
production ones).

- Condition (a), live-rate stream, 30 min: store-resume start
  loaded 114,722 lines (+8,243 delta) and polled continuously;
  a SIGKILL at 12 min was followed by a second store-resume start
  (125,781 lines, +19,707 delta) that resumed 2 records behind the
  kill point (the committed-checkpoint window, by design) and kept
  polling to the end. 848 records folded post-resume. No wedge.
- Condition (b), the exact production conditions: store-resume
  start with the stream static at EOF. The follower folded the 19
  records to EOF and then sat for about 5.7 minutes with position,
  emissions, and state content frozen, exactly the wedge picture,
  while its state.json mtime never aged past 0.3 s: it was polling
  the whole time. On revival it folded new records within one poll
  of the first append. On rotation (live file renamed to
  bestbook_stream_seg9387.jsonl, fresh live file started), the
  position crossed into the new live file with records advancing
  and no stall. No wedge.

## The fix (one mechanism)

Branch ops-232-heartbeat-fix, stacked on c939f22, written by agy
from a brief, diff reviewed line by line by this lane (src/main.rs
only, +21 lines): the follower's state.json gains a "heartbeat"
object written on every poll end, including zero-record polls:
{"poll": N, "last_poll_utc": ISO-8601, "records_last_poll": M,
"at_eof": bool}. Startup and mid-poll checkpoint writes carry the
last completed poll's heartbeat. No change to pos.json, the status
file, the freshness sidecar, or any fold, parse, or store logic.
Commits: 78c219c (brief), 077d155 (heartbeat). Full test suite:
35 passed, 0 failed.

## Acceptance (fixed build, sha256 b4395ee7f7936b9220a84b1cbb5a6b1d80c2ff226f24b1f6349abb2b3d27ded2)

- Live-scale store-resume case (fresh copy of the wedge store,
  114,722 lines + multi-MB delta): 8 min live, 6 min induced
  starve, 8 min live, then the run's kill arrived unplanned as a
  runtime restart that killed the follower mid-run; restarted by
  hand on its grown store (127,637 lines), it resumed and polled
  to the end of the window (35+ min of polling across the run).
  During the starved stretch the heartbeat advanced one poll per
  2 s (poll 246 to 306 over two sampled minutes) with
  records_last_poll 0 and at_eof true throughout, while position
  and emissions stayed frozen: a starved follower is now
  distinguishable from a wedged one in the state content itself.
- Frozen hill-climb harness spot-check (one full chunked run,
  label hbfix, co-tenant load disclosed in the run JSON): 4.587x
  overall, worst chunk 3.403x, peak RSS 276.8 MB, against the
  adopted tip's predicate runs at 3.309x and 3.957x (worst chunks
  1.986x and 2.966x, peak RSS 275.0 MB). Tape parity exact:
  sha_all 36a527e23d369ce5457af81b7584f75d91a3bc96c6aba2fa3b5e27d2bc498cd3
  and sha_nba 3f0a9e44bbb02a3f43ac442474195b98f9c8d8816f62c18e45ef77f9a54879f8,
  identical to both adopted-tip runs. The heartbeat change costs
  nothing measurable in throughput or output.

## RSS verdict (honest comparison)

The 450 MB replay bar was calibrated on the harness's from-empty
board, where both the old and new builds peak at about 275 MB; it
does not describe a production standing board for either build.
On production-scale standing boards the readings are: old build
about 880 MB steady at about 117k lines and 967 to 990 MB at
about 128k lines after its Dec 30, 16:58 restart; new build 665 to
685 MB at 114.7k lines right after load, 815 to 890 MB at 123 to
129k lines under active emission in the reproduction and
acceptance runs, and 914 to 983 MB in production window 1 and
about 1,060 MB after the window-2 catch-up at about 134k lines.
At like board sizes the new build is not heavier than the old;
the footprint grows with the standing board, which is a property
of the board, not of this build.

## Redeploy (Dec 30, 17:01Z)

Pre-flight: write test passed; production caught up (pos at the
live tail, seg_lag 0); old build md5 3fdccd2daafbc543c538913fabd4ee93.
One precondition found in pre-flight and handled: the stale wedge
store still sat in production live/; at about 6 h old it exceeds
the store age limit (3,600 s) and the startup order tries the
store before the legacy cache, so leaving it in place would have
produced an age-ignored store and an empty-board start. It was
moved into the fresh rollback snapshot, clearing the proven
legacy-cache migration path. The Dec 30 rollback snapshot
(rollback-2026-12-30-deploy/) is untouched; a fresh snapshot
(binary, supervisor, cache, pos, state, plus the moved wedge
store) sits at rollback-2026-12-30-resume-fix/. Binary and the
Build 1 supervisor were installed by atomic rename and the unit
started: the follower migrated the current legacy cache (129,223
lines, pos seg9418) and was at the live tail within a minute.

Verification window 1 (migration start, 31.6 min, 127 samples at
15 s): alive throughout, heartbeat poll 18 to 959 strictly
increasing, tape head age median 1.47 s and max 5.63 s, follower
at the live tail (seg_lag 0), RSS 914 to 983 MB.

Forced store-resume (window 2): a runtime replacement at 18:58:34Z
killed the unit and wiped the unit file before this lane's
deliberate restart could run; the guard restored the unit at
19:01:28Z and the follower's start at 19:03Z took the store-resume
path in production, loading its own base+delta store (134,071
lines + 13,760 delta, pos seg9447, 60 records behind the last
pos.json, the committed-checkpoint window). Verification window 2
(119 samples at 15 s over 29.6 min of sampling; the follower itself
polled continuously from 19:03Z past the 30-minute mark): alive on
one pid throughout, heartbeat poll 0 to 880 strictly increasing,
tape head age median 1.47 s and p95 2.34 s after the opening
catch-up (max 45.7 s, in the first samples), RSS steady at 1,056
to 1,062 MB, position at the live tail (seg_lag 0). The
store-resume path is proven in production.

## Push

Fix commits pushed to beezy-ops/ops-232-hillclimb in
lmaynor/mlb-betting via the Git Data API route: the branch moved
from c939f22 to 077d155642a05f6b7ce78ea530f2dda44e37faba, both
commits recreated parent-first with exact SHA matches, read-back
verified. This report and the OPS-232 registry step note are
pushed to beezy-ops/reference-docs-2026-12-27 under beezy-docs/.

## End state

Production runs the fixed build (sha256 b4395ee7...) under the
Build 1 supervisor; the tape is live on the new build with the
store-resume path proven in production, not only in the harness.
The S2 re-arm lane can treat the tape as verified on the new
build. Rollback assets: rollback-2026-12-30-resume-fix/ (and the
untouched rollback-2026-12-30-deploy/).
