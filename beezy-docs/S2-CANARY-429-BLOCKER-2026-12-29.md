# S2 canary + the kalshi_429 blocker — Dec 29, 2026 (OPS-226)

**Blocker, stated the moment it was proven (Luc's instruction): the activation
cannot close until the estate's Kalshi read-budget problem is decided. The
runner has now tripped its designed `kalshi_429` kill twice in a row, both
times on the same call, minutes after an armed start. Everything upstream of
the venue read budget is done: the $300 is on shard 1, the stack is live,
the latch cleared, the canary cap is in force. No quote has sent yet, so the
canary is unspent and the $25 restore has not triggered.**

## What happened after the activation report (03:05Z)

1. **Canary implemented (Luc's amendment, Dec 29, 9:21 PM CT).** Smallest
   change that does not touch the frozen config or its test surface: a
   marker-file hook in `s2_runner.main()` (commit `7c2e348` on
   `beezy-ops/ops-226-split-fuzzy-policy`, stacked on e760582). While
   `canary_5usd.active` exists in the state dir, an armed start runs with
   `per_quote_cap = 5.00` instead of the standing $25.00; application is
   journaled as `s2_canary_cap_applied`. Suite 530 passed (the hook is inert
   without the marker; an earlier attempt that changed the frozen default
   broke 14 worst-case tests and was reverted in favor of this route).
   Live worktree switched to 7c2e348, marker created, runner restarted.
2. **The latch cleared.** In that armed start (03:30:49Z) the recovery
   completed and `sends_resumed` fired; `sends_paused` is cleared. The
   milestone the activation report left open is closed.
3. **First kill (03:33:04Z).** `GET /portfolio/balance` (the shard-balance
   refresh) returned HTTP 429 `too_many_requests`. The transport recorded
   the 429 and the runner's designed hard stop tripped the kill
   (`kill_reason=kalshi_429`), ran kill recovery (all terminal), and exited.
   No quote had sent; nothing was resting; no loss.
4. **Operator reset + one restart (03:41:12Z).** Cause understood (a
   transient venue rate limit on a read; nothing filled, nothing owed), the
   kill was cleared through the journal's designed manual path
   (`Journal.reset_kill`, "Manual reset only. Nothing in the engine calls
   this on its own."), and the service restarted armed with the canary in
   force.
5. **Second kill (03:45:00Z).** Same call, same result:
   `GET /portfolio/balance` → HTTP 429, kill tripped again ~4 minutes after
   the armed start. The service is inactive in `killed_recovery`; the
   service guard's cycles start it into the killed gate and it exits, which
   is the pre-existing guard behavior for a killed arm. **The kill was NOT
   reset a second time.** Two identical failures is a structural fact, not
   bad luck.

## Diagnosis

The 429 lands on the first ordinary read after the startup burst. The
startup sequence itself is read-heavy (creator-scoped quotes scans paging
six statuses at limit=500, balance reads), and the account's Kalshi read
budget is shared with the TTL watchdog, the OPS-223 control runner, and
every other estate caller on the same account and egress. The balance read
is where the exhausted budget surfaces, twice identically. The runner's
response to any 429 is a latching kill by design; whether a read-path 429
should latch a kill rather than pause-and-back-off is a design question,
and thinning the read load (recovery paging scope/cadence, the 300 s
balance refresh, caller staggering) is an ops decision. Neither is
improvised inside the fixes-only freeze at midnight; both are named here
for Luc's / the parent's decision, alongside the account-tier option.

## State at report time (~03:52Z, Dec 30)

- Shard 1: $300.00 (transfer stands). Shard 0: $105.47.
- Code live in the worktree: 7c2e348 (full stack + canary hook). Canary
  marker present and unspent; standing bound still $25 in the frozen
  config, canary cap $5 in force on any armed start.
- Journal: all quotes unsent, $0 unresolved, latch cleared, kill tripped
  (`kalshi_429`, second time), kill NOT reset.
- Quotes sent under the activated stack: 0. Fills: 0. The Friday (Jan 1)
  close for the canary and first-send evidence is blocked on the
  read-budget decision above, not on anything in the transfer, the stack,
  or the venue account.
