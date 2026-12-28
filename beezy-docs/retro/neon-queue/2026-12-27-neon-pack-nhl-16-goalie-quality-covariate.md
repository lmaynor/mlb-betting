# Neon consult pack: NHL-16 goalie-quality covariate (BayesRatings Borrow 1 and 5), ruling owed before any kept change ships

Date: Dec 27, 2026. Registry: NHL-16 goalie-quality-covariate (status building; Neon ruling OWED, model change, framework gate). Related: NHL-14/NHL-15 (availability), RES-55 (change-grading discipline), WALRUSQUANT-NFL-CLAIM-CHECK-2026-12-24.md (source claim check). Source plan: BAYESRATINGS-BORROWS-PLAN-2026-12-24.md.

Decision this unblocks: whether the goalie-quality covariate may be kept as a model change, which is what lifts the OWED-NEON flag on this lane. A pass on the preregistered bar below earns a keep proposal; it does not by itself ship anything. Nothing is built or served on the strength of this pack, and nothing places money.

READ FIRST, before submitting: the desktop run is the record of record, and nothing on git shows it has landed. The plan's own step 3 says rulings are "requested against the landed grades, not manufactured in this lane". The result table in the section "Landed grade" is therefore blank. Fill it from the desktop output (`desktop-runner/results/nhl16-goalie-covariate-test.json` and the grade table under `desktop-runner/outputs/nhl16-goalie-covariate-test/`) before this pack goes to Neon. Do not submit it with the slot empty unless Luc wants a ruling on the bar alone, in which case Questions 1 to 4 stand and 5 is dropped.

## Verified state (what was read, from git, Dec 27, 2026)

- The lane is registered and its settling test is frozen in a PREREG on the VM (`~/workspace/beezy/nhl-16-goalie-quality-covariate/PREREG.md`). I did not read the PREREG; it is not on git. Everything below is from the plan and the registry row, which both describe it.
- The desktop package `nhl16-goalie-covariate-test` was queued Dec 24, 2026, resume-safe with a checkpoint per refit week. The desktop was unattended until Dec 29 per the plan. No grade, manifest check or result is recorded in any document on this branch.
- The source is the bayesratings repo (AGPL-3.0). The build is a reimplementation from the design only. No code was copied and the repo owner was not contacted.
- Framework status: the checker reads NHL-16 as a model row owing a Neon ruling. This pack is the artifact it is owed.

## Fact 1: the design under test

A goalie-quality covariate inside a time-decayed Bradley-Terry team fit, for NHL game win probability.

- Goalie quality, from earlier games only: decayed save percentage, 365-day half-life, shrunk to the league rate with a 1,500-shot prior weight.
- Team-relative: subtract the team's own decayed average starter quality (60-day half-life).
- The game covariate is home starter quality minus away starter quality after that adjustment, entering the fit as one covariate with one estimated coefficient. No post-hoc shift.
- Fit: penalized Bradley-Terry logit, time-decay weights (180-day half-life), a home-advantage term, ridge penalty equal to the source's tightened NHL prior (sigma 0.5). Weekly refit on a Tuesday anchor, training strictly before the forecast day, regular season only.
- Borrow 5, folded in as a variant row: the same fit, but the probability is the posterior mean of inverse-logit over 400 Laplace draws (fixed seed) instead of the plug-in at the maximum a posteriori point.

## Fact 2: the preregistered bar (frozen before the run)

- Comparison: with covariate versus without, paired by game, same fit otherwise. Walk-forward, weekly refit.
- Statistic: paired delta log loss (with minus without), 95% interval from a day-clustered bootstrap, 2,000 resamples, fixed seed.
- **Bar: the interval must be entirely below zero for the covariate to be kept.** The same bar the source author used (his NHL covariate: delta -0.0010, interval [-0.0018, -0.0002]).
- Calibration slope reported per arm per season. Null results published in the same table (RES-55).
- Evaluation size: the plan says "about 5,177 games" (the source author graded 4,550). Window: season_year 2023 to 2025 plus the banked part of 2026; masters end Dec 22, 2026.

## Fact 3: things that bear on what a pass would mean (read from the plan and the claim check; not run)

1. **No baseline exists in the estate to add this to.** The plan states that no NHL team rating fit exists here (the NHL stack is prop models), so the package builds both arms itself. A pass therefore shows the covariate improves a Bradley-Terry fit that nobody serves. "Keeping" it means keeping a component of a new NHL game-win model that has no consumer yet.
2. **The test has no market in it.** It is internal and paired. The claim check on the same source found that good probabilities are not an edge: the source's NFL numbers sit behind the closing market (0.63 to 0.64 against roughly 0.60 to 0.62), and the repo contains no betting record. Nothing in this test can support an edge claim, and any output is UNVALIDATED.
3. **The starter is the as-played starter.** The plan names this itself: the recorded starter in `goalie_boxscores_master.csv`, not the starter known before the game. The claim check shows the source's own NBA player adjustment fell from -0.0096 (who actually played) to -0.0041, not significant, with the injury report as used live. By analogy the covariate's measured gain could shrink or vanish with pregame-known starters. I have no NHL measurement of that gap; the analogy is from the source's NBA table.
4. **How likely is a pass if the borrow is real?** Using the source's own interval to back out a standard error (half-width 0.0008, so SE about 0.0004) and assuming our SE is the same, a true effect equal to his point estimate (-0.0010) would clear "entirely below zero" about 69% of the time. This is my arithmetic from his published interval and the same-SE assumption; it is not a measurement of ours.
5. **The sample size does not reconcile.** The plan quotes about 5,177 games. Using the plan's own count of 9,110 regular-season games in the master (2019-09-15 to 2026-12-22) and standard season lengths (my figures, not verified from a file: 1,082, 868, then 1,312 per full 32-team season), season_year 2023 to 2025 plus the banked 2026 partial is about 4,536 games, and four full seasons would be 5,248. Neither matches 5,177. The landed grade's manifest n governs; the discrepancy is recorded here so nobody quotes 5,177 as a fact.
6. **Two rows, one bar.** The covariate row and the Borrow 5 variant row are both held to the bar. The plan does not state whether the variant is paired against the no-covariate arm or against the plug-in covariate arm, and it does not say whether the two rows share a multiplicity adjustment.

## Landed grade (FILL FROM THE DESKTOP RUN BEFORE SUBMITTING)

| Row | n games | Paired delta log loss | 95% interval (day-clustered, 2,000, seed) | Bar met (entirely below zero)? | Calibration slope, with / without |
|---|---|---|---|---|---|
| Covariate vs none, pooled | | | | | |
| Covariate vs none, 2023 | | | | | |
| Covariate vs none, 2024 | | | | | |
| Covariate vs none, 2025 | | | | | |
| Covariate vs none, 2026 partial | | | | | |
| Borrow 5 variant (posterior mean), pooled | | | | | |

Also record: manifest input vintage (games_master through 2026-12-22), the number of refit weeks completed, and confirmation that no checkpointed week was skipped.

## Questions for Neon

1. **Bar adequacy.** Is "paired delta log loss, day-clustered 95% interval entirely below zero" a sufficient condition to keep the covariate in the fit? Or is a second condition required (for example a per-season sign check, as the MOD-68 bar has)?
2. **Multiplicity and the variant row.** Does the Borrow 5 posterior-mean row carry its own bar with a correction, count as one of two tests, or serve as descriptive only? And what is it paired against?
3. **What is being kept.** Given no estate NHL team-rating fit exists, what does a "kept change" ship into, and what further gate stands between a kept covariate and any use of the resulting probabilities (the repo rule is that serving needs held-out walk-forward evidence, with closing-line value against the market as the go/no-go)? Is a market-relative test a precondition for the keep, or the next gate after it?
4. **As-played versus as-known starter.** Should the keep require the result on a pregame-known starter basis (for example the confirmed or probable starter as of a stated hour), given the source's own NBA gap between the two bases? If yes, which pregame source defines "known" (this overlaps NHL-14 and NHL-15)?
5. (Only if the grade has landed.) Given the landed table above, may the covariate be kept, held pending the answers to 3 and 4, or dropped?

## What is NOT being asked

- Not asking for any change to a live lane, any order, or any serving path.
- Not asking Neon to re-grade or re-run; the desktop run is the grade.
- Not asking whether the source's design is correct in general, only whether this lane's bar and evidence suffice for its own keep.
- Not asking for contact with the repo owner. None will be made.

## What I did not check

- The PREREG, the desktop output, the package code and the data. None is on git.
- Whether the desktop run has started, finished or failed.
- The NHL season game counts in Fact 3 item 5 (my recollection of standard season lengths, not a file).
- The power figure in Fact 3 item 4 rests on one published interval and an equal-SE assumption.
