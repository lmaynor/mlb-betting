# S2 live arm recovery — Dec 31, 2026 (OPS-226)

**Outcome: the arm was recovered through its own re-arm procedure and every
state check passed, but it is NOT healthily flowing. It armed cleanly at
00:24:07Z, decided 26 RFQs, and then stalled at 00:30:25Z: journal, funnel,
status file, and spend journal all froze while the process kept burning
about 63% CPU. It is still in that state at the close of this report
(00:43Z). Per the recovery brief, it was not restarted a second time.
Shadow re-run verdict: NOT CLEARED (broker stable; arm not healthy).**

Money state unchanged throughout: fills 0, quotes sent 0 since the restart,
cumulative net P&L $0.00, realized all-time $2.20 untouched. The $5 canary
is unsettled and still in force (see below).

## What killed the arm (and the broker): one shared cause

A VM/runtime replacement at **00:04:17Z, Dec 31, 2026**. Evidence:

- systemd PID 1 started Thu 2026-12-31 00:04:17 UTC; `journalctl
  --list-boots` shows exactly one boot, beginning 00:04:18Z. Everything on
  the box dates from after that instant.
- The runner's final journal events (00:04:56-00:04:57Z, ids 1249351-52)
  are `s2_read_retry_backoff` records with **ProxyError "Unable to connect
  to proxy"** on `/portfolio/balance`: the egress proxy died inside the
  same event, mid-read. Decisions were flat at 623,334 from that moment;
  the last funnel write was 00:01:10Z.
- The shared Kalshi rate broker died in the same window (the speed-build
  lane found it down at ~00:06Z). The runner did **not** die because the
  broker died, and the broker did not die because the runner did: both
  were killed by the replacement, alongside every other process.
- The replacement also wiped `/etc/systemd/system/ops-226-runner.service`
  and the broker's unit file. /etc not surviving a replacement is the
  known behavior on this runtime (proven Dec 24, 2026; it is why each
  service keeps a canonical unit copy in its state dir plus a guard).
- Not resource exhaustion: the kernel log carries no OOM kill, and the
  disk had 188 GB free. Memory was tight before and after (about
  150-400 MB available of 8 GB) — a contributor to the later stall, not
  the cause of death.

## Why the arm stayed down for ~19 minutes

The broker came back at **00:08:05Z** because the speed-build lane invoked
its `service_guard.py --ensure` by hand during the shadow incident. The
runner's equivalent guard (`s2_service_guard.py`) is only ever invoked by
the `ops-226-runner-health-check` cron — and that cron is **disabled**
(`enabled: false`; last run Dec 28, 2026, 17:43 CST). Nobody and nothing
ran the runner's guard after the replacement, so the wiped unit was never
reinstalled and the service did not exist. This lane picked the arm up at
~00:21Z with `systemctl status ops-226-runner.service` returning
"could not be found."

## Recovery, in re-arm procedure order

1. **Broker first.** `kalshi-rate-broker.service` active since 00:08:05Z
   (restored by its own guard, unit reinstalled from its canonical copy),
   socket live at `~/workspace/beezy/kalshi-rate-broker/kalshi_rate_broker.sock`.
   Health proven by the read-path check below: a balance read through
   `S2TransportGuard` with the broker built from the unit's env succeeded
   (the broker answered the acquire/report path), and post-restart the
   runner's spend journal records this arm's reads under consumer
   `ops226_s2` (attributed).
2. **Kill latch.** Checked in the journal before any start: the last
   kill-related event is the `kill_reset` of Dec 30, 19:59:27Z from the
   earlier re-arm; no `kill_tripped` after it; `runner_status.json` read
   `killed: false, kill_reason: null`. The latch was not tripped, so no
   reset was needed and none was performed. No state file was hand-edited.
3. **Shard cash and tape, from the runner's own read path** (release code
   in the live worktree, unit env, credentials via `secrets_loader`,
   client built by `runner._build_client`, balance via
   `S2TransportGuard.get_portfolio_balance` with the broker attached):
   total $405.4699; shard 0 $80.4699, **shard 1 (quoting) $300.0000**,
   shard 2 $0.0000, shard 3 $25.0000. Shard-1 requirement met exactly.
   Tape (`bestbook_books.jsonl` via the runner's default path): newest
   row seconds old at the check (~00:23Z).
4. **Unit restored and service started by the runner's own guard:**
   `s2_service_guard.py --ensure` at 00:23:41Z returned exit 0 with
   `service_guard_restored {actions: [unit_installed, service_started]}`
   in health.log. The unit it installed is byte-identical to the canonical
   copy in the S2 state dir and carries
   `KALSHI_RATE_BROKER_SOCKET=...kalshi_rate_broker.sock`. Live checkout
   unchanged at 839fb09 (stopgap v2). Frozen terms unchanged; this was
   recovery, not a change.

## Post-restart proof (journal, event ids > 1249352)

- 00:23:44Z `s2_canary_cap_applied` {per_quote_cap: 5.0,
  standing_per_quote_cap: 25.0, marker: canary_5usd.active} — **the $5
  canary bound is in force**; no venue-confirmed send has settled it.
- 00:23:49Z `s2_recovery_protocol` {killed: false, all-terminal counts
  zero, 0 orphan reservations released or flagged} — startup recovery
  found nothing unresolved.
- 00:23:49Z `s2_shard_balance` — the runner's own post-arm read agrees:
  shard 1 $300.0, total $405.4699.
- 00:24:07Z `s2_runner_start` {armed: true}; `s2_account_limits` shows
  the measured Basic tier. One transient venue 429 on the first balance
  read (00:23:50Z, spend journal) was absorbed by the read-budget
  backoff; subsequent reads 200. **Kill trips since the restart: 0.**
- Decisions flowed: **623,334 → 623,360** (26 decisions, all ABSTAIN,
  00:24-00:30Z); status RUNNING / armed true / killed false.

## The stall (why the verdict is not "healthy")

At **00:30:25Z** every output froze at once: last journal event id
1,249,436 (`espn_snapshot`), decisions flat at 623,360, funnel_rfqs
flat at 414,910, spend journal's last entry 00:29:58Z, and the status
file's final write at 00:31:16Z (ts 1798677076, decisions_total still
623,360). The process did not die: PID 9419 alive, RSS
216 MB, ~63% CPU, still burning (CPU time advanced 13.6 s across a 20 s
sample). Verified flat across two checks about 12 minutes apart,
including a 30-second growth window in which decisions, max event id,
funnel rows, and even runner_error.log (7,740 lines) did not move at
all. Just before the freeze, runner_error.log shows the venue closing
the RFQ stream over and over with **1011 "keepalive ping timeout"** —
the Step 0 mechanism from the speed-build report (websocket servicing
starved by contention on this ~1.5-CPU box, journal-commit-dominated
serial loop), here in a worse form: the loop never recovers and never
exits, so systemd's `Restart=on-failure` never fires. The box was also
carrying ~150 MB of available memory and a second arm's runner
(OPS-223, started 00:31Z) competing for the same CPUs.

Per the brief, the arm was left as-is after the stall was proven; no
second restart was attempted.

## Verdict for the speed-build shadow re-run

**Do not re-run the shadow yet.** The gating condition was "live arm
healthy and broker stable." The broker half holds (active since
00:08:05Z, attributed reads returning 200). The arm half does not: the
arm is armed and state-correct but stalled 7 minutes after a clean
restart. Re-run only after the stall defect below is addressed and the
arm holds a clean live window.

## Defects carried forward (named, with the bar a fix must meet)

1. **Restore-path defect.** After a runtime replacement, the S2 runner's
   only automatic restore is a disabled cron. Traced case: replacement
   00:04:17Z; broker restored 00:08:05Z only by a manual guard run;
   runner still down at 00:21Z. A fix must prove the guard runs after a
   replacement with no human in the loop and the service is back within
   minutes — e.g., the health-check cron re-enabled and observed firing,
   or an equivalent always-on restore path. (This lane did not re-enable
   the cron; that is a scheduling change for the parent/Luc.)
2. **Stall-without-exit defect.** The runner can spin indefinitely with
   a frozen journal and status file while systemd sees a live process,
   so no restart ever happens. Traced case: this report (freeze at
   00:30:25Z, still frozen 00:43Z, ~63% CPU throughout). A fix must
   prove a liveness bound on a traced stall: the process exits (letting
   systemd restart it) or the main loop demonstrably recovers when
   websocket servicing starves. The Rust intake removes the starvation
   class on the new path; the python_direct fallback still needs this
   property.
3. **Collateral wipe: ttl-watchdog.service** was also removed by the
   replacement and is not currently installed. There are no live quotes
   (0 sent, recovery confirmed all-terminal), so there is no stale-quote
   exposure today, but the arm's independent cancellation safety net is
   absent until it is restored.

## Records

- This report; OPS-226 registry step note in
  ~/workspace/beezy/WORKSTREAMS.md; both pushed to
  beezy-ops/reference-docs-2026-12-27 under beezy-docs/ (read-back
  verified); check_registry.py run.
- State dir: ~/workspace/beezy/mak02-participation-s2 (journal, funnel,
  health.log entries of 00:23:41Z).
