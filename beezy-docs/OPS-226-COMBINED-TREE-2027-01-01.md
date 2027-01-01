# OPS-226 Combined Co-Deploy Tree — WS2 + WS4 + Name-Matching on the Live Lineage — 2027-01-01

## Plain-language summary

The three Dec 31 / Jan 1 lanes that were built on separate lineages — WS2
(decoupled tape reader, async journal, Q3 staleness rules), WS4 (fv_missing
failure-map journaling), and the name-matching fold — are now stacked onto
the live timing-fix lineage as one combined branch, merged seam by seam,
with the full suite green and a decision-parity replay against the live
code accounted for difference by difference.

**Combined branch:** `beezy-ops/ops-226-combined-tree`
**Combined tip:** `f56c3a58d58994042e9d712dedb9b4aed4bae369` (pushed to
lmaynor/mlb-betting via the Git Data API, SHA-exact, read-back verified)
**Base:** live tip `9947524` (timing-order fix on Step 0 `2d29281`)
**Suite:** 749 passed / 2 skipped / 0 failed
**Manifest:** re-frozen on the combined tree, `manifest.verify()` passes
(manifest hash `78ecf105de97de32d90216fa76de99084963a13a5d5f71de6694d2690238479b`,
git_head_at_freeze `21cd5fe`)
**Parity:** 128 replayed decisions; every difference is the Q3 reason-code
split (abstain reason becomes `S2_ABSTAIN_NO_LIVE_TWO_SIDED`); zero action
changes, zero price changes, conservation discrepancy 0 on both sides.

**Nothing is deployed.** The live arm still runs `9947524` at the $5
canary. Deploy is Luc's call at the Jan 2 gate. Both gate options run off
this one tree (see the preflight checklists): option (a) checks the tree
out and restarts with Python intake (WS2 + WS4 + name-matching live, Rust
not flipped); option (b) is the same checkout plus the `intake_mode`
flip to `rust_uds`. No second code deploy separates them.

Money state is untouched by this lane: realized $2.20 all-time, automated
$0, fills 0.

## The stack

| # | Commit | What it is | Origin |
|---|---|---|---|
| 0 | `9947524` | Live base: timing-order fix + its manifest re-freeze (Step 0 lineage) | live |
| 1 | `d859a2e` | WS2: AsyncEventJournal funnel claim/outcome records | WS2 `8a34800` |
| 2 | `a7a2f49` | WS2: TapeReaderService, health gates, Q3 carry rule | WS2 `67c80b1`, one seam resolved by hand (below) |
| 3 | `dc8bc14` | WS4: journal the fv_missing leg failure map | WS4 `a2ea48f`, one seam resolved by hand (below) |
| 4 | `f5689cc` | WS4: forward failure detail on the core runtime path | WS4 `cc8cb3d` |
| 5 | `c2da855` | Name-matching: ASCII fold in `prop_pricing.surname_of` | NM `9400ee7` |
| 6 | `21cd5fe` | Combined-tree integration fix: WS2's carry tests unpack the 5-value leg-build return | this lane |
| 7 | `f56c3a5` | Manifest re-freeze on the combined tree | this lane |

WS2's own manifest re-freeze commit (`161663c`) was deliberately not
carried: the combined tree re-freezes its own manifest at the tip
(commit 7), the same pattern every lane used.

## Merge resolutions, seam by seam

Only two production seams conflicted textually; both resolutions keep
both lanes' behaviors intact. Two test files carried both lanes' edits
to the same tests and merged semantically (verified by reading the
merged tests, not just by the green suite).

1. **`fast_screen` head (WS2 gate vs timing prepass).** WS2 inserts the
   tape health gate (`S2_TAPE_SILENT` / `S2_READER_LAG_STALE`) ahead of
   the leg build; the live lineage's timing prepass sits in the same
   spot. Resolution: WS2's early `created_ts`/`ws_recv_ts` computation
   first, then the tape gate, then the timing prepass. The gate goes
   first because it is the fail-closed health check and the prepass
   itself reads tape constituents; whenever the tape object has no
   `gate_reason` (every pre-WS2 construction, all existing tests) the
   gate is inert and the prepass behaves byte-identically to the live
   build. Each outcome keeps its own fields (`via_decide_s2=False` for
   the gate, `True` for the prepass).

2. **`_record_abstain_with_funnel` journal emits (WS2 clocks vs WS4
   failure map).** Both lanes inserted a guarded emit after the ESPN
   snapshot journal call, inside the same once-only block. Resolution:
   both emits kept, back to back, each in its own try/except — the
   `s2_fv_missing_legs` emit (only when the decision reason is
   FV_MISSING and a detail map is present), then the `s2_tape_clocks`
   emit. Neither emit can break the decision path; they are independent.

3. **`_build_leg_inputs_partial` arity (WS4) vs WS2's G.5.a block.**
   No textual conflict: WS2's two-regime carry block lives inside the
   function without changing its return; WS4's fifth return value
   (`leg_failure_detail`) is populated only at the fv_missing assignment
   site, which WS2's block does not touch (a leg rejected by the carry
   existence check is recorded as failure kind `no_live_two_sided` and
   is not an fv_missing entry, exactly as each lane designed it).
   `_leg_fail_reason` checks `no_live_two_sided` ahead of `fv_missing`
   (WS2), and WS4's detail map is journaled only for FV_MISSING
   decisions, so the two mechanisms compose without either seeing the
   other's cases. All call sites (fast_screen, handle_rfq main and
   ESPN-stale audit paths, core_runtime both paths, profile_replay
   wrapper) unpack five values. One integration fix was needed in
   WS2's own new tests: `test_lastknown_carry.py` unpacked four values
   at three call sites (written against WS2's 4-value tree); commit
   `21cd5fe` updates those unpacks to five values. No assertion changed.

4. **The two collision tests.** `test_direct_two_books_no_construction_book_count`
   now has WS4's 5-value unpack and WS2's `tape_carry_90s` assertion.
   `test_d_game_leg_last_known_still_live` is WS2's rewritten
   `test_d_game_leg_last_known_beyond_carry_rejected` (900 s pair
   rejects as `no_live_two_sided`) with WS4's 5-value unpack. Both read
   correctly as merged and pass.

5. **`core_runtime.py`.** Only WS4 touches it (failure-detail forwarding
   on the Rust core path). WS2's gates and clocks live in the Python
   runner's `_record_abstain_with_funnel` choke point, which the core
   runtime also records through, so core-path abstains emit
   `s2_tape_clocks` with the duck-typed null health fields WS2 designed
   for tape objects without a reader service; the core path has no
   `gate_reason` hook, matching WS2's built scope exactly.

6. **`prop_pricing.py`.** Name-matching only; byte-identical in the WS2
   and WS4 trees and outside the frozen manifest's CODE_FILES, so the
   fold stacked with no conflict and no manifest consequence.

## Suite

Full package suite on the committed combined tree
(`~/workspace/.rw-venv/bin/python -m pytest tests/`):
**749 passed / 2 skipped / 0 failed** (190 s). The lane-critical files
were re-run after the final manifest commit: 111 passed, including
`test_manifest.py` against the re-frozen manifest.

Delta accounting against the two reference trees:

| Tree | Suite | Basis |
|---|---|---|
| Live `9947524` | 719 passed / 2 skipped | measured by the timing lane |
| Name-matching tree | 731 passed / 2 skipped | 719 + 12 NM tests |
| WS2 tree | 725 passed / 2 skipped | 710 (its `2d29281` base) + 15 WS2 tests |
| WS4 tree | 722 passed / 2 skipped | 719 + 3 net WS4 tests |
| **Combined tree** | **749 passed / 2 skipped** | 719 + 15 (WS2) + 3 (WS4) + 12 (NM) = 749 |

The combined count is exactly the sum of the three lanes' contributions
on the live baseline; nothing was lost or double-counted in the stack.

## Decision parity (combined tree vs live 9947524)

Method: `parity_replay.py` compare mode, fast screen ON for both sides,
funnel claims from the surviving tape-covered window — received
2027-01-01 04:40:19Z to 06:47:33Z (Dec 31, 22:40 CT to Jan 1, 00:47 CT),
the exact span of the surviving BestBook roll
(`bestbook_books.jsonl.20270101T064735Z.jsonl`, head ts
1798786053.239701). The earlier Dec 31 windows the other lanes used no
longer exist on tape (rolling retention); this is the surviving Dec 31
window sample. 128 claims with recorded legs. Both sides replayed
against an identical frozen copy of that roll. Artifacts:
`~/workspace/beezy/combined-state/parity-out/` and
`~/workspace/beezy/combined-state/attrib-worker/` (the frozen tape copy
itself was deleted after the runs, per the tape policy).

Headline: **128 outcomes on each side; conservation discrepancy 0 on
both sides; reader rollups identical; zero action changes; zero
fair-value or quote-price changes.** Every one of the 128 baskets
abstains on both sides. 17 outcomes are byte-identical; 111 differ, and
every difference is in the expected classes below.

### Expected differences, enumerated

All 111 differing outcomes have candidate reason
`S2_ABSTAIN_NO_LIVE_TWO_SIDED`. The differing fields are only `reason`
and `eligibility_json` (which records the reason and the recording path,
`s2_gate` vs `s2_engine_decision`) in 107 cases, plus
`resolved_quantity` in 4 cases (below). Transitions (live reason →
combined reason):

| Live 9947524 | Combined | n | Mechanism |
|---|---|---:|---|
| S2_ABSTAIN_TIMING | S2_ABSTAIN_NO_LIVE_TWO_SIDED | 82 | At replay head the window's games are finished or distant; their legs' recorded ≥2-book pairs are all older than 90 s. Live code fell through G.5.a to the ParlayAPI fallback (screen deferred) and the engine's TIMING gate abstained. Combined code marks the leg `no_live_two_sided` at build time (existence check), so the screen abstains with the coverage-absence reason before TIMING is reached. |
| S2_ABSTAIN_FV_MISSING | S2_ABSTAIN_NO_LIVE_TWO_SIDED | 23 | The textbook Q3 split: the failing leg had a recorded pair at some age but nothing inside 90 s; live code called the basket FV_MISSING, the combined code names the coverage absence. |
| S2_ABSTAIN_QUANTITY_OUT_OF_RANGE | S2_ABSTAIN_NO_LIVE_TWO_SIDED | 4 | Same build-time pre-emption; these are also the 4 `resolved_quantity` diffs — live code resolved the quantity inside decide_s2 before abstaining, the combined screen abstains before quantity resolution, so the field stays null. The decision (abstain) is unchanged. |
| S2_ABSTAIN_BOOK_COUNT | S2_ABSTAIN_NO_LIVE_TWO_SIDED | 1 | `_leg_fail_reason` ranks `no_live_two_sided` ahead of the other failure kinds (WS2's design). |
| S2_ABSTAIN_SAME_GAME | S2_ABSTAIN_NO_LIVE_TWO_SIDED | 1 | Same ranking; the basket also carried a no-live-two-sided leg. |

Mechanism spot-proof (3 of the TIMING transitions, checked leg by leg
against the frozen tape with the production qualify rule): every sampled
basket contains at least one game leg with 0–1 books qualifying at the
90 s bound but ≥2 books at the unbounded existence check — precisely
the population the Q3 rule reclassifies.

Journal verification on the candidate side (worker's own journal,
`combined-state/attrib-worker/journal.sqlite3`): decision reasons 111
NO_LIVE_TWO_SIDED / 8 FV_MISSING / 7 TIMING / 2 SAME_GAME (sums to 128,
consistent with the transitions plus the 17 identical outcomes). All 8
FV_MISSING decisions carry exactly one `s2_fv_missing_legs` event (100%
attribution on this sample, 0 orphans; the mechanism's larger proof is
WS4's 77/77 on its own branch replay). `s2_tape_clocks` events: 128,
one per decided RFQ, with the three-clock payload (reader lag, tape head
age, silence, per-leg acted-on / tape-held ages). The worker's outcomes
file matches the compare run's candidate outcomes exactly.

### What did not occur in this sample, stated plainly

- **No `tape_carry_90s` pricings.** A carry pricing needs a ≥2-book pair
  with both sides ≤90 s old at replay head; this window's markets were
  hours past their last prints or not yet printing at head. The carry
  path is covered by WS2's unit tests (`test_lastknown_carry.py`,
  including the ≤90 s build case) and by WS2's 2 h live-stream replay,
  not by this parity sample.
- **No name-matching outcome flips.** No prop leg in this window changed
  resolution under the surname fold (the window is game-leg heavy and
  the fold's Dec 31 proof is the name-matching lane's own replay:
  76.6% → 87.5% served-family priceability, 783/783 audit-clean).
- **No STALE_INPUT decisions on either side in this sample**, so the
  split's STALE_INPUT → NO_LIVE_TWO_SIDED form the ruling described is
  exercised here through its sibling reasons instead; the underlying
  leg population (lastknown pairs older than 90 s) is the same.

No differences outside the classes above were observed.

## Push record

Branch pushed through the Git Data API route
(`~/workspace/beezy/github-push-backlog/work/push.py`): 7 commits
uploaded parent-first, every recreated SHA matched the local SHA, ref
created only on the full match. Independent read-back:
`GET /git/refs/heads/beezy-ops/ops-226-combined-tree` →
`f56c3a58d58994042e9d712dedb9b4aed4bae369`, identical to the local tip.
(Ancestor `9947524` was already present remotely; the upload set was
exactly the 7 combined-tree commits.)

## Production preflight checklists

The live arm: systemd unit `ops-226-runner.service`, working directory
`/home/hatch/workspace/mlb-betting-mak02-participation/beezy-ops/mak02-participation`
(the live worktree, currently at `9947524`), state dir
`/home/hatch/workspace/beezy/mak02-participation-s2`. Restarting the
runner process is owned by systemd (`Restart=on-failure`); the
health-check cron's `s2_service_guard.py` restores the unit itself if a
VM replacement wipes /etc, and otherwise leaves the process alone — a
code deploy therefore needs an explicit restart after checkout.

### (a) WS2-only deploy (combined tree, Python intake)

1. Pre-checks: `runner_status.json` shows the arm RUNNING, `killed` and
   `integrity_halted` false; the $5 canary file (`canary_5usd.active`)
   present; no `intake_mode` file in the state dir (its absence is what
   keeps Python intake selected — do not create one).
2. In the live worktree: `git checkout f56c3a5` (tip of
   `beezy-ops/ops-226-combined-tree`).
3. sha256-verify every file changed between `9947524` and `f56c3a5`
   against the combined worktree (the established deploy route's check).
4. In the package dir: `~/workspace/.rw-venv/bin/python manifest.py
   verify` → `MANIFEST OK`.
5. `systemctl restart ops-226-runner.service`. Expect the WS2 startup
   warm-up in the log (`s2_tape_reader_warmup`): the reader thread
   starts and `main()` waits, bounded at 120 s, for first catch-up; if
   the bound is exceeded it proceeds unwarmed and the health gates fail
   closed meanwhile.
6. Rollback: `git checkout 9947524` in the live worktree, manifest
   verify, restart. Journal and funnel stores are append-only and
   untouched by the checkout.

### (b) Full co-deploy (same tree + Rust intake)

1. Steps 1–4 of (a), identical — the code deploy is the same checkout.
2. Write the intake flip: `printf rust_uds > /home/hatch/workspace/beezy/mak02-participation-s2/intake_mode`.
3. Restart the arm's supervision: `systemctl restart ops-226-runner.service`
   and let `s2_service_guard.py` (health-check cron, or run it directly)
   select the Rust core unit from the `intake_mode` file — `rust_uds`
   selects the core (s2-intake + core runtime), anything else fails safe
   to Python. Confirm the core unit is the running one and
   `runner_status.json` is being written by the core (15 s cadence).
4. Rollback: delete the `intake_mode` file (guard fails safe to Python
   on the same checkout), restart; if the code itself must roll back,
   also `git checkout 9947524` and restart.

### What the guard restores automatically (both options)

- The systemd unit itself, reinstalled from the canonical copy in the
  state dir if a VM replacement wipes /etc (guard's `service_guard_restored`).
- The runner process after a crash (`Restart=on-failure`, 15 s).
- Resting-quote safety while the runner is down: the independent TTL
  watchdog deletes this arm's quotes past their 10 s TTL.
- Kill and integrity latches are journal state, not process state: they
  survive restarts unchanged, by design. A restart never clears a kill.

### First-hour watch list (both options)

- `runner_status.json`: heartbeat advancing, `decisions_total` rising,
  and the new `tape_reader` block — `reader_lag` p95 ≤ 5 s, silence
  seconds near 0, `caught_up` true.
- Journal events: funnel conservation checks at discrepancy 0, no orphan
  outcomes; `s2_tape_clocks` events flowing with per-leg ages.
- New reason codes: `S2_ABSTAIN_NO_LIVE_TWO_SIDED` should absorb most
  of the former STALE_INPUT / stale-leg FV_MISSING flow (that is the
  ruling working, not an error). `S2_TAPE_SILENT` or
  `S2_READER_LAG_STALE` abstains in any sustained count mean the reader
  is not keeping up — the arm is fail-closed by design; treat as a
  reader incident, not a pricing incident.
- Async journal health: decision latency should drop by roughly the
  ~270 ms of journal work that left the path; a return of multi-second
  evaluation stalls or funnel claim/outcome imbalance means the writer
  thread is falling back to synchronous writes — check for
  queue-full/dead-writer fallbacks in the log.
- Watchdog behavior: no internal liveness-watchdog exits (240 s bound)
  and `NRestarts` flat after the deploy restart.
- Canary discipline unchanged: $5 bound until a venue-confirmed send
  with exact-cent reserve match; the first send under the new tree gets
  the same read-back check as the Dec 31 send (venue count vs local
  bound, reserve true-up to the cent).
- Option (b) additionally: broker WebSocket attribution on the core
  path, intake drop accounting (shed/evicted rates against the Step 1
  bars), and core-written `runner_status.json` continuity.

## Readiness verdict

**Both deploy options are genuinely ready for Luc's call.** The
combined tree is built, suite-green, manifest-frozen, parity-accounted,
and pushed SHA-exact. Option (a) and option (b) differ by exactly one
state-dir file and a restart on the same checkout, so the gate can also
sequence them — (a) first, measure the reader on a live slate per
Astra's Q3 settling measurements, then flip (b) on the same tree —
without a second code deploy. What this lane did not do, by instruction:
no deploy, no restart, no intake flip. The live arm runs `9947524`
tonight exactly as it did before this lane started.

State and artifacts: combined worktree
`~/workspace/mlb-betting-ops226-combined`; parity artifacts
`~/workspace/beezy/combined-state/` (outcomes, diff, candidate journal;
the 2.1 GB frozen tape copy was deleted after evidence extraction, per
the tape policy).
