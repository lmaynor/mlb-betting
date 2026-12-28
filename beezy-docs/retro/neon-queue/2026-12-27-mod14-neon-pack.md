# Neon consult pack: MOD-14 mod-stl-v1 (NBA steals), PARTIAL grade of Dec 2, 2026, design review owed before the row can close

Date: Dec 27, 2026. Registry: MOD-14 mod-stl-v1 (MOD-STL-v1); the checker lists it OWED-BOTH (comb and Neon ruling both missing; FRAMEWORK-BACKFILL-2026-12-18.md). Related IDs as the registry names them: MOD-28 (mod-stl-v2, the refit of MOD-14), MOD-49 (nba-steals-thick, the "thick" steals build awaiting heavy phase and Neon review), MOD-15 (mod-blk-v1), MOD-16 (mod-tov-v1; its report names MOD-STL-v1 as a consumer of turnover context), MOD-04 cluster (a) (steals/blocks shadow cluster), OPS-46 (family shadow desk, and the pregame generator its row describes), RUL-20261201-B-per-market-refit-program (Market 6 design and bars, Amendment 1), RUL-20261201-models-wiring-calibration (3-tier ladder). Source documents on git: beezy-ops/mod-stl-v1/BUILD-REPORT.md, beezy-ops/mod-stl-v1/outputs/metrics.json, fitted_params.json, kill_ledger_row.json, beezy-ops/mod-stl-v2/BUILD-REPORT.md, beezy-ops/WAVE-4-COMPLETION-2026-12-02.md, beezy-ops/backtest-program/BACKTEST-REPORT.md.

Decision this unblocks: the Neon design review pass the framework gate wants for MOD-14 (gate: comb or skip note, Neon ruling file, build/grade report, registry row; FRAMEWORK-BACKFILL-2026-12-18.md). Concretely: whether MOD-14's PARTIAL grade of Dec 2 is recorded as a final row result (with MOD-28 carrying the repaired model), or whether anything about MOD-14's design is still open. Nothing is built, served, or weighted on the strength of this pack, and nothing places money.

READ FIRST, before submitting (what contradicts the item text or the row):

1. **Skip question first (Question 1).** MOD-14 is a built-and-graded model row whose two failed bars were repaired by a successor row (MOD-28) the next day, on the same holdout and the same bars, and the registry grades MOD-28 PASS on all five. The MOD-14 row does not name MOD-28, and the framework checker counts MOD-14 and MOD-28 as separate OWED-BOTH rows. It is therefore unclear what, if anything, a design ruling on MOD-14 alone would decide. I did not judge this a clean skip case because two design questions on the record (the bias bar definition, Question 2, and whether the Market 6 dispersion floor stands, Question 4) are about MOD-14's own build. I put the skip question first as the brief instructs for unsure cases; Iggy and Luc decide.
2. **The direction of the bias failure is written wrongly in MOD-14's own BUILD-REPORT.** MOD-14's report calls the -1.65pp bias the model "overpredicting steal overs" (hot). MOD-28's BUILD-REPORT states that in the shared grading code bias is mean predicted minus realized, so a negative value means the model ran COLD (over-probabilities about 1.65pp below realized rates), and that v1's prose had the direction word wrong. The MOD-14 registry row says only "bias FAIL (-1.65pp ...)" with no direction, so the row is unaffected; the BUILD-REPORT text on git is. The numbers are not affected.
3. **The bias bar is written two ways in the sources.** RUL-20261201-B Market 6 writes the calibration bars as b_cal in [0.85, 1.15] "and |a| < 0.05 (level bias < 1.25pp at p = 0.50)" (a = the intercept of logit(y) = a + b logit(p)). The build graded bias as the pooled mean of (p - y), in percentage points, against 1.25pp. The two measure different things. metrics.json records the logistic intercept for the shipped variant: pooled a = 0.0898 (per line 0.0803 at 0.5, 0.0354 at 1.5, 0.1029 at 2.5). I record the numbers; I do not say which reading the ruling meant. See Question 2. (The standing Tier-2 bar in RUL-20261201-models-wiring-calibration is a third form: "absolute level bias <= 1.5pp (|mean(p_model) - mean(y)| <= 0.015)".)
4. **The row's Dec 15 liquidity gate has come and gone and nothing on git records its read.** The row says the Dec 15 liquidity gate "still applies"; today is Dec 27. No liquidity read for steals is on git (the only liquidity artifact is beezy-ops/kalshi-liquidity-probe-2026-11-22.md). Whether the gate read happened, and what it said, is on the VM or in Luc's possession, and I do not have it.
5. **Serving table versus the later "promoted" language.** MOD-28's registry row says MOD-28 is "Promoted to a full Tier-2 blend component at ~c* weight" and also "Nothing served or wired". The repo's blend table (ev/daily_projections.py, BLEND_C_BY_SPORT_STAT, this branch) reads `"steals": 0.00` for NBA, and its comment lists steals among the "UNFITTED" markets set to 0.00. The OPS-46 row says steals runs in SHADOW only, with no order path. I did not check Cloud Run, so what is deployed is unknown to me. Not a contradiction in MOD-14 itself, but a reader of "blend witness c* = 0.26" should not assume any weight is live.
6. **Evidence for the Dec 15 gate, shadow slates and CLV for steals is not on git** (see "What lives off git"). No forward, live, or realized number for this family is in this pack. Every grade below is a historical holdout (backtest) on the banked BettingPros panel and DUCK-02 outcomes; none is live or realized.

## Fact 0: the row, quoted verbatim from the registry (beezy-docs/WORKSTREAMS.md line 558, base beezy-ops/sonnet-registry-refresh)

The row's own status and bar text (the row has no separate bar column; the bars are inside the status cell):

> STATUS CELL: "BUILT + GRADED Dec 2, 2026 (wave 4): PARTIAL (3 of 5 bars). Holdout >= 2024-10-01, exp. minutes >= 20 (n = 34,035 player-games; 17,969 K>=3 priced lines): ECE 0.0165 PASS, slope 0.980 PASS, blend witness c* = 0.26 with P = 1.000 PASS (blend LL 0.67065 beats consensus 0.67164); bias FAIL (-1.65pp vs 1.25pp cap, stable era level drift in both holdout seasons, present in the raw model so not a calibration artifact); dispersion audit FAIL (IQR at L=0.5 = 0.134 vs 0.14 floor). Fitted s = 0.50, base alpha 0.025 measured on the fit window (the ruling's 0.14 guess rejected by 82 fit-LL points); leak-safe opponent-TOV context adopted (gamma = 0.76, paired win at every line). Kill ledger: flat-prior baseline LL 0.70414, treatment 0.67930, paired SE 0.00151, priced slope 0.439 to 0.717. Declared deviation: bad-pass/lost-ball channel split not built (PBP text attribution is clean but PBP ESPN ids have zero overlap with duck02 ids and priors_v2 carries no channel split; a name bridge is the named first upgrade). Shadow as blend witness only; Dec 15 liquidity gate still applies. Nothing served or wired"

> ARTIFACT CELL: "mod-stl-v1/BUILD-REPORT.md; mod-stl-v1/outputs/kill_ledger_row.json"

The row carries several bars, listed in the status cell as five checks. As the build report (beezy-ops/mod-stl-v1/BUILD-REPORT.md) states them, with the threshold it graded each against (these come from RUL-20261201-B Market 6 and Amendment 1; the row itself states only the two failing thresholds and the passing values):

| Bar | Threshold as the build report states it | Source of the threshold |
|---|---|---|
| ECE (pooled population) | < 0.028 | Market 6 holdout bars |
| Calibration slope (pooled) | [0.85, 1.15] | Market 6 and Amendment 1 |
| Bias (pooled population) | under 1.25pp absolute (row: "1.25pp cap") | Market 6 (written there as "|a| < 0.05 (level bias < 1.25pp at p = 0.50)") |
| Dispersion audit IQR(p at L = 0.5) | at least 0.14 (row: "0.14 floor") | Market 6 "Feature Dispersion Audit", Amendment 1 "Minimum Predictive Dispersion Bar" |
| Blend witness | c* at least 0.15, P(c* > 0) at least 0.90, n at least 600 | Market 6 |

Which bar governs is a question (Question 2): three forms of the bias bar exist (1.25pp mean bias in the build; |a| < 0.05 in Market 6's text; <= 1.5pp mean bias in the Tier-2 ladder).

## Fact 1: landed evidence (from git; every number is a historical holdout, not live and not realized)

Holdout rule: games on or after 2024-10-01, expected minutes >= 20; n = 34,035 player-games (population frame, lines 0.5, 1.5, 2.5; 102,105 pooled rows). Fit window: games before 2024-10-01 (max 2024-06-17), 55,665 fit rows with exposure > 0. Outcomes from DUCK-02 only. (beezy-ops/mod-stl-v1/BUILD-REPORT.md and outputs/metrics.json.)

**Population grade, shipped variant (opponent-context model with its own Beta calibration):**

| Line | Base rate | Log loss | Slope | ECE | Bias (mean p minus mean y) |
|---|---|---|---|---|---|
| 0.5 | 58.5% | 0.6600 | 1.029 | 0.0205 | -2.05pp |
| 1.5 | 25.2% | 0.5451 | 0.937 | 0.0187 | -1.87pp |
| 2.5 | 8.7% | 0.2821 | 0.984 | 0.0103 | -1.03pp |
| pooled | 30.8% | 0.4957 | 0.980 | 0.0165 | -1.65pp |

Raw (uncalibrated) pooled: log loss 0.4961, slope 0.982, ECE 0.0131, bias -1.31pp. Bias by season, shipped: -1.60pp (2024-25), -1.70pp (2025-26). Count dispersion kappa 1.102 (realized variance about 10% above fitted NegBin variance; not a bar). Dispersion IQR at line 0.5: 0.136 raw, 0.132 main calibrated, 0.134 shipped; "No variant clears 0.14."

**Price grade (priced holdout rows; join 67,259 of 67,718 eligible, 99.3%, every one at date shift 0; every joined row outcome-validated):**

| Set | Model (calibrated) | Consensus | Flat prior |
|---|---|---|---|
| All lines, n = 37,410 | LL 0.6772 | LL 0.6714 | LL 0.6964 |
| K>=3 only, n = 17,969 | LL 0.6793, slope 0.717, ECE 0.0352, bias -3.33pp | LL 0.6716, slope 0.942, ECE 0.0185, bias +1.85pp | LL 0.7041, slope 0.439 |

The model does not beat consensus standalone on priced rows (the report says so). The priced slice slope (0.717) is far below the population slope (0.980); the report attributes this to book-selected rows and says anyone quoting the population slope for priced use "would be overstating the model".

**Blend witness (K>=3 priced holdout, n = 17,969):** p(c) = (1 - c) x consensus + c x model. c* = 0.26, bootstrap mean 0.259, P(c* > 0) = 1.000 (B = 1,000 game-cluster resamples). Log loss at c* 0.67065, consensus alone 0.67164, model alone 0.67930.

**Kill-ledger row (outputs/kill_ledger_row.json):** slot steals, baseline LL 0.70414 (flat-prior artifact), treatment LL 0.67930, paired SE 0.00151, slope before 0.439, slope after 0.717, verdict PARTIAL. Paired improvement over the flat prior: 0.0248 +/- 0.0015 log loss per row.

**Fit facts:** r_pop = 1.1015 steals per 36 (fit window); spread shrink s = 0.500 (five out-of-fold refits 0.495 to 0.515); base alpha 0.025 measured, mean alpha_eff on holdout 0.061. The ruling's 0.14 dispersion prior was rejected by the fit likelihood: fit log likelihood at alpha 0.14 is 82 points worse than at 0.025 (profile: -57,190.8 at 0.025 versus -57,273.2 at 0.14, from fitted_params.json). Opponent-turnover context adopted on the pre-set rule (paired win beyond 1.96 SE): gamma = 0.76 (fit log-likelihood gain +39.6; refits 0.74 to 0.82); holdout paired -0.00055 +/- 0.00013 pooled (-0.00042 +/- 0.00016 at line 0.5).

**Declared deviations (BUILD-REPORT):** (1) the bad-pass / lost-ball channel split Market 6 specified was NOT built: in the 2024 PBP file bad-pass steals (12,276) plus lost-ball steals (7,273) sum exactly to all steal events (19,549), but the PBP files use ESPN athlete and game ids, DUCK-02 uses NBA person_id and game_id, and the two id spaces have zero overlap, and priors_v2 carries no channel split. The name-based bridge is "the named first upgrade". (2) The target is priced per 36 through the T2 minutes mixture rather than per 100 opponent possessions; opponent context enters through the adopted turnover multiplier. (3) Foul throttling enters through the T2 foul branch, not a separate per-36 foul-rate multiplier.

**Process record (BUILD-REPORT):** the first run graded the opponent-context variant with the main model's calibration; caught on review before reporting; rerun with per-variant out-of-fold calibration. The correction moved shipped pooled bias from -1.28pp to -1.65pp (against the model). The bias bar fails under either accounting.

**Variants and looks, for multiplicity (all from the build report and metrics.json):** two model variants (main, opponent-context) each with their own Beta calibration, plus the raw form, so three probability forms graded for the dispersion IQR; one pre-set ablation rule (opponent turnover, adopted on first test); alpha profiled at nine values (0.005 to 0.3); five out-of-fold folds. The thresholds were set by the ruling before the build (not chosen after the results). The holdout was graded once for MOD-14, but MOD-28 then regraded the same holdout rule (a second look, with both repairs chosen after v1's two failures were seen; see Fact 3).

**Independent re-grade on the priced frame (beezy-ops/backtest-program/BACKTEST-REPORT.md, MOD-14 section, verdict BLEND-ONLY):** n = 37,386 priced holdout rows (seasons 2024 and 2025, pushes excluded). Model LL 0.67743 vs consensus 0.67142, paired gain -0.00601 +/- 0.00098 (95% CI -0.00790 to -0.00400). Priced-frame ECE 0.0315 (bar < 0.030, "a marginal miss"), slope 0.737 (bar [0.85, 1.15], fail), bias -2.90pp (bar under 1.25pp, fail). Blend: best w = 0.30, gain +0.00175, 95% CI +0.00117 to +0.00233. ROI (all rows carry book odds): 21,063 fires, best-price ROI +2.67% (95% CI +1.28% to +4.13%), median-book ROI -0.74% (95% CI -2.08% to +0.67%). The parent verified NBA steals by independent recomputation from raw banked rows (n 37,386, gain -0.006008, SE 0.000981), per the OPS-39 row. CLV is forward-only for this family: none is recorded. These are backtest (holdout, paper) numbers, not live or realized. The ROI figure is a uniform-fire-rule ROI at historical closing quotes, not a placed-bet result.

## Fact 2: what the successor row recorded (MOD-28 mod-stl-v2, Dec 3, 2026; a different registry row, quoted here because it decides what is left open on MOD-14)

From beezy-ops/mod-stl-v2/BUILD-REPORT.md and the MOD-28 row: refit "aimed at its two failed bars, same holdout rule and same five bars, nothing else moved". Graded population 38,022 player-games (v1's rule extended by 3,987 qualifying 2026-27 player-games after the OPS-40 trunk extension); v1's form reproduced in-run on the identical rows (bias -1.64pp vs published -1.65pp, IQR 0.1342 vs 0.134). Repair 1 (bias): a causal walk-forward level recalibration, one logit intercept per line per calendar-month block fit on strictly prior holdout games only, shrunk n/(n+2000), clipped [-0.6, 0.6], first block 0 by construction. Repair 2 (dispersion): per-player spread shrink s_i = s_max x n_prior / (n_prior + k) with (s_max, k, alpha) = (0.65, 10, 0.025). Results, MOD-28: ECE 0.0040, slope 0.973, bias -0.06pp, IQR 0.1428, blend c* = 0.28 (P = 1.000, n = 17,969), "PASS, all five bars". The static form (without the walk-forward intercept) reads bias -1.39pp (FAIL) and IQR 0.1447; the report states the bias pass "belongs to the causal layer and is disclosed as such", and that neither repair alone passes both bars. The v2 priced K>=3 slice still reads slope 0.731, bias -1.08pp, LL 0.6769 vs consensus 0.6716: "does not beat consensus standalone". For the MOD-14 row the point is: MOD-14's named upgrade 1 ("roll the fit window forward") was implemented by MOD-28 not as a refit but as an in-holdout causal intercept layer; MOD-14's named upgrade 2 (channel split) was not implemented by MOD-28.

## Fact 3: what is not on git for this family

- Dec 15 liquidity gate read (Kalshi bid-ask plus fee drag on steals versus 65% of model median edge, per Market 6), any shadow-slate, CLV, or forward-bank record for steals from the OPS-46 family shadow or the pregame generator (the OPS-46 row says steals emitted 32 probability rows on Dec 3 and that the shadow had zero decision rows before the generator existed). These are on the VM; I have not seen them.
- The graded parquet files named in the BUILD-REPORT (graded_rows.parquet, joined_priced_rows.parquet, build2.log): the outputs directory on git holds metrics.json, fitted_params.json, kill_ledger_row.json only.
- check_framework.py, the VM copies, and MOD-49's heavy-phase fit and grade (the MOD-49 row says the heavy phase was held on the memory gate on Dec 11 and records no grade).

## Fact 4: the comb (beezy-ops/sonnet-comb-mod14, beezy-docs/research_notes/mod14-comb/REPORT.md; combed Dec 27, 2026, read-only public inspection, nothing cloned or run, no owner contacted)

Contradictions with the row: none found. Verdict: "Pass on adoption; three small borrows (one construction, one measurement, one process)." Public steals-specific work is nearly nonexistent; no public repo found publishes a steals probability graded against the de-vigged market with calibration, slope and a blend test. Every outside number below is a README or file-comment claim by that repo, not reproduced by the comb and not verified by me.

Borrow list, each with its settling test:

1. **Role-tier shrinkage of the per-minute steals rate, shrinkage constant fit by CRPS (sportsdataverse-py, MIT; reimplementation, not copy).** Pool a player's per-minute rate with the pooled rate of his minutes-and-role tier with k pseudo-minutes fit once on a fit window, scored once on a held-out window with a keep rule written before the run. The source's steals k is 320 pseudo-minutes (a prior to bracket, not a value to adopt). Settling test: on the row's holdout (>= 2024-10-01, expected minutes >= 20) compute paired delta log loss and delta CRPS against MOD-14's current rate prior on the K>=3 priced lines, game-day clustered bootstrap interval excluding zero, plus the effect on the bias and dispersion audits. The comb states in advance that the source reports the gain concentrated in a player's first 10 games and about zero after 30, so a null is the likely result, and that heavier shrinkage compresses probability spread and can only make the failed dispersion audit worse; "do not count a log-loss win as a fix for that bar".
2. **Run the source's dispersion statistic on our bank (a measurement, not a model).** Median single-game variance-to-mean ratio over rotation player-seasons (>= 15 games, >= 15 minutes per game); the source's steals value is 1.057 (blocks 1.039, turnovers 1.037) on 704 player-seasons. Settling test: compute the same statistic on the fit window. If ours lands near 1.06 it corroborates the measured base alpha and the near-Poisson reading; if materially different, find out why before the next grading. One query; no model change.
3. **Held-out protocol (sportsdataverse-py, Overlay, seantanger; process).** Keep rule written before the held-out run; standard errors clustered by game day and separately by player; and Overlay's requirement of at least 15 distinct days alongside n when the shadow witness is judged at the Dec 15 gate. Settling test: process only; the next kept MOD-14 change ships with both clustered intervals and the pre-written keep rule.

Considered and not borrowed: the recent-window mixture (gains on points, rebounds, assists only), on/off lineup layers (untested for steals in any repo seen), temperature calibration (MOD-14 already passes ECE and slope). Two candidate repos had no README through the helper and were judged from description and tree only. No borrow needs an owner's permission. The comb found "no outside lever for the bias or dispersion failures".

## Questions for Neon

The smallest set whose answers would settle the row's next step. Each carries the evidence needed to answer it from this pack alone.

**1. Skip or rule.** Does MOD-14 need a design ruling at all, or can the framework gate be closed by an explicit skip/supersession note that points at MOD-28 (the same-holdout, same-bars refit graded PASS) and MOD-49 (the thick steals build, awaiting heavy phase and its own Neon review)? Evidence: Fact 0 (PARTIAL, 3 of 5), Fact 2 (MOD-28 PASS on all five, but its bias pass belongs to an in-holdout causal layer; priced K>=3 slope still 0.731; "does not beat consensus standalone"), the MOD-14 row's own disposition ("Shadow as blend witness only ... Nothing served or wired"), and READ FIRST item 5 (the repo table carries steals at 0.00). If a ruling is wanted, it should say which artifact the row cites as the reviewed design: MOD-14's build, MOD-28's, or neither (MOD-49 only).

**2. Which bar governs, and how is "bias" measured.** The failed bias bar is the one that stands between MOD-14 and a standalone-quality grade. Three forms exist: (a) the build's pooled mean (p minus y) under 1.25pp absolute, graded -1.65pp (FAIL); (b) Market 6's text "|a| < 0.05 (level bias < 1.25pp at p = 0.50)" with a the intercept of the logistic recalibration, recorded as 0.0898 pooled and 0.0803 at line 0.5 for the shipped variant; (c) the Tier-2 ladder's "|mean(p_model) - mean(y)| <= 0.015", under which -1.65pp also exceeds the cap (by 0.15pp). Also the bar family: Market 6 (ECE < 0.028, slope [0.85, 1.15], bias 1.25pp, IQR >= 0.14, c* >= 0.15) versus the standing Tier-2 ladder (n >= 2,000 graded lines, slope [0.80, 1.15], bias <= 1.5pp, a blend weight w in [0.15, 0.40] with bootstrap lower bound > 0, 7 verified shadow slates with mean CLV >= +1.5c). Which set governs MOD-14's grade, and is bias measured as mean (p - y) or as the intercept? Evidence: Fact 0 table, Fact 1 per-line biases and intercepts, READ FIRST item 3. The blend-witness lower bound for the Tier-2 form is on the priced frame: best w = 0.30, gain +0.00175 with 95% CI +0.00117 to +0.00233 (BACKTEST-REPORT); no forward slates are on git.

**3. Is the 2024-10-01 holdout spent, and what multiplicity applies.** MOD-14 graded the holdout once; MOD-28 then graded the same holdout rule after choosing both repairs from MOD-14's two failures (a second look; the number of grid points MOD-28 tried for (s_max, k, alpha) is not stated in the sources I read, and MOD-28's own row says "nested constant shrink ... lost by 12.7 fit-LL points"). MOD-49 deliberately uses a different frozen window (2026-02-01 to 2026-04-13) so that "the holdout measures the model". Does the 2024-10-01 window stay usable as a witness for steals, or is it treated as developed-on for this family? What penalty (if any) applies to MOD-14's blend-witness result (c* = 0.26, P = 1.000, n = 17,969), given its variant count is small (three probability forms, one ablation adopted on a pre-set rule) and the thresholds were fixed by the ruling before the build? Evidence: Fact 1 ("Variants and looks"), Fact 2, the MOD-49 row (registry line 595: frozen holdout 2026-02-01 to 2026-04-13, graded once, incumbent reproduced as paired control; heavy phase held, no grade) and Fact 3. No sealed vault is involved: no MOD-14 holdout was sealed; the question is whether it should now be.

**4. Does the dispersion floor stand as a hard bar.** The IQR floor (0.14) was set by Amendment 1 so "a flat prior can never masquerade as a 1.07 slope again". MOD-14 missed it by 0.006 (0.134), and no variant (raw 0.136, main calibrated 0.132, shipped 0.134) cleared it. The same build measured base alpha at 0.025 and rejected the ruling's 0.14 dispersion guess by 82 fit-log-likelihood points; the likelihood chose a heavy spread shrink (s = 0.50, five folds 0.495 to 0.515), which compresses probability spread. The comb reports an outside claim that steals are near-Poisson with the largest per-player shrinkage of nine stats (not reproduced here; borrow 2 would measure it on our bank). MOD-28 later cleared the floor by 0.0028 (0.1428) using a per-player evidence-weighted shrink. Should a miss of 0.006 on a floor that the ruling's own design inputs (the alpha guess) were wrong about be recorded as a FAIL on the row (as the row does), as a design-input correction, or left as is? Evidence: Fact 1 (fit facts), Fact 2 (IQR 0.1447 static, 0.1428 shipped), Fact 4 borrows 1 and 2 (the comb cautions that heavier shrinkage can only worsen this bar).

**5. The channel split, the declared deviation.** Market 6 specified decomposing steals into bad-pass and lost-ball channels; the build did not, because the PBP id space (ESPN) and the outcome id space (NBA person_id) share zero overlap and priors_v2 has no channel split. Is the deviation accepted as recorded (total-rate model, split deferred to a bridge), or does it keep the row open until a name bridge exists? Evidence: Fact 1 (declared deviations: 12,276 + 7,273 = 19,549 in the 2024 file; zero id overlap), Fact 2 (MOD-28 does not add the split), the report's "named first upgrade" order (roll the fit window forward, then the bridge).

## Landed-grade table: filled from git (historical holdout; the forward / live / realized columns are blank because those numbers are not on git)

| Row id | Holdout n (player-games) | Pooled LL | Slope | ECE | Bias | IQR at 0.5 | K>=3 priced n | K>=3 model LL | K>=3 consensus LL | Blend c* | P(c*>0) | Blend LL |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| MOD-14 (shipped) | 34,035 | 0.4957 | 0.980 | 0.0165 | -1.65pp | 0.134 | 17,969 | 0.6793 | 0.6716 | 0.26 | 1.000 | 0.67065 |

Forward record (Dec 15 liquidity read, shadow slates, CLV, any realized fills) for steals, to fill from the VM only after Neon names the bar:

| Slates banked | Rows emitted | Fee drag vs 65% of median edge | Mean CLV (cents) | Ladder tier reached |
|---|---|---|---|---|
| | | | | |

Blank because no forward steals record is on git (Fact 3).

## What is NOT being asked

- No serving change, weight change, flag change, deploy, scheduler change, or arming of any steals path. The repo table's steals = 0.00 and the shadow-only disposition stay as they are until Neon and Luc act.
- No authorization of a new build (MOD-49's heavy phase and its Neon review are its own row) and no spend, no order.
- No re-grade of MOD-14, MOD-28 or the priced frame; the numbers above are on git and are not asked to be redone.
- No ruling requested on the Dec 15 liquidity gate itself (its read is not on git).
- No adoption of any comb borrow; the settling tests are for the row's next change, if there is one.

## What I did not check

- Everything on the VM and desktop: the graded parquets and logs, the Dec 15 liquidity read, shadow-slate or CLV records, the OPS-46 shadow outputs after Dec 3, MOD-49's heavy phase, check_framework.py.
- Whether the repo table's steals = 0.00 matches what is deployed on Cloud Run, and whether any steals weight changed after the base commit of this branch.
- MOD-28's full grid size and its fit logs; I read its BUILD-REPORT, metrics.json and registry row only.
- Whether the Dec 2 grade was re-confirmed after the Dec 3 trunk extension other than through MOD-28's in-run reproduction of v1 (bias -1.64pp vs -1.65pp, IQR 0.1342 vs 0.134); I did not re-run anything.
- Any of the comb's outside claims (sportsdataverse-py variance ratio 1.057 and k = 320; Sports-EV-Bot steals R^2 0.021, a different feature set and window); they are outside claims, unverified by me.
- The PR bodies and the source code beyond build.py's grading helpers (I read the recal and grade_block functions to confirm that the recorded "intercept" is the logistic recalibration intercept).
- I changed nothing in WORKSTREAMS.md and wrote no code; this file is the only change.
