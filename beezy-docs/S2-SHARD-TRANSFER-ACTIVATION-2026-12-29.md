# S2 shard transfer and activation — Dec 29, 2026 (OPS-226)

**Outcome in plain words:** the $300 is on the quoting shard, the staged stack
(balance fixes, timestamp fix, split fuzzy policy) is the live code, the
runner is armed on it, and every stale quote row from the Dec 29 rejection is
reconciled terminal. The one milestone not yet observed is the sends latch
clearing and the first new quote going out: both are queued behind the
runner's main loop, which is grinding through a multi-gigabyte tape catch-up
read on this box's slow disk (details below). The arm is live and supervised;
nothing is waiting on a human step.

## Step 1 — the transfer (Luc's order, "Move the shard then", Dec 29, 8:20 PM CT)

Route: the estate's own proven client method, `transfer_between_shards` in
`mlb/execution/kalshi/client.py` — POST `/portfolio/intra_exchange_instance_transfer`,
amount in centicents, source/destination `event_contract`. Same route as the
November demo transfer ($5.00, Nov 11) and the November production $25 move
to the combo shard (latency-fix-build-2026-11-26.md). Credentials: production
pair from GCP Secret Manager via `secrets_loader.py`, in memory only, never
printed or written.

- Pre-transfer balances (signed GET /portfolio/balance): shard 0 $405.4699,
  shard 1 $0.0000, shards 2/3 $0.0000. Exactly as expected.
- Transfer: $300.00, shard 0 → shard 1. Venue response: transfer id
  `c479865c-8c9d-44b9-83fa-c661a070ab5d`. Single attempt, no retry needed.
- Post-transfer balances: shard 0 $105.4699, **shard 1 $300.0000**, shards
  2/3 $0.0000. Confirmed on the immediate re-read. The Notre Dame position
  (451.23 shares KXNCAAF-27-ND) untouched; portfolio value $99.2706.

## Step 2 — activation (stacked branch at e760582)

- Live worktree (`~/workspace/mlb-betting-mak02-participation`) switched to
  commit `e760582` (branch `beezy-ops/ops-226-split-fuzzy-policy`, checked out
  detached because the branch is held by the lane's side worktree at
  `~/workspace/beezy/s2-split-fuzzy-wt`; same commit, same tree).
- Runner restarted via `ops-226-runner.service`. Startup pre-arm recovery,
  running the repaired creator-scoped lookup, accrued the absent-proof rounds
  (2 rounds spanning the 120 s grace) and resolved **all 14 stale rows**:
  the Dec 29 `send_uncertain` quote is reconciled **rejected-not-placed**
  (venue lookup returns no quote; state `unsent`, note
  `recovery_send_absent_on_venue`), and the 13 held intents resolved
  `unsent`. The shard check journaled `s2_shard_balance` with quoting shard 1
  cash **$300.0** (breakdown 105.4699 / 300.0000 / 0 / 0). Runner armed
  (status mode `armed`, armed=true), decisions flowing (lifetime decisions
  614,545 → 615,012 in the first stretch; rfqs_seen 251 by 02:44Z).
- One further QUOTE decision reached at 02:45Z was held at INTENT by the
  still-set latch (cross-game basket, BKN@POR + PHI@SAC, $5.9884 reserved);
  it has since resolved `unsent` through the same absent-proof path. All 30
  journal quotes are now `unsent`; both stores show zero reserved quotes.

## What has NOT happened yet, and why

`sends_paused` still reads `send_uncertain` and no `sends_resumed` event has
fired, so no new quote has been transmitted since activation. The resume
path is mechanical (`periodic_recovery_sweep` → `_maybe_resume_sends` →
`resume_sends`) and all of its store-side conditions are now met (no quote
in any reserved state in either store, no send_uncertain rows). What it is
waiting on is the main loop reaching its recovery timer: the loop's tape
follower is re-reading the BestBook tape from a low offset (main thread
observed in disk wait on page reads, process read_bytes climbing past
8 GB at roughly 1–10 MB/s on this disk), and loop timers, status writes,
and decision flow advance in bursts between grinds (decisions flowed
02:29–02:33Z, 02:40Z, 02:45–02:46Z). This is the follow-offset/rotation
seam noted in the D4 lane's report, made slower by the disk, not a new
defect found in this lane; no code was changed here, per the brief.

## Interruption handled during the watch

A VM replacement wiped `/etc/systemd/system/ops-226-runner.service` mid-watch
(the runner's earlier clean exit at ~02:46Z was the replacement, Result=success
on the old unit). The unit was restored the estate's way:
`s2_service_guard.py --ensure` reinstalled it from the canonical copy in the
state dir and started the service (service_guard_restored, unit_installed +
service_started, 02:50:52Z). The runner is active on the staged code as of
this report and the service guard + systemd supervision remain in place.
The first quote/fill will also fire the standing s2-event-watch alert to the
main chat when it happens.

## State at report time (~03:05Z, Dec 30)

- Service: active, armed, on e760582. Shard 1: $300.00.
- Journal: 30 quotes, all `unsent`; unresolved exposure $0.
- Latch: still set, resume conditions met in both stores, awaiting the
  loop's next recovery sweep. Quotes sent since activation: 0. Fills: 0.
