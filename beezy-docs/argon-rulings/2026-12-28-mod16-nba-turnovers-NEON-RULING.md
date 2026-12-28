Provenance: Gemini web UI, 'Neon Consult Pack' conversation, model Neon High, thinking level High, 'Beezy.FYI' NotebookLM notebook attached (listed under Notebooks in the sidebar, used via @Gemini Notebook); consult run Dec 28, 2026, 01:55-01:59 CT; pack: beezy-docs/retro/neon-queue/2026-12-27-mod16-neon-pack.md.

---

Neon Design Review Ruling: MOD-16 (mod-tov-v1, NBA Player Turnovers)

Date: December 28, 2026

Registry target: MOD-16 (mod-tov-v1 / MOD-TOV-v1; FRAMEWORK-BACKFILL-2026-12-18.md line 48; comb landed Dec 27 on beezy-ops/sonnet-comb-mod16, Neon half ruled here)

Non-authorization notice: This ruling closes the owed Neon design review half for MOD-16. Nothing in this ruling authorizes a serving change, weight change, flag flip, deploy, scheduler change, new capture pipeline, new build, re-grade, or order. MOD-16 remains unserved, unwired, and frozen for live or priced use.

Question 1: Which Ruling Governs Turnovers Work (Nov 24 Freeze vs. Dec 1 BestBook-Scope Rule)?

Ruling: Reconciled explicitly ([REVISED / RECONCILED: RUL-20261201-C Market 15 liquidity premise failed empirical verification]). RUL-20261201-C authorized the completed Dec 2 offline build as historical work, but the Nov 24 freeze (RUL-20261124 section (f)) RE-BINDS operationally going forward, and the venue-probe unlock condition remains mandatory for any use beyond offline research.

1. Why the two rulings collided (documented on the record):

RUL-20261124 section (f) placed NBA turnovers under "DO NOT BUILD NOW", explicitly blocking modeling for markets with no observed betting venues behind a hard gate requiring a 7-day Venue Availability Probe and Luc's explicit unlock decision. RUL-20261127 directed killing the probe cleanly on Dec 3 if still unposted.

RUL-20261201-C (Market 15, Dec 1) authorized MOD-TOV-v1 ("BINDING FOR IMMEDIATE EXECUTION") without flagging the Nov 24 freeze, resting explicitly on Section 2.4's factual premise that BestBook carries "liquid 27-book panels" on NBA turnovers.

Empirical refutation of the Dec 1 premise: BACKTEST-PREP-2026-12-02.md, OPS-39, and OPS-193 establish that no historical turnover price source exists in BettingPros or Kalshi, and the BestBook tape holds only ~114 total lines (Dec 2026). All four banked game nights of the MOD-04 venue probe on git (Nov 25, 27, 28, 29; Nov 26 was Thanksgiving) recorded zero venues posting across ProphetX (835 NBA markets, 0 turnovers), Kalshi, Novig, and seven recreational books (852 rows across 10 stats, 0 turnovers).

2. Operational disposition of MOD-16 and the freeze:

The Dec 2 MOD-16 build stands as authorized, completed offline work. Do not discard or revert it; its accuracy artifact is cleanly built and verified.

The Nov 24 freeze (RUL-20261124 section (f)) re-binds effective immediately for all further turnovers work: No v2 build, no channel-split or burden-surge feature work, no new paid or dedicated capture spend, no scheduled shadow serving, and no wiring.

Venue-probe unlock condition remains strictly required for any use beyond offline research. Because 4 of 7 game nights on git already read zero venues posting, the Nov 25 to Dec 2 probe could not mathematically clear its own "at least 5 of 7 game nights" bar (even if the unbanked Nov 30 to Dec 2 days had posted). Turnovers stays frozen unless a fresh venue probe proves live two-way posting on >= 1 automated exchange or >= 3 recreational books on >= 5 of 7 game nights (two-way vig <= 7%, playable limits) AND Luc issues an explicit unlock decision.

Question 2: Which Bar Governs, What Status the Row Carries, and Whether the 1.25pp Bias Bar Applies

Ruling: Strike unqualified "PASS" from the row's headline status and amend it to ACCURACY-PASS / BLOCKED-UNGRADEABLE-ON-PRICE (FROZEN). Ratify the 1.25pp mean probability bias cap as part of Market 15's offline calibration bar set, and enforce the stricter combined envelope of Dec 1 + Nov 24 if turnovers ever unlocks for pricing or serving.

1. Exact row status label (replaces "PASS as a calibrated probability-only model on an accuracy-only grade"):

Calling a row "PASS" when its sole market-value bar (c* >= 0.15) was never graded misleads readers and automated checkers into treating an unpriced box-score distribution as a market-validated model. Even following the MOD-17 precedent, the ungraded market blocker must sit in the top-line verdict token.

Ruled headline status for MOD-16:

ACCURACY-PASS / BLOCKED-UNGRADEABLE-ON-PRICE (FROZEN, Dec 28, 2026 Neon ruling): 4 of 4 gradeable offline accuracy bars PASS (pooled 0.5-3.5 LL 0.4709, slope 1.006, ECE 0.0057, bias -0.57pp, IQR at L=2.5 = 0.242, kappa 1.000); 5th bar (c* >= 0.15 vs BestBook TOV panel) UNGRADEABLE-ON-PRICE (no historical price bank; ~114 BestBook lines Dec 2026 only; MOD-04 probe 0 venues posted on all 4 banked game nights). Re-bound under RUL-20261124 section (f) freeze; offline research only; nothing served, wired, or blended.

2. Governing bar set (two distinct stages):

Stage 1: Offline accuracy / build bar (governs MOD-16's Dec 2 record): RUL-20261201-C Market 15 harmonized with RUL-20261201-B's general calibration bias bar:

ECE < 0.028 (measured 0.0057, PASS)

Calibration slope b_cal in [0.85, 1.15] (measured 1.006, PASS)

Mean probability bias |mean(p) - mean(y)| <= 1.25pp (YES, explicitly ratified as part of Market 15's bar set, consistent with RUL-20261201-B and BUILD-REPORT.md; measured -0.57pp, stable -0.52pp / -0.61pp by season, PASS)

Dispersion floor IQR(p_TOV | L = 2.5) >= 0.14 (measured 0.242, PASS; kappa = 1.000)

Market blend bar c* >= 0.15 vs. multi-book TOV panel (UNGRADEABLE-ON-PRICE; blocks full promotion)

Stage 2: Future serving / c > 0 promotion bar (applies ONLY if the Nov 24 venue freeze is ever lifted): Harmonize Dec 1 and Nov 24 by taking the stricter prong of each:

Mandatory shadow grading against captured live two-sided lines for >= 28 distinct game-days AND n >= 500 graded all-rows (from RUL-20261124 section (f)).

Priced-frame calibration clearing ECE < 0.028, slope in [0.85, 1.15] (stricter Dec 1 bounds superseding Nov 24's [0.75, 1.33] and <= 0.035), and |mean(p) - mean(y)| <= 1.50pp (standing Tier-2 priced bias cap).

Market value-add: continuous logit-space blend weight w* >= 0.15 (P(w* > 0) >= 0.90) with paired blend LL uplift >= +0.0010 (95% game-day-clustered LB > 0) for blend-only use, OR beating market LL and Brier with 95% LB > 0 for standalone use.

Question 3: Minimum Price Evidence to Make c* Gradeable, and Whether Forward Collection May Start

Ruling: Do NOT start any new turnover capture pipeline or spend while the Nov 24 freeze binds. Passive zero-cost logging of lines already arriving on the existing BestBook feed ("nbato"/"to") is permitted, and c* becomes gradeable only once a verified multi-book two-sided panel clears the minimum sample below.

1. Minimum price sample required to grade c* (and w*):

Qualifying source: Multi-book two-sided closing quotes (K >= 3 books per line, POWER-devigged consensus, matching OPS-39, MOD-14, and MOD-15), sourced from the BestBook normalized tape OR a verified automated exchange / >= 3 recreational books panel. Single-book quotes and one-sided midpoints are inadmissible. If a Kalshi turnover series ever launches, Comb Borrow 1 (splitting two-sided vs. one-sided quotes to rule out midpoint-artifact Brier wins) is a mandatory pre-grade check.

Minimum sample size and calendar span:

Minimum kill / feasibility screen: n >= 500 graded K >= 3 priced lines across >= 28 distinct NBA game-days (harmonizing RUL-20261124 section (f) and MOD-15 Market 7).

Full Tier-2 blend certification: n >= 1,000 graded K >= 3 priced lines (target >= 2,000 if full season accrues) across >= 28 distinct NBA game-days, with >= 98% exact outcome-join match and verified minutes > 0 played-only sportsbook parity.

Required grading protocol (adopting Comb Borrow 2, tightened to program standard): Compute continuous out-of-fold / walk-forward logit-space w* in [0.00, 1.00] (never truncated at 0.15), and publish the paired table of raw model LL, calibrated model LL, POWER-devig consensus LL, and flat-prior LL with 95% game-day-clustered bootstrap intervals (tighter than Borrow 2's 90% CI).

2. Forward collection ruling (given Question 1):

NO dedicated capture build, NO Odds API fetch, and NO Comb Borrow 3 rollout now. Building a 3-snapshot capture pipeline (open/morning/close + Odds API probing) for a market with zero confirmed exchange or rec-book posting violates MISSION.md and RUL-20261124 section (f).

Zero-cost passive logging only: Because ev/bestbook_events.py already maps "nbato"/"to" to "turnovers", passive archiving of any turnover rows already flowing through the standing BestBook recorder at zero extra API calls, zero spend, and zero engineering effort is permitted. Only if that passive log organically accumulates >= 500 two-sided K >= 3 lines across >= 28 game-days (or a fresh venue probe clears) may Luc reopen MOD-16 for a price grade.

Question 4: Do the Build's Declared Choices Count as "Built to the Ruling"?

Ruling: YES. All five declared choices are ACCEPTED for MOD-16's v1 ACCURACY-PASS / BLOCKED-UNGRADEABLE-ON-PRICE record. Zero re-run or rebuild is owed.

(a) Channel decomposition omitted (bad-pass, lost-ball, offensive-foul): ACCEPTED DEVIATION for v1. Blocked by the same upstream ESPN-PBP-to-DUCK-02 ID zero-overlap gap already accepted in MOD-14 and MOD-15. Total-rate modeling already achieves slope 1.006, ECE 0.0057, and kappa 1.000. Do not build the name bridge while turnovers is frozen.

(b) Ball-Handling Burden Surge (T3) omitted: ACCEPTED DEVIATION for v1. Requires lineup and injury tables outside the sanctioned Wave 4 inputs and was transparently disclosed. Defer strictly to a hypothetical v2 if turnovers ever unfreezes.

(c) Per-36 priors rate through T2 minutes mixture (with opponent disruption multiplier gamma = 0.72) instead of per-100 on-court team possessions: ACCEPTED DEVIATION for v1. Mechanically sound, consistent with MOD-14 and MOD-15, and the opponent disruption context passed its pre-set OOF adoption rule (-0.00092 +/- 0.00019 OOF; -0.00143 +/- 0.00019 holdout confirmation).

(d) Measured base alpha = 0.005 replacing Market 15's ~0.11 guess: STANDS AND ENDORSED. Fit-window likelihood rejected alpha = 0.11 by 314 log-likelihood points (-72,879.9 at 0.005 vs -73,194.0 at 0.11), and the resulting posterior-uncertainty NegBin mixture yields exact empirical dispersion (mean alpha_eff = 0.057, realized kappa = 1.000). Record one clean technical note: 0.005 sits at the lower boundary of the search grid ([0.005..0.30]), confirming that conditional on posterior rate variance, turnover counts are essentially pure Poisson (alpha -> 0). No refit is needed.

(e) Pooled line set (0.5 to 3.5 in BUILD-REPORT.md vs. 1.5 to 4.5 named in Market 15): ACCEPTED FOR v1 WITHOUT RE-GRADE; 1.5 to 4.5 (OR POSTED MARKET RUNGS) GOVERNS ANY FUTURE PRICED GRADE.

Every single rung from 0.5 through 4.5 individually clears every accuracy bar (0.5: slope 1.026, ECE 0.0103, bias -1.03pp; 1.5: 1.009, 0.0107, -0.54pp; 2.5: 0.987, 0.0092, -0.54pp; 3.5: 0.971, 0.0061, -0.16pp; 4.5: 1.011, 0.0032, -0.01pp). Because line 4.5 is strictly better calibrated than line 0.5, pooling 1.5 to 4.5 could only improve pooled ECE and bias further.

Row wording fix: Amend the row's "all rungs 0.5-4.5 graded" sentence to state explicitly "pooled bars computed on lines 0.5-3.5 (n=136,140 rows); line 4.5 graded and reported per-line only (slope 1.011, ECE 0.0032, bias -0.01pp)". If a price panel ever arrives, score the pooled bars on the actual posted K >= 3 market lines (expected 1.5 to 4.5).

Question 5: Adequacy and Independence of the Evidence Base (Flat Prior, Single Holdout, Multiplicity)

Ruling: The evidence base is ADEQUATE for the narrowed ACCURACY-PASS / BLOCKED-UNGRADEABLE-ON-PRICE status ONLY, and ZERO multiplicity adjustment is owed on v1.

1. Flat prior as kill-ledger baseline: ADEQUATE strictly as an accuracy-only null baseline, NOT as a market benchmark. Because the turnovers flat prior uses T2 minutes exposure (slope 0.942, LL 0.51914), the paired gain of -0.04819 +/- 0.00120 nats (95% CI [-0.05055, -0.04575], z ~= 40.3) and dispersion lift (IQR 0.102 -> 0.242) cleanly prove strong player-rate and matchup signal over a minutes-only baseline. Mandatory ledger label: Tag kill_ledger_row.json and the registry row explicitly as BASELINE = FLAT_PRIOR_ACCURACY_ONLY (UNGRADEABLE-ON-PRICE) so it is never conflated with a market-relative kill ledger.

2. Adequacy of one historical out-of-time holdout (>= 2024-10-01, 2 seasons, n = 34,035): ADEQUATE for accuracy-only validation; INADEQUATE for any pricing, blend, or serving claim. Two full seasons (2024-25 and 2025-26) with strict fit-window isolation (< 2024-10-01), single-shot holdout grading, and stable era bias (-0.52pp / -0.61pp) prove distributional calibration. Note on the record that equal-mass ECE == |bias| == 0.0057 indicates a mild uniform cold offset across bins (-0.57pp), which is well inside the 1.25pp cap and requires no action. Mark >= 2024-10-01 (2024-25 and 2025-26) as used for v1; any future priced c* grade or v2 must be certified on untouched forward 2026-27+ data.

3. Multiplicity assessment: NO penalty owed on v1. All tuning choices (9-value alpha grid, s = 0.730, 5-fold OOF Beta calibration, and the single pre-registered opponent-TOV context test) were locked strictly on the < 2024-10-01 fit window before the single holdout read, and the effect sizes (z ~= 40.3 vs. flat prior; z = 7.5 on holdout opponent context -0.00143 +/- 0.00019) would survive any conceivable family-wise correction. Record the exact variant count (2 variants: main and opponent-context; 1 pre-set context term tested; 9-point fit-window alpha grid; 5 OOF folds; 5 lines) on the row for hygiene.

Question 6: Downstream Use of MOD-16 Probabilities While the Price Bar Is Ungraded

Ruling: Offline population-side research and offline upstream feature-witness use (PROXY-IV) ARE IN SCOPE; scheduled production shadow jobs, board display, price quoting, consensus blending, and execution are ALL OUT OF SCOPE (PROHIBITED).

Permitted (strictly offline, zero operational footprint):

1. Population-side offline research: Using saved MOD-16 probabilities for historical count-distribution diagnostics.

2. Upstream feature witness (PROXY-IV) for downstream models (e.g., MOD-STL, MOD-AST, or future thick prop builds): Permitted strictly as a leak-safe offline input feature. Any downstream model that consumes MOD-16 outputs must prove its own walk-forward, out-of-sample paired lift on its own target market's priced gate. (As the pack notes, MOD-14 and MOD-28 currently source opponent-turnover context from duck02 and priors rather than MOD-16, so zero wiring is owed today.)

Explicitly prohibited while BLOCKED-UNGRADEABLE-ON-PRICE and frozen under RUL-20261124 section (f):

1. No scheduled production shadow job or Cloud Run deploy emitting daily MOD-16 rows for an unposted market.

2. No quoting against any price, no consensus blending, no board/UI display, and no live or paper execution path.

3. Liquidity & venue-probe gates stay intact: Both the Nov 24 venue-probe unlock condition (Q1) and the Market 15 / Dec 15 liquidity gate remain hard prerequisites before any priced or execution use may even be proposed.

Registry Filing Note

File this ruling at beezy-docs/argon-rulings/2026-12-28-mod16-nba-turnovers-NEON-RULING.md, update the MOD-16 row in WORKSTREAMS.md with (1) the Q2 ACCURACY-PASS / BLOCKED-UNGRADEABLE-ON-PRICE (FROZEN) headline label, (2) the Q1 reconciliation noting that RUL-20261124 section (f) re-binds, (3) the Q4(e) 0.5-3.5 pooled vs. 4.5 per-line clarification and Q5 FLAT_PRIOR_ACCURACY_ONLY kill-ledger tag, and (4) citations to beezy-docs/research_notes/mod16-comb/REPORT.md and this ruling file, closing MOD-16's framework backfill gate cleanly.
