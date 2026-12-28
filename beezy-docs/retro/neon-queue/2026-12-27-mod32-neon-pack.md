# Neon consult pack: MOD-32 mod-nfl-drive-v1 (NFL drive-level game simulator), BELOW BAR, framework gate open

Date: Dec 27, 2026. Registry: MOD-32 mod-nfl-drive-v1 (MOD-NFL-DRIVE-v1); the framework checker lists it OWED-BOTH (comb not cited, Neon ruling not cited), per FRAMEWORK-BACKFILL-2026-12-18.md and its Dec 26 addendum. Related, as the registry names them: MOD-33 mod-nfl-drive-v2 (MOD-NFL-DRIVE-v2, the refinement), RUL-20261203-C (the row's "design of record"). Comb: beezy-ops/sonnet-comb-mod32, beezy-docs/research_notes/mod32-comb/REPORT.md (and INVENTORY.md); the MOD-33 comb (beezy-ops/sonnet-comb-mod33) is read only for cross-reference.

Decision this unblocks: the Neon design review pass that lifts the OWED-BOTH flag on MOD-32 (together with the comb, which now exists on a branch but is not yet cited on the row), and the answer to what MOD-32's status should read now that MOD-33 is the live refinement. Nothing is built, served, wired, or weighted on the strength of this pack, and nothing places money. The row says "Nothing served or wired" for MOD-33 and its own executable-line leg "never reached".

This is a full pack, not a skip recommendation. Question 1 asks whether MOD-32 needs its own ruling at all or can be ruled together with MOD-33; that is the skip-shaped question, and it is first.

READ FIRST, before submitting:

1. **The artifacts the row cites are not on git.** The row's artifact column is "nfl-drive-sim/PREREG.md; nfl-drive-sim/BUILD-REPORT.md", with outputs "incl. kill_ledger_row.json in nfl-drive-sim/outputs/". No file under any `nfl-drive-sim/` path exists on any origin branch I searched (all of origin/*, including main and the registry refresh). They live in ~/workspace/beezy/nfl-drive-sim/ on the VM or desktop. So every bar number below that is not also in the row text is unproven, and the numbering of the "hard bars 1, 2, and 3" (which criterion is bar 1, 2, 3) is not stated anywhere I can read. The row groups its numbers as "Shape first", "Accuracy", "Calibration"; I do not assume those are bars 1, 2, 3 in that order.
2. **On the row's own numbers, two kill lines look crossed, yet the status is BELOW BAR "in refinement", not killed.** The row gives kill lines for margin RMSE ("kill at 13.10") and for the OT rate ("kill line 2.0pp"), and a total-RMSE kill line of 13.55 which the total result stays "under". Read the way the total line is read (a kill if the metric is worse than the line), margin RMSE 13.354 is worse than 13.10, and the OT miss 6.43pp is worse than 2.0pp. The row says only that "kill 4 not hit" (alt-rung). It does not say what kills 1 to 3 are or whether they fired; the kill ledger row is on the VM. The status reads as refinement because of "owner posture Dec 3, 2026: refinement over closure". This is my reading of the numbers and is unproven without the PREREG; it is flagged so the pack is not read as saying the lane was in good standing. See Question 2.
3. **The ruling the row names as the design of record is not on git.** The row cites "RUL-20261203-C" and "the ruling's Dec 9 floor" (which the build overrode "on the owner's order"). The only RUL-20261203 file on git is beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md ("RUL-20261203 (Five Partial Families Refit Design, Dec 3-13 Sequencing & Blend-Only Fleet Doctrine)"). I grepped it: it contains no NFL or drive-simulator content; its only "Dec 9" mention is a sequencing-table row about the NBA Blocks refit. So RUL-20261203-C is a different artifact than anything I can read, and the bars "from RUL-20261203-C" quoted in the code docstrings (below) cannot be checked against their source. No Neon ruling file for MOD-32 exists in beezy-docs/argon-rulings/ or beezy-ops/argon-rulings/ on git.
4. **The built code is on git only as a preservation snapshot, not as a merged lane.** The v1 package (nfl/drive_sim/) sits on origin/preserve/mod33-drive-sim-v2-20261207 (snapshot commit 0af6d9c5b, PR #402 as the MOD-33 row states, "preservation only, not a merge candidate"). The MOD-33 row says the snapshot is "exactly as found; no contents edited". I read nfl/drive_sim/grade.py and wp_benchmark.py there. I cannot prove they are the exact versions that produced the MOD-32 numbers: the MOD-33 workspace was built on top of v1, and the snapshot may carry later edits. Where I cite them below I label them "snapshot code".
5. **Two code readings bear directly on how the row's blend numbers should be read** (details in Fact 3). In the snapshot grade.py: (a) the blend weight grid is np.arange(0.0, 0.401, 0.01), so the row's "spread w* 0.40" sits at the top edge of the search grid; (b) for spread and total, the market comparator `p_close` is `normal_cover(line, sigma, line)`, the probability of the over/cover at the market's own main line, which is about 0.5 by construction. That is the "near-degenerate coin-flip baseline (disclosed)" the row mentions. Only the moneyline comparator is a real de-vigged price.
6. **Small row-to-row inconsistencies, flagged not resolved.** (i) The row lists "ECE 0.046/0.062/0.077" without labeling the markets; the MOD-33 row reports spread ECE going "0.061 to 0.031" for the v1 to v2 change, so the middle value is probably spread (0.062 vs 0.061), but which value is which market is not stated on the MOD-32 row. (ii) The MOD-32 row gives total slope 0.016; the MOD-33 row gives "totals calibration untouched and worst (slope 0.074)". The MOD-33 strength-layer fix changed other numbers, so 0.016 to 0.074 may be a real change from that fix, but the MOD-33 row calls the layer untouched. Unproven which.

## The row's status and bar, quoted verbatim from beezy-docs/WORKSTREAMS.md line 576 (ASCII-fied: "+/-" for the plus-minus sign; numbers and dates verbatim)

The row has no separate "Bar" field; the bars sit inside the status cell. Quoted in sections, in row order.

Status:

> BELOW BAR Dec 3, 2026, in refinement as MOD-33 (owner posture Dec 3, 2026: refinement over closure; built same day on the owner's order, overriding the ruling's Dec 9 floor; design of record RUL-20261203-C; preregistration and six dated build deviations in nfl-drive-sim/PREREG.md).

Grading frame:

> Graded on the full 2021-2025 walk-forward (1,359 games, 100% out-of-time, 20,000 sims/game): hard bars 1, 2, and 3 all missed.

Shape bars and results:

> Shape first: simulated P(|margin|=3) 12.11% vs the [12.6%, 16.6%] band (actual 14.64%), exact-7 inside its +/-2pp bar, P3/P2 3.54, but simulated OT rate 12.61% vs 6.18% actual (miss 6.43pp, kill line 2.0pp) and final-2:00 points low in both halves.

Accuracy bars and results:

> Accuracy: margin RMSE 13.354 (bar 12.95, Kalman 13.27, kill at 13.10) and total RMSE 13.475 (bar 13.40, under the 13.55 kill line); SD ratio 0.654 passes.

Calibration and blend:

> Calibration fails on all three markets (ECE 0.046/0.062/0.077; total slope 0.016). Blend: spread w* 0.40 with uplift vs a near-degenerate coin-flip baseline (disclosed), ML w* 0.00, total w* 0.08; alt-rung uplift positive on 11 of 12 rung-sides, so kill 4 not hit.

Win-probability (WP) leg:

> Banked positive: the drive-boundary state engine scores WP log loss 0.4890 on 5,707 states from the 2025 season, beating the 0.5100 bar and the nflverse 0.5000 reference, but its wobble prong fails (25.0pp as computed on a one-state bin; worst substantive bin 8.7pp), so v2-Live leg (a) fails too.

Diagnosis and the unreached leg:

> Diagnosis: pregame strengths too shrunk to price games, scoring ~2 pts/game low, and endgame tie mass is a play-level tempo coupling that drive atomicity cannot represent. Executable-line leg never reached (forward gate by the preregistration's advance decision).

Which bar governs is Question 3: the row carries the "hard bars 1, 2, 3" (numbers above), separate kill lines, a four-part blend/uplift check, the WP leg with its own bar, and an executable-line forward leg whose bar is not stated in the row.

## Fact 1: what the lane is (from the row and the snapshot code)

MOD-32 is a drive-level Monte Carlo for NFL games. The snapshot code (nfl/drive_sim/grade.py) simulates each game 20,000 times (N_SIMS = 20,000, split 10,000 each over the two possible opening receivers), from causal pregame team strengths, and prices margin, total, moneyline and alt rungs from one joint score distribution. Its 5-fold walk-forward is by season (folds 2021 to 2025), each fold fit on seasons strictly before it. It is a research lane: not served, no price enters the model.

The row says the build was "built same day on the owner's order" (Dec 3, 2026), overriding a ruling floor of Dec 9, with "six dated build deviations" recorded in the PREREG (not on git, so the six deviations are not readable here).

## Fact 2: the landed grade, as the row records it (registry row only; the results files are not on git)

All numbers below are the MOD-32 row's own. They are paper accuracy and calibration numbers from a walk-forward over 1,359 games (2021 to 2025 seasons, each season scored by a model fit on earlier seasons only). They are not a sealed holdout (the same 1,359 games later graded MOD-33's variants, see Fact 5), not live, not realized, and carry no executable-price evidence. No CLV, no ROI, no forward record.

Shape (target is the real NFL margin distribution):
- Simulated P(|margin| = 3): 12.11%; the row's band is [12.6%, 16.6%]; actual 14.64%. Below the band.
- Exact-7: "inside its +/-2pp bar" (the MOD-33 row later reports it at -1.89pp for v2; the v1 value is not stated in the row).
- P3/P2: 3.54 (no bar stated in the row).
- Overtime rate: simulated 12.61% vs actual 6.18% (miss 6.43pp; kill line 2.0pp).
- Final-2:00 points: low in both halves (no numbers in the row; the grader computes the simulated and actual per-game final-2:00 points by half).

Accuracy:
- Margin RMSE 13.354; bar 12.95; Kalman reference 13.27; kill at 13.10.
- Total RMSE 13.475; bar 13.40; kill line 13.55.
- SD ratio 0.654, "passes". In the snapshot code this is `sd_etotal_ratio`, the std of the simulated game-mean totals divided by the std of the market total lines (a dispersion check on the projected totals), with no threshold in the code; the threshold is in the PREREG (not on git).

Calibration (per market, against realized outcomes, non-push, non-tie as the grader conditions):
- ECE 0.046 / 0.062 / 0.077 (market labels unstated, see READ FIRST 6); total slope 0.016. Fails on all three markets.

Blend (the sim probability blended into a market-implied probability, weight chosen per market, uplift bootstrapped):
- Spread w* 0.40; ML w* 0.00; total w* 0.08. Alt-rung: log-loss uplift positive on 11 of 12 rung-sides (the grader's rungs are 2.5, 3.0, 3.5, 6.5, 7.0, 7.5, each for home and away). The alt-rung comparator is a normal-converted close, not a posted alt price.

WP leg (the 2025 drive-boundary benchmark, the one banked positive):
- WP log loss 0.4890 on 5,707 states from the 2025 season; bar 0.5100; nflverse reference 0.5000. The snapshot code's docstring states the bar as "log loss <= 0.5100 with mid-decile wobbles <= +-3.0pp" (RUL-20261203-C sec. 4C, preregistered), and the MOD-33 row states the wobble bar as 3.0pp. The row's v1 wobble: 25.0pp on a one-state bin, 8.7pp on the worst substantive bin.
- Out-of-time: the 2025 fold model is fit on seasons before 2025 (snapshot code). Each state is a drive start inside a game, so the 5,707 states are correlated within games; the number of 2025 games is not on git.

Not reached: the executable-line leg. The snapshot grade.py docstring says it "is a forward gate by preregistration (no timestamped tape exists for 2021-2025) and is reported as NOT RUN here". No forward record exists on git.

## Fact 3: how the snapshot code computes the blend, wobble and comparator (read from nfl/drive_sim/grade.py and wp_benchmark.py on the preservation branch)

- Blend weight grid: w from 0.00 to 0.40 in steps of 0.01, chosen to maximize mean log likelihood of `w * p_sim + (1 - w) * p_close` on the same graded games (in-sample over the 1,359 games; the uplift lower bound is a 2,000-draw bootstrap of the paired log-loss difference at the chosen w). A reported w* of 0.40 is the grid ceiling; the unconstrained optimum is not on git.
- Comparator by market: moneyline uses the real de-vigged closing moneyline. Spread and total use `normal_cover(line, sigma, line)`, with sigma the standard deviation of (margin + spread) or (total - total line) over earlier seasons: the probability of the over or cover at the market's own number, about 0.5 for every game. For these two markets the "uplift vs the market" is therefore uplift versus a near-constant 0.5, which the row calls "near-degenerate coin-flip baseline (disclosed)". The ML result (w* 0.00) is the one comparison against a real price.
- WP wobble: the WP benchmark takes states with 0.25 <= wp <= 0.75, bins by int(wp * 20) (bins 0.05 wide), and takes the maximum over bins of |mean outcome minus mean WP| with no minimum count per bin. A bin holding one state can therefore return a very large value; this is where the row's "25.0pp as computed on a one-state bin" arises, and the "worst substantive bin 8.7pp" is a different, not-in-code figure whose substantive cutoff is not stated. WP is scored with 2,000 sims per state (N_SIMS = 2,000 in wp_benchmark.py), not the 20,000 of the game grade; probabilities are clipped to [0.001, 0.999]; a tied final counts as 0.5.

All three readings are from snapshot code and are unproven as the exact code behind the Dec 3 numbers.

## Fact 4: the comb verdict and borrow list (beezy-docs/research_notes/mod32-comb/REPORT.md on origin/beezy-ops/sonnet-comb-mod32, Dec 27, 2026)

The comb was read-only public inspection of public NFL drive/play simulators; nothing cloned, nothing run, no owner contacted. It found no contradiction with the row. Headline verdict as the comb states it: pass on every repo as a model; borrow four to five ideas, mostly process and diagnostics; nothing found beats what the lane runs. About 60 distinct repos surfaced; one (ISUNick/NFL-Play-by-Play-Game-Simulator) is a play-level simulator with a walk-forward comparison against the closing market over 2021 to 2025; its own README says it loses to Vegas in every season, its committed 2025 summary shows mean simulated total 43.52 vs real 45.88 and simulated margin SD 12.08 vs real 14.35 (the repo's claims, not verified, no license file despite a README "MIT" line). The comb reads that as the same two symptoms the row diagnoses (about 2 points per game low, under-dispersed margins), reproduced by an independent play-level engine, and calls that mild support for "play-level tempo/strength information rather than a bug in the drive engine" (an inference from two engines; not tested). No repo reports an overtime rate against actual. The drive-boundary approach has no serious public counterpart. dgrifka/nfl_simulator (MIT) claims about 155 overtime games in 2016 to 2025 (the comb computes about 5.7%, ignoring postseason and a different window), consistent with the lane's 6.18% actual and saying the lane's 12.61% simulated rate is the outlier, not the base rate.

Borrow list, each with its settling test (the comb's own wording, condensed; all are reimplementations from the lane's own data, nothing copied):

1. Per-season league scoring-level re-anchor, causal (idea from ISUNick's `era_fit.py`, named, not read). Before each walk-forward season, fit one league-wide scoring multiplier on the prior season only and apply it to per-drive scoring. Settling test: on the 1,359-game walk-forward, mean simulated total vs mean actual total, and total RMSE (bar 13.40, kill 13.55), paired against the current engine on identical games with a day- or week-clustered bootstrap interval; keep only if the interval excludes zero. The comb's cautions: a global level shift cannot fix the OT overshoot, and may move the exact-3 and exact-7 shape bars, so re-grade shape too. The comb ranks this the only borrow that could move a hard bar, "a guess from a two-engine coincidence".
2. Causal two-stage calibration scored season by season (ISUNick's `platt.py`). Settling test: totals ECE and slope on the walk-forward, paired against the current totals path. The comb calls it low priority, likely a null (MOD-33 already has per-fold causal Platt on ML and spread).
3. OT base rate from a second source, plus an explicit OT diagnostic row (dgrifka doc 16 claims). Report the sim OT rate separately by game state at the 2:00 mark and by half, to give a play-level endgame submodel a preregistered OT target, with a "do not claim the 2025 overtime-rule era" note (the author's own power result: 16 games cannot test the rule change). Settling test: the lane's own OT count by season from its bank; no external data.
4. Drive-engine diagnostic checklist (from aryarksub/NFL_Markov's metric columns): first-down Brier and log loss, drive final-state accuracy, drive points MAE/RMSE against real drives, by half. Settling test: process, not statistical; each metric on the walk-forward next to its naive baseline.
5. Process: preregistration git-ancestry test and an interval-coverage instrument that can fail (dgrifka docs 10 and the commit-ancestry tests; jackc625's lock rule). Settling test: process only; the next preregistration in the NFL sim lane ships with the ancestry test or does not ship.

Briefs for owner contact: none; the comb notes ISUNick's missing LICENSE file is irrelevant because only ideas are reimplemented.

## Fact 5: what happened after MOD-32 (MOD-33 row only; its artifacts are not on git)

From the MOD-33 row (WORKSTREAMS.md line 577), same 1,359-game walk-forward, bars "inherited verbatim ... unmoved":
- Kept: (1) strength layer rebuilt as opponent-adjusted EPA/play and success-rate ratings (tuned on 2020 only): margin RMSE 13.354 to 13.289 pooled (paired 2021 to 2024 13.440 to 13.319), total RMSE unmoved at 13.475 vs the 13.40 bar, SD ratio 0.689. (2) per-fold causal Platt on ML and spread probabilities only: spread ECE 0.061 to 0.031 and slope 1.415 to 0.987; ML slope 1.376 to 0.829; "no market clears Tier-2" (spread 2 of 3 criteria, ECE 0.031 vs 0.022).
- Reverted after measurement: endgame response-possession state (sim OT 12.62% to 12.55%, 0.08pp of a 6.4pp miss); locked shift+temperature calibration (exact-3 collapsed 11.94% to 5.94%); temperature-only and all-market Platt variants; WP isotonic smoothing (log loss 0.5023, worst substantive wobble 7.87pp vs raw 0.4884 / 6.88pp).
- Result: OT 12.58% vs 6.18% actual (+6.40pp), exact-3 12.06% vs the same band; "the residual tie mass is not recoverable from any drive-level state"; the next version routes the endgame to a play-level two-minute submodel. Pass-earn gate "fails 3 of 4 prongs (blend met)"; WP leg (a) re-graded: raw v2 log loss 0.4884 on 5,707 states, wobble 6.88pp worst substantive vs the 3.0pp bar. Attempt log: nfl-drive-sim-v2/decision.tsv (not on git).
- Variant count on the same graded window, per the row text only: 2 kept fixes and 5 reverted variants (response-possession state, shift+temperature, temperature-only, all-market Platt, WP isotonic), so at least 7 measured against the same 1,359 games. The true count (the hillclimb protocol and decision.tsv) is not on git and may be higher.

## Questions for Neon

1. **Does MOD-32 need its own ruling?** MOD-32 is the as-built v1 (status BELOW BAR Dec 3, built and graded Dec 3, per the row); MOD-33 inherits its architecture and bars "verbatim, unmoved" and is the live refinement. The framework gate for MOD-32 needs a Neon ruling file on the row. May one ruling cover MOD-32 as a historical record and MOD-33 as the live row, or is a separate MOD-32 disposition needed ("stands as final", amend, reopen)? Evidence: the two rows quoted above; the framework closure test (OWED-NEON closes when the row cites a ruling file that exists); the comb exists for both rows on separate branches.
2. **Kill lines versus status.** The row records margin RMSE 13.354 against "kill at 13.10", and an OT miss of 6.43pp against "kill line 2.0pp", and "kill 4 not hit". On those numbers, read as the total line is read, two kill lines look crossed, while the registry status is BELOW BAR "in refinement" under "owner posture Dec 3, 2026: refinement over closure". Do the kill lines bind during refinement, or are they recorded-and-suspended by that posture? What should the registry status read and what should the kill ledger row say? Neon needs: the numbers above; the kill ledger row and the numbering of kills 1 to 3 are not on git, so Neon is asked to rule on the principle with those three kill identities stated as unknown.
3. **Which bar governs, and how is the WP wobble measured?** The row carries (i) "hard bars 1, 2, and 3" (shape band for exact-3, the +/-2pp exact-7 bar, the 2.0pp OT kill line; accuracy bars 12.95 margin RMSE and 13.40 total RMSE; calibration), (ii) separate kill lines (13.10, 13.55, 2.0pp), (iii) the blend and alt-rung uplift check, (iv) the WP leg (log loss 0.5100 with wobble 3.0pp), (v) an executable-line forward gate whose bar is not in the row. Which of these defines "earns serving candidacy", and which is merely diagnostic? Specific to the WP wobble: the snapshot code takes the maximum over 0.05-wide mid-range bins with no minimum count, which produced 25.0pp on a one-state bin against 8.7pp on the worst substantive bin; which definition is the bar (a minimum-count rule, a count threshold, or the maximum as coded)? Evidence: Facts 2 and 3. Neon is told the WP bar numbers come from code docstrings, not a PREREG I could read.
4. **What does the blend prong show?** Spread w* 0.40 is the top of the 0.00 to 0.40 weight grid, chosen on the same games it is scored on, and the spread and total comparators are about-0.5 constants (the cover probability at the market's own number), not an informative market price; ML, the one comparison against a real price, gives w* 0.00; total w* is 0.08; the alt-rung uplift (11 of 12) is against a normal-converted close, not a posted alt price. Should the blend result count as "met" under the pass-earn gate (as the MOD-33 row reads it), be re-based to an informative comparator, or be set aside until a posted-price comparison exists? Evidence: Fact 3 and the numbers in Fact 2.
5. **Holdout and multiplicity.** The 1,359-game walk-forward is out-of-time per fold but is the only graded window and has been reused: MOD-32's own six dated build deviations (not readable), then MOD-33's kept and reverted variants (at least 7 by the row, true count unknown). The row names no sealed holdout; the only reserved leg is the executable-line forward gate (the snapshot docstring says no timestamped tape exists for 2021 to 2025). Does any season or forward window stay sealed before a serving-candidacy claim, and what multiplicity penalty applies to the refinements already graded on this window? Evidence: Fact 5's variant count; the row's graded window.
6. **Next refinement scope.** The row's diagnosis has three parts: strengths too shrunk, scoring about 2 pts/game low, and endgame tie mass that the drive-atomic engine cannot represent. The MOD-33 measurement says the strength fix moved OT by less than 0.1pp and the response state by 0.08pp, and routes the endgame to a play-level two-minute submodel. The comb's only borrow aimed at a hard bar is the causal league scoring re-anchor (Fact 4, borrow 1, with its settling test); the comb's independent evidence (one other simulator showing the same under-scoring and under-dispersion) is an inference from two engines, not a test. Is the next refinement scoped to the endgame submodel only, or may the scoring-level re-anchor (and which other borrows) be preregistered alongside it? Evidence: Fact 4 settling tests; MOD-33 results in Fact 5.

Also answerable from this pack: what the ruling unblocks (the OWED-NEON half of the MOD-32 and, if Question 1 allows, MOD-33 framework gates); whether a sealed vault stays sealed (Question 5: none is named in the row).

## Landed-grade table (filled from the MOD-32 registry row, the only place on git these numbers exist; all walk-forward 2021 to 2025, out-of-time per fold, paper, not a sealed holdout, no executable price)

| Item | Bar or reference as the row states it | MOD-32 value | Met? (as the row states) |
|---|---|---|---|
| Games | n/a | 1,359 games, 20,000 sims/game | n/a |
| P(abs margin = 3) | band [12.6%, 16.6%]; actual 14.64% | 12.11% | no (below band) |
| Exact-7 | within +/-2pp | "inside" (value not stated) | yes |
| P3/P2 | not stated | 3.54 | not stated |
| OT rate | actual 6.18%; kill line 2.0pp | 12.61% (miss 6.43pp) | no; kill line exceeded on the row's numbers |
| Final-2:00 points | not stated | "low in both halves" (no numbers) | no |
| Margin RMSE | bar 12.95; Kalman 13.27; kill at 13.10 | 13.354 | no |
| Total RMSE | bar 13.40; kill line 13.55 | 13.475 | no (bar); under kill line |
| SD ratio | threshold not in the row | 0.654 | "passes" |
| ECE (three markets, labels unstated) | not stated in the row | 0.046 / 0.062 / 0.077 | "fails on all three" |
| Total slope | not stated | 0.016 | fails |
| Blend w* spread / ML / total | not stated | 0.40 / 0.00 / 0.08 | spread uplift vs near-degenerate baseline (disclosed) |
| Alt-rung uplift | kill 4 | positive on 11 of 12 rung-sides | kill 4 not hit |
| WP log loss (2025) | bar 0.5100; nflverse 0.5000 | 0.4890 on 5,707 states | yes |
| WP wobble | 3.0pp (snapshot code and MOD-33 row) | 25.0pp (one-state bin); 8.7pp (worst substantive bin) | no |
| Executable-line leg | forward gate; bar not in the row | not run | not reached |

Blank, and why: the per-season fold results, the results.json, game_rows.parquet, wp_results.json and kill_ledger_row.json that sit under nfl-drive-sim/ are on the VM, not on git, so no per-fold, per-season, or per-market breakdown is filled here and no number is estimated.

| Season fold | Games | Margin RMSE | Total RMSE | OT sim vs actual | Exact-3 sim vs actual |
|---|---|---|---|---|---|
| 2021 | | | | | |
| 2022 | | | | | |
| 2023 | | | | | |
| 2024 | | | | | |
| 2025 | | | | | |

## What is NOT being asked

- No serving change, wiring, flag, deploy, scheduler, or spend; no order and no live price. The lane is not served.
- No re-grade or re-run of the walk-forward or the WP benchmark, and no re-opening of MOD-33's reverted variants as a group.
- No request to relax, tune, or reword any bar; the bars are quoted as they stand in the row.
- No question on any other sport, on the NBA or NHL, on the Nov 5 nfl/sim props simulator (a separate earlier engine, branch feat/nfl-drive-simulator, docs/analysis/nfl_drive_simulator_2026-11-05.md; it is not MOD-32's record and I do not cite its numbers as MOD-32 evidence), or on the NFL ladder or RFQ rulings.
- No licensing or owner-contact question; the comb says nothing needs an owner's permission.

## What I did not check

- Anything under ~/workspace/beezy/nfl-drive-sim/ or nfl-drive-sim-v2/ (PREREG.md, PREREG-AMENDMENT.md, BUILD-REPORT.md, results.json, kill_ledger_row.json, decision.tsv): none is on git. So the numbering of hard bars 1 to 3, the kill 1 to 3 identities, the six dated deviations, the SD-ratio and exact-7 thresholds, the executable-line bar, and the full variant count are unread.
- RUL-20261203-C and the "Dec 9 floor" ruling text (not on git; the only RUL-20261203 file on git has no NFL content).
- Whether the snapshot code is the exact code behind the Dec 3 numbers; I did not run anything and did not re-derive any figure.
- The reading in READ FIRST 2 that two kill lines are crossed: it assumes the margin kill line is read like the total one (worse than the line is a kill). Unproven without the PREREG.
- ISUNick's era_fit.py (borrow 1) and the engine's overtime logic: the comb named them but did not open them, and I did not either. The comb's numbers about other repos are those repos' own claims.
- The state of PR #402 or the MOD-33 lane after Dec 7, the unconstrained optimum of the spread blend weight, the number of 2025 games behind the 5,707 WP states, and whether the checker credits any comb or ruling by substring match on this row (check_framework.py is not on git).
- I changed nothing in WORKSTREAMS.md and wrote no code; this file is the only change. I did not contact Neon or anyone.
