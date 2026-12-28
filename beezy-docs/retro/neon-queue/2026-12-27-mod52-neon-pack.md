# Neon consult pack: MOD-52 nba-assists-thick, BELOW BAR on a frozen holdout, review pass owed and R1 refinement untested

Date: Dec 27, 2026. Registry: MOD-52 nba-assists-thick (beezy-docs/WORKSTREAMS.md line 598; thick-model queue slot #10; the row's own verdict: "BELOW BAR; AWAITING NEON REVIEW, not final"). Related, as the row and the comb name them: MOD-AST-v2 (the Dec 2 shared-machinery assists refit, built in beezy-ops/mod-ast-3pm-v2/), the tracker CANDIDATE (BetMGM unders; RES-17 is its forward shadow row), MOD-49 and MOD-50 (same injury-join flag), MIN-07/MIN-08 (direct injury join), RES-07 (the banked outcome-validated join the panel comes from). Source documents named by the row: MOD-52-NBA-ASSISTS-THICK-2026-12-12.md, OVERNIGHT-GRADES-SUMMARY-2026-12-15.md; the row also names WAVE2-REBUILD-2026-12-18.md and WAVE2-SUBMISSION-AND-RERUNS-2026-12-18.md. None of the four is on git (see READ FIRST item 1).

Decision this unblocks: the Neon review pass the row says is pending ("PENDING: push/PR, Neon review pass saved verbatim under argon-rulings/, parent verification"), which is what lets the row move from "AWAITING NEON REVIEW, not final" to a final disposition; and which refinement step (R1 to R4) is the next one. Nothing is built, served, weighted or ordered on the strength of this pack, and nothing places money. This is not a skip case: the row is a model build with a graded verdict, so a design ruling has something to decide.

READ FIRST, before submitting (what is and is not on git, and what contradicts or strains the text):

1. **Every MOD-52 grade number in this pack comes from the registry row only.** The grade report (MOD-52-NBA-ASSISTS-THICK-2026-12-12.md), the overnight summary, the two Dec 18 wave-2 reports, the code (~/workspace/beezy/mod-52-nba-assists/ on the VM or desktop: model.py, run_heavy.py, grading_protocol.py), the preregistration, and the graded outputs are not on git. I could verify none of the MOD-52 holdout numbers against a source file. The numbers in the row are internally consistent (for example the standalone gap -0.00436 equals market 0.68631 minus model 0.69067), which is arithmetic, not verification.
2. **The MOD-52 bar text is not in the row.** The row says "B1 FAIL" and "B3 FAIL" and mentions "B2" but does not write out B1, B2 or B3, and the letters mean different things in different registry rows (MOD-46 B1 is a paired log-loss gain; MOD-49 B1 is a calibration floor and B3 a paired gain over the shipped form; MOD-36 B1 is a blend gain and B3 a slope). The only thresholds the row itself writes are the R1 success read (dev OOF slope in [0.85, 1.15], ECE <= 0.02) and the numbers it graded. The preregistration text that locks MOD-52's bars is on the VM or desktop. This pack therefore cannot quote "the bar" for MOD-52 verbatim; Question 1 asks Neon to name it, and Fact 2 lists every bar I could find on git, each from its source, without choosing.
3. **The row records an unresolved relationship with MOD-AST-v2, which passed.** MOD-AST-v2 (Dec 2; beezy-ops/mod-ast-3pm-v2/BUILD-REPORT.md, on git) reports "PASS" on every Tier-2 bar for assists and an earned shadow weight c* = 0.21; MOD-52 (Dec 12) is "BELOW BAR" on a different, later holdout. The row calls MOD-AST-v2's pass "calibration-carried", which the MOD-AST-v2 report itself says ("the calibrated model is what passes"). The two grades are on different windows and panels and are not a like-for-like comparison (Fact 3). The repo's live blend table on this base branch (ev/daily_projections.py, BLEND_C_BY_SPORT_STAT) reads NBA assists = 0.00, not 0.21; I did not check what is deployed.
4. **The R1 refinement the row calls "the family's own report's named next step" has no result.** The row records the Dec 15 job failing in bootstrap, a fresh rebuild Dec 18, and resubmission Dec 18 (job w2-22r-mod52-r1-refinement, listed at 2026-12-18T18:19:22Z). It records no result after that. Whether it has run since Dec 18 is not on git. The only R1 evidence the row carries is a "local reduced run".
5. **One piece of git evidence bears on R1's premise, and the MOD-52 row does not mention it.** The MOD-AST-v2 report says its specification diagnostic found the fit-window optimum rate-spread shrinkage at s about 0.9 under both the count likelihood and binary log loss at the lines, and that "stronger shrinkage degrades both objectives and the raw slope", concluding the remaining raw overconfidence "is therefore not a global rate-spread problem reachable by shrinking harder". MOD-52's fitted s is 0.914. MOD-52's R1 fits the shrinkage on dev OOF folds, and the row's local reduced run gives per-fold s of 0.74 to 0.81. These are different fits on different windows; I do not claim they contradict, only that Neon should see both before ruling on R1 (Question 2).
6. **The dev numbers may be in-sample for the calibrator.** The row reports the dev gate figures (slope 1.000, ECE 0.0105) and also says the Beta calibration was "fit on dev only". The row does not say whether the dev figures are before or after that calibration. If after, dev slope 1.000 is the calibrator's own fit and the dev-to-holdout slope gap (1.000 versus 0.734) says little about shrinkage. I could not tell from the row; the report that would say is not on git. It is part of Question 2.

## Fact 1: the row's status and bars, quoted from the row (ASCII-fied: the row's long dashes and minus signs are written here as hyphens; numbers and dates are verbatim)

Verdict line: "BUILT + GRADED Dec 12, 2026 (thick-model queue slot #10) - dedicated bottom-up Assists model fit and graded under the standing protocol; VERDICT: BELOW BAR; AWAITING NEON REVIEW, not final."

What the row says it replaces: "Replaces the thin state: tracker CANDIDATE (BetMGM unders only; overs dead, candidate-only grade) and MOD-AST-v2 (Dec 2, 2026 shared-machinery refit whose Tier-2 pass is calibration-carried: raw slope 0.398, calibrated LL 0.6881 vs consensus 0.6842, c* = 0.21)."

The grading statements the row makes (the only place B1, B2, B3 appear; their definitions are not in the row):
- Dev gate: "DEV GATE PASSED (dev lined-n 7,492, slope 1.000, ECE 0.0105, CDF green; Beta cal a = 0.0137 / b = 0.3639 fit on dev only)".
- Holdout: "frozen holdout 2026-02-01..2026-04-13 graded once: n = 4,480 / 496 games - model LL 0.69067 vs market 0.68631, paired gain -0.00436 [-0.00719, -0.00105] (loses standalone), slope 0.734, ECE 0.0206, bias +1.72pp (B1 FAIL), frozen dev blend weight w* = 0.26 with blended LL 0.686309 vs market 0.686313 (a tie, B3 FAIL); B2's two-sided grade ran but OVERS DO NOT REOPEN."
- Shards: "SHARDS: no claims, no leads - under-lean -0.00264 [-0.00617, +0.00176] is least-bad, over-lean -0.00622 and away -0.00708 intervals entirely below zero."

The row's only written pass criterion for the next step: "Success read: dev OOF slope in [0.85, 1.15] with ECE <= 0.02." It applies to R1 and was frozen before the R1 job ran: "holdout (Feb-Apr 2026) never scored, verified three ways."

Several bars exist for "what would count", so which one governs is Question 1. They are listed in Fact 2.

## Fact 2: the candidate bars, each copied from its source (I am not choosing among them)

- The R1 success read, from the MOD-52 row: dev OOF slope in [0.85, 1.15] with ECE <= 0.02. Scope: dev out-of-fold, not the holdout.
- The shared per-market refit ruling for this market, RUL-20261201-B Market 4 (beezy-ops/argon-rulings/RUL-20261201-B-per-market-refit-program.md, on git), holdout bars: "Slope b_cal in [0.88, 1.12] (up from 0.45); ECE < 0.028; kappa in [0.92, 1.08]; c* >= 0.15 vs BestBook panel."
- Tier 2 of the wiring ruling (beezy-ops/argon-rulings/RUL-20261201-models-wiring-calibration.md, on git): "n >= 2,000 graded lines against box-score masters"; "post-calibration slope in [0.80, 1.15] AND absolute level bias <= 1.5pp"; a blend weight w_model in [0.15, 0.40] with out-of-sample blended log loss below the panel's and bootstrap 95% lower bound > 0; "7 verified shadow slates on Kalshi achieving mean CLV >= +1.5c".
- A sibling thick-model row's calibration floor, MOD-49 (same holdout window and protocol family; not MOD-52's): "B1 calibration floor ECE < 0.022, slope [0.85, 1.15], |bias| <= 1.25pp on population AND lined rows", with "B4 blend witness c* >= 0.15, P >= 0.90, n >= 600". MOD-50 states B2 as "slope in [0.88, 1.12], ECE <= 0.022, |bias| <= 1.25pp lined + pool".
- MOD-AST-v2's own Tier-2 reading (beezy-ops/mod-ast-3pm-v2/BUILD-REPORT.md): "ECE < 0.030 PASS, slope PASS, |bias| < 1.25pp PASS, kappa in [0.90, 1.10] PASS, blend PASS."

Where the MOD-52 holdout figures sit against these thresholds (comparison only; I draw no verdict): slope 0.734 is outside [0.85, 1.15], [0.80, 1.15] and [0.88, 1.12]. ECE 0.0206 is below 0.022, 0.028 and 0.030 and above 0.02. Bias +1.72pp is above 1.25pp and above 1.5pp. The row does not state the kappa for MOD-52. The row does not say which ECE threshold B1 used.

## Fact 3: landed evidence

MOD-52 (registry row only; holdout label throughout; no live or realized grade exists):

| Item | Value as the row states it | Label |
|---|---|---|
| Construction | NB count distribution; causal ast36 prior spread-shrunk (fitted s = 0.914, r_pop = 4.094); full T2 minutes-mixture convolution (9-pt Gauss-Hermite per component); fitted context leg (T1 pace z +0.0094, game-total env z +0.0076, home +0.0330, rest z -0.0118, "all small"); dispersion alpha 0.0415 with posterior-variance loading 0.579; one Beta calibration fit on dev only and frozen | fit |
| Data loaded | player_game_repaired 119,217 rows (ast zero nulls, mean 2.438); priors_v2_snapshots 119,217 rows to 2026-12-01; T2 mixture 119,217; T1/team_game 11,130 each | verified by loading, per the row |
| Grading panel | 58,788 assists rows 2022-10-18..2026-06-13, the banked outcome-validated RES-07 join (mod-ast-3pm-v2 joined_priced_rows); the BP assists library (1,704,170 rows) was not used directly because priors/outcomes banks carry SURNAME-ONLY names before 2026-27 | dev/holdout panel (historical, not live) |
| Fit n | 50,630 | fit |
| Dev | lined-n 7,492, slope 1.000, ECE 0.0105, CDF green | dev |
| Holdout (graded once) | n = 4,480 lined rows / 496 games, 2026-02-01..2026-04-13: model LL 0.69067; market LL 0.68631; paired gain -0.00436 [-0.00719, -0.00105]; slope 0.734; ECE 0.0206; bias +1.72pp | holdout |
| Blend | frozen dev weight w* = 0.26; blended LL 0.686309 vs market 0.686313 (row: "a tie"); the difference is 0.000004 by my arithmetic from the two stated figures; no interval is given in the row | holdout |
| Shards | under-lean -0.00264 [-0.00617, +0.00176]; over-lean -0.00622 and away -0.00708, both intervals entirely below zero; row: "no claims, no leads" | holdout |
| Forward tape | BestBook tape player_assists carriage verified by loading (49,461 rows in the first rolled segment, Nov 30, 2026; 752 segments plus live); no forward grade exists | not graded |

R1, as the row records it: refinement of joint shrinkage on rate spread s and posterior-variance loading fit against dev OOF folds, then Beta calibration on the pooled OOF predictions. Dec 15: did not run (bootstrap failure, 13 seconds, "the science code never executed and no R1 grade exists"). Dec 18: rebuilt fresh, "v1 reproduced exactly (params, r_pop 4.094185561646086, fit NLL 100004.01395421513, n=50,630)", submitted, "The frozen success read ... remains untested until the job runs." The local reduced run's "per-fold fitted s 0.74-0.81 vs base 0.914" is the only R1 evidence. The row's refinement plan beyond R1: R2 prior-season early-season anchor as a fitted component; R3 teammate-out assist reallocation behind the MIN-07/MIN-08 direct injury join ("no local injury_state parquet", same flag as MOD-49 and MOD-50); R4 forward BestBook tape grade.

How many variants were tried: the row does not state a count of variants tried on dev, nor how many were scored on the holdout other than "graded once". R1 would be a second model form on the same dev window. The comb notes that the sources it read state their variant counts and that MOD-52's R1 to R4 reports should state theirs.

MOD-AST-v2 (git: beezy-ops/mod-ast-3pm-v2/BUILD-REPORT.md; holdout label; panel is the RES-07 replay priced rows joined to DUCK-02, holdout game_date >= 2024-10-01, n = 30,843 assists rows; fit max date 2024-06-17):

| Model | Log loss | Slope | ECE | Bias | Kappa |
|---|---|---|---|---|---|
| shipped (old) | 0.7090 | 0.284 | 0.0639 | -2.45pp | 1.123 |
| consensus | 0.6842 | 1.009 | 0.0122 | +0.82pp | - |
| new, raw | 0.7010 | 0.398 | 0.0550 | -3.82pp | 0.950 |
| new, calibrated (hinge) | 0.6881 | 0.997 | 0.0087 | +0.47pp | - |

Report: calibrated versus consensus paired log loss +0.0042 (SE 0.0007; the model is worse); blend c* = 0.21, P(c* > 0) = 0.999, blended LL 0.6839 versus consensus 0.6842; "Neither model beats the devigged consensus head-to-head". Its Stage-2 structural features (assist network, team FGM environment) were "not in the brief's build list and remain unbuilt".

Why the two assists grades are not comparable (stated as fact, not as a ruling): different holdout windows (2024-10 onward versus 2026-02-01..2026-04-13), different n (30,843 versus 4,480), different market numbers on each (consensus 0.6842 versus market 0.68631), and MOD-52's calibration is a single Beta fit on dev while MOD-AST-v2's is out-of-fold Beta plus a hinge. The MOD-52 panel is built from the same banked RES-07 join (58,788 rows versus MOD-AST-v2's 58,949 join rows; I did not reconcile the 161 difference). Whether MOD-52's fit window overlaps calendar windows MOD-AST-v2 graded is not stated in the row.

The tracker CANDIDATE: git holds the RES-17 row (forward shadow logging and grading for the BetMGM unders candidate, BUILT Nov 19, 2026, PR #351 OPEN UNMERGED, no settled-record result recorded in the row; HELD-CHECKOUTS-VERDICTS-2026-12-26.md records the landing state as "genuinely ambiguous"). A comment in ev/daily_projections.py states the NBA assists blend weight is 0.00 because the earlier 0.03 "was already noise in the 2025 walk-forward, and the forward audit ran -18.8%". Those figures are from a code comment; I did not find the underlying file.

## Fact 4: the comb verdict and borrow list (branch beezy-ops/sonnet-comb-mod52, beezy-docs/research_notes/mod52-comb/REPORT.md; combed Dec 27, 2026; read-only, every strength figure a README claim, no code read, nothing run)

Verdict, as the comb states it: "Pass. Nothing public beats what we run, and nothing public reports an assists model that beats a de-vigged market." The comb ran 13 repo searches and 4 code searches, inspected 10 repos in depth and listed 6 more leads. The one repo that matters is seantanger/nba-props-research (no license, ideas only): its standalone market-free model loses to book-implied probabilities on log loss (0.6988 versus 0.6854 on dev, pooled across markets, not assists-only, claim); its tracking-feature assists model's forward assists picks stood at -28.8% on 82 bets, and its log-loss lead over the old model is +29e-4 with a 95% interval of [-81, +117] (claim). The comb found no contradiction with the row. The comb also states that none of the useful repos carries a licence permitting adaptation and that nothing needs permission.

Borrows, all reimplementations, each with the comb's settling test:

1. **Honest-versus-ceiling injury features** (serves R3 and the MOD-49/MOD-50 flag). Build the teammate-out feature from the pre-tip report only and, separately, from box-score absence as a leaky ceiling. Settling test: paired dev OOF log-loss delta against the R1 refit for the honest feature, with the ceiling beside it; if the honest gain is under about a quarter of the ceiling, the comb reads R3 as not worth the data build. Gated on the MIN-07/MIN-08 join existing.
2. **Player-tracking assist-creation features, rescaled by the league season-to-date rate.** A candidate new fitted component on the NB rate. Two gates before anything is built: whether our own tracking bank exists or is sourceable (not checked), and a recorded ToS or permission check for any new pulled source. Settling test: add as one fitted component on dev OOF folds under the R1 protocol; paired log-loss delta against R1 with a day-clustered interval; holdout untouched until frozen; the number of variants tried stated and penalised. The repo's own evidence for it is unresolved.
3. **Price-availability (staleness) tiers on the benchmark.** Serves R4 and an audit of the existing 58,788-row panel. Settling test: grade the model-versus-market gap on the BestBook tape under at least three staleness tiers; if the market's own log loss or our gap moves materially with tier, the benchmark has stale-line contamination and the dev and holdout numbers need a staleness footnote.
4. **Two-sided quote gate before any exchange mid is a benchmark.** Serves R4 where the tape carries exchange prices. Settling test: count the one-sided share on the tape's player_assists rows, then recompute the market log loss on two-sided rows only; the gap should not change sign.

The comb states five leads were not inspected in depth (bgoldman22-code/RRMODEL, mopsha/betlab-portfolio, Skiru/bet, devinhanif/basketball_predictions, rickeyalackey89-max/Atlas) and that merrittocratic/nba-props is a capture-only repo to re-check next sweep.

## Landed grade table (filled from the registry row where the row has the number; blank where it does not)

The full report, per-rung grades, standalone Brier and kappa are not on git (they are in MOD-52-NBA-ASSISTS-THICK-2026-12-12.md and the run outputs on the VM or desktop). Cells marked blank are numbers the row does not record. No number is estimated.

| Slice | n (lined) | Model LL | Market LL | Paired gain [95% interval] | Slope | ECE | Bias | Kappa | Blend w* | Blend LL | Verdict as the row states it |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Dev (2025-10-21 to 2026-01-31 is the sibling-row window; MOD-52's dev dates are not stated in its row) | 7,492 | | | | 1.000 | 0.0105 | | | | | dev gate passed |
| Holdout 2026-02-01..2026-04-13 (graded once) | 4,480 | 0.69067 | 0.68631 | -0.00436 [-0.00719, -0.00105] | 0.734 | 0.0206 | +1.72pp | | 0.26 (frozen on dev) | 0.686309 | B1 FAIL; B3 FAIL (blend tie); loses standalone |
| Shard: under-lean | | | | -0.00264 [-0.00617, +0.00176] | | | | | | | no claim |
| Shard: over-lean | | | | -0.00622 (interval entirely below zero; bounds not in row) | | | | | | | no claim |
| Shard: away | | | | -0.00708 (interval entirely below zero; bounds not in row) | | | | | | | no claim |
| R1 dev OOF (success read: slope in [0.85, 1.15], ECE <= 0.02) | | | | | | | | | | | job submitted Dec 18; no result on git |
| Forward BestBook tape (R4) | | | | | | | | | | | not graded |

## Questions for Neon

1. **Which bar governs, and is B1/B3 the right reading of it?** The row's verdict rests on "B1 FAIL" (slope 0.734, ECE 0.0206, bias +1.72pp) and "B3 FAIL" (frozen dev blend at w* = 0.26 gives LL 0.686309 against the market's 0.686313), but the row does not write B1, B2 or B3, and the preregistration is not on git. Fact 2 lists the thresholds in play: slope bands [0.85, 1.15], [0.80, 1.15], [0.88, 1.12]; ECE ceilings 0.02, 0.022, 0.028, 0.030; bias ceilings 1.25pp and 1.5pp; blend w in [0.15, 0.40] with a bootstrap lower bound above zero, or c* >= 0.15; paired gain versus the market, versus a shipped form, or versus a blend. Please state the one bar a dedicated assists model must clear to count as "at bar" for this row, and whether the standalone-versus-market loss (paired gain -0.00436, interval entirely below zero) is itself disqualifying or only the calibration and blend prongs are. (From the pack Neon can see every number against every threshold above.)
2. **Is R1 the right next step, and what is its evidence base?** R1 refits the rate-spread shrinkage s and the posterior-variance loading on dev OOF folds, then Beta-calibrates on pooled OOF predictions, with the read "dev OOF slope in [0.85, 1.15] with ECE <= 0.02", on the premise that "dev slope 1.000 vs holdout 0.734 is the defect". Against that premise: (a) the row does not say whether the dev slope of 1.000 is before or after the dev-fit Beta calibration (READ FIRST item 6); (b) MOD-AST-v2's diagnostic found the fit-window optimum s near 0.9 under two objectives and that stronger shrinkage worsens both and the raw slope, and MOD-52's s is 0.914 (READ FIRST item 5); (c) the only R1 evidence is a local reduced run with per-fold s 0.74 to 0.81. Should R1 run as specified, be re-specified (different target, such as the dev-to-holdout shift rather than the spread), or wait for another refinement step first? If it runs, does a dev OOF pass entitle it to a second look at the Feb-Apr 2026 holdout?
3. **Does the sealed holdout stay sealed for a refined model, and what counts as untouched?** The Feb 1 to Apr 13, 2026 window was graded once for the v1 model. The row says it "never scored" R1. The same window is the sibling rows' (MOD-36, MOD-49) holdout window, so it is shared across lanes. If R1 or R2 to R4 change the model after seeing the v1 holdout result, is that window still a clean one-shot for the refined model, or does the grade on it need a forward window (the BestBook tape, R4) to count? The row's own panel runs to 2026-06-13, so rows after Apr 13, 2026 exist on the panel; the row does not say whether they are reserved.
4. **Which assists model is the assists model of record.** MOD-AST-v2 reports a Tier-2 pass (calibration-carried, earned c* = 0.21, holdout 2024-10 onward, n = 30,843, calibrated LL 0.6881 versus consensus 0.6842, still worse than consensus head-to-head). MOD-52 reports BELOW BAR on a later window (n = 4,480, loses standalone, blend ties). The repo's live blend table reads NBA assists = 0.00. May both results stand on their own windows, or does the MOD-52 holdout govern what MOD-AST-v2's "earned shadow weight" means? Does the MOD-AST-v2 Tier-2 shadow weight remain earned, lapse, or need re-grading on the MOD-52 holdout window? (I did not check what is deployed.)
5. **Do the shard results and the tracker candidate bear on the next step?** The under-lean shard (-0.00264, interval [-0.00617, +0.00176], spans zero) is the row's "least-bad"; the over-lean and away shards are entirely below zero. The row says B2's two-sided grade ran and "OVERS DO NOT REOPEN", and the tracker CANDIDATE (BetMGM unders) is the thin state this row replaced. Does the under-lean result carry any weight toward the BetMGM-unders candidate (RES-17, PR #351 open), or is it simply "no claim"? The pack gives the shard numbers and the RES-17 status; it does not have the shard counts (n) behind each shard.
6. **Which refinements and which borrows, in what order, and with what multiplicity treatment?** The row lists R1 to R4; the comb adds four borrows (injury honest-versus-ceiling for R3; tracking features gated on a bank and ToS check; staleness tiers and two-sided gate for R4). The row records no count of variants tried so far. If more than one of these is tried on the same dev window before one holdout scoring, how many tries should be stated and what penalty applies? Is R4 (forward BestBook tape) the only grade Neon would count as fresh, and do borrows 3 and 4 need to precede it so the tape benchmark is clean (the comb's settling tests are in Fact 4)?
7. **Row disposition while R1 is untested.** The row says "AWAITING NEON REVIEW, not final". Should Neon's review pass be run on the Dec 12 grade as it stands (BELOW BAR, R1 queued), or deferred until R1's dev OOF read exists? If run now, should the ruling be saved verbatim under argon-rulings/ as the row says is pending, and does the row remain open until R1 has a result?

## What is NOT being asked

- No serving, weight, flag, deploy, scheduler or order change. The NBA assists blend weight (0.00 in the repo table on this branch) and MOD-AST-v2's shadow weight stay exactly as they are until Neon and Luc act.
- No authorization of any build, spend, data pull, ToS check or scrape. The comb's borrow 2 stays gated on a bank check and a recorded ToS check, neither of which is requested here.
- No re-grade of the MOD-52 holdout and no re-run of v1. The holdout is graded once; this pack does not ask for a second scoring.
- No reopening of "overs do not reopen" and no claim on any shard.
- No contact with any repo owner; the comb states none is needed.
- No NHL, NFL or MLB question, and no question about the other NBA thick rows beyond the shared holdout window in Question 3.

## What I did not check

- Anything on the VM or desktop: the MOD-52 report, the run code, the PREREG and its bar text, the graded outputs, the OVERNIGHT-GRADES-SUMMARY, the WAVE2 reports, the runner queue, and whether the job w2-22r-mod52-r1-refinement has run since Dec 18.
- Any MOD-52 number against a source file; all are from the registry row.
- Whether the dev figures are pre- or post-calibration; MOD-52's fit and dev window dates; the shard counts; the standalone Brier; the kappa.
- What is deployed on Cloud Run for NBA assists (I read only the repo table on this branch).
- The MOD-AST-v2 numbers beyond its BUILD-REPORT.md (its outputs are not on git); the 161-row panel difference; the overlap of MOD-52's fit window with MOD-AST-v2's holdout.
- RES-17's results (none recorded in its row) and the underlying file for the "-18.8%" forward-audit figure in the code comment.
- The comb's claims: it read no code and ran nothing, and every public-repo strength number is a README claim. I did not re-run the comb.
- I changed nothing in WORKSTREAMS.md and wrote no code; this file is the only change.
