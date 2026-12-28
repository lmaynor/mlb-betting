# Neon consult pack: MOD-31 (mod-nhl-pts-v2), NHL assists split (promoted, shadow) and points refit (killed)

Date: Dec 27, 2026. Registry: MOD-31 (mod-nhl-pts-v2 / MOD-NHL-PTS-v2). Related IDs, only as the registry names them: NHL-12 (mod-nhl-pts-v1, the v1 build), MOD-38 (nhl-points-derivation), MOD-42 (nhl-points-thick), MOD-04 (shadow banking of NHL assists, a different model per its row), MOD-29 (NBA blocks, cited by the MOD-31 build report as the same information-bound pattern), MOD-30 (mod-nhl-blk-v2, the sibling refit in the same ruling). Ruling of design: RUL-20261203 section 1.3 (beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md). Source documents on git: beezy-ops/mod-nhl-pts-v2/BUILD-REPORT.md, beezy-ops/mod-nhl-pts-v2/outputs/metrics.json, outputs/kill_ledger_row.json, outputs/fitted_params.json, code/build.py; beezy-ops/mod-nhl-pts-v1/BUILD-REPORT.md; comb report beezy-docs/research_notes/mod31-comb/REPORT.md (branch beezy-ops/sonnet-comb-mod31).

Decision this unblocks: the missing Neon design ruling on MOD-31, which the framework checker lists as OWED-BOTH (comb cited: no; Neon ruling cited: no; beezy-docs/FRAMEWORK-BACKFILL-2026-12-18.md). Concretely: (1) whether the assists promotion stands as the row states it, given a depth leg the ruling made a condition and the build did not certify; (2) whether the points kill is final, given later points work the row does not mention; (3) which, if any, of the comb's borrows become the assists lane's next step. Nothing is built, served, weighted, or ordered on the strength of this pack.

READ FIRST, before submitting (contradictions between the row, the ruling and the evidence):

1. **The ruling made the assists promotion "subject only to" a liquidity check, and the check has one leg not certified.** RUL-20261203 section 1.3 reads: "NHL Assists: PROMOTE immediately (already passes at w = 0.22), subject only to executable venue/fee liquidity check (spread <= 4c, depth >= $10)." The build report: spread leg PASS (median 3.0c, p75 4.0c); depth leg "does not certify". The row's status says "PROMOTE on the statistical bars" and then "promotion is as a blend component with live use shadow and per-game depth-gated". Whether that satisfies the ruling's own condition is Question 1. It is not averaged away here.
2. **The calibration bars were applied to the whole holdout population, but the priced panel (where the blend weight is earned) grades worse on slope.** Assists: population pooled slope 0.982 (PASS), priced-panel model slope 0.7397 and ECE 0.02184 (metrics.json, assists_split.panel.model). The ruling's bar text for assists names no slice; the Tier 2 bar in RUL-20261201-models-wiring-calibration is "Post-calibration slope in [0.80, 1.15]". The v1 build report itself warns: "Anyone quoting the population slope for priced use would be overstating the model" (said of points; the same compression appears on the assists panel). Question 2.
3. **The row's "slope 0.531 (v1) to 0.756" mislabels v1.** In the v1 report the 0.531 is the flat position-prior baseline's slope on the points panel; v1's own model slope on that panel was 0.706 (NHL-12 row and v1 report: "slope compresses to 0.706"). The v2 kill_ledger_row.json carries "slope_before": 0.531 and "baseline_LL": 0.67112 (the consensus), whereas the v1 ledger's baseline_LL 0.70189 was the flat prior. So the two kill-ledger rows are not on the same baseline. This does not change either verdict; it matters for anyone reading the ledger across versions.
4. **"No further iteration proposed" for points has been overtaken in the registry, and the MOD-31 row does not point to it.** MOD-38 (Dec 4) built a points distribution derived from goals plus assists, reproduced MOD-31's 40,890-line panel exactly, and reports c* = 0.02, REVERTED. MOD-42 (Dec 10) is a dedicated bottom-up points model, "AWAITING NEON REVIEW, not final", whose Dec 11 grade failed before producing numbers (player-ID crosswalk, zero overlap). I read their registry rows only; their artifacts are not in the paths I read. Question 4.
5. **The assists blend weight "in circulation" is not one number.** The MOD-31 row: c* = 0.22 on the priced panel. The repo serving table on this branch (ev/daily_projections.py) has NHL assists at 0.06 on the board engine (BLEND_C_BY_SPORT_STAT) and 0.34 for the trained-model rows (BLEND_C_TRAINED, MOD-02 gate-held), and NHL assists is in a shadow cohort judged "2026-12-28 or n=150" with promote iff control-adjusted ROI >= +2.0% and mean CLV >= +1.5%. The MOD-31 row says "nothing served or wired". I did not check what is deployed. Question 3.
6. **Unit mismatch in the depth leg.** The bar is "$10" at the touch. The measured depth is in contracts (median within-3c depth 14.5 bid / 5.1 ask, from 4 two-sided sampled books of 8 sampled; ask samples 0.26, 11, 0.23, 10). Converting contracts to dollars needs the price; the report does not do it. Question 1.
7. **The comb is not cited by the row.** The comb (branch beezy-ops/sonnet-comb-mod31) says "Registry note owed": the row has not been edited. So on git the row still cites neither a comb nor a Neon ruling.

## Fact 1: the row's status and bars (quoted verbatim from beezy-docs/WORKSTREAMS.md line 575, branch beezy-ops/sonnet-registry-refresh)

The row has no separate bar column; its Item cell is the slug "mod-nhl-pts-v2 (MOD-NHL-PTS-v2)" and its Status cell carries the grade and the bars. Quoted:

- Status opening: "BUILT + GRADED Dec 3, 2026 (RUL-20261203 section 1.3; two verdicts on the v1 frames: fit before 2024-10-01, holdout on or after, exp TOI at least 12, n = 96,591: v1 controls reproduced in-run and asserted: gamma 0.0, alphas 0.04 / 0.04, phi 0.02, assists grades to the fourth decimal)."
- Assists verdict: "(a) ASSISTS SPLIT: PROMOTE on the statistical bars. Standalone family, model unchanged from v1's assists surface."
- Assists liquidity statement: "spread leg PASS (94.1% two-sided, median spread 3.0c, p75 4.0c vs the 4c bar); depth leg NOT CERTIFIED (median market volume 0 and open interest 0; sampled two-sided books thin on the ask, median within-3c depth 14.5 bid / 5.1 ask contracts vs the $10 bar), so promotion is as a blend component with live use shadow and per-game depth-gated."
- Points verdict: "(b) POINTS REFIT: KILL." and "so the promote bar fails on weight, uplift, and ROI, and 0.04 is under the ruling's 0.10 kill line."
- Row close: "Assists promoted to a Tier-2 blend component at ~c* weight (shadow until per-game depth shows); points family killed, no further iteration proposed on this evidence; nothing served or wired."

The row carries several bars. They live in the ruling and the build report; each is quoted from its source.

- Ruling section 1.3, assists: "PROMOTE immediately (already passes at w = 0.22), subject only to executable venue/fee liquidity check (spread <= 4c, depth >= $10)."
- Ruling section 1.3, points holdout verdict bars (same holdout, all priced rungs): "PROMOTE NHL Skater Points: Points fitted weight jumps from 0.04 to w >= 0.15 (95% LB of blend LL uplift > 0), all probability bars hold (ECE < 0.022, |bias| <= 1.25pp, slope [0.88, 1.12]), and positive net executable ROI/log-growth across priced rungs." "KEEP PARTIAL (Points): w in [0.10, 0.15) with 95% LB > 0 and clean calibration (shadow-only while Assists runs live)." "KILL NHL Skater Points (Keeping Assists Alive): ixG-shrunk Goals leg + shared T5 quadrature still yields w < 0.10 (or < 0.15 with non-positive net executable ROI)."
- The build report states the assists probability bars as "ECE under 0.022, bias within 1.25 points, slope in [0.88, 1.12]". (The v1 report used "ECE < 0.025" for the same population grade; v1 NHL-12 row: "ECE 0.0042 vs 0.025 bar".)
- Tier 2 (RUL-20261201-models-wiring-calibration, the ladder the row's "Tier-2 blend component" cites): "n >= 2,000 graded lines against box-score masters"; "Post-calibration slope in [0.80, 1.15] AND absolute level bias <= 1.5pp"; "a model weight w_model in [0.15, 0.40] such that LogLoss(p_blend) < LogLoss(p_panel) out-of-sample with bootstrap 95% confidence lower bound > 0"; "Track A Forward Gate: 7 verified shadow slates on Kalshi achieving mean CLV >= +1.5c."

Which bar governs the assists status is Question 2.

## Fact 2: the landed evidence (all from git; all HISTORICAL HOLDOUT, i.e. paper/offline; no live or realized number exists in what I read)

Frames: fit window games before 2024-10-01; holdout regular-season games on or after 2024-10-01, skaters with expected TOI >= 12 minutes, n = 96,591 skater-games (metrics.json). Price witness: the devigged median-book pair panel the v1 lane used (assists 43,346 lines, points 40,890, goals 45,445; per-book-pair proportional devig, model probability taken at the panel's own line). Blend witness: p = (1 - c) x consensus + c x model, c* on a 0.02 grid (51 grid points; code/build.py line 221), bootstrap B = 300 game-cluster resamples. All numbers below are from the corrected run; the first run's game-ID digit bug (era population equal to the full population; league xGA/game 1.51 vs corrected 3.13) was caught, killed, fixed and asserted, and Part A (assists) reproduced identically in both runs (BUILD-REPORT.md, Process notes).

### Assists (standalone family, model unchanged from v1)

| Item | Value | Label |
|---|---|---|
| Population, line 0.5 (n 96,591) | LL 0.5358, slope 0.935, ECE 0.0068, bias +0.46pp | holdout, population |
| Population, line 1.5 (n 96,591) | LL 0.1661, slope 0.975, ECE 0.0020, bias +0.20pp | holdout, population |
| Population, pooled (n 193,182) | LL 0.3510, slope 0.982, ECE 0.0034, bias +0.33pp | holdout, population; all bars PASS per report |
| Priced panel (n 43,346), model alone | LL 0.62978, slope 0.7397, ECE 0.02184, bias -0.80pp | holdout, priced panel |
| Priced panel, consensus | LL 0.62368, slope 1.0467, ECE 0.01363, bias +1.35pp | holdout, priced panel |
| Blend witness | c* 0.22, bootstrap mean 0.213, share of resamples above zero 1.000, LL at c* 0.62325 | holdout, priced panel |
| Paired uplift at c* | +0.00043 LL per line, SE 0.00016, 95% CI [+0.00011, +0.00074], p_first_better 0.001 | holdout, priced panel |
| v1 reference | c* 0.22, P 1.0 (reproduced; both "to the fourth decimal") | v1 build, same holdout |

Venue liquidity (held tape, Kalshi singles-study census of Nov 28, 2026, series KXNHLAST; captured 2026-11-28T23:26Z; these are venue book facts, not a model grade): 442 active markets, 13 events, 94.1% two-sided, spread median 3.0c / p25 2.0c / p75 4.0c; median market volume 0, median open interest 0, total volume 78,838.7 (units as in the file); book samples 8, two-sided 4; sampled median depth within 3c of the touch 14.5 (bid) and 5.13 (ask) contracts; touch samples bid [3, 1, 2, 1], ask [0.26, 2, 0.23, 2]. Bars: spread <= 4c (leg PASS per report); depth >= $10 (leg "NOT CERTIFIED" per report).

### Points (refit, killed)

| Item | v1 (NHL-12) | v2 (MOD-31) | Label |
|---|---|---|---|
| Population pooled (n 289,773): LL / slope / ECE / bias | 0.32569 / 0.989 / 0.0042 / +0.42pp | 0.32498 / 0.995 / 0.0021 / -0.02pp | holdout, population |
| Priced panel (n 40,890), model LL | 0.6809 | 0.68001 | holdout, priced panel |
| Priced panel, consensus LL | 0.6711 | 0.67112 | same |
| Priced-panel model slope / ECE / bias | 0.706 / 0.0232 / -0.98pp | 0.756 / 0.0236 / -2.05pp | same |
| Blend c*, P(c* > 0) | 0.04, 0.71 | 0.04, 0.76 | same |
| Paired uplift at c* | not on git in what I read | +0.00001, 95% CI [-0.00005, +0.00007] | same |
| Executable fires at the 2.5c edge rule | not on git in what I read | 0 | same |

Goals leg inside points: per-shot danger model on 79,983 pre-split on-target shots (LL 0.2835, AUC 0.768, base goal rate 10.3%); all hyperparameters on 42,795 shots-era fit rows with 5-fold OOF refits; fitted exponents 1.0 and 1.0, level scalar 1.00, alpha_g 0.09; team-scoring factor tau2 = 0.191 measured from fit-window team-game totals (7 quadrature nodes). Standalone goals blend weight on the anytime-goal panel: 0.28 (v1 leg, first measured here; P 1.000) to 0.36 (rebuilt; P 1.000); goals surface LL 0.42068 to 0.42039, slope 0.921, ECE 0.0070, bias -0.67pp. Disclosed counterweight: era-fit count LL -0.4658 vs v1 -0.4648 per row.

The ruling's own diagnosis ("the Points failure ... lives inside the Goals marginal leg") was tested: the goals leg improved on its own and the points weight did not move. The report calls the result "information-bound on the lined slice, not construction-bound". That is the build's reading, not a verdict I can verify beyond the numbers.

Later points constructions, registry rows only (MOD-38; same panel, 40,890 lines): independence convolution c* = 0.02; compound thinning (the MOD-38 candidate) c* = 0.02, uplift CI [-0.0000247, +0.0000353], REVERTED; the row also records "the 43,346 figure in circulation is the ASSISTS panel n". MOD-42: grade failed before producing numbers, NOT GRADED.

### Multiplicity (what the row and files state)

- c* chosen from a 51-point grid per panel; bootstrap B = 300, so a reported P of 1.000 means every one of 300 resamples was positive and its resolution is 1/300.
- The same holdout (on or after 2024-10-01) and the same panels were read by v1 (NHL-12) and by v2, and the points panel again by MOD-38. Assists were graded twice on that holdout with one construction (v2 reproduces v1 exactly). Points: v1, v2, and two MOD-38 constructions, on one panel. The row does not state a multiple-testing penalty. The row states no count of variants beyond these; I did not find a variants tally in the build report.
- The holdout is not sealed: it is the named v1 holdout and has been read at least twice.

## Fact 3: the comb verdict and borrow list (beezy-docs/research_notes/mod31-comb/REPORT.md, branch beezy-ops/sonnet-comb-mod31, combed Dec 27, 2026)

Verdict as stated: "PASS on adoption, nothing found beats what we run. Eight small borrows (reimplementation only; ideas and checks, no code), led by two from slackworks/hockey-model: the look-numbered promotion-bar schedule and the on-ice primary/secondary assist-share model as a challenger on the assists surface. None needs owner permission." In 14 repo searches and 4 code searches the comb found no public repo that prices NHL skater points or assists props and reports Brier, log loss or calibration against a de-vigged line on a walk-forward. The comb states "Contradictions with the row text or a cited report: none found." Every repo metric is the repo's own claim; the comb read documents, not code, and ran nothing. slackworks/hockey-model has no license (ideas only); rbtgorman/hockey_hacks is MIT.

Borrows, in the comb's priority order, each with its settling test (as the comb states them):

1. Look-numbered promotion bar for the assists shadow gate (slackworks/hockey-model): each read of the forward panel is look k; tail for look k is BASE_TAIL / (k (k+1)); a read counts whether or not it ran. Settling test: write the schedule into the assists shadow protocol before the first forward read and replay the 43,346-line panel as look 1; check that the paired uplift interval [+0.00011, +0.00074] at the stricter tail still excludes zero. (My arithmetic, unproven: the comb's "BASE_TAIL of 0.05 halved" is 0.025 one-sided, which is the tail of the existing 95% two-sided interval; whether BASE_TAIL is 0.05 is the comb's example, not something I verified. The pack in Fact 2 shows the holdout was already read at least twice, so the look count is also a question.)
2. On-ice primary/secondary assist-share challenger for the assists surface: expected assists = predicted on-ice team goals times a Beta-posterior primary share plus a secondary share by position and strength, with league reconciliation. Settling test: paired holdout count log score and line-level slope/ECE at lines 0.5 and 1.5 against v1's mu_A on the v1 frames (n 96,591), then the blend witness (c*, P, uplift) on the 43,346-line panel; adopt only if the uplift CI stays above zero. Data feasibility, from the v1 report: "no leak-safe per-game line combinations banked", box master has total assists only (no A1/A2 split), no per-game PP TOI; the v1 report names "a PBP-derived A1/A2 split banked per player-game" as its first upgrade. MOD-42's row says the shifts bank "covers 163 games, all Nov 2026" and BNK-21 / NHL-11 / BNK-18 rows exist for shifts and advanced stats; I did not read them, so whether the test can run is unproven.
3. Always-goal / never-goal category audit on the shot table (hockey_hacks check): flag any shot-type or strength category that is always a goal (n >= 10) or never a goal (n >= 200) in the 79,983 pre-split shots. Settling test: zero rows, or re-binned categories leave held-out shot LL (0.2835) unchanged to the fourth decimal. (Serves the goals leg of the killed points family.)
4. Same-second stoppage and previous-event leak guard (hockey_hacks, chrischoi7): applies only when a rebound/rush/time-since-event feature is first added. Settling test: zero shots whose previous event is a same-second stoppage before fitting.
5. Recording-drift audit (slackworks recording-drift.md; hockey_hacks finding that goals per on-target shot rose 6 to 9% from 2022-23 to 2024-25 while goals per unblocked attempt held): OLS step test per season boundary with game-day-clustered SEs. Settling test: the step lands at 2023-24 on our bank and the unblocked-attempt rate is flatter; else the claim does not hold on our data and the shots-era flag stays. The comb rates this low priority for points.
6. Randomized PIT histogram and 50/80/90% interval coverage on the assists count distribution next to slope/ECE. Settling test: PIT deviation and coverage within sampling error on the 96,591-row holdout; if not, assists dispersion (alpha 0.04) is mis-set in a way the line-level bars could miss.
7. Naive-baseline rows (last-season rate, last-20-game rate, position mean, same exposure, Poisson predictive) next to mu_A on the same holdout. Settling test: mu_A beats all three on count log score with a paired interval above zero; a tie with the position-mean row would mean the assists surface adds little beyond exposure.
8. Edge-size bucket check on the blend panel (idea from nicrocc6): bucket by absolute model-minus-consensus gap and report paired uplift per bucket. Settling test: uplift non-negative in every populated bucket; a negative top bucket is the comb's flag for a gap cap on the live shadow rule.

Considered and not borrowed (comb): an online Laplace shooter-finishing filter, parked because it addresses the goals leg inside the killed points family.

## Questions for Neon

1. **Does the assists promotion satisfy the ruling's condition?** Ruling 1.3 says PROMOTE "subject only to" spread <= 4c and depth >= $10. Evidence: spread PASS (median 3.0c, p75 4.0c, 94.1% two-sided across 442 markets / 13 events); depth: median market volume 0 and open interest 0, sampled median within-3c depth 14.5 bid / 5.1 ask contracts from 4 two-sided books out of 8 sampled, measured in contracts against a bar stated in dollars. The row records the outcome as "blend component, live use shadow, per-game depth-gated". Is "depth >= $10" a typical-market condition, a per-fire condition, or both, and does the row's wording ("promoted ... shadow until per-game depth shows") count as the ruling's PROMOTE, a KEEP-PARTIAL equivalent, or neither? Is a census of 13 events on one night (Nov 28) enough to speak to the typical case?
2. **Which bar governs, and on which slice?** The same assists model grades PASS on the population (pooled slope 0.982, ECE 0.0034, bias +0.33pp, n 193,182) and grades slope 0.7397, ECE 0.02184, bias -0.80pp on the 43,346-line priced panel, against bars of slope [0.88, 1.12] (ruling and build report) or [0.80, 1.15] (Tier 2) and ECE < 0.022. Do the calibration bars apply to the population, to the priced panel, or to both? If the priced panel, the model slope sits below both bands; if the population, the same data has been called "information-bound on the lined slice" for points. Also: ECE bar 0.022 (this ruling) versus 0.025 (v1 report): which?
3. **What does "Tier-2 blend component at ~c* weight" mean as a status, and at which number?** Evidence: c* = 0.22 (P 1.000; uplift +0.00043, CI [+0.00011, +0.00074]) on a historical holdout, within Tier 2's w in [0.15, 0.40]; the Tier 2 forward gate (7 verified shadow slates, mean CLV >= +1.5c) has no record on git for this model; the repo serving table shows NHL assists at 0.06 (board engine) and 0.34 (trained rows), and a separate shadow cohort judged 2026-12-28 or n=150 on control-adjusted ROI >= +2.0% and mean CLV >= +1.5%. Is Tier 2 reached on the offline numbers, or only when the forward gate is met? Is the 0.22 meant to replace, sit beside, or be unrelated to the 0.06 and 0.34 entries? (I have not checked what is deployed.)
4. **Is the points kill final?** Evidence: population grades improved on every measure (pooled LL 0.32498 vs 0.32569; slope 0.995; ECE 0.0021), the standalone goals leg improved (w 0.28 to 0.36), the priced panel did not move (c* 0.04, P 0.76, CI [-0.00005, +0.00007], zero fires), below the ruling's 0.10 kill line; MOD-38's two later constructions on the same panel also gave c* = 0.02; MOD-42 (a dedicated points model) is registered as awaiting Neon review, ungraded. The row says "no further iteration proposed on this evidence". Does this MOD-31 kill close the points question for the row, with MOD-42 reviewed separately, or does MOD-42's review need to be settled before MOD-31's points kill can be recorded as final? What would count as new evidence rather than a re-run on the same panel?
5. **Multiplicity and the sealed holdout.** The Oct 2024+ holdout and the same panels have been read by v1 and v2 (and MOD-38 for points); assists carries one construction read twice, points carries four constructions (v1, v2, and two in MOD-38), c* is a minimum over a 51-point grid, B = 300. The row states no penalty. What multiple-testing treatment, if any, applies to the assists promotion on this holdout, and does the forward window start fresh (a new sealed holdout) rather than reuse the Oct 2024+ data? Does comb borrow 1 (a look-numbered tail schedule) apply to the assists shadow gate, and if so how many looks have already been spent?
6. **Which comb borrows, if any, become registered next steps for assists?** The pack states the settling test for each of the eight above. Borrow 2 (on-ice primary/secondary share challenger) needs per-game on-ice or A1/A2 data the v1 report said was not banked; borrows 6 and 7 are diagnostics on data already held; borrow 1 is a protocol change. Neon is asked which of these answer a question the assists status still has open, not which to build.
7. **Row hygiene.** The MOD-31 row has "slope 0.531 (v1)" (the flat-prior baseline's slope; v1's model slope was 0.706), no pointer to MOD-38 or MOD-42 or the comb, and a kill-ledger baseline that differs from v1's. Does Neon want these corrected in the registry before a ruling file is cited, and does the ruling go in beezy-docs/argon-rulings/ for the checker to credit?

## Landed grade (offline holdout, filled from git)

| Family | Verdict as the row states | n holdout (population) | n priced panel | Population slope / ECE / bias | Priced-panel model slope / ECE / bias | c* (P) | Paired uplift CI at c* | Executable fires |
|---|---|---|---|---|---|---|---|---|
| Assists (pooled lines 0.5, 1.5) | PROMOTE (statistical bars; depth not certified) | 96,591 per line (193,182 pooled) | 43,346 | 0.982 / 0.0034 / +0.33pp | 0.7397 / 0.02184 / -0.80pp | 0.22 (1.000) | [+0.00011, +0.00074] | not stated in the row for assists |
| Points (pooled lines 0.5, 1.5, 2.5) | KILL | 96,591 per line (289,773 pooled) | 40,890 | 0.995 / 0.0021 / -0.02pp | 0.756 / 0.0236 / -2.05pp | 0.04 (0.76) | [-0.00005, +0.00007] | 0 |
| Goals leg (anytime goal, standalone) | not a promoted family | not stated | 45,445 | not stated | slope 0.921 / ECE 0.0070 / bias -0.67pp | 0.36 (1.000) | not stated | not stated |

## Landed grade (forward / shadow / realized): BLANK, numbers are not on git

Blank because no forward shadow slate, CLV, ROI, fill or realized result for the MOD-31 assists surface is on git in what I read. Fill from the VM or desktop only after Neon names the bar.

| Family | Shadow slates verified | Mean CLV (c) | Forward n | Per-game depth at decision (contracts / $) | Executable fires | Realized |
|---|---|---|---|---|---|---|
| Assists | | | | | | |

## Evidence on git versus not on git

On git: the ruling (beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md), the v2 build report, metrics.json, kill_ledger_row.json, fitted_params.json, code/build.py, the v1 build report, the Tier 2 ruling file, the comb report and inventory, the repo serving table, and the registry rows for NHL-12, MOD-38, MOD-42.
Not on git (listed by the build report, I did not read): outputs/graded_rows.parquet (96,591 holdout rows, v1 and v2 probabilities side by side), outputs/run.log; the held Kalshi census tape itself (the build quotes it); the points and assists price panels; the v1 kill-ledger JSON (v1 report quotes it); MOD-38 and MOD-42 artifacts; any forward shadow record.

## What is NOT being asked

- No serving change, weight change, flag change, deploy, scheduler change or order. The assists blend remains shadow, depth-gated and unwired; the points family remains killed in the registry until Neon and Luc act.
- No re-grade or re-run of the v2 build and no new build authorization.
- No reopening of the copula (dead heat in v1, dropped in v2) and no questions on NHL blocks (MOD-30) or NBA blocks (MOD-29) beyond the citation of MOD-29 in the build report.
- No ruling is requested on MOD-42's design, only whether its pending review bears on MOD-31's closing (Question 4).
- No license, owner contact or outside-repo question: the comb states none of its borrows needs owner permission.

## What I did not check

- Anything not on git: the graded parquet, run log, held tapes, price panels, and all forward/shadow/CLV records.
- Whether the build code does what the report says; I read the report, metrics.json, the ledger JSON and the c-grid lines of build.py only. The numbers above are the files' numbers, not re-derived.
- The deployed state: whether any NHL assists weight (0.06, 0.34, or 0.22) is live, and whether the shadow cohort judged "2026-12-28 or n=150" includes this model.
- MOD-38 and MOD-42 beyond their registry rows; BNK-18, BNK-21, NHL-11 and the shifts banks (relevant to comb borrow 2).
- Whether the "$10 depth" bar can be converted from the sampled contract counts at the sampled prices; the sample prices are not in what I read.
- The comb's repo claims (all its own, unverified by me) and whether the comb's BASE_TAIL example value is the slackworks value.
- I changed nothing in WORKSTREAMS.md and wrote no code; this file is the only change.
