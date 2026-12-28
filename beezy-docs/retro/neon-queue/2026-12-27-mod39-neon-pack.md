# Neon consult pack: MOD-39 nba-game-lines-ot-mixture (maker-fair Slot 4 step), closed REVERT_TO_REFINEMENT, design pass owed

Date: Dec 27, 2026. Registry: MOD-39 nba-game-lines-ot-mixture (maker-fair Slot 4 step); the registry row reads "COMPLETE Dec 4, 2026"; the framework checker lists it OWED-BOTH (FRAMEWORK-BACKFILL-2026-12-18.md, repeated in its Dec 26 addendum), so the comb half has now been supplied (branch beezy-ops/sonnet-comb-mod39) and the Neon half is what this pack feeds. Related, as they appear in the registry: MOD-65 nba-game-maker-fair-refinement (the named refinement, heavy phase held), MOD-68 nba-pace-efficiency-totals (reuses MOD-39's grading frame and vault fence), ENGINE-01 T1 (the trunk being tested), RUL-20261204-A (overnight hillclimb), MOD-07 engine-01-shared-trunk. Source documents named by the row: nba-game-lines-ot-mixture/BUILD-REPORT.md, PREREG.md, hillclimb_step_manifest.json, outputs/scorecards.json, MOD-65-VAULT-EXPOSURE-AUDIT-2026-12-19.md, MOD-65-PREREG-CORRECTION-2026-12-19.md.

Decision this unblocks: whether the framework gate for MOD-39 (Neon ruling file) can be closed, and with what wording about the verdict, the documented deviation and the vault. Nothing is built, served or weighted on the strength of this pack, and nothing places money. The verdict itself (REVERT_TO_REFINEMENT) is already recorded; this pack asks what Neon needs to rule on it, not what the answer is.

READ FIRST, before submitting (flagged at the top, not averaged away):

1. **Almost none of the MOD-39 lane is on git.** The build report, PREREG, step manifest, scorecards, the two Dec 19 vault-audit documents, the fold and vault files, and the Neon rulings all live on the desktop or VM (`~/workspace/beezy/...`, lane `nba-game-lines-ot-mixture/`). What is on git is: the registry row (beezy-docs/WORKSTREAMS.md on beezy-ops/sonnet-registry-refresh), the MOD-65 row that restates MOD-39's inputs and its keep bar, the Dec 18 framework backfill file, the WRONG-LIST entries, the BAYESRATINGS plan that reuses MOD-39's frame, the T1 parameter file from the trunk forward extension, and the comb REPORT.md and INVENTORY.md. Every number below is therefore the registry's record of the lane's numbers, not a re-read of the lane's own files. The one independent confirmation on git is T1's sigma_global (see Evidence 1).
2. **The vault is NOT wholly untouched, and the row's first sentence says it is.** The row's original text says the vault is "locked and hash-sealed (final 1,314 games untouched". The Dec 19 STEP NOTE on the same row says "The vault was not graded, but a vault-inclusive aggregate influenced hypothesis selection, so it must not be described as wholly untouched." Both are in the row. The accurate statement, from the step note: the vault games were not graded; the 4.72% OT rate and five T1 full-holdout baseline statistics were computed on dev plus vault; the 269 archive OT denominator includes the vault; all MOD-39 fitted parameters and keep-bar inputs are fit-only or dev-only. This pack uses that wording and does not repeat "untouched".
3. **The row's original numbers were corrected by the step note, and the original text still stands in the row.** Original text versus note: OT rate 4.72% versus 5.0190% (66/1,315); usable-fit versus dev OT gap 0.805pp versus 0.359pp; bias-gap cut 2.2% versus 2.33%; keep-bar failures five versus "six failures of seven". The note does not say why the prong count reads six in the original ("the only keep prong passed", with five failing) and seven in the note; the seven-prong list lives in PREREG.md, which is not on git. Treat the corrected figures as the record and the prong count as unreconciled on git.
4. **Row status COMPLETE versus the framework rule.** FRAMEWORK-BACKFILL-2026-12-18.md says a lane "is not complete, and must not be reported complete" without all four artifacts. The row says COMPLETE and lists MOD-39 as OWED-BOTH. The comb now exists on a branch (not yet cited on the row; the comb report says the registry row needs a one-line pointer). The Neon half is open. This is stated so Neon is not told the lane is framework-closed.
5. **A Neon statement on MOD-39 already exists, but it is a statement made inside the MOD-65 review, not a MOD-39 review.** FRAMEWORK-BACKFILL-2026-12-18.md records the MOD-65 Neon disposition: "design does NOT stand as written; heavy phase held for one preregistration correction (joint-MLE sigma_reg0 inside the OT mixture, plus a pre-vault dev OT-vs-regulation decomposition); MOD-39 Keep bar and the sealed-vault gate stand verbatim." The ruling file itself is on the desktop; I have only the registry's summary of it. Question 0 below asks whether that suffices.
6. **Whether the coin-flip side finding is dev-only or vault-inclusive is not stated on git.** The step note says the "five T1 full-holdout baseline statistics" were computed on dev plus vault and that the keep-bar inputs are dev-only. The side finding (total LL 0.729 versus ln2 0.693) is described in the row as "on this slice", and it is not a keep-bar input, but the row does not say whether it is one of the five vault-inclusive statistics. Someone with the audit file (104 entries) should confirm that before the pack goes to Neon (Question 4 depends on it).

## The row's bar and status (verbatim from the registry row)

The MOD-39 row does not carry a single standalone "bar" cell. The thresholds it names, each quoted from the row:

> "Pick'em-vs-blowout total bias gap cut 2.2% against the 40% bar."

> "Spreads: paired gain -0.00013 (inside the -0.0005 non-degradation prong, the only keep prong passed)."

> "Trap 5 slope prong fired."

> "the keep-bar ledger is six failures of seven, not five, and the exact bias-gap cut is 2.33%, not 2.2%."

The full keep bar is not spelled out in the MOD-39 row. It is stated on the MOD-65 row as "MOD-39's keep bar unchanged", quoted here verbatim from that row (frozen Dec 17, 2026):

> "total paired LL gain >= +0.0020 with z >= +2.0; spread >= -0.0005; bias-gap cut >= 40%; slope [0.92, 1.08]; MAE vs close reduced both markets"

(That list reads as five clauses; "z" and "MAE both markets" may account for the seven prongs the step note counts, but that reading is mine and is not on git.)

Status, verbatim from the row:

> "COMPLETE Dec 4, 2026 (overnight hillclimb Slot 4 under RUL-20261204-A; lane nba-game-lines-ot-mixture/)."

> "VERDICT: REVERT_TO_REFINEMENT."

> "NAMED REFINEMENT: shrink the OT increment variance contribution (holdout OT rate 4.72% ran below the fit window's 5.52%) and refit sigma_reg0 against OT-inclusive finals, keeping the regulation core only for tie-mass p_ot."

Which bar governs is one of the questions (Question 1): there are the MOD-39 keep prongs, the 40% bias-gap bar, the non-degradation prong, and, for any successor, MOD-65's separate dev gate (slope [0.85, 1.15], ECE, CDF green; its ece_max was re-anchored on Dec 19 from 0.02 to 0.20 on the standard scale, per the MOD-65 row).

## Landed evidence (the registry's record; the lane's own files are not on git)

All grades below are on the dev-holdout slice (1,315 games) against closing spreads and totals from the BettingPros library with the B1 consensus construction. They are historical, paper-style grades. None is a live or realized result, and no order was placed. Labels: dev = dev-holdout; fit = fit window; vault = sealed final.

**Evidence 1: the construction and the seal.** The step replaced ENGINE-01 T1's single Normal over OT-inclusive finals (global sigma 13.7239) with a regulation-only core (pace-scaled sigma_reg) plus an explicit margin-conditioned OT tie-mass mixture, "graded under the full Trap 1-6 ledger". Seal values from the row: dev-holdout 1,315 games, fold_hash 10f68b233b0f3d61d76737d73c9d772c6ed951973c80040d8c6e6a1c270d3aa8 (the row prints it split across a line; the MOD-65 row prints the same hash split at a different point; read together they agree), parent_hash e33362ca89f2acd065bdb86297ec190da3e1a02f3013f99e8e2e42c19485234b over the T1 artifact set. Vault 1,314 games, 2025-10-21 to 2026-06-13 (from the MOD-65 row). Independent confirmation on git: beezy-ops/trunk-forward-extension/work/stages/t1_params.json carries sigma_global 13.723946620286494 (and BUILD-REPORT.md in that folder says the fitted T1 parameters reproduce the frozen metrics files exactly), which matches the row's 13.7239. That confirms T1's sigma only; it does not confirm any MOD-39 grade.

**Evidence 2: coverage.** Closing spreads cover 96.4% and totals 86.9% of the dev slice (row). The MOD-65 row gives the counts: spread 1,268 of 1,315, total 1,143 of 1,315 (1,268/1,315 = 96.4%; 1,143/1,315 = 86.9%, arithmetic checked here).

**Evidence 3: the grade (dev).** From the row:
- Totals: paired LL gain -0.00203 (z_game -5.12, z_date -5.28), "a significant loss".
- Totals versus the close: paired LL versus close -0.03631 to -0.03834; |bias| 4.14pp to 4.71pp; MAE versus close 0.10088 to 0.10259. The row gives each as a range and does not say which end belongs to which of the two consensus constructions it mentions; I do not assign them.
- Spreads: paired gain -0.00013, inside the -0.0005 non-degradation prong, the only keep prong passed.
- Pick'em-vs-blowout total bias gap cut: 2.2% in the original text; 2.33% in the Dec 19 note; bar 40%.
- Trap 5 slope prong fired (the slope value is not in the row).
- Keep-bar ledger: six failures of seven per the Dec 19 note (original text: five).

**Evidence 4: the side finding (dev, per the row).** "the baseline itself grades worse than a coin flip at closing strikes on this slice (total LL 0.729 vs ln2 0.693, w_blend = 0.00 under both constructions), so T1's deviations from the 2024-25 NBA close were anti-predictive here and the maker-fair headroom on this slice measures as none; this does not touch T1's trunk role for player props, where its holdout grades were strong." (The player-props grades are not on git and are not in scope here.) Arithmetic check: ln 2 = 0.6931, so the row's 0.729 minus 0.693 is a 0.036 gap in log loss; this is the row's number, restated.

**Evidence 5: the fit window and the OT rates.**
- Fit: 2,626 games in the archive fit window, 2,622 used (4 excluded, below). Fit-window sigma_reg0 margin 13.6863 and total 18.2134; OT total increment +23.7092, sd 8.8838 (these are from the MOD-65 row, "DATA VERIFIED BY LOADING" the MOD-39 files, so they are fit-window numbers, not dev grades).
- OT rate: the original text's 4.72% was computed on dev plus vault. The correct dev OT rate is 5.0190% (66/1,315; division checked here: 66/1,315 = 0.05019). The like-for-like usable-fit versus dev gap is 0.359pp, not 0.805pp. The original text's fit-window rate was 5.52%. The note does not restate the like-for-like usable-fit rate itself, and I do not derive it.
- The 269 archive OT games: that denominator includes the vault.

**Evidence 6: the documented deviation.** The preregistered regulation reconstruction failed its tie validation on exactly 4 of 269 archive OT games, all in the fit window, traced to bank labeling bugs: three OT-opening possessions mislabeled start_period = 4, and one dead-ball OT-opening free throw inside the first period-5 start score. No score was patched. The 4 games were excluded from the fit only (2,622 of 2,626); the grading slice is complete and untouched by the exclusion. The row says the deviation was "coordinator-ruled sound" and that "the margin of the loss (z -5.12) is far beyond anything 4 fit games could move". Also on the row: the settlement-parity assert passed (OT-inclusive finals; reconstructed regulation margin exactly 0 in every OT game used). Cross-row link, from the BAYESRATINGS plan on git: MOD-68 builds regulation scores from the "first period->=5 possession" in the same possessions bank, so the bank's labeling defect is relevant to a second row. Whether the bank was repaired is not stated on git.

**Evidence 7: the vault exposure audit (STEP NOTE Dec 19, 2026), as the row states it.** 104 entries audited (MOD-65-VAULT-EXPOSURE-AUDIT-2026-12-19.md, desktop). The 4.72% OT rate and five T1 full-holdout baseline statistics were computed on dev plus vault; the 269 archive OT denominator also includes the vault. All MOD-39 fitted parameters and keep-bar inputs are fit-only or dev-only, so the verdict and fitted parameters do not change. The vault was not graded. A vault-inclusive aggregate influenced hypothesis selection. The WRONG-LIST (Dec 19 morning retro) says "nine statistics were computed on a vault-inclusive frame, including the 4.72% OT rate that motivated kappa shrinkage"; the row says "five T1 full-holdout baseline statistics" plus the OT rate plus the 269 denominator. Five plus two is seven, not nine; I cannot reconcile nine with the row's list from what is on git, and I do not try. WRONG-LIST also says a separate scale defect (four scorecard ECEs on a divide-by-10 scale) was corrected in the same package; the MOD-39 keep bar as quoted above contains no ECE prong, so I do not see that defect reaching MOD-39's verdict, but the MOD-39 row does not say so and the scorecards are not on git.

**Evidence 8: the Astra review of the parent, from the MOD-65 row (Dec 18, 2026).** The Astra ruling (desktop) flagged the parent scorecard as internally inconsistent: "recorded ECE violates ECE >= |bias| on both markets; frame arithmetic implies 66 dev OT games, not 207; the 4.72% OT-rate provenance is full-holdout including vault". Per the Dec 19 correction, the 66 dev OT games is now the recorded count (5.0190% = 66/1,315) and the 4.72% provenance is explained; whether the "207" figure was ever recorded in the lane is not on git. Astra also upheld "hold and MOD-39 REVERT" as "precautionary decisions".

## The comb verdict and borrow list (beezy-ops/sonnet-comb-mod39, REPORT.md and INVENTORY.md, Dec 27, 2026)

Comb method: 14 of 14 repo searches and 3 of 4 code searches; 79 distinct repos surfaced; 9 inspected in depth and 5 more at README or tree level; read-only; no clone, no code run, no owner contacted. Every performance number is the repo's own claim unless the report says it read a results file (only Syrreall's phase3 CSV was read).

Contradictions with the row text: none found. Two public sources (sean-qin-usa market-blind spread model, 8bitGuitar market-free totals model) agree in direction with the side finding; different data and metrics, so direction only.

Verdict, as the report states it: "Pass on adoption; two small idea borrows; no owner briefs." "Nothing found beats what we run." No public repo found models NBA overtime as a tie-mass mixture, and none reports Brier or log loss against the de-vigged close on totals with a defensible walk-forward. All sources are unlicensed or ideas-only; no code is taken. No briefs for owner contact.

Borrows, each with its settling test (stated neutrally; none has been run):

1. **Expected-OT-points mean term with OT-aware pace normalization (from eookodik/NBA-Scoring-Model).** Instead of a mixture, add the league expected OT increment to the mean (pace normalized to 48 minutes in OT games) and keep a single Normal over OT-inclusive finals, with sigma_reg0 refit against OT-inclusive finals. The report calls this already the spirit of the row's named refinement. Settling test: a fit-window-only estimate of E[OT points per game] (using the dev-corrected 5.0190% and the usable-fit rate, not the vault-inclusive 4.72%); paired log-loss gain versus T1 on the dev-holdout 1,315 games against the BettingPros close with game and date cluster bootstrap; keep only if it passes the same keep bar. The report adds that the side finding implies little headroom at closing strikes. Source sample: 340 regular-season finals, 262 graded after warm-up, described by its author as descriptive, "a recent chronological evaluation window rather than a prospective holdout".
2. **Two-piece (split-skew) Normal plus an integer-lattice correction, both refit causally from prior out-of-fold outcomes (from andrewkemmer/sports_prediction_model).** Left and right scales per target (log scale ratio clipped, estimated from pre-slice residuals only), and a zero-sum, clamped, renormalized correction on integer margins and totals so integer-strike pushes are priced from observed finals. Settling test: paired LL and calibration slope versus T1 on dev-holdout at integer and half-point strikes separately, with the number of variants tried declared before looking. The report's caveat: a shape idea; neither repo evaluated it against the close in anything read; only the construction was read (about 9,000 characters of one module), no performance numbers.
3. **Process, not model (from sean-qin-usa/nba-prediction-model).** (a) Grade every selection rule at the price available when the pick is made (that repo's own README says a spread edge vanished when later lines selected the games); our grade is at closing strikes so the rule is satisfied, but any later selection layer on top of MOD-39 must record the strike timestamp. (b) That repo's per-study sha256 preregistration files match our fold_hash and parent_hash seals; the report says no change is needed. (c) A running list of corrections with each bug stated beside the number it moved is the format worth copying into a follow-up write-up. Settling test: none numeric; a process check on any follow-up document.

Not borrowed (report): anything using the market as an input, tier-selected hit rates, and evaluation methods at or below the paired-LL with game and date cluster bootstrap already used in MOD-39.

Observations on the comb itself, for Neon's weighting: (i) the report lists sean-qin-usa as "pushed 2026-12-28", one day after the comb date; that is probably a UTC timestamp and I have not resolved it; (ii) public numbers cited in the report (for example sean-qin-usa market-blind log loss 0.6111 versus close 0.5980, Syrreall's total MAE 15.13 versus 14.36) are the repos' claims or one read CSV, on different data from ours; (iii) four code-search-only hits were not inspected.

## Questions for Neon

Question 0 is the skip question; the rest are the smallest set whose answers would settle the row's next step.

**0. Is a separate MOD-39 ruling wanted, or does the existing MOD-65 ruling cover it?** Evidence: the MOD-65 Neon disposition (quoted in READ FIRST item 5) states that the "MOD-39 Keep bar and the sealed-vault gate stand verbatim". The MOD-39 build itself (the construction, the 4-game deviation, the verdict) was never put to Neon as its own review per the framework backfill, and the registry credits no MOD-39 ruling file. Neon is asked whether the framework gate for MOD-39 needs its own ruling file, or whether a closure note citing the MOD-65 ruling would be sound. The decision on which route to take is Iggy's and Luc's, not Neon's; Neon is asked only whether, on the evidence, a ruling on the MOD-39 build has anything left to decide.

**1. Which bar governs, and is the classification sound on the corrected ledger?** Evidence: the keep bar as quoted above; the totals paired LL gain of -0.00203 with z_game -5.12 and z_date -5.28 (a significant loss, dev); the only keep prong passed was the spread non-degradation prong (-0.00013 against -0.0005); the bias-gap cut was 2.33% against 40%; Trap 5 slope fired; six of seven prongs failed. Neon is asked: does the verdict label REVERT_TO_REFINEMENT follow from the primary totals prong alone, or from the ledger as a whole, and is the label (rather than a plain null) the right one given that the named refinement's original motivation (the 4.72% versus 5.52% OT-rate gap) was withdrawn on Dec 19 (usable-fit versus dev gap 0.359pp)? For any successor, which governs: MOD-39's keep bar verbatim (per the Dec 18 disposition) or MOD-65's separate dev gate in front of it?

**2. Is the 4-game deviation handled soundly, and is a bank repair owed?** Evidence: Evidence 6. 4 of 269 archive OT games failed the tie validation, all in the fit window; causes were three mislabeled OT-opening possessions (start_period = 4) and one dead-ball free throw; no score patched; fit 2,622 of 2,626; grading slice complete; the loss margin z -5.12. Neon is asked whether fit-only exclusion with disclosure is sufficient, and whether the bank defect must be repaired or re-verified before the same possessions bank is reused (MOD-68 reconstructs regulation scores from it per the BAYESRATINGS plan; MOD-65 would refit on it). Neon cannot see the bank; the pack gives only the row's account.

**3. Does the vault stay sealed, and what is the sealed-state wording?** Evidence: Evidence 7. The vault (1,314 games, 2025-10-21 to 2026-06-13) was not graded; vault-inclusive aggregates (the 4.72% OT rate, five T1 full-holdout baseline statistics, the 269 OT denominator) influenced hypothesis selection; fitted parameters and keep-bar inputs are fit-only or dev-only. Neon is asked: does the vault remain a usable sealed final for MOD-65 and any later step, or does its partial exposure change how it must be described or used (for example as a reduced-power final, or not as a final)? The Dec 18 MOD-65 disposition said "the sealed-vault gate stand[s] verbatim", which pre-dates the Dec 19 audit.

**4. What weight does the side finding carry?** Evidence: Evidence 4 and the comb. T1's total LL at closing strikes is 0.729 against ln2 = 0.693, w_blend 0.00 under both constructions, on a slice where total coverage is 86.9% (1,143 of 1,315). The comb's independent public sources (sean-qin-usa, 8bitGuitar, Syrreall) point the same direction on different data. Neon is asked whether this may be cited beyond the slice (for example in the maker-fair lane's case for or against more OT-construction steps), whether the 13.1% of uncovered total games limits it, and whether it needs confirming on a dev-only recomputation given READ FIRST item 6 (provenance of the 0.729 not stated on git).

**5. May the dev-holdout be reused, and where do the comb borrows go?** Evidence: the dev-holdout (1,315 games) has been used for MOD-39's grade and is the slice named for MOD-65's dev gate and for both comb borrows. Number of variants: the MOD-39 row describes one construction graded once; it does not state a variant count, and I do not know how many were tried upstream of the hillclimb slot (hillclimb manifest not on git). MOD-65's kappa grid has five values {0, 0.25, 0.5, 0.75, 1.0}, selected on the fit window only, not yet run; the comb's two borrows are further variants. Neon is asked: may successor variants be scored on the same dev slice, with what multiplicity treatment, and is comb Borrow 1 (additive expected-OT mean, single Normal) a distinct hypothesis from MOD-65's refinement or the same one? Evidence for that last part: the MOD-65 row reports Astra's view that "the OT mean shift is exactly cancelled by the mu_reg recentering, so 'the full mean correction was already tried' is not supported", and Neon's contrary view that joint MLE is the only coherent width estimator, against Astra's "mixture-aware moment matching also coherent"; both are on the MOD-65 row and flagged there as disagreement, not averaged.

## Landed-grade table

Filled from the registry's record. The lane's own scorecards (outputs/scorecards.json) and BUILD-REPORT.md are on the desktop or VM and not on git, so every cell is the row's figure, not a re-read of the file. A blank means the row does not state it; I do not estimate it.

| Slice | n games | Closing coverage | Paired LL gain vs T1 | z_game / z_date | Paired LL vs close | abs(bias) | MAE vs close | Bias-gap cut (bar 40%) | Keep prong result |
|---|---|---|---|---|---|---|---|---|---|
| Dev totals | 1,315 (1,143 with a close) | 86.9% | -0.00203 | -5.12 / -5.28 | -0.03631 to -0.03834 | 4.14pp to 4.71pp | 0.10088 to 0.10259 | 2.33% (original text: 2.2%) | failed; significant loss |
| Dev spreads | 1,315 (1,268 with a close) | 96.4% | -0.00013 | not on the row | not on the row | not on the row | not on the row | n/a | non-degradation prong (-0.0005) passed |
| Vault | 1,314 | n/a | not graded | n/a | n/a | n/a | n/a | n/a | not graded; see exposure wording |

Also not on the row: the Trap 5 slope value, the seven-prong list, per-season splits, T1 baseline MAE, and the unfolded paired-LL-versus-close sign convention. Fit-window reference values (not grades): sigma_reg0 margin 13.6863, total 18.2134; OT total increment +23.7092, sd 8.8838; fit n 2,622 used of 2,626.

## What is NOT being asked

- Not asked to reopen the verdict, re-grade, or touch the vault; the vault is not to be opened or graded to answer anything here.
- Not asked about the MOD-65 heavy phase, its kappa grid, or its dev gate beyond Questions 1 and 5; MOD-65 has its own review and its heavy phase is held.
- Not asked about T1's role in player props, where the row says T1's holdout grades were strong; those grades are not in this pack.
- No change to any serving path, no order, no money. No contact with any repo owner named in the comb; the comb recommends none.
- No recommended answer is given or implied to any question here.

## What I did not check

- Any file in the MOD-39 lane (BUILD-REPORT.md, PREREG.md, hillclimb_step_manifest.json, scorecards.json, vault_game_ids.json, decision.tsv), the two Dec 19 vault documents, the Neon and Astra ruling files. None is on git.
- Whether the five vault-inclusive T1 baseline statistics include the 0.729 total log loss, which seven prongs the keep bar contains, why the prong count differs between the original text and the note, and how the WRONG-LIST's nine vault-inclusive statistics map to the row's list.
- Whether the possessions bank labeling defect was repaired, and whether the T1 "rejects still exactly 4" line in the trunk forward extension build report is related to the 4 excluded OT games (I only noticed the shared number; no link is asserted).
- Whether the "207" dev OT-game figure in Astra's flag was ever a recorded number.
- The comb's repos beyond the report's own text; no repo was opened by me.
- The registry rows were read from beezy-ops/sonnet-registry-refresh at commit 60c00dce; any later registry edit is not reflected.
