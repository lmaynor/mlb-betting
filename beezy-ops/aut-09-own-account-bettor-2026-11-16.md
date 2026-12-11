# AUT-09 — own-account bettor v1 (built Nov 16, 2026)

**Outcome: the full execution path now exists and runs end to end on paper. It places no real bets. Turning it on is a separate later decision for Luc.**

PR #325 (open, unmerged): https://github.com/lmaynor/mlb-betting/pull/325 — branch `feat/aut-09-own-account-bettor`, remote commit 27626848 (snapshot push via the GitHub connector; local commit 2554289 in worktree `~/workspace/mlb-betting-aut09`). New package `ev/ownbettor/` (13 modules) + 5 test files, 42 tests, all passing. Purely additive diff; the AUT-01 shadow, its schedulers/evaluator, and PRD-04 are untouched.

## What it does

Pipeline per signal, every step written to an append-only JSONL audit log (one file per ET day, plus a persisted state file):

1. **Signal in.** Consumes AUT-01 shadow-ledger rows; only status `FILLED` rows (upstream gate-passed) are signals. No parallel pipeline was built — the format, the shrink, and the Kalshi venue/risk patterns are the existing ones.
2. **Stake sizing (Luc's Nov 16 amendment; supersedes flat $5).** Fractional Kelly: stake = bankroll × 0.15 × (p_hat − price)/(1 − price), capped at the standing $100 per-bet hard cap (fee-inclusive). Bankroll ships at $1,000 and the fraction at 0.15; both are one-line config/env changes (`OWNBETTOR_BANKROLL`, `OWNBETTOR_KELLY_FRACTION`). In dry-run the bankroll is virtual. **The computed stake is audited for every signal, including ones the rule gate then rejects, with the rejection reason attached.**
3. **Rule gate** (RUL-20261115): net EV ≥ 1.5%, net EV ≤ 10% cap, odds ceiling +300 (price ≥ 0.25), limit orders only — a signal without an upstream limit price ceiling is refused, and the venue interface has no market order at all.
4. **Risk gate.** Kill switch persisted in the audit dir, manual-reset-only via CLI (nothing auto-resumes). Daily caps shipped conservative: 20 placed orders, $200 filled spend. Daily loss stop $50 (5% of the shipped bankroll): settlements booked through the audit trip it the moment they breach it, and it is also re-checked before every order. Venue error breaker: 5 consecutive errors trip it; an auth failure trips it immediately.
5. **Resolution.** Signal→Kalshi ticker only via a verified recorded table (JSON). Unmapped = audited `REJ_UNMAPPED`, never a guessed order (the repo's strict mapping doctrine).
6. **Executable re-check.** At the venue's current ask: net EV recomputed after the Kalshi taker fee; contracts sized down from the planned stake until the all-in cost fits; then a limit order at the signal's ceiling price.
7. **Venue.** Kalshi first, behind an adapter seam (`venues/base.py`) so Novig and ProphetX own-account adapters slot in without touching the pipeline. Dry-run uses the existing `PaperVenue` (IOC limit against a fresh book: recorded books in tests, Kalshi's unsigned public data host for live dry-runs — read-only public endpoints only).

## How switch-on works (when Luc decides)

1. Luc clears his gates (below) and provisions Kalshi production keys through the secure flow (runtime env or GCP Secret Manager in project `beezy-vault-prod`, secrets `kalshi-api-key-id` / `kalshi-private-key-pem`; the code reads them only on the live path and never logs them).
2. Production is enabled in `mlb.execution.kalshi.client` (today it refuses production in code — that refusal is one of the four locks, and removing it is a deliberate, reviewed step).
3. `OWNBETTOR_LIVE_ARMED=1` + `OWNBETTOR_KALSHI_ENV=production`. The live adapter then submits resting post-only limit orders (GTC) through the existing `KalshiVenue`.
Until all of that happens, arming alone fails closed: the CLI exits 2 with the specific unmet lock (verified in smoke tests).

## What remains before real money

**Luc's decisions (not build blockers):** AUT-02 Illinois LLC; AUT-03 counsel sign-off; AUT-04 venue written confirmations. Plus the Dec 1 AUT-01 scoring as the signal's evidence gate.

**Build/provisioning steps at switch-on:** key provisioning (above); the production-client enablement; a verified Kalshi player-prop mapping table (the repo's Kalshi mapping covers MLB game markets today; props were parked as v2 there on thin depth — the bettor's resolver seam is where the verified table lands); a live P&L feed for the loss stop (v1 books settlements through `runner settle`; the Kalshi positions-based P&L pattern already exists in `mlb.execution.kalshi.risk.position_pnl` for the live runner to feed in).

**Operational facts for the follow-on venue adapters:**
- Novig: order placements return **451 unless the account's app geolocation is fresh within a few days** (venue-facts record, Nov 15). Any Novig adapter design must surface "open the app to refresh location" as a standing operational requirement, not discover it live.
- ProphetX: own-account API automation is explicitly allowed with self-serve keys (verified Nov 16, 2026, `prophetx-api-check-2026-11-16.md`) — the follow-on adapter there is unblocked on the venue side; the prohibition is only on third-party server custody of user keys, which the own-account design never does.

## Running it (dry-run)

```
OWNBETTOR_AUDIT_DIR=/path python -m ev.ownbettor.runner run \
    --signals <AUT-01 shadow ledger .jsonl> [--mapping table.json] [--books books.json]
python -m ev.ownbettor.runner settle --settlements settlements.jsonl   # {signal_id, pnl_usd, game_day?}
python -m ev.ownbettor.runner status | trip-kill --reason "..." | reset-kill
```

## Verification

- 42/42 new tests pass (`.rw-venv` pytest): config, Kelly math + cap, gate rejects with stakes, kill persistence across instances, caps, loss stop (at settle and at check), error breaker, auth trip, paper fills/partials/no-fills against recorded books, all four live-refusal locks, end-to-end runs with the complete audit event sequence.
- Scoped regression (AUT-01 shadow, Kalshi exec, Novig exec): 205 passed; 3 failures are a pre-existing venv gap (`cryptography` absent in `.rw-venv`) in Kalshi signing tests — the same file passes 54/54 in `.minutes-venv`, which has the module.
- CLI smoke (temp dir): run → paper FILLED ($13.455 all-in on the fixture signal), settle +$4.20 booked, status aggregates correct, trip-kill/reset-kill round-trip, audit shows the full event chain; `OWNBETTOR_LIVE_ARMED=1` refuses, exit 2.
