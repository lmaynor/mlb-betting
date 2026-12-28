# Rust witness catch-up verification (shopping list item 2)

Written from git only. Status: PARTIAL VERIFICATION. The decisive evidence (follower.log, guard.log, the live state file, tape sizes, mapping file
time, soak run directories) is on the Beezy VM, not on this branch. This report separates what the branch's own documents and source can settle from
what only the VM can. Nothing was run, restarted, deleted or deployed.

## 1. Plain language first

**Did catch-up close?** There is no record on git that it did, and what is on git points the other way. The Dec 27 cutover report projected it would
close about 22:10-22:40Z. The report's own lag numbers do not support that window: the run that was live when the report was written was closing
at about half the speed of the first run, which puts the close near 23:55Z, not 22:40Z. Then a later document written from data ending about
01:15Z on Dec 28 describes the witness as still at "its catch-up position, hours behind". And the follower's own source records that on Dec 27-28 the
catch-up livelocked, being killed and restarted about every 180 seconds. I have found no document that says it closed.

**Why it kept failing (from code).** The follower writes its state file before it folds anything, and that state says "LIVE" even when it is ~190
segments behind. The supervisor reads "LIVE" as "caught up" and applies a 180-second silence limit to a follower that is really in a long backlog
fold, so it kills it, and each restart re-folds the backlog and re-emits it as duplicate tape. Details in section 3.2.

**Mapping age.** The last good mapping was 16:20Z, so the desk's 6-hour staleness bound passed at 22:20Z. Later documents record a hand-run v2
mapping build that passed its gate, but they give no time for it, so the length of the stale stretch is unproven (section 4).

**The 20:06Z divergence.** Unexplained, and the likeliest evidence is probably gone: the cutover deleted all seven soak run directories, and the
divergence lived in one of them (section 5). I give four candidate mechanisms and the test that separates each. I do not claim one.

**Live tape disk state.** Cannot be read from git. The one thing git does say is that the shopping list reports tapes reaching 66, 40 and 35 GB on
Dec 27 and filling the disk, which would make "disk state" the incident itself. See `ROLL-COMPRESSION-DIAGNOSIS-2026-12-27.md` (item 1).

**Decision needed from Luc.** Whether the 24-hour Python fallback window (it ends about 20:14Z on Dec 28) should be treated as open or extended until the
VM-side checks in section 7 confirm the Rust witness is on the live segment.

## 2. What I read and what I checked

Read: `OPS-232-CUTOVER-2026-12-27.md`, `OPS-232-SOAK-RESTART-2026-12-27.md`, `FEED-SOURCES.md` (BestBook entry and the v2 section), the OPS-232
and OPS-235 rows of `WORKSTREAMS.md`, `witness-src/src/main.rs` (cache save, catch-up checkpoint, poll, write_state, start-up),
`witness-src/diff_shadow.py`, `run_live_shadow.sh`, `reference/bestbook_query.py` (iter_records), `live_supervisor.sh`, and the context lines around the
only post-cutover mentions of the witness I could find (`RFQ-LEG-BUILD-FALLBACK-ANALYSIS-2026-12-27.md`, `BESTBOOK-V2-UPGRADE-2026-12-27.md`).
Searched the whole branch for catch-up, lag and mapping mentions after the cutover.

| Claim | Source | How checked |
|---|---|---|
| Lag table (6,092 s to 3,713 s, then 8,635 s to 7,998 s) | Cutover doc | Taken as reported; I recomputed the closing rates (section 3.1) |
| 75 segments behind at 21:21Z, closing 0.7-1.1 segments/min | Cutover doc | Recomputed the implied close time |
| Catch-up "hours behind" after Dec 28 ~01:15Z | `RFQ-LEG-BUILD-FALLBACK-ANALYSIS`, caveats section | Read in context; it is one sentence in an unrelated analysis, not a lag measurement |
| Livelock Dec 27/28 | `main.rs` comment, lines 455-464 | Read; mechanism traced to `main.rs:691` (section 3.2) |
| Last good mapping 16:20Z | Cutover doc | Taken as reported |
| Soak run dirs deleted | Cutover doc, "Soak stand-down" | Read; whether the divergence run was among them is an inference |

Not available and NOT checked: `live/follower.log`, `live/guard.log`, `live/state.json`, `bestbook_state_cache.json`, `supervisor.log`, tape file sizes,
the mapping file's modification time, `df`, and the soak run directories.

## 3. Catch-up

### 3.1 The projection does not follow from the report's own numbers

Lag in the report is wall clock minus the newest source timestamp in the production tape tail.

| Segment of the run | Lag change | Wall time | Closing rate | Time to close from the last sample |
|---|---|---|---|---|
| First Rust run, 20:25:24Z to 20:50:14Z | 6,092 s to 3,713 s (-2,379 s) | 1,490 s | 1.60 s of lag per second | 3,713 / 1.60 = 2,325 s, about 21:29Z |
| Restarted run, 21:09:18Z to 21:21:31Z | 8,635 s to 7,998 s (-637 s) | 733 s | 0.87 s of lag per second | 7,998 / 0.87 = 9,200 s (153 min), about 23:54Z |
| Segment view at 21:21Z | 75 segments back, closing 0.7-1.1 per minute | | | 68 to 107 min, about 22:29Z to 23:08Z |

The report's window of 22:10-22:40Z fits the first run's fast slope or the fast end of the segment rate. Neither describes the run that was live
when it was written. The restarted run was closing at about 54 percent of the first run's rate, and by the lag series it would not close before
about 23:54Z. The segment view is more favourable (22:29-23:08Z), so the two measures disagree by about an hour; the report does not say why. The
restart itself cost a lot: lag rose from 3,713 s (20:50Z) to 8,635 s (21:09Z), a loss of 4,922 s of progress in 19 minutes, because the restarted
follower resumed from an older cache position and re-folded.

### 3.2 Why the restarts repeat (the livelock mechanism)

- The follower loads its board cache at start. The cache's position is the one saved while following the live file, so its key is normally `LIVE`
  (`pos_to_value`, `main.rs:301-312`; cache test fixtures use `"key": "LIVE"`, `board_cache.rs:458, 520, 534`).
- It then calls `fol.write_state()` at `main.rs:691`, before the first poll. `write_state` (lines 547-570) writes that position into `state.json`.
  So `state.json` says `"key": "LIVE"` the instant a restarted follower starts, with a backlog of up to ~190 segments still to fold.
- A catch-up poll folds the whole backlog in one pass and, before the fix, wrote `state.json` only when the poll finished (the comment at
  `main.rs:455-464` says so). The supervisor applies a 180 s silence limit whenever `state.json` says `LIVE` (`live_supervisor.sh:221-233`).
  The cutover document's fix (7,200 s limit "during catch-up") keys on the same string, so it did not apply.
- Result: kill at about 180 s, restart from the cache, re-fold the same backlog, re-emit it as duplicate tape. That matches the comment's wording
  and the report's second restart.
- The source on this branch carries the follower-side fix (state written about every 20 s and the cache about every 600 s during the fold,
  `main.rs:455-537`). The supervisor copy on this branch (`live_supervisor.sh`) still has the 7,200/180 s logic. Which versions run on the VM, and
  when each was deployed, is unknown from git.

### 3.3 What later documents say

- `RFQ-LEG-BUILD-FALLBACK-ANALYSIS-2026-12-27.md` (committed Dec 27 20:43 CT, analysis window ending about Dec 28 01:15Z): a replay was "attempted and
  discarded: the live segment's current state is the Rust witness's catch-up position, hours behind the runners' accumulated state". This is the only
  post-cutover statement about the witness's position I found. It is an author's observation made for another purpose. I treat it as strong
  circumstantial evidence that catch-up was still open about 3 hours after the projected close, not as a measurement.
- No later document on this branch states that catch-up closed, that lag returned to seconds, or that the fleet's `bestbook-witness` entry stopped
  showing STALE.
- Two guard trips (INV-06 no-witness share, INV-11 writer-lag) were reported as predating the cutover and "continuing on the accumulated slate"
  at 21:00Z. Their status after that is not on the branch.

### 3.4 Verdict on catch-up

NOT CONFIRMED CLOSED. The projected close time was optimistic by the report's own numbers, a livelock is documented in the source, and the only later
evidence says "hours behind". Whether it has closed since is unknown from git. The lag series from the VM (section 7) settles it in one command.

## 4. Mapping age and the 6-hour staleness bound

- Last good mapping: 16:20Z (cutover doc). The desk's bound is 6 h, so it passed at **22:20Z**. The supervisor rebuilds when the mapping is older
  than 3 h (`MAP_MAX_AGE_S`, `live_supervisor.sh:55`), at most once an hour (line 194). The builds that day were failing: the cutover doc says the
  Kalshi catalog harvest was "drowning in 429s from the shared egress IP", and records a first build launched 20:20:36Z with no recorded result.
- What changed afterward (OPS-235, `FEED-SOURCES.md` and the registry row): the mapping build and the `bbq` CLI were moved to the BestBook v2 REST
  endpoints, and "a hand-run v2 build was diffed against the prior v1-built mapping before the supervisor's build picked the change up",
  with the INV-03 gate passing. Luc's v2 direction came at 17:00-17:21 CT on Dec 27 (23:00-23:21Z), so that build happened at or after about 23:21Z.
  The documents give no timestamp for the build itself or for when the supervisor adopted it.
- So the best bracket from git: the mapping was older than the 6 h bound from about 22:20Z until a successful build at some point after about
  23:21Z, which is **at least about an hour of stale-mapping exposure, possibly more**. UNPROVEN: a v1 build could have succeeded between 20:20Z
  and 22:20Z (the cutover doc gives no result for the 20:20:36Z launch), which would have kept the mapping inside the bound. The mapping file's
  modification time and `mapping_build.log` on the VM decide this.
- Note the harvest the 429s hit is the Kalshi catalog, not BestBook. Moving the BestBook calls to v2 would not by itself relieve Kalshi
  rate limits; the doc credits "board churn or Kalshi harvest growth" for the diffs and does not say the 429s ended.

## 5. The 20:06Z divergence

### 5.1 What is recorded

Cutover doc, residual risk 1: the soak's last run diverged at 20:06:28Z "in a way that is not the stamp class": at the same stream position the two
followers emitted different records, and "a stamp-stripped comparison of the next 3,000 lines was fully disjoint". The suspected mechanism is
live segment-roll handling; "not proven". The earlier divergence (16:21:54Z, line 7362) is different and settled: same record, only the three ingest
stamp fields differed (Luc ruled those out of the parity bar).

### 5.2 The evidence is probably gone

The cutover doc says that when the soak was stood down, the seven `shadow/live-*` run directories were deleted (36.6 GB reclaimed). The soak
supervisor launches each run through `run_live_shadow.sh`, which creates `shadow/live-<stamp>/` holding both followers' tapes, their logs and the
differ's `diff_status.json` and `diff.log`. The 20:06Z divergence occurred in a soak run, so its directory was very likely among those deleted. The
cutover doc preserves only a summary. **If `diff_status.json`, the first differing offset and the two differing lines were not copied elsewhere
first, the data needed to explain this divergence no longer exists, and the honest status is "unproven and probably unprovable from artifacts".**
That is a flag worth knowing before anyone spends time on it. The VM can confirm in one `ls` (section 7).

### 5.3 What the code can and cannot say

- The differ (`diff_shadow.py`) compares the two output tapes byte by byte from the start and reports the first differing byte and its line number.
  It does not know about stream positions. "The same stream position" in the report is an inference from equal output up to that point.
- The recorded "fully disjoint over the next 3,000 lines" is ambiguous. If lines were compared at the same index, a single record added or dropped
  on one side shifts every later line and looks fully disjoint. If the lines were compared as sets, a shift would not look disjoint. The report
  does not say which, so it cannot distinguish "one side lost or repeated a record" from "the two sides were emitting from different stream regions".
- For the roll hypothesis: the Rust `poll` (`main.rs:376-424`) is a close transcription of the Python `iter_records` resolution. Both use the saved
  `live_seg` when that segment now exists and otherwise the older "live file smaller than saved offset" heuristic. I found no obvious
  difference in the v1 path by reading. The heuristic path is the one the Python docstring says silently skipped whole segments after two or
  more rolls between passes (the Dec 20 fix), so any case that falls through to it is a place where two followers polling at different instants
  could differ. I did not find a divergence, only that the equivalence is not exact in timing.
- The Rust source on this branch also reads a second v2 series after the v1 series (OPS-235 Option B contract, `main.rs:244-290`). That is later than
  the 20:06Z soak, so it cannot be the cause of that divergence unless the binary then already had it. I do not know which build the soak ran.

### 5.4 Candidate mechanisms and what separates them

| # | Mechanism | Why plausible | Test that separates it | Needs |
|---|---|---|---|---|
| D1 | One follower lost or repeated one record around a segment roll or a mid-poll restart (a shift) | The differ is a byte-prefix compare; a shift looks like total disagreement; the roll-resume paths are not timing-identical | Align the two tapes with the first differing line from each side and check whether line N+k on one side equals line N on the other | The two tapes (probably deleted) |
| D2 | The two followers reloaded the mapping file at different moments and the file changed between | Each follower reloads at most hourly on its own clock (run_live_shadow.sh header); a changed mapping changes which events lines map to | Compare `bestbook_mapping.json` mtimes against 20:06Z and each follower's last reload time in its log | Mapping file mtime, both logs |
| D3 | A time-based rule inside the fold (freshness or expiry relative to the follower's own clock) fired differently with the ~0.6 s stamp skew the 16:21Z divergence showed | The skew is real and recorded; any wall-clock cutoff sits at an edge | Search the fold code for wall-clock comparisons; check whether the differing records sit at an expiry boundary | Source search (doable now), tapes |
| D4 | A restart of one follower (the supervisor kills and relaunches a dead member) put it on a different resume position | The soak supervisor restarts a dead member within about 30 s, and a restarted follower resumes from its cache or position | Check `supervisor.log` for RUN_DOWN near 20:06Z and whether the run was a fresh launch | `soak/supervisor.log` |

D3 check done from git: a search of `witness.rs` and `model.rs` for wall-clock and stamp terms found only the stamping fields (for example
`witness.rs:501` writes `ingest_ts` from `rec_t`, the raw record's own receive stamp) and no expiry or freshness rule driven by the follower's local
clock. That weakens D3, but the search terms were narrow (`SystemTime`, `Instant::now`, `time::now`, `ingest`, `stamp`), so it is weakened, not ruled out.
None of D1-D4 is supported over the others by anything I can see on this branch.

## 6. Live tape disk state

Not readable from git. Anchors: the Dec 25 report put the tape bank at 75 GB with nine uncompressed rotations (one with a truncated `.gz` twin). At
cutover the soak cleanup freed 36.6 GB and left about 51-53 GB free "through the window, stable". The shopping list item 1 then reports rotations
of 66, 40 and 35 GB on Dec 27 that filled the disk. Those figures and the 51-53 GB cannot both describe the same hours without a large jump, which
fits the livelock re-emitting the backlog (section 3.2). The mechanism and fix spec are in the item 1 report; the live numbers need the VM.

## 7. VM-side read-only checks (these settle sections 3, 4, 5 and 6)

Run from `~/workspace/beezy/bestbook-witness-rs/` unless noted. Nothing here deletes, moves or edits.

```bash
# 3. Catch-up: tape lag now, in the fleet's own measure (wall clock minus newest t in the tape tail)
tail -n 3 ../live-odds-measurement/bestbook_books.jsonl | tail -1 | python3 -c "import sys,json,time;r=json.loads(sys.stdin.read());print('newest t',r.get('t'),'lag_s',time.time()-float(r['t']) if isinstance(r.get('t'),(int,float)) else 'parse t by hand')"
cat live/state.json | head -c 300; echo
grep -c '\[follow\] start pos' live/follower.log          # number of follower starts since cutover
grep -E 'FOLLOWER_STALE|START follower|ADOPT' live/supervisor.log | tail -40
grep -E 'poll [0-9]+: \+' live/follower.log | tail -5     # where it is now
tail -30 live/guard.log
# 4. Mapping: age and what the builds said
stat -c '%y %s' ../bestbook-eval/bestbook_mapping.json
grep -E 'gate|wrote|429|error|INV-03' live/mapping_build.log | tail -30
# 5. Divergence evidence: does anything survive?
ls -d shadow/live-* 2>&1 | head; ls shadow 2>&1 | head
find .. -name 'diff_status.json' -newermt '2026-12-27 19:00' 2>/dev/null | head
# 6. Disk
df -h ~/workspace; quota -s 2>/dev/null | head -5; ls -la --time-style=full-iso ../live-odds-measurement | grep bestbook_books | tail -15
```

Reading the answers: tape lag under about 60 s with `[follow] poll` lines showing the LIVE segment means caught up (and the lag series from
`follower.log`/fleet history gives the close time); a high start-count with repeated `FOLLOWER_STALE` means the livelock persisted; a mapping mtime
earlier than 22:20Z Dec 27 means the bound was never breached, later than 23:21Z means it was.

## 8. Disagreements and flags

- **With the cutover report's projection:** its 22:10-22:40Z window is not supported by its own restarted-run numbers (about 23:54Z) and only matches
  the first run's rate; the segment view gives 22:29-23:08Z. The two measures disagree by about an hour and the report does not reconcile them.
- **With the cutover report's mitigation:** the "7,200 s during catch-up" fix keys on `"key": "LIVE"`, which the follower writes at start before folding
  (section 3.2). The mitigation could not engage, which the follower's own later comment confirms in effect.
- **The divergence evidence** was deleted by the same cleanup that the report presents as safe and routine (section 5.2).
- **Version skew** between the supervisor and follower source on this branch (as in the item 1 report): I cannot say which versions run live.
- Taken as reported, not verified: the lag table values, the 16:20Z last good mapping time, and the Rust authors' "~190 segments behind" figure.

## 9. Deliverable status

| Item the shopping list asked for | Status |
|---|---|
| Catch-up closed or not, with the lag evidence | Not confirmed closed; evidence assembled from git; live lag series needs the VM (section 7) |
| Mapping age | Bracket from git (stale from about 22:20Z until a build after about 23:21Z, unproven); exact age needs the file's mtime |
| Divergence mechanism or an honest unproven | Honest unproven, evidence probably deleted; four candidates with tests |
| Live tape disk state | Not readable from git; anchors and commands given |
