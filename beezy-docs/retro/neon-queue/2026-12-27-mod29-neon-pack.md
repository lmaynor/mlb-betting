# Neon consult pack: MOD-29 mod-blk-v2 (NBA player blocks), design review owed before the row can read OK

Date: Dec 27, 2026. Registry: MOD-29 mod-blk-v2 (MOD-BLK-v2). Related IDs as they appear in the registry: MOD-15 (mod-blk-v1, the parent), MOD-50 (nba-blocks-thick, which names itself as replacing the MOD-29 blend component), OPS-46 (stl-blk-desk-wiring), RUL-20261203-A (as the row cites it), RUL-20261201-B (per-market refit program, Market 7 NBA Blocks), RUL-20261201-models-wiring-calibration (the 3-tier ladder). The framework checker lists MOD-29 as OWED-BOTH (beezy-docs/FRAMEWORK-BACKFILL-2026-12-18.md): neither a comb artifact nor a Neon ruling file was cited on the row. A comb now exists (branch beezy-ops/sonnet-comb-mod29, read below); the Neon ruling is what this pack requests.

Decision this unblocks: the Neon design review of the MOD-29 blocks family (stage-2 priced recalibration plus the rim-exposure block) which, with the comb and the build reports, is what the framework gate needs before the row can read OK; and, inside it, which bar set governs the family's 0.14 blend-only shadow-witness status. Nothing is built, served, weighted, or ordered on the strength of this pack. Nothing places money. The pack asks questions and supplies evidence; it states no ruling.

Not a skip case: this is a model row with real design and bar choices to make, so it gets the full pack, not a skip recommendation.

## READ FIRST, before submitting (what is and is not on git; contradictions)

1. **The rim-exposure build (the half of the row that sets the current 0.14 status) is on git only as text in the registry row.** On git: mod-blk-v2/BUILD-REPORT.md, outputs/metrics.json, outputs/fitted_params.json, outputs/kill_ledger_row.json, code/build.py (all under beezy-ops/mod-blk-v2/), and the v1 equivalents under beezy-ops/mod-blk-v1/. NOT on git: mod-blk-v2/RIM-EXPOSURE-REPORT.md and mod-blk-v2/outputs/rim_kill_ledger_row.json (both cited by the row), and mod-blk-v2/outputs/rim_graded_priced_rows.parquet (named by the MOD-50 row, 14,638 rows with p_rim). Every rim-variant number in this pack is the registry row's statement of it, not a number I could check against a report.
2. **The row's "RUL-20261203-A" is not a file on git, and the text that is on git does not say what the row says it says.** The only Dec 3 ruling on git is beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md (ruling ID line: "RUL-20261203", no "-A"; NBA Blocks is its section 1.2, not "Part I section 2"). The row says "RUL-20261203-A = KILL for 2026-27 (its kill clause names uplift LB <= 0, and the partial band requires LB > 0)". The section 1.2 text on git reads: KILL is "Adding T4 rim exposure + opp_blocked_rate + T3 frontcourt absence leaves w < 0.13 (or degrades probability calibration)"; KEEP PARTIAL is "w in [0.13, 0.15) with 95% LB of blend uplift > 0 and positive executable ROI"; PROMOTE needs w >= 0.15 with paired blend LL uplift >= +0.0015 (95% LB > 0). On that text the rim result (w = 0.14, uplift LB below zero) is not PROMOTE, does not meet the stated KEEP PARTIAL band (LB not above zero), and does not meet the stated KILL clause (w is not below 0.13). The row's "kill clause names uplift LB <= 0" phrase does not appear in the git text. Either a separate "-A" file exists off git with different wording, or the row's reading is an interpretation. Unproven which. This is Question 2.
3. **The rim build used two of the three covariates the Dec 3 ruling text names.** The git ruling (section 1.2) names opp_rim_fga_per_100, opp_blocked_rate_of_2pa and teammate_rim_protector_absent_min. The row reports an "opponent rim share of 2PA" and an "opponent shots-blocked rate" and nothing on the teammate-rim-protector-absent covariate. The row does not say whether the third was deferred or dropped. Unproven.
4. **A weight of 0.14 sits below two floors written elsewhere in the record.** RUL-20261203-iteration-designs.md section 3 says "Hold the w >= 0.15 Blend Floor Hard" and "Do NOT lower the 0.15 blend floor"; the Tier 2 ladder in RUL-20261201-models-wiring-calibration.md requires a blend weight in [0.15, 0.40]. The row records Luc's Dec 3, 2026, 13:59 CT override restoring the family "at the measured 0.14 weight, blend-only, behind the Dec 15 liquidity gate, no standalone execution". The pack reports this as the row states it. It does not judge it.
5. **The row calls the restored status "Tier-2 blend component"; the row's own numbers have not been shown to meet the Tier 2 ladder.** The ladder (copied below) needs n >= 2,000 graded lines, slope in [0.80, 1.15], level bias <= 1.5pp, a weight in [0.15, 0.40] with bootstrap LB > 0, and 7 verified shadow slates with mean CLV >= +1.5c. The row reports nothing on the shadow slates or CLV, and nothing on git does.
6. **The family has been superseded in intent by MOD-50 but not retired.** The MOD-50 row (Dec 11) says its model "Replaces the thin rim-exposure blend component (MOD-29 v2 ...)" and that "the standing Dec 15 liquidity gate for blocks as a blend component is separate and unchanged". Its heavy phase was held on a memory gate as of Dec 11 and its own Neon review pass is listed as pending. Whether a Neon ruling on MOD-29 is still needed, or is absorbed into MOD-50's pending pass, is Question 1.
7. **The Dec 15 liquidity read is not recorded on git for blocks.** I found no document on git reporting its outcome for blocks. Unproven.
8. **The comb read only the registry row.** The comb REPORT states it did not read BUILD-REPORT.md, RIM-EXPOSURE-REPORT.md or the kill ledgers, so its borrows are specified against the row text. It found no contradiction with the row; given items 2 and 3 above, that is a limit of what it read, not a clearance.

## The row's bar(s) and status, quoted verbatim from the registry row

Source: beezy-docs/WORKSTREAMS.md line 573 on branch beezy-ops/sonnet-registry-refresh (the freshest registry). The row has no separate "bar" cell; the bars are stated inside the status text. Each is quoted exactly below, with the sentence that carries it.

**Status, as written:** "BUILT + GRADED Dec 3, 2026 (owner iterate order Dec 3, 00:09 CT; refit of MOD-15 aimed at its one failed bar): PARTIAL, unchanged."

**Bar A, the blend-weight floor (the one v1 failed and v2 was aimed at):** "the blend weight did NOT lift: c* = 0.10 after vs 0.11 before (P = 0.976), sensitivities 0.10 (all-priced fit), 0.12 (pooled Beta), 0.10 (fit on raw), all under the 0.15 floor, so the blend bar FAILS again."

**Bar B, the four population bars:** "the four population bars re-checked from v1's graded rows reproduce v1's metrics exactly (ECE 0.0025, slope 0.997, bias -0.04pp, dispersion IQR 0.233 vs 0.16 floor, all PASS)." (Thresholds are in the build report: ECE < 0.028; slope [0.85, 1.15]; |bias| < 1.25pp; IQR at line 0.5 >= 0.16.)

**Bar C, the priced-slice bias bar (referenced in the rim build):** "all probability bars pass on both frames (population pooled ECE 0.0041, slope 0.991, bias +0.33pp; priced K>=3 LL 0.6551 vs v2 0.6566, slope 0.943, ECE 0.0149, bias -0.98pp, the first family version inside the priced bias bar)". The row does not state the priced bias bar's threshold in numbers.

**Bar D, the paired-uplift bar (the one the row says RUL-20261203-A made primary):** "the paired uplift at the weight is +0.00027 with 95% CI [-0.00010, +0.00066] (lower bound below zero)". The row says "the Dec 3 frame makes uplift the primary grade". The threshold is not given in the row. (On git, section 1.2 of the ruling gives PROMOTE as an uplift of at least +0.0015 with 95% LB > 0.)

**Bar E, the executable ROI bar:** "executable ROI at consensus fair odds is +1.90% (CI [-0.19%, +3.96%]) against the +2.0%-or-positive-LB bar." The source of this bar is not on git.

**Bar F, the MOD-29 report's own kill line vs the ruling's:** "VERDICTS DIFFER BY BAR SET: RUL-20261203-A = KILL for 2026-27 (its kill clause names uplift LB <= 0, and the partial band requires LB > 0); the MOD-29 report's own kill line (w < 0.13) = NOT KILLED (w = 0.14). RUL-20261203-A GOVERNS (later, build-specific, and the Dec 3 frame makes uplift the primary grade); family killed for 2026-27, rim variant is the best-measured version if reopened, remains a shadow witness at 0.14 in the meantime, Dec 15 liquidity gate unchanged."

**Owner override, as written:** "OWNER OVERRIDE (Dec 3, 2026, 13:59 CT): Luc overruled the RUL-20261203-A kill and restored the family as a Tier-2 blend component at the measured 0.14 weight, blend-only, behind the Dec 15 liquidity gate, no standalone execution. His stated basis: the operation has programmatic volume, so small positive edges add up across automated bets in a way that would not justify manual placement. The kill and its numbers stand in the record as the ruling's verdict, superseded for operation by the owner's override."

Because the row carries several bars that lead to different verdicts (the row says so itself), "which bar governs" is Question 2.

## Landed evidence (from git, with labels)

All grades below are **paper / backtest**: a holdout of games on or after 2024-10-01, graded against the BettingPros consensus panel ("consensus"), no live fills, no realized P&L. "K>=3 priced" means holdout rungs priced by at least three books. No number here is live or realized.

### Stage-2 priced recalibration (v2), from beezy-ops/mod-blk-v2/BUILD-REPORT.md and outputs/metrics.json (on git)

- One pre-specified change to v1 (MOD-15): a second calibration stage, a logit-linear Beta recalibration of v1's shipped p_cal, per event-equivalent line bucket, fit only on fit-window (before 2024-10-01) K>=3 priced rows. Fit sizes 19,694 (bucket 0.5), 2,131 (1.5), 436 (2.5); Betas (a, b): 0.5 (-0.0507, 0.8755); 1.5 (+0.0170, 0.4684); 2.5 (+0.0370, 0.5078). Count model (s = 0.765, alpha = 0.075), minutes mixture, population calibration untouched.
- Controls asserted in code before fitting: v1's blend witness recomputed from v1's saved probabilities gives c* = 0.11, model LL 0.66128, consensus LL 0.64494, LL at c* 0.64471 (matches v1); P(c* > 0) 0.987 vs v1's 0.988 (Monte Carlo noise, B = 1,000). Population bars rechecked from v1's graded rows: LL 0.3470, slope 0.997, ECE 0.0025, bias -0.04pp, IQR 0.233.
- Holdout K>=3 priced set, n = 14,638 (holdout, paper):

| Version | LL | Slope | ECE | Bias |
|---|---|---|---|---|
| v1 p_cal | 0.6613 | 0.748 | 0.0406 | -3.06pp |
| v2 | 0.6566 | 0.937 | 0.0196 | -1.44pp |
| consensus | 0.6449 | 0.926 | 0.0116 | +0.76pp |

- Holdout all lines, n = 35,237: v2 LL 0.6059, slope 1.025, ECE 0.0095, bias +0.54pp (v1 p_cal LL 0.6078, slope 0.873, ECE 0.0145, bias -0.98pp; consensus LL 0.5948, slope 0.915, ECE 0.0129, bias +0.74pp). v2 per bucket on K>=3: 0.5 (n = 11,622) slope 0.970, bias -2.31pp; 1.5 (n = 2,725) slope 0.818, bias +2.07pp; 2.5 (n = 291) slope 0.058, ECE 0.0942, which the report calls too thin to read.
- Blend witness (probability space, holdout, paper): c* = 0.10, P(c* > 0) = 0.976, n = 14,638; LL at c* 0.64478 vs consensus 0.64494 (v1: c* 0.11, LL 0.64471). Sensitivities computed, not shipped: S1 all-priced-rows fit c* 0.10 (P 0.983); S2 one pooled Beta c* 0.12 (P 0.998, best blend LL of any variant 0.64466); S3 fit on raw c* 0.10 (P 0.980). No variant reaches 0.15.
- Kill ledger (v2): baseline (flat prior) LL 0.75781, treatment 0.65662, paired diff -0.1012 +/- 0.0047 (95% CI [-0.1107, -0.0924]), slope 0.035 to 0.937, verdict PARTIAL. The paired SE was by event-cluster bootstrap.
- The report's finding: the floor is information-bound, not calibration-bound; a monotone recalibration adds no information consensus lacks. Residual -1.44pp priced bias is partial intercept transfer: fit-window pooled bias -1.17pp, holdout -3.06pp for v1. Per-bucket witness weights and logit-space pooling were deliberately not tried because they would change the witness definition and were not pre-specified.
- Known defect carried from v1: 16.8% of frame rungs (13,105 of 78,110) carry no player bridge or realized outcome (shared with the steals frame).

### Rim-exposure build, as the registry row states it (report and ledger not on git)

- Change (per the row): opponent rim share of 2PA (from banked shotdetail) and opponent shots-blocked rate (from duck02), both strictly prior-games and shrunk; betas fit on fit-window counts conditional on shipped s and alpha; PMF, minutes quadrature and calibration architecture unchanged; "frozen-calibration sensitivity identical".
- "The blocked rate carried the block (b = +0.96, fit LL gain +101.8 of +103.1 joint; rim share b = -0.16, +2.3 alone)."
- Blend weight "ROSE 0.10 to 0.14 in both blend spaces (probability c* = 0.14, P = 0.995; log-odds w* = 0.14)". Population pooled ECE 0.0041, slope 0.991, bias +0.33pp. Priced K>=3 LL 0.6551 (v2: 0.6566), slope 0.943, ECE 0.0149, bias -0.98pp. All of this is holdout, paper, per the row.
- Paired uplift at the weight +0.00027, 95% CI [-0.00010, +0.00066]. Executable ROI at consensus fair odds +1.90%, CI [-0.19%, +3.96%] (paper; at consensus fair odds, not at takeable timestamped lines).
- Kill ledger (rim): baseline 0.75781, treatment 0.65509, paired -0.1027 +/- 0.0046, slope 0.035 to 0.943.

### Shadow wiring (live-shadow, not graded), from the OPS-46 row (artifacts not on git)

- Blocks (MOD-29 rim variant, blend 0.14) was wired into the props taker desk in SHADOW mode Dec 3, 2026; no order path exists for the family. As of 21:05Z Dec 3 the row reports 35 blocks shadow decision rows including 2 shadow FIREs, and 10 blocks probability rows emitted for one slate. There are no outcomes, CLV, or slates graded for these on git. They are not evidence of edge.

## Comb verdict and borrow list (branch beezy-ops/sonnet-comb-mod29, beezy-docs/research_notes/mod29-comb/REPORT.md)

Verdict as the REPORT states it: "Pass on adoption. No public repo found beats or even matches what we run on blocks. Two small process borrows, one corroboration." Only one public repo found prices NBA blocks at all (emets393/new-wagerproof, no license); its own table shows no blocks edge over a blind-under baseline (NB variant delta +0.05 ROI points at top-10% best line, n about 3,466). Every repo metric is the author's claim, not verified. The nearest architecture match (GradyO21/Prop-EV-Calculator, points only, no license) reports a tiny log-loss gain, self-selected, and says it is not proof of an edge. No model, features or code is borrowed; nothing found improves the count model, the minutes mixture or the rim-exposure block. No owner contact is needed.

Borrows, each with its settling test (reimplementations from our own banks; all unrun):

1. **Blind-under control on identical rows (process).** Grade the executable-ROI bar alongside a blind-under (and blind-over) strategy on the same priced rows, at consensus and at best-line venues kept separate. Settling test: on the same holdout K>=3 priced rows, compute blind-under ROI at consensus fair odds; if the model's ROI minus blind-under ROI has a paired CI containing zero, the +1.90% is not model skill.
2. **Harder baseline in the kill ledger (design).** Add a recent-block-rate times recent-minutes naive count baseline next to the flat-prior baseline (LL 0.75781). Settling test: paired holdout log loss of v2-rim against the naive recent-rate x expected-minutes NB baseline on the all-lines frame and the K>=3 priced slice; if the gap shrinks to the size of the uplift, the ledger should report both.
3. **Empirical-bucket shape check near the line (design check, low priority).** Read P(X > line) off realized counts in buckets of predicted mean as a non-parametric reference. Settling test: holdout reliability at lines 0.5 and 1.5 for NB vs bucketed empirical PMF; if the bucketed version beats NB at the zero-mass end, re-check the zero-inflation result (profiled, pi = 0.00) against minutes-conditioned zero mass.

The comb's not-checked list is carried forward: no code beyond two files in one repo; nothing run; blocks-specific search phrasing was thin; private repos, other hosts and papers not searched.

## Reference: the bar sets that exist for this family (copied from their sources; I am not choosing among them)

| Source | Where | ECE | Slope | Bias | Blend weight | Other |
|---|---|---|---|---|---|---|
| MOD-BLK-v1/v2 build bars (and RUL-20261201-B Market 7) | beezy-ops/mod-blk-v2/BUILD-REPORT.md; RUL-20261201-B | < 0.028 | [0.85, 1.15] | under 1.25pp absolute | c* >= 0.15, P(c* > 0) >= 0.90, n >= 500 | dispersion IQR(p at L = 0.5) >= 0.16; Market 7 adds a liquidity gate (Dec 15 Prop Liquidity Recorder read on Kalshi depth) |
| RUL-20261203 section 1.2 (as on git) | beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md | < 0.022 | [0.88, 1.12] | <= 1.25pp | PROMOTE w >= 0.15; KEEP PARTIAL w in [0.13, 0.15); KILL w < 0.13 | PROMOTE uplift >= +0.0015 (95% LB > 0) and positive net executable ROI/log-growth at takeable lines; KEEP PARTIAL needs LB of uplift > 0 and positive executable ROI; "do not waive the 0.15 floor ad-hoc" |
| RUL-20261203 section 3 (fleet doctrine) | same file | < 0.022 | [0.85, 1.15] line-free count OLS slope in hygiene check; [0.88, 1.12] cited in 1.2 | <= 1.25pp | hold w >= 0.15 hard; w in [0.15, 0.40] | executable wall probe: >= 30 banked executable snapshots, spread <= 4c, depth >= $10 |
| Tier 2 ladder | RUL-20261201-models-wiring-calibration.md | not stated | [0.80, 1.15] | <= 1.5pp | w in [0.15, 0.40] with bootstrap 95% LB > 0 | n >= 2,000 graded lines; 7 verified shadow slates with mean CLV >= +1.5c |
| Registry row | WORKSTREAMS.md MOD-29 | none stated | none stated | "priced bias bar" (no number) | "the 0.15 floor"; row's kill line w < 0.13 | executable ROI "+2.0%-or-positive-LB"; uplift LB > 0 |

Measured values to read against them (rim variant, as the row reports; v2 from git): blend weight 0.14 (probability and log-odds); population ECE 0.0041, slope 0.991, bias +0.33pp; priced K>=3 ECE 0.0149, slope 0.943, bias -0.98pp; uplift +0.00027 (95% CI [-0.00010, +0.00066]); executable ROI at consensus fair odds +1.90% (CI [-0.19%, +3.96%]); n = 14,638 priced holdout lines (rim_graded_priced_rows, per MOD-50).

## Questions for Neon

Each question carries the evidence it needs; nothing here requires reading git.

**Question 1. What does the Neon pass on MOD-29 attach to, and does the MOD-50 pass absorb it?** The framework gate wants the MOD-29 Neon ruling file, comb, build/grade reports and registry row. The MOD-50 row (Dec 11) says its model replaces the MOD-29 rim-exposure component as the shadow blend component, keeps "the standing Dec 15 liquidity gate for blocks as a blend component" separate and unchanged, and lists its own Neon review pass as pending. Evidence: the MOD-29 final status above (family killed under the ruling for 2026-27, restored by the owner's override at 0.14, shadow-only); MOD-50 heavy phase held on a memory gate as of Dec 11. Question: should this review cover MOD-29 as built (v2 stage-2 plus rim block), or only record that the family stands until MOD-50 reports, so that the gate for MOD-29 closes on the existing evidence?

**Question 2. Which bar set governs MOD-29's verdict, and what does the Dec 3 ruling text say for this result?** Evidence: Bars A to F above and the bar-set table. The row says the Dec 3 ruling governs and kills the family because "its kill clause names uplift LB <= 0". The git text of RUL-20261203-iteration-designs.md section 1.2 puts KILL at w < 0.13, KEEP PARTIAL at w in [0.13, 0.15) with uplift LB > 0 and positive executable ROI, and PROMOTE at w >= 0.15 with uplift >= +0.0015. The measured result is w = 0.14, uplift +0.00027 with CI [-0.00010, +0.00066], executable ROI +1.90% (CI [-0.19%, +3.96%]) at consensus fair odds. State: (a) is the row's "RUL-20261203-A" the same text as the file on git, or a separate ruling whose wording is not in the pack; (b) under the governing text, how is a result in the [0.13, 0.15) band with an uplift lower bound below zero classified; (c) which ECE and slope thresholds apply (0.028 and [0.85, 1.15] in the build bars; 0.022 and [0.88, 1.12] in the ruling), given that the rim variant's reported values are below the lower threshold in both sets and its priced slope 0.943 is inside both bands.

**Question 3. Does the 2-covariate rim build stand as "the" rim-exposure design?** Evidence: the ruling (section 1.2, on git) names three covariates (opp_rim_fga_per_100, opp_blocked_rate_of_2pa, teammate_rim_protector_absent_min); the row reports two (opponent rim share of 2PA; opponent shots-blocked rate) and attributes the whole gain to the blocked rate (b = +0.96, +101.8 of +103.1 LL; rim share +2.3 alone, b = -0.16). The row does not mention the teammate-absence covariate. Question: is the third covariate owed before the design is reviewed as final, or does the review take the two-covariate build as what it is?

**Question 4. Does a sub-floor 0.14 weight sit within the ladder as a shadow-only witness, and what evidence would the review want before it stays that way?** Evidence: ruling section 3, "Do NOT lower the 0.15 blend floor"; Tier 2 ladder weight window [0.15, 0.40] and the 7-slate CLV >= +1.5c forward gate; the owner override at 0.14, blend-only, behind the Dec 15 liquidity gate, no standalone execution; the shadow desk rows (35 decision rows, 2 shadow FIREs as of Dec 3 21:05Z, ungraded). The pack has no forward grade for the family. Question: what is the forward shadow evidence (slate count, CLV, executable-snapshot count) that the review requires before the 0.14 status is retained, and does it apply to the family as built or to its successor (see Question 1)? The Dec 15 liquidity read outcome for blocks is not in the pack.

**Question 5. Multiplicity and holdout status.** Evidence from the row and report: the same holdout (games on or after 2024-10-01) has now been graded for v1 (4 of 5 bars, c* 0.11), v2 (primary plus three computed sensitivities S1 to S3, c* 0.10 / 0.10 / 0.12 / 0.10), and the rim build (probability-space c* 0.14 and log-odds w* 0.14, plus a frozen-calibration sensitivity the row calls identical). The rim covariates were chosen in a ruling written after v1's result. The row gives no total variant count for the rim build and does not apply a multiplicity penalty to the uplift CI. Question: how many comparisons count for the uplift +0.00027 (CI [-0.00010, +0.00066]), and is this holdout still a valid one-shot grade set for any further blocks decision, or spent? (MOD-50 names a different frozen holdout, 2026-02-01 to 2026-04-12, graded once.) Is any sealed vault involved? None is named in the MOD-29 or MOD-15 rows; if Neon considers the 2024-10-01 holdout to be a vault, the pack does not show that it stayed sealed.

**Question 6. The executable-ROI bar and the comb's two settling tests.** Evidence: executable ROI +1.90% (CI [-0.19%, +3.96%]) is computed at consensus fair odds (paper), against a "+2.0%-or-positive-LB bar" whose source is not on git; the ruling text asks for "takeable timestamped lines net of costs", which is a different standard. Comb borrows 1 and 2 are cheap and use banked priced rows (blind-under ROI on the same rows; a naive recent-rate x minutes baseline next to the flat prior). Question: which executable standard governs, and should borrows 1 and 2 be run, and read as additional conditions, before any disposition is relied on? (The rows they need are on the VM, not on git.)

## Landed-grade table (fill from the source named before the consult)

Filled from git for the v1 and v2 stage-2 builds (paper, holdout games on or after 2024-10-01, K>=3 priced rows, n = 14,638). The rim-variant row is filled only with the figures the registry row states; the cells the row does not state are blank and its report is not on git. The forward and executable columns are blank: no forward shadow grade, CLV, slate count or takeable-line ROI for MOD-29 is on git.

| Version | Source | n (K>=3 holdout) | Model LL | Consensus LL | Slope | ECE | Bias | c* / w* | P(c* > 0) | Paired uplift (95% CI) | Exec ROI at consensus fair odds (CI) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| v1 (MOD-15) | git | 14,638 | 0.6613 | 0.6449 | 0.748 | 0.0406 | -3.06pp | 0.11 | 0.988 | not on git | not on git |
| v2 stage-2 | git | 14,638 | 0.6566 | 0.6449 | 0.937 | 0.0196 | -1.44pp | 0.10 | 0.976 | not on git | not on git |
| v2-rim | row only | 14,638 (per MOD-50 row) | 0.6551 | not stated in row | 0.943 | 0.0149 | -0.98pp | 0.14 (prob and log-odds) | 0.995 (prob) | +0.00027 ([-0.00010, +0.00066]) | +1.90% ([-0.19%, +3.96%]) |

Forward / shadow grade (VM or desktop records, not on git; leave blank until filled):

| Version | Shadow slates | Shadow decisions graded | Mean CLV | Takeable-line executable ROI | Dec 15 liquidity read (blocks) |
|---|---|---|---|---|---|
| v2-rim at 0.14 | | | | | |

One line: the rim variant's report, ledger and graded-rows parquet, the shadow desk outputs, and any Dec 15 liquidity read live on the VM or desktop and are not on git; those cells stay blank rather than estimated.

## What is NOT being asked

- No serving, weight, flag, scheduler, deploy or desk change. The family stays a blend-only shadow witness exactly as the row records it.
- No new build, no spend, no order, no live arming. Nothing here authorizes standalone execution.
- No re-grade or re-run of v1, v2 or the rim build, and no change to the v1/v2 bars after the fact.
- No decision on MOD-50's design or bars; it is named only to ask Question 1.
- No ruling on Luc's override as such; the pack asks only which bar set and what forward evidence apply.
- No contact with the owners of any repo in the comb; none is needed.

## What I did not check

- RIM-EXPOSURE-REPORT.md, the rim kill ledger and rim_graded_priced_rows.parquet: not on git, so every rim-variant number is the registry row's text.
- Whether a separate file named RUL-20261203-A exists on the VM or desktop with wording different from the Dec 3 ruling on git. I searched beezy-docs/ and beezy-ops/ on this branch for the string and found it only in the registry rows (MOD-29 and MOD-50).
- Where the "+2.0%-or-positive-LB" executable ROI bar is defined.
- The Dec 15 liquidity read, the OPS-46 shadow outputs after Dec 3, any forward shadow slate, CLV or takeable-line record, and MOD-50's heavy-phase status after Dec 11.
- What is deployed on Cloud Run or the desk; the repo state is this branch only.
- I did not re-run any code, did not read build.py line by line, and did not recompute any metric. Numbers from metrics.json were read, not re-derived.
- check_framework.py is not on git; the OWED-BOTH reading is from FRAMEWORK-BACKFILL-2026-12-18.md only.
- Git fetch failed (network timed out) at setup, so the remote-tracking branches were as last fetched; the base used was the local copy of origin/beezy-ops/sonnet-registry-refresh.
