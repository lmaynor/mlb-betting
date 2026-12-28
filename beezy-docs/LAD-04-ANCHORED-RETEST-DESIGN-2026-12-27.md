# LAD-04 anchored re-test: preregistration-style design

Dec 27, 2026. Design only. Nothing here was run, no data was read, and nothing in this document is a trading input. The run happens later, on cheap laptop compute.
Registry items: LAD-04 (alt-rung +200 model-distribution test, DONE Nov 16, 2026, NO for every stat), LAD-05 (milestone arm test, NO), MOD-08 mod-reb-v2, MOD-09 mod-ast-v2, MOD-10 mod-3pm-v2.
Governing text: the Dec 27 Neon ruling, Part 3 Addendum and "The ALT Consequence" (beezy-docs/argon-rulings/2026-12-27-exact-strike-prot-anchored-ladder-NEON-RULING.md).

## 1. Plain language first

**What is being tested.** LAD-04 priced alternate prop rungs from our own model distribution and bet the rungs where our fair beat the posted price. It lost on every stat. Neon ruled that this indicts unanchored model tails and not necessarily anchored shape, and that the anchored version must be re-tested on banked snapshots before any alternate-line taker lane goes live. This document is that test's design: who and what is in it, exactly how the anchored price is built, the bars it has to clear, and how it is graded.

**What a pass would mean.** At most, "worth a forward paper shadow". Nothing places an order. A null or negative result is a valid deliverable and leaves the lane off.

**Five things I found while designing it that Luc or Neon should see before the data is read** (details in section 9):

1. **The ECE bar cannot be met by a perfect model at the sizes this test will have.** I simulated a perfectly calibrated predictor. With 300 fired rungs its expected 10-bin ECE is 0.069; with 1,000 it is 0.038; it only reaches 0.015 at about 6,000. LAD-04's fired slices were 74 to 264 rungs. As written, the bar rejects everything that small. The design reports the literal ECE and a noise-adjusted ECE and asks Neon which reading governs.
2. **LAD-04's own tail table looks more like a shape error than a location error.** The +1 rung was honest (worst miss 1.6 points) and the overprediction grew with distance (rebounds +7.1 points at +2). A shift at the main line, which is what the ruled construction does, fixes location. If the error is in tail width, anchoring may change little. The design includes a decomposition to tell the two apart. This is a reading of the table, not a fitted result.
3. **The LAD-04 test code is not on git.** The item pointed to branches matching beezy-ops/lad*. No such branch exists on origin or locally. The LAD-04 report says its extraction and analysis code is in ~/workspace/alt-rung-work/ (not a repository). This design therefore specifies the construction in full instead of pointing at code, and the replication step (section 5, control C1) exists to prove the rebuilt pipeline reproduces LAD-04 before anything new is believed.
4. **The data LAD-04 used has already been seen, by the hypothesis.** The anchored construction was proposed after LAD-04 failed, so re-running it on the same Oct 16 to Nov 15 window can falsify it but cannot confirm it. The only clean confirmation is data banked after Nov 15. The design scores the old window as development and the post-Nov 15 window once, as confirmation.
5. **The sanctioned distribution models are not LAD-04's model, and nobody has recorded that they exist for this window.** LAD-04 used the served production boards. The ruling sanctions MOD-REB-v2, MOD-AST-v2 and MOD-3PM-v2, whose build reports grade 2024-25 and 2025-26 holdouts and say "nothing served". Whether per-player-game outputs exist for Oct 16, 2026 onward is not knowable from git. If not, they must be generated first, with strictly pre-game inputs.

**Decisions needed from Luc or Neon before the run:** the five questions in section 9. None blocks writing the pipeline.

## 2. The question, restated so it can be scored

H_anchor: for NBA rebounds, assists and made threes, a distribution built by the ruled hard anchor-shift (shape from the sanctioned v2 model, location forced to the de-vigged multi-book main-line probability) prices alternate-rung overs well enough, in the rungs a taker would actually hit, that (a) its tails are calibrated and (b) hitting posted rungs where it beats the price does not lose to the close.

What would falsify it: tails overpredict in the fired slice (as LAD-04 found), or the fired slice's CLV is not positive, or the anchored model adds nothing over an anchored generic shape (control C3).

Out of scope by the ruling: points (blocked, level-only), steals, blocks, combos, and NHL shots on goal (no sanctioned distribution). LAD-04's SOG cell (n=20, +65.0%, the only positive one) is not carried into this test because no sanctioned model exists for it; it stays a watch item under LAD-04.

## 3. Populations and snapshots

Three populations, scored differently because of what each has already been used for.

| Pop | What | Window | Status | Role |
|---|---|---|---|---|
| D (development) | Novig two-sided NBA rungs from OddsAccum raw snapshots, first-sighting decision snapshot per player-market ladder | Oct 16 to Nov 15, 2026 (LAD-04's window) | Seen by LAD-04 | Replicate LAD-04 (C1), debug the construction, run the decomposition. Scored against the bars but a pass here is not sufficient. |
| C (confirmation) | The same Novig rungs plus FanDuel and Hard Rock retail alternate ladders banked by odds-bank-nba-props (alternates live from Nov 16, 2026) | Nov 16, 2026 through an end date fixed before scoring (section 7) | Unseen | The only population that can confirm. Scored once. |
| M (milestone cross-check) | LAD-05's Action Network one-sided milestone prices with the production distribution replaced by the anchored one | Jan 2025 to Oct 2026 (273 dates) | Seen by LAD-05 | Descriptive and falsification only. One-sided prices, closing-snapshot prices, and 29.2% of rows have no distribution (LAD-05). |

Decision snapshot convention (carried from LAD-04, so the replication means something): the first snapshot sighting of each player-market ladder, median lead about 12.5 hours before tip. Closing rung price: the last pre-tip snapshot that carries that rung. All anchor inputs (the main-line books) come from the same snapshot as the decision price.

Row-level exclusions, in order, each with a count in the attrition table (section 8): player or game not identified; no sanctioned-family model output for that player-game; anchor invalid (section 4.2); rung outside the fired band; no outcome (boxscore not banked); outcome join failure. LAD-04 lost 8,849 of 29,391 rows before banding (2,390 no archive row, 2,762 dispersion not identifiable, 3,697 no outcome); expect comparable or larger attrition here, with the new anchor requirement on top. If the final fired slice per family is under 100, that family is INSUFFICIENT DATA (section 7).

## 4. The anchored construction, exactly as ruled

### 4.1 Shape source (one per family, from the ruling's Addendum (b))

- Rebounds: MOD-REB-v2. Negative Binomial on the total, Var = mu + alpha mu^2, alpha kappa-matched (0.0241 to 0.0278 in the build report), mean built from offensive and defensive channels, minutes integrated over the T2 mixture by Gauss-Hermite quadrature (54 nodes per row).
- Assists: MOD-AST-v2 (not MOD-52). Negative Binomial with alpha_eff = alpha + s^2 Var(rate)/rate^2 (holdout mean 0.149), minutes mixture integrated.
- Made threes: MOD-3PM-v2 (not MOD-43). Same machinery (holdout mean alpha_eff 0.236).

Inputs must be strictly pre-game: priors snapshots with last_update_date earlier than game_date, constants fit on earlier seasons only. Assert both in code, as the build reports did.

### 4.2 Anchor

1. **Main line.** The line value posted by the largest number of two-sided books in the snapshot. Ties: the line closest to even probability. If no line has the required books, the player-market is anchorless and unpriced (ruling Addendum (d)).
2. **Anchor validity (ALT taker, ruling):** at least 4 distinct two-sided books at the main line, excluding the rung's own carrier and excluding DFS and pick'em boards (the estate's standing exclusion list), OR at least 3 two-way books directly at the rung itself. Record which test passed (`anchor_basis`: main4 or rung3).
3. **Anchor probability** `P_mkt = P_mkt,devig(X > L_main)`: de-vig each book's over and under at L_main with Power/log de-vig, then take the median across books. The ruling names the method and leaves the aggregator open; the median is my choice and is flagged in section 9, question 4.

### 4.3 Shift

Take the family's count distribution `D_model(x)` from 4.1. Shift its log-rate: multiply every minutes-branch mean by `exp(delta)`, holding alpha, the minutes mixture and the branch weights fixed. Solve for the single `delta` such that

`P_anchored(X > L_main) = P_mkt`

by bracketed root-finding to a tolerance of 1e-9 on probability. Read every rung off `P_anchored(X > L)` for `L` the half-point rung, so `P(X > 11.5) = P(X >= 12)`. Assert after solving: the main line reproduces `P_mkt` to 1e-6, and `P_anchored(X > L)` is non-increasing in L over all banked rungs.

Divergence flag (journal only, never used to alter the price): `anchor_model_divergence = 1` if `|P_model(X > L_main) - P_mkt| > 0.10`. The anchor wins outright at the main line.

The Beta calibration layer in the build reports is a probability-space map fitted at main lines. It is not applied here: the anchor replaces it at the main line, and it is undefined off the main line. The ruling says "MOD-REB-v2 Beta-calibrated, hard-anchored", which could be read either way. Section 9, question 1.

### 4.4 Rung selection (replicating LAD-04 so the result is comparable)

A rung is "fired" only if all hold:

- Over side only. Rung at least 1 stat unit above the main line. Posted decision price in American +150 to +300.
- Anchored fair for the over in [0.15, 0.85] (ruling, ALT taker).
- Anchor valid (4.2).
- Edge `anchored_fair - raw_implied_probability_of_the_posted_over_price >= g`, with `g = 3pp` as the primary gate and `g = 5pp` secondary (LAD-04 reported both). The ruling does not give an edge gate for the taker; carried from LAD-04. Section 9, question 3.
- Not already excluded by the staleness rule: every anchor book's own quote time, when the payload carries one, is within 600 seconds before the decision time (the S2 bound). If a book carries no time, record `ts_known = 0` and report the share.

Flat 1-unit stakes. No distance cap is applied to the taker; distance (rung minus main line in stat units) is recorded and used to stratify, and the maker's caps (rebounds and assists plus or minus 3.0, threes plus or minus 2.0) are reported as a descriptive filter only.

### 4.5 Lone-rung witness (maker rule, reported for the taker as a diagnostic)

Where a single exchange rung is present beyond the anchor, record `|P_anchored - P_witness|`. The ruling uses this only as a veto for the maker. The taker design does not veto on it; it reports whether fired bets that would have been vetoed (gap over 0.04) do worse.

## 5. Controls

| # | Control | Purpose | Expected under the null of no edge |
|---|---|---|---|
| C1 | Replicate LAD-04's unanchored construction on Pop D with the rebuilt pipeline: production distribution, dispersion recovered per player-game from the row's own (mean, line, p_over_model) triple, same selection | Prove the rebuilt pipeline reproduces LAD-04 before trusting anything new | Within sampling noise of LAD-04: rebounds pooled -14.0%, threes -0.5%, points -10.9% at 3pp; tail prediction versus realized as in the LAD-04 table. If it does not reproduce, stop and find out why. |
| C2 | The same anchored construction for points, using the incumbent points distribution | Negative control. The ruling blocks points (level-only), so an "edge" here would indicate the construction or the data, not the model | Not positive |
| C3 | Anchored generic shape: same anchor and shift, but the shape is a family-level Negative Binomial with a single fixed alpha per family instead of the player model | Isolate what the player model adds beyond "anchor to the market and use a typical tail" | If the player model adds nothing, anchored-v2 and anchored-generic agree |
| C4 | Fade control: LAD-04's consensus-curve deviation fade, same rungs | Reproduce LAD-04's second control (pooled NBA -14.7% at 3pp) | Not positive |

LAD-04 used assists as its model-side negative control. Under the ruling assists is now a sanctioned family, so that control no longer works; C2 replaces it.

## 6. Bars

### 6.1 Copied from the ruling (ALT taker), unchanged

- B1 Probability band: anchored fair in [0.15, 0.85].
- B2 Anchor: at least 4 two-sided books on the main line, or at least 3 two-way books at the rung itself.
- B3 Tail calibration: ECE at or below 0.015 inside the fired slice, out of sample, before any live capital fires.

B1 and B2 are construction constraints, enforced per rung. B3 is a statistic and is where the design had to take care.

### 6.2 How B3 is computed, and the problem with it

ECE here: 10 equal-mass bins on the anchored fair, mean absolute difference between realized exceedance and mean predicted, weighted by bin size, computed over the fired slice (overs priced +150 to +300 that passed every filter), per family and pooled.

The problem. A perfectly calibrated model produces a positive ECE from sampling noise alone, and for a slice of a few hundred bets that noise is far above 0.015. Simulation (fired-slice fair probabilities uniform on 0.20 to 0.50, outcomes drawn from exactly those probabilities, 1,000 simulations per row, seed 7):

| Fired rungs n | Mean ECE, 10 bins | 95th percentile | Mean ECE, 5 bins |
|---:|---:|---:|---:|
| 100 | 0.118 | 0.163 | 0.085 |
| 300 | 0.069 | 0.096 | 0.048 |
| 1,000 | 0.038 | 0.054 | 0.027 |
| 3,000 | 0.022 | 0.030 | 0.016 |
| 6,000 | 0.015 | 0.021 | 0.011 |
| 10,000 | 0.012 | 0.017 | 0.008 |
| 30,000 | 0.007 | 0.010 | 0.005 |

The build reports' ECEs (0.0086 to 0.0146) were on 15,000 to 30,000 rows, where the noise floor is about 0.007 to 0.010, so they were meaningful. A fired slice of the size LAD-04 had (74 to 264 rungs) cannot show 0.015 even for a perfect model.

Design response, both reported side by side, neither replacing the other:

- B3-literal: the ECE as defined. Reported with the table above so the reader sees its noise floor at the slice's n. Passing requires ECE at or below 0.015; at n below about 3,000 a pass is not expected even from a perfect model.
- B3-adjusted: `ECE_obs - mean(ECE_null)` where `ECE_null` is simulated from the slice's own predicted probabilities (2,000 draws, outcomes Bernoulli at those probabilities), plus the observed ECE's percentile within the null distribution. Passing requires `ECE_obs - mean(ECE_null) <= 0.015` and the percentile of the observed value under the null at or below 95.

Which one governs is a ruling for Neon (section 9, question 2). Until then a family passes B3 only if both pass, which is the stricter reading.

### 6.3 Outcome bars (not in the ruling; proposed, flagged)

- O1 CLV (the go/no-go under the repo's evidence rules): mean implied-probability move of the bet's rung from decision to its closing rung price, in the bet's direction, with a game-cluster bootstrap 95% interval. Pass requires the lower bound above zero. LAD-04's CLV moves were within -1.3 to +0.6 points in every cell; the interval is what matters.
- O2 ROI: reported with the interval, never gating. At +200 prices a flat bet has a standard deviation of about 1.4 units, so ROI's 95% half-width is about 2.8 divided by the square root of n: plus or minus 28 points at n = 100, 17 at n = 264, 9 at n = 1,000. LAD-04's cells (n of 74 to 264) could not have separated a 10% ROI from zero. Report this beside every ROI.
- O3 Shape added by the model: paired log loss of anchored-v2 minus anchored-generic (C3) on all in-band rungs, not just fired ones, game-cluster bootstrap. Negative with an interval below zero means the player model earns its keep.

Variants: one primary gate (3pp) per family, three families, so three primary tests. Holm adjustment across the three for O1. The 5pp gate, the distance strata and the diagnostics are descriptive and carry no adjustment. Any threshold changed after the data is read must be disclosed with the number of variants tried and a multiple-testing penalty (repo evidence rules).

## 7. Grading rubric and verdicts

Fix before the run, and freeze the code and this document by commit hash:

1. Construction asserts pass on 100% of priced rungs (main-line reproduction within 1e-6, monotone ladder, pre-game inputs). Any failure is a stop.
2. C1 reproduces LAD-04 within noise. If not, the verdict is PIPELINE UNVERIFIED and nothing below is scored.
3. Pop D is scored on B1 to B3, O1 to O3 as development. Its result decides only whether to proceed to Pop C.
4. Pop C is scored once, after the end date, on the same rules. The end date is fixed in the run commit before any Pop C outcome is read. The minimum is 250 fired rungs per family (the repo's Novig forward gate uses n of at least 250); below 100 the family is INSUFFICIENT DATA, between 100 and 249 it is UNDERPOWERED and cannot be PASS.
5. Verdict per family:
   - PASS TO FORWARD PAPER SHADOW: Pop C has n of at least 250, B3 passes both readings, O1's lower bound (Holm-adjusted) is above zero, C2 and C4 show no positive result, and O3 favors the player model or is a tie. This unlocks a paper shadow proposal to Neon and Luc. It does not unlock capital.
   - WATCH: B3 passes but O1 is not above zero, or n is 100 to 249. Keep collecting.
   - NO: B3 fails, or O1's upper bound is below zero.
   - INSUFFICIENT DATA, PIPELINE UNVERIFIED, as above.
6. Everything is labelled UNVALIDATED until there is forward evidence.

Grading outputs per family: attrition table, fired-slice n, B3 literal and adjusted with the null table, O1 to O3 with intervals, distance strata (+1, +2, +3 or more), the section 8 decomposition, controls C1 to C4, and the witness diagnostic.

## 8. Required diagnostics

- **Attrition table**, row by row from section 3.
- **Location versus shape decomposition (the point of question 2 in section 1).** For the incumbent (C1) and the anchored model, report tail predicted versus realized by distance bucket, as LAD-04 did. Then report: the shift `delta` distribution (if `delta` is near zero for most player-games, the anchor changed little and the construction cannot cure a shape error); and the tail miss of anchored-v2 versus anchored-generic at +2 and +3 or more. If the miss still grows with distance after anchoring, the failure was shape.
- **Winner's-curse check.** LAD-04 found the gate selects the model's most overconfident calls (rebounds fair 0.50 or above bin: predicted 0.555, realized 0.297, n=37). Report realized versus predicted by fair bin inside the fired slice.
- **Overround paid** at the fired rungs. LAD-04 found it (10 to 16 points at the rungs, loaded on the over) was the same size as the gross edge. A fired slice can be calibrated and still unprofitable for that reason alone.
- **Carrier split**: Novig versus FanDuel versus Hard Rock, since LAD-05 showed books differ widely (Caesars -43% to -66%).

## 9. Questions for Neon and Luc

1. **Beta layer.** The ruling says "MOD-REB-v2 Beta-calibrated, hard-anchored". The Beta layer is a main-line probability map and is redundant after a hard anchor. This design drops it and shifts the raw NegBin shape. Confirm, or specify how a Beta-calibrated count distribution is to be built.
2. **B3 reading.** Literal ECE or noise-adjusted ECE (section 6.2). The literal bar is unreachable below about 3,000 fired rungs.
3. **Edge gate.** The ruling does not state one for the taker. This design carries LAD-04's 3pp (primary) and 5pp (secondary). Confirm or replace.
4. **De-vig and aggregator.** The ruling names Power/log de-vig as the standing standard. The live tape reader (consensus_tape.py on branch beezy-ops/ops-223-mak02-nearfair-participation-live) de-vigs proportionally and takes the median. This design uses Power per book, then the median across books. Confirm.
5. **Seen data.** The design treats Oct 16 to Nov 15 as development and post-Nov 15 as confirmation. Confirm that Luc accepts a confirmation window this small (about six weeks to Dec 27, with unknown accrual), or sets a longer one.

## 10. What I did not check

- No data, no model output and no tape was read. Every figure from LAD-04, LAD-05 and the build reports is as written in those reports; I did not re-derive any.
- Whether the v2 models have per-player-game outputs for the Oct 16, 2026 onward window, whether the post-Nov 15 odds-bank-nba-props alternate banking has actually continued, and how many fired rungs each population yields. All of that is on the VM or in GCS.
- Whether the registry has a row for this re-test. LAD-04 is DONE; this design has no ID. I have not assigned one.
- The statement that LAD-04's error is shape not location is a reading of its tail table, not a fitted result.
- The ECE simulation assumes fired-slice fair probabilities uniform on 0.20 to 0.50; the real distribution will differ somewhat. The pattern (noise floor above 0.015 until n is in the thousands) does not depend on that choice at these ranges, but I did not test others.

## Appendix: ECE null simulation (the script behind the table in 6.2)

```python
import numpy as np
rng = np.random.default_rng(7)

def ece_eq_mass(p, y, bins=10):
    order = np.argsort(p); p, y = p[order], y[order]
    chunks = np.array_split(np.arange(len(p)), bins); n = len(p)
    return sum(len(c)/n * abs(y[c].mean() - p[c].mean()) for c in chunks)

def null_ece(n, lo, hi, bins, sims=1000):
    out = []
    for _ in range(sims):
        p = rng.uniform(lo, hi, n)
        y = (rng.random(n) < p).astype(float)   # outcomes drawn at exactly p: perfect calibration
        out.append(ece_eq_mass(p, y, bins))
    out = np.array(out)
    return out.mean(), np.percentile(out, 95)
```
