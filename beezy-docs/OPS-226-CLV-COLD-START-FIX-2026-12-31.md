# OPS-226 CLV cold-start fix — Dec 31, 2026

Lane for the first-CLV-sweep stall exposed during the funnel-conservation
deploy verification (deploy report:
~/workspace/beezy/OPS-226-FUNNEL-CONSERVATION-DEPLOY-2026-12-31.md).
**Nothing was deployed. The arm stays live on `efadd7f`, untouched and
deciding throughout (verified at lane end: live worktree HEAD `efadd7f`,
status RUNNING, decisions_total climbing). The fix is built and proven on
branch `beezy-ops/ops-226-wedge-fix`, new tip `9b6792d` (code commit
`7f7fbf1` + manifest re-freeze), on top of the live tip `efadd7f`.
Deploy is Luc's separate call.**

## Bottom line

The first CLV sweep after a cold start was paying for all CLV history
ever recorded, every 15 seconds, forever. Its most expensive statement,
`S2ClvStore.open_print_legs`, scanned all 240,295 leg rows in the live
store (plus a sort) to return zero rows, because the store holds zero
unclosed VALID prints: 41,866 of 41,877 prints are void and their legs
are never eligible. On a warm cache that scan costs ~0.7 s; on the cold
cache of a freshly replaced machine it cost 24.2 s in this lane's
controlled reproduction, and live on Dec 31 — with every arm restarting
at once under a prime-time backlog — it is the statement the liveness
watchdog caught at 242.6 s (exit #31). The fix makes every sweep read
proportional to the prints that actually qualify: two indexes on
`clv_prints` and `open_print_legs` driven from the prints side. First
sweep on the copied live state, cold cache: 29.60 s → 1.66 s;
`open_print_legs` itself 24.23 s → 0.03 s. Outputs are byte-identical
to the pre-fix computation (parity proof below). No CLV number that
feeds a decision changes; no leg is skipped; there is no watermark in
this fix at all — the reads are exact, just indexed.

## What the first sweep actually iterates (step 1: reproduction)

Consistent copy of the live stores taken read-only (SQLite online
backup, live arm untouched) at ~/workspace/beezy/ops226-clv/state/:
journal.sqlite3 997 MB, funnel.sqlite3 684 MB, s2_clv.sqlite3 53.6 MB
(41,877 prints, 240,295 legs, 5 close observations). Harness
(~/workspace/beezy/ops226-clv/repro_clv_cold_start.py) runs the REAL
`s2_runner.main()` startup path from the wedge worktree against a
scratch copy, page cache evicted per file (posix_fadvise DONTNEED),
venue surface stubbed exactly as tests/test_r2fix_f_s2_startup.py
stubs it, with per-phase timers on every CLV store method.

`clv_sweep` runs every 15 s in the main loop (CLV_SWEEP_INTERVAL_S).
Per call it does, in order:

1. Backfill prints for journal quotes in reconcile states — the live
   journal holds 41 quotes, all `unsent`, none in a reconcile state:
   a no-op.
2. `reconcile_with_journal` — iterates the non-void prints only (11 of
   41,877), one indexed journal decision + quote lookup each. First
   cold call 5.09 s (cold journal lookups), 0.02 s warm. Bounded by
   non-void prints; not the stall.
3. **`open_print_legs`** — the stall. Query plan (pre-fix): `SCAN
   clv_legs USING INDEX (rfq_id, leg_seq)` + probe `clv_prints` per
   leg + `USE TEMP B-TREE FOR ORDER BY`. It materializes and sorts
   every leg of every unclosed print (240,293 legs) and then discards
   all of them, because the filter `state = 'VALID'` sits on the
   prints side and no live print qualifies. Measured standalone on the
   copied store: 0.88 s warm / 0.58 s cache-evicted, returning 0 rows.
   In the full cold-start repro: **24.23 s** on the first sweep
   (0.71 s on the second, warm).
4. `has_incomplete_filled_past_deadline` — scans all 41,877 prints
   probing legs per print: 0.27 s cold / 0.17 s warm, returning False
   (zero filled prints live).
5. `evaluate_auto_halt` → `fills_accounting` — scans the prints table
   (0.01-0.11 s); the legs joins already drive from prints. Small
   today, same scaling class.

First pre-fix `clv_sweep` total in the repro: **29.60 s**; first
RUNNING status written at 88.3 s from process start. The live 242.6 s
magnitude did not reproduce on an idle VM — it needed the replaced
machine's full contention (all arms' startup scans paging in ~1.7 GB
of state at once, prime-time backlog). The scaling itself reproduced
exactly: the sweep's cost is set by total leg/print history (240k legs
and growing — every recorded print adds ~5.7 legs, and prints accrue
with quote attempts), not by the zero eligible legs pending. This is
the same defect class as the day's three earlier fixes, in the one
store they did not touch. It is a cost problem, not a correctness
problem: the sweep's results do not depend on how much history it
chews — the parity proof below shows the outputs are a pure function
of the qualifying prints, identical before and after.

## The fix (branch beezy-ops/ops-226-wedge-fix, on top of efadd7f)

Commits: `7f7fbf1` (fix + tests), `9b6792d` (manifest re-freeze).
Files: s2_clv.py, manifest.json,
tests/test_s2_clv_cold_start_fix.py (new). Nothing else: no runner,
journal, pricing, caps, frozen-terms, or S2_INTAKE_MODE changes.

1. **Two indexes in the store schema** (CREATE INDEX IF NOT EXISTS,
   the same pattern the cold-start fix used in the journal):
   `ix_clv_prints_state_closed` on clv_prints(state, closed) and
   `ix_clv_prints_filled_state` on clv_prints(filled, state). First
   open on the existing live-sized store builds them once: 2.65 s
   cold in the post-fix repro (41,877 narrow print rows; one-time).
2. **`open_print_legs` driven from `clv_prints`**: the join order is
   flipped so the planner searches prints via
   `ix_clv_prints_state_closed (state=? AND closed=?)` and probes
   legs by their (rfq_id, leg_seq) primary key. Verified in EXPLAIN
   QUERY PLAN for every sweep read: all are index SEARCHes over the
   qualifying print set; no legs scan remains. The accounting reads
   (`fills_accounting`, `has_incomplete_filled_past_deadline`) needed
   no query changes — with the (filled, state) index their existing
   plans switch from prints SCAN to SEARCH over filled prints.
   Same columns, same ORDER BY, same Python accounting: the result
   sets are the same rows in the same order.

## Proof

**Cold start, post-fix, same copied state, cache evicted**
(run-postfix.log): S2ClvStore.__init__ 2.65 s (one-time index build);
first `clv_sweep` **1.66 s** (reconcile_with_journal 1.62 s of it —
the 11 non-void prints' cold journal lookups; open_print_legs
**0.03 s**, has_incomplete ~0.00 s, accounting ~0.00 s); second sweep
1.34 s; first status_payload at **58.8 s** vs 88.3 s pre-fix;
main() returned rc 0, scratch status RUNNING with
decisions_total 656,314. Stated bound, met: first CLV sweep ≤ 5 s and
open_print_legs ≤ 1 s cold on this state (measured 1.66 s / 0.03 s),
inside the combined-fix cold-start envelope and far inside the
guard's 600 s bound.

**CLV output parity (exact diff, not sampling).** The raw live copy
exercises only the empty case (0 open legs, 0 fills), so both copies
were enriched identically (parity_enrich.py): 3 open VALID prints, 1
filled VALID open print with observed + missing legs, 1 filled
QUARANTINED, 1 filled UNRECONCILED, 1 filled VALID fully-observed
closed print, plus qualifying and stale close observations — all on
top of the full 240k-leg raw history. Outputs of open_print_legs (32
rows), fills_accounting, evaluate_auto_halt (both forms), summary,
has_incomplete_filled_past_deadline (5 `now` values bracketing the
deadline), and get_close_observation for every open leg were captured
under pre-fix code (/tmp/pkg-prefix, efadd7f) and post-fix code and
diffed as canonical JSON: **byte-identical**
(~/workspace/beezy/ops226-clv/parity-prefix.json vs
parity-postfix.json). No CLV number changes; no leg is skipped —
there is no watermark or windowing in this fix.

**Tests.** New module tests/test_s2_clv_cold_start_fix.py, 4 tests:
two correctness guards (open legs discriminate by state/order;
accounting exact on mixed states — pass on both builds), a query-plan
test (asserts ix_clv_prints_state_closed drives open_print_legs and
no legs scan; fails on efadd7f where the index does not exist), and
the timing repro using only pre-fix APIs (240,000 seeded legs / 40,000
void prints + 2 open VALID prints, cache evicted, the three sweep
reads timed): **1.781 s on efadd7f (fails the 0.5 s bound)**,
~0.005 s on the fix. Full suite on the new tip: **682 passed,
2 skipped** (678 + 4 new), with the wedge
(tests/test_s2_wedge_fix.py), cold-start
(tests/test_s2_cold_start_fix.py), and funnel-conservation regression
tests passing unchanged.

## What remains true and what is Luc's

- The arm is live on efadd7f with the CLV scan still in it; this build
  (9b6792d) is NOT deployed. Deploy is Luc's separate call. If
  deployed, the first start on the new build pays the one-time ~2.7 s
  index build; every start after that gets the bounded sweep.
- All four history-proportional startup/sweep costs found on Dec 31
  are now fixed in builds: journal flush wedge (live), startup count
  + funnel reconciliation (live), hourly conservation join (live),
  and the CLV sweep reads (this lane, not deployed).
- Residual, reported plainly: `reconcile_with_journal`'s first cold
  call (~1.6-5.1 s) is journal-side cold lookups for the 11 non-void
  prints; it is bounded by non-void print count, not by leg history,
  and shrinks as the journal warms. Left as is.
- Housekeeping: copied state, harness, parity scripts and captures,
  and run logs stay under ~/workspace/beezy/ops226-clv/ (state/,
  run-prefix.log, run-postfix.log, parity-*.json). The scratch run
  dirs (run-prefix/, run-postfix/) hold mutated copies of the live
  stores and can be deleted freely.
