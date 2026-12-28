Provenance: Gemini web UI, 'Neon Consult Pack' conversation, model Neon High, thinking level High, 'Beezy.FYI' NotebookLM notebook attached; consult run Dec 28, 2026, 01:16-01:20 CT; pack: beezy-docs/retro/neon-queue/2026-12-27-mod23-neon-pack.md (branch beezy-ops/sonnet-neon-pack-mod23). Fidelity note: the Q3 replacement-sentence tail and the Q6 item-4 tail were truncated in the Gemini page rendering; the operative substance of both is present in the text below and the truncations are flagged inline where they occur.

---

Neon Design Review Ruling: MOD-23 (mod-cbb-props-v1)
Date: December 27, 2026
Registry target: MOD-23 (mod-cbb-props-v1; Neon half of the framework gate)
Non-authorization notice: This ruling completes the owed Neon design review for MOD-23 only. Nothing in this ruling authorizes live or shadow wiring, weight changes, deploys, new model builds, external code adoption, or orders of any kind.

Q1. Governing Bar and Replacement for the Kalshi Forward Gate
Ruling: The standing Tier 2 bar from RUL-20261201-models-wiring-calibration (option (b)) governs CBB props offline, augmented with a per-line-band bias cap. The missing Kalshi forward gate is NOT waived; it is replaced by a two-stage non-Kalshi forward gate matched to the actual CBB execution surface.
1. Governing offline Tier 2 bar (replaces the undocumented 0.85 / 1.25pp build-report numbers):
- Minimum sample: n ≥ 2,000 graded lines.
- Calibration: ECE < 0.030, calibration slope in [0.80, 1.15], and overall absolute level bias |p̄_model − ȳ| ≤ 1.5pp (0.015).
- Line-height band guardrail (mandatory addition): Absolute level bias ≤ 3.0pp inside every pre-specified line-height band (prevents pooled cancellation from masking monotonic high-line bias — e.g. v1 rebounds +4.25pp above 8.5 or MOD-26's +2.76pp above 6.5).
- Blend uplift: Bootstrap lower bound > 0 on paired log-loss uplift across w ∈ [0.15, 0.40].
- Scope rule: Report all metrics on both all-rungs and main-line (all and K >= 3) scopes.
Why option (b) over option (a): No CBB-specific bar document exists on git to justify inventing a separate 0.85 / 1.25pp regime. Harmonizing to the program-wide Tier 2 bar preserves governance consistency without altering any v1 outcome on the record: points main-line slope (0.797) misses both 0.85 and 0.80; v1 rebounds pooled bias (+2.56pp) misses both 1.25pp and 1.50pp; and MOD-25 rebounds R3 (+1.51pp) still fails ≤ 1.50pp.
2. Replacement for the Kalshi forward gate (since no Kalshi CBB prop series exists):
Stage 1 (Shadow probability source, no live execution): No venue CLV gate is required to hold shadow-only status, provided the candidate passes the offline Tier 2 bar above on a forward, untouched 2026-27 slate (n ≥ 2,000 graded lines across ≥ 14 game-days against the BestBook / POWER-devig consensus close, meeting the offline bar above).
Stage 2 (Graduation to any live or executable use on sportsbooks or exchanges): Because Kalshi has no CBB prop series, the replacement gate is: ≥ 14 verified forward shadow slates (≥ 150 triggered bets) graded against live, timestamp-aligned executable open-to-close snapshots on the target venue, with:
a. Mean two-sided closing consensus CLV ≥ +1.5c (95% date-clustered LB > 0).
b. Positive expected ROI at actual posted two-way prices (never synthetic consensus +1c).
c. Strict DNP-void parity: Bets on players with minutes == 0 must be graded as voids (0% return) whenever the target venue voids DNPs, never as winning Unders.
Until a target execution venue is named and clears Stage 2, no CBB prop model may graduate beyond shadow.

Q2. Points Status ("PASS Tier-2 blend-only, shadow") and the Main-Line Slope Defect
Ruling: DOWNGRADE slightly to "PASS Tier-2 blend-only, shadow (PROVISIONAL pending 2026-27 untouched forward confirmation)". The points main-line slope 0.797 is classified as a non-blocking range-restriction artifact rather than a build defect, subject to a binding Main K >= 3 slope floor on 2026-27.
Which scope carries the status: The all-rungs population (n = 64,013, slope 0.977, ECE 0.0116, bias +1.11pp, blend uplift LB > 0 across [0.15, 0.40]) carries the structural calibration verdict. A full-PMF prop model must be judged for slope across the full rung population, not only at the main line.
Why 0.797 on all main lines is not a blocking build defect: Per MOD-25's diagnostic, 80% of calibrated main-line points probabilities sit inside [0.46, 0.51] (a 5pp range around 0.50). Logistic calibration slope estimated over a 5pp predictor spread suffers severe range-restriction instability (as shown by the per-fold main-line slopes 1.377 / 0.530 / 0.642). Crucially, when restricted to liquid multi-book main lines (Main K >= 3, n = 29,859), the slope recovers to 0.898 (cleanly inside [0.80, 1.15]) with ECE 0.0076 and bias +0.36pp. The sub-0.80 pull lives inside the thin K < 3 main-line subset (n = 9,317).
Binding conditions on this provisional pass:
1. No live or executable claim: Standalone paired gain is -0.0006 (LB -0.0013), blend uplift is thin (+0.0003 to +0.0005 LL), 2024-25 all-rungs paired gain is negative (-0.0027), and over-side executable ROI is -1.6%. This is a low-priority shadow blend source only.
2. 2026-27 forward condition: On untouched 2026-27 data, both all-rungs slope and Main K >= 3 slope must land inside [0.80, 1.15]. Any future live use must exclude K < 3 thin main lines.

Q3. Level-Bias Kill Criterion for Rebounds (Given Consensus Bias of +4.77pp)
Ruling: YES, the level-bias bar is a valid kill criterion for v1 rebounds, and the v1 KILL stands. Amend the row's inaccurate "in every fold" wording without reopening the kill, and enforce a mandatory DNP-parity split on all future CBB prop grading.
Why the consensus's +4.77pp bias does NOT rescue v1 rebounds:
1. Monotonic line-height bias is a real model defect, not a DNP artifact: In v1 rebounds, over-prediction rises monotonically with line height (+2.33pp at <= 4.5, +2.96pp at 4.5-6.5, +4.14pp at 6.5-8.5, +4.25pp above 8.5). High-rebound starters (> 8.5 lines) do not have higher DNP rates than low-line bench players; that monotonic climb proves a genuine level/dispersion defect.
2. Executable confirmation: A +2.56pp to +4.25pp Over bias causes the model to fire systematically negative-EV Overs (-2.5% ROI, z = -1.95 in the over-only read; -4.0% on Overs in the two-sided backtest).
3. The DNP-zero label trap (why the +4.77pp consensus bias and +11.5% under ROI are contaminated): Sportsbook consensus lines price player props conditional on playing (DNPs void). Grading realized outcomes with DNPs scored as 0 automatically creates a large artificial positive bias in the consensus (+4.77pp) and creates phantom Under profits (+11.5% in the two-sided re-grade) on bets that real sportsbooks void. Worse, because the v1 model includes an explicit trailing DNP zero-mass while the sportsbook consensus excludes DNPs by contract, the model's +0.0041 log-loss gain over consensus may be a settlement-rule mismatch rather than rebounding skill (addressed by the Q7 audit).
Required amendment to row wording (factual correction only): Strike "fails the 1.25pp bar in every fold" and replace with: "fails the bias bar on every pooled scope (+2.56pp all-rungs, +2.76pp main, +3.31pp main K>=3) and every line-height band (+2.33pp to +4.25pp), with one of three folds inside the bar (+0.69pp in 2024-25)." [The page view truncated the tail of this quoted replacement sentence in the rendering; the substance above is as shown in the ruling.]
Standing rule for all future CBB prop grading: Every future grade must report played-only (minutes > 0, conditioning the model on playing: P(over | play)) as the primary sportsbook-parity metric, alongside unconditional (DNP-as-zero) only if targeting a venue that settles DNPs as losses.

Q4. Disposition Relative to MOD-25 and MOD-26
(a) Separate reviews, NOT a combined lineage pass: This Neon design review covers MOD-23 only. It does not review or clear MOD-25 or MOD-26. Neither successor row has completed its comb half (both remain OWED-BOTH), and their code and metrics.json artifacts were not inspected in this pack. Moreover, MOD-26 V3a carries visible red flags even in its summary (main-line slope 1.165 breaching the 1.15 ceiling, main K >= 3 bias +1.66pp breaching the 1.50pp Tier-2 bar, high-line > 6.5 bias +2.76pp, and repeated testing on spent folds). When ready, MOD-25 and MOD-26 may be submitted together in a single consolidated follow-up consult pack (after their comb pass or exemption, with code, metrics.json and the Q7 DNP-conditioned audit included).
(b) Status of "rebounds artifacts not to be consumed":
For v1 rebounds artifacts: PERMANENTLY RETIRED (not to be consumed).
For MOD-26 V3a rebounds artifacts: Also DO NOT CONSUME yet, governed by the MOD-26 row, which remains blocked until MOD-26 passes its own comb + Neon review and clears the untouched 2026-27 forward confirmation under Q5 and Q6.
Row pointer amendment for MOD-23: Add explicit lineage pointers on the MOD-23 row referencing MOD-25 (rebounds R3 KILL; points slope declared structural) and MOD-26 (rebounds V3a, pending its own comb/Neon review and 2026-27 forward confirmation), replacing the stale "named v2 repair" phrasing.

Q5. Multiplicity Across v1, v2, and v3 on the Same Three Folds
Ruling: YES, a hard multiplicity penalty applies. The 2023-24 through 2025-26 folds are now SPENT as certification data.
Diagnosis: Across MOD-23 (v1: A/B per stat, 6 blend weights, 3 scopes, 1 slice), MOD-25 (v2: R0, R1, R2, R3 on rebounds + points Platt split), and MOD-26 (v3: V3a graded, V3b/V3c screened), at least 7 sequential rebounds configurations have been evaluated on the exact same three seasons (2023-24, 2024-25, 2025-26) specifically to push the test-set bias metric below the bar (+2.56pp -> +1.51pp -> +1.03pp). Because this is adaptive, outcome-guided iteration rather than independent parallel tests, nominal p-values / lower bounds on these folds are overstated.
Concrete multiplicity rule:
1. v1: No retroactive penalty needed to maintain v1's dispositions (rebounds is already KILLED; points is a provisional blend-only pass).
2. Any claim resting on the reused 2023-24..2025-26 folds (including MOD-26 V3a):
- Maximum allowable status on spent folds: DEV-PROVISIONAL CANDIDATE only (never a certified Tier-2 pass).
- Paired log-loss candidacy hurdle (Holm-Bonferroni across M = 7 lineage variants): Any paired LL gain claimed on the spent folds must clear z ≥ 2.70 (two-sided α = 0.05 / 7 ≈ 0.007) on the played-only (minutes > 0) population just to qualify as a candidate for 2026-27 forward testing.
- Calibration certification: Zero calibration-bar passes (bias <= 1.5pp, slope in [0.80, 1.15], line-band bias <= 3.0pp) are certifiable on the spent folds. Full certification transfers 100% to the untouched 2026-27 season.

Q6. Sealed Holdout (2026-27), Freeze Event, and Hashed Scorecard
Ruling: YES. The 2026-27 season MUST remain strictly sealed (zero grading, zero peeking, zero tuning) until a candidate is frozen under the freeze event below.
Required freeze event (all four items must land before a single 2026-27 row is scored):
1. Frozen git commit: Exact commit SHA on main containing the model code, feature pipeline, calibration logic, and fixed hyperparameters for every candidate entered.
2. Hashed pre-registered scorecard (SCORECARD.json + SHA-256 digest logged in WORKSTREAMS.md): Adopting Comb Borrow 1 as a hard gate, lock in advance:
- Exact candidate IDs entered (e.g. points Model B; MOD-26 rebounds V3a or its post-Q7 challenger).
- The Q1 Tier-2 bar on both played-only (minutes > 0) (primary) and unconditional frames, including per-line-band bias <= 3.0pp and Main K >= 3 slope [0.80, 1.15].
- Minimum sample (n ≥ 2,000 graded lines across ≥ 14 game-days, or full regular season if fewer priced rows exist).
- Binary PASS / KILL rules with zero post-hoc re-slicing.
3. Verified DNP-parity grader: Confirmed on the spent 2023-24..2025-26 folds before unsealing 2026-27, proving it correctly splits minutes > 0 vs minutes == 0 rows and zero push/missing-row ambiguity.
4. One-shot opening discipline: Open 2026-27 once for the frozen candidate slate after the 2026-27 regular season has settled (with n ≥ 2,000 lines and the date locked inside the hashed scorecard before opening). Once opened, 2026-27 becomes the certification season; no re-freezing / re-opening after peeking.

Q7. What This Ruling Unblocks and the Single Next Step to Queue
What this ruling unblocks: Satisfies the Neon design review half of MOD-23. Once the registry row (WORKSTREAMS.md) is updated with (1) this ruling file path in beezy-docs/argon-rulings/, (2) the comb note from branch beezy-ops/sonnet-comb-mod23, (3) the Q3 wording amendment ("in every fold" corrected), and (4) the Q4 lineage pointers to MOD-25 and MOD-26, MOD-23 can move cleanly to OK.
Next step queued: Option (d) — One cheap, read-only DNP-Conditioned Audit on the spent 2023-24..2025-26 folds:
1. Step 1 (Run first; read-only on spent folds; zero 2026-27 touch): Re-grade the existing saved predictions for MOD-23 points and MOD-25 / MOD-26 rebounds restricted strictly to played games (minutes > 0) using conditional P(over | play) against the POWER-devig consensus close (with the same date-clustered SEs and line-height bands).
Why this beats (a), (b), and (c) as Step 1: Right now, we do not know whether rebounds' +0.0041 / +0.0055 paired LL gain over consensus is real rebounding skill or a DNP-zero label artifact caused by comparing a DNP-aware model to a DNP-voiding consensus.
2. Decision branch immediately after Step 1:
- If rebounds minutes > 0 paired LL gain fails the Q5 z ≥ 2.70 bar (or turns negative): The rebounds edge was a DNP-label artifact. Take Option (a) / park CBB props (track points only if worth tracking on 2026-27, and keep zero-cost forward BestBook capture running for assists/threes).
- If rebounds minutes > 0 paired LL gain clears z ≥ 2.70 AND high-line bias (> 6.5 / > 8.5) persists: Queue Option (c) (Comb Borrow 5: walk-forward variance law Var = a · μ^c) as a single scoped challenger inside the MOD-26 lineage before freezing the 2026-27 scorecard. Settling test (harmonized to Q1): high-line bias (> 8.5 and > 6.5) drops inside <= 1.50pp pooled and <= 3.0pp per fold on minutes > 0 without degrading paired LL; otherwise kill the variance-law challenger immediately.
- If rebounds minutes > 0 clears z ≥ 2.70 AND high-line bias disappears once DNPs are removed: Skip Borrow 5, complete the consolidated MOD-25 / MOD-26 review pack, lock the Q6 hashed scorecard, and proceed directly to Option (a) (one-shot 2026-27 forward confirmation).
3. Explicitly NOT queued (Comb Borrow Triage):
- Option (b) / Borrow 3 (points slope decomposition): REJECTED as next step. With points blend uplift at +0.0003 to +0.0005 LL, Main K >= 3 slope already at 0.898, range-restriction explaining the 0.797 all-main reading, and no Kalshi CBB prop market, decomposing points slope has negative expected engineering value.
- Borrow 1 (hashed scorecard): ADOPTED (mandatory under Q6).
- Borrow 2 (full PMF log score / CRPS): OPTIONAL diagnostic inside Step 1; not a gate blocker.
- Borrow 4 (shared minutes draw) & Borrow 6 (append-only ledger): DEFERRED until assists/threes banks or a forward shadow feed exists.

---

ERRATUM Dec 28, 2026 (appended per the consolidated MOD-25 / MOD-26 Neon ruling, beezy-docs/argon-rulings/2026-12-28-mod25-mod26-cbb-props-NEON-RULING.md, Q4(a) and Q4(c); source: the DNP-conditioned audit, beezy-docs/CBB-DNP-CONDITIONED-AUDIT-2026-12-28.md). The original ruling text above is unchanged; this block corrects its DNP framing and one freeze item.

Corrected framing:
1. All historical v1, v2, and v3 graded close frames were 100% played-only (minutes > 0) by construction: the upstream feature join ran from box-score outcomes, excluding all 497 rebounds (1.04%) and 729 points (1.11%) priced DNP rows before calibration and grading. The DNP-zero framing in this ruling's Q3 (and the premise behind the Q7 audit) does not describe these frames; the audit proved the population by exact replication of the published grades.
2. The +4.77pp consensus bias on those frames is not a DNP-voiding artifact; it is a played-but-short-minutes effect: consensus bias +48.98pp at under 10 minutes, +34.12pp at 10-20 minutes, +20.28pp at 20-25 minutes, and -0.20pp (unbiased) at 25+ minutes, where the v1 model reads -2.36pp. Played-but-short games are not voided by sportsbooks.
3. Rebounds' paired log-loss edge over consensus is real predictive content on this frame, driven substantially by superior low-minutes-tail pricing (legitimate non-voided probability skill, though harder to monetize at posted retail prices). The standing played-only rule (Q3) stands as written and is operationally stricter on forward data, where pre-tip predictions will exist for players who later register minutes == 0.

Q6 item 3 replacement (per the consolidated ruling's Q4(c); this wording replaces the original Q6 item 3 for the 2026-27 freeze):
"3. Forward DNP-parity and population-alignment verification: Before unsealing 2026-27, confirm on a dry-run schema check (zero 2026-27 outcome peeking) that (i) the forward pre-tip pipeline emits predictions for all priced players without dropping on future outcomes, and (ii) the forward grader explicitly separates minutes > 0 (primary sportsbook-parity certification population, matching the historical graded frames) from minutes == 0 (DNP rows logged separately as void-rate telemetry and excluded from primary LL, bias, and calibration grading), with exact push and missing-outcome accounting."
Freeze addition from the same ruling: SCORECARD.json locks saved p on minutes > 0 as the primary scored probability and requires the minutes < 20 vs minutes >= 20 diagnostic breakdown.
