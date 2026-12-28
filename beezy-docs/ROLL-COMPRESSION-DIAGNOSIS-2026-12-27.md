# Roll-compression root cause: diagnosis and fix spec (shopping list item 1)

Written from git only. Status: DIAGNOSIS FROM CODE, NOT CONFIRMED AGAINST THE LIVE LOGS. The live evidence (supervisor.log, roll.log, the tape
directory) is on the Beezy VM and is not on this branch, so the decisive checks are listed in section 6 for the VM side to run. Nothing was run,
deployed, deleted or compressed.

## 1. Plain language first

**What was asked.** On Dec 27 the step that compresses rotated tape files "silently stopped" after the Rust witness cutover, and rotations grew
uncompressed to 66 GB, 40 GB and 35 GB and filled the disk. Find the dead step.

**What I found.** The compression command itself (`gzip`) is probably not the step that died. In the supervisor, `gzip` is only ever started as the last
line of a "roll", and the roll is behind two gates that can stay shut indefinitely. A tape file that never rolls never gets compressed, and
nothing else in the supervisor compresses anything. So the step that most likely died is the roll trigger (`maybe_roll`), not the compressor.
A second, older gap makes any compression that does start fragile: it runs as a loose background child with no check and no later sweep.

**What it means.** A 66 GB "rotation" cannot be produced by the roll logic working as written, because a roll fires at 512 MiB. For a file to reach
66 GB before being rolled, the roll must have been refused for a long stretch. That points at the gates, and the follower's own source carries a
comment describing exactly the situation that would keep them shut (a restart livelock that re-emitted the backlog as duplicate tape, section 3.3).

**What is not proven.** Which gate was actually shut, and whether the 66/40/35 GB files are live tapes that never rolled or rolled files whose gzip
failed. The four read-only checks in section 6 settle that in a few minutes.

**Decision needed from Luc.** One design choice for the fix: whether an automatic sweep may ever delete a `.jsonl` after verifying its `.gz`
(section 5, F1). The standing tape-safety rule says never delete a `.jsonl` as a duplicate of its `.gz`, so the fix spec below does not.

## 2. What I read and what I checked

Read in full: `beezy-docs/witness-src/live_supervisor.sh` (238 lines), `beezy-docs/OPS-232-CUTOVER-2026-12-27.md`,
`beezy-docs/DISK-QUOTA-REMEDIATION-2026-12-25.md`, the roll and gzip code in `witness-src/reference/bestbook_witness.py` (lines 118-150, 470-520),
and the follower's `src/main.rs` around the cache save, catch-up checkpoint and `write_state` (lines 296-312, 425-470, 545-600, 692-760).
Searched the whole branch for `gzip`, `compress`, `ROLL_`, `66 GB`, `livelock`, `roll.log`, `supervisor.log`.

Checked against the code (each claim below cites a file and line in this branch):

- Where gzip is started: one place, `live_supervisor.sh:134`.
- What can reach it: `roll_one` is called only from `maybe_roll` (line 169), which is called once per 15 s loop (line 236).
- The gates in `maybe_roll` (lines 138-174).
- How the Python witness did the same job (`bestbook_witness.py:131-136, 474-490`).

Not available on this branch and therefore NOT checked: `live/supervisor.log`, `live/roll.log`, `live/follower.log`, the contents or sizes of
`live-odds-measurement/` and `live-sniper-signals/nba/`, the systemd unit, `df` and quota state, and the actual time order of events on the VM. The
shopping list names these as LOCAL paths. I did not infer their contents.

## 3. The finding

### 3.1 Compression is only reachable through the roll

`roll_one` (lines 125-136) renames the oversized tape to `<path>.<UTC stamp>.jsonl`, truncates the production path, then runs
`nohup gzip "$rolled" >> "$LIVE/roll.log" 2>&1 &`. There is no other `gzip` in the supervisor, the guard (`live_service_guard.py`), the Rust
follower, or the soak scripts. So "compression stopped" is equivalent to "rolls stopped" for every tape the supervisor owns.

### 3.2 The roll has two gates that can stay shut with no ceiling

`maybe_roll` (lines 138-174), in order, for each of the two production tapes once its size reaches 512 MiB (`ROLL_BYTES`, line 53):

1. **Catch-up gate (lines 159-162).** If the follower is "not yet on the LIVE segment" and the file is under 4 GiB (`HARD_ROLL_BYTES`, line 54),
   log `ROLL_SUPPRESSED_CATCHUP` and `return`. "On the LIVE segment" is decided by `grep -q '"key": "LIVE"' state.json` (line 152).
2. **Fresh-cache gate (lines 163-166).** If the follower's board cache file is older than 300 s (`CACHE_FRESH_S`, line 56), log `ROLL_DEFERRED` and
   `return`. This gate applies to every size, including above the 4 GiB ceiling. The cutover document says as much: the ceiling "is itself
   cache-gated".

Consequences, all visible in the code:

- **There is no size at which the roll is forced.** If the cache is never fresh, a tape grows without bound. The 4 GiB ceiling only skips gate 1.
- **Both gates `return` instead of moving on**, so the second tape is not evaluated in that pass (a lesser issue; it is re-evaluated 15 s later).
- **The cache is fresh only part of the time.** In steady state the follower saves the board cache at most every 900 s
  (`board_cache.rs:39` sets `BOARD_CACHE_SAVE_S = 900.0`; used at `main.rs:701-725`) and the gate wants an age of 300 s or less, so the gate is open for about a third of
  each cycle even when everything is healthy. During catch-up the cache is saved from inside the fold only every 600 s (`main.rs:462-466,
  519-537`), and the comment there says that before this change "pos/state are only written when the poll completes". Any period in which polls do
  not complete leaves the cache stale and the roll deferred.

### 3.3 The follower's own source describes a situation that would keep the gates shut

`main.rs:455-464` (a comment, the key sentence at lines 456-459, above the mid-poll checkpoint code) says that on 2026-12-27/28 the supervisor's stale-output check "killed the
follower every ~180 s because the saved pos key read 'LIVE' while the follower was in fact ~190 segments behind, livelocking the catch-up: every
restart re-folded the same backlog and re-emitted it as duplicate tape."

If that is what happened, then for as long as it lasted:

- the follower was restarted about every 180 s, so polls did not complete and the cache did not refresh, so gate 2 (`ROLL_DEFERRED`) stayed shut;
- every restart re-emitted the backlog onto the tape, so the tape grew far faster than the stream itself.

That combination produces tape files in the tens of GB without any step "dying". It fits the 66/40/35 GB figures qualitatively. I cannot prove
the sizes or the timing from git.

Note on version skew: the cutover document (written around 21:20Z on Dec 27) describes the supervisor fix as "7,200 s during catch-up, 180 s
once on the LIVE segment", which is the check the Rust comment says failed. The `live_supervisor.sh` on this branch is that version (lines
221-233). The Rust source carries the later fix (mid-poll state writes every ~20 s). So the branch holds the pre-livelock supervisor beside a
post-livelock follower. Whether the VM's `live_supervisor.sh` was changed after the document is unknown from here. This is an uncertainty, not a
finding.

### 3.4 The catch-up signal is the same unreliable check

`caught_up` (lines 151-154) uses the same `grep '"key": "LIVE"'` that the Rust comment says can read LIVE while ~190 segments behind. When it
reads true wrongly, gate 1 is skipped and a roll can fire during catch-up, which restarts the follower mid-backlog (the restart re-folds from the
last cache position). So the same bad signal can both suppress rolls (when false) and force restarts (when true). I did not trace why the saved
position key reads LIVE while behind; that is the follower authors' statement, taken as reported.

### 3.5 When gzip does start, it is fragile (older than the cutover)

Even when a roll fires, compression has three weaknesses that predate the Rust cutover:

- **It is a loose background child.** `nohup gzip ... &` (line 134) runs inside the supervisor's systemd control group. A unit restart
  (the unit is `Restart=always`, and a guard cron reinstalls it) kills every process in the group, including an in-flight gzip. The Python
  witness had the same exposure: its gzip ran on a daemon thread (`bestbook_witness.py:489`) that dies with the process. This is consistent with
  the Dec 25 disk report: nine uncompressed rotations existed before the cutover, and at least one `.gz` twin was truncated (cut off by the Dec 24
  reboot).
- **Nothing checks the result.** The exit status of gzip is never read, and `roll.log` is only appended to. A failed gzip leaves the `.jsonl`
  in place with no log line in `supervisor.log` and no alert.
- **Nothing ever sweeps orphans.** No code, Python or Rust, re-compresses a rotated `.jsonl` that has no complete `.gz`. The Python witness's
  `_gzip_file` writes `<name>.gz` in place and deletes the source (`bestbook_witness.py:131-136`), so a crash mid-way leaves a truncated `.gz` that
  looks like a twin.
- **Space.** gzip writes the `.gz` before removing the original, so it needs free quota for the output. The Dec 25 report records that
  compressing the runner logs "itself hit the quota". On a 40-66 GB file under a per-user quota that is already tight, gzip can fail outright.

### 3.6 Premise check on the item text

The item says rotations "grew uncompressed to 66 GB". Under the roll logic a file only becomes a rotation when it is renamed at or after 512 MiB.
A 66 GB rotation therefore means either (a) a live tape reached 66 GB because rolls were refused for a long time and it was finally rolled, or (b)
the figures describe live tape files that never rolled. In neither case did a healthy compressor "stop". The cutover itself is probably not the
cause of the compression weakness (section 3.5 predates it); it is probably the cause of the long refusal (section 3.3). This is the part of the
item I would correct.

### 3.7 Ranked hypotheses

| # | Hypothesis | Support in git | Confidence | Settled by |
|---|---|---|---|---|
| H1 | Roll refused for hours by the fresh-cache gate (cache never refreshed during the restart livelock) | `live_supervisor.sh:163-166`, `main.rs:455-464`, cutover doc defect 2 | Medium | Count of `ROLL_DEFERRED` / `ROLL_SUPPRESSED_CATCHUP` lines and their sizes in `supervisor.log` |
| H2 | Roll fired, gzip killed by a unit restart, truncated `.gz` plus `.jsonl` left | `live_supervisor.sh:134`, Dec 25 truncated-twin finding | Medium-low as the sole cause (would not produce 66 GB) | `ROLL` lines with no matching `.gz` of full size; unit restart times in `journalctl` |
| H3 | gzip failed for lack of quota or space on a very large file | Dec 25 report ("compression itself hit the quota") | Low-medium | `roll.log` content, `df` and quota state at roll time |
| H4 | Follower restart livelock duplicated tape, inflating files | `main.rs:455-464` | Medium (explains the size, not the missing compression) | Count of `FOLLOWER_STALE` lines and `START follower` lines in `supervisor.log` |

H1 and H4 together fit the symptoms best. H2 and H3 explain why a file that did roll can still be uncompressed.

## 4. What the "dead step" is

The step that died, as best the code can say: **`maybe_roll`'s decision to roll** (gates in lines 159-166), not the `gzip` call at line 134. The
compressor was never reached for the oversized files, and where it was reached it has no failure handling. Marked UNPROVEN until section 6 is run.

## 5. Fix spec (for agy to apply; I wrote no production code)

Each item states the behavior wanted, not code.

- **F1. Compression sweep, independent of the roll.** Each supervisor loop (or every few minutes), for each tape directory, list rotated files
  matching `*.jsonl.<stamp>.jsonl` that are older than 5 minutes. For each: if no `.gz` twin exists, or the twin fails `gzip -t`, or the twin's
  uncompressed length differs from the `.jsonl`, compress to `<name>.jsonl.gz.part`, verify with `gzip -t` plus a length check (and ideally
  `zcat | cmp`), then rename to `.gz`. **Do not delete the `.jsonl` from the sweep.** Per the tape-safety rule, only a human removes a `.jsonl`
  after checking its twin. Needs Luc's decision: may the sweep delete a `.jsonl` it has itself just verified byte for byte? (The Python witness
  did delete the source after compressing; the spec keeps the rule conservative until Luc says otherwise.) Never touch a `.gz` that already
  verifies.
- **F2. Run gzip outside the unit's control group.** Start it with `systemd-run --collect --unit=ops232-gzip-<stamp>` (or `setsid` with a unit
  setting that leaves it alone) so a unit restart does not kill it. Record the exit status: log `GZIP_OK` or `GZIP_FAIL` with the byte sizes to
  `supervisor.log`, not only to `roll.log`.
- **F3. A real ceiling on the cache gate.** Above a second hard limit (suggest 2 x `HARD_ROLL_BYTES`, to be set by Luc), roll regardless of cache
  age. The cost is a longer re-emitted window after the restart, which is safe because consumers fold by line id (cutover doc, residual risk 4).
- **F4. Evaluate both tapes.** Replace the early `return`s in `maybe_roll` with a per-path `continue`.
- **F5. A trustworthy catch-up signal.** Stop using the saved position key. Ask the Rust follower to write an explicit `caught_up` boolean (or
  segment lag) into `state.json` and have the supervisor read that. This also corrects the stale-output limit (lines 221-233).
- **F6. Observability.** Every 10 minutes log both tape sizes and the gate that is blocking a roll, if any. Add a guard alert when a tape exceeds
  2 x `ROLL_BYTES` for more than 30 minutes, or a rotated `.jsonl` has no verified `.gz` after 1 hour. Today a blocked roll is only visible by
  reading the log.
- **F7. Space check before gzip.** Skip and alert (do not attempt) when free quota is below the file size, and say so in `supervisor.log`.

Tests to ask agy for: a unit test of `maybe_roll` with a fake state and cache covering every gate, including above the ceiling; a sweep test with
a truncated `.gz`, a missing `.gz` and a good `.gz`; a gzip-killed-mid-run test.

## 6. Read-only checks for the VM side (these settle H1-H4)

Run from `~/workspace/beezy/bestbook-witness-rs/` and the tape stores. All read-only; nothing here deletes, moves or compresses.

```bash
# Which gate fired, how often, at what sizes
grep -E 'ROLL' live/supervisor.log | awk '{print $2}' | sort | uniq -c
grep -E 'ROLL_(SUPPRESSED_CATCHUP|DEFERRED|DUE)|ROLL ' live/supervisor.log | tail -40
# Restart livelock evidence
grep -c 'FOLLOWER_STALE' live/supervisor.log
grep -c 'START follower' live/supervisor.log
grep -E 'FOLLOWER_STALE|START follower|ADOPT' live/supervisor.log | tail -30
# What gzip said
tail -50 live/roll.log
# Tape and rotation state (sizes and times only)
ls -la --time-style=full-iso ../live-odds-measurement/ | grep -E 'bestbook_books' | tail -30
ls -la --time-style=full-iso ../live-sniper-signals/nba/ | grep -E 'bestbook_books' | tail -20
# Twin status without touching the files: test each gz, print sizes
for f in ../live-odds-measurement/bestbook_books.jsonl.*.jsonl; do ls -l "$f" "$f.gz" 2>&1; gzip -t "$f.gz" 2>&1 | head -1; done
# Unit restarts that would have killed an in-flight gzip
journalctl -u ops-232-witness --since '2026-12-27 20:00' | grep -iE 'stopp|start|kill|signal|exited' | tail -30
df -h ~/workspace; quota -s 2>/dev/null | head -5
```

What each answer means: many `ROLL_DEFERRED` with growing sizes points to H1; many `FOLLOWER_STALE` and `START follower` lines points to H4 and the
livelock; `ROLL` lines followed by missing or short `.gz` files points to H2 or H3; `roll.log` text will say which.

## 7. Disagreements and flags

- **With the item text:** the compressor did not (most likely) die; the roll was refused (section 3.6).
- **With the cutover document:** it says rolls are "suppressed while the follower is still catching up, with a 4 GiB disk-protection ceiling that is
  itself cache-gated" and treats that as safe. The ceiling is not a ceiling. The document's own residual-risk list does not mention unbounded
  tape growth.
- **Version skew** between `live_supervisor.sh` (pre-livelock, matches the cutover document) and `main.rs` (post-livelock comment) on this branch
  (section 3.3). Which copy runs on the VM is unknown from here.
- Not verified, taken as reported: the Rust authors' statement that the position key reads LIVE while ~190 segments behind.

## 8. Decision needed

1. Approve or amend F1's rule that the sweep never deletes a `.jsonl` (or allows it after a byte-for-byte check).
2. Set the second hard roll limit for F3.
3. Have the VM side run section 6 and send back the outputs; I will fold them into this report and turn H1-H4 into a confirmed finding.

## 9. Addendum 1 (found while working item 2): why the position key reads LIVE while the follower is far behind

Section 3.4 said I had not traced why the saved position key reads LIVE while the follower is behind. I have now, from code.

In `main.rs` the follower loads its board cache, then calls `fol.write_state()` at line 691, before the first poll folds anything. The cache's position
is the one saved while following the live file (`pos_to_value`, lines 301-312), so its key is normally `LIVE`. `write_state` (lines 547-570) writes that
position into `state.json`. So after every restart, `state.json` says `"key": "LIVE"` immediately, however many segments the follower still has to
fold. The supervisor's two checks (`live_supervisor.sh:152` for the roll gate and `:224` for the stale limit) both key on that string, so they treat a
freshly restarted, far-behind follower as caught up. That is the mechanism behind the livelock the Rust comment describes (180 s limit, kill,
restart, re-fold the same backlog, re-emit it as duplicate tape).

Effect on this report: it raises confidence in H1 and H4 and confirms that F5 (an explicit `caught_up` field from the follower, not the position key)
is needed, not optional. Still static reading: I did not see `state.json` or a log from the VM. The reasoning that the cache position is usually
`LIVE` rests on the cache loader's own test fixtures (`board_cache.rs:458, 520, 534`) and on the follower saving its cache while following live.
