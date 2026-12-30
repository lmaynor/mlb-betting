# OPS-226 Build 2: S2 read-budget behavior + estate Kalshi rate broker — Dec 30, 2026

**Outcome, plainly: Build 2 is built and proven in tests. A transient Kalshi rate
limit on a read can no longer kill the S2 arm. The arm itself is still down and
nothing here re-arms it: under the Neon spec's own sequencing, live re-arm waits
for Build 1 (the follower throughput build) to pass its cases too, and for Luc's
word. This build removes the second of the two structural blockers that produced
zero sends on Dec 29.**

Built by agy (default model, `~/.local/bin/agy`) as the code hand from
`~/workspace/beezy/S2-READ-BUDGET-AGY-BRIEF-2026-12-30.md`, implementing the Neon
ruling Q4/Q5 (`argon-rulings/2026-12-29-ops232-ops226-follower-ratelimit-spec-NEON-RULING.md`).
The parent reviewed the diff, re-ran every test independently, caught one real
defect agy had missed (the broker's limits parser did not recognize Kalshi's
actual `/account/limits` payload shape), sent it back, and verified the fix
against a measured live payload. Branch `beezy-ops/ops-226-read-budget-build2`,
stacked on `beezy-ops/ops-226-split-fuzzy-policy` (7c2e348), in its own worktree
(`~/workspace/beezy/s2-read-budget-wt`). The live service was never touched.

## Commits

- `9338505` — the build: read backoff, balance freshness, write-429 classification,
  PARKED_READ_OUTAGE, polling trims, spend journal, rate broker (agy).
- `08754a1` — the limits-parser fix against the measured payload (agy code,
  committed by the parent after review; see Provenance).

Suite: **543 passed** in the parent's own final run (baseline 530 on the branch
base; +13 new tests). Frozen manifest verifies (`MANIFEST OK`); no manifest-covered
frozen file was edited (`engine.py`, `runner.py`, `journal.py` untouched; OPS-223
behavior unchanged — `RateLimitStop` still exists and still fires for the control
arm's own paths, S2 overrides its read paths in `s2_runner.py`).

## What was built (Neon Q4/Q5, item by item)

1. **Header-aware read backoff** (`s2_read_budget.py`, wired through `s2_engine.py`
   and `s2_runner.py`). `KalshiAPIError` now carries response headers (5-line
   change in `mlb/execution/kalshi/client.py`, backward compatible). Every S2 read
   (balance, quotes list, leg market status, settlement and recovery lookups) runs
   through `execute_read_with_backoff`: on 429/5xx/timeout, up to 3 retries per
   poll cycle, delay = `Retry-After` if present, else
   `max(X-RateLimit-Reset wait, base * 2^attempt)` plus full jitter, 30 s cap;
   base 200 ms general reads, 1,200 ms on `/portfolio/balance`. Every backoff is
   journaled with endpoint class, attempt, delay, and the governing header. First
   200 recovers with no exit, no kill, no latch. A latched SEND_UNCERTAIN keeps
   its latch; its scoped lookup retries with the same backoff until a 200.
   The old kill paths are gone from S2: `_check_429` no longer kills, the
   settlement sweep no longer raises `RateLimitStop` on a read 429.
2. **Balance freshness for sends** (engine). Bounds: 300 s idle (no open quotes,
   no fill in the last 5 min), 60 s active; mandatory event-driven refresh after
   any fill, settlement, cancel-confirm, or insufficient-balance 400, spaced at
   least 1.5 s; sends compute
   `effective_free_cash = last_shard_balance - locally_reserved_since_read`.
   Past the bound with no fresh read: `ABSTAIN_STALE_BALANCE`, arm stays alive.
3. **Write-path 429 classification** (engine). A 429 on POST /communications/quotes
   is `TERMINAL_REJECT_RATE_LIMIT`: reservation released, new sends backed off by
   `max(Retry-After, X-RateLimit-Reset, 2 s)`, never a SEND_UNCERTAIN latch
   (reserved for timeouts, dropped sockets, 5xx). POST /confirm runs on its own
   lane in the transport guard and is never gated by read backoff state.
4. **PARKED_READ_OUTAGE** (runner + `ReadOutageTracker`). At 300 s of continuous
   read failure: park (distinct from SEND_UNCERTAIN and from killed), stop new
   evaluations/sends, cancel resting quotes over the Write bucket with
   header-aware backoff, drop to a 60 s recovery heartbeat (balance + scoped
   quotes list), WARN log. At 15 min parked: `s2_read_outage_alert` journal event
   + status flag, still alive and probing. Self-clear only after 2 consecutive
   clean probe rounds at least 5 s apart.
5. **Polling trims + spend journal**. Balance poll 120 s idle / 30 s while quotes
   rest; hard 2.0 s minimum spacing between the runner's Kalshi REST calls;
   quotes-list polling only while quotes are open or a reconcile is pending
   (15 s), WebSocket lifecycle primary; GET /account/limits once at boot,
   journaled (read-only; no upgrade path exists in the code). Every Kalshi REST
   call through the S2 request path is appended to a spend journal with
   `ts, consumer_id, endpoint_class, status, x_ratelimit_remaining,
   x_ratelimit_reset, retry_after_s, latency_ms`, with a per-minute per-consumer
   summarizer. The arm's consumer_id is `ops226_s2`.
6. **kalshi_rate_broker** (`mlb/execution/kalshi/rate_broker.py`, this repo's
   venue layer; the ruling text names `beezy_exec/venues/kalshi/`, which does not
   exist in this repo). Core broker class with injectable clock plus a UNIX-socket
   daemon entry point and client. Three buckets (`read_general`, `read_balance`,
   `write_orders`) initialized from GET /account/limits. Tier policy while S2 is
   live: Tier 0 hard reservations of 40% of read_general and 60% of write_orders,
   exclusive read_balance priority under a global 1.1 s spacing lock; Tier 1
   capped at 40% of read_general and zero direct balance hits (served from the
   broker's shared 10 s cached balance); Tier 2 hard-capped at 10% of
   read_general, auto-paused to 0 when headroom < 30% or any 429 in the last
   60 s, and blocked from balance reads and bulk market scans while S2 is live.
   Fail-safe: broker unreachable → Tier 0 fails open, Tiers 1/2 fail closed.
   S2 routes through the broker when `KALSHI_RATE_BROKER_SOCKET` is set
   (consumer `ops226_s2`, tier 0); unset, the local path applies (backoff and
   spend journal still on), so the frozen config surface is untouched.
7. **Exhaustive hard-stop list**. Agy audited every kill/hard-exit site reachable
   from the S2 runner and engine. Rewired: the `_check_429` kill, the
   settlement/reconcile/fee-reconcile `RateLimitStop` raises, the loop's
   `except RateLimitStop` kill-and-exit, and `on_quote_accepted`'s missed-confirm
   kill (transient causes now degrade to Q_DECLINED with the reservation held for
   recovery; only a hard auth error kills there). Left standing, all inside the
   ruling's list: integrity halt (cap breach, read-back breach, wrong-side,
   unreconciled corruption), envelope halt (-$500), fee-unreported execution
   discrepancy. Three further sites were deliberately left and are flagged under
   Divergences, not silently resolved.

## The four traced acceptance cases (all PASS, parent-verified)

- **Case 2.1** `test_case_2_1_transient_read_429_then_503_recovers_with_backoff`
  — transient read 429 then 503 with Retry-After / X-RateLimit-Reset: header-aware
  backoff journaled, zero runner exits/kills, self-recovery on the first 200. PASS.
- **Case 2.2** `test_case_2_2_sustained_6min_read_outage_parks_cancels_and_clears`
  — 6-minute read outage: parks at 300 s, resting quotes cancelled via the Write
  bucket, 60 s probes, a single 200 (and a 200 followed by a 429) does not clear,
  two consecutive clean rounds at least 5 s apart clear, a pre-existing
  SEND_UNCERTAIN latch untouched throughout. PASS.
- **Case 2.3** `test_case_2_3_write_429_terminal_no_latch_vs_timeout_latches_and_clears`
  — write 429 releases the reservation as TERMINAL_REJECT_RATE_LIMIT with no
  latch; a socket timeout on the same call latches SEND_UNCERTAIN and self-clears
  via a scoped 200 lookup. PASS.
- **Case 2.4** `test_case_2_4_ten_minute_contention_tier0_tier1_tier2`
  (in `test_rate_broker.py`) — 10 simulated minutes of Tier 0 + Tier 1 + noisy
  Tier 2 contention: zero Tier 0 429s, zero balance 429s, 100% consumer
  attribution in the spend journal. PASS.
Plus focused tests: balance freshness bounds and ABSTAIN_STALE_BALANCE, an AST
audit test proving no read-failure path raises RateLimitStop or kills, broker
fail-safe (Tier 0 open / Tiers 1-2 closed), the socket round-trip, broker env
wiring, and the real-payload parser test. New-test files run standalone:
12 passed, then 13 after the parser fix.

## Measured account tier (one read-only call, Dec 30)

Exactly one GET /account/limits was made (read-only client, max_retries=0,
1,281 ms, no 429; **no tier upgrade attempted or executed**):

```json
{"grants": [], "read": {"bucket_capacity": 600, "refill_rate": 200},
 "usage_tier": "basic", "write": {"bucket_capacity": 100, "refill_rate": 100}}
```

The account is on the **Basic** tier. Broker operating numbers on this measured
payload (verified by the parent against the built code): read_general 200/s with
capacity 600, write_orders 100/s with capacity 100, read_balance held at the
conservative 1.0 sub-bucket rate under the 1.1 s Tier-0 spacing lock (the payload
exposes no balance bucket and no per-endpoint token costs; the lock is the
control, which is also the honest read of Dec 29: the balance endpoint is where
the shared budget actually bit). Broker core is 650 lines including the daemon
and client (the ruling estimated 150-200 for the core logic alone).

## Divergences and what did not get built as written

1. **Three kill sites left standing against the ruling's "exhaustive" list**
   (agy flagged, parent concurs it is a ruling question, not a build choice):
   the preregistered CLV adverse-selection auto-halt (20+ fills, mean leg CLV
   below -1.5c; arguably a financial/risk cap breach and the same mechanism as
   the postmortem's markout circuit breaker), and the `s2_clv_record_failed` /
   `s2_clv_update_failed` SQLite write kills, which fire immediately rather than
   after the list's "disk exhaustion over 15 minutes" (no 15-minute disk-full
   timer exists yet). All three stay live until Neon or Luc rules on them.
2. **R3 supersedes the Dec 29 balance-lane classification for one case**: a 429
   on POST /communications/quotes previously classified `SEND_REJECTED_FINAL`;
   it now classifies `TERMINAL_REJECT_RATE_LIMIT` per the ruling. The one prior
   test assertion was updated, with a comment, to match.
3. **Confirm-path broker acquire is non-blocking accounting** (timeout 0): a
   confirm can never be delayed by bucket state, so Tier 0's 60% write
   reservation governs sends and cancels but does not throttle confirms. This
   follows the ruling's own fail-open-for-confirm rule.
4. **The 2.0 s REST spacing is bypassed on iteration 1 when
   `force_due_on_start=True`** so forced startup sweeps all run in that
   iteration (a pre-existing frozen-clock test contract); it is enforced on
   every normal polling iteration.
5. **Not built (estate-wide enforcement, outside this branch)**: the CI
   import-linter ban on unbrokered Kalshi calls, routing the other VM consumers
   (OPS-223 control, recorders, TTL watchdog) through the broker, the off-VM
   AD_HOC_REMOTE client cap, and deploying the broker as a standing service.
   The broker, its socket protocol, and the S2 wiring exist and are tested;
   adoption by the other consumers is separate work.
6. **The limits parser as first committed did not recognize the real payload
   shape** and would have run on the 5/1/5 defaults with the real account.
   Caught in parent review because the tier was measured live; fixed in
   `08754a1` with a regression test feeding the exact measured payload.

## Provenance

Agy's first run completed cleanly (exit 0, commit `9338505`, its own suite run
542 passed). Agy's second run (the parser follow-up) was interrupted by a
runtime restart after it had edited `rate_broker.py` and its test but before it
ran the suite or committed; the parent reviewed that diff line by line, ran the
targeted tests (22 passed) and the full suite (543 passed), verified the parser
against the measured payload directly, and committed it as `08754a1`. The
credential fetch for the tier read used the estate's in-memory pattern with a
longer gcloud timeout (the loader's 30 s timeout cannot survive the current
egress-proxy latency; a metadata-only describe took ~68 s). Credentials were
never written to disk or logs.

## What remains before the arm can fire

Unchanged from the ruling's close gate, and none of it is done by this build:
Build 1 (follower throughput + EDQUOT) must land and pass Cases 1.1-1.3; then
the live worktree switches to this branch's tip, the `kalshi_429` kill is reset
through the journal's manual path, and the arm re-arms with the $5 canary marker
(still present and unspent) on Luc's word, targeting the Thu Dec 31 evening /
Fri Jan 1 close.
