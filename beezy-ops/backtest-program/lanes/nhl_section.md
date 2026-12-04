# NHL lane: fleet backtest sections

Grades computed on the common frame (frame.py, paired bootstrap B=2000, game-clustered). Verdict first per family, numbers after. Kalshi CLV is forward-only for every NHL family in this lane: no historical frame here carries Kalshi entry and close touch columns.

## nhl_saves (MOD-NHL-SV-v1.1): DEAD-ON-PRICE

The shipped mixture (p_mix, with the level guard on the bank population) does not beat the market head-on, fails the calibration slope bar decisively, and fails prong 2a of the Dec 6 reading rule. Its demonstrated value is as a bias repair over the incumbent NegBin and as a small blend component, not as a standalone price-facing model.

Walk-forward headline (4,442 priced rows, graded from Jan 2025, one line per goalie-start; fit window per-season walk-forward, fit_max_season = scored season minus 1):

- Paired log loss vs cons_fair: consensus 0.69221, model 0.69414, gain -0.00194 +/- 0.00175 (95% CI -0.00541 to +0.00151). The model trails the consensus on points and the interval crosses zero.
- Calibration: slope 0.446 (Tier-2 band [0.85, 1.15], decisive fail), bias +0.95pp (pass, bar 1.25pp), ECE model 0.0321 vs bar 0.030 (marginal fail), ECE consensus 0.0095.
- Blend: best w 0.35, gain +0.00105, 95% lower bound -0.0002, not above zero on the frame logit blend.
- ROI under the uniform fire rule (edge at best price at least 0.025): 1,797 fires, ROI at best price +1.75% (CI -2.89% to +6.06%), ROI at the build novig representative book +1.23% on 960 fires with prices (CI -4.49% to +6.93%). Positive point estimates, intervals cross zero: unproven.
- Source odds check: best_over and best_under in grades_wf.parquet are American (range -170 to +150) and were converted with american_to_decimal. The novig pair is also American and present on 2,298 of 4,442 rows.

Bank population, secondary (349 OPS-20 priced rows, Nov 2 to 25 2026; p_mix_guard vs p_market): paired gain +0.00379 +/- 0.01010 (CI -0.01607 to +0.02292), model LL 0.68762 vs market 0.69141, bias -0.63pp, slope 0.715. No banked odds columns, so ROI is null on this population. The bank p_market is a near-constant panel price (books express their view by moving the line, not the price, per the build report), so this paired grade is a level check on the guarded served form, not a market test.

Dec 6 reading rule (RUL-20261202-C, Q1), prong by prong, on the v1.1 mixture:

- Prong 1, bias bar: PASS. Walk-forward bias +0.95pp is inside the 1.25pp bar; bank guarded bias is -0.63pp with the build-reported 95% cluster CI [-6.49, +5.53]pp covering 0, and the mean model-minus-close difference is inside the 1.50pp bar.
- Prong 2a, dual slope, relative part: FAIL. Walk-forward model slope 0.446 against the floor 0.67 (0.85 x 0.79). Population pin, stated exactly as the build left it: the ruling fixes the consensus slope at 0.79 on the strict-split population; on the pooled walk-forward population the same consensus slopes 1.222 under the Dec 6 harness (this frame reproduces 1.2216), which would raise the floor to 1.04. The mixture fails under either pin.
- Prong 2b, dual slope, line-free part: PASS. The line-free count slope (OLS of realized box saves on model mu) is 1.113, inside [0.85, 1.15]; this frame reproduces the dec6_reading.json value exactly.
- Prong 3, blend gate: PASS on the Dec 6 harness numbers in dec6_reading.json (probability-space blend), and marginal. Gains are positive across w in [0.10, 0.25] (+0.00049 to +0.00094), w* is 0.35 (at or above 0.15) with gain 0.00105, at or above the 0.0010 bar and at or above 1.5 x SE (0.00094), and the blend slope at w* is 1.186, at or above the 0.79 consensus slope. On this frame (logit-space blend) the best-w lower bound is -0.0002, just below zero, so the pass is harness-dependent.
- Overall Dec 6 reading: FAIL, on prong 2a alone.

Reconciliation: frame slope 0.4462, bias +0.947pp, bank LL 0.6876, bank bias -0.63pp and bank slope 0.715 reproduce the build report to rounding. What is new on this frame is the paired grade against consensus (the build graded the mixture against the incumbent NegBin: walk-forward paired +0.00004 +/- 0.0009, a tie; bank mixture plus guard LL 0.6876 vs as-served 0.6907) and the uniform-rule ROI. Saves Mean v2 was killed by its own build and is not graded as a separate family.

Verdict basis: Tier-2 slope fails decisively (0.446 vs [0.85, 1.15]) and the Dec 6 relative-slope floor fails under both population pins; ROI is unproven rather than negative, and the paired interval crosses zero, so the kill rests on the calibration bars, not on a negative ROI interval.

## nhl_goals (goals engine, player goals props): BLEND-ONLY

The as-served goals model ties the market head-on and carries about a third of the published encompassing blend. Nothing on the common frame proves executable ROI, so the family stands as a blend component only.

As-served population (2,048 rows, 11 settled slates, Nov 2 to Dec 1 2026, all at line 0.5; per-row rows recovered from nhl-wave3/data/*.jsonl):

- Paired log loss vs the closing market snapshot: market 0.46895, model 0.47005, gain -0.00109 +/- 0.00174 (CI -0.00441 to +0.00230). A tie, matching the build's published AS GOOD profile.
- Calibration: slope 0.804 (just below the [0.85, 1.15] band), bias -0.55pp (pass), ECE model 0.0233 (pass, bar 0.030), ECE market 0.0199. Consensus slope on the same rows 0.889.
- Blend: frame logit blend best w 0.30, gain +0.00021, lower bound -0.00078, not above zero. The build's published encompassing blend is b(model) = 0.336 / c(market) = 0.533, a fitted encompassing weight rather than a bootstrap uplift pass; the blend-only verdict rests on that published evidence plus the head-on tie.
- ROI under the uniform fire rule at the first snapshot quoted odds (the as-served decision-time price; a single quoted price, so best and median are the same number): 264 fires, ROI -2.46% with a wide interval (CI -26.65% to +24.57%). Unproven in both directions; the population is one month of slates.
- CLV: Kalshi CLV is forward-only (the rows carry sportsbook first and last snapshots, not Kalshi touches). As a witness only, book snapshot CLV on the 264 fires is -0.63c (CI -0.76 to -0.50): the fired sides moved against the model between first and last snapshot.

Reconciliation: the frame reproduces the build's published grade exactly on the last snapshot (n 2,048; LL model 0.47005 vs published 0.4700; LL market 0.46895 vs published 0.4690; bias -0.55pp). The first snapshot gives market LL 0.4685, which identifies the last (closing) snapshot as the build's grading basis; the model probability is identical in both snapshots because mu is fixed pregame. Population caveat: the bundle versions that served these rows trained into the scored season (the Nov 29 bundle trained through Nov 28, 2026). Each prediction was banked before its game, so there is no row-level look-ahead, but the strict per-season fit-window certification does not apply to this as-served population; the frame carries fit_max_season = scored season minus 1 as a mechanics pin only.

Verdict basis: head-on tie with the market, published encompassing blend weight 0.336, ROI unproven on a wide interval. Not dead on price (no interval excludes zero against the model) and not holds on price (slope below band, ROI unproven).

## nhl_sog (MOD-NHL-SOG-v2): DEAD-ON-PRICE

The shipped v2 trails the consensus by a statistically significant paired margin, fails the bias bar, and loses money at median-book prices under the uniform fire rule. A genuine blend uplift exists at low weights (0.15 to 0.25), which is what the build's reduced board weight of 0.20 to 0.25 rests on, but head-on and at executable median prices the family is dead on this evidence.

Outside priced set (15,515 rows, 2025-26, BettingPros consensus panel; day-clustered because the graded file carries no game id and the build paired test is day-clustered; fit window 2023-24 plus 2024-25, fit_max_season 2024):

- Paired log loss vs cons_fair: consensus 0.68147, model 0.68311, gain -0.00165 +/- 0.00070 (CI -0.00303 to -0.00030). The interval excludes zero against the model.
- Calibration: slope 0.895 (pass), bias -1.78pp (fail, bar 1.25pp), ECE model 0.0197 (pass), ECE consensus 0.0075.
- Blend: frame logit blend gains are positive at every weight, with the 95% lower bound above zero at w 0.15 (+0.000066), 0.20 (+0.000046) and 0.25 (+0.000008), crossing zero at 0.30 and above. This matches the build's probability-blend certification to w 0.25.
- ROI under the uniform fire rule: 5,299 fires. Best price (American best_over_odds and best_under_odds converted): +1.04% (CI -1.72% to +3.74%), crosses zero. Median book (med columns as given, already decimal): -3.57% (CI -6.22% to -1.03%), significantly negative.
- Per-strike paired gains (B=2000): line 1.5 (n 8,311) -0.00111 (CI -0.00276 to +0.00051); line 2.5 (n 6,107) -0.00237 (CI -0.00517 to +0.00019); line 3.5 (n 1,062) -0.00226 (CI -0.00873 to +0.00401); line 4.5 (n 34) +0.01514 (CI -0.01278 to +0.04318). No strike shows a proven head-on edge; the single line 0.5 row in the file is inside the headline grade and excluded from the bucket table.

Reconciliation: the frame reproduces the build's outside-set grade to rounding on every headline number (LL 0.683115 vs published 0.6831; paired -0.001646 +/- 0.000705 with the identical CI; slope 0.8955 vs 0.895; bias -1.783pp vs -1.78pp; ECE 0.0197). The p_v2 column in the graded file is the public frozen model (LL 0.6818, the build's public v2 row), not the shipped model; p_model is the shipped v2. The build's kill row carries slope_before 0.55 from an internal raw column that is not saved in the graded file, so the frame kill row carries slope_before equal to slope_after (0.895). New on this frame: uniform-rule ROI, which the build did not publish (the family is board-only because Kalshi lists no SOG series).

Successor note: MOD-24 SOG-v5 is built and frozen with only an in-sample sanity pass (nhl-sog-v5/outputs/sanity_graded_rows.parquet). It is not graded here; its forward grade is pre-registered for Dec to Feb. SOG-v2 remains the model of record and is the graded artifact.

Verdict basis: paired gain interval excludes zero against the model, the bias bar fails, and median-book ROI is significantly negative. The low-weight blend uplift is real but does not rescue the standalone price grade.

## nhl_game_lines (MOD-NHL-GL-v1): DEAD-ON-PRICE

The full spec (Weibull Dixon-Coles plus M10 xG form) loses to the closing market on moneyline and totals by wide, significant margins, fails every Tier-2 game-line bar, and loses the definitionally clean cover subset as well. The build's kill is confirmed on the price frame. The one live finding inside the family is the ablation witness: the goals-engine team rates tie the closing market.

Population: 1,394 games, 2025-26 (1,312 regular season, 82 postseason), HF closing file fairs as consensus. Monthly checkpoints fit on games strictly before the prediction month. Totals exclude 77 pushes (n 1,317).

Full spec (xg_p columns), three sub-frames:

- Moneyline (y = home win incl. OT/SO): market LL 0.68078, model LL 0.69718, paired gain -0.01640 +/- 0.00415 (CI -0.02476 to -0.00835). ECE model 0.0750 vs the 0.022 game-line bar (fail), slope 0.425 (fail), bias +1.54pp (fail, bar 1.25pp). Blend negative at every weight (best w 0.15, gain -0.00108). Consensus-close ROI: 1,006 fires, -1.69% (CI -7.92% to +4.15%).
- Totals (y = final total ex-shootout over the closing line, pushes excluded): market LL 0.68944, model LL 0.78276, paired gain -0.09331 +/- 0.01213 (CI -0.11697 to -0.06909). ECE 0.1512, slope -0.023, bias +3.10pp. The M10 volume theta damage the build diagnosed is the whole story here. Consensus-close ROI: 1,183 fires, -2.65% (CI -8.04% to +2.82%).
- Spread cover: read with the definitional caveat below. On the 894 minus-1.5 rows, where the model column P(regulation margin at least 2) and the market closing cover fair share one definition, the full spec loses paired -0.01376 +/- 0.00686 (CI -0.02724 to -0.00063), slope 0.272, ECE 0.0701. Consensus-close ROI on that subset: 757 fires, +1.17% (CI -5.01% to +7.44%), unproven.

ROI basis for all three: the closing-odds file (nhl-closing-odds/nhl_2025_26_closing_odds.csv) carries only consensus fair odds; its close_fair_home_odds equals 1 / close_home_win_prob to rounding (verified, max relative difference 0.04 percent), and it carries no book-level odds. ROI therefore runs at the consensus close with best = med = that price, labeled consensus-close ROI. A row-level join of the odds file to the graded file on date plus probability plus total collides on 30 games, so the graded file's own consensus columns supply the prices.

Cover caveat, stated plainly: the build code defines the cover outcome as regulation margin at least 2 on every row, and the model cover column as that same probability, while the market cover column is the closing fair for the actual spread (minus 1.5 on 894 rows, plus 1.5 on 491, minus 2.5 on 9). On all 1,394 rows the paired cover comparison is definitional rather than a market test (the consensus scores ECE 0.183 against that outcome, which is the mismatch showing). The minus-1.5 subset above is the clean read, and the family verdict does not rest on the all-rows cover number (paired +0.10719, an artifact).

Reconciliation, including a column-identity correction: the build report's grade table identifies final_p as the final-score DC (no tau) variant and xg_p as the full spec, and the build kill ledger grades the full spec (baseline LL 0.6808, treatment LL 0.6972, paired SE 0.00410, slope 0.877 to 0.424). The lane brief named final_p as the full spec; both column sets were graded on all three sub-frames and both are reported in the results JSON. The frame reproduces the build on each: full-spec moneyline LL 0.697182, paired -0.016402, ECE 0.07503, slope 0.425, bias +1.54pp; final-score DC moneyline LL 0.693124, paired -0.012345 (build: 0.6931, -0.0123), totals LL 0.703548 (build table, final-score DC totals were not published separately; its moneyline row matches). The frame kill row carries slope_before equal to slope_after (0.425) because the graded file saves no raw probability column; the build's 0.877 slope_before is the closing market's own slope on the same rows.

Goals-engine baseline (reconciliation only, not the family model): moneyline paired gain -0.00044 (CI -0.00614 to +0.00502), totals paired gain -0.00347 (CI -0.01074 to +0.00380). It ties the market on both, exactly as the build reported (build: -0.0004 and -0.0035), and it carries the best ECE of anything in the family (0.0230 moneyline). Any future NHL game-line work starts from the engine rates, per the build's own conclusion.

Verdict basis: paired intervals exclude zero against the full spec on moneyline, totals, and the clean cover subset; every Tier-2 game-line bar fails; no blend weight helps. The build's kill is confirmed.

## nhl_points (MOD-NHL-PTS-v1, NHL-12): DEAD-ON-PRICE

On the priced slice the shipped model loses to the median-book consensus by a wide, significant paired margin, its slope compresses to 0.71, no blend weight in the frame band helps on points, and the uniform fire rule loses 6.6 percent at the only banked price (the median book) with an interval entirely below zero. The model is genuinely well calibrated on the full unpriced population; the failure is specific to the priced population, exactly as the build reported. The assists sub-panel is the one partial exception: its blend witness passes, though its own fire-rule ROI is also significantly negative.

Priced points slice (rebuilt join, 40,890 holdout lines: 38,698 at line 0.5 and 2,192 at line 1.5; the panel carries no 2.5 rung; fit window before 2024-10-01, fit_max_season 2023; consensus is the build's proportional devig of the median-book pair):

- Paired log loss: consensus 0.67112, model 0.68093, gain -0.00982 +/- 0.00078 (CI -0.01133 to -0.00827). The interval excludes zero against the model by a wide margin.
- Calibration on the slice: slope 0.706 (fail, band [0.85, 1.15]), bias -0.98pp (pass), ECE model 0.0225 (pass), ECE consensus 0.0096.
- Blend: frame logit blend is negative at every weight in [0.15, 0.40] (best w 0.15, gain -0.00013). The build's probability blend found c* = 0.04 with a negligible gain (LL 0.67110 vs 0.67112 at c*), failing its witness bar of c* at least 0.15 with P at least 0.90 (measured P 0.71).
- ROI under the uniform fire rule: the banked panel carries only median-book odds (med_over_dec and med_under_dec), so best = med = the median-book price. 16,432 fires, ROI -6.60% (CI -8.28% to -4.94%).
- Per strike: line 0.5 (n 38,698) paired gain -0.01009 (CI -0.01158 to -0.00855); line 1.5 (n 2,192) paired gain -0.00495 (CI -0.01209 to +0.00260). The headline strike is decisively negative; the thin 1.5 rung is negative on points with an interval crossing zero.

Assists sub-panel (43,346 joined lines, graded separately inside this section): paired gain -0.00609 +/- 0.00074 (CI -0.00755 to -0.00467) head-on, slope 0.740, bias -0.80pp, ECE 0.0221. But the blend passes here: frame logit blend best w 0.20, gain +0.00045 with lower bound +0.00015 above zero, matching the build's probability-blend witness (c* = 0.22, P = 1.000, LL at c* 0.62325 vs consensus 0.62368). Its fire-rule ROI at the median book is still significantly negative: 15,109 fires, -3.55% (CI -5.20% to -1.88%). Assists earns blend weight; it does not earn standalone fires.

Reconciliation: the rebuilt join lands on the build's exact counts and the frame reproduces its priced grade (model LL 0.680933 vs build 0.6809 and kill-row treatment 0.6809326; consensus LL 0.671115 vs 0.6711; slope 0.706; bias -0.98pp). Two stated differences. First, ECE: frame 0.0225 vs build 0.0232 on the points slice; the frame ECE uses 10 equal-frequency bins (the RES-07 convention) where the build's grade function bins differently, and both pass the 0.030 bar. Second, shipped-variant identity: the lane brief named the independence-calibrated columns as shipped, but the build report, metrics.json (shipped_variant: frailty), and the graded_rows ship-note column all say the frailty variant shipped. Both variants were graded on both panels and differ by 4e-6 of log loss on points and 8e-6 on assists, so the choice is immaterial; the headline uses the build's shipped frailty columns and the independence grades are in the results JSON. A POWER-devig sensitivity on the consensus changes the points paired gain from -0.00982 to -0.00990; nothing moves. The build's kill row is against a flat position-prior baseline (LL 0.70189, model improves on it by 0.0210 paired, per the build); the frame kill row is against consensus per lane conventions. Population accuracy from the build, unpriced: pooled log loss 0.3257, ECE 0.0042, slope 0.989, bias +0.42pp on 96,591 holdout skater-games.

Verdict basis: on the headline points market the paired interval excludes zero against the model, the ROI interval is entirely below zero, the slope bar fails, and no blend weight helps. The build's PARTIAL verdict rested on population calibration and the flat-prior improvement; on the price frame the family is dead, with assists blend weight the only surviving use.

## nhl_blocked_shots (MOD-NHL-BLK-v1, NHL-13): BLEND-ONLY

Head-on the shipped calibrated model trails consensus by a small, non-significant margin on the full priced frame, and its standalone calibration on the priced slice is poor (slope 0.56, ECE 0.041), so it cannot hold on price. But the blend evidence is real (the build's pre-registered witness passed at c* = 0.31, and the frame blend lower bound is above zero on the full frame), and executable ROI is unproven rather than negative. Blend-only.

Coverage, stated plainly: prices exist only for calendar 2026 (the BettingPros blocked-shots series has no usable pre-2026 content), so this priced population is a forward holdout, not an archive replay: 4,186 joined rows, et_date Jan 1 to Nov 14, 2026, spanning the 2025 season (2,810 rows, Jan to Apr) and the 2026 season (1,376 rows, Oct to Nov). Every row postdates the fit window (fit on dates before Oct 1, 2025; fit_max_season 2024). Lines are mostly 1.5 (3,562 rows), with 2.5 on 348, 0.5 on 271, and the integer 2.0 on 5.

Full frame (4,186 rows; p_model_cal shipped vs p_cons):

- Paired log loss: consensus 0.68947, model 0.69056, gain -0.00109 +/- 0.00263 (CI -0.00621 to +0.00406). A non-significant trail.
- Calibration: slope 0.557 (fail, band [0.85, 1.15]), bias +1.73pp (fail, bar 1.25pp), ECE model 0.0405 (fail, bar 0.030), ECE consensus 0.0323. The consensus itself slopes only 0.73 on the build's K>=3 subset, so part of the compression is a property of the book-selected priced slice, as the build noted; the model's share of it is still a bar failure.
- Blend: frame logit blend best w 0.40, gain +0.00252, lower bound +0.00046 above zero.
- ROI under the uniform fire rule, odds from the per-book file (best and median decimal per event, player, and line across real books, American converted, the Consensus pseudo-book excluded; all 4,186 rows matched): 2,125 fires, ROI at best price +2.29% (CI -2.31% to +6.75%), ROI at median book -0.87% (CI -5.34% to +3.45%). Both intervals cross zero: unproven.

Build population (K>=3 subset, 3,439 rows), for reconciliation: paired gain -0.00448 +/- 0.00275 (CI -0.00980 to +0.00092), model LL 0.69511, consensus LL 0.69063, slope 0.430, bias +1.34pp, ECE 0.0522. Frame logit blend at w 0.30 gains +0.00105 with lower bound -0.00051. ROI on the subset: 1,770 fires, best +0.70% (CI -4.31% to +5.36%), median -2.89% (CI -7.74% to +1.62%).

Reconciliation: on the K>=3 subset the frame reproduces the build's price grade digit for digit on log loss (model 0.695114042740865, consensus 0.6906341559820159) and to rounding on slope and bias; ECE differs at the third decimal (0.0522 vs 0.0519, binning). The headline population difference is the K>=3 restriction: on the full frame the paired gap narrows because the thinner-panel rows carry a weaker consensus. The build's blend witness was probability-space: c* = 0.31, P(c* > 0) = 0.992, log loss at c* 0.68958 vs consensus 0.69063, passing its bar (c* at least 0.15, P at least 0.90); the frame's logit blend point gain at the same weight is identical (+0.00105) but its lower bound sits just below zero on K>=3 and just above zero on the full frame, so the blend pass is real but marginal under either reading. The build's kill row is against the flat prior (LL 0.83060; the model improves on it by 0.1355 paired); the frame kill row is against consensus per lane conventions. Population accuracy from the build, unpriced: pooled calibrated log loss 0.4287, slope 0.991, ECE 0.0160 on 53,617 holdout skater-games. New on this frame: uniform-rule ROI, which the build did not publish.

Verdict basis: blend uplift exists (build witness passed; frame lower bound above zero on the full frame) and ROI is unproven with intervals crossing zero in both directions, while the paired trail is not significant. Standalone Tier-2 bars fail on the priced slice, which caps the family at blend-only.
