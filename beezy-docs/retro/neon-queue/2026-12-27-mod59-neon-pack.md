# Neon consult pack: MOD-59 nfl-rushing-yards-thick, design questions after the Tier 3 classification, holdout still sealed

Date: Dec 27, 2026. Registry: MOD-59 nfl-rushing-yards-thick (the framework checker lists it OWED-BOTH, per FRAMEWORK-BACKFILL-2026-12-18.md; the comb half is now done on branch beezy-ops/sonnet-comb-mod59 but is not yet cited in the row). Related IDs, only as they appear in the registry: MOD-60 (the row cites ruling MOD59-GATE-MOD60-ROUTE), MOD-61 (same "no per-book prices persisted" artifact gap), MOD-55, MOD-57 (shared nflverse assembly). Source documents the row cites: MOD-59-NFL-RUSHING-YARDS-2026-12-14.md; MOD-59-HEAVY-FIT-RUN-2026-12-15.md; CALIBRATION-DIAGNOSTIC-2026-12-15.md; MOD-59-RECALIBRATOR-LEVEL-FIX-2026-12-15.md; MOD-59-ENGAGED-GATE-REGRADE-2026-12-15.md. Comb: beezy-docs/research_notes/mod59-comb/REPORT.md on branch beezy-ops/sonnet-comb-mod59.

Decision this unblocks: the row's next step. The row's own PENDING list names "Neon review, branch/PR (held), BestBook carriage check", and says the protocol's one holdout grade "remains available only after a dev gate pass". This pack asks the design questions that decide (1) whether the Neon review owed under the framework is still owed or is already covered by the Dec 15 gate ruling, (2) whether the row proceeds to a refinement lane (dispersion, early-season weeks, diagnostics from the comb) or to the one holdout grade, and (3) what is allowed to change without breaking the frozen design and the seal. Nothing is built, served or weighted on the strength of this pack, and nothing places money. The row's current serving state is c = 0.00.

## READ FIRST, before submitting

1. **None of the underlying outputs is on git.** The five report files above, the package code (`~/workspace/beezy/mod-59-nfl-rushing-yards/`), the code zip and the run outputs (`gs://concrete-crow-445205-m4-mlb-data/desktop-runner/outputs/mod59/` and `.../mod59-fix/`), the frozen `preregistration.py`, and the Neon rulings the row cites are all on the desktop, the VM or GCS. What is on git is the registry row itself (beezy-docs/WORKSTREAMS.md line 605, base branch beezy-ops/sonnet-registry-refresh, commit 60c00dce), the Dec 15 lines in beezy-docs/retro/WRONG-LIST.md item 22, and the comb. **Every number in this pack is therefore a number as recorded in the registry row, not a number re-read from an output file.** I did not verify any of them against the outputs.
2. **The row's lead paragraph is stale against its own addenda.** The first paragraph says run 2 "sat QUEUED" and its gate outcome "is pending". The later dated addenda say run 2 completed (dev gate failed on the recalibrated probabilities), then a fixed-pipeline dev re-run, then the engaged-window re-grade. This reads as sequential updates, not as a conflict, but the lead paragraph and the "PENDING" lines in it were not rewritten. This pack uses the latest addendum as the state of record.
3. **A Neon ruling on the gate already exists per the row, while the row also lists "Neon review" as pending.** The Dec 15 addendum says the Neon Engaged-Window Gate preregistration (ruling MOD59-GATE-MOD60-ROUTE part A, clauses 1-4) was frozen verbatim at 2026-12-15T15:44:21Z. The row cites no ruling file in its artifact cell, which is why the checker reads OWED-NEON for it. WRONG-LIST item 22 also names a queue file, `retro/neon-queue/2026-12-15-mod59-engaged-vs-pooled-gate.md`, that is not on git. I cannot tell from git whether the framework's per-model review (gate artifact b) is satisfied by that program-level ruling or is a separate pass still owed. That is Question 1, and it is the premise check: if the part A ruling covers the review, the owed ruling is narrower than the item text implies.
4. **The dev panel has been graded four times and used to design two fixes.** The row records run 1, run 2, the fixed-pipeline dev re-run and the engaged-window re-grade, all on the same 5,234-row dev panel, plus two code fixes designed from dev diagnostics (the recalibration-history restriction and the carry-share denominator fix) and a gate definition (engaged window) written after the pooled gate failed. The row states no multiplicity treatment. The 2025 holdout is the only grade none of that touched, per the row.
5. **The comb's contradiction check found none** with the row text (comb REPORT.md header). The comb also notes it is not yet recorded in the row.

## Bars and status, quoted verbatim from the MOD-59 row

The row has no separate bar column; the bars sit inside the status text. Each is quoted as written, except that the row's em dashes, arrows, plus-minus signs and the delta symbol are written here as `--`, `to`, `+/-` and `d` to keep this file ASCII.

**Status as of the latest addendum (quoted):**
- "CLASSIFICATION: TIER 3 -- c = 0.00 in serving (the clause-4 firewall independently hard-gates every unengaged row to c = 0.00), routed to refinement; the 2025 HOLDOUT STAYS SEALED and was never read in this lane."
- "PENDING unchanged: Neon review, branch/PR (held), BestBook carriage check; the protocol's one holdout grade remains available only after a dev gate pass."
- "Recorded per clause 1 (no action): the completed 2024 OOS season can seed the 2025 holdout's early weeks when a holdout evaluation is ever authorized."
- "Dispersion (disp_ratio 1.369 to 1.181 after the level fix) remains the Neon design item, untouched in this lane."

**Bar A, the pooled dev gate (superseded for calibration and Tier 2 grading by the engaged-window preregistration, "with bar values unchanged"):**
- "DEV GATE FAILED (slope 0.097 vs [0.85, 1.15]; ECE 0.2006 vs <= 0.02; CDF tests green)"

**Bar B, the engaged-window primary gate (frozen verbatim at 2026-12-15T15:44:21Z, ruling MOD59-GATE-MOD60-ROUTE part A, clauses 1-4):**
- Engagement per clause 1: "week >= 4 AND >= 500 prior same-season OOS rows, outcome-blind".
- "PRIMARY GATE ON ENGAGED ROWS: PASSED -- slope 1.058 +/- 0.508 in [0.85, 1.15], ECE 0.0070 <= 0.020, LL 0.6896"
- The row quotes clause 3 only as an "exhibit" (unengaged rows: raw slope 0.030, ECE 0.1511, LL 0.8012) and clause 4 only as a "firewall" (every unengaged row hard-gated to c = 0.00). The clause texts themselves are not in the row.

**Bar C, Tier 2 promotion (graded on engaged rows):**
- "walk-forward on engaged rows (3,341 of 4,302 evaluated, tier-check machinery): c_oos 0.468 +/- 0.262 clears the 0.08 floor on the point but t 1.78 < 2.0; paired dLL blend vs market +0.00008 (z +0.13) and vs the p_calib market-recentering control +0.00125 (z +1.20), both wrong-signed against the <= -0.0005 / z <= -1.96 bars"
- Also: "executable-line leg not computable from the saved panel (no per-book prices persisted, same artifact gap as MOD-61) and not approximated."
- Result: "TIER 2 PROMOTION: FAILED".

**Bar D, the frozen holdout bars B1-B4 (not evaluated, no holdout grade exists):**
- "Frozen bars unchanged (B1 clustered LB95 > 0 AND B2 hygiene ECE <= 0.02 / |bias| <= 1.25pp / slope [0.85, 1.15] / collapse check; B3 n >= 2,500 and >= 40 dates; B4 w* tiers)."
- The row does not say what B1's statistic is measured against, nor define the w* tiers. Both live in the frozen preregistration, which is not on git. B1 is not stated in this pack beyond the row's words.

**Which bar governs** is Question 2.

## Landed evidence, as recorded in the registry row (not re-read from outputs)

Panel and split: 22,849 graded rows; dev 5,234 rows (the 2024 season, per the comb's and the row's "2024 OOS season" wording; the row does not say "2024" for dev directly, so treat that as inferred); holdout panel built at 6,159 rows across 57 dates (not read, not graded). Generative fit seasons 2021-2023. Two-leg generative model: carries times yards per carry.

**Run 1 (desktop, job mod59-heavy-fit, exit 0, 239 s; dev, pooled gate):** slope 0.097, ECE 0.2006, CDF tests green, gate failed, holdout sealed. Diagnosis on dev: expected-yards ranking corr 0.616; level about 22 percent low (the row also gives panel level_ratio 0.773); distribution too narrow. A history-counter bug (weeks counted instead of rows) meant the recalibration layer never engaged and the gate read raw probabilities.

**Run 2 (desktop, counter fix; dev, pooled):** recalibrated slope -2.132, ECE 0.0019, CDF green, gate failed, holdout sealed. The calibration diagnostic found the fit-season raw slopes near zero or negative (2021 +0.011, 2022 -0.080, 2023 -0.035 against dev +0.097) and a cross-fit control (2023 predicted from a 2021-2022-only fit) gave -0.036; the fitted Platt slope came out about -0.047, which inverted the layer.

**Two fixes, both in the package, with regression tests test_fixes.py 4/4 PASS and smoke PASS (per the row):** (1) recalibration history restricted to out-of-sample seasons plus a guard rejecting slope fits outside (0, 3]; (2) the carry-share trailing denominator now sums team carries over the player's own appeared games only: mu_carries level ratio 0.799 to 0.996; panel level_ratio 0.773 to 0.936; the residual about -6 percent is described as the shrunk model's genuine mean; share estimator 0.986 of realized share-in-game; mu_ypc ratio 1.010.

**Fixed-pipeline dev re-run (local, same frozen design and bars; pooled):** raw slope 0.132, ECE 0.1367 (was 0.097 / 0.2006), LL 0.8792 to 0.7746. Recalibrated engaged rows (weeks 4-18, 4,302 of 5,234): slope 1.058 +/- 0.508, ECE 0.0070, LL 0.6896. The diagnostic's clean out-of-fold Platt on the same raw probabilities: 0.880 +/- 0.359 / 0.0103 / 0.6897 ("statistically indistinguishable" per the row). No negative slope was applied anywhere (the week-3 fit, b = -0.065 on 572 honest rows, was rejected by the guard). Pooled dev gate still failed: slope 0.076, ECE 0.0274, CDF green. The first 932 dev rows (weeks 1-3) hold 94.3 percent of the pooled recalibrated-logit variance and cannot carry any recalibration under strict causality. Dispersion ratio 1.369 to 1.181 after the level fix.

**Engaged-window re-grade (Dec 15; engaged 4,302 / unengaged 932):** the numbers in Bar B and Bar C above. Evaluated log loss on the 3,341 walk-forward rows: market 0.6885, p_calib control 0.6873, blend 0.6886.

Notes on reading the numbers (my arithmetic from the row, not from outputs):
- The engaged-row LL 0.6896 is over 4,302 rows and the market, control and blend LLs are over 3,341 rows, so 0.6896 is not directly comparable to 0.6885. The row does not say why 961 engaged rows were not evaluated; I assume the first walk-forward block, which is unproven.
- The "+/-" on slope 1.058 is not defined in the row. For c_oos, 0.468 / 0.262 = 1.79 matches the reported t of 1.78, so the "+/-" there is one standard error; if the slope's "+/-" is also one standard error, the gate band [0.85, 1.15] (width 0.30) is narrower than one standard error (0.508). Unproven.
- The recalibrated-market control beat the market by 0.0012 in LL (0.6873 against 0.6885) while the blend did not beat the market (0.6886). What "p_calib market-recentering control" computes is not defined in the row.
- Run counts the row records: 4 dev gradings of the same panel, 2 post-diagnostic code fixes, 1 gate redefinition.

## Comb verdict and borrow list (from beezy-docs/research_notes/mod59-comb/REPORT.md, branch beezy-ops/sonnet-comb-mod59)

Verdict, as written: "Pass on adoption. Borrow six items as reimplementations (three process or diagnostic, three construction checks). Nothing public beats what we run, and nothing public grades rushing yards against real prop prices with a walk-forward and a de-vigged benchmark." Every figure in the comb is a README or docs claim from a public repo; the comb ran nothing and read no code. No repo owner was contacted. The best repo (mega-byte2600/nflprops, MIT) reports about a 2 percent Brier skill gain over a naive player-history baseline on pseudo-lines, not market prices, and says it shows no edge over sportsbook prices. All borrows are reimplementations on our own banks, dev-panel diagnostics or process changes; none touches the frozen preregistration or the sealed holdout. The comb says it is not a design authority and routes them to the Neon refinement queue.

1. **Randomized PIT with the zero atom (nflprops ADR-0003 / STAT_AUDIT section 1).** Serves: the dispersion item (disp_ratio 1.181). Settling test: run the composed distribution and scorer on a synthetic, perfectly specified generator with the same carries and yards-per-carry shapes and the same zero mass; the randomized mean PIT must land at 0.5 within sampling error. If it does not, part of the 1.181 is a scorer artifact; if it does, the ratio is real and the Neon item stands.
2. **A separate validation season for calibrator and dispersion, so weeks 1-3 are not left uncalibrated.** Serves: the 932 unengaged weeks 1-3 rows (94.3 percent of pooled logit variance). Settling test: a dev re-run with a two-season generative fit, the third season as a validation season used only for calibrator and dispersion, 2024 graded under the same frozen bars; weeks 1-3 slope in [0.85, 1.15] on the unengaged exhibit rows is the pass signal; the cost is one fewer fit season, which the same run measures. The comb flags it as a refinement to route to Neon, not a freeze breach.
3. **Recalibrated-the-same-way naive baseline and a stacked baseline as a diagnostic ladder.** Serves: the executable-line leg that is not computable. Settling test: on the 5,234-row dev panel, the engaged-window paired difference against a recalibrated exponentially weighted player hit rate at the same lines, player-clustered bootstrap lower bound; if the lower bound is not above zero the generative leg is not earning its complexity against a trivial rival. A diagnostic, not a promotion bar. The comb's reference number (nflprops, rushing yards, claim): +0.017 [+0.002, +0.031] Brier skill over the stacked baseline.
4. **Perturbation leak test for the causal features (nflprops reviewer; nfl-projections leak_test pattern).** Serves: features and panel assembly; run 1's history-counter bug was found by reading outputs, not by a test. Settling test: scramble one game's carries, yards and player ids, rebuild the panel, and require every feature row dated at or before that game to be unchanged byte for byte; kept as a standing regression test beside test_fixes.py.
5. **Mean versus median check on the level (sports-data-hq README, claim).** Serves: the residual about -6 percent level figure. Settling test: report the dev level ratio as the ratio of means and also as the over rate against the line (and against the line's median-equivalent), so the -6 percent is read on the probability scale where the gate lives; if the gap is inside the probability-scale noise there is no level defect left.
6. **Role-conditioned availability and a noise ceiling (proplab D11; nfl-projections split-half; W3 note).** Serves: stale-role uncertainty and how to read the 0.616 ranking correlation. Settling tests: (a) role-conditioned play probabilities from our injury and snap banks (beware the circular-join trap the source records) and whether a zero-atom mixture reduces disp_ratio, by paired engaged-window log loss and disp_ratio with and without it, day- or game-clustered; (b) a split-half noise ceiling for player-game rushing yards on our panel, reported next to 0.616; (c) check our carry-share estimator against the W3 note's week-ahead r of 0.75 for opportunity share (single season, 39-event redistribution claim, written by an automated worker; the comb read under half of it).

Process notes with no settling test: publish the audit that overturns your own README; fix bootstrap resample count and seed per statistic (a public verdict flipped on noise at 300 resamples); name the denominator on every share.

The comb's one open lead, stated as a question for Luc and not for this pack: a vendor (EndzoneAPI, claim: opening and closing prop lines by book since 2023, 500 free credits a month) is the only public lead on the "no per-book prices persisted" gap. Using it would need Luc's decision, a recorded terms check before anything is built, a coverage check against 2024 and the sealed 2025 holdout, and the comb says a Neon ruling on whether reading holdout-season prices is permitted. I did not contact the vendor or call the API.

## Questions for Neon

Each question carries its evidence. The questions are ordered so that Question 1 can make the later ones moot.

1. **Is the per-model review still owed? (Premise check.)** The row lists "Neon review" as pending, and also records that the Neon Engaged-Window Gate (ruling MOD59-GATE-MOD60-ROUTE part A, clauses 1-4) was frozen verbatim on Dec 15 and graded under. The row's artifact cell cites no ruling file. Does that part A ruling stand as the review of MOD-59's design, so the framework's ruling artifact is closed by citing it, or is a separate review of the design (generative fit, recalibration layer, dispersion, early-weeks structure, the two fixes) still owed? If still owed, which parts of the design is it to rule on, given the evidence below?
2. **Which bar governs, and how much does the engaged-window pass carry?** Two bars have been applied to the same dev panel. Pooled gate (Bar A): slope 0.076, ECE 0.0274, fail. Engaged-window gate (Bar B): slope 1.058 +/- 0.508, ECE 0.0070, LL 0.6896, pass, on 4,302 of 5,234 rows. The engaged gate was frozen before its grade but after the pooled gate failed; 932 weeks 1-3 rows are hard-gated to c = 0.00 either way. The slope's "+/-" is 0.508 against a band of width 0.30, and the independent clean out-of-fold Platt on the same raw probabilities gave 0.880 +/- 0.359 (also inside the band, closer to its lower edge). For any later statement about MOD-59's calibration, which bar is the one of record, and is a point-estimate pass inside the band with a standard error of this size the standard the ruling intended for the "dev gate pass" that the row says unlocks the holdout grade?
3. **The one holdout grade: does it proceed, wait, or stay sealed?** The row says the holdout grade is "available only after a dev gate pass"; the engaged gate passed and Tier 2 failed (Tier 3, c = 0.00). The 2025 holdout panel is built (6,159 rows, 57 dates; Bar D's B3 floors are n >= 2,500 and >= 40 dates), has never been read, and can be seeded in its early weeks by the completed 2024 OOS season. Facts for the ruling: the holdout is a single-use grade under the protocol; the dev panel has already been used to design two fixes and a gate; the sealed holdout is the only grade untouched by that work. Does the holdout stay sealed until a refinement (Questions 4 to 6) has been run and frozen, may the single grade proceed now on the fixed pipeline as is, or is spending it on a Tier 3 row not worth it? If it proceeds, which gate is the precondition (Question 2)?
4. **Dispersion: what is the acceptance test and what may change?** The row calls the dispersion ratio "the Neon design item": 1.369 before the level fix, 1.181 after. Run 1's diagnosis was that the composed distribution is "far too narrow against stale-role uncertainty". The ratio's exact definition is in the frozen code, not on git, so the pack cannot state it. Borrow 1 would test whether part of 1.181 is a scorer artifact at the zero and integer atoms; borrow 6a would test a role-availability zero-atom mixture. Which change classes on the dispersion leg are permitted without breaking the frozen design, what dev test and threshold does a dispersion change have to pass, and should borrow 1 (the scorer check) run before any construction change?
5. **Early-season weeks: accept the firewall or change the design?** Weeks 1-3 (932 rows, 17.8 percent of dev rows by my arithmetic, 94.3 percent of the pooled logit variance) have no honest history under strict causality and are hard-gated to c = 0.00 by clause 4. Borrow 2 would add a validation season outside the generative fit (costing one fit season). The row's own diagnostic showed fit-season rows cannot seed the calibrator under any fit (raw slopes +0.011, -0.080, -0.035). Is borrow 2 an admissible refinement, and if so what must the dev re-run show (the comb proposes weeks 1-3 slope in [0.85, 1.15]), and does it have to be preregistered before it runs? Or does the clause 4 firewall stand as the design answer to weeks 1-3?
6. **Which dev-only diagnostics may run without a new preregistration?** Borrows 1, 3, 4, 5 and 6b/6c are diagnostics on the dev panel or process tests; none changes the serving model, touches the holdout or alters a frozen bar. Borrow 3 reads a lower bound against a trivial rival, not a promotion bar. May they run as a batch on the existing dev panel, and if the dev panel's four prior gradings count against it (READ FIRST item 4), is the intended penalty a stated count or a rule that diagnostics cannot move a bar?
7. **The executable-line leg and holdout-season prices.** Tier 2's executable-line leg is "not computable from the saved panel (no per-book prices persisted)" and was not approximated; MOD-61 has the same gap. The comb names one public lead for per-book prices, claims unverified, no data pulled. Is the executable-line leg a standing requirement for any Tier 2 promotion of MOD-59, and, if a price source is ever obtained, is reading prices for the sealed 2025 season (a data read adjacent to the sealed grade) permitted before the holdout is authorized?

Also asked, as the usual items: **what the ruling unblocks** (Questions 1 and 3 decide whether the row can close its framework gate and whether the holdout grade is spent; Questions 4 to 6 decide whether a refinement lane opens); **whether the sealed 2025 holdout stays sealed** (Question 3); **multiplicity** (READ FIRST item 4: 4 dev gradings, 2 post-diagnostic fixes, 1 redefined gate, no stated penalty; borrows add up to 6 candidate checks if all are run, and the comb ran nothing).

## Landed-grade table (as recorded in the registry row; no outputs on git)

All cells are the row's numbers on the dev panel (5,234 rows). Blank means the row does not carry it and the output files are not on git; I did not estimate any.

| Stage (dev, label) | Rows | Slope | ECE | Log loss | Other | Result |
|---|---|---|---|---|---|---|
| Run 1, pooled, raw (dev) | 5,234 | 0.097 | 0.2006 | | CDF green; level_ratio 0.773 | Gate failed |
| Run 2, pooled, recalibrated (dev) | 5,234 | -2.132 | 0.0019 | | CDF green | Gate failed |
| Fixed pipeline, pooled, raw (dev) | 5,234 | 0.132 | 0.1367 | 0.7746 | disp_ratio 1.181; level_ratio 0.936 | not a gate row |
| Fixed pipeline, pooled, recalibrated (dev) | 5,234 | 0.076 | 0.0274 | | CDF green | Gate failed (superseded reference) |
| Engaged rows, recalibrated (dev, clause 1 weeks 4-18) | 4,302 | 1.058 +/- 0.508 | 0.0070 | 0.6896 | | Primary gate passed |
| Unengaged rows (dev, weeks 1-3, clause-3 exhibit) | 932 | 0.030 | 0.1511 | 0.8012 | identity recalibration | c = 0.00 firewall |
| Clean OOF Platt control, engaged (diagnostic) | | 0.880 +/- 0.359 | 0.0103 | 0.6897 | | reference only |
| Tier 2 walk-forward, engaged (dev) | 3,341 | | | market 0.6885 / control 0.6873 / blend 0.6886 | c_oos 0.468 +/- 0.262, t 1.78; paired dLL blend vs market +0.00008 (z +0.13); vs control +0.00125 (z +1.20) | Tier 2 failed; Tier 3 |
| Executable-line leg | | | | | not computable (no per-book prices persisted) | not graded |
| Holdout 2025 (B1-B4) | 6,159 built, 57 dates | | | | never read | sealed, no grade |

The per-row panel (predicted probabilities, lines, outcomes), the baseline MAE or log loss of a trivial rival, the input data vintage, and the clause texts are on the desktop or GCS, not on git. The table is blank where the row is silent.

## What is NOT being asked

- No holdout read, no grade of the sealed 2025 holdout by this pack, and no re-run or re-grade by Neon; the desktop outputs are the record.
- No change to any live lane, any serving weight (c stays 0.00) or any order or money.
- No reopening of the engaged-window preregistration text (frozen verbatim); Question 2 asks which bar governs and how to read the pass, not to reword it.
- No contact with any public-repo owner or with the price vendor; none will be made.
- Not asked: the BestBook live-segment carriage check (an operational item the row lists as not run, with no design content), or the branch/PR for the package (held per the row).

## What I did not check

- Any desktop, VM or GCS artifact: the five report files, the package, the outputs, the preregistration, the clause texts, the Neon ruling files and the neon-queue files WRONG-LIST names. Every number above is from the registry row, and the row text cannot be reconciled against an output file from git.
- The definitions of disp_ratio, the p_calib market-recentering control, the w* tiers and B1's benchmark; the row does not define them.
- Why 961 of the 4,302 engaged rows were not in the walk-forward (3,341 evaluated).
- That "dev" is the 2024 season (inferred from the comb and the row's phrase "the completed 2024 OOS season").
- Whether the part A ruling (MOD59-GATE-MOD60-ROUTE) was issued as a MOD-59 review or only as a program-level gate ruling.
- The comb's findings: read from the comb report only; no public repo was opened by me, and the comb itself ran nothing and read no code. Its numbers are README claims.
- Whether any later work after the Dec 15 addenda exists on the desktop. The registry row has no entry after Dec 15 for this row.
