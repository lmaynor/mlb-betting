# Argon Missing Evidence, Items 2 and 4 (RFQ Gate Directions, Nov 10, 2026)

Produced Nov 10, 2026. Read-only analysis of the lmaynor/mlb-betting repo and the Oct 16 to Nov 1, 2026 settled Kalshi combo corpus. No repo code changed.

**Method note on the corpus.** The original analysis scratch (/tmp) was wiped by a VM restart mid-run. The corpus and all inputs were rebuilt from source under `~/workspace/argon-evidence/` (combos re-pulled from the public Kalshi API: 210,601 lines, 208,272 combos plus day-window rows; snapshots re-fetched from GCS through a reconstructed REST storage shim; 48,666 combo leg records, 13,776 unique priced legs, 13,623 settled). Where a number comes from the pre-restart full replay (88,620 replayed records), it is labelled as such; the rebuild's leg-level measurements are independent of that replay and are labelled fresh.

---

## Item 1: Full same-player correlation pair matrix

Machinery: `scripts/kalshi_sgp_rho.py` realized estimator (Gaussian-copula MLE on a rho grid, game-clustered bootstrap, 60 reps), run on every priced leg in the rebuilt corpus with the pair threshold lowered from the Nov 2 study's 300 pairs to 40 pairs so thin pairs surface. Marginals are the pricer's de-vigged consensus fairs (legs restricted to 0.03 < p < 0.97, binary rung outcomes). Cross-checked against the Nov 2 published pairs: NBA points x threes reproduces exactly (rho 0.70, CI [0.60, 0.80]); NFL rec_yds x receptions refines to rho 0.78 [0.70, 0.85] (Nov 2: 0.76 [0.60, 0.85]).

### 1a. Same-player prop pairs, realized (fresh measurement)

| Sport | Pair | n pairs | n games | rho | 95% CI (game-cluster bootstrap) | SE | Realized lift | Flag |
|---|---|---|---|---|---|---|---|---|
| NBA | points x threes | 2,030 | 88 | 0.70 | [0.60, 0.80] | 0.054 | 1.47 | no |
| NBA | assists x points | 1,909 | 102 | 0.34 | [0.15, 0.53] | 0.104 | 1.26 | no |
| NBA | points x rebounds | 1,756 | 79 | 0.34 | [0.20, 0.50] | 0.084 | 1.30 | no |
| NBA | assists x threes | 723 | 72 | 0.28 | [0.10, 0.45] | 0.103 | 1.30 | no |
| NBA | assists x rebounds | 589 | 66 | 0.24 | [0.02, 0.45] | 0.121 | 1.40 | no |
| NBA | rebounds x threes | 539 | 65 | 0.34 | [0.17, 0.50] | 0.091 | 1.43 | no |
| NFL | rec_yds x receptions | 2,353 | 41 | 0.78 | [0.70, 0.85] | 0.046 | 1.30 | no |
| NFL | pass_tds x pass_yds | 1,378 | 42 | 0.34 | [0.02, 0.68] | 0.189 | 1.08 | no |
| NFL | pass_yds x rush_yds | 794 | 37 | -0.30 | [-0.65, 0.00] | 0.187 | 0.78 | no |
| NFL | receptions x rush_yds | 668 | 41 | -0.46 | [-0.70, -0.30] | 0.104 | 0.86 | no |
| NFL | rec_yds x rush_yds | 327 | 31 | -0.50 | [-0.75, -0.05] | 0.200 | 0.80 | no |
| NFL | pass_tds x rush_yds | 318 | 35 | 0.06 | [-0.28, 0.48] | 0.204 | 0.81 | no |
| NHL | goals x points | 84 | 19 | 0.82 | [0.35, 0.90] | 0.145 | 2.38 | **YES, exceeds 1.53x** |
| NHL | assists x goals | 48 | 12 | 0.02 | [-0.45, 0.40] | 0.211 | 1.68 | **YES, exceeds 1.53x (point estimate only)** |

Flag rule (Argon's): realized lift above Kalshi's ~1.53x average same-player charge means the copula at measured rho can underprice the joint relative to what the market charges, so the pair is an underpricing risk if admitted.

Reading of the flags:

- **NHL goals x points (2.38x, n=84, 19 games):** the lift is largely mechanical. A goal is a subset of a point (goal or assist), so the joint is close to P(goal) whenever the points rung sits at or below the goals rung. This is a containment pair, not a correlation discovery; the Gaussian copula is the wrong shape for it, and Kalshi's charge comparison does not apply cleanly. Treat as: never price same-player NHL goals x points off the copula; if it is ever priced, price it as P(goal) directly.
- **NHL assists x goals (1.68x, n=48, 12 games):** the lift point estimate trips the flag but the rho CI spans zero ([-0.45, 0.40]) and the sample is 12 games. Unmeasurable at this corpus size; the flag is a sample-size artifact until NHL volume grows. Note the Nov 2 study left all NHL pairs unpublished for exactly this reason (CI width).
- **NBA points x threes:** Nov 2 measured realized lift 1.58x (above the 1.53x charge, Argon's named risk example). The fresh full-corpus measurement is 1.47x, just under the charge. The pair sits on the flag boundary; which side it lands on depends on the leg universe (Nov 2 used the settled-legs study set, this run uses every priced leg in the corpus). Conservative treatment: keep the +0.05 rho buffer / upper-bound pricing Argon specified for this pair.
- Every other NBA/NFL same-player pair measures realized lift 0.78x to 1.43x, all below the 1.53x charge. The three negative-rho NFL pairs (any x rush_yds for the same player) are real structure: rushing volume by a receiver or QB trades off against receiving/passing volume. The pricer's conservative stack floors negative rho at 0, which overprices those joints (safe direction for a layer).

Pairs Argon named that remain unmeasured, with the reason:

- **NFL rush_yds x rush_tds (same player) and NFL pass_yds x pass_tds (same player):** zero pairs exist in the corpus at any threshold. Kalshi prices anytime-TD as its own series rather than numeric rush_tds/pass_tds rung markets, so these legs never appear in combos in rung form. They cannot be measured from combo flow; they would need the TD-series legs wired as a stat first.
- **NBA points x rebounds, points x assists, rebounds x assists (same player):** measured above (assists x points = points x assists). All three were in fact missing from the Nov 2 publication (only points x threes was published for the NBA) and are now filled in: rho 0.34 / 0.34 / 0.24.

### 1b. Kalshi implied (market) lifts, same-player

The implied side is thin because pure 2-leg same-player combos are rare in the flow (most same-player flow rides inside larger combos, where no clean implied lift exists). Cross-game baseline lift in this corpus: 1.021 (n=228).

| Sport | Pair | n 2-leg combos | Median implied lift | Mean implied lift | Implied rho (raw / baseline-adj) |
|---|---|---|---|---|---|
| NFL | rec_yds x receptions | 55 | 1.53 | 1.91 | 0.52 / 0.54 |
| NFL | rec_yds x rush_yds | 5 | 1.02 | 0.96 | 0.02 / -0.00 |

The one pair with a real implied sample, NFL rec_yds x receptions, is charged at a median 1.53x, exactly Kalshi's stated average same-player charge, while its realized lift is 1.30x. On lift, Kalshi overcharges this pair; on rho, the market's implied rho (0.52 to 0.54) sits well below the realized rho (0.78), because at these marginal levels a higher rho produces a smaller lift. Lift is the quantity that enters combo pricing, so the lift comparison governs: this pair is safe to price at measured rho. No NBA same-player pair had 5 or more pure 2-leg combos, so no NBA implied lifts exist; the 1.53x average charge is the only market reference for NBA pairs.

For context, the different-player pairs Argon also asked to see (fresh, same run): NBA points x rebounds rho 0.14 [0.10, 0.25] lift 1.27 (n=13,458); NBA assists x points rho 0.14 [0.10, 0.20] lift 1.26 (n=14,030); NBA assists x rebounds rho 0.18 [0.07, 0.33] lift 1.35 (n=5,357); NBA points x threes rho 0.12 [0.05, 0.20] lift 1.27 (n=14,344); NFL pass_yds x rec_yds rho 0.28 [0.15, 0.45] lift 1.12 (n=9,811); NFL pass_tds x pass_yds rho 0.44 [0.10, 0.68] lift 1.07 (n=1,220). Full 42-row different-player table is in `~/workspace/argon-evidence/realized_pairs.json`.

### 1c. Calibration of the copula at measured rho (feeds the Direction 2 grade)

Argon's promotion test needs realized vs copula-predicted joint hit rate within +/-2pp. Measured on every distinct priced same-player pair instance in the corpus (side-adjusted, deduplicated by game/player/pair/marginals, legs restricted to the 0.03 to 0.97 band):

| Pair | n instances | Realized joint | Copula prediction at measured rho | Error |
|---|---|---|---|---|
| assists x points | 620 | 0.552 | 0.471 | +8.1pp |
| assists x rebounds | 260 | 0.465 | 0.401 | +6.5pp |
| assists x threes | 214 | 0.519 | 0.451 | +6.8pp |
| pass_tds x pass_yds | 978 | 0.607 | 0.518 | +8.9pp |
| points x rebounds | 611 | 0.589 | 0.454 | +13.5pp |
| points x threes | 666 | 0.583 | 0.497 | +8.6pp |
| rebounds x threes | 166 | 0.530 | 0.437 | +9.4pp |
| **All measured pairs** | **3,515** | **0.570** | **0.478** | **+9.2pp** |

**This fails Argon's +/-2pp calibration prong on every pair.** But the decomposition matters: the same instances' marginals are themselves biased. Mean per-leg marginal bias (realized minus fair) on these exact pair instances runs +5.0 to +10.2pp per leg, and across all distinct priced legs in the corpus the marginal bias is +6.8pp overall (NBA +7.6pp on 7,371 legs, NFL +5.7pp on 6,916, NHL +8.4pp on 1,244). In other words, the copula is being fed marginals that are 5 to 10 points low (this is the same mid-p fair bias as Item 2), and the joint error (+9.2pp) is roughly the sum of the two marginal errors, not evidence the rho values are wrong. The realized-rho MLE in section 1a is fit to outcomes given those same marginals, so the rho table stands; what fails is joint prediction from biased marginals. Until the marginal bias is fixed, no same-player (or any) joint calibration test can pass +/-2pp, and Direction 2's calibration prong should be scored on bias-corrected marginals or deferred until the bias work lands.

### 1d. Direction 2 population grade (from the pre-restart full replay; PR #212 not yet merged)

Argon's packet figure was ~5,642 combos (7.4% of the 76,246-combo quote-pass pool). The full-corpus replay reconstruction found 7,386 combos rejected solely as REJ_SGP_SAME_PLAYER out of 88,620 replayed records; the universes differ (all replayed records vs the quote-pass pool), which is why the counts differ.

- Lay-at-market on the population: **+5.92c/contract, day-clustered 95% CI [+2.94c, +8.41c]**. Clears Argon's +4.0c point bar, and the 95% lower bound (+2.94c) clears his -3.0c floor.
- Under a same-player-relaxed pricer (measured rho 0.70 / 0.76 substituted for the two then-published pairs, 0.30 placeholder for unmeasured pairs): 6,174 of 7,386 quoted; 71 simulated would-fills at **-10.05c/contract [day-clustered -32.76c, +25.57c]**. Better than the -21.5c baseline (Argon's "strictly better" prong passes) but still negative with a CI spanning zero.
- Score against the Nov 13 promotion rule: lay-at-market PASS, lower-bound PASS, would-fill improvement PASS, calibration FAIL (section 1c, with the marginal-bias caveat). Net: the population is worth laying at market prices, but our own bid should not be filled until the marginal bias is corrected; the grade supports Argon's grade-first stance, not promotion yet.
- The by-pair split of this population grade was not produced: the run that would have computed it died with the /tmp wipe, and the population grade itself comes from the pre-restart replay. Rebuilding it requires rerunning the full replay (about 10 minutes of compute) on the rebuilt inputs in `~/workspace/argon-evidence/`; the leg inputs are rebuilt and waiting, so this is a rerun, not a rebuild. Flagged as the one open sub-item.

---

## Item 2: Stratification of the would-fill population

Reference population (Argon's packet, from the gate audit's rerun): n=450 would-fills at -21.5c/contract. That session's records did not survive. The pre-restart full replay for this task reconstructed the population independently: **n=461 would-fills at -24.46c/contract, day-clustered 95% CI [-34.05c, -4.42c]**, consistent with the reference figures. All strata below are from that reconstruction (QUOTE config: SGP on, max_unpriced_legs=16, staleness 2400s, 120-minute snapshot cap). P&L is simulated lay P&L at our bid, net of fees, per contract. CIs are day-clustered.

Headline attribution: fills averaged a traded YES price of 0.545 against our mean fair of 0.180, and the combos actually hit YES 49.7% of the time. The market price was nearly right; our fairs were far too low. That is the adverse-selection signature, and the strata below show it concentrates in bounded pricing.

### (a) Exact-priced vs bounded-priced

| Stratum | n fills | Mean c/contract | Day-clustered 95% CI | Share of fills | Share of total loss |
|---|---|---|---|---|---|
| Exact (n_unpriced = 0) | 172 | -11.57 | [-19.32, +11.78] | 37.3% | 17.6% |
| Bounded (n_unpriced >= 1) | 289 | -32.13 | [-41.52, -15.85] | 62.7% | 82.4% |
| Bounded, 1 to 3 unpriced legs | 235 | -29.04 | [-36.54, -13.34] | 51.0% | |
| Bounded, 4+ unpriced legs | 54 | -45.60 | [-65.87, -26.56] | 11.7% | |

Bounded pricing is the single largest loss driver: under two-thirds of fills produce over four-fifths of the loss, and the loss deepens monotonically with the number of unpriced legs. Exact-priced fills still lose (-11.6c) but their CI spans zero. This is the direct evidence behind Argon's Candidate 1 cap of max_unpriced_legs = 3 rather than the tested 16, and it suggests even the 1 to 3 band deserves its negative grade (-29.0c) being weighed in the Nov 11 replay test.

### (b) Same-game vs pure cross-game

| Stratum | n fills | Mean c/contract | Day-clustered 95% CI |
|---|---|---|---|
| Contains a same-game group | 191 | -20.81 | [-35.60, +7.45] |
| Pure cross-game | 270 | -27.04 | [-39.03, -14.74] |

Mix note: in this reconstruction same-game fills are 41% of fills, not the 61% recorded in the Nov 2 pass; the segment mix differs between replay passes (snapshot availability), so cross-pass segment comparisons should be made on rates, not shares. On rates, cross-game fills are at least as bad as same-game fills here, which cuts against blaming the loss on SGP correlation error: the loss is present where no correlation assumption exists at all.

### (c) Mid-p leg fair bias exposure

The Nov 2 calibration measured single-leg fairs running low in the p 0.35 to 0.80 band (NBA +9 to +13 points realized above fair; NFL +2 to +5; NHL +9 to +21 on n=306). The fresh marginal measurement on this corpus (section 1c) finds the same direction everywhere: +6.8pp overall realized above fair.

| Stratum | n fills | Mean c/contract | Day-clustered 95% CI |
|---|---|---|---|
| No priced leg in p 0.35 to 0.80 | 27 | +13.60 | [-16.93, +25.42] |
| At least 1 priced leg in the band | 434 | -26.83 | [-38.77, -6.52] |
| Mid-p legs >= 50% of priced legs | 406 | -27.04 | [-39.33, -6.93] |

Exposure is near-universal (mean mid-p share of priced legs: 0.77 among fills vs 0.82 among all priced combos), so there is no clean dose response to measure; but the only positive stratum in the entire decomposition is the small set of fills with zero mid-p legs. Read: the loss is what you get when biased-low fairs compound across legs; a fill almost always contains a mid-p leg, and when it does not, it makes money.

### (d) Leg count bands

| Legs | n fills | Mean c/contract | Day-clustered 95% CI |
|---|---|---|---|
| 2 to 3 | 113 | -10.17 | [-31.36, +12.20] |
| 4 to 7 | 243 | -27.40 | [-42.31, -5.85] |
| 8 to 15 | 103 | -32.23 | [-59.00, -14.42] |
| 16+ | 2 | -74.38 | n/a (n=2) |

Loss worsens monotonically with leg count, consistent with per-leg fair bias compounding multiplicatively through the joint (each leg's fair a few points low compounds into a joint fair far below the traded price, so our lay bid sits far above a fair that was never real).

### (e) Day concentration

Fills span 14 days, Oct 16 to 31, 2026.

| Day(s) | n fills | Mean c/contract |
|---|---|---|
| Oct 18 | 191 | -23.02 |
| Oct 25 | 134 | -36.39 |
| Oct 22 | 18 | -67.50 |
| Oct 31 | 32 | -32.66 |
| Oct 23 | 17 | +23.62 |
| Oct 27 | 20 | +22.37 |
| Remaining 8 days | 49 | mixed |
| **Excluding Oct 18 and Oct 25** | **136** | **-14.73** |

Two days (Oct 18 and Oct 25, both heavy NFL Sundays) hold 70.5% of fills and 82.2% of the loss. But the loss is not a two-day artifact: removing both days leaves 136 fills at -14.73c, still clearly negative. Day concentration amplifies the loss; it does not explain it.

### Item 2 conclusion

Attribution of the roughly -21.5c to -24.5c would-fill loss, in order:

1. **Bounded pricing (largest identified share).** Bounded fills are 62.7% of fills and 82.4% of the loss; within bounded, more unpriced legs means worse P&L. Pricing a combo off a subset of its legs systematically understates the joint when the dropped legs correlate with the priced ones, and the fill mechanism selects exactly those.
2. **Mid-p marginal fair bias (the mechanism underneath both exact and bounded losses).** Fairs run about +6 to +7pp low overall and +9 to +13pp low in the NBA mid-p band; joints compound that into fairs far below traded prices (fills: mean fair 0.180 vs traded 0.545 vs realized 0.497). Exact-priced fills still lose -11.6c, and cross-game fills (no correlation assumption) lose -27.0c, both of which point back at the marginals rather than the copula.
3. **Segment mix and day concentration (amplifiers, not causes).** Loss worsens with leg count and concentrates on two NFL Sundays, but no segment or day subset flips the sign except the tiny no-mid-p stratum.

Practical consequence for the gate decisions: fixing bounded pricing alone (the Candidate 1 cap) removes the worst tail but leaves the exact-priced, bias-driven loss in place. The binding fix is the marginal bias in the 0.35 to 0.80 band; until fairs in that band calibrate, simulated fills at our bid will keep losing in every stratum that contains a mid-p leg, which is nearly all of them.

---

## What is still owed

- Item 1 is complete except the Direction 2 by-pair population split (noted in 1d), which needs one full-replay rerun on the rebuilt inputs.
- Item 5 from Argon's missing-evidence list (post-PR #212/#213 replay baseline) is untouched; PRs #212 and #213 are not yet merged, so that item is not yet runnable as specified.
- All rebuilt inputs, scripts, and result JSONs persist in `~/workspace/argon-evidence/` (combos_full.jsonl, all_legrecs.jsonl, all_leg_results.pkl, realized_pairs.json, implied_same_player.json, grade_pairs.py, build_inputs.py, rest_storage.py), so a VM restart cannot wipe this evidence again.
