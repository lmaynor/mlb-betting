# PR-3 — Kalshi resting seat: tape-delayed resting simulator (Argon Prong 2)

## Verdict: KILL

Graded under Argon's pre-registered Prong 2 mapping, exactly as specified for this run:

- **n = 25 fills** (from 17 tickers, 6 cluster days)
- **One-way fee treatment: -11.70c/contract** (day-weighted -13.07c), day-cluster bootstrap 95% CI **[-50.89, +10.11]**
- **Roundtrip fee treatment: -12.16c/contract** (day-weighted -13.58c), 95% CI **[-51.55, +9.68]**
- **Pickoff ratio: +18.3pp** (bar: <= +2.0pp)

KILL is triggered on both independent kill conditions: mean net P&L <= 0.0c under **both** fee treatments (one-way -11.70c and roundtrip -12.16c), **and** the 95% lower bound < -2.0c under both treatments (-50.89c one-way, -51.55c roundtrip). PASS was also unreachable: pickoff +18.3pp is 9x the +2.0pp bar, and n = 25 < 50.

**Caveat that must travel with the verdict:** n = 25 is below the n >= 50 sample Argon's thresholds were written for. That is a tape-coverage artifact, not a simulator choice (see Data gaps). The negative mean is not marginal: crossed fills were heavily informed (pickoff +18.3pp), the opposite of the retail follow-on flow the resting thesis predicted. Whether Luc/Argon treat this as the seat-killing grade or as an underpowered grade on a selected subset is the escalation call; the numbers above are the pre-registered mapping applied to every fill the offline store can grade.

## PR

- **PR #226: https://github.com/lmaynor/mlb-betting/pull/226** — OPEN, not draft, not merged, base `main`, verified by read-back.
- Branch: `feat/kalshi-resting-simulator`
- Commits: local `24a5f06` (worktree `~/workspace/mlb-betting-rest-sim`, off base `4effadc9`); remote head `453b2f425c9a` (the connector's push-files snapshot commit — same 3 files, verified `changed_files: 3`).
- Files:
  - `ev/kalshi_resting_replay.py` — simulator core: bid construction (fixed-point fee reserve), class offsets in one config block marked as mirroring PR-2's engine config (values copied from Argon's spec; PR-2's branch not imported), Tier-1/Tier-2/long-k admission, crossing detection, both fee treatments, day-cluster bootstrap, pickoff, verdict mapping.
  - `scripts/kalshi_resting_replay.py` — runner: Candidate 1 store plumbing (CompositeStore + MEASURE pass, 2400s harness snapshot-age substitution), incremental records with ticker-skip resume, tape join, summary output.
  - `tests/test_kalshi_resting_replay.py` — 21 tests.

## Tests vs baseline

- New resting tests: 21 passed. Targeted suites (resting + `test_kalshi_rfq` + `test_kalshi_rfq_replay`): **172 passed**.
- Broader suite: **5 failed, 3,762 passed, 3 errors** — every failure/error is the named pre-existing baseline (test_admin_auth malformed-bearer, test_novig_shadow_bank GCS roundtrip, 3x test_parlay_budget, 3x test_monitor_ops). Zero new failures (stated baseline was 6 failed / 3 errors; this run is at or better).

## Store and run

- Corpus: `~/workspace/argon-evidence/combos_full.jsonl`, Oct 16 - Nov 1, 2026 close_time window = **207,868 traded settled combos** (the store's real number; Argon's response cited both 207,868 and 208,272 — 207,868 used throughout).
- Snapshot store: Candidate 1's store (732 snapshots, 19,300 tickers, cache in `~/workspace/argon-evidence/cache`), priced via `ev/kalshi_rfq_replay` plumbing.
- Run: 112,008 may_price candidates; **42,419 priced records** (ticker set identical to Candidate 1's replay — parity cross-check passed); **269 admitted** (Tier 1: 181 SGP + 52 cross-game; long-k: 36; **Tier 2 saves-anchored: 0 admissions** in the priced corpus).
- Artifacts (kept out of the repo): `~/workspace/argon-evidence/resting_sim/resting_recs.jsonl`, `~/workspace/argon-evidence/resting_sim/resting_summary.json`, `~/workspace/argon-evidence/resting_sim/run.log`.

## Data gaps (documented, not silent)

1. **Tape coverage is the binding gap.** Per-ticker public trade tapes exist offline only in the Nov 10 audit's `audit_trade_tapes.json`: **196 tickers / 1,566 trades**, fetched in that audit (Kalshi public `/markets/trades` per ticker) only for combos that had filled at the RFQ bid in the audit replay. This task forbade live exchange calls, so no new tapes were fetched. Of the 269 admitted combos, only **18 had a tape**, producing the 25 graded fills. The graded subset is selected toward audit would-fill tickers, and PASS's n >= 50 gate was unreachable on offline coverage alone. A full-coverage re-grade would need a fresh per-ticker tape pull for all 269 admitted tickers (the Nov 10 audit's fetch pattern, `~/workspace/argon-evidence/fetch_tapes.py`, does exactly this).
2. Tier 2 produced zero admissions, so the saves-anchored 3.5c class is implemented and unit-tested but unexercised by this corpus run.
3. Fill unit: one contract per crossing public print (the tape print's `count_fp` is the print size, not a resting fill size); per-contract P&L is unaffected by this choice, only the fill count n is.
