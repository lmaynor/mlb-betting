# Brief: per-poll heartbeat in follower state.json (OPS-232 resume fix)

You (agy) are the code hand. A coordinator verifies everything after
you; your own claims are not the verification. Work ONLY in this
worktree (~/workspace/beezy/resume-fix-wt, branch
ops-232-heartbeat-fix, based on c939f22). Do not touch any other
directory. Do not commit; leave the change in the working tree.

## Why

On Dec 30, 2026 the hill-climb follower build was deployed to
production, the recorder's stream died in an unrelated runtime
restart, and the follower sat correctly idle at end-of-stream. Its
state.json content was byte-identical across zero-record polls (no
poll counter, no timestamp), so the deploy lane read a healthy
starved follower as a deadlock and rolled the deploy back. The fix
is observability only: state.json must visibly advance on every
poll, including polls that fold zero records.

## The change (src/main.rs only)

1. The `Follower` struct gains four fields:
   - `polls_completed: u64` (init 0)
   - `last_poll_records: u64` (init 0)
   - `last_poll_wall: std::time::SystemTime` (init to
     `SystemTime::now()` at construction)
   - `last_poll_at_eof: bool` (init true: nothing folded yet)
2. In `run_follow`'s `ReaderMsg::PollEnd` handler, BEFORE the
   existing `fol.write_state()` call, update the heartbeat from the
   poll that just ended:
   - `fol.polls_completed += 1;`
   - `fol.last_poll_records = processed_in_poll;`
   - `fol.last_poll_wall = std::time::SystemTime::now();`
   - `fol.last_poll_at_eof = processed_in_poll == 0;`
   Leave the existing local `polls` counter and all other PollEnd
   logic exactly as they are.
3. `write_state`'s state.json payload gains a `"heartbeat"` object
   field carrying the four values:
   `"heartbeat": {"poll": <polls_completed>, "last_poll_utc":
   "<board_cache::iso_utc(last_poll_wall)>", "records_last_poll":
   <last_poll_records>, "at_eof": <true|false>}`.
   Place it after `"lines_in_state"` and before `"books"` (any
   position is acceptable if JSON validity is preserved; keep the
   existing format-string style). `board_cache::iso_utc` is already
   used inside `write_state` for the freshness sidecar; reuse it so
   the timestamp format matches the codebase.

## Hard constraints

- No change to pos.json, witness_status.bin, the freshness sidecar,
  tape output rows, or any fold/parse/store logic. Emitted tape
  rows for the same input must remain byte-identical.
- The heartbeat appears in EVERY state.json write, including the
  startup write (poll 0, at_eof true) and mid-poll checkpoint
  writes (they carry the last completed poll's heartbeat).
- `cargo build --release` must succeed and the full existing test
  suite (`cargo test --release`) must pass with no test modified
  or removed.
- Keep the diff minimal: only the additions above. No refactors,
  no renames, no formatting sweeps.

## Report back

Print: the exact diff stat, the heartbeat JSON as it appears in a
state.json after your change (construct the string by hand from the
format code if you do not run the binary), and the cargo test
summary line.
