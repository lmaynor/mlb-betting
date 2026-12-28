# Neon consult pack: MOD-17 mod-ddtd-v1 (NBA double-double and triple-double probabilities), ruling owed before the row can read OK

Date: Dec 27, 2026. Registry: MOD-17 mod-ddtd-v1 (MOD-DDTD-v1). The framework checker lists it OWED-BOTH in FRAMEWORK-BACKFILL-2026-12-18.md (and its Dec 26 addendum); the comb half now exists (branch beezy-ops/sonnet-comb-mod17, verdict PASS), so what is owed is the Neon ruling file. Related IDs as they appear in the registry: MOD-03 (MOD-03e combos rebuild whose draws MOD-17 regenerated), MOD-36 (mod-pra-refinement), MOD-48 (nba-double-double-thick), MOD-54 (nba-triple-double-thick), MOD-04 cluster (g), MOD-16 (cites "MOD-17 precedent"), MOD-18, OPS-39 (fleet-backtest-program), OPS-193. Rulings cited: RUL-20261201-C (bestbook proxy addendum; Market 14 and T-BARs), RUL-20261201-B (per-market refit program), RUL-20261124 (SOTA models, as quoted in beezy-ops/sota-build-plan-2026-11-24.md). This is a full pack, not a skip recommendation: the row carries bars, a copula-versus-independence test, a failed translation, and later on-git price-frame evidence that the row text does not mention.

Decision this unblocks: whether the Dec 2, 2026 verdict (PASS as a calibrated probability-only model, copula variant ships, TD-to-PRA translation locked at w = 0) is recorded as final, amended, or reopened. A saved Neon ruling file is the (b) artifact the framework gate needs for this row (gate: comb or skip note, Neon ruling file, build/grade report, registry row). Nothing is built, served, wired, or weighted on the strength of this pack, and nothing places money. The row says "Nothing served or wired".

READ FIRST, before submitting (contradictions and gaps, flagged at the top, not averaged away):

1. **The row says the price side is ungradeable; later on-git work graded it.** The row (and the BUILD-REPORT) say "Price blend witness UNGRADEABLE-ON-PRICE (priced store carries pts/reb/ast/threes/pra only, no DD/TD rows)". The fleet backtest program (OPS-39, beezy-ops/backtest-program/BACKTEST-REPORT.md, Dec 2-3, 2026) then graded MOD-17's double-double head on a different price frame (the BettingPros yes/no extraction) and labeled it BLEND-ONLY, with a head-on loss to the market consensus. The MOD-17 row was never updated with that grade. The BACKTEST-REPORT itself states the reconciliation. Section 3 carries both sets of numbers side by side. Which one is the grade of record is Question 1.
2. **The row states no single "bar".** It reports grades and PASS/FAIL words. The bars live in other documents and disagree in places (slope band [0.88, 1.15] in the build report versus [0.88, 1.12] in the ruling text; a standing MOD-04 (g) combos gate with a 28-day forward window; a Student-t-versus-Gaussian adoption criterion). Section 2 quotes each from its source. "Which bar governs" is Question 1.
3. **The copula test compared Student-t to independence; the standing criterion compares Student-t to Gaussian.** The MOD-04 (g) kill/upgrade criterion (quoted in section 2) is stated against a Gaussian copula. MOD-17's mandatory dependence test, as the build report defines it, is t-copula (nu = 5) versus conditional independence. MOD-48 (a later lane, on a different frame) ran a t-versus-Gaussian check and kept Gaussian. See Question 3.
4. **The T-BAR-2 threshold is cut off in the copy of RUL-20261201-C on git.** The file's table cell reads "(threshold expression as rendered on the page; the formula cell is cut off after the expectation term)". The 1.5pp cap used in the row/build report cannot be verified against the ruling text on git. Neon wrote the ruling and can say. See Question 4.
5. **No holdout or vault is named for this row**, and the strict holdout (games on or after 2024-10-01) was scored once by the build and then re-scored on its priced subset by the backtest program (no retune either time, per the sources). Whether that holdout is still clean for later DD/TD work is Question 5.
6. **Nothing here is on the desktop or the VM only.** The build report, code, metrics.json, fitted_params.json, kill_ledger_row.json, the backtest report and the comb are all on git. The graded row-level files (graded_rows.parquet, holdout_raw_*.parquet, cal_*.parquet) are named in the build report but are NOT on git. See "Landed grade".

## The row (quoted verbatim; two em dashes rendered as " - " to keep this file ASCII)

Registry row MOD-17, columns 2 to 4:

- Slug: "mod-ddtd-v1 (MOD-DDTD-v1)"
- Status text, verbatim: "BUILT + GRADED Dec 2, 2026 (wave 4): PASS as a calibrated probability-only model, translation link LOCKED at w=0. Strict out-of-time holdout >= 2024-10-01 (n = 33,921 player-games, exp. minutes >= 20; <s asserted after leak-safe exclusion of 524 snapshots): DD (t-copula nu=5, calibrated) ECE 0.0041, slope 0.966, bias +0.17pp, LL 0.2709 on a 12.14% base rate; TD ECE 0.0008, slope 0.906, bias -0.07pp, LL 0.0328. Mandatory dependence test: the Student-t copula beats independence decisively on DD (paired calibrated LL -0.00153 +/- 0.00024, bootstrap P = 1.000) and washes on TD  -  copula ships on the DD evidence, a fresh orthant-tail result distinct from MOD-03e's PRA-sum copula kill. Price blend witness UNGRADEABLE-ON-PRICE (priced store carries pts/reb/ast/threes/pra only, no DD/TD rows). T-BARs on the paired PRA surface (n = 13,933): T-BAR-1 PASS, T-BAR-2 FAIL (top TD quartile translation bias 7.69pp vs 1.5pp cap; Guard archetype 6.29pp), T-BAR-3 FAIL (translated witness adds noise, dLL +0.0022), T-BAR-4 PASS (0 Frechet violations)  -  per RUL-20261201-C the TD-to-PRA translation stays at w = 0. Declared deviations: graded on the P/R/A orthant (STL>=10 occurred 0 times, BLK>=10 3 times in 112,345 DUCK-02 player-games); Q4 9-stat hunting override not implemented (duck01 hunting_inputs lacks clock/substitution timing); MOD-03e banked CDF grids only, so joint draws were regenerated (N=4,000/player-game, shared minutes/pace, peak RSS ~290 MB). Nothing served or wired"
- Cited artifacts, verbatim: "mod-ddtd-v1/BUILD-REPORT.md; mod-ddtd-v1/outputs/kill_ledger_row.json"

## Bars (each quoted from its source; I am not choosing among them)

**Bar A: the probability bars the build graded against** (beezy-ops/mod-ddtd-v1/BUILD-REPORT.md, "Bar-by-bar check"): ECE < 0.025; calibration slope in [0.88, 1.15] ("also inside the spec's tighter [0.88, 1.12]"); |bias| < 1.25pp; and "blend witness c* >= 0.15, P >= 0.90, n >= 400 | priced witness required". Source of the spec text, RUL-20261201-C Market 14: "Standard ECE < 0.025 (on log-loss/Brier scale for rare events), b_cal in [0.88, 1.12], plus all four Translation Bars (T-Bars 1-4 in Section 4) on paired (TD, DD, PRA) historical slates before earning weight on either TD/DD or translated PRA." (Greek letter and symbols ASCII-fied.) RUL-20261201-B's generic text for comparison: ECE < 0.030; b_cal in [0.85, 1.15] and |a| < 0.05 (level bias < 1.25pp at p = 0.50); blend weight c* >= 0.15 with block-bootstrap P(c* > 0) >= 0.90 on n >= 400 out-of-time lines.

**Bar B: the four Translation Bars** (RUL-20261201-C section 4, "on an out-of-time paired holdout of n >= 400 observations where both event B and event K are graded"):
- T-BAR-1 dual-surface calibration: "ECE_B < 0.030 and ECE_K < 0.030, and b_{cal,B}, b_{cal,K} in [0.85, 1.15]." Consequence if failed: "Translation locked at w = 0; copula / tail dependence refit required."
- T-BAR-2 zero translation basis bias across archetypes: threshold cut off on git (READ FIRST item 4). The build report applies "1.5pp cap" to the maximum absolute conditional bias across proxy-probability quartiles, and also reports Guard/Wing/Big archetype bias.
- T-BAR-3 information gain: "dLL = LL(with-proxy) - LL(no-proxy) <= -0.0015 with block-bootstrap P(dLL < 0) >= 0.90." Consequence: "Proxy translation adds noise rather than signal; link is severed."
- T-BAR-4 Frechet / no-arbitrage: "0 violations > 10^-4 across 100% of holdout and live slates."

**Bar C: the standing MOD-04 cluster (g) combos gate** (sota-build-plan-2026-11-24.md, section (g), cited there as "MOD-03's standing bar"; DD/TD "gate on the same form once G0 banking yields n >= 500"): "28 days untouched, n >= 500 all-rows per combo family, slope in [0.75, 1.33] AND ECE < 0.03, beating market-priced constructs on paired LL and Brier." Same section, kill/upgrade criteria: "if Student-t beats Gaussian by >= +0.0020 LL on DD/TD and combo tails in walk-forward, adopt Student-t permanently". The plan also says "the window counted from banked rows, not from the research frame". Whether Bar C applies to MOD-17 at all (it was written for the MOD-04 (g) sidecar, not for a Dec 2 wave-4 lane) is part of Question 1; the row does not cite it.

**Bar D: the fleet-backtest price-frame reading rules** (BACKTEST-PROGRAM-2026-12-02.md): Tier-2 blend test "does adding the model at some weight in [0.15, 0.40] beat the panel alone, bootstrap ..." and slope in [0.85, 1.15], |bias| under 1.25pp. The row does not cite this either.

## Landed evidence (all on git; labels as the sources give them)

### 3a. The build's grade (Dec 2, 2026; out-of-time holdout, games >= 2024-10-01; n = 33,921 player-games, expected minutes >= 20; no prices involved; source: BUILD-REPORT.md and outputs/metrics.json)

Double-double (base rate 12.14%; implied about 4,117 DD events, my arithmetic from the base rate):

| Model | Log loss | Slope | ECE | Bias |
|---|---|---|---|---|
| independence, raw | 0.2736 | 1.162 | 0.0119 | -0.30pp |
| independence, calibrated | 0.2725 | 0.957 | 0.0040 | +0.16pp |
| t-copula nu=5, raw | 0.2732 | 1.222 | 0.0166 | +0.37pp |
| t-copula nu=5, calibrated (the shipped variant) | 0.2709 | 0.966 | 0.0041 | +0.17pp |

Triple-double (base rate 0.87%; implied about 294 TD events, my arithmetic):

| Model | Log loss | Slope | ECE | Bias |
|---|---|---|---|---|
| independence, raw | 0.0331 | 0.989 | 0.0020 | -0.18pp |
| independence, calibrated | 0.0329 | 0.895 | 0.0009 | -0.08pp |
| t-copula nu=5, raw | 0.0331 | 1.168 | 0.0015 | +0.14pp |
| t-copula nu=5, calibrated (the shipped variant) | 0.0328 | 0.906 | 0.0008 | -0.07pp |

Paired dependence test (game-cluster bootstrap, B = 1,000; copula minus independence, calibrated): DD -0.00153 +/- 0.00024, P(copula better) = 1.000; TD -0.00010 +/- 0.00034, P = 0.59. Raw paired: DD -0.00050 +/- 0.00022 (P = 0.993); TD +0.0000009 +/- 0.00044 (P = 0.444). (metrics.json; the build report rounds the raw TD to "exactly zero".) The build's reading: "The copula ships on the DD evidence; the TD read is 'no harm, no proven gain.'"

Bar-by-bar, shipped variant (build report): ECE 0.0041 (DD) and 0.0008 (TD) against < 0.025; slope 0.966 and 0.906 against [0.88, 1.15]; bias +0.17pp and -0.07pp against < 1.25pp; blend witness "ungradeable-on-price". Note for Neon's reading of the slope bar: TD slope 0.906 is inside both [0.88, 1.12] and [0.88, 1.15], but it is also the lowest slope among the shipped variants (calibrated independence TD is 0.895, raw copula TD is 1.168).

Calibration is load-bearing: the raw slopes are 1.16 to 1.22 on DD, and the build says "the Beta layer is load-bearing, as in every sibling lane" (2-parameter Beta, fit on 2023-24 simulated rows only, separately per target and variant).

### 3b. The translation bars (paired PRA surface, n = 13,933 holdout rows also graded by MOD-03e; metrics.json)

| T-BAR | Result | Numbers |
|---|---|---|
| T-BAR-1 | PASS | DD on the paired subset: ECE 0.0073, slope 0.973 (bias -0.46pp). MOD-03e PRA, shipped independence form: ECE 0.0157, slope 1.064 (bias -1.34pp). Both inside ECE < 0.030 and slope [0.85, 1.15]. |
| T-BAR-2 | FAIL | Quartile |bias| of the PRA >= 30 outcome minus the translated probability, quartiles 1 to 4: 2.29, 1.50, 1.82, 7.69pp against the 1.5pp cap (quartile 2 sits at 1.50 in the build report's rounding; the unrounded value in metrics.json is 0.014978, i.e. 1.498pp). Archetype |bias|: Guard 6.29pp, Wing 0.36pp, Big 1.98pp. |
| T-BAR-3 | FAIL | dLL (with-proxy minus without) = +0.0022 +/- 0.0004 against a required <= -0.0015 with P >= 0.90 (measured P(gain) = 0.0). The translated witness makes PRA log loss worse. |
| T-BAR-4 | PASS | 0 violations > 1e-4 in 33,921 rows. |

Consequence recorded by the build per RUL-20261201-C: translation locked at w = 0 "until an archetype-conditioned refit exists". Two declared limits on this surface from the build report: the archetypes are "a pre-game rate-profile proxy" (DUCK-02 has no position field), and the T-BAR-3 "with-proxy" form is a 50/50 blend of the model's own PRA >= 30 probability with the translated witness, "a deterministic re-expression of the same draws, so a null result was the prior".

### 3c. The later price-frame grade of the same model (OPS-39 fleet backtest, Dec 2-3, 2026; source: beezy-ops/backtest-program/BACKTEST-REPORT.md, section "nba_double_doubles (MOD-17)"; the row does not mention it)

Frame: the BettingPros yes/no double-double market, POWER-devigged multi-book consensus, game-clustered bootstrap B = 2,000. Join: 23,234 of 33,921 holdout rows (68.5 percent) matched on person_id and game_date; "the retained population is the priced subset (players the books offered a double-double market on, a star-heavy set with a much higher base rate)". Labeled in the source as a priced-frame population, not the full population.

| Item | Value (priced frame, n = 23,234) |
|---|---|
| Model log loss versus market consensus | 0.40618 versus 0.39346; paired gain -0.01271 +/- 0.00193 (95% CI -0.01645 to -0.00881): the model loses head-on |
| Calibration on this frame | ECE 0.0131, slope 0.903, bias -0.32pp (the report says these pass the Tier-2 bars) |
| Slope before calibration (kill-row field) | 1.142 |
| Blend test | best weight w = 0.30, gain +0.00264, 95% CI +0.00146 to +0.00384, lower bound above zero |
| Fire-rule ROI (edge >= 2.5pp, 9,624 fires, paper-style settlement at quoted prices) | best price -1.64% (95% CI -5.78% to +2.81%); median book -6.01% (95% CI -9.80% to -2.02%) |
| CLV | "forward-only for this family"; none on git |
| Verdict as labeled in the source | BLEND-ONLY (paper-style historical grade on banked prices; not live, not realized) |

Also in that section: the model's triple-double head has no market, so one accuracy line only on the full model population (n = 33,921): shipped p_td_cal log loss 0.0330, slope 0.903, bias -0.08pp, ECE 0.0008, "against the build's published 0.0328, 0.906, -0.07pp and 0.0008". (The report's 0.0330 and 0.903 differ from the build's 0.0328 and 0.906 in the third and second decimals; the report does not explain it beyond calling them reproductions. I did not reconcile this.) The program's kill row (nba_kill_rows.json) uses the market as baseline: baseline LL 0.393463, treatment LL 0.406176, paired SE 0.001926, slope before 1.142228, slope after 0.903281.

A statement of the source that bears on how to read the table above: the frame log losses (0.406 model, 0.393 market) "sit far above the build's full-population grades (copula calibrated LL 0.2709 ...)", and the report attributes this to the star-heavy priced subset, "not a model change".

A later registry note (OPS-193, Dec 11, 2026, beezy-docs/WORKSTREAMS.md) lists DD/TD as "TOO THIN with blockers named: double-double/triple-double (priced store carries no DD/TD rows; the on-disk BP DD series is unverified - line semantics undocumented, star-selected subset)". That is, one later lane treated the BettingPros DD series as unverified, while the Dec 3 backtest used it. I did not read the OPS-193 lane files. Both statements are quoted for Neon; I do not reconcile them.

### 3d. Related lanes on the same market (registry rows only; their lane files are not on git; each is a separate lane and none is a MOD-17 re-grade)

- MOD-48 nba-double-double-thick: its row says its frozen Student-t copula check "ran its full grid (nu*=15, paired LB95 +0.000052) but the tail leg failed (top-decile |bias| 2.945pp vs Gaussian 2.879pp), so v2 keeps the Gaussian copula". Its holdout (n = 11,486) was graded once: B1 PASS, B3 PASS, B2 FAIL on one sub-clause by 0.03pp (holdout bias -0.766pp versus the -0.74pp floor; ECE 0.0009, slope 0.976). A Neon review landed Dec 15 ("B2 formally recorded on the ledger as FAIL (RELATIVE-REPAIR NEAR-MISS)"). Its Step-0 BP panel audit failed on joined-count reproduction (-2.007% versus a 2% tolerance), so its historical grading stayed calibration-only. These are the row's own words; the MOD-48 frame (dev 15,537 / holdout 11,486 rows; which seasons is not stated in the row text I read) differs from MOD-17's.
- MOD-54 nba-triple-double-thick: dev calibration gate failed at Stage 1 (raw dev slope 0.446 on the selected independence arm, 0.441 coupled, against [0.85, 1.15]); the 11,486-row holdout (63 TD events) stayed sealed. This is on a different frame from MOD-17's TD slopes (0.895 to 1.168 on a holdout with about 294 implied events); the two are not comparable as stated and I did not try to compare them.
- MOD-36 (mod-pra-refinement): found that the MOD-03e "box-score pool" carried a leak "worth +0.00294 LL/row on common support" on its own dev window (Oct 21, 2025 to Jan 31, 2026), and that "the shipped head-on gain does NOT survive the fix". Its JOINT-SCOPING item records a DD prototype "below its bars on calibration (bias -1.48pp, slope 0.771)". MOD-17 regenerated draws from the priors_v2 / T2 / T1 stack (not MOD-03e's banked CDF grids), so it is not obviously affected, but the universe it graded on is built by an inner join to DUCK-02 player-games (build.py: priors inner T2, left T1, inner DUCK-02, then expected minutes >= 20). Whether that universe has the same exposure as MOD-36's pool finding is not shown on git (Question 6).

## The comb (beezy-ops/sonnet-comb-mod17, beezy-docs/research_notes/mod17-comb/REPORT.md, combed Dec 27, 2026; read-only through a GitHub helper; no code read, nothing run)

Verdict: "Pass. Nothing found beats or informs what we run on the core of this row, and there is no borrow that needs owner permission." The comb found no contradiction with the row. The public field for DD/TD is thin: two repos target TD directly as hobby classifiers scored on F1/ROC with undersampling; the rest model per-stat marginals; no repo seen models a copula over the P/R/A stats, tests dependence against independence, or reports ECE on a DD/TD target. One side observation (README-level only, unverified): the public prop-capture repo it saw also carries no DD/TD prices. Combed in depth: 10 repos (14 repo searches, 4 code searches); license and unproven-claim limits are in the report.

Borrow list (the comb calls these "cheap checks on our own banks, not constructions, and none is an edge claim"):

- B1. True-minutes leak sensitivity (idea from eduardo00-fv/nba-props-model). Re-score the existing DD and TD calibration on the strict holdout twice, once with realized minutes replacing expected minutes in the joint draw and once as shipped; report the ECE and log-loss gap. Settling test as the comb states it: "if the shipped path ECE stays within the row's 0.0041 and the gap is explained, close it as confirmed; if not, it is a finding about the minutes input, not a reason to touch the copula."
- B2. Point-in-time clock as an explicit audit (idea from RonTonPeso/nba_alpha_prop, MIT). Restate the leak-safe exclusion of 524 snapshots as a rule on each input's available_at against the forecast as_of, asserted as a test over the DD/TD input tables. Settling test: "the rule must reproduce the 524 excluded snapshots exactly; any difference is a leak or an over-exclusion worth reading."
- B3. Machine-readable NOT_READY gate (idea from johnshun001/nba-props). A single status field on the DD/TD output (READY, NOT_READY with missing evidence named) that downstream consumers must check. Settling test: "a unit test that a DD/TD probability cannot be consumed while the status is NOT_READY." The comb calls it process hygiene that could fold into any serving work.

The comb also says the registry note ("comb done, verdict PASS") is owed on the MOD-17 row; it deliberately did not edit WORKSTREAMS.md.

## Multiplicity and what was tried (from the row and the build report; counts, not a correction)

- Structures graded: 2 (independence, t-copula) times 2 (raw, calibrated) on 2 targets (DD, TD). nu = 5 was fixed by the ruling's design text; the build report does not describe a search over nu. The copula variant was chosen to ship on the DD evidence after the paired test; the build says "no post-grade tuning" and that "no graded number changed after grading".
- Calibration: one 2-parameter Beta layer per target per variant, fit on 2023-24 simulated rows only, applied to the holdout once.
- Bars: 3 probability bars, 4 T-BARs, 1 blend witness (ungradeable in the build).
- Price frame (OPS-39): the blend test is a search over weights in [0.15, 0.40] with the best weight reported (0.30); the number of grid points is not stated in the sources I read.
- Process notes from the build report: the copula sampler was replaced twice (each time with an equivalent form, for speed) and a runtime session loss forced a re-run of the copula pass; fitted parameters were "recovered verbatim from the fit-stage log and re-saved". Declared in the report; I did not re-verify any of it.

## Questions for Neon

1. **Which bar governs, and which grade is the grade of record?** Evidence: Section "Bars" (Bars A to D), and Section 3a versus 3c. On the full-population build grade the shipped copula clears Bar A on both targets (DD ECE 0.0041, slope 0.966, bias +0.17pp; TD ECE 0.0008, slope 0.906, bias -0.07pp), and the blend witness was "ungradeable-on-price". On the later priced frame (n = 23,234, a star-heavy 68.5 percent subset) the DD head loses to the market head-on (paired -0.01271 +/- 0.00193), passes the stated calibration bars (ECE 0.0131, slope 0.903, bias -0.32pp), and shows blend uplift at w = 0.30 (+0.00264, lower bound +0.00146) with fire-rule ROI not proven. Should the ruling be made on Bar A with the priced frame as a witness, on Bar A plus the priced-frame blend test (and does that test stand in for "c* >= 0.15, P >= 0.90, n >= 400", given the frame tests a weight grid [0.15, 0.40] and reports a gain interval rather than P(c* > 0)), or on Bar C (the MOD-04 (g) 28-day forward gate)? Is the slope band [0.88, 1.15] or [0.88, 1.12]? And is the BettingPros DD series acceptable as a price frame, given the OPS-193 note that it is "unverified - line semantics undocumented, star-selected subset" and MOD-48's failed panel audit?
2. **Is "probability-only, shadow, w = 0 to the market" the right standing for the row to carry?** Evidence: the row says "Nothing served or wired"; the build recommends "enter MOD-DDTD-v1 in shadow as the calibrated copula probability for DD and TD (probability-only; there is no priced witness to blend against in the current store)"; the backtest program found the model loses head-on to the consensus, with BLEND-ONLY the label. Does the ruling record the PASS word as the row states it ("PASS as a calibrated probability-only model"), a different label, or hold it until a forward-banked priced record exists? (Bar C says the gate window is counted from banked rows, not from a research frame.)
3. **Which dependence comparator counts for the copula decision?** Evidence: Bar C criterion (Student-t must beat Gaussian by >= +0.0020 LL on DD/TD to be adopted permanently); MOD-17's paired test is t-copula (nu = 5) versus independence, DD -0.00153 +/- 0.00024 (calibrated) and TD -0.00010 +/- 0.00034; MOD-48 (a different frame) tested t versus Gaussian and kept Gaussian (nu* = 15, paired LB95 +0.000052, tail leg failed). MOD-17 never ran a Gaussian-copula arm. Is the t-versus-independence result sufficient for "the copula ships" on DD, is a t-versus-Gaussian arm required before the row is final, or is the Gaussian comparison a different lane's question (MOD-04 (g) / MOD-48)? Also: the row's own words call this "a fresh orthant-tail result distinct from MOD-03e's PRA-sum copula kill"; is that distinction accepted?
4. **Is the translation lock confirmed, and what is T-BAR-2's cap?** Evidence: Section 3b. T-BAR-2 and T-BAR-3 fail (top-quartile bias 7.69pp; Guard 6.29pp; dLL +0.0022 +/- 0.0004, P(gain) = 0.0); T-BAR-1 and T-BAR-4 pass. The T-BAR-2 threshold cell is cut off in the ruling copy on git; the build applied 1.5pp. Does the ruling text say 1.5pp? Is the lock at w = 0 confirmed as final, and what exactly reopens it (the build says "until an archetype-conditioned refit exists"; the archetypes were a rate-profile proxy because DUCK-02 has no position field, and the quartile prong fails on its own at 7.69pp)? Is the 50/50-blend form of T-BAR-3 an acceptable reading of "conditioning on or blending with the translated proxy"?
5. **Holdout status.** Evidence: strict holdout (games on or after 2024-10-01), fits on games before 2024-10-01 only (fit max 2024-06-17, holdout min 2024-10-22); graded once by the build; re-scored on its priced subset (n = 23,234 of 33,921) by the OPS-39 backtest program, no retune either time per the sources. No sealed vault is named for this row. Does the ruling treat this holdout as spent for any future DD/TD variant on the MOD-17 stack (and does it matter that MOD-48's and MOD-54's own holdouts are, as far as the registry states, different row sets)? If a refit or an archetype-conditioned translation is ever built, what fresh window is required?
6. **Are the declared deviations acceptable as final, and does the universe construction carry the MOD-36 exposure?** Evidence: (i) graded on the P/R/A orthant because STL >= 10 occurred 0 times and BLK >= 10 3 times in 112,345 DUCK-02 player-games (5-stat and P/R/A definitions differ on exactly 1 DD row and 1 TD row in the holdout); (ii) the spec's Q4 "9-stat hunting" rotation override "NOT implemented" because DUCK-01 hunting_inputs lacks clock/substitution timing (the spec text, RUL-20261201-C Market 14, lists it as a feature of the design); (iii) component marginals are "lane-faithful simplifications, not the full MOD-03e / MOD-REB-v2 / MOD-AST-v2 serving stacks"; (iv) the universe is priors_v2 inner-joined to T2 and to DUCK-02 player-games with expected minutes >= 20, 524 snapshots (0.78%) dropped as not strictly before game_date, then the rule asserted on retained rows. MOD-36 measured a leak in the MOD-03e box-score player pool worth +0.00294 LL/row on its own window. Does the PASS stand without the hunting override, and is the universe construction in (iv) accepted as leak-safe or does a pool check (the comb's B2 and B1 borrows are candidate settling tests) have to land before the row is final?
7. **The three comb borrows.** Evidence: the comb section above. B1 and B2 are checks on existing banks with stated settling tests; B3 is a status field with a unit test. Are they in scope as pre-closure checks, as follow-ups after the ruling, or out of scope for a row whose outputs are shadow-only?
8. **Relationship to MOD-48 and MOD-54.** Evidence: Section 3d. The registry does not say whether MOD-48/MOD-54 (the later "thick" DD/TD lanes, whose rows describe a different joint-sim frame, fit and Gaussian copula) replace MOD-17 as the DD/TD candidate or sit beside it. Should the MOD-17 ruling record MOD-17 as a closed Dec 2 lane whose DD/TD probabilities are not the serving candidate, as the standing DD/TD candidate, or leave that to a separate decision? (The framework gate needs only the ruling file for this row; this question is about what the ruling says.)

What the ruling unblocks, stated once: it supplies the missing Neon artifact for the MOD-17 row, fixes which bar the row is read against, and records what, if anything, would have to be true before the DD/TD probabilities (or the translation) earn any weight. It does not unblock any serving or weighting by itself.

## Landed grade table

Filled from git. Full-population build grade (holdout >= 2024-10-01, n = 33,921, shipped variant; paper/dev-style out-of-time, no prices):

| Target | n | Base rate | Log loss | Slope | ECE | Bias | Paired LL vs independence (calibrated) |
|---|---|---|---|---|---|---|---|
| DD (t-copula nu=5, calibrated) | 33,921 | 12.14% | 0.2709 | 0.966 | 0.0041 | +0.17pp | -0.00153 +/- 0.00024 (P = 1.000) |
| TD (t-copula nu=5, calibrated) | 33,921 | 0.87% | 0.0328 | 0.906 | 0.0008 | -0.07pp | -0.00010 +/- 0.00034 (P = 0.59) |

Priced-frame grade (OPS-39, paper-style historical, DD head only, n = 23,234):

| Slice | n | Model LL | Market LL | Paired gain | ECE | Slope | Bias | Best blend w | Blend gain (95% CI) | ROI best (95% CI) | ROI median (95% CI) | Fires |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| DD priced frame | 23,234 | 0.40618 | 0.39346 | -0.01271 +/- 0.00193 | 0.0131 | 0.903 | -0.32pp | 0.30 | +0.00264 (+0.00146 to +0.00384) | -1.64% (-5.78% to +2.81%) | -6.01% (-9.80% to -2.02%) | 9,624 |

Translation surface (paired PRA, n = 13,933): see Section 3b; all four T-BAR rows are filled from metrics.json.

Left blank because the numbers are not on git (the graded row-level parquet files named in the build report): per-month or per-season breakdown of DD/TD calibration, reliability bins, top-decile tail bias on DD/TD (the MOD-04 (g) tail-dependence trigger, "tail bias beyond -3pp on >= 90th-percentile combo rungs"), and any forward (live or realized) DD/TD record, which does not exist: no forward-banked DD/TD priced record is on git.

| Slice | Per-season ECE | Top-decile tail bias | Forward n | Forward CLV |
|---|---|---|---|---|
| DD | | | | |
| TD | | | | |

## What is NOT being asked

- No serving, wiring, weight, flag, deploy or scheduler change, and no order or money.
- No re-run or re-grade by Neon of the build, the T-BARs or the price frame; the numbers above are the record.
- No reopening of MOD-03e's PRA-sum copula kill or MOD-18's kill (the row itself separates them).
- No question about the MOD-48 or MOD-54 verdicts themselves; they appear only to place MOD-17 beside them (Question 8).
- No contact with the owners of any repository the comb saw; the comb found none needed.
- No ruling on whether DD/TD markets should be priced or quoted at all.

## What I did not check

- The graded row-level files (graded_rows.parquet, holdout_raw_*.parquet, cal_*.parquet) and any desktop or VM artifact; none is on git, so the table above is as the report and metrics.json state it. I did not re-run any code.
- The OPS-39 lane files beyond BACKTEST-REPORT.md, nba_kill_rows.json and the extraction coverage JSON (join accounting 43,990 on one frame, 23,234 on the joined priced frame; the sources do not tie these two counts to each other and I did not reconcile them).
- The OPS-193, MOD-48, MOD-54 and MOD-36 lane files; the quotes in Section 3d are from registry rows only. The MOD48-REVIEW and MOD54-REVIEW Neon ruling files are not on git (the argon-rulings directory on this branch does not contain them), so I cannot say what they concluded about the copula or the DD frame beyond what the rows say.
- The RUL-20261124 ruling file itself; Bar C is quoted from the build plan and operationalization log, which cite it.
- The original spec for the T-BAR-2 threshold (cut off in the git copy).
- Whether the MOD-03e box-score pool defect that MOD-36 measured reaches MOD-17's inputs (Question 6); DUCK-02's treatment of did-not-play rows; how the nu = 5 value was set beyond the ruling's design text.
- The comb's own limits: README-level reading, no code read, search depth capped (see its section 7); whether any book lists DD/TD markets now.
- Whether the Cloud Run or desk state has changed since Dec 2; the row says nothing served or wired and I read nothing that contradicts it.
- I changed nothing in WORKSTREAMS.md; this file is the only change.
