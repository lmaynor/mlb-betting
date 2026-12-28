# Comb report: MOD-04 (phase 4 state-of-the-art model builds), public field check

Combed 2026-12-27 by a Sonnet worker under the wave-2 comb contract (item 7). Read-only public inspection through the shared throttled GitHub helper (search, README, tree, a few named evaluation files). No clone, no code read beyond short named documents, nothing run, no owner contacted. The query record and every repo seen are in `INVENTORY.md` next to this report.

The registry note for this comb is owed: WORKSTREAMS.md was deliberately not edited by this branch (50 parallel workers; the coordinator will add the MOD-04 note).

## Contradictions with the row text

None found. The row's own findings (steals, blocks and NHL blocked shots are fringe markets with thin or negative-leaning evidence; the market is the better forecaster on most props) are corroborated, not contradicted, by the one public repo that grades those markets against prices (Roho9/nba-props, section 2.1). One caution on the comparison: that repo's window is three weeks and one book, so it corroborates direction only.

## Headline verdict

**Pass on adoption. Borrow six small ideas (process and benchmark additions, no model displaced). Nothing public beats anything MOD-04 runs.**

MOD-04 is not one model. It is a six-cluster program: (a) defensive fringe (NBA steals and blocks, NHL blocked shots), (b) volume (NHL SOG, saves, NBA rebounds decomposition), (c) playmaking (assists as creation x conversion), (d) scoring (NBA points and threes, NHL goals and points), (e) NFL game-script work behind the MOD-03 matching gate, (g) combos (shared latent minutes plus a Gaussian copula over validated marginals). Its strength bars are our own: untouched all-rows holdout, calibration slope and ECE, paired delta log loss against the de-vigged market with z, PIT split-half, and forward CLV for anything that wants to serve. The comb crossed each cluster's vocabulary with those metric terms.

What the field looks like, plainly:

- **Clusters (a), (c), (g-NHL) have no public model at all.** NBA steals/blocks surfaced one irrelevant repo (an MVP predictor); NHL blocked shots returned zero repos on repo search; no repo models assists as creation x conversion; no repo prices NHL combos. The shape of "nothing public" is itself a finding: fringe markets are not where hobbyists publish.
- **Clusters (b), (d) have many NBA player-prop repos, and almost all are weak on exactly our bars.** Of the repos whose READMEs I read from the walk-forward (14 results), calibration (9) and xgboost (14) result sets, the great majority report MAE, accuracy, hit rate or ROI, grade against a rolling average or against synthetic lines, and never against a de-vigged market with an interval. Several headline numbers are selection-on-evaluation or unobtainable-price artifacts (section 2.2).
- **The honest ones corroborate us.** Roho9/nba-props, GradyO21/Prop-EV-Calculator, Syrreall/nba-model and eduardo00-fv/nba-props-model all state that the market is a better forecaster than their model or that the edge is within noise. That is the same conclusion MOD-04's pre-registered holdouts reached for assists, NHL goals and the points proving shot.
- **Cluster (e) and (g) copula:** one MIT NFL repo (mega-byte2600/nflprops) built a Gaussian copula over per-player marginals and published its own failed PIT calibration. Its construction is not richer than ours; its per-player dispersion-gate evidence is a small, checkable borrow.

Doctrine flags: three repos blend or anchor to market prices (GradyO21 blends at weight 0.87 on the market; Roho9 uses the spread to drive its game-script minutes and a walk-forward market blend; Syrreall anchors game-line probabilities to closing moneylines). Each is therefore incompatible as a model under our doctrine (market is witness and benchmark, never an input), and each is useful here only as a harness or process reference.

## 1. Scope map: which clusters the field informs

| MOD-04 cluster | Public models found | Informs us? |
|---|---|---|
| (a) steals, blocks, NHL blocked shots | none; Roho9 grades stl/blk vs market (corroboration only) | corroboration |
| (b) NHL SOG, saves, rebounds decomposition | sumeetamin/nhl-engine (SOG, saves, team SOG, one-season holdout); Roho9 rebounds | no model borrow; one feature idea |
| (c) playmaking | none | no |
| (d) NBA points/threes | GradyO21 (NegBin points + minutes mixture), Roho9, Syrreall | one construction borrow, one benchmark borrow |
| (e) NFL | mega-byte2600/nflprops | one small borrow |
| (g) combos | Roho9 (combo props on summed series), mega-byte2600 (Gaussian copula) | one benchmark borrow |

## 2. Per-repo grades (inspected in depth)

All figures below are the repos' own README or named-file claims unless stated. Nothing was run. Licenses are the API field.

### 2.1 Roho9/nba-props (no license, 0 stars, pushed 2026-11-26): the most useful read

A paper-mode NBA props terminal: minutes model (recency-weighted, shrunk, back-to-back, teammate-out splits), game script from the spread, per-minute production, NegBin counts, 200 parameter draws x 400 script draws, a second independent empirical model, a walk-forward market blend. Its own validation document (docs/VALIDATION_RESULTS.md, model nb-minutes-rate-1.1, run 2026-11-25) reports **Status: FAILED**.

- Walk-forward, weekly folds after a 14-day burn-in; window 2026-11-04 to 2026-11-24; 5,886 DraftKings main-line props, last quote before tip. Three weeks, one book, near-closing prices (its own limitations list says so).
- Metrics are the right ones: Brier, log loss, ECE, all against the de-vigged market, with a 90 percent bootstrap CI on log-loss improvement. Raw model log loss 0.7161 vs market 0.6828 (CI on the improvement [-0.0393, -0.0278]); Platt-recalibrated 0.6921 (ECE 0.019) still worse than market (CI [-0.0118, -0.0069]); the market blend at weight near zero ties the market. Claim: walk-forward recalibration slope 0.1498; model-minus-line vs actual-minus-line correlation -0.03; zero out-of-sample bets placed.
- Per prop (Brier, n): steals 0.2247 vs market 0.2239 (n=377), blocks 0.2460 vs 0.2295 (n=176), rebounds 0.2531 vs 0.2437, points 0.2699 vs 0.2488. So on the two fringe markets MOD-04 cluster (a) targets, a competent NegBin model loses to the market on this sample, narrowly on steals and clearly on blocks. Direction matches the row's "steals calibration pass, paired wins nominal only; blocks negative-leaning".
- Doctrine flag: spread drives its script and a market blend is part of the stack; as a model, incompatible. As a reporting pattern, excellent.
- Discipline: pre-registered gate (at least 150 out-of-sample bets), a hard exclusion list, stress tests, immutable logged predictions. Caveat: last-season check is outcome-only at proxy thresholds.
- Verdict: **pass as a model; borrow the reporting table (borrow 1) and the summed-series combo benchmark (borrow 5).**

### 2.2 ron2k1/courtside-showcase (no license, 0 stars, pushed 2026-10-27): reject as evidence

Source private; README only. Claims: 632 policy-passed wagers, 75.9 percent hit rate against 55.0 percent breakeven, +38 percent ROI, walk-forward Nov 26 to Mar 4. Red flags, from the README alone: (1) every wager is "priced at a real closing line", a price a bettor cannot take at decision time; (2) the policy blocks probability bins that were not "profitable historically", which reads as bin selection on the same sample that scores it, with no stated split; (3) 632 of 33,408 scored projections survive a gate that only opens bins 0 and 9 (the tails of an admittedly overconfident raw model); (4) a 76 percent hit rate on props is far outside what any independent measurement shows, ours included. No Brier or log loss against the de-vigged close is reported, so the claim cannot be checked against our bar. Doctrine: de-vigs with Pinnacle (market as reference, fine). Verdict: pass, nothing to borrow except that it archives its own closing lines (we do).

### 2.3 GradyO21/Prop-EV-Calculator (no license, 0 stars, created and pushed 2026-12-24)

NBA points only. NegBin GLM (pace, opponent defence, form, home, back-to-back) with empirical-Bayes player effects shrunk to the mean, plus a **four-part minutes mixture** (early exit, blowout, regular, overtime) so uncertain playing time widens the distribution. Market blend: weight 0.87 on the de-vigged market on 2026-12-24.

- Against 631 real lines (Oct 26 to Dec 14, trained only on earlier games): market log loss 0.69237 and Brier 0.24961; blended model 0.68990 and 0.24838. The author writes that the blend weight and injury setting were chosen on these same lines and that it is "not proof of an edge". The named table (analysis/injury_backtest/final0_table.txt) scores nine variants on one sample and prints hit rate, flat ROI and Kelly ROI (for example +0.301 flat ROI on 29 bets for "all 3") with clv_beat 0/0: the standard selection-on-evaluation pattern, flattering columns included. Our rule applies: discount it by the nine variants, and it does not survive.
- Held-out season (2025-26, 3,159 games, 57 core players, trained on two earlier seasons) CRPS: career rate x recent minutes 4.400; recent rate x recent minutes 4.311; model without market 4.291. The author states the gain over the stronger baseline is about 0.5 percent and, without hand-set starting values, small enough to be noise. The baseline ladder (weak baseline, strong baseline, model) is the good part: it shows that most skill is recent form and minutes.
- Doctrine: the production output blends with the market, so incompatible as a model. The count model, the minutes mixture and the CRPS ladder are separable.
- Verdict: **pass as a model; borrow the minutes mixture (borrow 3) and the CRPS baseline ladder (borrow 4).**

### 2.4 eduardo00-fv/nba-props-model (API license NOASSERTION, LICENSE file present, write-up only, pushed 2026-08-17)

Per-game NBA PTS/AST/TRB/3P: XGBoost, Monte Carlo layer, per-market Platt scaling; implementation private. Holdout is the 2025-26 playoffs (1,558 player-games). MAE beats a last-10 average by only 2 to 4 percent (tie on rebounds). Platt calibration improves Brier and log loss on every market, but the scaler is fit on the same forecasts it is scored on (the author says so: in-sample). The 62.3 percent live hit rate is a selected subset (260 forecasts), and the unders/overs asymmetry (68.9 vs 44.3 percent) is consistent with the model's own positive bias; the author acted by excluding overs, which is adaptation to the sample. No comparison against the de-vigged market is shown despite the README calling lines "an independent benchmark".
The valuable part is docs/minutes-experiment.md: an absence-aware minutes feature cut points MAE 16.3 percent when trained on true minutes, 2.99 percent with a "truth" absence signal and only 0.09 percent with the "derived" signal that exists before tip-off (correlation between the two signals 0.33 to 0.49). The author's rule: verify any feature that depends on what other players do in a derived-only mode before it goes near a model. Verdict: **pass as a model; borrow the derived-mode parity check (borrow 2)**, which bears directly on MOD-04's chance-weighted injury redistribution and shared-latent-minutes work.

### 2.5 mega-byte2600/nflprops (MIT, 0 stars, pushed 2026-12-08)

NFL player props: per-player marginals chosen by measurement (normal for passing yards, gamma for rush/receiving yards, Poisson TDs, dispersion-gated NB for receptions, zero-inflation), Gaussian copula over a PSD-projected Spearman matrix, Monte Carlo, fractional Kelly, and a PIT calibration backtest (train before 2022, test 2022-23). Its README publishes a **negative result**: raw per-player fits are not calibrated (mean PIT value 0.34 to 0.78 across five stats, KS p near zero). The BML_LOOP.md claims per-player dispersion measured on 134K player-games: TDs are Poisson-like (median dispersion about 1.0), receptions split 723 NB vs 1,311 Poisson of 2,034 players. These are MEASURED claims by the author, not verified by us.
Grade: honest metric choice (PIT, no ROI claims), no market comparison, no walk-forward betting layer, no live odds. Our NFL work (e) and (g) copula are already richer (hierarchical engine, latent minutes, Student-t trigger, marginal-consistency proof). Verdict: **pass; one small borrow (borrow 6)**. MIT would allow adaptation, but the borrow is a test, not code.

### 2.6 Syrreall/nba-model (no license, 0 stars, created 2026-12-09, pushed 2026-12-10)

Portfolio NBA stack: Elo then logistic win probability, XGBoost spread and totals, injuries, props (minutes model plus XGBoost for pts/reb/ast/fg3m), EV table and tracker. Walk-forward throughout. Its headline is candid: game model log loss 0.599 on the 2023-26 holdout, but against the closing line the market is better (market 0.619 vs model 0.634 in its own comparison; the README does not say why its two model log-loss figures, 0.599 and 0.634, differ, so treat them as different samples or specifications until read). Props: "calibrated over/under probabilities; not yet tested against prop prices" (its words). The props calibration file reports pooled log loss over 443,721 rows per target (pts 0.658, reb 0.557, ast 0.518, fg3m 0.443); the README does not say how thresholds were set, and none is a market price, so this measures shape, not skill against a price. Variance parameters are published (pts a=3.76, reb 1.47, ast 1.30, fg3m 1.34, b=0). Doctrine: game-line anchor weights blend the market; props side is market-free. Verdict: pass; honest but unproductive for our bars; no borrow beyond what borrow 4 covers.

### 2.7 sumeetamin/nhl-engine (no license, 0 stars, pushed 2026-12-28 by the API clock, README 404)

The only NHL prop-model repo found. Docs/PLAYER_PROPS_MODELING.md: histogram gradient boosting with Poisson loss per market (skater SOG, goals, assists, points, goalie saves, team SOG), rolling 5/10/20 features, opponent allowed-by-position form, NB dispersion bundled for over/under probabilities, whole-season 2025-26 holdout (46,129 skater rows, 2,768 goalie rows, 2,624 team rows) against a prior-10 average. Claims: SOG MAE 1.019 vs 1.057 and Poisson deviance 1.246 vs 1.380; saves MAE 5.897 vs 6.148; team SOG 4.937 vs 5.135. Credible on SOG, saves and team SOG. The goals, assists and points deviance numbers (0.589 vs 1.181, 0.777 vs 1.309, 0.917 vs 1.294) sit beside MAE that is tied or slightly worse than baseline, which does not fit a real halving of deviance; treat those three as suspect (the baseline deviance looks degenerate; we did not look at code). The author states plainly: no calibration against book lines, no betting profit established, one season is an initial signal, and MoneyPuck data is excluded pending commercial-use permission (consistent with our standing rule).
Compared with what we run: our archive walk-forward for SOG uses n=215,126 rows and reports 2.5-line Brier 0.1535; theirs is a single-season holdout with count metrics only, different metric, not comparable. Nothing here beats nhl_sog_trained_v1. Verdict: **pass**. The team-SOG target as a separate head is the only idea, and our shared exposure backbone (U1) already covers it by construction.

### 2.8 RonTonPeso/nba_alpha_prop (MIT, 0 stars, pushed 2026-11-27)

NBA points/rebounds/assists: XGBoost, PyMC hierarchical model, lineup shifts; compares model P to Kalshi mid and labels the difference a gap, "not edge", no EV claims. Point-in-time feature clock (event_time < as_of and available_at <= as_of), Postgres, FastAPI, Next.js. docs/status.md says the daily predict job is still on the baseline model (baseline-m3-v1) and that the milestone calibration/Brier reports live in docs/results (not read). Strength numbers: none seen. Verdict: pass as a model; the dual-clock rule confirms our leak-proof feature store standard rather than adding to it.

### 2.9 rnsapountzis/nba-player-props-ml-pipeline (NOASSERTION, 1 star, pushed 2026-05-04)

LightGBM and ensemble models for PTS/REB/AST, 6-fold expanding-window walk-forward, 900-plus features, a leak-detection module. Reported strength is AUC (0.73 to 0.75 for the "form-streak" model) and fold AUC from 0.53 at cold start to 0.78-0.83 late; no Brier, log loss, or market comparison. Its "synthetic lines" are generated from private pre-game features and then shown to correlate 0.985 with real lines, which says the synthetic line is a rolling-average proxy and the headline is a prediction of that proxy, not of a price. Verdict: pass. Repo says walk-forward and leak detection; without code reading the fit windows cannot be confirmed clean.

### 2.10 johnshun001/nba-props (no license, 0 stars, pushed 2026-09-09)

Distributional forecasting (pooled quantile ensemble: LightGBM quantiles, XGBoost, quantile forest, Torch; conformal intervals), chronological train/val/calib/test, 276 tests, execution gates that fail closed to NOT_READY. Strength reported is MAE (points 7.16 test) on 10 tracked players and 2,645 player-game rows; probability calibration "not fit", no market metrics, "does not currently produce bets". Honest about its limits but too small to inform anything. Verdict: pass. Conformal interval coverage is a dispersion check we could add at no cost (folded into borrow 4).

## 3. Triaged, not graded in depth

Seen at README, tree or one-document level only (see INVENTORY.md for why each was dropped): merrittocratic/nba-props (capture-only snapshot archive: Odds API open/morning/close plus Kalshi and Polymarket; its Kalshi series list omits steals/blocks, which is a gap in its capture, not evidence about Kalshi), omedakbari/nba-edge-model (Gaussian CDF over rolling SD, hand-set tiers, no backtested CLV, states so), Arxv15/NBA-Analytic-Pipeline (accuracy against 10-game-average synthetic lines, states it shows no profit), vemana05/sports-prop-prediction-engine (README fetch failed; not assessed), Harry-0507/player-props-platform (one-line README), praveenpuviindran/propedge (MIT; README 404, NegBin/Poisson/NN distribution models by file names only, not assessed), mostgood1/NHL-Betting (one draft design doc: Poisson/NB/ZIP with PIT and Brier planned, no results; no license; last push 2026-09-07).

## 4. Borrow list

All reimplementations from our own banks. No license restricts us because no code is taken. Each is a test or a reporting change, not a model swap, and none is a new gate on MOD-04's pre-registered holdouts.

1. **Per-prop Brier table against the de-vigged market, plus a bootstrap CI on delta log loss (Roho9 reporting format).** Serves: clusters (a), (b), (d) verdict memos. Add the per-prop and per-family Brier-versus-market table and a day-clustered 90 percent bootstrap CI on the paired delta log loss to each cluster's readout, alongside the existing z. Settling test: re-render the existing walk-forward verdict tables (steals, blocks, NHL blocked shots, points) with the CI; kept results must have a CI excluding zero or are labeled not separated from the market. Process; no new data.
2. **Derived-mode parity check for absence-dependent features (eduardo00-fv).** Serves: (b) rebounds chance-weighted injury redistribution, (g) shared latent minutes, (d) points minutes. For any feature built on who is out, run it twice on our banks, once with the true post-game absence set and once with only the signal available at the pre-lock rescore time, and compare gain. Settling test: if the derived-mode gain is under half the perfect-mode gain, the feature stays out of the served path (the row says the pre-lock rescore and stale_snapshot guard already exist; this audits the features, not the timing).
3. **Four-part minutes mixture (early exit, blowout, regular, overtime) feeding the NegBin (GradyO21).** Serves: (d) NBA points and threes, and minutes exposure for (a) steals/blocks. Reimplement the mixture on our banked hoopR/BettingPros minutes history. Settling test: on the cluster (d) untouched holdout, paired delta CRPS and log loss against the shipped points NegBin with its current minutes handling, day-clustered CI; kill if the interval includes zero. Expectation set by the source: its own gain is about 0.5 percent and may be noise.
4. **Baseline ladder with CRPS for count models, plus conformal interval coverage (GradyO21, johnshun001).** Serves: every MOD-04 count head. Score three rungs on identical rows: career rate x recent minutes, recent rate x recent minutes, model. Report CRPS and discrete log loss for each, and the empirical coverage of the 80 percent interval. Settling test: process, every cluster memo carries the ladder or the model is described as not beating form-and-minutes.
5. **Direct summed-series benchmark for combo markets (Roho9).** Serves: (g) combos. For points+rebounds, points+assists, rebounds+assists, PRA: fit the NegBin directly on the summed historical series and use it as a benchmark for the copula-derived combo distribution. Settling test: on our combo bank, the copula must beat the summed-series NegBin on log loss against settled outcomes with a CI excluding zero, otherwise (g) adds complexity for nothing. Our own row already says G1 excluded 1,149 of 1,149 scored player-games, so the settling run needs validated marginals first.
6. **Per-player dispersion gate, Poisson versus NB (mega-byte2600).** Serves: (e) NFL, TD and reception marginals. The repo's measurement says TDs are near-Poisson (median dispersion about 1.0) while about 36 percent of players with receptions history are NB. Settling test: on the BettingPros 2021-2026 span, count how many NFL player-stat marginals are significantly overdispersed and whether a gated Poisson/NB switch changes held-out log loss; kill if the change is inside the paired interval. Low priority: (e) stays hard-gated behind MOD-03 matching.

## 5. Verdict on the rest

Nothing found in the public field beats, or credibly competes with, what MOD-04 runs, and for clusters (a), (c) and NHL combos there is nothing to compare against. The repos that grade themselves honestly (Roho9, GradyO21, Syrreall, eduardo00-fv, mega-byte2600) reach the same conclusion our holdouts reached: that these markets are close to efficient against a competent count model and the market is the better forecaster. The repos with large headline numbers (ron2k1 at +38 percent ROI, rnsapountzis at AUC 0.75, the 62 percent live hit rate) are the ones that grade against proxies, on selected subsets, or at unobtainable prices. No repo reports forward CLV with a sample size. Recommended posture: keep MOD-04's gates as written; take borrows 1 to 4 as free reporting and benchmark additions, 5 when the combo marginals clear G1, 6 when (e) unlocks.

## 6. Briefs for owner contact

None. Nothing here requires permission from any repo owner, because no code is being copied (the two MIT repos would allow adaptation but the borrows are tests).

## 7. What I did not check

- No code read beyond the named short documents (Roho9 methodology and validation, GradyO21 backtest table, Syrreall two small CSV/JSON files, mega-byte2600 BML_LOOP, sumeetamin PLAYER_PROPS_MODELING, mostgood1 one design doc, eduardo00-fv minutes write-up). All numbers are the repos' claims; nothing was run or reproduced, and no fit window, feature frame or clusterer was audited for leakage (rnsapountzis and johnshun001 name leak-detection tooling that I did not read).
- Search depth: 12 repo searches and 4 code searches, with NBA vocabulary dominant because the NHL, NFL and NBA fringe terms mostly returned few or no results. The search "nhl blocked shots model" returned nothing, so a blocked-shots model that does not use those words would be missed. Code search is noisy (unrelated repos on generic terms); the last code search ("pit histogram player props") returned only unrelated noise.
- The comb touched 7 more repos at README or one-file level than the 10 inspected in depth (section 3); this exceeds the brief's depth cap by triage reads only and is disclosed in INVENTORY.md.
- Metric names (calibration slope, ECE) are compared by name; I did not confirm the repos define them as we do (for example Roho9's "walk-forward recalibration slope" of 0.1498 versus our slopes of 0.093 for NBA assists and 0.014 for the points proving shot).
- No search of soccer, MLB, WNBA or non-GitHub sources (papers, Kaggle, blogs).
