# NFL fundamental engine — Stage 1 retest (the predict-the-close test that was never run)

Date: 2026-11-29. Lane: NFL engine Stage 1 retest, per Luc's order and Neon RUL-20261129 (incl. the follow-up ruling: both stacks head-to-head, leak purge, hard verification gate). Branch `feat/nfl-engine-stage1-retest` in `~/workspace/mlb-betting-combined` (base a02a536). No serving changes, no gate changes, no merges.

## Bottom line

**Stage 1 FAILS for every family and every stack on the frozen bars.** The test was run clean: leak-purged features, market columns stripped and machine-verified, clean era 2022–2024 only, both stacks priced as of the open and graded against the de-vigged close at the same line.

- The flagship, receiving yards, carries essentially no close-predictive signal in either stack (blend skill +0.2% to +0.5%, confidence intervals include zero, fitted blend weight ~0.00–0.01).
- Rushing yards is the same, and the ML stack is at or below a coin flip there (hit rate 0.489).
- Two families show real signal but still fail the letter of the bars: **passing TDs** (ML stack: skill +6.1%, every skill component clears, fails only the blend-weight bar, 0.07 vs 0.10 required) and **receptions** (ML stack only: skill +3.4%, fails only the blend-weight bar, 0.05 vs 0.10). Both pass the directional bar (Bar 1B) outright.
- Head-to-head: the ML (XGBoost) stack carries passing TDs clearly; receiving yards and rushing yards are a tie at ~zero between the stacks. No stack rescues the yardage families.

Per RUL-20261129 this is a doctrine-grade result and it is reported as-is. Nothing was tuned, re-barred, or re-run selectively; every sensitivity cut agrees with the primary verdicts.

## 1. Coverage audit (first, per the brief)

Source bank: the Build 1 BettingPros open/close library (the local `props_open_close.parquet` sibling named in the brief does not exist; the GCS sibling bank is 2026-only and unusable for the clean era). Panels rebuilt with the Build 1 machinery unchanged: one row per (event, player, stat); open = the single `is_open` book's two-sided quote; close at the open line = median Shin de-vig across deduplicated reference books quoting that exact line pre-kick.

Crosswalk: 901 BettingPros players → 892 resolved to GSIS, 3 unresolved, 6 ambiguous (excluded). Games matched 1,589 / 1,589.

Clean era 2022–2024, rows with a close at the open line (≥1 book / ≥2 books), 66 distinct game-weeks per full series:

| stat | close-covered rows | ≥2 books | ≥3 books | note |
|---|---|---|---|---|
| rec_yds | 9,046 | 6,206 | 3,372 | flagship |
| receptions | 8,833 | 8,459 | 7,968 | ML-only family (not on the hierarchical allowlist) |
| rush_yds | 4,079 | 2,780 | 1,567 | |
| pass_tds | 1,640 | 1,626 | 1,601 | |
| rush_attempts | 2,829 | 2,547 | 2,239 | ML-only |
| interceptions | 1,631 | 1,624 | 1,556 | audit only — neither stack has a spec |
| pass_completions | 1,457 | 1,314 | 1,151 | ML-only |
| pass_yds | 1,298 | 614 | 159 | thin ≥2-book depth |
| pass_attempts | 1,145 | 919 | 665 | series starts mid-2022 (57 weeks) |
| rush_rec_yds | 0 | 0 | 0 | series exists only 2025–2026; no clean-era rows, no engine stat — audit only |

**All three allowlist families (rec_yds, rush_yds, pass_tds) clear Neon's Stage 1 minimums (≥400 markets, ≥12 weeks) by wide margins.** Nothing was short; the retest proceeded on all supported families.

Timestamp quality: open stamps 100% parseable; median open lead ~54–72h before kickoff (series-dependent). Close last-quote stamps: median ~3–6 min before kickoff; ~91–95% of allowlist-family closes land within 60 min of kickoff. The raw "share after kick" figure (~0.29–0.34) is the known BettingPros freeze-stamp artifact; the panel itself only admits quotes at or before kickoff + 10 min grace, and post-grace/postgame rows were dropped by the panel builder (counts in `coverage_audit.json`).

## 2. Verification gate (Neon follow-up ruling — run before any grading)

Automated schema assertions on both stacks' feature matrices, machine-checked in `scripts/nfl_stage1_verify.py`; report at `stage1-retest-data/verification_report.json`. **Gate PASSED.**

- ML stack: 234 raw features → 228 kept after purge. Purged: `team_spread`, `total_line`, `implied_team_total`, `implied_opp_total` (closing market), `temp_f`, `wind_mph` (realised weather). A regex scan for any other market/price/line-named column found nothing further. The opt-in pace block is ON (44 `pc_` columns). Retained venue fields are static only (roof as venue type, surface, elevation). Era assertion: feature frame spans 2020–2024 only (2020–2021 serve as training history); no 2025–2026 rows anywhere.
- Hierarchical stack: verified, not assumed. The shipped config DOES consume closing spread/total (implied total, team spread) through its environment multipliers, so for this retest the replay environment was stripped: implied totals and spread set to missing (intercept-only calibration), realised temp/wind set to missing, roof reduced to venue type ("dome"/"outdoors" only; retractable-roof game-day state dropped). Assertions confirm zero finite market/weather values in the stripped frame. The pricing path itself never enables weather (`use_weather=False` default, never overridden in replay) — confirmed in code.
- Injury columns: the only injury-derived column in the shipped ML feature set is `inj_report_available`, a coverage indicator (the teammate-missing share features are experimental and excluded by default). It is timestamped-era data (2022–2024 reports carry modification stamps). A no-injury-columns sensitivity was run for every ML family; it changes nothing (see §4).

## 3. Method (exactly RUL-20261129 Q2)

- P^0 = de-vigged open (Shin, two-sided). P_close = de-vigged close at the open line (median across deduplicated books). Primary population: closes backed by ≥2 books.
- P^1 = engine P(over the open line), two-way normalized, produced as of the open. Hierarchical: `engine_eval.replay_hierarchical` over 2022–2024 with the stripped environment; player history strictly before each game week. ML: `props.train_stat` walk-forward per test season (train = all prior seasons from the 2020–2024 feature frame, pace block on, purged features), the benchmark's own protocol.
- P^2 = logit blend of P^0 and P^1 with a single weight w per family, fit by KL minimization on strictly prior weeks only and frozen per test week (weeks with <100 prior rows are unscored and counted: ~100–150 rows per family, all in early 2022).
- Bars (frozen): n ≥ 400 and weeks ≥ 12, else INSUFFICIENT; SS_KL ≥ +3.0% AND BSS ≥ +3.0% with both 95% game-clustered bootstrap CI lower bounds > 0; median weekly w ≥ 0.10; beta (through-origin slope of close-minus-open on engine-minus-open, game-clustered) > 0 at p < 0.05; hit rate ≥ 54% on |P^1 − P^0| ≥ 3.0c with a non-zero close move. Verdict requires both bars.

## 4. Scores

Primary populations (each stack on its own priced rows, close ≥2 books):

| family | stack | n | weeks | SS_KL [95% CI] | BSS [95% CI] | w med (mean) | beta (p) | hit rate | verdict |
|---|---|---|---|---|---|---|---|---|---|
| rec_yds | hierarchical | 5,323 | 52 | +0.005 [−0.001, +0.011] | +0.005 [−0.001, +0.011] | 0.01 (0.006) | +0.005 (<0.001) | 0.536 (n 2,469) | **FAIL** |
| rec_yds | ML | 4,177 | 52 | +0.002 [−0.001, +0.005] | +0.002 [−0.001, +0.005] | 0.00 (0.004) | +0.005 (<0.001) | 0.535 (n 1,723) | **FAIL** |
| rush_yds | hierarchical | 2,390 | 51 | +0.001 [−0.003, +0.005] | −0.000 [−0.004, +0.003] | 0.00 (0.002) | +0.004 (0.010) | 0.532 (n 1,318) | **FAIL** |
| rush_yds | ML | 1,506 | 50 | −0.002 [−0.006, +0.001] | −0.002 [−0.006, +0.001] | 0.00 (0.002) | +0.000 (0.834) | 0.489 (n 696) | **FAIL** |
| pass_tds | hierarchical | 1,301 | 50 | +0.023 [+0.010, +0.035] | +0.022 [+0.010, +0.034] | 0.02 (0.022) | +0.041 (<0.001) | 0.603 (n 991) | **FAIL** |
| pass_tds | ML | 1,279 | 50 | +0.061 [+0.037, +0.082] | +0.060 [+0.036, +0.081] | 0.07 (0.065) | +0.082 (<0.001) | 0.626 (n 943) | **FAIL** |
| receptions | ML | 6,258 | 53 | +0.034 [+0.026, +0.041] | +0.033 [+0.025, +0.041] | 0.05 (0.043) | +0.076 (<0.001) | 0.577 (n 4,699) | **FAIL** |

Head-to-head on identical rows (both stacks priced, ≥2 books) — the primary stack comparison:

| family | stack | n | SS_KL [95% CI] | w med | beta (p) | hit rate |
|---|---|---|---|---|---|---|
| rec_yds | hierarchical | 4,000 | +0.002 [−0.002, +0.006] | 0.00 | +0.004 (0.001) | 0.527 |
| rec_yds | ML | 4,000 | +0.002 [−0.001, +0.005] | 0.00 | +0.005 (<0.001) | 0.536 |
| rush_yds | hierarchical | 1,448 | −0.002 [−0.008, +0.003] | 0.00 | +0.001 (0.636) | 0.495 |
| rush_yds | ML | 1,448 | −0.003 [−0.009, +0.003] | 0.00 | +0.000 (0.808) | 0.485 |
| pass_tds | hierarchical | 1,224 | +0.029 [+0.013, +0.046] | 0.04 | +0.047 (<0.001) | 0.603 |
| pass_tds | ML | 1,224 | +0.055 [+0.034, +0.077] | 0.07 | +0.079 (<0.001) | 0.620 |

Bar-by-bar on the two signal families (stated exactly, no re-barring):

- **pass_tds, ML:** Bar 1B passes (beta +0.082, p<0.001; hit 0.626 ≥ 0.54). Bar 1A: SS_KL +6.1% ≥ 3.0% ✓, CI lower +3.7% > 0 ✓, BSS +6.0% ✓, CI lower +3.6% > 0 ✓ — fails solely on median w = 0.07 < 0.10 (mean w 0.065; the shortfall is not a median artifact).
- **pass_tds, hierarchical:** Bar 1B passes. Bar 1A fails on magnitude (SS_KL +2.3% < 3.0%) and on w (0.02).
- **receptions, ML:** Bar 1B passes. Bar 1A: SS_KL +3.4% ✓, CI lower +2.6% ✓, BSS +3.3% ✓ — fails solely on median w = 0.05 < 0.10.
- **rec_yds, both stacks:** Bar 1A fails on every component (skill ≈ 0, CIs include 0, w ≈ 0). Bar 1B also fails: beta is significant but tiny (+0.005) and hit rates 0.535–0.536 fall under 0.54.
- **rush_yds, both stacks:** fails everything; ML beta is zero (p = 0.83) with a sub-0.50 hit rate.

ML-only secondary families (own rows, ≥2 books), all FAIL: pass_yds SS_KL +0.002 (n 450); pass_attempts −0.007 (n 714); pass_completions −0.011 (n 1,032); rush_attempts +0.003 (n 1,740).

Sensitivities (full table in `stage1-retest-data/stage1_tables.md`, 38 populations): ≥1-book and ≥3-book close populations and same-line-only rows never change a verdict. The no-injury-columns ML variant is within noise of the main ML run everywhere (pass_tds +0.063 vs +0.061) — the injury indicator column carries none of the signal.

Standalone-engine diagnostic (Neon's variance note): as a standalone forecast of the close, P^1 trails the open everywhere (cross-entropy gap +0.016 to +0.080 nats; only ML pass_tds at +0.0157 sits inside the 0.0200 tolerance). The engines carry a small directional tilt relative to the open; neither is a calibrated close forecaster on its own. That is exactly what the fitted blend weights (~0.00–0.07) say.

## 5. Which stack carried, per family

- **pass_tds: ML carries** (+0.055 vs +0.029 head-to-head; +0.061 vs +0.023 on own rows). Both fail Stage 1.
- **rec_yds: neither.** Head-to-head identical at +0.002; the hierarchical stack's nominally higher own-rows number (+0.005) is a population difference, not an edge.
- **rush_yds: neither.** Both ≈ 0 head-to-head; ML is directionally empty (beta 0, hit < 0.50).
- **receptions: ML by default** (the hierarchical engine does not serve this family — it was rejected at adoption). It is also the largest-n signal in the test and still fails on the weight bar.

## 6. Integrity exclusions (counted, per the brief)

Starting from clean-era close-covered panel rows:

- Hierarchical unpriced (no replay row: playoff weeks — the replay prices regular-season weeks only — players under the 4-game history minimum, or a failed price): rec_yds 1,142 / 9,046; rush_yds 423 / 4,079; pass_tds 209 / 1,640.
- ML dropped by the benchmark's own eligibility screen or missing feature row: rec_yds 2,660 / 9,046; receptions 2,178 / 8,833; rush_yds 1,532 / 4,079; pass_tds 243 / 1,640 (full per-family counts in `pricing_counts.json`).
- Blend unscored (insufficient prior-week history, all early 2022): ~100–151 rows per primary population (exact counts in `stage1_results.json`).
- Crosswalk exclusions: 87–93 rows per series (unresolved/ambiguous player identities) plus 3 unresolved + 6 ambiguous players overall.
- No row was excluded for weather or injury as-of concerns beyond the purge/strip above: realised weather was removed from both stacks rather than trusted, and the era restriction (2022–2024) keeps every injury input inside the timestamped regime.

## 7. Caveats (disclosed, not used to move any verdict)

1. ML injury input is the game-week report's final version (`inj_report_available` only, in the shipped set). It satisfies the gate's letter (timestamped era, no 2025–2026 flags) and the no-injury sensitivity shows it carries nothing; had any ML family passed, a stamp-level (report timestamp ≤ open timestamp) follow-up would be required before Stage 2.
2. The hierarchical engine's shipped calibration coefficients were historically fit WITH market environment context; the market-free stripped run may understate the shipped engine. This cuts against the hierarchical stack in this test by construction of the ruling (market inputs are banned from a fundamental grade), and is noted, not corrected.
3. Retractable-roof game-day state was dropped (roof = venue type only), per the gate's ban on actual kickoff roof state.
4. The BettingPros close is a last-quote snapshot near kickoff, not an exchange close; the open is a single book's flagged quote. Both are the same construction the program's other grades use.
5. The hierarchical replay prices regular-season weeks only, so its populations exclude playoff rows that the ML stack can price; the head-to-head common-rows table is the clean comparison.

## 8. Artifacts

- Code (branch `feat/nfl-engine-stage1-retest`): `nfl/stage1/` (`purge.py` — purge lists + schema assertions; `score.py` — the Q2 scorer), `scripts/nfl_stage1_build_panels.py`, `scripts/nfl_stage1_verify.py`, `scripts/nfl_stage1_price.py`, `scripts/nfl_stage1_score.py`, `tests/test_nfl_stage1.py` (7 tests, all passing).
- Data (`~/workspace/beezy/stage1-retest-data/`): `coverage_audit.json`, `panel_{stat}.parquet` ×10, `verification_report.json`, `ml_features_2020_2024.parquet`, `priced_{hier,ml,ml_noinj}_{stat}.parquet`, `pricing_counts.json`, `stage1_results.json`, `stage1_tables.md` (all 38 scored populations).
- Ground truth: prep memo `nfl-fundamental-engine-state-2026-11-29.md`; ruling `argon-rulings/RUL-20261129-nfl-fundamental-engine-review-verbatim.md`.
