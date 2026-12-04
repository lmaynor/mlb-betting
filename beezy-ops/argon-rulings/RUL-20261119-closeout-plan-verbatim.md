# RUL-20261119-closeout-plan — VERBATIM (Neon, High thinking)

- Source: Gemini web UI, "Beezy.FYI" notebook (id f4ef1121-4f96-41af-b5d3-d388906acc3e), new chat.
- Chat: https://gemini.google.com/app/9340cb15a58694cf
- Packet: the close-out packet sent 2026-11-19 ~01:33 CT (Luc's direction: "get this stuff to the finish line... wake up to a few PRs that get us to functioning RFQs and stronger models (possibly some futures models too) all on a unified database with backfills running"), submitted as ONE message.
- Retrieved: browser task completed 2026-11-19 01:40 CT (ran 1:33–1:40 AM CST, harness-measured).
- Declared revisions to prior rulings: NONE.

## Iggy verification flags (added on receipt, not part of the answer)

1. **Q3 bridge conditions vs the landed verdict:** the Beta bridge fit FAILED its pre-registration the same night (bars B1 and B5 failed; memo ~/workspace/beezy/marginals-beta-bridge-results-2026-11-19.md). Under this ruling's own trigger (5 of 5 or zero PRs), PR-M1 and PR-M2 are NOT built. Consistent; no conflict.
2. **NCAAF tension (flag for Luc):** Q5 item 3 SHELVES the NCAAF opener-line defaults wiring, substituting the KXNCAAFGAME denominator exclusion to satisfy the RUL-20261118 coverage gate. Luc's Nov 18 direction was to use opener lines to fill taker gaps rather than brick combos. The exclusion route is one Argon's Q1 protocol itself offered, and the coverage-gate conflict was already flagged as Luc's call; Neon's shelve makes the morning decision explicit rather than resolving it.
3. **roi_no_taker audit premise is stale:** the plan's PR-A acceptance says the audit "confirms zero denominator/scaling bug." The Window 2 lane's Q5 audit (PR #346) already found the opposite in small: the scanner divided net edge by ask_no instead of collateral (ask + fee); fixed in #346 with a test; the 8.44 mean is otherwise honest skew. PR-A should log the audit AS FOUND, not re-derive a pre-written conclusion.
4. **Unverified stack references (his labels mostly kept):** "PR #185's measured −0.00072 nats blend_c win" (cited as the basis for an estimate), the "15.5M-row" Action Network archive count (labeled estimate), `nba/data/nba_injury_report.py`, Module 8's 0.08 entry delta (labeled estimate — the sleeve spec's actual entry rule is |P_sim − q| ≥ 0.080 AND EV ≥ +12%, so the figure is right but incomplete). Nothing tonight rests on these; the operative content is the bars, orders, and contracts.
5. **Rendering:** parts of Q3's math rendered garbled in the page text (paired ΔLL formulas, p<0.05 with G−1 df, the ΔLL thresholds, n/G floors, ECE and tail-bias bars). The readable text is preserved below as received; the bar values are legible and are what the coordinator was given.

---

Revisions to Prior Rulings: None. All frozen bars and protocols in RUL-20261116, RUL-20261117, RUL-20261118, and RUL-20261119 remain intact. Every PR built tonight opens unmerged and flag-OFF / shadow-only on any active path so gated evidence windows — Novig maker to Nov 28, AUT-01 to Dec 1, RES-11 to Dec 13, PRD-04 reads Nov 24 / Dec 16, and BetMGM unders shadow starting Nov 24 [packet-sourced] — stay undisturbed.

Ordered Close-Out Plan (Execution Order)

1. Freeze Non-Mission Backlog (5 Shelved Tracks [packet-sourced])

Action: shelve (immediately — before dispatching any new worker tonight)

Artifact produced tonight: None; coordinator notes all 5 tracks (DEC 85-question granular redesign, ProphetX/Polymarket cross-venue mapper, NCAAF opener-line taker defaults, Channel 1 live IOC taking, and extra ladder-card work beyond the in-flight build [packet-sourced]) as SHELVED with reopen conditions from Q5.

Acceptance check: Zero branches, commits, or worker cycles dispatched on any of the 5 tracks [packet-sourced] tonight.

2. Keep Already-Authorized Overnight Runs Uninterrupted

Action: provision / monitor (already authorized [packet-sourced])

Artifact produced tonight: (a) Walk-forward model bake-off per-cell verdict report; (b) 2025-fit / Jan–Jun 2026-holdout Beta tail-shrink bridge verdict report across the 5 locked bars; (c) checkpointed slow BettingPros history backfill advancing on cron chunks; (d) Kalshi daily futures snapshotter (separate bid/ask/last) running and banking Day 1 [Neon estimate — basis: first live daily snapshot partition]; (e) BetMGM unders shadow PR (scheduled start Nov 24); (f) in-flight RUL-20261119 ladder card PR [packet-sourced].

Acceptance check: Kalshi daily futures writes a non-empty Day 1 partition with distinct bid, ask, and last columns; BettingPros backfill checkpoint advances cleanly with zero crash loops; bake-off and Beta bridge emit machine-readable verdict summaries before morning; BetMGM shadow and ladder card PRs open green and unmerged.

3. Build Stacked PR-A: #346-to-#345 RFQ Window 2 Shadow Wiring + Daily Grader Entrypoint

Action: build (highest tonight build priority — closes the RFQ code path)

Artifact produced tonight: One small stacked PR (branched on local merge of #345 + #346, titled with DO NOT MERGE UNTIL #345 AND #346 MERGE [packet-sourced]) wiring #346's Window 2 portfolio machinery into #345's replay harness in read-only shadow mode, emitting Dual-Ledger A/B grading (Ledger A cap-free, Ledger B frozen Window 1 FIFO, plus Window 2 shadow portfolio), adding an explicit KXNBA1Q/KXNCAAFGAME evaluable-denominator exclusion flag, and logging the pre-calibration roi_no_taker formula audit (median / p90 / p99 alongside mean).

Acceptance check: Offline pytest green; replay run on existing demo tape + banked settled combos outputs Ledger A, Ledger B, and Window 2 shadow metrics side-by-side without mutating frozen Window 1 bars; roi_no_taker audit confirms zero denominator/scaling bug.

4. Build PR-B: BNK-12 Minimum Canonical Odds Layer (Unified Database)

Action: build

Artifact produced tonight: One unmerged PR implementing the minimum derived canonical layer per Q2: deterministic outcome_master + venue_outcome_map crosswalk (fail-closed quarantine for unmapped/period rows), read-only adapters for the 2 raw BettingPros prop banks [packet-sourced], Kalshi daily futures bank (preserving separate bid/ask/last [packet-sourced]), BettingPros weekly futures bank (#347 schema [packet-sourced]), and settled outcomes; unified query views (canonical_quotes, canonical_futures, canonical_outcomes, canonical_prop_eval, unmapped_quarantine); and a watermark-based incremental translator CLI covering Tier 1 (active 2026–27 season from 2026-09-01 [Neon estimate — basis: covers current NFL/NBA/NHL seasons]) plus incremental Tier 2 history chunks.

Acceptance check: Offline unit + integration tests green; re-running the translator is 100% idempotent (zero duplicate rows); zero writes/mutations to any raw bank; Kalshi and BettingPros futures join on shared outcome_id; prop quotes join to settled outcomes on outcome_id; period/ambiguous rows route to unmapped_quarantine.

5. Build PR-C: RES-12 Module 8 Futures Sleeve Board-Consumption & Null-P_sim Shadow Wiring

Action: build (stacked on PR-B's canonical futures interface, or consuming the exact BNK-12 contract)

Artifact produced tonight: One unmerged PR wiring RES-12 Module 8 [packet-sourced] to consume Kalshi daily + BettingPros weekly futures via BNK-12, implementing a clean FuturesFairProvider interface defaulted to NullFuturesFairProvider (p_sim = None -> fail-closed NO_BET_NO_PSIM, $0 stake [Neon estimate — basis: zero-risk shadow wiring]), and logging shadow cross-venue futures basis (p_book_cons via Power devig method="log" vs. Kalshi executable ask_yes / ask_no net of Kalshi fee).

Acceptance check: Offline pytest green on mock Kalshi + BettingPros fixtures; p_sim = None produces 0 [Neon estimate — basis: strict fail-closed invariant] entry orders across all markets; Kalshi bid/ask/last remain separate; BettingPros-only futures (NCAAF champion/conference winners, Wooden Award, and the 3 NFL leader markets [packet-sourced]) ingest cleanly without crashing on missing Kalshi quotes.

6. Build Conditional Model PRs (ONLY If Overnight Verdicts Clear Q3 Gates)

Action: build (strictly conditional — zero PRs built for failing verdicts)

Artifact produced tonight:

If Beta bridge passes 5 of 5 [packet-sourced] holdout bars: PR-M1 (flag-OFF NBA_MILESTONE_BETA_BRIDGE=0 adoption + optional owner-gated Q6 monitor transition flag + holdout evidence table) AND PR-M2 (standalone artifact/shadow PR executing the pre-registered 2025 fit-partition conditional MLE Q5 copula re-estimation + Jan–Jun 2026 joint calibration check, flag-OFF [packet-sourced]).

If any bake-off cell clears all 6 Q3 bars: PR-M3 (at most 1 scoped shadow-bundle PR per winning sport [Neon estimate — basis: avoids PR sprawl], flag-OFF by default, shadow-logging alongside current production distributions).

Acceptance check: Every conditional PR embeds the full verdict artifact proving 100% gate clearance; default env flags keep all live serving outputs bit-for-bit identical to current main; zero active gated-window runners modified.

7. Morning Owner Merge #1 & #2 + Batched Image Deploy: #344 then #347

Action: merge-order position #1 (#344), merge-order position #2 (#347), then provision

Artifact produced tonight: None (PRs #344 and #347 already open [packet-sourced]; owner merges in morning).

Acceptance check: #344 and #347 merged cleanly; single batched feeds image rebuild deployed; props-model-picks job updated (#344 measured NHL skater weights live prior to Nov 24 PRD-04 read [packet-sourced]); #347 provisioning script creates BettingPros daily + weekly futures jobs (~$1.10/mo [packet-sourced]) and executes one verified smoke run.

8. Morning Owner Merge #3, #4, #5: #345 -> #346 -> PR-A (Wiring)

Action: merge-order position #3 (#345), #4 (#346), #5 (PR-A, rebased/retargeted onto main)

Artifact produced tonight: PR-A built in Step 3 (#345 and #346 already open [packet-sourced]).

Acceptance check: All 3 PRs [packet-sourced + PR-A] merged on main with CI green; #346 Window 2 pre-registration commit SHA pinned on main before recorder provisioning.

9. Morning Owner-Only Secret Creation + RFQ Recorder Provisioning (Burn-In -> Window 1 Start)

Action: provision (OWNER-ONLY for Kalshi secrets)

Artifact produced tonight: None (provisioning script already written [packet-sourced]; secrets require owner awake).

Acceptance check: Owner creates read-only production Kalshi API key ID + private key [packet-sourced] and stores them in Secret Manager; RFQ image rebuilt from post-Step-8 main; recorder + daily harness grader jobs provisioned; Day 1 production tape lands non-empty with valid non-zero contracts_fp, Dual-Ledger A/B + Window 2 shadow decisions emit cleanly, and covered-family full-combo coverage clears the RUL-20261118 >= 25% gate [Neon estimate — basis: standing RUL-20261118 pre-accrual gate] before logging WINDOW_1_START_DATE.

10. Morning Owner Merge #6 & #7: PR-B (BNK-12 Unified DB) -> PR-C (Futures Sleeve Wiring)

Action: merge-order position #6 (PR-B), #7 (PR-C, rebased onto main), then provision translator job

Artifact produced tonight: PR-B (Step 4) and PR-C (Step 5).

Acceptance check: Initial Tier 1 canonical translation completes with zero errors; scheduled incremental translator picks up new daily/weekly and slow-backfill partitions; Module 8 daily shadow run logs canonical futures + cross-venue basis with p_sim = NULL and 0 [Neon estimate — basis: fail-closed check] live orders.

11. Morning Owner Review & Merge #8+: In-Flight Builds (BetMGM Shadow, Ladder Card) + Conditional Model PRs (PR-M1/M2/M3)

Action: merge-order position #8+ (owner review decision; BetMGM shadow must merge before Nov 24 [packet-sourced]; model flags stay OFF across active gated windows)

Artifact produced tonight: BetMGM shadow PR, ladder card PR, and any passing PR-M1/M2/M3.

Acceptance check: BetMGM unders shadow ready for Nov 24 start [packet-sourced]; any merged model PR remains behind =0 default flag until its respective gated window closes and owner explicitly flips it.

Answers to Q1–Q5
Q1. Sequencing and the RFQ Finish Line

Merge & Deployment Order for #344–#347 (Plus Stacked Wiring PR-A):

#344 (Merge #1 — Immediate): PRD-04 NHL skater blend weights revert to measured values [packet-sourced]. Zero code dependency on #345–#347; highest calendar urgency because the PRD-04 read lands Nov 24 [packet-sourced] and every unmerged NHL slate pollutes the read.

#347 (Merge #2 — Immediately after #344): BNK-13 BettingPros full-catalog + weekly futures library (~$1.10/mo [packet-sourced]). Independent of #345/#346, unblocks BNK-12 futures translation and Module 8 futures consumption, and batches cleanly with #344 into 1 [Neon estimate — basis: single morning deploy cycle] feeds image rebuild + props-model-picks update + #347 provisioning script run.

#345 (Merge #3): RFQ taker replay harness [packet-sourced]. Hard base dependency for the wiring PR.

#346 (Merge #4): RFQ Window 2 machinery + pre-registration [packet-sourced]. Must land on main before Window 1 starts to lock the pre-registration SHA and preserve the 0-slot [Neon estimate — basis: RUL-20261119 Q7 exemption] ADJUST-budget exemption.

PR-A (#346-to-#345 Wiring Follow-up — Merge #5): Retargeted to main after #345 and #346 merge.

Build PR-A Tonight vs. Hold?

Build tonight as a stacked PR (branched on a local merge of #345 + #346, flagged DO NOT MERGE UNTIL #345 AND #346 MERGE).

Why: RUL-20261119 requires Window 2's portfolio package to be shadow-logged during Window 1 on Window 1's production tape to stay outside the 2-change [Neon estimate — basis: RUL-20261118/20261119 ADJUST budget] ADJUST budget. Holding the wiring until after morning merges adds an unnecessary post-wakeup build cycle that delays Window 1 start.

Minimal Critical Path to FUNCTIONING RFQs (daily production tape + harness grading + Window 2 shadow decisions on real flow [packet-sourced]):

(Coordinator — Tonight) Build and offline-test stacked PR-A (Dual-Ledger A/B + Window 2 shadow wiring + daily grader CLI + roi_no_taker audit).

(Owner-Only — Morning) Merge #345 -> #346 -> PR-A.

(Owner-Only — Morning) Generate read-only production Kalshi API key ID + private key in the Kalshi account portal and inject both into Secret Manager via the secure flow [packet-sourced].

(Owner-Only / Owner-Triggered Deploy — Morning) Rebuild the Cloud Run image from post-merge main and run the already-written read-only recorder provisioning script [packet-sourced] + daily grader scheduler.

(Coordinator — Day 1 Production Check) Confirm first live partition in Kalshi/rfq_tape/production/ carries non-zero contracts_fp and valid Ask_NO, confirm daily harness emits Ledger A / Ledger B / Window 2 shadow outputs, and verify the pre-accrual coverage gate before stamping WINDOW_1_START_DATE.

Remaining Preconditions Before Provisioning the Recorder (Starting Window 1):
Separate recorder provisioning (raw capture) from Window 1 clock start (the 14-day / G >= 10 game days / hard Day-21 read [Neon estimate — basis: frozen RUL-20261118 protocol]):

To provision the recorder: Only (1) owner-created read-only production Kalshi secrets [packet-sourced] and (2) #346 merged on main. Nothing else blocks starting daily capture immediately.

To open Day 1 of the frozen Window 1 judgment clock: Three standing checks must pass on Day 1 burn-in tape: (1) PR-A merged and actively shadow-logging Window 2 decisions (RUL-20261119 Condition 2); (2) the RUL-20261118 pre-accrual coverage gate passes (KXNBA1Q and KXNCAAFGAME explicitly excluded from the evaluable denominator so covered-family full-combo priceability clears >= 25% [Neon estimate — basis: RUL-20261118 Q1(a)]); and (3) the RUL-20261119 Q5 roi_no_taker formula audit verifies no scaling/denominator bug caused the 8.44 [Neon estimate — basis: RUL-20261119 packet §3] claimed-ROI mean before mechanical calibration fits on Window 1 N_eval rows.

Q2. Unified Database (BNK-12 Canonical Odds Layer)

(Note: The exact text and table names inside ~/workspace/beezy/canonical-odds-layer-spec-2026-11-16.md are [Unverified — not in packet]; the rulings below govern the three open decisions D1–D3 and bind tonight's build regardless of internal naming conventions in that spec.)

Rulings on D1, D2, D3:

D1 (Outcome-Master IDs — One Canonical Identity Across Venues): ADOPT WITH AMENDMENT. Adopt one canonical outcome_id across all venues, amended to require a deterministic composite natural-key hash (never mutable auto-increment integers across distributed batch jobs) plus a fail-closed venue_outcome_map crosswalk:

Prop key: (v1, 'prop', sport, canonical_game_id, canonical_player_id, canonical_stat, period, line_2dp, side) — period (full_game vs 1Q/1H) is mandatory so quarter/half props never pollute full_game ladders.

Future key: (v1, 'future', sport, season, canonical_market_type, canonical_entity_id, threshold_or_null, side) — carries season explicitly to match #347 [packet-sourced].

Any row failing exact deterministic mapping writes to unmapped_quarantine with a reason code (fail-closed, zero fuzzy guessing).

D2 (Derived Read Layer Over Raw Banks): ADOPT AS RECOMMENDED. Keep all existing raw banks 100% append-only and untouched; build BNK-12 strictly as an idempotent derived layer (using the spec's chosen query/catalog engine [Unverified — not in packet]) reading raw partitions. Rewriting raw writers would jeopardize running backfills and active gated windows (Nov 24 / Nov 28 / Dec 1 / Dec 13 / Dec 16 [packet-sourced]).

D3 (Which History Translates Into Canonical): AMEND TO TWO-TIER INCREMENTAL WATERMARK CUTOVER. Do not block tonight's PR on a synchronous multi-year historical rewrite, and do not restrict to forward-only:

Tier 1 (Translate immediately): All active 2026–27 season partitions from 2026-09-01 forward [Neon estimate — basis: captures full current NFL/NBA/NHL seasons] across both raw BettingPros prop banks, Kalshi daily futures, BettingPros weekly futures, and settled outcomes.

Tier 2 (Automated incremental checkpointing): A per-bank partition watermark table translates historical BettingPros backfill chunks (prior seasons) automatically as the slow cron-chunked backfill lands [packet-sourced], with zero re-translation of completed partitions.

Minimum Canonical Layer Unifying Props, Futures, and Settled Outcomes (Without Rebuilding Existing Banks):

outcome_master: (outcome_id, market_class ['prop'|'future'], sport, season, game_id, player_or_entity_id, stat_or_market_type, period, line_or_threshold, side)

venue_outcome_map: (venue, venue_market_id, venue_outcome_raw, outcome_id, mapping_version, first_seen_ts)

canonical_quotes (derived view/table over the 2 raw BettingPros prop banks + Kalshi daily futures + BettingPros weekly futures [packet-sourced]): (outcome_id, venue, book, quote_ts_utc, side, price_decimal, implied_prob_raw, bid_price, ask_price, last_price, size_available, is_two_sided, raw_bank, raw_partition_key) — explicitly keeping bid_price, ask_price, and last_price separate for Kalshi futures [packet-sourced].

canonical_outcomes (derived over existing official league box-score settlers): (outcome_id, actual_value, outcome_binary, settled_status ['settled'|'push'|'void'|'open'], settled_ts_utc, settler_source).

canonical_prop_eval & canonical_futures_board: convenience join views combining canonical_quotes with outcome_master and canonical_outcomes on outcome_id, plus unmapped_quarantine.

Ships Tonight (PR-B) vs. Explicitly Later:

Ships tonight (PR-B, unmerged): Schema/DDL, deterministic outcome_id builder, read-only adapters for the 2 BettingPros prop banks + Kalshi daily futures + BettingPros weekly futures (#347 schema) + settled outcomes [packet-sourced], unified query views, watermark-based incremental translator CLI, and offline idempotency/join/quarantine tests.

Explicitly later: Migrating any active production runner (props-model-picks, AUT-01, NOV-03, RES-11, BetMGM shadow) to read from BNK-12 (blocked until gated windows close); translating the 15.5M-row [Neon estimate — basis: prior repo archive count] Action Network archive, OddsAccum tick archive, Novig L1/L2 depth ticks, or pre-2025 MLB banks; adding ProphetX/Polymarket crosswalks (shelved in Q5).

Q3. Stronger Models on Overnight Evidence

Conditional Adoption PRs Permitted Tonight (All Unmerged, All Flag-OFF by Default):

Beta Tail-Shrink Bridge (NBA Rebounds/Assists 10+ Marginals [packet-sourced]):

Trigger: Passes all 5 of 5 [packet-sourced] locked pre-registered bars on the Jan–Jun 2026 holdout (zero partial passes).

Permitted PRs:

PR-M1 (Bridge Adoption + Q6 Transition Toggle, Flag-OFF): Wires the 2025-fitted Beta tail-shrink bridge behind NBA_MILESTONE_BETA_BRIDGE=0 (default OFF) with a separate NBA_MILESTONE_Q6_MONITOR_TRANSITION=0 flag so the owner independently decides adoption and Q6 transition at merge time [packet-sourced].

PR-M2 (Q5 Copula Re-Estimation — CONFIRMED IN TONIGHT'S CONDITIONAL SET, WITH ONE AMENDMENT): Confirm running the already-registered 2025 fit-partition conditional MLE copula re-estimation tonight immediately upon a 5/5 [packet-sourced] bridge pass. Amend placement: ship it as a separate artifact + shadow-config PR (not bundled into PR-M1 and not enabled on live Kalshi/SGP pricing) that also logs Jan–Jun 2026 out-of-sample joint 10+R/10+A calibration (ECE and realized-vs-predicted joint hit rate) so the owner has full joint-probability evidence in the morning without coupling live copula activation to the marginal PR.

If any of the 5 bars fails: Build 0 [Neon estimate — basis: strict fail-closed pre-registration] PRs (no bridge PR, no Q6 PR, no Q5 copula PR); commit/post the verdict report only.

Model Bake-Off (GBDT vs. Production Distributions vs. Market, Walk-Forward, Log-Loss Primary [packet-sourced]):

Evidence Standard — A Cell MUST Clear ALL 6 Bars Before an Adoption PR May Be Built:

Beats Both Comparators: Strictly negative out-of-sample paired ΔLL against both the current production distribution AND the de-vigged market benchmark.

Multiplicity-Adjusted Statistical Significance & Effect Size: Game-date-clustered paired p<0.05 (G−1 df) surviving Benjamini-Hochberg / Bonferroni correction across all cells tested in the bake-off [Neon estimate — basis: prevents false positives across multi-cell sweeps like RES-09's 84 cells], with ΔLL≤−0.0005 nats vs. market (or ≤−0.0010 nats vs. production [Neon estimate — basis: matches PR #185's measured -0.00072 nats blend_c win]).

Sample Floor: n≥1,000 out-of-sample prop rows across G≥40 distinct game dates [Neon estimate — basis: standing discovery-screen per-cell floor].

Calibration Doctrine: Out-of-sample overall ECE≤0.015 AND tail-decile signed bias (y¯−p¯)≥−0.015 [Neon estimate — basis: standing RES-06 / RES-07 calibration doctrine].

Forward Temporal Stability: ΔLL<0 vs. production in the most recent season (blocking RES-07-style forward decay where older seasons mask a negative latest season).

Zero Leakage Audit: Strict causal walk-forward verified (no post-decision box-score or closing-line features; fit-set invariance logged).

Permitted PR: At most 1 scoped shadow-bundle PR per winning sport (PR-M3), strictly flag-OFF (0) by default, shadow-logging winning cells alongside production distributions.

What Must NOT Be Adopted on Overnight Evidence Alone:

Any live serving-path change inside an active gated window (PRD-04 through Nov 24 / Dec 16, Novig maker through Nov 28, AUT-01 through Dec 1, RES-11 through Dec 13, BetMGM shadow starting Nov 24 [packet-sourced]) — winning models stay flag-OFF / shadow-only until the owner merges AND the gated window closes.

Any cell that beats production distributions but loses to the de-vigged market (ΔLL vs_mkt ≥0).

Any cell failing ECE ≤0.015 or turning negative in the latest season (critical guard against GBDT overfitting — recall PR #185 where GBDT lost to simple blend_c on 2025 NBA props).

Any ROI-only win that fails the primary log-loss + calibration + multiplicity bars.

Auto-activation of Q5 copula weights or Q6 monitor transitions (both remain owner-only calls [packet-sourced]).

Standalone game-line models (permanently closed per prior two-instrument null rulings).

Q4. Futures Models

Can an Honest P_sim Source Be Built Tonight?

No. Building an unvalidated season simulator overnight with zero multi-season walk-forward calibration would fabricate entry signals against Module 8's threshold (delta >= 0.08 [Neon estimate — basis: chosen entry parameter per RES-12 audit]), violating our measurement-before-officials doctrine. In addition, Kalshi daily futures banking just started today and BettingPros weekly futures (#347) is not yet deployed [packet-sourced], leaving zero banked price series to calibrate against.

The Honest First Futures-Model PR Tonight (PR-C):

Board-Consumption Wiring: Connect RES-12 Module 8 [packet-sourced] to BNK-12's canonical_futures_board, ingesting Kalshi daily snapshots (keeping bid, ask, and last strictly separate [packet-sourced]) and BettingPros weekly snapshots (#347 [packet-sourced]), including BettingPros-only markets (NCAAF champion/conference winners, Wooden Award, and the 3 NFL leader markets [packet-sourced]).

Fail-Closed P_sim Contract (p_sim = None): Introduce a typed FuturesFairProvider interface defaulted to NullFuturesFairProvider (p_sim = None), forcing Module 8's entry rule to fail closed (NO_BET_NO_PSIM, $0 stake [Neon estimate — basis: zero-capital shadow safety]) while recording every board snapshot in a durable shadow table.

Honest Zero-P_sim Shadow Signal (Cross-Venue Futures Basis Monitor): Compute and shadow-log multi-book BettingPros futures consensus (p_book_cons, de-vigged strictly via parameter-free Power devig method="log" to handle heavy longshot futures overround) against Kalshi's executable ask_yes and ask_no net of Kalshi taker/maker fees, plus Kalshi bid-ask spread and daily price moves (action = SHADOW_BASIS_ONLY, never triggering Module 8's P_sim gate). This immediately measures whether executable cross-venue futures dislocation exists from Day 1 of banking.

Tests: Offline fixture suite asserting fail-closed behavior when p_sim = None, separate Kalshi bid/ask/last handling, Power devig convergence on multi-way futures boards, and graceful null-Kalshi handling on BettingPros-only markets.

First Real P_sim Source to Build Later (and From What Data):

Build first: Remaining-Season Team Playoff / Division Qualification & Win-Total Monte Carlo — starting with NFL (Weeks 12–18, settling early January 2027 — inside the Feb 14, 2027 hurdle window [packet-sourced]) for immediate mark-to-market + settlement feedback, followed immediately by NBA Playoff / Conference Seed / Win Totals (largest remaining-season liquidity window).

Data inputs (all already owned, $0 [Neon estimate — basis: existing repo feeds] new spend):

Official league standings, remaining schedules, and exact tiebreaker rules (existing repo game tables).

Market-anchored team strength ratings derived from existing banked game-line spreads/moneylines (posted upcoming lines + market-implied Elo/SRS calibrated to historical closing spreads in nfl/game/ and nba/game/ — never unanchored box-score power ratings).

Bounded injury/QB-status rating adjustments from existing official NFL inactives and NBA official injury report PDFs (nba/data/nba_injury_report.py).

10,000-trial [Neon estimate — basis: caps Monte Carlo SE at ≤0.5pp at p=0.50, well below an 8pp entry bar] season simulation, gated on 5-season [Neon estimate — basis: 2021–2025 historical holdout] retroactive walk-forward validation (out-of-sample log-loss beating naive standings/market prior and ECE≤0.020 [Neon estimate — basis: multi-season finite-sample calibration floor]) before replacing NullFuturesFairProvider.

Q5. Shelve List

1 — Granular Decisions redesign (85 atomic questions; DEC-03 first [packet-sourced]) — SHELVE — Internal offline doc/claim auditing; all DEC routes stay shadow/unprovisioned and produce $0 [Neon estimate — basis: non-execution internal tooling] direct P&L toward the Feb 14, 2027 hurdle [packet-sourced]. Reopens only after (a) Kalshi RFQ Window 1 production tape is recording and grading cleanly, (b) BNK-12 is merged and translating live partitions, AND (c) Dec 1 AUT-01 / Nov 28 Novig maker gates clear (or a live execution sleeve is generating verified net profit).

2 — Cross-venue market mapper (Kalshi/sportsbook legs -> ProphetX/Polymarket [packet-sourced]) — SHELVE — Neither ProphetX nor Polymarket US is an active execution venue tonight; writing bespoke mappers before BNK-12 lands creates throwaway plumbing with zero near-term P&L. Reopens only after (a) Kalshi RFQ Window 1 OR Novig AUT-01 clears a live PASS bar, (b) BNK-12 outcome_master is merged on main (so new venues plug in as clean crosswalk adapters), AND (c) the owner holds live API keys/certification for Polymarket US or ProphetX.

3 — NCAAF opener-line defaults wiring into the taker [packet-sourced] — SHELVE — NCAAF regular season has only ~2 weekends [Neon estimate — basis: Nov 19 college football calendar] left; KXNCAAFGAME is absent from the fair book and wiring unvalidated opener defaults risks poisoning Window 1 with stale legs when excluding KXNCAAFGAME already satisfies the RUL-20261118 coverage gate. Reopens for August 2027 NCAAF preseason, OR earlier only if production Window 1 tape logs >= 20% [Neon estimate — basis: materiality floor] of Kalshi RFQ volume on KXNCAAFGAME during December bowls AND multi-book NCAAF consensus (n_books >= 4) passes offline stale-opener validation.

4 — Channel 1 live taking (IOC against resting combo books [packet-sourced]) — SHELVE — Core premise (that created combo tickers carry resting YES bids) is still unverified against production [packet-sourced]; live execution also requires write-scoped production Kalshi keys (not read-only recorder keys [packet-sourced]) and violates the measurement-before-capital protocol. Reopens only after a read-only production orderbook observation pass logs >= 100 distinct created MVE combo tickers across >= 5 game days with resting YES bid depth >= $25 clearing Blade 3 net-of-taker-fee bars (>= +2.5c / >= +3.0% ROI [Neon estimate — basis: Module 5 Blade 3 floor]) [Neon estimate — basis: minimum liquidity proof before writing live IOC code], AND Window 1 passes with explicit owner authorization to mint write keys.

5 — Ladder card work beyond the build already running [packet-sourced] — SHELVE — The RUL-20261119 ladder card build is already in flight tonight [packet-sourced]; extra frontend polish steals bandwidth from automated execution and produces zero direct betting P&L while the site remains pre-revenue. Reopens only after (a) the in-flight ladder card PR merges, (b) the Dec 13 RES-11 forward-shadow judgment clears [packet-sourced] (governing badge claims), AND (c) beezy.fyi exits free preview (PRE_LAUNCH=false) so UI work drives paid subscriber revenue toward the +$500/mo combined hurdle [packet-sourced].
