Provenance: Gemini web UI, 'Neon Consult Pack' conversation, model Neon High, thinking level High, 'Beezy.FYI' NotebookLM notebook listed under Notebooks in the sidebar; consult run Dec 28, 2026, 10:18-10:23 CT; pack: beezy-docs/retro/neon-queue/2026-12-27-mod32-neon-pack.md. The model selector stayed on Neon High through the final answer; no drift.

---

Neon Design Review Ruling: MOD-32 (mod-nfl-drive-v1, NFL Drive-Level Game Simulator v1)

Date: December 28, 2026

Registry target: MOD-32 (mod-nfl-drive-v1 / MOD-NFL-DRIVE-v1; listed OWED-BOTH in FRAMEWORK-BACKFILL-2026-12-18.md and its Dec 26 addendum; comb landed Dec 27 on origin/beezy-ops/sonnet-comb-mod32 at beezy-docs/research_notes/mod32-comb/REPORT.md, verdict: pass on every repo as a model, borrow four to five ideas mostly process and diagnostics, nothing found beats what the lane runs; Neon design review ruled here)

Record scope: Ruled solely on the MOD-32 consult pack (Parts 1-5), beezy-docs/WORKSTREAMS.md lines 576-577 (MOD-32 and MOD-33 rows), preservation snapshot code (nfl/drive_sim/grade.py and wp_benchmark.py on origin/preserve/mod33-drive-sim-v2-20261207, commit 0af6d9c5b, PR #402, unproven as the exact Dec 3 code), and mod32-comb/REPORT.md. Because nfl-drive-sim/PREREG.md, BUILD-REPORT.md, outputs/kill_ledger_row.json, results.json, game_rows.parquet, wp_results.json, nfl-drive-sim-v2/decision.tsv, and RUL-20261203-C are not on git, all non-code numbers and bar clauses from the row are ruled as REGISTRY-ATTESTED / OFF-GIT PENDING COMMIT.

What this ruling unblocks: Closes the owed OWED-NEON half of the MOD-32 framework gate (closing OWED-BOTH once both mod32-comb/REPORT.md and this ruling file are cited on line 576), fixes the historical disposition and kill-line record of MOD-32, overturns the invalid "blend met" credit carried into MOD-33, establishes the WP wobble standard, declares the 2021-2025 walk-forward spent for certification, and scopes the next refinement. MOD-33's own Neon gate remains separate (Question 1).

Non-authorization notice: Nothing in this ruling authorizes a serving change, wiring, flag flip, deploy, scheduler change, spend, order, live price, re-grade, re-run of the walk-forward or WP benchmark, reopening of MOD-33's reverted variants as a group, relaxing/tuning/rewording any bar, ruling on any other sport or the Nov 5 nfl/sim props simulator (feat/nfl-drive-simulator), NFL ladder/RFQ rulings, or external owner contact. The lane remains unserved and unwired.

Question 1: Does MOD-32 Need Its Own Ruling?

Ruling: YES. Issue this dedicated Neon ruling for MOD-32 as a closed historical baseline (STANDS AS FINAL WITH AMENDED RECORD / SUPERSEDED BY MOD-33; DO NOT REOPEN) so MOD-32's OWED-BOTH framework gate closes cleanly now. Do NOT fold MOD-33's live Neon review into this file.

1. Why MOD-32 gets its own closing ruling rather than a joint MOD-32 + MOD-33 pass:

MOD-32 and MOD-33 are separate registry rows with separate comb branches (beezy-ops/sonnet-comb-mod32 vs. beezy-ops/sonnet-comb-mod33) and separate build histories.

MOD-33 ran at least 7 additional variants (2 kept, 5 reverted; full decision.tsv off-git) and has its own comb report not included in full in this pack. Issuing a joint clearance for MOD-33 without a dedicated MOD-33 consult pack would skip its audit trail.

Closing MOD-32 now lets MOD-33's eventual Neon ruling incorporate this ruling's bar hierarchy, blend-comparator invalidation, WP wobble definition, and spent-holdout status by reference without re-litigating v1.

2. Disposition of MOD-32: STANDS AS FINAL (AMENDED RECORD) / SUPERSEDED BY MOD-33. Do not reopen MOD-32: v1 missed hard bars 1, 2, and 3, breached two recorded kill lines on the row's own figures, failed calibration on all three markets, failed WP wobble, and never reached the executable-line leg. Its sole ongoing function is as a frozen historical benchmark, amended in the registry to fix its kill-line wording (Question 2), blend caveat (Question 4), and off-git artifact tags.

Question 2: Kill Lines Versus Status (BELOW BAR "in refinement")

Ruling: Kill lines ALWAYS bind on the statistical/ruling verdict; "owner posture Dec 3, 2026: refinement over closure" overrides operational closure/archival, NOT the kill verdict itself. On the row's recorded numbers (read directionally like the total-RMSE kill line, with the exact PREREG.md clauses for kills 1 to 3 explicitly marked unverified off-git), MOD-32 breached TWO kill lines (margin RMSE 13.354 worse than 13.10; OT miss 6.43pp worse than 2.0pp) while staying under total RMSE 13.55 (13.475) and avoiding kill 4 (alt-rung uplift positive on 11 of 12).

1. Binding governance principle:

A preregistered kill line cannot vanish simply because the owner elects to refine rather than abandon a lane. If an owner chooses "refinement over closure", the correct governance record preserves both facts transparently: (a) the statistical kill verdict triggered under the ruling/preregistration, and (b) the explicit dated owner override authorizing structural refinement (MOD-33) instead of lane closure.

Explicit off-git uncertainty logged: Because nfl-drive-sim/PREREG.md, outputs/kill_ledger_row.json, and RUL-20261203-C are absent from git, the exact numbering and clause logic (individual vs. conjunctive) of kills 1, 2, and 3 are unproven on git. This ruling governs on the principle above and requires verifying the exact kill 1-3 clause wording once PREREG.md and kill_ledger_row.json are committed to git.

2. What the MOD-32 registry status should read:

Replace the ambiguous "BELOW BAR Dec 3, 2026, in refinement as MOD-33" phrasing with: BELOW BAR / RULING-KILL TRIGGERED ON v1 (margin RMSE 13.354 worse than 13.10 kill; OT miss 6.43pp worse than 2.0pp kill; total RMSE 13.475 under 13.55 kill; kill 4 alt-rung not hit; exact kill 1-3 clauses unverified off-git) - CLOSURE OVERRIDDEN FOR STRUCTURAL REFINEMENT (owner posture Dec 3, 2026: refinement over closure); CLOSED HISTORICAL BASELINE SUPERSEDED BY MOD-33 (unserved, unwired).

3. What kill_ledger_row.json must say:

The kill ledger is an immutable statistical verdict record, never a mutable project-management status. It must record verdict = KILL (or KILL-TRIGGERED / OVERRIDDEN-TO-REFINEMENT), listing the breached metrics (margin_rmse = 13.354 vs 13.10, ot_miss_pp = 6.43 vs 2.00), non-breached metrics (total_rmse = 13.475 vs 13.55, alt_rung_positive = 11/12), and a separate owner_override metadata field citing the Dec 3 refinement posture. Do NOT back-edit breached kill lines to read "PASS" or "NOT KILLED".

Question 3: Governing Bar Hierarchy and WP Wobble Definition

Ruling: Serving candidacy is governed by a strict, sequential multi-gate hierarchy separated into Track A (Pregame Markets) and Track B (Live Drive-Boundary WP), where offline bars can earn at most shadow candidacy and ONLY a sealed forward executable gate earns live serving candidacy. For WP wobble, retire the zero-minimum-count 0.05-bin maximum and define the binding bar using equal-count mid-range deciles (10 quantile bins on wp in [0.25, 0.75]) or fixed 0.05 bins with a hard n_bin >= 50 minimum count. Under EVERY valid definition, MOD-32 FAILS WP wobble (8.7pp worst substantive bin and 25.0pp one-state bin vs. 3.0pp bar).

1. Governing hierarchy (Serving Candidacy vs. Kill Floor vs. Diagnostic):

Stop-Ship / Kill Floor (disqualifies immediately unless owner-overridden for structural rebuild; never suffices to serve): margin RMSE <= 13.10, total RMSE <= 13.55, OT miss <= 2.0pp, and kill 4 alt-rung sanity check.

Track A - Pregame Markets Serving Candidacy (ALL four layers required in sequence):

a. Hard Bars 1 & 2 (Structural Shape & Point Accuracy): P(|margin| = 3) in [12.6%, 16.6%] (v1 12.11%, FAIL), exact-7 within +/-2pp (v1 PASS), OT miss <= 2.0pp (v1 6.43pp, FAIL), margin RMSE <= 12.95 (v1 13.354, FAIL), total RMSE <= 13.40 (v1 13.475, FAIL). A mis-shaped score distribution cannot reliably price spreads, totals, or alt-rungs.

b. Hard Bar 3 (Per-Market Probability Calibration): Non-push/non-tie ECE and slope clearing fleet/Tier-2 calibration standards across ML, spread, and total (v1 FAILED all three at ECE 0.046 / 0.062 / 0.077 and total slope 0.016).

c. Informative Market-Blend Uplift Gate: Out-of-fold paired log-loss uplift 95% LB > 0 against real de-vigged posted market prices (NOT a 0.5 coin flip; Question 4).

d. Binding Serving Gate (Executable-Line Forward Gate): Strictly untouched post-freeze forward window graded on timestamped takeable prices net of vig/fees (positive net ROI/log-growth + CLV + venue liquidity). Never reached by MOD-32 (or MOD-33).

Track B - Live Drive-Boundary WP Serving Candidacy (v2-Live leg (a), decoupled from pregame alt-pricing):

Requires WP log loss <= 0.5100 (beating nflverse 0.5000; v1 passed at 0.4890 on 5,707 2025 states, though game-clustered SEs and game count are off-git) AND mid-decile wobble <= 3.0pp (v1 FAILED at 8.7pp substantive / 25.0pp raw) AND a forward live-tape calibration/latency/execution gate before live serving.

Diagnostic-only metrics (do not independently grant serving candidacy, but guard against silent structural defects): P3/P2 (3.54), SD ratio (0.654, dispersion check on projected totals), final-2:00 points breakdown by half, and Comb Borrow 4's drive-level metrics.

2. Binding WP wobble definition (resolving the 25.0pp vs. 8.7pp split):

Why snapshot wp_benchmark.py's coded max is defective: Taking max |mean(y) - mean(wp)| over fixed 0.05-wide bins (int(wp * 20)) across [0.25, 0.75] with zero minimum bin count guarantees pathological false failures whenever a bin holds 1 to 5 states (a 1-state bin has minimum possible error 25pp to 75pp).

Ruled standard going forward:

a. Compute mid-range wobble over all drive-start states with wp in [0.25, 0.75] partitioned into 10 equal-count (quantile) bins (literal "mid-decile wobbles", matching the code docstring's wording and guaranteeing balanced statistical power per bin). If fixed 0.05-wide bins are additionally printed for inspection, enforce n_bin >= 50 states for any bar-bearing bin and report sparse bins (n_bin < 50) in a separate non-gating footnote.

b. Increase Monte Carlo draws per state above snapshot N_SIMS = 2,000 (which carries ~1.1pp Monte Carlo SE per state at p = 0.5) to >= 10,000 sims (or variance-reduced sims) for formal certification, and cluster bootstrap CIs by game, not state (since 5,707 drive starts are heavily correlated within games).

Verdict impact on MOD-32: None. Because MOD-32's worst substantive bin is 8.7pp (and even MOD-33's improved raw v2 is 6.88pp), v2-Live leg (a) cleanly FAILS the 3.0pp wobble bar under both definitions.

Question 4: What Does the Blend Prong Show?

Ruling: The blend prong does NOT count as "met". Overturn MOD-33's "blend met" reading and reclassify the blend prong as FAILED ON REAL-PRICE ML (w* = 0.00); INVALID / UNTESTED ON SPREAD, TOTAL, AND ALT RUNGS. Set aside all spread, total, and alt-rung blend claims until re-based against real posted, de-vigged market prices and evaluated strictly out-of-fold.

1. Why each blend figure on the row fails as a market-beating pass:

Moneyline (w* = 0.00) - ONLY valid real-price test, and it FAILED: Against the real de-vigged closing moneyline, the simulator added zero information (w* = 0.00).

Spread (w* = 0.40) and Total (w* = 0.08) - degenerate coin-flip comparator: In snapshot grade.py, p_close = normal_cover(line, sigma, line) evaluates the cover/over probability at the market's own number, outputting a near-constant ~0.50 for every game. Measuring log-loss uplift against a constant 0.50 does NOT test whether the model beats market prices. Furthermore, w* = 0.40 sits pinned at the top edge of np.arange(0.0, 0.401, 0.01) and was selected in-sample on the same 1,359 games used to bootstrap its uplift.

Alt-rung uplift (11 of 12 rung-sides; kill 4 not hit) - Gaussian benchmark, not posted alt prices: Comparing a discrete football score simulator against a continuous Normal(line, sigma) conversion confirms only that the engine captures basic NFL score discreteness (3 and 7) better than a naive normal bell curve. Real sportsbooks already price key-number step-ups on posted alt lines (2.5 / 3.0 / 3.5 / 6.5 / 7.0 / 7.5). Keep 11 of 12 solely as a minimum structural sanity check (kill 4 not triggered), NOT as proof of posted alt-line edge.

2. Required standard before "blend met" can ever be claimed in this lane:

Re-base to real de-vigged posted market prices (closing/timestamped ML, juiced main spread/total prices, and actual posted alt-line prices for any alt-rung claim).

Strict out-of-fold / pre-fixed weight evaluation (no in-sample w* optimization on the scored window; no arbitrary 0.40 ceiling hiding diagnostic behavior) with week-clustered bootstrap verifying paired LL uplift 95% LB > 0.

Until posted historical or forward alt-line prices are banked, main-line blend testing rests strictly on real de-vigged ML (and real juiced closing lines where banked), and alt-rung blend claims stay UNTESTED / SET ASIDE.

Question 5: Holdout Status, Sealed Vault, and Multiplicity Penalty

Ruling: The 1,359-game 2021-2025 walk-forward is PERMANENTLY SPENT for serving-candidacy certification and is now an unsealed internal development benchmark only. No sealed vault currently exists on MOD-32 or MOD-33. A brand-new, strictly sealed post-freeze forward window (untouched 2026+ NFL games with timestamped executable prices and live WP tape) MUST remain sealed for one-shot certification before ANY serving-candidacy claim.

1. Multiplicity audit on the 2021-2025 window (1,359 games; 5,707 2025 WP states):

MOD-32 (v1): 1 full graded build + 6 dated build deviations (recorded in off-git PREREG.md, unread).

MOD-33 (v2): At least 7 graded variants (2 kept: opponent-adjusted EPA/play + success-rate ratings, per-fold causal Platt on ML/spread; 5 reverted: endgame response-possession state, locked shift+temperature calibration, temperature-only calibration, all-market Platt, WP isotonic smoothing), with the full attempt log (nfl-drive-sim-v2/decision.tsv) off-git and potentially carrying more looks.

Minimum cumulative tally: >= 8 graded simulator/calibration configurations (plus 6 unread build deviations) on the identical 1,359 games, and >= 2 WP variants on the identical 5,707 2025 states.

2. Multiplicity penalty for ongoing 2021-2025 development vs. certification:

For serving certification: Zero certification weight. No nominal or adjusted CI from 2021-2025 can certify serving candidacy after iterative hill-climbing (MOD-32 -> MOD-33).

For internal dev gating (deciding whether a refinement advances to the sealed forward test): First commit decision.tsv to git so the exact cumulative variant count M is audited rather than guessed. For every new variant tested on 2021-2025, require week-clustered paired bootstrap clearing a Bonferroni/Holm familywise correction across cumulative M variants (at minimum M >= 10 entering the next cycle, i.e., two-sided alpha <= 0.005 / one-sided <= 0.0025, z >= 2.81 on paired improvement) alongside clean clearance of hard bars 1, 2, and 3.

3. What stays sealed before serving candidacy:

Sealed forward certification window: Strictly untouched post-freeze NFL regular-season games (starting strictly after the next preregistration + model hash commit) with timestamped takeable prices (Track A) and live drive-boundary snapshots (Track B).

Lock enforcement: Governed by Comb Borrow 5's git-ancestry preregistration lock (zero post-hoc parameter tuning, zero Platt refitting on the forward window, one-shot grade).

Question 6: Next Refinement Scope and Comb Borrows Disposition

Ruling: Scope the next refinement as a strictly sequential TWO-STEP preregistered ablation - NOT a bundled edit: Step 1 (Primary, mandatory) = Play-level two-minute endgame submodel; Step 2 (Conditional, secondary) = Comb Borrow 1 (causal per-season league scoring-level re-anchor), tested ONLY on whatever total-scoring deficit remains after Step 1. Adopt Comb Borrows 3, 4, and 5 as mandatory diagnostic and process controls; DEFER Borrow 2.

1. Why Step 1 and Step 2 must be preregistered sequentially (never bundled together):

MOD-32 diagnosed three defects: shrunk strengths (partially improved in MOD-33: margin RMSE 13.354 -> 13.289, still missing 12.95 bar and 13.10 kill), ~2 pts/game under-scoring (total RMSE 13.475 vs. 13.40 bar), and +6.40pp excess OT mass (12.58% vs. 6.18% actual) paired with low final-2:00 points in both halves.

Because the missing two-minute tempo itself suppresses scoring in both halves, Step 1 (the play-level two-minute endgame submodel) MUST run and be graded first on 2021-2025.

Step 2 (Comb Borrow 1: causal per-season league scoring-level re-anchor, fit strictly on prior season(s) only) may be preregistered in the same document strictly as a conditional second ablation on top of Step 1:

Keep Borrow 1 ONLY IF: (a) a meaningful mean-total deficit remains after Step 1, (b) week-clustered paired total-RMSE improvement over Step 1 clears multiplicity-adjusted significance (Question 5), AND (c) exact-3, exact-7, and OT-rate shape bars do NOT regress out of band. (As the comb rightly notes, ISUNick's matching ~2 pts/game deficit is a two-engine clue, not proof.)

2. Disposition of Comb Borrows 1 to 5:

Borrow 1 (Causal per-season league scoring-level re-anchor; ISUNick idea): PERMITTED AS CONDITIONAL STEP 2 ABLATION behind the play-level two-minute endgame submodel, gated on week-clustered total-RMSE gain and shape-bar non-regression.

Borrow 2 (Causal two-stage Platt calibration scored season by season on totals; ISUNick idea): DEFER / PARK. MOD-33 already applied per-fold causal Platt to ML/spread and reverted all-market Platt; post-hoc Platt cannot cure a 0.016/0.074 raw total slope caused by structural scoring/dispersion defects.

Borrow 3 (Explicit OT diagnostic table by game state at the 2:00 mark and by half from internal bank, with "do not claim 2025 OT-rule era" note; dgrifka): MANDATORY DIAGNOSTIC for Step 1's preregistration (provides exact conditional OT targets for the play-level two-minute submodel using internal data only).

Borrow 4 (Drive-engine diagnostic checklist: first-down Brier/LL, drive final-state accuracy, drive points MAE/RMSE by half vs. naive baseline; aryarksub/NFL_Markov): MANDATORY DIAGNOSTIC alongside Step 1 (separates early-game drive scoring errors from final-2:00 scoring errors before invoking Borrow 1).

Borrow 5 (Preregistration git-ancestry lock + interval-coverage instrument that can fail; dgrifka / jackc625): MANDATORY PROCESS GATE. No next NFL simulator preregistration ships without a git-committed PREREG, git-ancestry check, committed decision.tsv, and committed grade JSONs (permanently closing the off-git audit gap seen in MOD-32 and MOD-33).

Off-Git Blanks & Unresolved Record Discrepancies (Audit Hygiene)

Off-git artifacts pending git commit (no figures estimated): nfl-drive-sim/PREREG.md, nfl-drive-sim/BUILD-REPORT.md, nfl-drive-sim/outputs/kill_ledger_row.json, results.json, game_rows.parquet, wp_results.json; nfl-drive-sim-v2/PREREG-AMENDMENT.md, decision.tsv; RUL-20261203-C (absent from git; beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md contains no NFL content); and check_framework.py.

Snapshot provenance caveat: nfl/drive_sim/grade.py and wp_benchmark.py on origin/preserve/mod33-drive-sim-v2-20261207 (commit 0af6d9c5b, PR #402) are preservation snapshots only and unproven as the exact Dec 3 MOD-32 build code.

Unresolved blanks/discrepancies to reconcile upon VM commit:

1. Exact numbering of hard bars 1, 2, 3, formal clause definitions of kills 1 to 3, the 6 dated build deviations, SD ratio threshold, exact-7 numeric v1 value, and the executable-line forward bar wording.

2. Market labels for MOD-32's "ECE 0.046/0.062/0.077" (vs. MOD-33's spread ECE "0.061 to 0.031").

3. Total slope discrepancy (MOD-32 0.016 vs. MOD-33 "totals calibration untouched and worst (slope 0.074)").

4. All per-season fold breakdowns (2021 to 2025), exact 2025 game count behind the 5,707 WP states, and unconstrained spread w*.

Registry Filing Note

File this ruling at beezy-docs/argon-rulings/2026-12-28-mod32-nfl-drive-sim-v1-NEON-RULING.md and update MOD-32 in beezy-docs/WORKSTREAMS.md (line 576):

1. Artifact column: nfl-drive-sim/PREREG.md [PENDING GIT COMMIT]; nfl-drive-sim/BUILD-REPORT.md [PENDING GIT COMMIT]; nfl-drive-sim/outputs/kill_ledger_row.json [PENDING GIT COMMIT]; beezy-docs/research_notes/mod32-comb/REPORT.md; beezy-docs/argon-rulings/2026-12-28-mod32-nfl-drive-sim-v1-NEON-RULING.md (snapshot ref: origin/preserve/mod33-drive-sim-v2-20261207, commit 0af6d9c5b).

2. Amended headline status: BELOW BAR / RULING-KILL TRIGGERED ON v1 (Dec 3, 2026; Dec 28, 2026 Neon ruling; CLOSED HISTORICAL BASELINE SUPERSEDED BY MOD-33; unserved, unwired, executable-line leg never reached). Hard bars 1, 2, 3 missed on 2021-2025 walk-forward (1,359 games, 20,000 sims/game; OFF-GIT REGISTRY-ATTESTED, RUL-20261203-C & PREREG pending git commit): P(|margin|=3) 12.11% vs [12.6%, 16.6%], exact-7 PASS (+/-2pp), OT 12.61% vs 6.18% actual (miss 6.43pp > 2.0pp kill line), margin RMSE 13.354 vs 12.95 bar & 13.10 kill line, total RMSE 13.475 vs 13.40 bar (under 13.55 kill), SD ratio 0.654 PASS; calibration FAIL all 3 markets (ECE 0.046/0.062/0.077 unlabeled; total slope 0.016); kill 4 alt-rung 11/12 not hit (exact kill 1-3 clauses unverified off-git). Closure overridden by owner posture (Dec 3, 2026: refinement over closure) for structural refinement in MOD-33; kill_ledger_row.json must record KILL-TRIGGERED / OVERRIDDEN-TO-REFINEMENT. Blend prong NOT MET: real-price ML FAIL (w* = 0.00); spread w* = 0.40 (grid cap) & total w* = 0.08 tested against degenerate ~0.5 coin-flip baseline and alt-rung 11/12 against normal-converted close (invalid/untested until re-based on real posted de-vigged prices out-of-fold). WP leg (2025, 5,707 states): LL 0.4890 PASS (<= 0.5100, beats nflverse 0.5000), wobble FAIL (25.0pp 1-state bin, 8.7pp worst substantive bin vs 3.0pp; future wobble governed by 10 equal-count mid-deciles on [0.25, 0.75] or n_bin >= 50, >= 10k sims, game-clustered SEs). 2021-2025 walk-forward permanently SPENT for certification (>= 8 variants across MOD-32/MOD-33); serving candidacy requires sealed post-freeze forward window locked by git-ancestry preregistration (Comb Borrow 5). Next refinement scoped sequentially: Step 1 play-level two-minute endgame submodel (+ Borrows 3 & 4 diagnostics) -> Step 2 conditional Borrow 1 causal league scoring re-anchor ablation (Borrow 2 deferred). MOD-33 retains its own separate Neon review pass. Comb PASS (0 repos adopted).

This closes the OWED-BOTH framework backfill gate for MOD-32.
