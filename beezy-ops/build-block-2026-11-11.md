# Build block — 2026-11-11 (Lane 2 of Luc's approved sequence)

All five builds are OPEN PRs off main `4effadc9`. None merged, none deployed, no env changes, no GCP provisioning. Luc merges.

| # | PR | Lane | State |
|---|---|---|---|
| 1 | [#218](https://github.com/lmaynor/mlb-betting/pull/218) | BestBook archiving + derivative capture | Open, head `dad1c56` |
| 2 | [#223](https://github.com/lmaynor/mlb-betting/pull/223) | D1 saves hardening | Open, head `ec79dcd8`, mergeable clean |
| 3 | [#219](https://github.com/lmaynor/mlb-betting/pull/219) | D2 residual training + calibration (Pack 4 D2 / Data D4) | Open, head `83e56d8f` |
| 4 | [#221](https://github.com/lmaynor/mlb-betting/pull/221) | CLV banker (Data D1) | Open, head `5fd87ff3` |
| 5 | [#222](https://github.com/lmaynor/mlb-betting/pull/222) | NHL early-market logger | Open, head `a84a0a8b` |

Lane 1 (RFQ Candidate 1) is reported separately in `rfq-candidate1-replay-2026-11-11.md` (PR #220).

---

## 1. BestBook archiving + derivative capture — PR #218

Files (3): `ev/bestbook_game_lines.py` (+182, sibling `derivative_quotes()` parser), `ev/bestbook_events.py` (+149, raw-first OddsAccum archiving), `tests/test_bestbook_derivatives.py` (new, 12 tests).

- Parser verified against both design docs: `period_scope` explicit (halves cumulative, quarters/periods standalone), `n_outcomes` separating 3-way ML (folded with `price_draw`, yes-side only), `raw_family` verbatim, unknown families counted never guessed. Raw rows are captured before parsing and banked even at zero parsed rows; a parser exception keeps the raw and never sinks the crawl; storage mirrors OddsAccum (raw JSON → CSV → `latest_derivatives.json` pointer).
- One defect found in the inherited diff and fixed by the finisher (one commit on top): `write_latest` ran the archive write unguarded ahead of the primary writes, so a GCS archive failure would have sunk `latest.json`; now log-and-continue, with a regression test.
- Scope note: the raw archive covers the lines/periods sections; a timestamped history of the props `latest.json` payload itself remains a follow-up.
- **Step-0 probe (run twice, consistent):** the period-markets service is Pinnacle-only for both NFL and NBA (1H+Q1 for NFL; NBA sources 1H/Q1/Q2, live period=all 1,060 rows with Q2 present, no Q3/Q4/2H). `team_totals` is a flat props-route market (NFL sample 518 rows: DraftKings 490, ProphetX 28); `h2h_1st_quarter` returns zero via the props route. Historical: the honored param is single-day `date`; depth exists at 2026-10-12 but count=0 for Nov 1 and Nov 8. Independent corroboration cost 9 charged credits; several period/historical calls returned no credit headers despite catalog prices.
- **NBA prop crawl diagnosis — feed-side, no fix in this PR.** Props cliffed 2026-11-02 between 14:22Z (NBA 15 priced / 108,622 quotes) and 15:22Z (0/0), all sports the same hour, with no code change in the window. All four sports' `latest.json` froze 2026-11-04T23:22Z. Since Nov 9 every bb-live execution dies in `fetch_slate()` with "homepage did not set a bb token cookie" — still failing 2026-11-11T17:24Z with schedulers ENABLED (hourly failures went unnoticed for a week; failure alerting recommended in the PR). Leading hypothesis, unverifiable from the VM: prop rows moved behind the snapshot `more=1` view. **Consequence: the derivative archive is code-complete but banks nothing until the BestBook bootstrap is repaired.**
- Tests: new + BestBook-adjacent suites 80 passed; broader adjacent sample 168 passed; baseline files reproduce only their pre-existing environment failures.

## 2. D1 saves hardening — PR #223

Files (6, +1,270/−0): `nhl/props/saves_hardening.py` and `nhl/props/saves_workload.py` (new), `ev/daily_projections.py` (+93), `ev/model_picks.py` (+26), two new test files. The finisher audited every gate in code and verified the PR head is byte-identical to the audited worktree; no code fixes were needed.

Gate-by-gate, all verified in code:
1. **Workload hierarchy** — Σ over {EV, PK, PP} of projected situation TOI × opponent situation attempt pace × EB-shrunken SOG conversion × EB save rate, plus a rest-days × starts-7d interaction. Stats-API / banked `NHL/sog_backfill/` data only; no shift charts, no MoneyPuck. Leakage-tested (garbling on/after a date leaves earlier features bit-identical). Ships as offline feature-build code; the trained-bundle refit with these features is deferred (flagged).
2. **28-day log-odds centering** — trailing 28-day mean of logit(p_model) − logit(p_mkt), settled rows only, strictly before the row's date, min n=30, subtracted before blending.
3. **Dual-confirmed starter gate** — RotoWire Confirmed AND second-source confirmed AND not scratched. The ESPN second source is a stub that always returns unconfirmed, **verified fail-closed** by a dedicated test. Consequence, flagged at the top of the PR body: every stamped saves row is tracked, never official, until a real ESPN fetcher replaces the stub.
4. **Regime gate** — blocks officials when the trailing 14-day realized over-rate is > 0.50 (exactly 0.50 does not trip; <20 settled rows = unknown, does not trip). Implements the Props D1 rule as tasked, not the Data D2 21-day variant.
5. **Rolling residual calibration** — market-anchored Platt/blend refit on a trailing 90-day window, min n=100, walk-forward centered per row, output clamped to market ±8pp.
6. **Price gate** — officials only when the model beats the ≥4-book median by ≥3.0pp on its side (median = `build_consensus` median of per-book de-vigged fairs; boundary tests at exactly +3.0pp / exactly 4 books pass). The pre-registered `promotion_check` (n=400 or 2026-12-21; LL gain ≥ +0.0020 and ROI > 0, else display-only) is also in code.

Tests: new suites 26 passed; NHL/props-adjacent 387 passed, 0 failed; broader sample 718 passed with only the 3 baseline `test_monitor_ops` errors; baseline spot-check reproduces exactly the stated 6 failed / 3 errors, nothing beyond.

Deferred (all in the PR body): the real ESPN fetcher (the functional blocker for any stamped saves official); the trained-bundle refit; the Props D1(ii) walk-forward verification numbers; blocked-shots discovery (its workload table is in place).

## 3. D2 residual training + calibration — PR #219

`feat(residual): D2 market-anchored residual training + pre-blend calibration + D4 Official Card caps.` Implements Pack 4 D2 / Data D4: de-vigged consensus log-odds as the fixed offset with the learner fitting the residual only, pre-blend calibration toward ECE ≤ 0.015, the concave shrinkage `edge_shrunk = edge_blend · exp(−max(0,|gap_raw|−0.08)/0.04)`, and the Official Card caps (3.5–10.0% EV, ≥4 books, sharp agreement) — aimed at the Nov 20 test date. Full implementation detail is in the PR body.

Test evidence: affected suites **188 passed, 0 failed, post-fix** on the PR head. Honest caveat: neither the baseline nor the post-change FULL suite could be completed in this environment — both runs were SIGTERM'd at ~100–109 minutes with no output (an apparent runtime kill limit, not a test result). The stated 6 failed / 3 errors baseline therefore rests on the brief's figure plus the targeted-suite evidence, not on a completed local full run. (This worker's final report also arrived truncated; the numbers above are what it verified.)

## 4. CLV banker — PR #221

Files (5, +1,054): `ev/prop_clv_banker.py` (new: capture / attach / report CLI), `nba/config.py` (CLV constants + budget), `deploy/setup_prop_clv_banker.sh` (new, definition only, NOT run), `docs/DATA_LICENSES.md` (verified ParlayAPI 100k plan at $20/mo recorded, Argon D1 Step 1), `tests/test_prop_clv_banker.py` (new, 36 tests).

- Snapshot windows per the soccer path measurement: every series row stores `mins_to_kickoff` + a `window` class (close / t1h / t6h / t24h / early / post_start). Decision snapshots are the last print at or before T-24h / T-6h / T-1h; the open is classed `early`, explicitly NOT a decision snapshot. Close = last pre-start snapshot quoting the prop, `close_age_min` stored; post-start snapshots dropped.
- Capture reuses the guarded spend path (`credit_ledger` allowance/record, shared-pool reserve floor) and banks the standard OddsAccum raw + best-book CSV shapes, so existing consumers read the closes with no new plumbing. Only events starting within 20 min are bought; an empty firing costs 1 slate credit.
- Credit reallocation without raising any cap: Argon's 10,000 credits are a carve-out INSIDE the unchanged 34,400/sport accumulator caps (`CLV_CLOSING_MONTHLY_BUDGET` = 5,000/mo each for NBA + NHL, enforced by a closing sub-ledger that fails closed when exhausted). `parlay_budget_total()` unchanged at 99,500, pinned by tests.
- CLV: closing consensus via `ev.props.build_consensus`; headline `clv_cons_pct` = entry decimal / closing de-vigged consensus fair decimal − 1; same-book CLV carried as `clv_pct`. Fail-closed markers (`missing_no_closing_snapshot`, `missing_prop_not_quoted_at_close`, `missing_close_stale`, `missing_entry_price`, `missing_event_id`) with CLV = None, never fabricated. A close older than 60 min is attached for diagnosis but is not valid CLV.
- Coverage report states its denominator precisely (settled = result in {win, loss, push}); pass = share ≥ 92% AND zero cap overruns. Smoke-tested end-to-end via the CLI on a local fixture layout (share 1.0, mean CLV −0.3953% as hand-computed). NFL has no accumulator budget by design (0), so funded capture jobs are NBA + NHL; the attach/coverage layers are sport-agnostic. Steps 3/5 sources (BettingPros/BestBook/Kalshi closes, Odds API Pinnacle spot-checker) are named follow-ups in the PR body.
- Tests: 36/36 new passed; related suites 70/70 passed. A clean full-suite post-change run remains outstanding (a run under heavy sibling contention stalled in the NFL region and was terminated at ~59% with only baseline-consistent failures showing).
- Later step (in the PR body): build the feeds image, run the setup script with `CONFIRM_IMAGE_HAS_CLV_BANKER=1`, then the 14-day live run judged Nov 24, 2026.

## 5. NHL early-market logger — PR #222

Files (6, +1,207/−11): `nhl/game/early_market.py` (new), `nhl/config.py`, `nhl/game/kalman_ratings.py`, `nhl/game/market_eval.py`, two test files (41 new tests).

- Shadow logger in the paper_track shape (`log` / `settle` / `report` / `fit-temperature`). Gate per spec §4.2: first qualifying pass in [drop−36h, drop−6h]; ≥+2.5% EV vs the de-vigged consensus of ≥4 books, target book excluded, modal line; calibrated lean must agree; Consensus/DFS never a target; goalie status recorded, not gated. Close = last banked game_lines snapshot strictly before drop, `close_age_min` on every settled row. Aggregation reports n, n_clv, clv_missing share/reasons, mean CLV, plain + date-clustered t, ROI at opens, per-market breakdown, median close age, picks/week.
- **Judgment constants encoded exactly as ruled:** `CHECKPOINT_DATE = "2027-01-15"` is a checkpoint only (early kill iff mean same-book CLV ≤ 0, gated on n_clv ≥ 20 so an underpowered read never kills); binding at `JUDGMENT_N = 200` with mean CLV ≥ +1.5%, clustered t ≥ 2.5, ROI at opens strictly > +1.0%, else `KILL_NHL_GAME_ENGINE`; clv_missing share >20% invalidates the CLV leg.
- **ARI alias:** ARI added as `HISTORICAL_TEAMS` + `ALL_TEAMS` OUTSIDE the standings-pinned current-32 `TEAMS` (UTA stays the current code); the Kalman tracker seeds a 33rd ARI state at the league prior (UTA starts fresh, no continuity seeding), so ~301 Coyotes games price/update instead of raising/skipping. Provider hole noted: BettingPros has no ARI side, so totals + opponent updates are what is restored. One existing test that pinned the old ARI-skip behavior was updated to assert ARI prices by default.
- **Temperature scaling: honest deferral.** The harness events were not available in the build environment (no GCS client in the venv, no banked events on disk), so no real fit was run and no numbers were fabricated. Shipped: complete plumbing (`calibrate_prob`, golden-section `fit_temperature`, the dev 2021-22..2023-24 / held-out 2024-25 + 2025-26 ECE protocol, CLI over `market_eval --save-events` output) with `FROZEN_TEMPERATURES` at identity T = 1.0 under `TEMP_VERSION = "temperature_v0_unfitted"` and provenance comments stating no calibration benefit may be claimed until the real fit lands. Unit tests recover a known T=2.0; a synthetic CLI smoke recovered T≈2.4–2.5 (synthetic only, flagged in the PR body).
- Tests: NHL-focused 88 passed; baseline files give identical results on the branch and on pristine main in this environment (5 failed / 3 errors, same test names — the one-count difference from the brief's 6/3 reproduces on unmodified main, so it is environmental). A full-suite run exceeded the environment timeout at ~43% with no non-baseline failures seen up to that point, so full-suite completion is unverified for this PR.
- Deferred (in the PR body): the real temperature fit + `temperature_v1`; job/scheduler provisioning, dry-run week, clock start (spec Steps 3–5); the Step 0 qualifying-rate estimate; the BettingPros close cross-check; the ESPN dual-source goalie check.

---

## Cross-cutting notes for Luc

- **Process:** two of the seven workers (BestBook, saves) ended without filing final reports. In both cases the work itself was intact (in the saves case the PR was already pushed); finisher agents audited the inherited worktrees in code, fixed the one real defect found (PR #218's unguarded archive write), and verified the PRs by read-back. Nothing was re-pushed or duplicated.
- **Environment limit:** full-suite runs (~3,700 tests) cannot complete on this VM — they are SIGTERM'd around ~100 minutes, and heavy sibling concurrency stalls them further. Every PR above carries targeted + adjacent-suite evidence against the known environment baseline (6 failed / 3 errors); a clean full-suite run per PR remains an evidence gap if you want it closed on a quieter machine.
- **Live follow-ups that need decisions outside this block:** the BestBook bootstrap failure (bb-live jobs dying hourly since Nov 9, feed-side; the derivative archive banks nothing until it is repaired, and failure alerting is recommended); the ESPN NHL availability fetcher (unblocks stamped saves officials); provisioning the CLV banker jobs and the NHL early logger (code-only in these PRs); the real temperature fit for the logger.
