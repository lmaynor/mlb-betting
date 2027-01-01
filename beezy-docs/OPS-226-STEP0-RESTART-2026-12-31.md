# OPS-226 Step 0 restart, executed Dec 31, 2026

**Outcome: the arm is live again.** Every pre-restart condition in Neon ruling
RUL-20261231-s2-readback-restart.md passed, in the ruling's order. The planning
bound is now the ruled form, bound_contracts = ceil2(T / (1 - p)). The venue
residue from the first send is reconciled to the cent and closed. The arm
restarted at the $5 canary bound at 19:55 CT (2027-01-01T01:55:41Z) and is
running and deciding. The canary did not clear: no send on the fixed build has
rested venue-confirmed with a verified exact-cent reserve match yet, so the $5
bound stays and the $25 cap does not restore. Money state is unchanged:
realized $2.20 all-time, automated realized $0, fills 0, executions 0.

Background in one paragraph: the arm's first-ever send (Dec 31, 18:23 CT,
quote q:4fc6fb7a-889c-4475-8a61-5a95e2137573, venue id
728242c5-cb28-862a-93ea-66717ea84686, $1.00 target cost at NO 0.69) read back
3.07 contracts against the 1.43 planning bound. The engine deleted the quote
in the same second, tripped the integrity halt, and killed the arm. Diagnosis
(OPS-226-READBACK-BREACH-DIAGNOSIS-2026-12-31.md): the estimator priced the
venue's count on our NO price at our maker fee coefficient; the venue derives
it on the counter price at the requester's fee.

## Condition 1: bound amended to the ruled form. PASS

Agy (gemini-4-hydrogen-high) amended s2_risk.py on branch
beezy-ops/ops-226-wedge-fix, commit 143bfc0, replacing the dual-fee-schedule
estimator at 303d3c3. venue_derived_count / bound_contracts now compute
ceil2(T / (1 - p)) in exact Decimal arithmetic, ROUND_CEILING to 0.01
contracts, unified across fee-inclusive and fee-exclusive target-cost RFQs.
The fee_rate and excludes_fees parameters remain for call-site compatibility
and are unused for the count. The diff was reviewed line by line by this lane:
the proof comment matches the ruling (for any requester fee f_req >= 0,
N_venue <= T / ((1 - p) + f_req) <= T / (1 - p) <= ceil2(T / (1 - p))). Sanity
values: bound(1.00, 0.69) = 3.23; (10, 0.55) = 22.23; (5, 0.55) = 11.12;
(10, 0.65) = 28.58; (10, 0.78) = 45.46, identical with excludes_fees=True.

## Condition 2: probe check. PASS, ceil2 governs, no integer fallback

Independent Decimal check of every recorded Dec 26 probe cell
(KALSHI-DEMO-PROBE-2026-12-26.md) plus tonight's live cell. Every cell
satisfies venue_derived <= ceil2(T / (1 - p)) and <= raw T / (1 - p), so the
integer-ceil fallback does not trigger.

| T | fee mode | no_bid | venue derived | T/(1-p) | ceil2 bound | covered |
|---|----------|--------|---------------|---------|-------------|---------|
| 10 | incl | 0.55 | 21.39 | 22.2222 | 22.23 | yes |
| 5 | incl | 0.55 | 10.69 | 11.1111 | 11.12 | yes |
| 5 | excl | 0.55 | 11.11 | 11.1111 | 11.12 | yes |
| 25 | excl | 0.55 | 55.55 | 55.5556 | 55.56 | yes |
| 25 | incl | 0.56 | 54.66 | 56.8182 | 56.82 | yes |
| 10 | incl (maker seat) | 0.55 | 21.73 | 22.2222 | 22.23 | yes |
| 10 | incl (maker seat) | 0.65 | 27.77 | 28.5714 | 28.58 | yes |
| 10 | incl (maker seat) | 0.78 | 43.47 | 45.4545 | 45.46 | yes |
| 1 | incl (live, Dec 31) | 0.69 | 3.07 | 3.2258 | 3.23 | yes |

## Condition 3: post-read-back reserve true-up. PASS (wired, unit-tested)

The true-up did not exist: record_readback only stored the read-back count.
Commit 143bfc0 extends S2RiskLedger.record_readback, inside its BEGIN
IMMEDIATE transaction, to recompute reserved_fee and reserved_wc at the
read-back contract count from the row's stored price, preserving the 0-row
no-op when the quote row is absent. s2_engine.py is unchanged. Unit test on
tonight's cell (T=$1.00, price 0.69, read-back 3.07 against bound 3.23):
pre-read-back reserve fee 0.0242 / worst case 2.2529; after record_readback,
fee 0.0230 / worst case 2.1413, matching the venue read-back worst case to the
cent. The canary exact-cent match now compares this trued-up reserve against
Kalshi's actual reserved balance delta, per the ruling's two-stage contract.
Known limitation, observed and out of this lane's scope: journal intent rows
keep the pre-true-up reserved_exposure, and the recovery path
(ensure_quote_reservation_for_recovery) reconstructs from journal intent, so a
mid-flight recovery could restore pre-true-up values into a fresh ledger row;
the live risk ledger is the accounting store the caps read.

## Condition 4: test bar. PASS

Full suite on the exact deploy tree (pristine checkout of the deploy tip):
710 passed, 2 skipped, 0 failed in 163.43s (baseline on 303d3c3: 698 passed /
2 skipped). The suite includes the new ceil2 probe-cell coverage, the 0%-fee
requester cells, the over-cap read-back still deleting and halting on the
ceil2 basis, the Dec 31 breach cell now verifying (3.07 <= 3.23), and the
true-up test. Agy's own run in its working tree reported 714 passed / 2
skipped; the 4 extra tests are a parallel lane's uncommitted quotes_sent
counter tests (Step 1 scope), which are not in the deploy tree.

## Condition 5: venue reconciliation. PASS (all four checks)

Read-only, broker-attributed (consumer ops226_s2, through the account-wide
rate broker and the live spend journal), production account, window
2027-01-01T01:53:49Z to 01:53:58Z:

- (a) Open quotes list: 0 open quotes; venue id 728242c5-cb28-862a-93ea-66717ea84686 absent.
- (b) GET /communications/quotes/728242c5-cb28-862a-93ea-66717ea84686: HTTP 404, not_found. Terminal.
- (c) Fills since 2027-01-01T00:00:00Z: 0 total, 0 KXMVE, 0 at or after the send minute. Executions for the quote: 0.
- (d) Balance: total cash $405.4699 exact, shard 1 $300.0000 exact, $0.00 locked for the quote. Positions: 0 KXMVE; the one nonzero position is KXNCAAF-27-ND (Luc's Notre Dame title position, shard 0), unrelated.

Execution note, recorded honestly: the first attempt at check (a) errored
with HTTP 403 (Either_creator_user_id_or_rfq_creator_user_id_must_be_filled);
the endpoint requires a creator filter. The check was re-run with the arm's
own production call shape (s2_engine.get_quotes: status=open,
user_filter=self, limit=500, paginated) and passed. Checks (b), (c), and (d)
passed identically on both runs. Corroboration: the killed runner's recovery
sweeps had already recorded the venue DELETE returning 404 on every retry,
and its last balance polls (2027-01-01T01:32:25Z) read the same totals.

## Condition 6: append-only close. DONE

With all four checks passing, at 2027-01-01T01:54Z:

- Journal event reconciled_cancelled_absent_on_venue appended (ref
  4fc6fb7a-889c-4475-8a61-5a95e2137573), payload logging the timestamped venue
  check outputs and the first-attempt 403 note.
- Quote q:4fc6fb7a-889c-4475-8a61-5a95e2137573 moved cancel_pending to
  cancelled via Journal.set_quote_state, with the reconciliation note.
- S2RiskLedger.release_quote returned True: the risk row moved reserved to
  released, releasing the $0.9975 local hold (reserved_wc 0.9975 retained as
  history). No prior journal rows were mutated or deleted.

## Condition 7: deploy and restart. DONE, verified live

- Deploy tip 2d29281 (143bfc0 plus a manifest re-freeze commit) checked out in
  the live worktree ~/workspace/mlb-betting-mak02-participation. All 18 changed
  files sha256-verified identical to the branch tree, including s2_risk.py
  fe4a224d0037d982a3622c0fd5f76b2fa22c1848d543375e5b62db0c8c7d5a19 and
  manifest.json 706cfba2bf00709c872cf450a0c876500db1b841590e9d68222da41052235843.
  manifest.py verify in the live checkout: MANIFEST OK. (The manifest's
  code-file hash set does not cover s2_risk.py; the deploy hash check above is
  the coverage for it.)
- Latches cleared by the operator path on the new code:
  S2Engine.clear_integrity_halt(operator=ops226_step0_lane, ...) returned True,
  then Journal.reset_kill(). Both meta keys (s2_integrity_halt,
  kill_reason:mak02_participation) confirmed absent afterward, as is the
  ledger's integrity_halt.
- Restart through s2_service_guard.py --ensure: service_guard_restored at
  2027-01-01T01:55:41Z; ops-226-runner.service active. Canary file
  canary_5usd.active in force: restart at the $5 bound.
- Post-restart verification: state RUNNING, killed false, probe_pending false;
  decisions_total climbed from 661,893 (kill-time journal count) to 662,318
  and rising; status writes advancing (one 152s-old read during the initial
  backlog drain, then cycling normally; journal decisions never stalled);
  first conservation event on the new build landed 2027-01-01T02:00:08Z with
  discrepancy 0 and orphan_outcomes 0; systemd NRestarts 0 since start, so
  watchdog and liveness exits are not rising (pre-kill cumulative was 31).
  quotes_sent reads 0 on the status surface; that counter's definition defect
  (it never counted the breach-deleted send) is Step 1 scope, not changed here.

## What this lane did not touch

The wedge worktree carries a parallel lane's uncommitted edits (journal.py,
s2_runner.py, untracked tests/test_s2_quotes_sent_counter.py: the Step 1
quotes_sent counter patch). They were left exactly as found, are not in
commits 143bfc0 / 2d29281, and are not in the deployed tree. The deploy tree
was built and suite-verified in a pristine worktree so the Step 0 deploy
carries only Step 0 changes. Shard cash was not moved by this lane.
S2_INTAKE_MODE stays python_direct; the Rust cutover remains Luc's call.
