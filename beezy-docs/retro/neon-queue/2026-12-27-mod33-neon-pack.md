# Neon consult pack: MOD-33 mod-nfl-drive-v2 (NFL drive-level game simulator, v2 refinement), design review owed before the next version is built

Date: Dec 27, 2026. Registry: MOD-33 (mod-nfl-drive-v2, id MOD-NFL-DRIVE-v2; the framework checker listed it OWED-BOTH on Dec 18, 2026, per FRAMEWORK-BACKFILL-2026-12-18.md). Related, as the registry names them: MOD-32 (mod-nfl-drive-v1, the lane MOD-33 refines; its row says "in refinement as MOD-33"), RUL-20261203-C (the design of record the rows cite, see READ FIRST 3), RUL-20261203 (the Dec 3 sequencing ruling the MOD-32 row says it overrode on its Dec 9 floor). Source documents on git: the MOD-33 and MOD-32 registry rows (beezy-docs/WORKSTREAMS.md lines 577 and 576), the comb report (branch beezy-ops/sonnet-comb-mod33, beezy-docs/research_notes/mod33-comb/REPORT.md and INVENTORY.md), the code snapshot (branch preserve/mod33-drive-sim-v2-20261207, commit 0af6d9c5), and an older, different engine's analysis (docs/analysis/nfl_drive_simulator_2026-11-05.md).

Decision this unblocks: the Neon design review the framework requires on this lane (a ruling file for the row; the checker's OWED-NEON half), and the design of the next version. The row says the next version "routes the endgame to a play-level two-minute submodel while the rest of the engine stays drive-atomic" and that a "full 6-item refinement plan" is in the build report. That plan is not on git, so this pack cannot show it. Nothing is built, served, wired, or weighted on the strength of this pack, and nothing places money. The row states "Nothing served or wired."

READ FIRST, before submitting (what contradicts the row, or cannot be seen from git):

1. **Almost none of the lane's own evidence is on git.** The row cites `nfl-drive-sim-v2/PREREG-AMENDMENT.md`, `nfl-drive-sim-v2/BUILD-REPORT.md` and `nfl-drive-sim-v2/decision.tsv`, and the MOD-32 row cites `nfl-drive-sim/PREREG.md`, `nfl-drive-sim/BUILD-REPORT.md` and `nfl-drive-sim/outputs/kill_ledger_row.json`. None of these is on git (searched the registry-refresh base, the repo, and the preservation branch). Every number of the lane's own below is copied from the two registry rows, not re-derived. The preservation branch holds code only (19 paths: `nfl/drive_sim/`, `nfl/drive_sim_v2/`, a CLAUDE.md edit with a test, `deploy/relaunch_mlb_schedulers.py`); its grader reads its data and outputs from `~/workspace/beezy/nfl-drive-sim-v2/`, a desktop/VM path, so no graded output is on git.
2. **The row cites no Neon ruling and no comb.** The comb was run on Dec 27 (branch beezy-ops/sonnet-comb-mod33) and its REPORT.md states the registry note is "owed" and not yet recorded on the MOD-33 row. This pack therefore treats the comb as landed on its branch only.
3. **The bars the row says it inherits are not on git in one place.** The row says its bars are "inherited verbatim from MOD-32's preregistration / RUL-20261203-C, unmoved". The string RUL-20261203-C appears only in the MOD-32 and MOD-33 registry rows. The only RUL-20261203 file on git (beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md) covers five NBA and NHL families (NBA steals, NBA blocks, NHL skater points, NHL blocked shots, NBA period lines) and contains no NFL or drive-simulator section; a case-insensitive search of the whole file for "drive" and "NFL" returns zero lines. PREREG.md is not on git. So the bars below are only the numbers the two rows quote, in fragments; the full list, and which fragment is a "bar" versus a "kill line" versus a reference, cannot be reconstructed from git. See Question 1.
4. **The row says the pass-earn gate "fails 3 of 4 prongs (blend met)" and never lists the four prongs.** From the row's own narrative the prongs look like accuracy (margin and total RMSE), shape, calibration, and blend, but that is my reading and is unproven.
5. **Kill lines appear crossed while the status is "in refinement".** The MOD-32 row records the simulated OT rate miss as "6.43pp, kill line 2.0pp" and the MOD-33 row records it as "+6.40pp" and "essentially unmoved". The MOD-32 row also records margin RMSE "bar 12.95, Kalman 13.27, kill at 13.10" and the v1 value 13.354; MOD-33 reports 13.289, which is above the stated bar, above the stated "Kalman" reference (13.27) and above "kill at 13.10". The MOD-33 row does not say whether the 13.10 and 2.0pp lines were crossed or how that squares with continuing; it gives the reason for continuing as "owner posture Dec 3, 2026: refinement over closure". I do not know what "kill at 13.10" means exactly (that the lane is killed if RMSE is above it, or something else) and have not assumed. MOD-32's row also says "kill 4 not hit" (alt-rung uplift), so the kill lines are numbered in the PREREG, which I cannot see.
6. **Small number differences between the two rows that are probably different runs, not errors.** MOD-32 (raw v1) spread ECE 0.062, MOD-33 reports "0.061 to 0.031" for v2 raw to calibrated; MOD-32 exact-3 12.11% (v1 raw), MOD-33 12.06% (v2); MOD-32 SD ratio 0.654, MOD-33 0.689; MOD-32 total slope 0.016, MOD-33 totals slope 0.074; MOD-32 simulated OT 12.61%, MOD-33 12.58%; the MOD-33 row's "exact-3 collapsed 11.94% to 5.94%" is for the reverted shift-plus-temperature variant, not v1. I did not re-derive any of these.
7. **An older, different engine exists on git and the row does not cite it.** docs/analysis/nfl_drive_simulator_2026-11-05.md (branch feat/nfl-drive-simulator, code `nfl/sim/`, "Leave it off", never wired) reports the same key-number symptom on a different engine and sample. It is listed as context in Fact 5 and is not evidence about MOD-33.

## Verified state (what was read, from git, Dec 27, 2026)

- The MOD-33 and MOD-32 registry rows on the base beezy-ops/sonnet-registry-refresh (both in beezy-docs/WORKSTREAMS.md).
- The comb REPORT.md and INVENTORY.md on beezy-ops/sonnet-comb-mod33.
- The preservation branch origin/preserve/mod33-drive-sim-v2-20261207 (one commit, 0af6d9c5, "PRESERVE (MOD-33): snapshot of the drive-sim v2 local workspace in mlb-betting-main", +3,258/-4 across 19 paths). I read the headers of `nfl/drive_sim_v2/grade_v2.py` and `calibration.py` only. The row says PR #402 is open and unmerged (preservation only, "not a merge candidate"); I did not check the PR's state after Dec 7 (no GitHub access).
- The older engine's analysis (docs/analysis/nfl_drive_simulator_2026-11-05.md) and the contest-sportsbook key-number experiment (docs/analysis/contest_sportsbook_experiments_2026-11-17.md, section 3).
- The Dec 27 Neon ruling beezy-docs/argon-rulings/2026-12-27-exact-strike-prot-anchored-ladder-NEON-RULING.md, Question 3 (football key-number spec), as context only.

## Fact 1: the row's bar and status, quoted from the registry (numbers and dates verbatim)

MOD-33 status, first words: "BELOW BAR Dec 3, 2026, in refinement (owner posture Dec 3, 2026; bars inherited verbatim from MOD-32's preregistration / RUL-20261203-C, unmoved; v2 preregistration amendment + hillclimb protocol in nfl-drive-sim-v2/PREREG-AMENDMENT.md, attempt log in nfl-drive-sim-v2/decision.tsv). Graded on the full 2021-2025 walk-forward (1,359 games): pass-earn gate fails 3 of 4 prongs (blend met)."

The row carries several bars and thresholds, each as the row states it (all in the registry rows; the full list is in PREREG.md, which is not on git):

- Margin accuracy, MOD-32 row: "margin RMSE 13.354 (bar 12.95, Kalman 13.27, kill at 13.10)". MOD-33 row: "margin RMSE 13.354 to 13.289 pooled (paired 2021-2024 13.440 to 13.319, past noise)".
- Total accuracy: MOD-33 row: "total RMSE unmoved at 13.475 vs the 13.40 bar"; MOD-32 row: "total RMSE 13.475 (bar 13.40, under the 13.55 kill line)".
- SD ratio: MOD-33 row: "SD ratio 0.689 passes". The threshold is not stated in either row.
- Shape: "exact-3 12.06% vs the [12.6%, 16.6%] band" (MOD-32: "actual 14.64%"), "exact-7 met at -1.89pp" (MOD-32: "exact-7 inside its +/-2pp bar"), "P3/P2 3.55" (MOD-32: 3.54), "drives/game met", "OT 12.58% vs 6.18% actual (+6.40pp)" (MOD-32: "miss 6.43pp, kill line 2.0pp"), and "final-2:00 points low both halves".
- Calibration, MOD-33 row: "no market clears Tier-2 (spread 2 of 3 criteria, ECE 0.031 vs 0.022)". The three Tier-2 criteria are not listed in either row. (The Dec 1 ladder, quoted in the MOD-03 pack on its branch, reads Tier 2 as n >= 2,000 graded lines, slope in [0.80, 1.15], level bias <= 1.5pp, and a blend weight in [0.15, 0.40]; this is a different lane's quotation of a program ruling and I did not verify it applies here.)
- Blend, MOD-32 row: "spread w* 0.40 with uplift vs a near-degenerate coin-flip baseline (disclosed), ML w* 0.00, total w* 0.08; alt-rung uplift positive on 11 of 12 rung-sides, so kill 4 not hit". The MOD-33 row says only "(blend met)".
- Win-probability leg, MOD-33 row: "WP leg (a) re-grade: raw v2 surface log loss 0.4884 on 5,707 states from 2025 (bar 0.5100 met), wobble below-bar at 6.88pp worst substantive vs the 3.0pp bar." MOD-32 row: "WP log loss 0.4890 on 5,707 states from the 2025 season, beating the 0.5100 bar and the nflverse 0.5000 reference, but its wobble prong fails (25.0pp as computed on a one-state bin; worst substantive bin 8.7pp), so v2-Live leg (a) fails too."
- Not reached: "Executable-line leg never reached (forward gate by the preregistration's advance decision)."

## Fact 2: the landed evidence, as the registry records it (labels as the source gives them)

All figures below are "graded on the full 2021-2025 walk-forward (1,359 games, 100% out-of-time, 20,000 sims/game)" per the MOD-32 row, i.e. realized outcomes and paper, with no live or executable result. The strength-layer hyperparameters were "tuned on 2020 only". Nothing is a forward or live number. Source for each figure: the two registry rows; the BUILD-REPORT and decision.tsv are not on git.

Kept fixes:
1. Strength layer rebuilt as opponent-adjusted EPA/play plus success-rate ratings (tuned on 2020 only: half-life 120d, lambda 3200, gamma 1.0, QB mult 0.65). Margin RMSE 13.354 to 13.289 pooled (paired 2021-2024 13.440 to 13.319, "past noise"); total RMSE unmoved at 13.475 against the 13.40 bar; SD ratio 0.689 "passes".
2. Calibration layer, narrowed form: per-fold causal Platt on ML and spread probabilities only, PMF untouched. Spread ECE 0.061 to 0.031 and slope 1.415 to 0.987 pooled ("paired past noise"); ML slope 1.376 to 0.829. No market clears Tier-2 (spread 2 of 3 criteria, ECE 0.031 vs 0.022). Totals calibration untouched and worst (slope 0.074) "because its conditional probability is near-degenerate".

Reverted after measurement:
- Fix 3, endgame response-possession state: sim OT 12.62% to 12.55%, "0.08pp of a 6.4pp miss"; "guard regression".
- The locked shift-plus-temperature calibration: "collapsed exact-3 11.94% to 5.94%".
- Temperature-only and all-market Platt variants (no numbers in the row).
- WP isotonic smoothing: "log loss 0.5023 and worst substantive wobble 7.87pp vs raw 0.4884 / 6.88pp".

Shape after v2: exact-3 12.06%, exact-7 met at -1.89pp, P3/P2 3.55, drives/game met, OT 12.58% vs 6.18% actual (+6.40pp), final-2:00 points low in both halves, "all essentially unmoved from v1". The row gives no numeric final-2:00 gap.

Architecture result as the row states it, measured: "the residual tie mass is not recoverable from any drive-level state (strength fix moved OT <0.1pp; response state 0.08pp); it lives in within-drive tempo/play selection, so the next version routes the endgame to a play-level two-minute submodel while the rest of the engine stays drive-atomic".

Variants tried against the 2021-2025 grade, so far as the row names them: 2 kept (strength layer, narrowed Platt) and 5 reverted (Fix 3, shift-plus-temperature, temperature-only, all-market Platt, WP isotonic), 7 named items. The strength layer's tuning grid size and the full "hillclimb" attempt log (decision.tsv) are not on git, so the true count of variants scored is unknown; the row states no multiple-testing treatment.

## Fact 3: the v1 record (MOD-32 row, same grade window, for comparison)

Hard bars 1, 2 and 3 all missed. Exact-3 12.11% vs [12.6%, 16.6%] (actual 14.64%); exact-7 inside +/-2pp; P3/P2 3.54; OT 12.61% vs 6.18% (miss 6.43pp, kill line 2.0pp); final-2:00 points low in both halves. Margin RMSE 13.354, total RMSE 13.475, SD ratio 0.654. Calibration ECE 0.046 / 0.062 / 0.077 (market order not given; spread 0.062 is inferred from the v2 row's 0.061) and total slope 0.016. WP log loss 0.4890, wobble 25.0pp on a one-state bin, 8.7pp worst substantive. Diagnosis stated in the row: "pregame strengths too shrunk to price games, scoring ~2 pts/game low, and endgame tie mass is a play-level tempo coupling that drive atomicity cannot represent." Preregistration "six dated build deviations" are in PREREG.md (not on git).

## Fact 4: the comb verdict and borrow list (beezy-docs/research_notes/mod33-comb/REPORT.md, branch beezy-ops/sonnet-comb-mod33)

Verdict, as the comb states it: "Pass on adoption. Borrow ideas (two primary, two minor). Nothing found beats what we run." Scope: 13 repos read (6 in depth), 92 distinct repos recorded, 13 of 14 repo searches and 2 of 4 code searches used (two code searches failed on a rate limit and were not retried). Every repo number is the repo's own claim, not reproduced. No evidence contradicts the row; the comb notes the field is thin (most repos created in 2026, most unlicensed, none reports exact-3, exact-7, OT rate or final-two-minute points) and that the best public simulator (ISUNick) loses to the closing line on Brier in every season by its own table. The comb did not see the lane's own build report either.

Borrows, each a reimplementation from our own banks (no code copied, no one contacted), each with the settling test the comb gives:

- **B1 (primary, calibration and shape): per-integer margin reweighting on the simulator's own PMF** (idea from the unlicensed greerreNFL/nfelotranslation Key module: observed-over-expected ratios for 40 integers, credibility-weighted, decayed across seasons, win probability held fixed, renormalized). Settling test: per fold, fit ratios on the simulator's own PMF versus realized margins from earlier seasons only, apply to the held-out season, keep the ML probability fixed; score exact-3 and exact-7 against the band, margin PMF log score on actual margins (paired, past noise vs raw), and spread ECE after the existing Platt step. Kill if the exact-3 gain is bought with a worse margin PMF log score or a worse spread ECE. The comb's own stated cost: it "patches the symptom, not the cause", and whether a post-hoc PMF layer is acceptable under the preregistration is "an owner decision". The comb's source figures for the target: pooled 2006-2025 5,011 games, exact-3 731 observed against 244.7 expected under its baseline, exact-7 435 against 225.9 (claims, not verified); 731/5,011 = 14.6% agrees with the row's 14.64% over 2021-2025.
- **B2 (primary, planned two-minute submodel): hierarchical play-level back-off tables for the half-end game** (idea from the unlicensed ISUNick play-by-play simulator: tables for half snaps, timeouts, spikes, late-game 4th down, built with a ladder of keys from specific to general and a minimum play count per level). Settling test: build the tables per test season from earlier seasons only, replay the final two minutes of each half and overtime from real game states in 2021-2025, and score final-2:00 points per half, OT rate, and first-possession win rate against actual (the comb cross-checks a claim of 86 first-possession wins in 145 decided overtime games, 59.3%, from a different repo's document; a claim, not verified). Kill if the OT miss stays above the 2.0pp kill line or final-2:00 points do not move toward actual. The comb's own caveat: ISUNick reports no OT rate, tie shape or two-minute points, so this is a design template, not evidence that the approach closes the miss; its own game-level results are compressed and behind the market.
- **B3 (minor, strength layer): joint ridge ratings with out-of-sample shrinkage and a long QB window** (ISUNick). Settling test: replace the fixed QB multiplier with a long-window QB term tuned on 2020 only and check paired margin RMSE on 2021-2024 against the row's 13.319. The comb rates the expected value low.
- **B4 (minor, strength layer and totals): a competitive-play filter (drop Q4 snaps once win probability is outside 10-90%; RB4000/edge-picks) and a points-per-drive channel (renenunezg/momentumnfl, MIT).** Settling test: add each as a candidate channel tuned on 2020 only; score paired margin and total RMSE 2021-2024 against 13.319 and the 13.40 total bar; kill on no paired improvement past noise.
- **B5 (convention only): standard-deviation contract** (any published `*_sd` is a standard deviation; a heavier-tailed scale is `sd * sqrt((df - 2) / df)`), tested by a unit test.
- Not borrowed, on purpose (comb): any market-blended step (momentumnfl, jackc625, dylanjaynes, nfl_py3), the market-labelled Recalibrator in nfelotranslation, and RB4000's median shift to market totals. The comb also suggests the generalized-normal shape (pooled beta 1.60) as a read-only diagnostic, not a replacement distribution.
- One check the comb leaves open: what an earlier key-number experiment on this repo actually tested (see Fact 5).

## Fact 5: related evidence on git that the row does not cite

- **Contest key-number weights (docs/analysis/contest_sportsbook_experiments_2026-11-17.md, section 3).** Football, 943 games, a normal margin model on contest alt lines: observed share on |margin| = 3 is 3.8x its neighbours' average, 7 is 3.0x; fitted weights 3 -> 2.51, 7 -> 1.92 (shrunk by eight pseudo-games). Out of sample (fit on first 60 percent, scored on last 40 percent over 20 alt shifts per game): log loss 0.6572 plain normal against 0.6560 weighted, improvement +0.0012, 95% bootstrap -0.0012 to +0.0035. The doc's verdict: "Null result: the gain is inside the noise for both sports." Variants: "1 weight scheme (all margins 1 to 40, shrink 8), then the choice to ship only the 3 and 7 weights for football and none for basketball" (2 choices on the same data). This is a margin-PMF-versus-line problem for a different engine (line-anchored normal), realized outcomes, not the MOD-33 simulator's PMF. It is a different setting from B1 and is cited only so Neon can weigh it.
- **Older drive simulator (docs/analysis/nfl_drive_simulator_2026-11-05.md; `nfl/sim`; held-out 2024, 2025, and 2026 weeks 1-8; ratings-only; 2,000 draws per game).** Game total MAE 10.61 vs the closing line's 10.24, margin MAE 10.17 vs 9.50; cover Brier 0.2559 vs 0.2428 (worse than a coin flip). Key numbers: |margin| = 3 simulated 7.5% against 11.7% realized (ratio 0.64); 0: 4.1% vs 6.1%; 7: 6.2% vs 7.9%; the five key numbers (3, 6, 7, 10, 14) together 28.4% vs 33.8%. The doc attributes the miss to "no end-of-game strategy ... and no coaching-driven tie-breaking behaviour". Different engine and sample; accuracy evidence only, "validated: false".
- **Dec 27 Neon ruling, Question 3 (beezy-docs/argon-rulings/2026-12-27-exact-strike-prot-anchored-ladder-NEON-RULING.md).** A pre-registered football key-number spec on the pregame spread ladder, key numbers {3, 4, 7, 10} (secondary {6, 14}), set for pricing exposure, not for the simulator; its activation waits on a pregame NFL spread ladder measurement (per the shopping list). Listed only because it names the same integers.

## Landed grade (filled from the registry rows; per-fold and per-market detail is not on git)

| Measure | Bar or reference as the row states it | v1 (MOD-32 row) | v2 (MOD-33 row) | Label |
|---|---|---|---|---|
| Margin RMSE, pooled 2021-2025 | bar 12.95; Kalman 13.27; kill at 13.10 | 13.354 | 13.289 | walk-forward, paper |
| Margin RMSE, paired 2021-2024 | none stated | 13.440 | 13.319 | walk-forward, paper |
| Total RMSE | bar 13.40; kill line 13.55 | 13.475 | 13.475 | walk-forward, paper |
| SD ratio | not stated | 0.654 | 0.689 | walk-forward, paper |
| Exact-3 share (actual 14.64%) | band [12.6%, 16.6%] | 12.11% | 12.06% | walk-forward, paper |
| Exact-7 | within +/-2pp | inside bar | -1.89pp | walk-forward, paper |
| P3/P2 | not stated | 3.54 | 3.55 | walk-forward, paper |
| OT rate (actual 6.18%) | kill line 2.0pp on the miss | 12.61% (miss 6.43pp) | 12.58% (+6.40pp) | walk-forward, paper |
| Final-2:00 points | not stated | low both halves | low both halves | no number on git |
| Spread ECE / slope | Tier-2 ECE 0.022 | ECE 0.062 (inferred), slope 1.415 | ECE 0.031, slope 0.987 | walk-forward, paper |
| ML slope | not stated | 1.376 | 0.829 | walk-forward, paper |
| Total slope | not stated | 0.016 | 0.074 | walk-forward, paper |
| Blend w* (spread / ML / total) | not stated | 0.40 / 0.00 / 0.08 | "blend met", no numbers | walk-forward, paper |
| WP log loss, 5,707 states, 2025 | bar 0.5100; nflverse ref 0.5000 | 0.4890 | 0.4884 (raw) | walk-forward, paper |
| WP wobble, worst substantive bin | bar 3.0pp | 8.7pp (25.0pp on a one-state bin) | 6.88pp | walk-forward, paper |
| Executable-line leg | forward gate | not reached | not reached | none |

Per-fold values (2021 to 2025), per-market ECE for v1 (three values are in the MOD-32 row, order not stated), the final-2:00 numbers, the six-item refinement plan, kill_ledger_row.json and decision.tsv are not on git and are left blank here. No number was estimated.

Re-grade table for whatever the next version is (blank; to be filled only after Neon names the bar, from the desktop or VM runs the preservation code writes to `~/workspace/beezy/nfl-drive-sim-v2/outputs/`):

| Measure | Bar named by Neon | Baseline (v2 raw) | Next version | Paired delta and interval |
|---|---|---|---|---|
| Exact-3 / exact-7 | | | | |
| OT rate miss | | | | |
| Final-2:00 points, per half | | | | |
| Margin and total RMSE | | | | |
| Spread ECE / slope | | | | |

## Questions for Neon

1. **Which bars and kill lines govern.** The row inherits "bars ... unmoved" from a preregistration that is not on git, and quotes them only in fragments (Fact 1). Reading the fragments: margin RMSE 13.289 is above the stated bar 12.95, above the stated 13.27 reference, and above "kill at 13.10"; the OT miss of +6.40pp is above the stated 2.0pp kill line; the row also records "pass-earn gate fails 3 of 4 prongs (blend met)" with the prongs unlisted. For the next version, (a) which statistics are pass-earn prongs versus kill lines versus references, (b) which of the lines quoted here are the governing ones, and (c) how a crossed kill line and "refinement over closure" are to be read together, so that the next version has one bar to be graded against. If the answer needs the PREREG text, say which sentences are needed and Iggy can paste them from the VM.
2. **Is the play-level two-minute submodel the right next step, and what is its settling bar?** Evidence for the row's choice: the strength-layer rebuild moved the OT miss by under 0.1pp and the response-possession state by 0.08pp of a 6.4pp miss, so "the residual tie mass is not recoverable from any drive-level state" (Fact 2). Candidate designs on the table: the row's play-level submodel (B2; comb: template only, no public evidence that it closes OT or tie mass) versus a post-hoc margin-PMF layer (B1; Question 3). What should the submodel's pre-registered settling test be: which statistics (OT rate, final-2:00 points per half, exact-3 and exact-7), which seasons, what size of miss closed, and what counts as a null?
3. **Is a post-hoc per-integer margin layer admissible under this design?** The narrowed calibration layer deliberately leaves the PMF untouched; a shift-plus-temperature PMF calibration was tried and reverted ("collapsed exact-3 11.94% to 5.94%"). B1 (Fact 4) is a different mechanism (adds mass at specific integers) that has not been tried on this simulator. The only measured analogue on git is the contest key-number experiment (Fact 5: +0.0012 log loss, 95% interval -0.0012 to +0.0035, a null, on a different engine, 943 games, 2 variant choices). Is B1 permitted in this lane, and if permitted does it pass the shape prong or only mask the cause (the comb's own caution)? Is the paired margin PMF log score the right guard against a layer that fixes exact-3 by overfitting?
4. **Is 2021-2025 still an untouched grade for the next version, and what multiplicity applies?** The row grades all of 2021-2025 (1,359 games) and tuned the strength layer on 2020 only. The same 2021-2025 window has now scored at least 7 named items (2 kept, 5 reverted; Fact 2) plus an attempt log (decision.tsv) whose length is not on git. The row names no sealed holdout and no vault. May the next version be scored on 2021-2025 again, or must a window be held out (for example the 2026 season to date, which the older engine's analysis used partly, or a forward set)? What multiple-testing treatment applies to the number of variants already scored? (The count above is only what the row names; the true count is unproven.)
5. **Calibration prong, per market.** Spread calibration moved to ECE 0.031 and slope 0.987 against the Tier-2 ECE of 0.022; ML slope is 0.829 with an ML blend weight of 0.00 on v1; the totals slope is 0.074 and the row says it is near-degenerate because the conditional probability is near-degenerate. Should the totals calibration prong be graded as written (it cannot be calibrated if its probability barely varies), graded differently, or excluded from the pass-earn gate? If the spread prong at ECE 0.031 is "2 of 3 criteria", which criterion is missed besides ECE (not stated in the row)?
6. **Win-probability leg (a): which wobble statistic governs?** MOD-32 reports wobble 25.0pp on a one-state bin and 8.7pp on the worst substantive bin; v2 raw reports 6.88pp worst substantive against a 3.0pp bar, and the WP log loss clears 0.5100 at 0.4884. WP isotonic smoothing was tried and reverted (log loss 0.5023, wobble 7.87pp). Is the bar to be read as worst substantive bin (and what minimum bin size is substantive: not stated on git), a pooled or weighted statistic, or something else? Should leg (a) be pursued in this lane or parked until the endgame model exists?
7. **What the ruling unblocks and the preservation snapshot.** Does the ruling file for this row cover the design of the next version only, or also the disposition of the already-built v2 (BELOW BAR, kept strength layer and Platt layer, nothing served)? The v2 code lives only on the preservation branch (PR #402, "preservation only, not a merge candidate"); is that state acceptable while the next version is designed, or should it be treated as a separate decision?

## What is NOT being asked

- No serving, wiring, flag, scheduler or deploy decision. The row records "Nothing served or wired", and this pack does not ask for that to change.
- No adoption of any public repo or code. Every borrow is a reimplementation from our own data; no repo owner is contacted.
- No change to the lane's bars on the basis of this pack. Question 1 asks which bar governs, not whether to loosen it.
- No question about pricing the NFL spread ladder, the football key-number correction for exact-strike pricing, or RFQ (ruled Dec 27 in the exact-strike ruling; mentioned only because it names the same integers).
- No NBA, NHL or MLB model question, and no question about MOD-32's closed v1 beyond what is needed to read v2.

## What I did not check

- Anything on the desktop or VM: PREREG.md and PREREG-AMENDMENT.md, both BUILD-REPORTs, decision.tsv, kill_ledger_row.json, the graded parquets and the checkpointed per-fold simulations. I read only the two registry rows for these, and the figures in this pack are copied from them.
- The RUL-20261203-C ruling text, which I could not find on git (READ FIRST 3). It may exist on the VM at `~/workspace/beezy/argon-rulings/`.
- Whether the row's "four prongs" are what I inferred (READ FIRST 4), and what "kill at 13.10" means (READ FIRST 5): unproven.
- The code on the preservation branch beyond the headers of `grade_v2.py` and `calibration.py`; nothing was run, and the leakage and fold construction of the v2 grader are unchecked.
- The state of PR #402 and the preservation branch after Dec 7 (no GitHub access; the Dec 26 branch audit lists the branch with PR #402 open and a local line diverged by 1 local-only and 2 remote-only commits).
- Any claim in the comb report: all repo numbers are the repos' own claims, and I did not re-read the repos.
- Whether the contest key-number weights and the old `nfl/sim` engine's key-number miss are comparable to the v2 simulator's: different engines and samples, unproven.
- I changed nothing in WORKSTREAMS.md and wrote no code; this file is the only change.
