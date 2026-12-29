# S2 event watch (immediate alerts to Luc)

Built Dec 28, 2026, on Luc's order (11:43 PM CT): he hears immediately on
(a) S2's first quote sent, (b) S2's first fill, (c) coverage loss.
Pattern: the poller-trigger pattern Luc endorsed Dec 28. A cheap script
polls; an agent wakes only on an event; zero token burn while nothing
changes.

## Wiring

- Hook id: `s2-event-watch`, enabled, delivery to the main chat.
- Poll interval: 300 s (5 min). Script timeout: 240 s.
- Hook script: `~/hooks/scripts/s2-event-watch.sh` (saved by the hooks
  system; definition at `~/hooks/definitions/s2-event-watch.json`,
  invocation log at `~/hooks/logs/s2-event-watch.jsonl`).
- Poller: `~/workspace/beezy/s2-event-watch/poll.py` (Python 3, stdlib
  only). The hook script runs the poller and translates its single JSON
  decision line into the hook runtime's `silent` / `wake` call.
- Wake prompt: the woken agent surfaces the event to Luc in the main
  chat immediately, in plain words, with the payload numbers, and takes
  no other action.
- Dry runs use a scratch state file (`dry_state.json`) so a dry run
  never consumes a detection.

## Sources (all read-only)

- Journal: `~/workspace/beezy/mak02-participation-s2/journal.sqlite3`,
  opened `mode=ro`. First quote = `quotes` rows with `sent_ts` not
  null (campaign baseline at build time: 15 quotes, all `unsent`,
  `sent_ts` null on all 15). First fill = `executions` count above 0
  (baseline 0).
- Funnel store: `~/workspace/beezy/mak02-participation-s2/funnel.sqlite3`,
  opened `mode=ro`. Coverage = share of `funnel_rfqs` rows in the
  trailing hour with `consensus_coverage > 0`.
- Tape freshness: newest mtime across the two live BestBook tape files,
  `~/workspace/beezy/live-odds-measurement/bestbook_books.jsonl` and
  `~/workspace/beezy/live-sniper-signals/nba/bestbook_books.jsonl`.

## Thresholds and reasoning

- First quote / first fill: fire on the first poll where the count
  crosses above zero, once only (latched in state).
- Tape staleness: newest tape write older than 600 s, sustained across
  2 consecutive polls, fires `tape_write_stale` once per episode
  (re-arms when the tape writes again). The tape normally writes every
  few seconds, so 600 s is more than 50x the normal gap; tonight's
  witness outage left the tape untouched for about 19 hours. At 5 min
  polling, detection lands within about 10 to 15 minutes of an outage.
- Coverage collapse: floor 15% of trailing-hour funnel rows covered.
  Reference points: the healthy Dec 27 day ran 56% covered; the Dec 28
  collapse ran 0.7%. 15% sits far above collapse and below partial
  recovery. A verdict needs at least 100 rows in the trailing hour
  (overnight flow can be a trickle; below that the poll is
  inconclusive and changes nothing). The collapse trigger is armed
  only after coverage first reads at or above the floor on a poll
  since the watch started, and fires only after 2 consecutive
  conclusive polls below the floor, once per episode.
- State at enable time (Dec 28, ~11:47 PM CT): journal sent 0, fills 0;
  tape age under a second; trailing-hour coverage 26.1% (63 of 241
  rows), so the coverage trigger armed on the first live poll. That is
  tonight's partial recovery doing the arming, as designed: the watch
  does not fire for the recovery already in progress, only for a later
  sustained drop below 15%.

## State

- `~/hooks/state/s2-event-watch/state.json` (live),
  `dry_state.json` (dry runs), `poll.err` (poller stderr).
- The state records the fired latches, the coverage armed flag, the
  consecutive-bad-poll counters, and the last poll's observations.

## Proofs

- Synthetic tests: `~/workspace/beezy/s2-event-watch/run_tests.py`
  builds small copies of the live journal and funnel store (real
  schema; all 15 real quote rows; the trailing hour of real funnel
  rows), copied read-only, and mutates only the copies. All 16 checks
  passed Dec 28:
  - baseline on the true current state: silent;
  - fake first quote: fires `first_quote_sent` once, next poll silent;
  - fake first fill: fires `first_fill` once, next poll silent;
  - fake tape staleness (mtimes set 1 h back): poll 1 silent,
    poll 2 fires `tape_write_stale`, poll 3 silent, recovery silent;
  - coverage collapse (2,000 zero-coverage rows added to the copy):
    poll 1 silent, poll 2 fires `coverage_collapse`, poll 3 silent;
  - a copy that starts collapsed never arms and never fires.
- Hook dry run after creation: silent, with the true current numbers
  (sent 0, fills 0, tape age ~6 s, coverage 26.1%).
- One live run after enabling: silent; it seeded the live state file
  (coverage armed). The hook has not fired a real wake yet; the wake
  path is proven at the poller level by the synthetic tests above.

## Restart survival and disabling

- The hook is a saved runtime definition, like the other standing
  hooks; it persists and resumes after a VM restart the same way they
  do. The poller, the hook script, and the state all live under
  persistent home storage. No separate service or cron is involved.
- Disable: `hooks.disable` with id `s2-event-watch` (definition and
  state stay; polling stops). Remove entirely with `hooks.remove`.
- Nothing in the watch writes to the journal, the funnel store, the
  tape, the runners, the witness, or any config.

## Known limits

- Polling is not continuous: a quote that is sent and cancelled inside
  one 5-minute interval is still caught, because the journal keeps the
  sent row; a tape outage shorter than about 10 minutes may not fire.
- The funnel coverage query scans the trailing hour of a large table
  and can take tens of seconds under disk load; the 240 s script
  timeout covers it, and a failed or timed-out read leaves the poll
  silent and the counters untouched.
