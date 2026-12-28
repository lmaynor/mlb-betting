# Neon consult pack: MOD-68 NBA pace-efficiency totals (BayesRatings Borrow 3), ruling owed before any kept change ships

Date: Dec 27, 2026. Registry: MOD-68 nba-pace-efficiency-totals (status building; Neon ruling OWED, model change, framework gate; the checker lists it OWED-NEON). Related: MOD-39 nba-game-lines-ot-mixture (REVERT_TO_REFINEMENT Dec 4, 2026), MOD-07 engine-01-shared-trunk, RES-27 m4-nba-verification, RES-55 (change-grading discipline). Source plan: BAYESRATINGS-BORROWS-PLAN-2026-12-24.md.

Decision this unblocks: whether MOD-68 may be kept as a model change, which lifts the OWED-NEON flag. Per the plan, meeting the bar earns "a hillclimb step proposal against MOD-39"; adoption is a separate step under RES-55 and this ruling. Nothing is built or served on the strength of this pack, and nothing places money.

READ FIRST, before submitting:

1. **The desktop run is the record of record, and nothing on git shows it has landed.** The plan says rulings are "requested against the landed grades, not manufactured in this lane". The "Landed grade" table is blank. Fill it from `desktop-runner/results/mod68-pace-totals-test.json` and the grade table under `desktop-runner/outputs/mod68-pace-totals-test/` before this pack goes to Neon.
2. **A VM smoke check ran the full walk-forward by accident and pointed against the variant.** This is as instructed by Luc (Dec 27); it is not recorded in any document on git, and I do not have its numbers. It is disclosed here so Neon is not surprised later. It is not a grade: the smoke run was not the preregistered desktop package, and the bar below is scored once, on the desktop run. The pack must not be used to relax or reword the bar in light of the smoke result. If the desktop run agrees with the smoke check, the expected outcome is a published null (RES-55).

## Verified state (what was read, from git, Dec 27, 2026)

- The lane is registered and its settling test is frozen in a PREREG on the VM (`~/workspace/beezy/mod-68-nba-pace-efficiency-totals/PREREG.md`). I did not read it; it is not on git. Everything below is from the plan and the registry row.
- Desktop package `mod68-pace-totals-test` queued Dec 24, 2026, resume-safe, checkpointed per refit week. The desktop was unattended until Dec 29.
- The source is the bayesratings repo (AGPL-3.0). Reimplementation from the design only, no code copied, owner not contacted.
- Evaluation size: n = 3,687 games (the plan said about 3,700).

## Fact 1: the design under test

The total is built from possessions and efficiency instead of a points regression.

- Regulation only: each team's expected regulation points are expected possessions times expected points per possession, from decayed team pace and offensive/defensive efficiency states built from earlier games only, combined as own offense plus opponent defense minus league efficiency. Ridge fit on regulation scores.
- Overtime lift from the margin distribution: P(OT) is the tie mass at the end of regulation under the game's margin mean and sigma; the lift is P(OT) times the fit-window mean OT increment.
- Comparator, pinned in the plan: ENGINE-01 T1's total mean, a single Normal over OT-inclusive finals, the path of record. Its per-game prediction is banked in MOD-39's grading frame (`total_mean`), so there is no comparator refit. Only the totals construction differs between arms.
- Refit weekly (Tuesday anchor). Window: the MOD-39 archive seasons 2022-23 to 2025-26 (possessions bank coverage). MOD-39's sealed vault games (25% lock) are excluded so that MOD-39's seal is not broken.

## Fact 2: the preregistered bar (frozen before the run)

- Statistic: paired error difference, variant minus T1, on identical games, with day-clustered bootstrap 95% intervals, by season and pooled.
- **Bar: the pooled paired delta MAE interval entirely below zero, AND no season's paired delta squared error interval entirely above zero** (n = 3,687). The plan words the second condition as "delta RMSE not worse (interval not entirely above zero) in any single season". The item and the plan name the statistic differently (squared error versus RMSE); the PREREG on the VM states which, and the landed table should say.
- Otherwise the null is published in the same table (RES-55).
- The source author's own result, which this bar copies: pooled MAE delta -0.070 with interval [-0.132, -0.007], RMSE better in all four seasons.

## Fact 3: things that bear on what a pass would mean (from the registry and the plan; not run)

1. **Nothing in the test touches the market.** It compares two internal totals constructions. The estate's closest precedent, MOD-39 (a regulation core plus OT mixture replacing the same T1 total), graded REVERT_TO_REFINEMENT on Dec 4: a significant paired log loss loss on totals (-0.00203, z about -5), paired log loss versus the close of -0.036 to -0.038, and a side finding that T1's totals at the closing strikes were worse than a coin flip on that slice (log loss 0.729 versus ln 2 = 0.693), so the maker-fair headroom on that slice measured as none. A lower MAE against realized totals, even if it clears the bar, says nothing about those closing-strike results.
2. **The OT premise was graded immaterial once already.** RES-27 (Dec 2) found T1's departure from regulation-only discipline "measured and immaterial; no refit owed". MOD-68's overtime lift targets that same thing. The part of MOD-68 that is new is the pace-efficiency decomposition of regulation points; the evidence cannot separate the two parts of the construction (the test has one variant, not two).
3. **The effect size is small against what matters.** The source author's pooled MAE gain was 0.07 points. The grade table should carry T1's baseline MAE so the gain can be read as a fraction of it; I did not look it up.
4. **How likely is a pass if the borrow is real?** Backing a standard error out of the source author's interval (half-width 0.0625, so SE about 0.032) and assuming our SE is the same, a true effect equal to his point estimate (-0.070) would clear "entirely below zero" about 59% of the time on the pooled condition alone, before the per-season condition. This is my arithmetic from a published interval and the same-SE assumption, not a measurement of ours. Our n (3,687) and his differ; his n is not recorded in the plan.
5. **The vault is not wholly clean.** The Dec 19 vault exposure audit (MOD-65-VAULT-EXPOSURE-AUDIT-2026-12-19.md, cited in the MOD-39 row) found a vault-inclusive aggregate influenced MOD-39's hypothesis selection. MOD-68 excludes the vault games from its evaluation, which protects the seal, but the evaluation set is the same non-vault archive that MOD-39's development used, so it is not a fresh holdout. The pack states this so Neon can weigh it. I did not check how large the overlap is.
6. **Multiplicity.** One variant and one bar, but the bar has two conjuncts and is evaluated on four seasons plus pooled. The plan does not describe a multiplicity treatment for the per-season conjunct.

## Landed grade (FILL FROM THE DESKTOP RUN BEFORE SUBMITTING)

| Slice | n games | Paired delta MAE | 95% interval | Paired delta squared error or RMSE | 95% interval | Season condition ok (interval not entirely above zero)? |
|---|---|---|---|---|---|---|
| 2022-23 | | | | | | |
| 2023-24 | | | | | | |
| 2024-25 | | | | | | |
| 2025-26 | | | | | | |
| Pooled (n = 3,687) | | | | | | n/a (pooled MAE must be entirely below zero) |

Also record: T1 baseline MAE and RMSE, the manifest input vintage, refit weeks completed with none skipped, the number of games excluded by the vault fence, and whether the record-of-record desktop result matches or differs from the VM smoke check in direction.

## Questions for Neon

1. **Bar adequacy.** Is the pooled MAE condition plus the no-season-worse condition sufficient to keep the variant as a hillclimb step proposal against MOD-39? Which statistic defines the second condition: squared error or RMSE?
2. **Market-relative evidence.** Given that MOD-39's regulation-plus-OT construction lost against the close and that T1's own totals were anti-predictive at closing strikes on its slice, must a keep or even a step proposal include a comparison to the closing total (log loss or MAE against the close on the same games), or is the internal paired test enough for a step proposal with the market test as the next gate?
3. **Separating the two parts.** The construction bundles the pace-efficiency regulation model with an OT lift that RES-27 found immaterial. If the bar is met, may the whole bundle be kept, or must the two parts be tested apart first?
4. **Fresh holdout.** The evaluation set is the non-vault MOD-39 archive, which MOD-39's work has already looked at. Does the ruling require a forward or otherwise untouched window (for example 2026-27 games after the evaluation cutoff) before adoption, as distinct from a step proposal?
5. **What the smoke check does to the record.** If the desktop run and the smoke check disagree in direction, which governs and what must be recorded?
6. (Only if the grade has landed.) Given the landed table, may MOD-68 be kept, held pending 2 to 4, or closed as a null?

## What is NOT being asked

- No change to the T1 serving path, any live lane, any order or any money.
- No re-run or re-grade by Neon; the desktop run is the grade.
- No reopening of MOD-39's verdict or its vault.
- No contact with the source repo's owner. None will be made.

## What I did not check

- The PREREG, the desktop output, the package, the data, and the smoke check's numbers. None is on git.
- Whether the desktop run has started, finished or failed.
- The overlap between MOD-68's evaluation set and MOD-39's development set.
- T1's baseline MAE.
- The power figure rests on one published interval and an equal-SE assumption.
