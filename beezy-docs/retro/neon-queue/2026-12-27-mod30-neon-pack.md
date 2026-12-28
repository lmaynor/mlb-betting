# Neon consult pack: MOD-30 mod-nhl-blk-v2 (NHL player blocked shots, v2 refit), PROMOTE verdict owed a design review

Date: Dec 27, 2026. Registry: MOD-30 mod-nhl-blk-v2 (MOD-NHL-BLK-v2). The framework checker listed it OWED-BOTH on Dec 18 (FRAMEWORK-BACKFILL-2026-12-18.md): the row cites no comb and no Neon ruling file. A comb has since been run (branch beezy-ops/sonnet-comb-mod30, beezy-docs/research_notes/mod30-comb/REPORT.md and INVENTORY.md); the row does not yet cite it. Related IDs, as the registry names them: NHL-13 (mod-nhl-blk-v1, the row v2 refits), MOD-29 (mod-blk-v2, the NBA sibling), MOD-31 (mod-nhl-pts-v2, graded the same day under the same ruling), MOD-04 (phase 4 builds; its cluster (a) carries a separate NHL blocked-shots head), RUL-20261203 section 1.4 (the design and bars), RUL-20261201-B Market 12 (the v1 design), RUL-20261201-models-wiring-calibration (the 3-tier ladder).

Decision this unblocks: the design review pass for the row. The row's verdict is "PROMOTE" to blend-only shadow; the review decides whether that verdict stands as graded, what weight rule and venue condition attach to it, and what forward evidence the row needs before any use beyond shadow. Nothing is built, served, wired or weighted on the strength of this pack, and nothing places money.

READ FIRST, before submitting (what is and is not on git, and what does not line up):

1. **The row says "every ruling bar passes". One of those bars was measured at a weaker level than its wording.** RUL-20261203 section 1.4's PROMOTE condition ends "and positive net executable ROI/log-growth (subject to venue liquidity check)". The build measured ROI "at consensus fair odds", gross, with no book prices, vig or fees (the build's own deviation 2), and the row says so in its own words ("fair-odds benchmark only"). The build marks that bar PASS. The only real-book-price ROI on git is for v1 (NHL-13, fleet backtest Dec 3): K>=3 best price +0.70% (CI -4.31% to +5.36%), median book -2.89% (CI -7.74% to +1.62%); full frame best +2.29% (CI -2.31% to +6.75%), median -0.87% (CI -5.34% to +3.45%). Both intervals cross zero. No real-price grade of v2 is on git. See Question 2.
2. **The ruling's bars are on the whole skater population; the priced slice looks different, and the ruling's heading is ambiguous about which it meant.** The heading reads "Holdout Verdict Bars (Same Split / Forward Holdout, All Priced Rungs)". The build applied the calibration bars to all 53,617 skater-games across the 0.5, 1.5 and 2.5 count rungs (ECE 0.0048, slope 1.041). On the market-priced K>=3 slice (n = 3,439) the shipped v2 reads slope 0.471, ECE 0.0442 and level bias -3.55pp, against consensus slope 0.731, ECE 0.0322, bias +2.51pp (sign convention as the build reports it; it does not define it). Head-on, v2's priced log loss (0.6960) trails the consensus (0.6906). The row also says "shipped probabilities are also the standalone quote". See Question 1.
3. **The holdout was used to diagnose v1 and then reused to grade v2.** The v1 split intercepts (-0.116 / -0.129) were recomputed from v1's saved graded rows on this same holdout (on or after 2025-10-01, n = 53,617); the ruling's design was written Dec 3 after v1's Dec 2 grade; and the 3,439 priced lines behind c* = 0.31 (v1) are the same lines behind c* = 0.35 (v2). The build and row call the splits and frames "the same" as v1. The row does not call this out as holdout reuse. See Question 5.
4. **The row's "PROMOTE" and the fleet backtest's verdict on the same family are not the same word.** The fleet backtest (beezy-ops/backtest-program/BACKTEST-REPORT.md, Dec 3) graded v1 as BLEND-ONLY ("standalone Tier-2 bars fail on the priced slice, which caps the family at blend-only"), and found the v1 blend's lower bound marginal (K>=3 at w 0.30: gain +0.00105, lower bound -0.00051; full frame at w 0.40: gain +0.00252, lower bound +0.00046). Whether v2 was run through that frame is not on git. v2's "PROMOTE" is itself "blend-only shadow", so the labels do not conflict on use; the evidence on the lower bound does not carry over from v1 to v2 without a re-run.
5. **A second NHL blocked-shots model exists in the registry.** MOD-04 cluster (a) (shipped Nov 25) built a plain-NB NHL blocked-shots head with its own forward window; its serving weight is recorded as 0.00. The MOD-30 row does not mention it. See Question 6.
6. **No Neon or per-lane ruling file for MOD-30 exists on git.** The only ruling the row cites is RUL-20261203 section 1.4, written by Argon (external architecture reviewer) before the build; it is the design and the bar source, not a post-build review. This pack is the first request for one.
7. **Evidence on git versus not.** On git: beezy-ops/mod-nhl-blk-v2/BUILD-REPORT.md; outputs/metrics.json, fitted_params.json, kill_ledger_row.json; code/build.py (not re-run). NOT on git: outputs/graded_rows.parquet, joined_priced_rows.parquet, build.log (the report lists them; they are on the desktop or VM). Every number below is read from the BUILD-REPORT, metrics.json or the registry row; I re-ran nothing.

## Fact 1: the row's bar and status, quoted verbatim from the row

Status cell (opening, verbatim, ASCII-fied): "BUILT + GRADED Dec 3, 2026 (RUL-20261203 section 1.4 refit of NHL-13, Argon's #1 priority; same splits, frames, and core model as v1, two changes only): PROMOTE, every ruling bar passes."

Bars, as the row states them next to the shipped grades (verbatim): "Shipped grades (holdout on or after 2025-10-01, exp TOI at least 12, n = 53,617): split intercepts +0.009 / +0.015 (bar 0.08), split biases +0.20pp / +0.39pp (bar 1.25pp), drift 0.19pp (bar 1.00pp), pooled ECE 0.0048 (bar < 0.022), pooled slope 1.041 (bar [0.88, 1.12]), pooled LL 0.4277, kappa 0.954, dispersion IQR at 1.5 = 0.252."

Blend and ROI, verbatim: "Blend witness on the same 3,439 K>=3 priced lines: c* = 0.35 (v1: 0.31), bootstrap 95% LB 0.16, P(c* > 0) = 1.000, blend LL 0.68860 vs consensus 0.69063 (v1 blend 0.68958). Executable ROI at consensus fair odds +4.61% per unit (fair-odds benchmark only; the frame carries no book prices, vig, or fees, and the Dec 15 liquidity gate still applies)."

Disposition, verbatim: "Promoted to blend-only shadow at ~c* weight; shipped probabilities are also the standalone quote (no raw-vs-calibrated split remains). Nothing served or wired".

Honest wrinkle the row records, verbatim: "head-on priced model LL is a hair worse than v1's shipped (0.6960 vs 0.6951) while the population grade and the blend both improved."

The governing text, RUL-20261203 section 1.4 (ASCII-fied; quoted from beezy-ops/argon-rulings/RUL-20261203-iteration-designs.md):
- PROMOTE (Blend-Only Shadow - #1 Priority): "Intercept transfer PASSES across both splits (|cal_intercept| <= 0.08 logits, |bias| <= 1.25pp in both splits, |bias_split2 - bias_split1| <= 1.00pp), ECE < 0.022, slope [0.88, 1.12], blend weight holds w >= 0.20 (95% LB > 0), and positive net executable ROI/log-growth (subject to venue liquidity check)."
- KEEP PARTIAL: "Split bias drift shrinks to (1.00pp, 1.50pp] with w >= 0.20 (hold in forward shadow until drift settles)."
- KILL: "Split bias drift remains > 1.50pp or forward |bias| > 1.50pp even with locked intercept = 0 + league-rate & rink-bias normalization (indicating unfixable non-stationary scorer feed noise), OR w drops < 0.15."
- Section heading for the bars: "Holdout Verdict Bars (Same Split / Forward Holdout, All Priced Rungs)".
- What changes (ruling): post-hoc logit intercept locked at 0, at most a bounded temperature in [0.85, 1.15]; two causal normalizers inside the rate (rolling 30-day league ratio; arena offset shrunk toward 1.0, k about 30 home games).

Other bars on the record for this family (copied, not chosen among):
- v1's bar set (NHL-13 build report; from RUL-20261201-B Market 12): ECE < 0.028; slope [0.85, 1.15]; bias under 1.25pp absolute; dispersion IQR at 1.5 at least 0.15; blend c* at least 0.15, P(c* > 0) at least 0.90, n at least 500. RUL-20261201-B's general bars add kappa in [0.90, 1.10] and "|a| < 0.05". v2's table replaces ECE with < 0.022 and c* with >= 0.20 and 95% LB > 0, and carries dispersion IQR as "continuity, not a ruling bar".
- The 3-tier ladder (RUL-20261201-models-wiring-calibration), Tier 2: "n >= 2,000 graded lines", slope in [0.80, 1.15] and level bias <= 1.5pp, "w_model in [0.15, 0.40] ... bootstrap 95% confidence lower bound > 0", and "7 verified shadow slates on Kalshi achieving mean CLV >= +1.5c". The same ruling's table row 5 lists "NHL Blocked Shots" at 0.00 / 1.00 with "HOLD ... Do not wire" on the v1-era evidence (before any dedicated model).
- RUL-20261201-B Market 12: "Execution on Kalshi is gated by the Dec 15 Prop Liquidity Recorder read."

## Fact 2: landed evidence (from git; every figure labeled)

Population grade (holdout, on or after 2025-10-01, expected TOI at least 12, regular season, n = 53,617 skater-games; fit window before 2025-10-01, n fit rows 237,061; source metrics.json and BUILD-REPORT). Label: holdout, out-of-time on fit; not the sealed kind (see READ FIRST 3).
- Intercept transfer (diagnostic recalibration, never applied): +0.0093 (2025-26, n = 42,882) and +0.0146 (2026-27 partial, n = 10,735); v1 shipped: -0.116 and -0.129. The v1 Betas are kept in fitted_params.json as a not-applied diagnostic (intercepts +0.09 to +0.15).
- Split bias: v2 +0.20pp / +0.39pp; v1 shipped +1.53pp / +1.91pp. Drift 0.19pp (v1 0.38pp). The v1 raw model already transferred (raw intercepts -0.004 / -0.015, raw biases +0.24pp / +0.64pp, per the build, recomputed from v1's saved rows).
- Pooled shipped: LL 0.4277, slope 1.041, ECE 0.0048, bias +0.24pp (raw: LL 0.4276, slope 1.024, ECE 0.0030, bias +0.08pp). By line, shipped bias: -0.72pp at 0.5, +0.66pp at 1.5, +0.78pp at 2.5. Kappa 0.954 (v1 0.944). Dispersion IQR at 1.5: 0.252 (v1 0.278).
- Fitted: one temperature 0.984 (bound [0.85, 1.15], intercept locked at 0.0); PK multiplier m 1.5 (v1 2.0); alpha 0.15; spread shrink s 1.0; opponent-context gamma 0.0 (so the "main" and "ctx" variants coincide). Normalizers: fit-window league rate 2.911 blocks per 60; holdout means 0.995 (league ratio, range 0.885 to 1.281) and 1.001 (arena offset, range 0.828 to 1.151); a 100-game arena recomputation spot-check is reported PASS (by the build; not re-run). Fit-window count likelihood improved about 68 points on the same 70,000-row subsample (-79,234 vs -79,302), a fit statistic.

Priced slice (2026 calendar-year price frame joined to outcomes; K>=3, n = 3,439 lines; frame 5,612 rungs, 4,186 matched, 74.6%; prices exist for calendar 2026 only, Jan 1 to Nov 14, 2026). Label: out-of-time on the fit window, paper (consensus probabilities, no book prices):

| set | LL | slope | ECE | bias (as reported) |
|---|---|---|---|---|
| v2 shipped | 0.6960 | 0.471 | 0.0442 | -3.55pp |
| v2 raw | 0.6963 | 0.463 | 0.0451 | -3.62pp |
| v1 shipped (NHL-13 report) | 0.6951 | 0.430 | 0.0519 | +1.34pp |
| consensus | 0.6906 | 0.731 | 0.0322 | +2.51pp |
| flat prior | 0.8306 | 0.146 | 0.2319 | -23.19pp |

Blend witness (probability-space, game-cluster bootstrap, B = 1,000): c* = 0.35, bootstrap mean 0.353, 95% LB on c* 0.16, P(c* > 0) = 1.000; LL at c* 0.68860 vs consensus 0.69063 and model alone 0.69599. By subtraction of the reported log losses, the blend is about 0.0020 better than consensus (v1: 0.00105) and the model alone about 0.0054 worse. The row's "LB 0.16" is a bound on the weight c*, not an interval on the log-loss uplift at c*; no paired uplift interval for v2 is on git (MOD-31's row, by contrast, reports one).

Kill-ledger row: baseline_LL 0.83060, treatment_LL 0.69599, paired_SE 0.00853, slope 0.146 to 0.471, verdict PROMOTE. The baseline is the flat-prior model, not the market, so this row does not test v2 against the consensus.

Executable ROI: +4.61% per unit at consensus fair odds, n = 3,439 bets (18.8% on the over side), log growth at 2% fractional staking +0.00070 per bet. Label: paper, fair-odds benchmark. The build notes that under flat staking model-alone and blend ROI are identical by construction (a convex blend never flips the favored side), so this figure does not test the blend. For context only, v1 at real book prices on the fleet frame is quoted in READ FIRST 1; v2 has none on git.

Price-join facts (build, v1-identical): 454 rows recovered by a team-abbreviation alias map (TB/LA/NJ/SJ vs TBL/LAK/NJD/SJS); misses: 558 after box-score coverage, 703 no regular game on date, 165 did not play. Peak RSS 824 MB.

Venue facts (beezy-ops/mod04-a0-exchange-panels-2026-11-25.md, Nov 25; none re-checked since): Kalshi series KXNHLBLK "not_found" (live API read plus the repo probe record of Oct 26); Novig does not post NHL blocked shots (0.0% of 6,124 BettingPros prop-days; no type in the Nov 25 catalog); ProphetX unverified (one live event sampled, none seen). A recreational panel exists (DraftKings covers 88.9% of prop-days on that panel). Result of the Dec 15 Prop Liquidity Recorder read for NHL blocked shots: not on git.

## Fact 3: comb verdict and borrow list (beezy-docs/research_notes/mod30-comb/REPORT.md on origin/beezy-ops/sonnet-comb-mod30, commit 1b0c8267; a read-only public-repo scan, 14 repo searches and 4 code searches, nothing run, nobody contacted)

Verdict, as the report states it: "Pass. Nothing public beats or even matches what we run for this market." No public repo whose purpose is an NHL blocked-shots model was found; eight blocked-shots-specific repo queries returned zero repos. The one serious public evaluator found (cooperross399/nhl-betting-lab, no license, so no code may be adapted) lists blocked shots as one of twelve markets. The comb reports, as that repo's own README claims, that blocked shots was its only positive-ROI market (+4.9% over 4,286 bets, 95% interval +1.8% to +8.1%) while its pooled result is no demonstrated edge (-0.3%, 25,911 wagers); it treats blocked shots as a pre-registered forward hypothesis (decision date 2027-04-25). The comb says the two ROI figures are not comparable to ours (ROI at best price after an edge filter vs a log-loss blend weight) and does not treat the repo as corroboration. All repo figures are the repos' own claims. The comb found nothing contradicting the row text.

Borrow list (all reimplementations from our own banks; no license-restricted code), each with its settling test as the report gives it:
1. Composition-matched placebo for any priced blocks claim. Settling test: on the 3,439 priced K>=3 lines already used for c*, draw one unselected rung from the same (event, player, book, snapshot) per selected wager, and report selected-minus-control log loss (and fair-odds ROI) with a game-date-clustered bootstrap. The report says this can run on banked data now (a claim; not run).
2. Pre-register the forward test, floor sized on the lower of two measured effects. Settling test: write a document fixing direction, sample floor, decision date, clustering unit and pass condition before any forward blocks quote settles, and state how many variants were tried.
3. One wager is one bet; never count each book's quote as a bet. Settling test: when prices are joined, assert bets are unique on (event, player, line, side) and report the distinct-wager n beside any ROI.
4. Overconfidence-on-selected-bets diagnostic. Settling test: realized-vs-claimed table by edge bucket on the priced lines, with the disagreement coefficient and interval; a downward-sloping ROI-by-edge table would contradict the promotion reasoning and is to be reported.
5. Row-count reconciliation after any bank append. Settling test: pre/post row-count assertion per window on each append; the backtest header prints the rows it actually read.
6. Corroboration only, nothing to adopt: an arena bias on blocks (one repo) and a count shape chosen on older seasons and scored on the newest (another). Both are already in or consistent with v2.

The comb's what-I-did-not-check list: no code read, nothing reproduced; repo search matches name, description and topics only, so a well-hidden repo could be missed; the nhl-betting-lab blocks code and replication file were not read.

## Questions for Neon

Smallest set whose answers settle the row's next step. Each carries its evidence; each can be answered from this pack alone.

1. **Which bar governs, and does the PROMOTE stand as graded?** The ruling's bars were scored on the whole skater population (n = 53,617; ECE 0.0048, slope 1.041, split biases +0.20pp / +0.39pp), all passing. On the market-priced slice (n = 3,439) the same shipped probabilities read slope 0.471, ECE 0.0442, bias -3.55pp, head-on LL 0.6960 vs consensus 0.6906. The ruling heading says "All Priced Rungs" (read by the build as the three count rungs, not as market-priced lines). Which population did the bars mean? And does the row's "shipped probabilities are also the standalone quote" stand, given the priced-slice figures and the v1 fleet-frame verdict (standalone Tier-2 bars fail on the priced slice)? The v1 and v2 bar sets differ (ECE < 0.028 vs < 0.022; c* >= 0.15 vs >= 0.20 with LB > 0; the ladder's slope [0.80, 1.15] and level bias <= 1.5pp): which set is the one of record for this row?
2. **Is a fair-odds ROI an admissible pass of "positive net executable ROI/log-growth"?** v2: +4.61% at consensus fair odds, no vig or fees, identical for model-alone and blend by construction. v1 at real book prices: best +0.70% (CI -4.31% to +5.36%), median -2.89% (CI -7.74% to +1.62%) on K>=3; full frame best +2.29% (CI -2.31% to +6.75%), median -0.87% (CI -5.34% to +3.45%). Must v2 be graded at real book prices before the ROI bar reads as met, and if so, at which price basis (best, median) and which fire rule?
3. **What weight rule attaches to a blend-only shadow?** The row says "~c* weight". c* = 0.35 in probability space (bootstrap mean 0.353, LB on c* 0.16, n = 3,439); the v1 fleet-frame run used a logit blend and found its uplift lower bound below zero on K>=3 at w 0.30 and above zero on the full frame at w 0.40. The ladder's Tier 2 band is w in [0.15, 0.40] with a positive lower bound on the uplift. Which statistic sets the shadow weight (point c*, the bootstrap lower bound, the ladder band), in which blend space, and is an uplift interval for v2 required before a weight is named? (No v2 uplift interval is on git.)
4. **What does "venue liquidity check" mean for a market no exchange lists?** On the Nov 25 evidence Kalshi has no NHL blocked-shots series, Novig does not post it, ProphetX is unverified; only recreational books post it. The ruling and RUL-20261201-B gate execution on "venue liquidity" and the Dec 15 Prop Liquidity Recorder read on Kalshi. Which venue does the check apply to for this family, is recreational-book executability in scope, and if no venue qualifies, what use does a blend-only shadow serve beyond measurement?
5. **How much forward evidence is needed, given holdout reuse?** The Oct 1, 2025 holdout diagnosed v1 and graded v2; the 3,439 priced lines are the same ones behind v1's 0.31 and v2's 0.35; the bars (ECE < 0.022, c* >= 0.20) were set Dec 3 after v1's values (ECE 0.0160, c* 0.31) were known. Variants on record from the row: one design (two named changes, one temperature, k = 30 and bound [0.85, 1.15] fixed by the ruling), with main and ctx variants coinciding (gamma 0.0); I count no other variant in the row or report, but v1 -> v2 is a second pass on the same holdout. The 2026-27 split is only 10,735 skater-games (Oct to Nov 2026), and prices exist for calendar 2026 only. Does the PROMOTE stand on this holdout, or does it need a fresh forward window, and of what size and with which test (the comb's borrows 1 to 4 are candidates: matched placebo, pre-registered floor, one-wager-one-bet, edge-bucket table)? Is any borrow a precondition?
6. **Which model is the lane of record, and what does the PROMOTE cover?** MOD-04 cluster (a) built a plain-NB NHL blocked-shots head (Nov 25; count edge over a prior baseline z +4.11 on 13,447 out-of-fold rows; paired against the market on 633 joined rows delta LL -0.0067, z -0.88; board population slope 0.646 full / 1.655 holdout; serving weight 0.00; forward window banks about 11 rows a day). MOD-30's family is a separate model with a different construction and bars. Do both run as shadow candidates for the same market, or is one the lane of record? Separately, RUL-20261201-B says this model's summed team expected blocks feed MOD-NHL-SV-v1.1 as a shot-block suppression factor; the MOD-30 row does not say whether that dual use is in scope of the PROMOTE (the row says "Nothing served or wired").
7. **What closes the framework gate for this row?** The gate wants a comb or skip note, a Neon ruling file, the build/grade report, and the registry row. The comb exists on its branch but is not cited in the row; the build report exists; the only ruling cited or on git is RUL-20261203 section 1.4, a pre-build design ruling. Does a Neon ruling on the built v2 close the ruling half, and does it go in beezy-docs/argon-rulings/ for the checker to credit?

Also answerable from this pack, as part of Questions 1 and 5: whether any sealed holdout or vault applies here (none is recorded for this family; the Oct 1, 2025 holdout is not sealed and has been read by v1 and v2), and what the ruling unblocks (the row reading closed, and the conditions on any use beyond shadow).

## Landed-grade table (filled from git where the numbers exist there)

| Slice | n | LL | Slope | ECE | Bias | Label |
|---|---|---|---|---|---|---|
| Population pooled, shipped | 53,617 | 0.4277 | 1.041 | 0.0048 | +0.24pp | holdout |
| Population 2025-26 split | 42,882 | 0.4294 | 1.036 | 0.0042 | +0.20pp | holdout |
| Population 2026-27 partial split | 10,735 | 0.4206 | 1.064 | 0.0077 | +0.39pp | holdout |
| Priced K>=3, model shipped | 3,439 | 0.6960 | 0.471 | 0.0442 | -3.55pp | paper (consensus prob.) |
| Priced K>=3, consensus | 3,439 | 0.6906 | 0.731 | 0.0322 | +2.51pp | paper |
| Priced K>=3, blend at c* = 0.35 | 3,439 | 0.68860 | n/a | n/a | n/a | paper |
| Executable ROI, fair odds | 3,439 | n/a | n/a | n/a | n/a | paper, +4.61% per unit |

Not on git, left blank (the numbers live on the desktop or VM as graded_rows.parquet and joined_priced_rows.parquet; I did not estimate them):

| Slice | n | Paired LL vs consensus (interval) | Paired uplift of blend at weight (interval) | ROI at best book (interval) | ROI at median book (interval) | Realized / live |
|---|---|---|---|---|---|---|
| v2 on the full 4,186-row frame | | | | | | |
| v2 on K>=3 (3,439) | | | | | | |
| Forward shadow slates (any) | | | | | | |

## What is NOT being asked

- No serving change, weight change, flag, deploy, scheduler change or order. Nothing in this pack authorizes any.
- No reopening of v1's PARTIAL or of the NHL-13 build; no re-run of the build or the fleet backtest is requested by this pack.
- No question about the NBA sibling (MOD-29), the points sibling (MOD-31), or the MOD-04 NHL head beyond Question 6's lane-of-record point.
- No contact with the owners of any repo in the comb, and no copying of unlicensed code.
- No MoneyPuck or other commercial-terms source.

## What I did not check

- Anything not on git: graded_rows.parquet, joined_priced_rows.parquet, build.log; the Dec 15 Prop Liquidity Recorder result for this family; any shadow, CLV or slate record for MOD-30 after Dec 3; check_framework.py and its current reading of this row.
- I did not re-run code/build.py or re-derive any figure; every number is as the BUILD-REPORT, metrics.json, the registry row or the cited memo states it. My only arithmetic is the two log-loss subtractions flagged in Fact 2.
- Whether v2 was graded on the fleet-backtest frame after Dec 3 (the BACKTEST-REPORT on git lists only the v1 family for NHL blocked shots).
- The sign convention of the reported "bias" in the priced slice; the reports do not define it. I report the signed values as written.
- Whether the Kalshi, Novig or ProphetX status for NHL blocked shots has changed since Nov 25.
- Whether the MOD-04 (a) NHL blocked-shots head was re-graded or its forward window read after Nov 25.
- The comb's repo claims (all are the repos' own claims; none reproduced), and any non-GitHub source.
- I changed nothing in WORKSTREAMS.md and wrote no code; this file is the only change.
