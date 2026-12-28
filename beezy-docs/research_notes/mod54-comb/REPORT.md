# Comb report: MOD-54 (nba-triple-double-thick), public NBA triple-double models

Combed 2026-12-27 by a Sonnet comb worker (wave 2, item 7), read-only through the shared throttled GitHub helper. No clone, no code run, no owner contacted. The query record and every repo seen are in `INVENTORY.md` beside this file.

Registry note owed: WORKSTREAMS.md was not edited by this worker (50 parallel workers). MOD-54's row still needs a one-line "GitHub comb done, see beezy-docs/research_notes/mod54-comb/" note added by whoever owns the registry pass.

Contradictions with the row or cited reports: none found. Nothing in the field speaks to the row's own numbers (Stage 1R holdout slope 0.7440, paired delta-LL +0.000779 at date-clustered z +0.46, holdout permanently spent). One external corroboration is noted in section 3.

## 1. What the row is, and what was combed

MOD-54 prices the pregame probability that an NBA player records a triple-double (10+ in three of PTS/REB/AST/STL/BLK; the row's sim works from PTS, REB and AST marginals chained through a Beta link, on the shared MOD-48 simulator). The base rate is about 0.5% per player-game, so the bank holds very few events (the repaired dev window has 73 TD events in 16,560 rows; the Stage 1R holdout had 63 in 11,486). Per the row text, its standing bars are: calibration gate (protocol slope in [0.85, 1.15], ECE eq-width <= 0.02, bias leg), a paired delta-log-loss against causal climatology with date-clustered z <= -1.65, and floors of n >= 8,000 rows and 45 events (B3). Status per the registry: Stage 1R FAILED on the holdout, which is now spent for this simulator generation; the parked feature head waits for at least 250 fresh OOS TD events before any v4 freeze; the forward Gates 1/2 (500 / 2,000 rows plus 40 events) stand; prices are strictly NULL; Stage 2 is not activated.

The combed field: 13 repo searches and 3 code searches (budget 14 and 4), crossing "triple double" / "triple-double" / "TD" with brier, log loss, calibration, walk-forward, probability, classifier, and then widening to NBA player-prop repos (calibration, Monte Carlo, simulation) because the TD marginals are PTS/REB/AST props. Code search turned up one repo that dedicates a whole pipeline to double-double/triple-double (NBA-DDTD-RESEARCH). Nine repos were read in depth; two more were looked at by tree and metadata only.

## 2. Headline verdict

**Pass on every model. Three small process borrows, all diagnostics for our own banks. Nothing here beats what we run, and nothing here is evidence about MOD-54's market.**

The public triple-double field is thin and weak. Two repos are student-grade classifiers that grade with F1 and ROC-AUC and never against a base-rate probability baseline. One is an in-game (live) predictor, a different market from MOD-54's pregame row. One is a throwaway prototype inside a French prediction-game app that does report Brier and log loss against a constant-rate baseline, which is the one honest instance of the discipline and which we already exceed (our baseline is a causal trailing-30 climatology shrunk to the bank rate; theirs is the training-set rate). The one serious dedicated DD/TD pipeline (bgoldman22-code/NBA-DDTD-RESEARCH) is mostly valuable as a cautionary parallel: its own audit files describe minutes leakage and catastrophic tail overconfidence on its TD model, and its TD bets are recorded as negative on simulated odds. No repo publishes a de-vigged market comparison for triple-doubles, because prices for the market are scarce for everyone.

## 3. Per-repo grades (in depth)

All numbers below are the repos' own claims as written in README or markdown files; none was reproduced.

### 3.1 bgoldman22-code/NBA-DDTD-RESEARCH (0 stars, no license, last push 2026-06-01, created 2025-11-14)

- What it is: DD and TD pipeline: gradient boosting (38 features), a multivariate-normal Monte Carlo (10,000 draws, empirical covariance, STL and BLK included), a minutes model, a backtest, a daily pick generator. A 60/40 blend of boosting and Monte Carlo is recommended for TD.
- Evaluation discipline: chronological 60/20/20 split after a fix; the backtest compares against simulated market odds the author invented (model probability times 0.95 or 0.90), so every edge number is by construction, and the author's own audit says so ("We literally don't know"). Real historical odds: none.
- Honest metrics vs flattering: test AUC 0.944 and Brier 0.0071 for TD (claims), no constant-rate or climatology comparison. AUC and "edge" are flattering for a 3% (their base rate) event.
- Contamination, from the repo's own audit markdown (claims, the code was not read): training used realized minutes as the minutes feature (fixed Jan 2025 per HONEST-MODEL-RESULTS.md, AUC 0.93 to 0.877 on DD); gate thresholds were first optimized on the test set (fixed). TD test-set edge after the fixes: -0.6% on 32 picks, with the recommendation "DO NOT BET TD".
- Calibration (CALIBRATION_INVESTIGATION.md, claims): overall TD calibration looked fine (mean predicted 2.62% vs actual 2.88%) while the high buckets were catastrophic: predicted 74% realized 9.1%, predicted 95% realized 12.5%, on 11 and 16 rows. The author's diagnosis: no calibration layer, rare class, gradient-boosting overfit.
- Doctrine: bets against (simulated) market odds and sizes with Kelly; no market input to the probability itself as far as the README shows. Compatible as a model in principle, but no evidence a model of this kind works.
- Activity: last push June 2026. License: none, so default copyright; ideas only.
- Grade: reject as a model (nothing to adopt, its Gaussian multivariate sim is cruder than the shared MOD-48 construction). Keep as a corroborating cautionary parallel, see B1 and B2.

### 3.2 lenoirmath122-dev/nba-pronos (0 stars, no license, last push 2026-12-27)

- What it is: a French NBA prediction-game app; one script, `Cadrage/Stats/scripts/train_doubledouble_model.py`, trains a disposable RandomForest classifier for double-double and triple-double (the script's own docstring calls it a throwaway second model).
- Evaluation discipline: temporal 80/20 split by date (not random), Brier and log loss on the test slice against a constant training-rate baseline, plus a predicted-probability bucket calibration table. Read directly (short, decisive): 16 rolling features (L5/L10 pts/reb/ast/min, rest, usage, true shooting).
- Useful lesson stated in a code comment: class_weight="balanced" wrecked predict_proba calibration (predicted probabilities 40 to 60 points too high in the top buckets), so it was removed.
- Weaknesses: one split, no results published in the files I read, no market, hyperparameters tuned by a helper not read. Not walk-forward.
- Grade: the best-disciplined of the small repos; no model to borrow. One guardrail (B3).

### 3.3 eduardo00-fv/nba-props-model (0 stars, license NOASSERTION, last push 2026-08-17; write-up repo, code private)

- What it is: per-game PTS/AST/TRB/3P forecasting (XGBoost, Monte Carlo with normal, Poisson and negative-binomial marginals, Platt scaling per market), graded on the 2025-26 playoffs (1,558 player-games, 220 players) strictly after every training row.
- Evaluation discipline: temporal split, never random, rolling features strictly before the row date. Reports MAE against L5 and L10 averages (beats them by only 2 to 4%, a tie on rebounds, and says so), Brier and log loss raw vs Platt. It states plainly that the Platt fit is in-sample and that the honest evidence is the Brier and log-loss column; live tracking of 260 selected forecasts at 62.3% is called a selected subset, not a model score.
- Best content: the minutes experiment (docs/minutes-experiment.md, not read, README summary only): true minutes cut points MAE 16.3%, but the available pregame absence signal reproduces true minutes at only 0.33 to 0.49 correlation, so the shippable gain is +0.09%.
- Not TD. No market comparison inside the written metrics (lines are used as thresholds). License NOASSERTION: ideas only.
- Grade: honest write-up, marginal-model quality bar; one diagnostic idea (B2).

### 3.4 RonTonPeso/nba_alpha_prop (0 stars, MIT, last push 2026-11-27)

- What it is: PTS/REB/AST forecasting (XGBoost, PyMC hierarchical Bayes, lineup shifts), shows model probability next to the Kalshi mid, "No bets, no EV claims".
- Evaluation discipline: README and model card describe point-in-time feature clocks (`event_time < as_of` and `available_at <= as_of`), MAE, Brier of P(stat >= line), calibration bins and error; calibration and Brier reports under docs/results (not read). The model card admits daily production still writes the baseline version and that the lineup effect was fit on one franchise's history.
- Doctrine: market mid is displayed, not an input as far as the card says.
- Not TD. MIT permits adaptation, but the one thing worth having is a design rule, not code (B2).
- Grade: well-disciplined portfolio project, process borrow only.

### 3.5 letonny/nba-player-prop-prediction "CourtVision" (0 stars, MIT, last push 2026-11-28)

- What it is: probabilistic PTS/REB/AST/3PM models (CatBoost, XGBoostLSS, NGBoost), 52 candidates evaluated, 26,649 test appearances.
- Evaluation discipline: chronological validation, SHA-256 artifact checks, forward SQLite tracking, and the README itself says the historical results are not forward evidence. But the headline is a 93.22% hit rate on 7,695 selections at a model probability threshold of 85% (average predicted 90.71%), on a season it calls "previously inspected"; no market baseline; 52 candidates scored on the same test season (selection on the eval). Hit rate is the flattering metric.
- Grade: reject as evidence; the honesty disclaimers are good, the number is not.

### 3.6 omedakbari/nba-edge-model (1 star, no license, last push 2026-12-09)

- HistGradientBoosting per stat, trained 2019-2024, validated 2024-25, tested 2025-26. Probabilities come from a Gaussian CDF with a rolling standard deviation, and a pooled-Brier grid search picked a single blend weight (L10 baseline 40 percent) across all stats, disclosed as a compromise.
- Backtest reported as hit rate by probability threshold; no market baseline; the blend weight was selected on the same audit set (112,422 picks). Normal marginals for counts. Not TD.
- Grade: reject; a hit-rate table with selection on the evaluation.

### 3.7 carlo88uy/NBA-Triple-Double-Prediction (0 stars, MIT, last push 2025-12-15)

- Logistic regression and XGBoost on Kaggle box scores with rolling features, undersampling and class weighting, "threshold optimization" for F1; grades are precision/recall/F1, ROC-AUC, confusion matrix. No Brier, no log loss, no calibration plot, no baseline probability. The README says only prior-game information is used (claim).
- Grade: reject; the undersampled/class-weighted design is the calibration trap lenoirmath's comment describes. Metrics are the wrong ones for a probability product.

### 3.8 timop26/triple-double-predictor (0 stars, no license, last push 2025-12-24)

- R pipeline plus a gradient-boosting model that predicts triple-double from prior-season stats and current in-game cumulative stats, deployed as a Streamlit app. In-game state means a live market, not MOD-54's pregame row. README returned 404; only the tree and the R overview were read. No evaluation found.
- Grade: out of scope; no borrow.

### 3.9 merrittocratic/nba-props (0 stars, no license, last push 2026-12-27)

- A raw capture repo: three Odds API snapshots per game (open, morning, close), Kalshi and Polymarket price pulls, an ESPN injury poll, immutable files and a manifest. No model. Relevance: its snapshot cadence (open, 11:00 ET, close minus 1 hour) and a daily credit cap are a plain template for how a forward-banked priced panel can be captured, which MOD-54's forward gates require. The sources listed carry no triple-double market.
- Grade: infrastructure pointer only; no code to take (no license).

### 3.10 Looked at by tree or metadata only (not graded in depth)

- praveenpuviindran/propedge (MIT, 1 star, last push 2026-03-16): Poisson and negative-binomial player-prop models with calibration and backtest modules (README 404). No TD.
- vemana05/sports-prop-prediction-engine (no license, 1 star, last push 2026-11-13): description claims walk-forward validation and a Monte Carlo parlay layer with a correlations module. No TD; README 404.

## 4. Borrow list

All are reimplementations from our own banks (the useful repos are unlicensed or the ideas are generic; nothing is code adoption). Each is a diagnostic or a checklist item, not a gate: the Stage 1R holdout is spent, so none of these can be graded on it, and any new gate must be preregistered before use.

**B1. Standing tail-bucket table in every TD grade (from NBA-DDTD-RESEARCH's calibration investigation).** The source model looked well calibrated overall (mean predicted 2.62% vs 2.88% actual) and was catastrophic above 25% predicted. For us, with a 0.5% base rate, ECE eq-width and the protocol slope can sit green while a handful of extreme rows carry the loss (we already saw this: nine rows at p >= 0.999 carried 28.1% of raw dev log loss before the frame repair). Specification: report, per arm, a fixed table of rows with predicted p in the bands [0.02, 0.05), [0.05, 0.10), [0.10, 0.25), >= 0.25, each with n, events, mean predicted, realized rate, and that band's share of total log loss. Settling test: run it on the repaired dev predictions already banked (16,560 rows, 73 events) and on the forward bank as it fills. Kill criterion for the borrow: if the table adds nothing the slope and ECE legs do not already show on dev, drop it. It is a diagnostic; promoting it to a gate would need a new preregistration.

**B2. Availability-stamp rule and an oracle-minutes ablation (from RonTonPeso's point-in-time clocks, eduardo00's minutes experiment, and the DDTD minutes-leak audit).** Two parts. (a) A mechanical audit that every frame column carries an available-at timestamp no later than tip-off, run as a unit check on the MOD-48 shared frames; we already check zero frame violations, so this generalizes it and would have flagged the team-scale exp_minutes constants as non-player values. (b) An oracle-minutes ablation: rerun the repaired sim conditioning on realized minutes, and compare the TD slope and log loss to the pregame-minutes run. The registry's repair and sigma-widening reports attribute the original slope miss to a minutes-frame defect and REB/AST dispersion; the ablation measures how much of the remaining Stage 1R slope miss (0.744) is minutes uncertainty (a structure target) and how much is marginal dispersion. Settling test: dev window and forward bank only (holdout spent). The ablation is an upper-bound diagnostic, not a candidate model, because realized minutes do not exist pregame.

**B3. "No reweighting" line in any v4 preregistration for the parked feature head (from lenoirmath's comment and carlo88uy's design as the counter-example).** State that no class weighting or undersampling is used, and that calibration is verified out-of-fold with the tail table from B1. Settling test: if the head is ever refit with balanced weights as a sensitivity row, the expected result is a slope collapse; one run settles it. Low cost, no value unless the head is revived.

Not borrowed: the DDTD multivariate-normal covariance simulator (our shared sim has count marginals and a measured coupled-vs-independence comparison, which showed no gain from coupling); any hit-rate, accuracy or F1 reporting; Platt scaling fit on the same forecasts it scores (eduardo00 flags it as in-sample itself; our links are fit on a disjoint fit window or out-of-fold); the 60/40 blends and pooled-Brier weight grids (selection on the evaluation).

## 5. Verdict on the rest

Nothing found beats what we run, and nothing found is a harness we lack. The strongest published TD-specific number in the field is an AUC with no baseline. Our protocol (causal climatology, paired date-clustered delta-LL, a calibration gate, sealed holdout with one-shot guard, preregistered amendments) is stricter than every repo read. The honest public state for this market is: no outside model has been graded against prices for triple-doubles, so there is no outside evidence about whether the row's forward Gates 1/2 can be cleared.

One external corroboration, labelled as a claim: the DDTD repo's markdown independently reports the same two failure classes our own diagnostics found (minutes information that does not exist pregame, and extreme overconfidence in the top probability bucket of a TD model). That raises the prior that these are the structural hazards of this market, not artifacts of our build. It does not change any of the row's results.

## 6. Briefs for owner contact

None. No borrow needs a license exception or any permission, so no brief was prepared and no owner was contacted.

## 7. What I did not check

- No code was read except the one short script in lenoirmath122-dev/nba-pronos. Everything else is README, markdown audit files, trees and API metadata, so every number above is a claim by its author. No notebook, model file or result file was opened, and nothing was run.
- Not read: eduardo00's docs/minutes-experiment.md, RonTonPeso's docs/results and docs/status, letonny's milestone documents, DDTD's train_model_v3.py and monte_carlo_sim.py, and the README of vemana05 and propedge (both 404).
- Search depth: 13 repo searches and 3 code searches. Code search hit lists are noisy (many results are sport-agnostic tools matching on generic tokens), and I looked in depth at only the hits that named double-double or triple-double. Repos that surfaced but were not opened (about 20 from repo search plus the code-search hits, see INVENTORY.md) could contain TD work that the search terms did not surface; GitHub repo search ANDs terms and returned empty for the Brier and walk-forward crosses.
- Forks, gists, Kaggle notebooks and non-GitHub hosts were not searched. Fresh repos pushed within the last days of the window may be missing from the index.
- The search surface says nothing about private or commercial triple-double models, including books' own TD pricing, which is the benchmark that actually matters and which only a forward-banked priced panel can measure.
