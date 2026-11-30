# Kalshi resting seat — build report (Nov 11, 2026)

Built per Argon's Nov 11, 2026 design (verbatim source: `profitability/argon-resting-seat-consult-VERBATIM-2026-11-11.md`), authorized by Luc the same day. Three PRs, all OPEN, none merged, nothing deployed, no GCP changes, no production credentials anywhere. All three branch off main @ `4effadc9` independently (PRs #218–#223 were open/unmerged and were not depended on).

## Headline: Prong 2 grades KILL on its point estimates — with an underpowered-sample caveat

The tape-delayed simulator (PR-3) applied Argon's pre-registered verdict mapping exactly:

- **n = 25 fills** (17 tickers, 6 cluster days)
- One-way fee treatment: **−11.70c/contract** (day-weighted −13.07c), day-cluster bootstrap 95% CI **[−50.89, +10.11]**
- Roundtrip fee treatment: **−12.16c/contract** (day-weighted −13.58c), 95% CI **[−51.55, +9.68]**
- Pickoff ratio: **+18.3pp** (pass bar ≤ +2.0pp)

Both of Argon's kill conditions trigger on the point estimates: mean ≤ 0.0c under **both** fee treatments, and the 95% lower bound < −2.0c under **both**. PASS was never close (pass needs ≥ +3.50c one-way / ≥ +2.50c roundtrip, lower bound ≥ +0.50c, pickoff ≤ +2.0pp).

**The caveat that must travel with this verdict:** Argon's kill rule is written for n ≥ 50 fills; the grade has n = 25 because offline tape coverage caps the gradable set (data gap below). The crossed fills that do exist were heavily informed — pickoff +18.3pp is 9× the bar, the opposite of the retail follow-on flow the seat thesis predicted. Whether this is the seat-killing grade or an underpowered grade on a selected subset is the escalation call for Luc/Argon. A full-coverage re-grade is cheap and available before the Nov 15 judgment date: pull tapes for all 269 admitted tickers using the Nov 10 audit's fetch pattern (`~/workspace/argon-evidence/fetch_tapes.py`, public tape reads only) and re-run PR-3's simulator unchanged.

## The three PRs

### PR-1 — Prerequisites — [#225](https://github.com/lmaynor/mlb-betting/pull/225)

`fix(kalshi): resting-order prerequisites — market_ticker cancel, GTC/post-only venue path, queue reads, amend`. Branch `fix/kalshi-resting-prereqs`, local commit `9def48f` (worktree `~/workspace/mlb-betting-rest-prereqs`). State OPEN, read-back verified (base main @ 4effadc9, file list matches local). 3 files:

- `mlb/execution/kalshi/client.py` — cancel query param `ticker` → `market_ticker` (the one-line fix the demo test root-caused; signature kept, V2 shard-routing rule documented); `create_order` gains optional `post_only` (sent only when True — taker payload byte-identical); `get_order_queue_position` and `get_queue_positions` with `queue_position_fp` parsed to float; amend surface; ~1s read-after-write lag documented on `create_order` and the queue/amend section.
- `mlb/execution/kalshi/venue.py` — new `KalshiVenue.submit_resting(intent)`: GTC + `post_only=True`, deterministic `client_order_id` from intent id, new `Ack` status `RESTING`. IOC `submit` untouched.
- `tests/test_kalshi_resting_client.py` — 17 new tests, mocked transport only, no live calls.

Amend design: one low-level `amend_order` (POST `/portfolio/events/orders/{order_id}/amend`; required ticker/side/price/count fields verified against Kalshi's Amend Order V2 doc; fixed-point strings matching `create_order`) plus validated wrappers encoding the queue asymmetry in the API surface — queue-preserving `amend_size_down` (rejects non-decreases, has no price parameter) and `amend_expiry` (resends price/count unchanged); queue-forfeiting `amend_price` (rejects unchanged price) and `amend_size_up` (rejects non-increases).

Tests: targeted Kalshi suites **264 passed**. Broader full suite: **3,758 passed, 5 failed, 3 errors** — every failure inside the named baseline set (below), zero new.

### PR-2 — Resting engine — [#224](https://github.com/lmaynor/mlb-betting/pull/224)

`feat(kalshi): resting engine — tiered post-only combo maker with fee-adjusted pricing and kill switches (demo-only)`. Branch `feat/kalshi-resting-engine`, local commit `8eb226f` (worktree `~/workspace/mlb-betting-rest-engine`). State OPEN, read-back verified (base main @ 4effadc9). 3 files added, 0 modified, 1,697 insertions: `ev/kalshi_resting.py`, `scripts/kalshi_resting_daemon.py`, `tests/test_kalshi_resting.py`.

- **Tiers:** Tier 1 SGP/cross-game combos, 2–4 legs, `unpriced_legs == 0`, every leg ≥ 4 books with dispersion ≤ 0.08, cross-game additionally requires joint p_yes ≤ 0.35. Tier 2 (checked first, so it prices at its own offset): 2–3 leg fully-priced combos containing an NHL saves leg where the trained model beats the ≥4-book median by ≥ 3.0pp. Hard exclusions all implemented: any unpriced leg; k ≥ 5 (escape hatch only when every leg is exact-priced and joint p_yes ≤ 0.15); unmeasured same-player pairs; NFL hierarchical props, NBA assists, NHL skater models as fair inputs; single-leg resting.
- **Pricing/fees:** `P_no_bid = floor_to_cent((1 − P_cons_yes) − Edge_class − Fee_reserve)`, Edge_class 4.0c SGP different-player / 4.5c approved same-player / 5.0c cross-game / 3.5c saves-anchored. `Fee_entry(P) = 0.035 · P · (1 − P)` (0.50 → 0.875c, 0.85 → ~0.45c); reserve 2× for unwindable positions, 1× for hold-to-settlement, as an explicit per-order `unwind` field (default unwind; both branches tested). Net collateral ROI gate `(1 − P_true_yes) − P_no_bid − Fee_reserve ≥ 0.035` implemented literally. SGP joints reuse PR #214's relation-keyed rho machinery via the RFQ pricer's joint code with the RFQ pair buffer zeroed, so P_cons carries exactly Argon's 0.008/leg uncertainty pad + 0.008 prot pad. No de-vig or fee code duplicated.
- **Same-player:** `SAME_PLAYER_ALLOWED_PAIRS` ships **empty** (resting-local constant). The NFL rec_yds × receptions pair was NOT added — promotion lands via the Nov 13 judgment as its own small change, per the build brief.
- **Risk controls (all three load-bearing):** (1) 30s reconciliation polling balance/positions/orders keyed on `client_order_id` (1s read-after-write grace; 5s cancel grace per Argon's mechanical kill rule) — any orphan fill/position/order or uncancelled order trips `kill_reason="kalshi_resting"`, halts posting and cancels everything. (2) Full revalidation (tier admission + pricing floor + exposure caps) on every fresh fair update. (3) Velocity gate: any leg's consensus moving ≥ 3.0pp within ≤ 5s, or a Kalshi single-leg print jumping ≥ 15c within ≤ 2s, cancels all resting orders containing that game_key and imposes a 120s cooldown.
- **Queue policy:** hold in place while fair stays within ±1.0c of the order's implied fair and net edge ≥ 2.5c; AMEND for size/expiry; cancel + repost only after cooldown on a > 1.5c adverse fair move or a velocity trip.
- **Sizing defaults (exactly Argon's demo limits):** 2 contracts/order (max liability $1.90), 20 concurrent open orders, $35 max total open collateral, 4 contracts per market, $10 per-game aggregate liability across combos sharing a leg, $15 daily realized + mark-to-market loss trip.
- **Toxicity window:** only tickers created ≥ 10 minutes ago are posted on; discovery is an injected protocol so tests drive it with fixtures.
- **Demo-only by construction:** `resolve_resting_run()` / `assert_demo_only` refuse any non-demo env and any non-demo base URL at startup, before credentials are read; defence-in-depth re-check on the built client. Dedicated prod-env and prod-URL refusal tests.
- **PR-1 seam:** PR-1 had no commits when PR-2 built, so resting-only venue capabilities sit behind a `RestingVenue` protocol implemented over `KalshiClient.request` on main (NO posted as the YES ask at 1 − P_no with post_only + GTC; cancels already use the proven `market_ticker` param). The PR-1 dependency is noted in the PR body; when #225 merges, the adapter can be swapped for the venue's native resting path.

Tests: new suite **55/55 passed** (no network); Kalshi suites combined **219 passed**. Broader-suite caveat, stated plainly: the full-suite run on this branch was stopped at 58% because three lanes' suite runs were contending for the same 1.5-CPU VM; up to that point only baseline failures appeared, and the PR modifies no existing file, so no existing test's behavior can change. PR-1's completed full-suite run at the same base (5 failed / 3 errors, zero new) is the clean baseline comparison for this block.

### PR-3 — Tape-delayed resting simulator — [#226](https://github.com/lmaynor/mlb-betting/pull/226)

`feat(kalshi): tape-delayed resting simulator (Argon Prong 2 instrument)`. Branch `feat/kalshi-resting-simulator`, local commit `24a5f06` (worktree `~/workspace/mlb-betting-rest-sim`). State OPEN, read-back verified (base main, 3 changed files). Files: `ev/kalshi_resting_replay.py` (core; its config block is explicitly marked as mirroring PR-2's engine config — spec values copied per Argon, PR-2's branch not imported), `scripts/kalshi_resting_replay.py` (runner), `tests/test_kalshi_resting_replay.py` (21 tests: bid construction at known fairs, exact-price cross counts as a fill, both fee deductions, the 10-minute skip including a print at exactly +600s, pickoff computation, admission gates, verdict mapping at the boundaries).

**Run:** the store's actual count governs — **207,868 traded settled combos** with close_time in the Oct 16–Nov 1, 2026 window (from `~/workspace/argon-evidence/combos_full.jsonl`, 210,601 lines all-dates). Argon's response cited both 207,868 and 208,272; 207,868 is the real number. Pipeline: 112,008 may_price candidates → 42,419 priced records (ticker set identical to the Candidate 1 replay — parity check passed). **269 admitted** under Tier rules (Tier 1: 181 SGP + 52 cross-game; long-k escape hatch: 36; Tier 2 saves-anchored: **0** — the corpus contains no admissible saves-anchored combos). Run artifacts (records, summary, log) live in `~/workspace/argon-evidence/resting_sim/`, kept out of the repo.

**Graded result** (the headline above): n = 25 fills; −11.70c one-way / −12.16c roundtrip, both CIs spanning deeply negative lower bounds; pickoff +18.3pp. **Verdict per Argon's mapping: KILL** (both kill conditions met on the point estimates), **with the n = 25 < 50 pre-registration caveat** stated in the headline.

**Data gap (documented in the PR body and in PR-3's part file):** subsequent per-ticker trades exist offline only in the Nov 10 audit's `audit_trade_tapes.json` — 196 tickers / 1,566 trades, fetched at the time only for audit would-fill tickers. No live exchange calls were made in this build. Only 18 of the 269 admitted combos had a tape, producing the 25 fills; the PASS gate's n ≥ 50 was unreachable on offline coverage alone. The re-grade path is `~/workspace/argon-evidence/fetch_tapes.py` against the 269 admitted tickers, then the same simulator unchanged.

Tests: targeted suites **172 passed**; broader suite **5 failed / 3,762 passed / 3 errors** — exactly the named baseline, zero new failures.

## Test evidence vs the environment baseline

Stated baseline on current main: **6 failed / 3 errors**, all pre-existing environment items — `test_admin_auth` malformed-bearer, `test_novig_shadow_bank` GCS roundtrip, 3× `test_parlay_budget`, 3× `test_monitor_ops` errors.

| PR | Targeted | Broader suite | New failures |
|---|---|---|---|
| #225 (PR-1) | 264 passed (17 new) | 3,758 passed / 5 failed / 3 errors | 0 |
| #224 (PR-2) | 55/55 new; 219 Kalshi combined | stopped at 58% (VM contention); baseline-only failures seen; diff touches no existing file | 0 observed |
| #226 (PR-3) | 172 passed (21 new) | 3,762 passed / 5 failed / 3 errors | 0 |

(The baseline is quoted as 6 failed; both completed full runs reproduced 5 of the 6, a subset — consistent with one flaky/environment-sensitive baseline item. No run showed a failure outside the named set.)

Per-lane detail: `resting-build-parts/pr1-prereqs.md`, `resting-build-parts/pr2-engine.md`, `resting-build-parts/pr3-simulator.md`.

## Remaining steps: starting the 72h demo soak (Prong 1) on Nov 12

**Can it start without merging? Yes, precisely:** merging governs what is on main, not what can execute. The daemon runs from the PR-2 worktree checkout exactly as the Nov 11 demo test ran from a worktree. No merge of #224/#225 is required to start the soak; merges matter only for permanence. (PR-2's venue adapter works against main's `KalshiClient.request` today; if #225 merges first, the native `submit_resting` path is available, but it is not a prerequisite.)

Exact steps:

1. **Sequencing decision first (Luc's call, forced by the Prong 2 grade):** the soak is a *mechanical* test — on the demo exchange it can only measure order-lifecycle mechanics (all 2,997 demo MVE markets are synthetic `KXMVECROSSCATEGORY`, no sports inventory). If the KILL verdict is accepted as final, the soak's purpose mostly evaporates with the seat. If the verdict is treated as underpowered, run the full-coverage tape re-grade (269 tickers, step in PR-3's gap note) before or alongside the soak, so the Nov 15 judgment has an n ≥ 50 grade. The soak itself is cheap and does not decide anything economic either way.
2. **Fetch the demo credentials** (values never printed or committed): from Secret Manager in project `concrete-crow-445205-m4`, secrets `kalshi-demo-api-key-id` and `kalshi-demo-private-key`, into a 0600 scratch directory + env file, exactly as the Nov 11 demo test did.
3. **Shard check:** demo MVE markets trade only against cash on their own shard (all on shard 1). After the demo test's $5.00 transfer, shard balances were {0: $29.8381, 1: $5.0000, 2: $0.00, 3: $62.9469}. Argon's sizing caps permit up to $35 open collateral, which shard 1 cannot currently fund — make a further intra-exchange demo transfer to shard 1 before starting (demo money only; the client has `transfer_between_shards`).
4. **Run the daemon from the worktree:**
   `~/tdvenv-soccer/bin/python scripts/kalshi_resting_daemon.py --env-file <scratch env file> --max-runtime-sec 259200` from `~/workspace/mlb-betting-rest-engine`, with `KALSHI_RESTING_ENV=demo` (the daemon refuses anything else, and any non-demo `--base-url`, before reading credentials). Defaults already match Argon: poll 5s, reconcile 30s, Argon's sizing limits.
5. **Lifecycle volume:** Prong 1 requires ≥ 200 resting lifecycles over 72h (post → queue_position poll → amend size down verifying queue position preserved → amend price verifying queue reset → cancel via `market_ticker`, including cancels under simulated leg-velocity spikes). The daemon's discovery input is injected; the soak driver points it at demo `KXMVECROSSCATEGORY` tickers — the engine's sports tier admission will admit nothing on demo (no sports fairs exist there), so the soak exercises the venue path (PR-1 / PR-2 adapter), reconciliation, and amend/cancel mechanics, which is exactly what Prong 1 is specified to measure.
6. **Durability:** a bare background exec session does not survive a VM reboot (standing lesson from the iMessage supervisor incident). A 72h soak needs the health-check pattern: a cron that checks the daemon process and restarts it if absent, with the daemon's own 30s reconciliation making a restart safe (it re-adopts exchange state keyed on `client_order_id`).
7. **Pass measurement (Argon's Prong 1 bars):** 100% cancel success (0 404s, 0 orphan resting orders after 2s), median cancel roundtrip latency < 250ms (p99 < 600ms), 100% reconciliation match across all 30s ticks over the 72h, 0 post-only cross penalties. Mechanical kill rule stays armed throughout: any uncancelled orphan > 5s or any reconciliation mismatch halts the daemon immediately.
8. **Judgment date:** Nov 15, 2026 (Argon). Inputs by then: Prong 1 soak result + Prong 2 grade (or its full-coverage re-grade).

## What remains Luc's / Argon's

- Accept the Prong 2 KILL as final, or commission the full-coverage re-grade first (269-ticker tape pull; public reads only; no authorization needed beyond the call itself).
- Go/no-go on starting the Nov 12 soak given that decision.
- Merges of #224 / #225 / #226 (all verified open against main; #225 is the natural first merge — PR-2's adapter note references it).
- Nov 13: same-player promotion judgment (separate track; PR-2 deliberately ships the allowlist empty).
- The production key / profitability gate: untouched by this build, still Luc's separate decision — and now carrying a KILL grade against ever needing it for this seat.
