# Comb report - MOD-66 (ncaa-game-markets-decision), public college game-model field

Combed 2026-12-27 by a Sonnet comb worker under the wave 2 brief. Read-only public inspection through the shared throttled GitHub helper (search, metadata, README and named-file reads). Nothing cloned, nothing run, no code read beyond two short named docs, and no repo owner was contacted. The query record and every repo seen are in `INVENTORY.md` next to this report.

## Registry note owed

MOD-66 in `beezy-docs/WORKSTREAMS.md` still has no comb artifact cited. This report and `INVENTORY.md` close the comb half of the framework backfill for this row once Luc or the registry hand cites them in the row. This worker did not edit `WORKSTREAMS.md` (wave 2 rule: 50 workers, edits would conflict).

## What the row is, and what was combed

MOD-66 is not a model. It is the Dec 17, 2026 decision-first deliverable for the NCAA game-markets slot (NCAAB and NCAAF moneyline, spread, total), and it is CLOSED: Luc ruled Option A on Dec 18, 2026 (adopting Astra's ruling over Neon's), no maker-only ProphetX NCAA shadow will be built, Option C (a taking build) stays closed, and reopening needs five named conditions plus a new decision from Luc. Nothing in this report reopens or argues to reopen it.

A public field can still inform the row's evidence base, because the decision rested on two measured facts: the bottom-up CBB ratings model (MOD-11) loses to the closing consensus on ML, spread and total (paired log loss -0.0332 / -0.0537 / -0.0362 on the Dec 2 grade), and taking is closed on the game-line null. So the comb asked one question: does any public college-basketball or college-football game model beat, or credibly even match, a de-vigged close, and does anything public bear on the maker-side surface the lane considered? I crossed the market vocabulary (ncaab, college basketball, cbb, ncaaf, college football, march madness, spread, moneyline) with the strength terms (brier, log loss, calibration, walk-forward, closing line) on repo search and code search, and inspected the surfaced repos by README, metadata and tree.

## Headline verdict

**Pass on adoption. Borrow three small process and sanity items for MOD-11. Nothing public touches the maker lane.** No public repo beats a de-vigged close on honest metrics. The honest repos agree with our own Dec 2 result: three independent public efforts that grade against a market price (one CFB, one CBB dashboard, one CBB case study) all report the market ahead on Brier or log loss, by margins of the same order as ours. The only repo claiming a large edge (+25.3% ROI) uses the market as an input and, by its own docs, used season-end ratings, so it is a contamination example, not a find. Nothing found speaks to maker-side fill rates, quote markouts, ProphetX or college-book execution, so the gaps in the row's reopening conditions (2) to (4) are not closed or informed by any outside work. The row's decision stands on this evidence.

Contradiction check: nothing found contradicts the row text. The public evidence corroborates the Dec 2 grade direction. One flag in the other direction: the row's EVIDENCE rests on MOD-11 as the model; the NCAAMBBModel case below (season-end ratings presented as pregame) raises the question whether MOD-11's rating frame is dated point-in-time. The registry row does not say. Borrow 4 below is the cheap audit.

## Per-repo grades (10 systems inspected in depth; 11 repos counting the Kaczor594 dashboard and model separately)

Metrics and sample sizes below are README-level claims unless stated. None were reproduced.

### 1. quadm-research/ncaab-model-validation (MIT, 0 stars, pushed 2026-08-05)
Grade: **best-run process on the list; a margin benchmark, not a market comparison.**
- Claims 43,326 held-out NCAAB games, eight expanding-season folds 2019-2026, features emitted before the result updates either team, frozen spec before the final result, a paired 5,000-draw bootstrap over game-date clusters stratified within season.
- Margin MAE (claim): venue-mean 11.215, Elo-only ridge 9.637, full ridge 9.413, gradient boost 9.312. Boost over ridge 0.101 points [0.076, 0.126], better in all eight seasons; the 2021 fold has bias +1.435 points.
- Honest about scope: no bookmaker data, no edge claim. Tests named for leakage, ordering, provenance and inference are in the tree (not read).
- Doctrine: market not an input (it holds none). Compatible.
- Limits: no probability metrics, no market baseline. MAE only.

### 2. ChristianVerdin/ncaab-analytics-case-studies (MIT, 0 stars, pushed 2026-11-10)
Grade: **most relevant for grading discipline; closest thing to a published audit of a CBB ratings model against the market.**
- Study 02 (claim): a three-parameter ratings model scores Brier 0.1786 vs KenPom 0.1781 on 5,751 games (not distinguishable); **the betting market is better by 0.0056 (CI 0.0021 to 0.0090)**; the model lost on calibration, not discrimination. Method: no-look-ahead backtest, reliability diagrams, Murphy decomposition, bootstrap CIs.
- Study 01 (claim): a segment audit found away-favorite forecasts claiming 71% and winning 61% (CI 58% to 63%) while the season-wide average looked fine; seven defects, two severe, none visible in headline numbers.
- Study 05 (claim): rest costs about 1.5 points (CI 0.9 to 2.1, 5,034 conference-tournament games); a production adjustment pointing the wrong way was replaced. Study 03: roster-aware preseason rating beats last season's rating in 12 of 12 holdout seasons.
- Doctrine: market used only as a benchmark. Compatible.
- Limits: single author, portfolio framing, pushed once (created and pushed 2026-11-10); the results CSVs exist in the tree but were not read.

### 3. prasidhshetty783-prog/cfb-predictor (no license, 1 star, pushed 2026-11-02)
Grade: **best public NCAAF evidence found; credible walk-forward, honest about the market gap.**
- Claims: 16 methods, rolling-origin evaluation 2014-2025 on 10,371 games (train on prior seasons only), settings tuned on 2010-2013 only, log loss primary, 2,000-draw bootstrap with Holm correction, a pre-declared tie rule (simplest method wins when the top is not significantly better).
- Winner margin ridge on 40 pregame features, log loss 0.4822; **Vegas closing line 0.469, so the model trails by 0.012** (the README says plainly it lacks injury and QB news). Six methods tied at the top (p = 0.74 between ridge and LightGBM); Elo only 0.5126.
- Doctrine: Vegas used as a yardstick, explicitly not a feature ("I want my own model, not a copy of Vegas"). Compatible.
- Data hygiene lesson (claim): about a third of 2006-2012 ESPN betting lines had the wrong sign (favorites winning 27%), so it built its own consensus line; 33 "0-0" games were cancellations. This echoes the bad-row cleaning caveat on our BettingPros panels.
- Limits: no license (ideas only), one author, README-level reading only.

### 4. Kaczor594/cbb-dashboard and Kaczor594/cbb-prediction-model (both no license; model README says "Private repository - All rights reserved")
Grade: **market comparison present and unfavorable to the model; model code not usable.**
- Dashboard data files (read: `summary.json`, `market.json`, generated 2026-06-30): XGBoost with symmetric prediction, walk-forward by claim, 11,170 games over 2025-2026. On the 4,240 games that carry a market price, **model Brier 0.1917 vs market 0.1830**, accuracy 70.2% vs 71.8%. The edge-bucket table shows the market ahead in the large-disagreement buckets (model -10%+ bucket: model 0.590 vs market 0.640 accuracy; model +10%+ bucket: 0.596 vs 0.622).
- The market source is not named in what was read (the model repo mentions Kalshi); unknown whether it is a close.
- Doctrine: unclear whether the model uses market features; the README lists ESPN, Barttorvik and RotoWire data only.
- License: no license field, and the text calls the repo private/all rights reserved. Treat as ideas only, no borrow beyond the corroboration.

### 5. Akuhn0608/college-basketball-market-efficiency (no license, 0 stars, pushed 2026-06-17)
Grade: **a market-only reference, not a model.**
- Claims: 2021-22 NCAAB only, 5,342 games, de-vigged closing moneylines, **Brier 0.1793, log loss 0.5336, average vig 3.70%**, mid-range calibration good (e.g. 20-30% bucket 19.4% actual, 70-80% bucket 80.8%); flat-stake ROI by segment all negative (favorites -1.84%, underdogs -13.17%, visitor underdogs -16.48%).
- Includes bootstrap, within-game dependence adjustment and a multiple-testing step in the file list. One season, one source; the odds scripts download a season of odds (provider not stated in what was read).
- Use: a published reference for what a de-vigged NCAAB closing price scores. Nothing to build.

### 6. Patw54/ModelingMarketInefficienciesInNCAABasketballSpreads (no license, 0 stars, pushed 2026-10-23)
Grade: **doctrine-incompatible as a model; its own numbers show how small the headroom is.**
- Predicts the residual `home_margin + home_spread` with XGBoost (the market spread is a feature). Chronological seasons 2024-2026, 70/30 train/validation split of prior seasons.
- Claims: model MAE 8.832 / 8.602 / 8.928 vs market baseline 8.850 / 8.627 / 8.942 (improvement about 0.014 to 0.025 points); overall ATS 51.7% / 52.7% / 50.9%.
- The 62.3% "selected away policy" (187-113 over 300 picks) was chosen using 2024 and 2025 results and the README admits 2026 was also touched, so it is selection on the evaluation. Discount it. No CLV, no de-vigged probability metric, no ROI after price.
- Verdict: reject as a model (market as input); the useful fact is that a model given the market's own spread gains about 0.2% MAE over it.

### 7. mattgennarelli/bracket-brain (MIT, 0 stars, pushed 2026-12-24)
Grade: **tournament only, in-sample by its own admission; not relevant to the regular-season markets.**
- Claims Brier 0.1606 (full) vs 0.1662 (efficiency-only) vs 0.1908 (seed-only) on 1,134 tournament games 2008-2026; says outright that the ratings are end-of-season and that no year is fully held out. Worth noting that the efficiency-only baseline captures most of the gap to seeds, as the Verdin tournament study also reports.
- No market comparison in what was read. Pass.

### 8. bgoldman22-code/NCAAMBBModel (no license, 0 stars, pushed 2026-04-06)
Grade: **reject; a contamination case worth keeping on file.**
- The top README is a stale plan ("Beat Vegas", with targets), but the tree holds audit docs. `VARIANT_B_ROBUSTNESS_REPORT.md` (read, 3,800 chars) claims **+25.3% ROI, AUC 0.8111, 72.6% win rate on 1,154 bets** for "Variant B (Market + In-Season Rolling Stats)", passes label-shuffle and edge-shuffle tests, and recommends deploying immediately.
- `LOOKAHEAD_MITIGATION_COMPLETE.md` (read, 3,800 chars, dated four days earlier) says the KenPom ratings are still season-end snapshots (lookahead present), the market-only model scores -4.7% ROI and the full model -2.3%, and the true value-add is unknown. The two documents are in tension on the repo's own record, and the shuffle tests cannot detect season-end rating lookahead.
- Doctrine: the winning variant takes market prices as inputs. Incompatible.
- Use: the contamination example for our checklist, nothing else.

### Seen, shallow (metadata or search listing only; not graded)
teond1090/football-probs (MIT, "NFL and college football win/spread/total probabilities vs. sportsbook lines, with backtesting"; metadata read only), CamdenWade/College-Football-Bowl-Prediction-HUB (NOASSERTION; README read: a source-review repo, no data or models shipped, bowl-season forecasts frozen and unscored), AndriannaMitchell/football-predictor (MIT, created 2026-12-25; README read: NFL + college, walk-forward 2024-26 NFL and 2025-26 college, the README itself says it is close to the market but does not beat it; two seasons or fewer, too new to weigh). Details in the inventory.

## Borrow list

All items are reimplementations from our own banks. The MIT-licensed repos (1, 2) would permit adaptation with attribution, but every item here is process or a reference number, so no code needs to come over. Items map to MOD-11 (the CBB ratings model) or the MOD-66 evidence file, not to any new lane; none re-opens the closed slot.

1. **Murphy decomposition plus segment calibration in the MOD-11 price grade (from Verdin studies 01 and 02).** Serves MOD-11 and the MOD-66 evidence record. Our Dec 2 grade reports paired log loss, ECE and bias. Add the Murphy split (reliability, resolution, uncertainty) and a side-by-favorite-status segment table (home/away by favorite/underdog). *Settling test:* on the banked CBB ML panel, compute reliability vs resolution for MOD-11 and for the de-vigged close on the same games; the claim to test is that our deficit to the close is calibration (reliability), not discrimination, which would mean the gap is repairable without a market input. If instead resolution is the gap, the deficit is structural. A paired day-clustered bootstrap on the difference is the pass/fail instrument, same as the Dec 2 grade.
2. **Public reference numbers as sanity ranges, not as targets.** Serves MOD-11 data hygiene. Margin MAE about 9.3 to 9.4 on a 2019-2026 expanding-season walk-forward (quadm, claim); de-vigged NCAAB closing-price Brier about 0.173 to 0.183 across three independent samples (Verdin 0.1786 - 0.0056 = about 0.173 on 5,751 games; Akuhn 0.1793 on 5,342 games of 2021-22; Kaczor 0.1830 on 4,240 games of 2025-26). *Settling test:* recompute the de-vigged closing Brier on our BettingPros and BestBook NCAAB ML panel by season; a value far outside 0.17 to 0.185 flags a cleaning problem (the row already flags a bad-row caveat) before any model comparison is trusted. Calibrated sample differences are expected; these are ranges, not targets.
3. **Line-sign and cancelled-game sanity gates (from cfb-predictor's data findings).** Serves MOD-66's NCAAF gap (no NCAAF game-lines row in OPS-106, no dedicated NCAAF final-scores bank). *Settling test:* on the BettingPros NCAAF spread panel (163,937 rows from Sep 2022 per the row), check that closing favorites win straight-up well above 50% by season, and that no "0-0" finals survive; any season where favorites win near 27% or where cancellations appear means a sign or status defect to clean first.
4. **Rating-frame audit: is the MOD-11 ratings input dated point-in-time? (from the NCAAMBBModel contamination case).** Serves MOD-11 and therefore the MOD-66 evidence base. *Settling test:* confirm that every team rating used in the Dec 2 grade carries a rating date at or before the game date (rating_date <= game_date for all rows). A season-end frame would flatter the model and would not change the verdict that it loses to the close; it would only widen the real gap. This is a read-and-query task, no model change.
5. **Tie rule and early-seasons-only tuning (from cfb-predictor).** Serves any future MOD-11 or NCAAF variant work: when the top variant is not significantly better than the simpler one (bootstrap plus Holm), the simpler wins, and settings are tuned on earliest seasons only so the grading seasons stay untouched. *Settling test:* process only; adopt it as a rule for any new NCAA grade. This matches our existing doctrine on multiple-testing penalties, so it is a confirmation more than a borrow.

## Verdict on the rest

- Nothing public beats the de-vigged close: the three market-referenced efforts that grade honestly (cfb-predictor, Kaczor dashboard, Verdin) all trail it, on the order of 0.006 Brier (Verdin), 0.009 Brier (Kaczor), 0.012 log loss (cfb-predictor). Our Dec 2 deficits are the same order or larger in log loss. This is corroboration, with all the caveats of README-level numbers.
- The one repo with an edge claim (NCAAMBBModel, +25.3% ROI) uses the market as an input and its own docs concede season-end ratings; reject. The Patw54 residual model shows about 0.2% MAE of headroom over the spread and a post-hoc selection policy; reject as a model.
- **No maker-side evidence exists in the public field I could find.** Nothing surfaced on quoting, fills, markouts, ProphetX or Kalshi college contracts. Option A's stated gaps (no measured college execution economics, no validated fill simulation, no cost estimate) are not informed or closed by anything here.
- MOD-66 stays closed on the current record. The comb gives no reason to reopen it and no outside input to any of Astra's five conditions.

## Briefs for owner contact

None. Nothing here needs any owner's permission: the three process borrows are reimplementations of ideas, and the repos with no license (cfb-predictor, the Kaczor pair, Akuhn, Patw54, NCAAMBBModel) are used for ideas and reference numbers only, with no code entering our stack. I contacted no one.

## What I did not check

- No code was read (two short named docs in NCAAMBBModel and two small JSON data files in cbb-dashboard were; nothing else). No run was reproduced, so every metric above is a claim.
- The Verdin results CSVs, the quadm fold CSVs, the cfb-predictor algorithm table files, and the Kaczor model repo's methodology and metrics files were not read. The market source in the Kaczor dashboard was not identified, so whether it is a closing price is unknown.
- Whether the Dec 2 MOD-11 rating frame is point-in-time (borrow 4) was not checked; this worker did not read our grade code.
- Search depth: 12 repo searches and one of four planned code searches completed with results; the other three code searches were queued behind other workers on the shared helper and are recorded in the inventory with their status. Short queries only; GitHub repo search ANDs terms, so repos whose descriptions use other words (for example "Barttorvik", "T-Rank", "cover probability") were not covered, and some queries returned empty (ncaab brier, cbb closing line value, kenpom brier, ncaaf brier, ncaaf spread model). The field of college-football win-probability repos is large and mostly play-by-play in-game models, which are not this row; only the pregame-game-line ones were considered.
- NCAAF totals, NCAAB totals and tournament futures were not specifically searched beyond the terms above.
