# RFQ Candidate 1 — defaults PR + pre-registered replay (2026-11-11)

## Headline grades (Argon's fixed thresholds, unchanged)

- **Threshold (i) — quotes on >= 80% of the measured SGP pool: FAIL.**
  New defaults quote 3,422 of 8,423 measure-priced SGP combos = **40.6%**. Every alternative reading also fails: fully-priced SGP pool 811/1,054 = **76.9%**; retention of the old QUOTE_CFG SGP quotes 3,412/4,680 = **72.9%**. Note the bar was not reachable under the measured configuration either: QUOTE_CFG (cap 16) itself quotes only 55.6% of the same SGP pool. The binding gates are ones Candidate 1 deliberately left alone — the longshot cap (241 of 1,054 fully-priced SGP combos; ~1,560 of the 1..3-unpriced SGP band) — plus the cap itself, which by design zeroes the 4+-unpriced tail (3,186 SGP combos).
- **Threshold (ii) — day-clustered lay-at-market >= +5.0c/contract on the <=3-unpriced-leg cohort: FAIL.**
  Primary cohort (quoted under the new defaults, 1..3 unpriced legs): **n=2,611, +4.19c/contract** pooled, day-weighted +0.81c, day-cluster 95% CI [-0.26c, +6.63c]. Including exact-priced quotes (0..3 unpriced, n=3,612): +4.86c. The unconditioned measure SGP 1..3 population grades +6.15c (n=4,183), but the quoted cohort is the pre-registered one. Cross-check: QUOTE_CFG's own 1..3 quoted cohort grades identically at +4.19c (n=2,605) — the cap did not degrade the cohort it kept.
- **Kill rule — NOT triggered.** The capped cohort grades +4.19c, above the 0.0c kill line, so the verdict "revert max_unpriced_legs to 0, keep allow_sgp=True" does **not** apply. Nothing was reverted; the PR stands as built.
- **Would-fill context (not a threshold):** all quoted under new defaults n=108 fills at **-15.06c/contract** (CI [-23.91c, +2.23c]); primary-cohort fills n=37 at **-28.71c** (CI [-48.31c, -4.42c]). Same adverse-selection signature as every prior pass (QUOTE_CFG SGP fills: n=79, -24.62c).

Net: Candidate 1's defaults do what they were built to do (the shipped defaults now match the tested configuration; the negative 4+ tail is cut), but on this corpus the pre-registered pass bars are not met — (i) was structurally out of reach without touching the longshot cap, and (ii) lands ~0.8c short with a CI spanning the bar. That is Luc's/Argon's call, not something this PR relitigates.

## PR

- **PR #220: https://github.com/lmaynor/mlb-betting/pull/220** — open, not draft, base main @ 4effadc9, head 02d87d84, **not merged**.
- Files: `ev/kalshi_rfq_pricer.py`, `ev/kalshi_rfq_replay.py`, `tests/test_kalshi_rfq.py`.
- What changed: `PricerConfig` defaults `allow_same_game_combos` False -> **True** (Argon's "allow_sgp") and `max_unpriced_legs` 0 -> **3** (not 16). Bounded pricing (dropping unpriced legs) now requires an **SGP anchor** — a priced same-game pair — via `bounded_requires_sgp_anchor=True`: a pure cross-game combo with any unpriced leg keeps the hard rejection (effective cap 0 for that segment, which grades -4.9c here on fully-priced measure, n=224), while a fully priced cross-game combo still quotes on its own legs. `MEASURE_CFG` opts out of the anchor rule so the grading instrument stays permissive for every population. The relation-keyed rho table from PR #214 is untouched, and **this replay ran on that relation-keyed table**.
- Interpretation note: Argon's sentence "Retain the hard rejection (or max_unpriced_legs = 0) on pure cross-game combos unless anchored by an SGP pair" was implemented as cap-0-for-unanchored (bounded) cross-game combos, not as a blanket rejection of fully-priced cross-game combos — the pricer's and maker's test fixtures establish fully-priced cross-game quoting as intended behavior, and a blanket rejection would have broken them wholesale. Flagged here and in the PR body for Luc's review.
- Tests: targeted RFQ suites (`test_kalshi_rfq`, `test_kalshi_rfq_replay`, `test_kalshi_game_banked`) **167 passed** (164 on main + 3 new Candidate 1 tests: defaults, cross-game bounded rejection, SGP-anchored quoting up to 3 / rejection at 4). Broader suite: **5 failed, 3,744 passed, 3 errors** — all 5 failures and 3 errors are the named pre-existing environment baseline (test_admin_auth malformed-bearer, test_novig_shadow_bank GCS roundtrip, 3x test_parlay_budget, 3x test_monitor_ops errors); the stated baseline was 6 failed / 3 errors, so this run is at or better than baseline with zero new failures.

## Replay method and corpus

- Corpus: the specified Oct 16 – Nov 1, 2026 settled corpus. The original 169,186-combo file no longer exists (it lived in /tmp and was wiped by a VM restart, per `~/workspace/beezy/argon-missing-evidence-2026-11-10.md`). The replay ran on the rebuilt pull in `~/workspace/argon-evidence/combos_full.jsonl` filtered to close_time 2026-10-16..2026-11-01: **207,868 traded settled combos** (the rebuilt pull is more complete than the original capped-window pull), of which **112,008** passed the may_price prefilter (prior audit rebuild: 111,994) and **42,419** produced replay records (prior audit rebuild: 42,537).
- Snapshot store rebuilt exactly as in the Nov 10 audit (NFL sweep cycles + raw NFL/NBA/NHL prop payloads + NBA/NHL game lines; cache in `~/workspace/argon-evidence/cache`; 732 snapshots, 19,300 tickers), on post-#212/#213/#214/#217 code. GCS was read through a curl-backed shim because the VM egress proxy truncates urllib responses (IncompleteRead); contents are the same GCS objects.
- Quote pass: `PricerConfig()` instantiated with zero overrides of any Candidate 1 knob. As in every prior replay, the harness substitutes the 2400s snapshot-age cap for the staleness gate (`replay_one` applies the same substitution to both of its configs) — pass A. A literal zero-override variant (1500s staleness) ran alongside as a sensitivity — pass B: SGP-pool quote share 24.5%, overall quote rate 5.2% vs pass A's 8.5%; would-fill -13.22c (n=79). Grades above are pass A.
- Day-clustered grades: pooled mean (the convention of every prior segment grade in the repo) with a day-cluster bootstrap 95% CI; equal-weight daily mean reported alongside.
- The run was interrupted once by a VM reboot at ~24,204 records and resumed by ticker-skip; candidate list and store were verified identical (112,008 candidates, skip set matched exactly, zero duplicate tickers in the final file). Records: `~/workspace/argon-evidence/candidate1_replay_recs.jsonl`; QUOTE_CFG SGP comparison: `~/workspace/argon-evidence/candidate1_quotecfg_sgp.jsonl`; scripts + logs: `~/workspace/argon-evidence/candidate1_run/`.

## Segment detail (lay-at-market, cents/contract, pooled)

| Population | n | Grade | 95% CI (day-cluster) |
|---|---:|---:|---:|
| Quoted, 1..3 unpriced (primary cohort) | 2,611 | +4.19 | [-0.26, +6.63] |
| Quoted, 0..3 unpriced | 3,612 | +4.86 | [+0.10, +7.99] |
| Quoted, exact (0 unpriced) | 1,001 | +6.61 | [-0.66, +11.81] |
| Measure SGP, 1..3 unpriced (unconditioned) | 4,183 | +6.15 | [+0.01, +10.29] |
| Measure SGP, 4..16 unpriced (tail the cap removes) | 2,856 | +2.37 | [-2.44, +4.46] |
| SGP pool overall (measure, priced) | 8,423 | +5.38 | [+0.57, +9.14] |
| Pure cross-game, fully priced (measure) | 224 | -4.90 | [-20.46, +2.90] |

## Known parity gap (flagged, not changed — out of this PR's scope)

`scripts/kalshi_rfq_daemon.py` still constructs its pricer with explicit overrides (env/args defaulting SGP off and max_unpriced_legs 0), so a recorder/daemon run without env settings would not yet use the new defaults. Argon's metric (a) asked for 0 overrides in replay and recorder callers; aligning the daemon is a follow-up Luc may want as its own change.
