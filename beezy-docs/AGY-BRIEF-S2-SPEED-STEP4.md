# AGY BRIEF: OPS-226 S2 pure-speed build, Step 4 harness — burst stress + live shadow tooling

Worktree: ~/workspace/beezy/s2-read-budget-wt (repo /home/hatch/workspace/mlb-betting-main)
Code dir: beezy-ops/mak02-participation/
Branch: beezy-ops/ops-226-read-budget-build2 (base: Step 3 commits at tip).
Python: /home/hatch/workspace/.rw-venv/bin/python.
Spec: Neon ruling ~/workspace/beezy/argon-rulings/2026-12-30-s2-pure-speed-NEON-RULING.md,
section 3 budgets and Step 4 of section 6 / Phase B.

This brief builds the Step 4 MEASUREMENT TOOLING only (new files, no
edits to shipped modules; never s2_*.py at the package root; never the
frozen manifest set). The parent runs the live shadow itself with these
tools. Do NOT start any live process yourself. Do NOT push.

## Deliverables (all under beezy-ops/mak02-participation/shadow_tools/)

1. stress_replay.py — builds the wall-clock stress corpus and drives it:
   - Corpus: NDJSON for s2-intake --mode replay: a 3,000-frame connect
     burst over 14 s (55% snapshot-stale, 45% fresh, from recorded
     funnel legs via the same generator approach as
     s2-intake/tools/make_replay.py) PLUS synthetic live frames at
     5/s during seconds 0-20 (created_ts = their injection time) PLUS
     30 synthetic quote_accepted lifecycle frames, each 50 ms after a
     chosen fresh frame's dispatch window, referencing that frame's
     rfq_id (they exercise the lifecycle fast lane into core's fake
     confirm path).
   - Driver: starts s2-intake (release binary) in replay mode against a
     temp socket dir with a fake broker (reuse the Step 2 pattern),
     starts core_runtime.py --shadow against a scratch state dir with
     the fake transport, waits for both to finish the corpus, and
     collects: intake metrics JSON + core_stage_metrics.jsonl.
2. stage_budgets.py — computes the ruling's section 3 table from the
   collected metrics: per-stage p50/p95/max for stages 1-7 (stage 1
   from intake metrics; stages 2-4 and 6 from core stage metrics +
   intake dispatch data; stage 5 from the fake transport's recorded
   broker/ack timings in shadow (the fake transport records call
   durations; broker RTT in shadow is the local UDS round trip to the
   REAL broker for the balance/read calls the engine makes — report it
   as measured, labeled shadow); stage 7 = end-to-end
   t_committed - t_ws_recv percentiles split by decided vs dry-sent),
   the confirm fast-lane latencies (lifecycle envelope receipt ->
   fake confirm call), and a PASS/FAIL line per budget from the ruling
   (15 / 350 / 25 / 850 / 600 / 10 ms, end-to-end 1,250 decided /
   2,000 dry-send, confirm lane 600). Output: JSON + printed table.
3. shadow_launch.py — the live shadow launcher the parent will run:
   - Loads Kalshi credentials via secrets_loader.load_kalshi_credentials
     (in memory only), starts s2-intake --mode live with env
     S2_INTAKE_KALSHI_KEY_ID / S2_INTAKE_KALSHI_KEY_PEM set ONLY on the
     child process env, --broker-socket pointing at the real broker
     socket, socket dir under the shadow state dir.
   - Starts core_runtime.py --shadow with state dir
     ~/workspace/beezy/mak02-participation-s2-shadow (journal, funnel,
     metrics all land there; NOTHING writes to the live state dir),
     the live tape path, and S2_INTAKE_MODE=rust_uds.
   - Writes a shadow_session.json (pids, start ts, socket dir, log
     paths) and appends stdout/stderr to logs in the shadow dir.
   - A --stop flag that SIGTERMs both processes (core first, then
     intake) and waits for clean exit.
   - A --force-reconnect flag that SIGTERMs ONLY the intake process
     and relaunches it (new broker permit, new connect burst) while
     core keeps running (core's intake client must reconnect the
     lanes; verify core_runtime handles lane reconnect — if Step 3 did
     not build that, note it in your report as a Step 4 blocker rather
     than hacking around it).
4. shadow_guard.py — the contention monitor: every 60 s it checks
   (a) the live runner's status file
   (~/workspace/beezy/mak02-participation-s2/runner_status.json) is
   fresh and state RUNNING, (b) the broker status op: the live
   consumer ops226_s2's denied count and any 429s since shadow start
   (snapshot at start, compare), (c) the live funnel's recent decision
   latency (last 10 min median service time from funnel.sqlite3,
   read-only) vs the pre-shadow baseline snapshot. If any check trips
   (live 429 attributable after shadow start, runner not RUNNING,
   live median service > 2x baseline), it writes SHADOW_ABORT.json
   into the shadow dir with the reason and exits nonzero; the parent
   acts on it. Print one line per check per cycle to its log.
5. shadow_read.py — post-run reader check: runs the Jan 3 / Jan 20
   journal readers (the same entry points parity_replay.py uses) over
   the SHADOW journal and reports any schema warnings/errors, plus a
   summary count of shadow decisions by action/reason.

Tests: python -m pytest on a new tests/test_shadow_tools.py covering
stage_budgets math on fixture metrics (percentiles, budget verdicts)
and the stress corpus shape (counts, pacing span, lifecycle frames
reference real rfq_ids). The stress driver itself is exercised by the
parent; your report states exactly the commands to run it.

Commit on the branch:
"OPS-226 S2 speed Step 4: shadow/stress tooling (stage budgets, launcher, guard)"
Report: commit SHA, test results, the exact command lines for the
stress run and the shadow launch/stop/reconnect, and any blocker
(especially if core_runtime lacks lane-reconnect support).
