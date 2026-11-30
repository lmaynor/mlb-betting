# PR-2 — Kalshi resting engine daemon (build report)

## Result

- **PR:** #224 — https://github.com/lmaynor/mlb-betting/pull/224
- **Title:** feat(kalshi): resting engine — tiered post-only combo maker with fee-adjusted pricing and kill switches (demo-only)
- **State:** OPEN, not merged, not draft (verified by reading it back via the connector).
- **Branch:** `feat/kalshi-resting-engine` (base `main` @ 4effadc9)
- **Commits:** local `8eb226f` in worktree `~/workspace/mlb-betting-rest-engine`; remote head `5768310daf020e3993cacab491c783b138446cf3` (the connector's push-files creates its own commit from the same file contents).
- **Push:** `/opt/hatch/bin/github push-files` — approved on first attempt, no retry needed.
- No merges, no deploys, no GCP changes, no production credentials anywhere; tests use a fake venue only (no network, no live exchange calls).

## Files (3 added, 0 existing files modified, 1,697 insertions)

- `ev/kalshi_resting.py` — tiers + fairs/joints + fee/pricing + exposure + velocity gate + queue policy + engine (posting / revalidation / reconciliation kill switch) + `RestingVenue` protocol and `KalshiRequestVenue` adapter.
- `scripts/kalshi_resting_daemon.py` — runnable demo-only daemon mirroring `scripts/kalshi_rfq_daemon.py` conventions (arg parsing, env-file credential loading, reconcile loop, clean shutdown cancelling resting orders).
- `tests/test_kalshi_resting.py` — 55 offline tests.

## What was built (Argon Part A mapping)

- **Tier admission** (`evaluate_tier`, pure): Tier 1 SGP/cross-game 2–4 legs, `unpriced_legs == 0`, every leg ≥4 books and dispersion ≤ 0.08, cross-game joint `p_yes ≤ 0.35`; Tier 2 saves-anchored 2–3 legs (trained model beats ≥4-book median by ≥3.0pp, checked before Tier 1 so it prices at the saves edge). Hard exclusions: unpriced legs, k≥5 without the exact-priced + `p_yes ≤ 0.15` escape hatch, unmeasured same-player pairs, NFL hierarchical props, NBA assists, NHL skater models, single-leg.
- **Fairs:** joints delegate to `KalshiRFQPricer._joint` (PR #214 relation-keyed rho table) with the RFQ pair buffer zeroed, so `P_cons` carries exactly the 0.008/leg pad + 0.008 prot pad; blend machinery is inherited through `LegFairValue.p_true_yes`; no de-vig or fee code was duplicated (the resting MVE maker fee is new and resting-specific).
- **Pricing:** `P_no_bid = floor_to_cent((1 − P_cons) − Edge_class − Fee_reserve)`, reserve iterated to the final bid; edges 4.0c / 4.5c / 5.0c / 3.5c by class; `Fee_entry = 0.035·P·(1−P)`, reserve 2× unwind / 1× hold-to-settlement as an explicit per-order `unwind` field (engine default: unwind); ROI gate `(1 − P_true) − bid − reserve ≥ 0.035`.
- **Controls:** 30s reconciliation keyed on `client_order_id` with ~1s read-after-write grace and 5s cancel grace, tripping `kill_reason="kalshi_resting"` + cancel-all on orphan fills/positions/orders or uncancelled orders; full revalidation (tier + pricing floor + caps) on fresh fairs; velocity gate (≥3.0pp/≤5s leg move, ≥15c/≤2s Kalshi print) cancelling all orders for the `game_key` with a 120s cooldown.
- **Queue policy:** hold within ±1.0c and net edge ≥2.5c; AMEND for size/expiry; cancel-and-repost after cooldown on >1.5c adverse move or velocity trip; sub-2.5c net edge also cancels.
- **Sizing (Argon demo defaults, exact):** 2 contracts/order, $1.90 max liability/order, 20 open orders, $35 total collateral, 4 contracts/market, $10 per-game liability, $15 daily loss trip.
- **Toxicity:** post only on tickers created ≥10 min ago; discovery is an injected `ComboDiscovery` abstraction.
- **Demo-only by construction:** `assert_demo_only` + daemon `resolve_resting_run` refuse any env other than `demo` and any base URL other than `https://external-api.demo.kalshi.co`, before credentials are read; dedicated tests cover prod env and prod URL.

## Design decisions

1. **PR-1 seam:** PR-1 had no commits yet when this was built, so all PR-1-only capabilities go through the `RestingVenue` protocol, implemented by `KalshiRequestVenue` over `KalshiClient.request` on main. NO orders are a YES ask at `1 − P_no` with `post_only` + GTC; cancel uses the `market_ticker` param proven in the Nov 11 demo test (main's `KalshiClient.cancel_order` still sends the stale `ticker` param). Noted in the PR body.
2. **`SAME_PLAYER_ALLOWED_PAIRS` ships EMPTY** (resting-local constant, keyed `(sport, stat_lo, stat_hi)` mirroring `sgp_corr_key` canonicalisation). Per the task instruction, the NFL pair from Argon Part B was NOT added; promotion is a config change after Nov 13.
3. **k≥5 escape hatch** reads Argon's "every leg exact-priced with p_yes ≤ 0.15" as: every leg exact-priced AND the joint `p_cons_yes ≤ 0.15`.
4. **ROI gate** implements Argon's formula literally: `(1 − P_true_yes) − P_no_bid − Fee_reserve ≥ 0.035` (absolute per-contract), not a ratio over collateral; the ratio is still computed and stored on the quote for reporting.
5. **Fee reserve self-reference** in the pricing formula is resolved by iterating the reserve to the final floored bid (3 iterations, sub-cent stable).
6. **Cancel grace (5s)** follows Argon's mechanical kill rule ("orphan persisting >5s after a cancel call"), distinct from the 1s read-after-write grace.
7. **Revalidation pricing floor:** a resting order is cancelled when the fresh fair would price a new bid below the resting price (we would no longer post at that price), in addition to tier/cap failures.
8. **Daemon discovery** is a REST poll of open MVE markets priced off the fair book (the engine consumes the same `ComboCandidate` a stream implementation would emit); unresolvable legs are carried as unpriced and rejected by admission rather than silently dropped.

## Test evidence vs baseline

- New suite: **55 passed** (`tests/test_kalshi_resting.py`, ~1s, no network).
- Kalshi suites combined: **219 passed** (resting + rfq + sgp_rho + client).
- Broader suite: baseline on main is 6 failed / 3 errors (test_admin_auth malformed-bearer, test_novig_shadow_bank GCS roundtrip, 3× test_parlay_budget, 3× test_monitor_ops). A full-suite run on this branch progressed through 58% showing exactly 1 failure + the 3-error cluster (both baseline) and no new failures — the new suite sits inside the covered portion and passed — and was then stopped because two parallel workstreams' full-suite runs were contending for the same 1.5-CPU VM. The diff adds 3 files and modifies none, so no existing test's behavior can change. Caveat stated plainly: the full suite was not run to 100% on this branch.

## Blockers / open items

- None for this PR. Follow-ups owned elsewhere: PR-1 merge (then swap the adapter), the Nov 13 same-player judgment (then a config-only promotion PR), and the 72h demo soak / tape-delayed simulator from Argon's pre-registered tests (separate workstreams, not part of PR-2).
