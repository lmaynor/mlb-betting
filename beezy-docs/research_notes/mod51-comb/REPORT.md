# Comb report, MOD-51 (nfl-attd-wrte-ab): public NFL anytime-touchdown models, graded as borrow candidates

Combed 2026-12-27 by a Sonnet comb worker (wave 2, item 7). Read-only public inspection through the shared throttled GitHub helper; nothing cloned, nothing run, no owner contacted. The query record and every repo seen are in `INVENTORY.md` next to this report. The registry note for this comb is owed in `beezy-docs/WORKSTREAMS.md` (not edited here, by instruction).

## Contradictions with the row

None found. The row (MOD-51, A/B graded Dec 11-12, both arms fail the dev gate, 2026 holdout sealed) says Arm A fails on ECE (0.0310) and Arm B on slope (1.303), both with no blend gain over the de-vigged market, and that the named refinements are an Arm A Platt family and Arm B Phase-2 spine items. Nothing public contradicts that. One public pattern lines up with the slope finding (borrow B3).

## Plain language first

MOD-51 predicts whether a wide receiver or tight end scores an anytime touchdown, and is graded on log loss against the de-vigged market, with calibration slope and ECE gates on the 2024 dev fold and a 2,500-row claim floor on 2026. Neither arm clears. The comb asked: does any public repo model anytime TD and report how strong it is, honestly, in a way that could inform the named refinements?

I ran 14 repo searches and 1 code search that returned results (3 further code searches were refused by GitHub with HTTP 429 and not retried, see "What I did not check"). The NFL anytime-TD field on GitHub is thin and almost entirely hobby or one-person product repos with 0 to 1 stars. I inspected 10 repos in depth (README, tree, named evaluation files) and read README-level metadata on 7 more.

**Headline verdict: pass on adoption, small borrow list of ideas and tests, nothing that beats what we run.** No public repo publishes an anytime-TD model graded against a de-vigged market with an interval; the closest are one repo that compares to a third-party projection feed (not a market price), one that has a market-check script but no published result, and one that grades game lines (not TD props) against the no-vig close. Every model that reports a skill number either trains on market-derived inputs (implied team total, spread, total line), which makes it incompatible as a model under our doctrine, or is unlicensed or all-rights-reserved (ideas only). The value is three construction observations that corroborate our own findings, one witness-shape test, and an evaluation-rule borrow. All are reimplementations, with settling tests on our banks. The effect sizes the public repos report (0.0003 to 0.001 log loss) are an order of magnitude smaller than our dev-fold interval width (about +/-0.003 on blend gain), so most of the public gains cannot be settled on our bank at all; that is itself a finding.

Comparability warning for every number below: public repos grade pooled populations (QB, RB, WR, TE, mostly every player with usage, not only players with a posted anytime line). Our de-vig market log loss on lined WR/TE rows is 0.364 (2025, per the row); their pooled model log losses of 0.41 to 0.48 are on a different, much lower-rate population and must not be compared to it. All repo numbers here are the repos' own README or JSON claims; I ran nothing.

## Per-repo grades (inspected in depth)

### 1. anthonygombos7-stack/NFL-TD-Model ("NFL TD PowerScore"), created 2026-12-03, pushed 2026-12-28 per API, 0 stars

- **Construction (README claim).** Closest public relative of our spine: per-carry and per-target expected TD valued by league TD rate from the field position (a carry from the 2 scores about half the time), recency weighted; player share of team xTD times team touchdown expectation; red-zone, inside-5, end-zone-target, snap-share features; QB rushing terms; teammate-out reallocation learned from injury reports since 2012; weather; opponent allowance. Final model is a 50/50 average of a logistic and a monotone-constrained boosted tree.
- **Evaluation.** Walk-forward by season from 2016 (each season predicted by a model trained only on earlier seasons); 56,738 rows; model_report.json (read) lists 10 variants with log loss and Brier. Blend log loss 0.47627, Brier 0.15291; baselines are "position average" 0.5115 and "player's own recent TD rate" 0.5164 (weak baselines). By season log loss ranges 0.454 to 0.507 (2025: 0.4701, 2026 partial: 0.4711). By position (read): QB 0.370, RB 0.516, WR 0.493, TE 0.450. Calibration table by band is published and is good in the middle, with the top bins under-forecast (25-30% predicted 0.274 vs actual 0.294; 50-60% predicted 0.541 vs actual 0.586).
- **Experiments log (research/experiments.md, read).** A dated table of every idea with before and after log loss and a decision. This is good discipline and the nulls are valuable (see borrow list).
- **Flags.**
  - Doctrine: **the team expectation comes from Vegas implied points (spread and total), and nflverse lines are training inputs.** Incompatible as a model under our doctrine (MOD-45 replaced the comb repo's Vegas-implied team total by design). Their repeated "Vegas already prices it" rejections are therefore not evidence about a market-free spine.
  - Selection on the evaluation: the shipped version is the lowest log loss of 10 variants scored on the same 2016-2026 walk-forward (spreads of about 0.001 to 0.003 between variants); the experiments log picks winners on that same walk-forward with no separate holdout. Mild, but the 0.0003 shipped gains are within that selection noise.
  - Market comparison: not published. `research/market_check.py` (read) would compute model vs no-vig market log loss and a leave-one-week-out logit stack on a price archive, but the archive is stated to need "~4 weeks" and no result is committed. Treat as unmeasured.
  - Bet-selection claims (Dec 15 note: 25% bar "ROI +25-44%") rest on "estimated FanDuel prices" replays and the repo's own admission that 25%+ logged plays beat the close only 5 of 23. ROI is not graded here.
- **Activity:** created three weeks ago, hourly automated commits (data/track.json). Active.
- **License:** the API says NOASSERTION; the LICENSE file (read) is "All rights reserved ... proprietary. No license is granted to copy, modify, distribute." Ideas only; no code, no data.
- **Grade: best of the field on honesty and closest in construction; not a borrow of code; ideas B3, B5, negatives.**

### 2. davionboose23-crypto/endzone ("ENDZONE", anytime TD research model, v4.2.x), created 2026-10-15, pushed 2026-12-28, 0 stars, no license

- **Evaluation (README claims).** Strongest evaluation discipline in the field: point-in-time reconstruction, walk-forward by week with whole games kept together, **95% game-level paired bootstrap on both Brier and log loss**, and a written adoption rule (a candidate ships only if both Brier and log loss improve with intervals excluding zero on both held-out sets, and each knob's value is picked on earlier seasons only, then scored on the later season). Reports its own nulls: version 4.2.1 (seven candidate knobs) and 4.2.2 (data-fit safety caps) both rejected under the rule; "the model does not measurably beat Sleeper" (the third-party published projection it also blends).
- **Numbers (claims).** 2025 wk1-18 n=5,950: Brier 0.1312, log loss 0.4149 (4.2); 2026 wk1-5 n=1,779: Brier 0.1301, LL 0.4209. Rows are only players with a published Sleeper projection (a selected subpopulation, not all lined players).
- **Useful findings (claims).** The fixed team TD budget (implied x 0.7 / 6.9) ran about 0.15 TD per team-game low, about 0.4 low at 25+ implied points; replaced with a least-squares fit a + b x implied points (b about 0.15 per point) on earlier team-games. Safety caps touched about 9% of rows but half of the 25%+ bin, forecasting 0.37-0.39 against a 0.43-0.46 hit rate.
- **Flags.** Doctrine: team budget uses market implied points and the engine blends Sleeper published projections (`pubTdBlend`). Incompatible as a model. The wins it reports (tiny deltas, bootstrapped, mostly nulls) are exactly what you would expect from a mature, well-fit baseline.
- **License:** none (default copyright). Ideas only.
- **Grade: best evaluation process in the field; process borrow B4 and observation B3.**

### 3. CHZN1/nfl-anytime-td-model, created 2026-09-10, last push 2026-10-03, 0 stars, MIT

- 30 prior-game features (shift(1) leakage control, per-game PBP rolled as-of-week), train 2021-2023, select on 2024, score 2025 once; Random Forest chosen on 2024; ROC-AUC 0.6876 and PR-AUC 0.3706 on 2025 (README claim). A leakage audit is described. 2026 predictions are saved pre-kickoff and graded prospectively.
- **Flags.** Reports AUC and PR-AUC only: no Brier, no log loss, no calibration, no market comparison. The game-context table feeds `point_spread` and `over_under` (read from the trainer's SQL) as features: market inputs. nflverse `td_prob` is lagged and used as a feature. Weather is a venue/city proxy by the repo's own note. Stale since October.
- **License MIT** (the one adaptable repo). But the metric set and market inputs make it unusable as a model or a harness for us; the only reusable idea (prior-game-form-only, player_id/season/week join with a leakage audit) is already our practice.
- **Grade: pass.** Honest process, wrong metrics, market inputs.

### 4. ethanlee1276/App ("Qellys Book"), created 2026-07-22, pushed 2026-12-28, 1 star, no license (default copyright)

- Multi-sport product repo; two engine files read: `engine/devigfit.py` and `engine/tdfeatures.py` (docstring-level evidence only; code logic not executed or audited).
- **devigfit (claim).** Measures which de-vig shape the anytime-TD market actually wants: proportional (fair = raw / m) vs power (fair = raw ** k). Each has one free parameter, fit on one set of seasons and scored on the other (out-of-sample is "the whole measurement"). Also states that non-participation is VOID at every book and was 9.6% of player-weeks for players with career TD rate under 5% versus 0.1% above 35%, so grading void bets as losses manufactures a hold nobody could pay.
- **tdfeatures (claim).** Candidate-feature harness: add one candidate as a single term on top of the logit of the shipped probability, score leave-one-season-out, report change in AUC and log loss. States the team implied total is "the whole between-game signal" (spread and opponent defense add nothing on top) and that the shipped chain scores AUC 0.7210 over 22,099 player-weeks against 0.7225 for an unconstrained logistic of everything the model knows: the within-team feature set is spent.
- **Flags.** The model is built on market implied totals (doctrine: incompatible as a model). No results committed in what I read. No license.
- **Grade: harness and witness ideas only (B1, B2); nothing to adopt.**

### 5. NickAltstein/Propstein, created 2026-10-20, pushed 2026-12-28, 1 star, Apache-2.0

- Receiving-props terminal with a SHA-256 receipt ledger. Code search surfaced `src/td_backtest.py` (read, 4,500 characters): an expanding-window walk-forward backtest for an anytime-TD model with a strict temporal cutoff, comparing Brier, log loss and decile calibration against a naive baseline "team implied TDs x lagged position share".
- **Flags.** Baseline is naive, never the de-vigged market. The model takes implied team total from the spread and total lines (market input; doctrine incompatible). README carries no evaluation numbers for the TD model (its claims are about receipts and gates).
- **License Apache-2.0** permits adaptation, but the harness is trivial (Brier, log loss, decile table) and we already have it.
- **Grade: pass.**

### 6. dmboynton56/sports-edge, created 2025-11-11, pushed 2026-12-28, 0 stars, no license

- A multi-sport pipeline; `data-core/models/nfl_anytime_td_v1_metrics.json` (read): LightGBM-style model, train 2021-2024, **calibration fit on 2025 weeks 1-9, holdout 2025 weeks 10-18 (n=2,683)**: log loss 0.4574, Brier 0.1457, ECE 0.0179, AUC 0.7026, against a global-baseline Brier 0.1583 and rolling-rate baseline Brier 0.1677. The calibrator is fit on a block strictly earlier than the holdout: clean nesting, one half-season.
- **Flags.** `total_line` is a feature (market input). No market comparison. One half-season.
- **Grade: pass; shows the nested-calibration pattern we already use.**

### 7. k6iith/keifpicks, created 2026-09-25, pushed 2026-12-02, 0 stars, no license

- `models/anytime_td_v1.0.json` (read): Brier 0.1301, log loss 0.4159 (baseline Brier 0.1463) on n_samples 21,598. No split is stated; features include `home_spread` and `game_total`. The README is empty and I could not tell if the scores are in-sample.
- **Grade: reject as unverifiable.** A flattering log loss with no stated evaluation window; do not cite.

### 8. Risky-Scout/nflprops, created 2026-08-27, pushed 2026-12-24, 0 stars, license NOASSERTION

- A coherent game-simulation prop system. `docs/READINESS_2026.md` (read) lists ten gates; Gate 7 is a same-timestamp walk-forward comparison against the no-vig market on log loss, Brier, calibration and CRPS, with stability splits by season, position, favorite/underdog and injuries, and Gate 8 requires out-of-fold calibration fit only to prior folds. `calibration/scoring.py` (read) has log loss for anytime_td and CRPS for counts, with a skill score of the form 1 - challenger/baseline.
- **Flags.** Self-declared "not approved to publish production edges"; no results; the policy says the repo is private by intent, so the public copy may be a leak or an artifact. License unclear. Plan only.
- **Grade: no evidence; the gate list is the same discipline we already hold (and Gate 7's stratified stability splits are a mild addition, B6).**

### 9. AddversitY/coach, created 2026-10-18, pushed 2026-12-28, 0 stars, no license

- `tools/accuracy_scorecard.py` (read, docstring and constants): scores forecasts against the no-vig closing chance on the same game, with the sample type written into every row (`out-of-sample: weights fit only on earlier weeks` for game lines versus `retrospective, in-sample comparison ... fitted on the same sample` for props), and a close counts only if the saved price was taken within 180 minutes of kickoff. **Game lines, not anytime TD.** Its prop section is explicitly in-sample.
- **Grade: no TD evidence; process note: label every scored row's sample type; we do that already (the 2025 diagnostics are marked spent).**

### 10. kevk2005/nflsim, created 2026-10-26, pushed 2026-12-13, 0 stars, no license

- `nfl-sim/src/nflsim/backtest.py` (read, header): weekly walk-forward for game simulation, compares against a home-team baseline, Elo and the closing market line "(benchmark only)". Game outcomes, not TD props.
- **Grade: out of scope for TD; the "market benchmark only, never an input" stance matches our doctrine.**

### Read at README or metadata level only

AndyGiorgio/NFLTouchdownPredictions (R, logistic on season totals and PFR red-zone stats, tracked bets on 2024 weeks 13-18; no metrics, bets on Vegas value; no license; pushed 2025-05), nishmeh/nfl-touchdown-prediction-ml (scaffold, "next touchdown" from Polymarket/Kalshi trading data, headline "expected accuracy 65-80%", no evidence; a model that trains on market data), tyronne-os/great-lakes-v1 (data lake and handoff, no README), mleopold2/td-edge-analytics (README is one line, 3 files), dahmadi/TouchdownProphet (2024 course capstone, game-level), jlclark26/Redzone_Efficiency_Study and skmakineni3/NFL-rezone-efficiency-analysis (red-zone play-level studies, field position dominates; not player-level). All rejected; reasons in INVENTORY.md.

## Borrow list

Everything below is a reimplementation from our own banked data (no code from any inspected repo enters our stack: Gombos is all-rights-reserved, the rest are unlicensed or market-input models; the one MIT repo, CHZN1, has nothing to adapt). Repo claims are claims until settled on our banks.

**B1. De-vig shape out-of-sample test plus DNP void check (maps to MOD-51's claim witness; source idea: ethanlee1276/App `engine/devigfit.py`, claim level).** Our claim witness is a causal Platt de-vig. The row's Dec 12 verification confirmed the vig claim, but nothing in the row says the Platt shape was compared to the two standard shapes. Settling test: on the lined WR/TE rows, fit proportional (one parameter m) and power (one parameter k) on seasons before S and score log loss on season S for 2024 and 2025 (2023 as the first fit season), against the causal Platt witness. If power or proportional beats Platt by a margin larger than its paired game-clustered interval, the witness changes and the dev-gate blend gains (-0.00036 Arm B, +0.00023 Arm A) must be re-stated; if not, the witness is confirmed and the line "tested against proportional and power" goes in the registry note. Also in the same pass: count lined rows where the player took no snap and confirm both arms and the witness treat them identically (void or dropped), since a void graded as a loss moves the de-vigged log loss by a different amount than the model's. Both are cheap and use rows already banked.

**B2. Candidate-on-top harness (maps to Arm A's Platt-family refinement and to the Arm B Phase-2 items; source: ethanlee1276/App `engine/tdfeatures.py`, claim level).** Add each named refinement as a single term on top of the logit of the frozen arm probability, leave-one-season-out, and report change in log loss and AUC with a game-clustered interval, instead of refitting a whole arm per candidate. Settling test: apply to the snap-share route proxy (row ablation +0.0003 dev LL) and to the Arm B items (T_team_pass/T_team_rush split, theta_WR/theta_TE, low-snap gating) on 2023-2024 OOF. It limits the number of arm-level variants tried, which also keeps the multiple-testing count down. Expect small effects (see B6).

**B3. Top-end compression: bin-level reliability by probability band for both arms (maps to the failed slope gates; source: Gombos model_report.json calibration table and Dec 15 note, endzone safety-cap bin, claim level).** Three independent public models under-forecast their highest-probability bands (Gombos 25-30% and 50-60% bands; its own note: model "underrated 25%+ players by 2-4.5 pts in 2023-26"; endzone's 25%+ bin forecast 0.37-0.39 against a 0.43-0.46 hit rate, partly from its own caps). Our slopes above 1 (1.119, 1.303) say the same thing: probabilities too compressed at the top. Settling test: for each arm on 2024 dev, a reliability table with game-clustered intervals by probability band (for example below 0.10, 0.10-0.20, 0.20-0.30, 0.30 and up) and the split of the slope miss by position (WR vs TE). If the miss is concentrated at 0.25 and above, the Platt slope refinement is aimed at the right place and its transfer test (fit on 2023, score on 2024) is the one already named in the row; if it is diffuse, the cause is upstream (team TD expectation, see B4). Caution from Gombos's own log: a Platt layer on their walk-forward gave no gain and was rejected, so the transfer test is the thing to watch, not the in-sample slope.

**B4. Team TD expectation bias by tier (maps to the Arm B Phase-2 T_team items; source: endzone 4.2.0, claim level).** Endzone found its team TD budget low by about 0.15 per team-game overall and about 0.4 at 25+ implied points, a direct cause of top-end compression. Our spine builds team expectation market-free from fundamentals (MOD-45), so the market-implied points of the public repos are not available to us, but the failure mode is. Settling test: team-game calibration of expected offensive TDs against actual on 2023-2024 OOF, binned by predicted team expectation, with game-clustered intervals; a least-squares correction fit on earlier seasons only, scored on the next. If low by more than about 0.1 in the top tier, the T_team split is the right Phase-2 item to build first.

**B5. Evaluation adoption rule (process; source: endzone README, claim level).** Adopt a refinement only if both Brier and log loss improve with game-clustered 95% intervals excluding zero on every held-out season it is scored on, and every knob's value is chosen on earlier seasons only. This tightens the row's dev gate (which checks blend gain vs de-vigged) and costs nothing; Brier is a second proper score that guards against a log-loss gain that comes from tail probabilities. Whether the row's gate should change is the owner's call; this is a recommendation only. The multiple-testing note belongs in the registry: Gombos shipped on log loss differences of 0.0003 chosen on the same walk-forward after ten variants, which is the failure pattern to avoid.

**B6. Resolution warning (mapping: expectation-setting for every refinement above).** The public repos' accepted gains are 0.0003 to 0.001 log loss (Gombos: logistic 0.47659 to blend 0.47627; endzone 4.2 vs 4.1: Delta LL -0.0011 [-0.0018, -0.0003] on n=5,950). Our dev-fold interval on blend gain vs de-vigged is about +/-0.003 and the 2026 claim floor is 2,500 rows. Effects of that size cannot be confirmed or killed on our bank; refinements should be prioritized by expected effect size (calibration slope and top-end fit, which moves the gate metrics, over feature additions of 0.0003), and the row should not spend dev-split looks on candidates whose best case is below the interval. This is a judgment from the numbers above, not a measurement of ours.

**Negative results worth carrying (repo claims, from Gombos's experiments log; they apply only partly to a market-free spine).** Rejected there: Platt calibration layer (no gain), player Questionable/Doubtful tag, height/weight, draft capital, richer per-play xTD (air yards, down, goal-to-go), red-zone defense by position, long-run form added to short, starting-QB-out term, and receiver-with-this-QB xTD share split (log loss 0.47642 to 0.47639). Caution: several of these were rejected because the Vegas line already priced the information in their model; with no market input they could behave differently in ours, so they are hypotheses to test, not to skip.

## Verdict on the rest

Nothing found beats what we run. No public repo grades an anytime-TD model against the de-vigged market with an interval, none reports a calibration slope with an interval on a WR/TE population, and every reported strength number is either on a pooled population (incomparable) or on a model with market inputs (incompatible as a model under our doctrine). The two repos with real evaluation discipline (Gombos, endzone) corroborate the direction of our own construction (xTD from field position, share times team expectation, teammate reallocation) and our failure signature (top-end compression), and both land on small, hard-to-resolve effect sizes. The comb does not change the row's verdict: neither arm clears, both stay leads, the 2026 holdout stays sealed. If anything it argues for prioritizing slope and top-end fit work (B3, B4) over feature additions.

## Briefs for owner contact

None. No borrow needs an owner's permission: every item is a reimplementation of an idea, not a use of code or data. (If Luc ever wanted the committed `data/price_archive.json` or `data/track.json` price and outcome data from anthonygombos7-stack/NFL-TD-Model, that is all-rights-reserved and would need the owner's permission, handled by Luc by phone; I do not recommend it, since those prices are FanDuel-only snapshots under a repo claim and our banks already have BestBook tapes.)

## What I did not check

- No code beyond the named short files read in `INVENTORY.md`; nothing run, no numbers reproduced. Every repo number above is the repo's own README, JSON or docstring claim.
- Search depth: 14 repo searches (budget) and 4 code searches, of which 1 returned results and 3 (`anytime touchdown brier_score_loss`, `touchdown calibration_curve nflverse`, `expected touchdowns red zone targets logistic`) were refused by GitHub (HTTP 429, shared account limit) and not retried, so the code-search surface is thin: the CLV and ECE vocabulary on code search is unswept. Repo search with the Dec 3 field-note terms (brier, log loss, calibration, walk-forward) mostly returned nothing, so metric-term sweeps are low-yield for this market; the finds came from domain-term and code search.
- Repos surfaced by code search only and not inspected (pknsubuga07/pl-forecast, soccer; AddversitY/coach `tools` beyond the scorecard; Risky-Scout `calibration/challenger.py`), and the full trees of Gombos's `src/tdmodel`, which I did not read (the xTD, share and blend code). The by-position and by-season numbers for Gombos come from the committed model_report.json, which the repo itself regenerates hourly, so they may have moved.
- Contamination: not audited beyond the READMEs and docstrings (no frame builder read). Gombos's experiments were chosen on the same walk-forward that graded them; endzone's rule is stricter but I did not verify its code follows it.
- GitHub dates show pushes on 2026-12-28 for several repos (the API's value; today is 2026-12-27 by the repo's clock), so "last push" in INVENTORY.md is the API's claim.
- Other-sport TD analogs (NCAAF, NHL anytime goal scorer) and non-GitHub sources (papers, blogs, vendor docs) were not searched.
