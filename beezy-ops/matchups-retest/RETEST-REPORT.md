# MOD-20 RETEST REPORT: NBA defensive matchups on the real bank

Built Dec 2, 2026, on the owner's order to pull the new matchup data and crunch the models again. Scope: the points and combos (PRA) families only. Nothing was wired anywhere; the points and combos live ban stands regardless of this result, and the tweet drafter was not touched.

## Verdict

**The kill stands, and it now stands on verified data.** The retest was ordered on a reasonable premise: that MOD-03e Stage C2 had been killed on inferior matchup data, and that the genuine bank might change the answer. The premise failed verification. The archive MOD-03e actually used is this same archive, byte for byte: all eight regular-season tarballs in the old working directory and in the new RES-36 bank have identical md5 checksums, and the pair table rebuilt from the new bank matches the original test's pair table row for row (1,770,658 rows, maximum difference 0.0). The original kill was already earned on the genuine article.

Because the data is the same, the faithful re-run lands where the original landed, to every printed digit: overall paired gain of the matchup model over the base model is -0.000012 ± 0.000082 log loss (a hair worse, deep inside noise), the high-usage starter slice gains +0.00006 ± 0.00012 against a bar of +0.0020 at 2.5 SE, and the ruling's four-part bar fails on lift, bias, and top-decile shift, passing only on slope. Verdict: **KILL, confirmed**. A secondary extension to combos (PRA), which the original test never ran, is also a null: +0.000067 ± 0.000081 overall, an order of magnitude under the lift bar and inside noise.

What the exercise did add is the thing the hunt prescribed and nobody had done: a first-principles verification of what a row in this bank actually means, run against our own DUCK-02 books. The bank is sound. The feature is what fails: pregame expected defender assignments, however clean the underlying data, add nothing measurable to a model that already conditions on minutes, usage, and team totals.

## Step 1: semantics verification of the bank

Source: `~/workspace/beezy/dataset-hunt/nba-matchups/` (shufinskiy/nba_data, Apache-2.0), stats.nba.com matchup rows. Full numbers in `outputs/semantics.json`.

**What a row is.** One row per game, per offensive player, per primary defender. `partial_possessions` is the share of the offensive player's on-floor team possessions with that defender as the primary matchup; the counting stats (`player_points`, assists, turnovers, blocks, FGM/FGA, 3PM/3PA, free throws, help stats) are the offensive player's production on those possessions. `team_id` is the offensive player's team (verified on 100.0% of possessions against DUCK-02). File year is the season start year: `matchups_2023.csv` is the 2023-24 regular season (games 22300001 to 22301229, Oct 24, 2023 to Apr 14, 2024), and `matchups_po_2023` is the 2024 playoffs (all game ids start with 4; Apr 20 to Jun 17, 2024). Regular-season files carry no playoff ids and no duplicate (game, player, defender) rows.

**Reconciliation against DUCK-02 (2023-24 and 2024-25).**
- Possessions: summed over defenders, an offensive player's partial possessions recover his on-floor team possessions at a median ratio of 0.983 (middle 80% between 0.92 and 1.08). Summed over a whole team they run at 4.95 times team possessions, exactly as expected with five offensive players on the floor.
- Defender validity: 99.997% of partial possessions name a defender who, in DUCK-02, played that game for the opposing team. Same-team defenders: 0.0%. Not-in-game residue: about 0.002%, negligible.
- Named plausibility: in the first game of the 2023 file (Cleveland at Indiana, Oct 25, 2023), Donovan Mitchell's top primary defender is Bruce Brown (33.9 partial possessions) and Tyrese Haliburton's are Darius Garland and Isaac Okoro. Season-long, the most frequent primary defenders are the names a coach would pick: Doncic draws Sochan, Keegan Murray, and Dillon Brooks; Tatum draws Hart, Nesmith, and Middleton; Gilgeous-Alexander draws Keon Ellis, Brooks, and Derrick Jones Jr.
- Points attribution: summed matchup points run at a median 104.9% (2023-24) and 103.5% (2024-25) of actual team points, because the source attributes some baskets against more than one defender by construction. At player level (games with 10+ points) the median ratio is exactly 1.00. This is the same source property MOD-03e disclosed; ratios are unaffected because the test uses per-100-possession rates with within-team centering.

**Quirks, stated plainly.**
- `matchup_minutes` does not reconcile with floor time: summed over defenders it covers only about 39% of a player's seconds on the floor. It appears to count only tracked primary-matchup time. Exposure weights must use partial possessions (which reconcile at 98%), never matchup minutes. The original test already did this.
- `switches_on` is uniformly zero in the 2023 file despite the column existing: a dead column in this scrape. (The test's switching measure is assignment entropy, computed from the possession shares, so nothing depends on it.)
- A handful of rows carry zero partial possessions (133 of 230,703 in 2023-24), and the 2019-20 and 2020-21 files cover shortened seasons (967 and 1,080 games), as they should.

Semantics verdict: **PASS**. The bank means what it appears to mean, and it joins to DUCK-02 on game_id with no date arithmetic.

## Step 2: the retest

Method: MOD-03e's Stage C2 pipeline (`mod03e/code/step3_matchups.py`) re-run with exactly five changes, all of them paths: the matchup source directory now points at the RES-36 bank, the pairs cache is rebuilt fresh in this lane (never the original cache), and outputs land in this lane. Everything else is untouched: the same shrunk Ridge suppression fit (alpha 400, possession weights, cross-season recency decay, strict prior-seasons-only fitting), the same pregame expected assignments (positional affinity times projected minutes, flattened by switching entropy, blended with shrunk direct history), the same within-team centering, the same Beta calibration maps, the same grading population (pooled 2023-24 and 2024-25 holdout rows with panel probability in [0.15, 0.85], n = 33,690), the same game-clustered bootstrap (B = 2,000, seed 11), and the same four-part kill bar from RUL-20261202-B Q2. Code: `code/retest_points.py` (diff against the original is in the run notes; it is five path lines).

| Read | Retest (MOD-20) | Original (MOD-03e C2) | Bar |
|---|---|---|---|
| Overall paired gain | -0.000012 ± 0.000082 | -0.000012 ± 0.000082 | +0.0010 at 2 SE, or slice path |
| Starter slice gain (n = 10,010) | +0.00006 ± 0.00012 | +0.00006 ± 0.00012 | +0.0020 at 2.5 SE |
| Calibration slope, M1 vs M0 | 1.079 vs 1.109 | 1.079 vs 1.109 | inside [0.92, 1.08], no worse than M0 |
| Mean bias, M1 | -0.250 pts | -0.250 pts | within 0.15 pts |
| Top-decile shift gain | +0.00019 ± 0.00064 | +0.00019 ± 0.00064 | wins at 2 SE |

Four-part bar: lift FAIL, slope PASS, bias FAIL, top-decile FAIL. **KILL.** The digit-for-digit agreement is itself the evidence that the pipeline is deterministic and that no data upgrade was hiding underneath the original result. Full output: `outputs/retest_ablation.json`; original for comparison: `mod03e/outputs/matchup_ablation.json`.

**Secondary: combos (PRA).** The original design tested points only. As a labeled secondary extension, the same centered matchup delta was applied to the PRA sim distribution and graded against MOD-03e Stage B's independence-form calibrated probabilities, same holdout, same bootstrap. Overall gain +0.000067 ± 0.000081 (0.8 SE, n = 32,698); starter slice +0.000039 ± 0.000140 (n = 9,945). The PRA slope defect (0.81, the known Stage B miss) is untouched by the shift (0.818). Read descriptively against the bar-1 magnitudes, this is a null: the matchup feature does not earn its place in combos either. Full output: `outputs/retest_pra.json`; code: `code/retest_pra.py`.

## What the new bank genuinely adds

Two things, neither of which can change this test. First, a 2025-26 regular-season file (240,839 rows) and playoff files for every season: the 2025-26 rows sit after the holdout, so walk-forward discipline keeps them out of this grading, but they extend the fit base for any future fold (a 2025-26 holdout would first need a Stage A model and panel lines for that season, which do not exist yet). Second, an independently verified copy of the archive with semantics now documented, so no future lane has to re-derive what these rows mean or re-litigate whether the data was real.

## Bottom line

The matchup question has now been asked twice on the same verified data, once by construction and once by deliberate retest, and the answer is the same: expected defensive assignments carry no pricing signal for points or combos beyond what minutes, usage, and team totals already carry. This closes the matchup question on evidence rather than on a data excuse. If it is ever reopened, the honest trigger is a different feature idea (for example, realized in-game assignment changes), not a third run of this one.

## Files

- Report: `matchups-retest/RETEST-REPORT.md` (this file)
- Semantics: `matchups-retest/outputs/semantics.json`, code `matchups-retest/code/verify_semantics.py`
- Points retest: `matchups-retest/outputs/retest_ablation.json`, graded rows and deltas in `matchups-retest/outputs/`, code `matchups-retest/code/retest_points.py`, run log `matchups-retest/outputs/retest_points_run.log`
- PRA secondary: `matchups-retest/outputs/retest_pra.json`, code `matchups-retest/code/retest_pra.py`
- Kill ledger: `matchups-retest/outputs/kill_ledger.json`
- Pairs from the new bank: `matchups-retest/data/matchup_pairs_newbank.parquet`
