# Comb report: MOD-48 (NBA double-double / triple-double), public-repo field

Combed 2026-12-27 by a Sonnet comb worker under the github-model-comb method (SKILL.md steps 1-4). Read-only public inspection through the shared throttled cached GitHub helper. No clone, no code run, no repo owner contacted in any way. The full query record and every repo seen are in `INVENTORY.md` next to this report.

**Registry note owed.** I did not edit `beezy-docs/WORKSTREAMS.md` (50 workers; edits would conflict). The MOD-48 row owes a note pointing at this comb.

**Contradictions with the row text or cited reports:** none found. One corroboration: the row's FRAME-MINUTES REPAIR and SIM TAIL DIAGNOSTIC (Dec 15, 2026) describe a minutes-input defect that saturated the 10+ marginals and produced tail overconfidence. The best DD-specific public repo found (section 2.1) documents the same family of defect (a minutes input that was not pre-game) and the same tail-overconfidence signature in its own audit files. That supports the row's diagnosis; it does not change it.

## Headline verdict

**PASS on adoption. Three small idea-level borrows (all reimplementations, all settled on dev or forward data, none touching the spent v1 holdout or the sealed v2 holdout). Nothing found beats or displaces what MOD-48 runs.**

What the row is: a dedicated NBA double-double (and carried triple-double) probability model. One simulated night per player-game, with script/pace and minutes drawn once and shared across points, rebounds and assists; a Gaussian copula on measured conditioned correlations; a causal calibration link (v1 static post-link intercept, v2 strictly causal rolling logit intercept, frozen, not graded). Its bars are B1 (paired log-loss gain vs causal climatology and vs the prototype coupled arm), B2 (ECE, |bias|, slope, bias-repair) and B3, per the registry. Market odds are benchmark and witness only, never an input. Status per the row: v1 holdout graded once, B1 PASS, B3 PASS, B2 FAIL by 0.03pp on the bias-repair sub-clause only; v2 frozen and waiting on a fresh sealed holdout; forward BestBook banking owed.

What the public field looks like: 14 repo searches and 4 code searches surfaced no public repo that publishes a calibrated pregame double-double probability graded against de-vigged double-double prices. The DD/TD-specific repos are portfolio-grade classifiers (random forest, gradient boosting, logistic regression) scored on accuracy-style or single-split metrics, or an in-game predictor; the one with the most honest write-up (section 2.1) states that its own backtest used invented market odds. The serious NBA prop repos (sections 2.5 to 2.9) cover points, rebounds, assists, threes and combos, not double-doubles. The strongest of them (a possession simulator, section 2.5) reports in its own words that it does not beat DraftKings and that its raw simulated probabilities are too confident at the book's line, which is the failure class MOD-48 has already measured and is repairing.

## 1. How the comb ran, and how deep

14 repo searches and 4 code searches (the full budget), crossing the market vocabulary (double-double, triple-double, DD/TD, player_double_double; league qualifier NBA) with the strength vocabulary (brier, log loss, calibration, walk-forward, CLV, monte carlo). Bare domain sweeps were run as well. The query record is in `INVENTORY.md`. 10 repos were inspected in depth; 2 more had a README read at the screening stage (listed as README-only in the inventory); the rest are metadata or search-hit only.

Search-surface finding worth keeping for the next sweep: GitHub repo search ANDs terms, so the DD-specific and metric-specific crosses ("double double brier", "nba double-double calibration", "triple double log loss", "nba props brier", "nba prop betting clv") returned zero or one repo, while plain domain terms ("nba double double", "nba triple double") returned mostly API wrappers, podcasts and n-back apps. The best DD/TD find (NBA-DDTD-RESEARCH) surfaced only through code search on `player_double_double odds`; the French RF classifier surfaced only through code search on `triple_double calibration` (the fourth code search, `double_double log_loss`, returned nothing). Both surfaces are needed, as the SKILL field note says.

## 2. Per-repo grades (in depth)

Everything below is read from READMEs, trees and a few short named files. Numbers are the repos' own claims unless I say otherwise; I verified none and ran nothing.

### 2.1 bgoldman22-code/NBA-DDTD-RESEARCH (the only DD/TD-dedicated research repo found)

- Facts: 0 stars, no license (default copyright), last push 2026-06-01, created 2025-11-14, about 5 MB, not archived. Isolated research workspace split off a live prediction site.
- Method (README claims): copula-based DD/TD from marginals over points, rebounds, assists, steals, blocks; a calibration trainer; a Python gradient-boosting classifier path with a "walk-forward backtest with P&L"; a minutes model and a correlated Monte Carlo script.
- Evaluation discipline: mixed, and unusually candid. The repo carries its own audit files. DATA-LEAKAGE-AUDIT.md (read) states the training frame set `proj_minutes` equal to the actual minutes played (a future-information leak), that the backtest used made-up market odds (`market_prob = model_prob * 0.95`), and that the claimed edges are therefore speculative. HONEST-MODEL-RESULTS.md (read) reports the post-fix claims: DD test AUC 0.8772 (down from an inflated 0.93), Brier 0.0513; TD AUC 0.9442; a 60/20/20 chronological split with gates tuned on validation; DD "actual edge" 28.8% on 306 picks (against simulated odds, which the same file flags as unverified); TD edge -0.6%, "do not bet TD". CALIBRATION_INVESTIGATION.md (read) reports, on a 2024-25 validation slice (n=2,881 at 20+ minutes), a DD model calibrated overall (mean predicted 8.10% vs actual 8.75%) but badly overconfident from the 40% band up (50.2% predicted, 20.5% actual, n=44; 77.9% predicted, 26.3% actual, n=19), and a TD model that says 74-95% where the actual rate is 9-12.5% (n=11-16 per band). Their stated root cause is no calibration layer.
- Baselines and the market: no de-vigged market baseline (invented odds in the backtest), AUC and hit rate as headline metrics; Brier reported but no climatology skill score. An internal date inconsistency exists (the audit is dated November 20, 2024, in a repo created 2025-11-14); I note it, I do not resolve it.
- Doctrine: model is market-free (inputs are box scores); the backtest's invented market is a flaw in the grading, not a market input to the model. Compatible as a model family, unusable as evidence.
- Contamination: self-disclosed minutes leak (fixed per the repo's claim; I did not verify the fix); the audit also flags a mild issue with the chronological split. The calibration file shows the high-probability bands rest on 11-47 rows.
- Activity: stale since 2026-06-01. License: none.
- Grade: honest about its own failures, no usable strength evidence. Its value to us is as a corroborating failure record (borrow B3 below) and as confirmation that tail overconfidence is the default failure of uncalibrated DD/TD classifiers.

### 2.2 lenoirmath122-dev/nba-pronos (French personal project; DD/TD classifier script read)

- Facts: 0 stars, no license, last push 2026-12-27, created 2026-07-18, about 28 MB, no description.
- Method (named file `Cadrage/Stats/scripts/train_doubledouble_model.py`, read in full, 5,775 chars): random forest classifier on 16 pre-game features (5- and 10-game rolling points, rebounds, assists, minutes; home, rest, back-to-back; true shooting, usage, plus-minus; games missed since last), temporal 80/20 split, a tuning helper, no class weighting.
- Evaluation: log loss and Brier on the test fold against a constant-rate baseline (a climatology-style reference, the right shape), plus a reliability table by predicted-probability band (0-5%, 5-10%, 10-20%, 20-35%, 35-50%, 50%+). One temporal split, not walk-forward; whether the tuner sees the test fold is not visible from the file. No market comparison in the file.
- A useful note in the code comments (claim): they found on 2026-08-20 that `class_weight="balanced"` made predicted DD/TD probabilities overconfident by roughly 40 to 60 points in the high bands and removed it. That is a second public instance of the class-balancing-breaks-calibration failure.
- Doctrine: market-free. Activity: pushed today. License: none.
- Grade: the cleanest small DD classifier seen in form (proper scores, constant-rate baseline, bucket table), but one split and no numbers read, so no strength evidence. Nothing here is a construction MOD-48 lacks.

### 2.3 carlo88uy/NBA-Triple-Double-Prediction

- Facts: 0 stars, MIT, last push 2025-12-15, created 2025-12-10, about 416 KB, one notebook, data not included (Kaggle box-score file).
- Method (README claims): logistic regression and XGBoost on rolling-average features, with undersampling and class weights to handle imbalance, and decision-threshold optimization for F1; evaluated by ROC and classification reports on a held-out test set (image files in the tree).
- Grade: accuracy-style metrics (ROC, F1, thresholds) with class rebalancing, which by construction does not produce calibrated probabilities. No Brier or log loss named in the README, no baseline, no market. Fail on the rubric for our purposes. MIT, so reimplementation is unrestricted, but there is nothing to take.

### 2.4 timop26/triple-double-predictor

- Facts: 0 stars, no license, last push 2025-12-24, created 2025-06-29, about 11 MB; the README fetch returned 404 (there is no README file), so I graded from the description, the tree and `R/overview.md` (read).
- Method: an in-game triple-double predictor. R scripts build cumulative box scores per play from play-by-play, add scoring margin and game attributes, drop the last 30 seconds and the plays after the player achieved the triple-double, and attach prior-season statistics; gradient boosting in a notebook; a Streamlit app. A live-state model, not a pregame probability, so it is not comparable to MOD-48's pregame target.
- Grade: unknown evaluation (notebook and model pickle not read), no README, not pregame. Pass.

### 2.4b dhruvubh/JordanPooleLogisticRegression (screened from metadata only, not counted in depth)

A single-player logistic regression in R (GPL-3.0, 0 stars, last push 2024-11-17). Single player, tiny, GPL. Pass.

### 2.5 supremedean/PBP-data (NBA possession simulator; report read)

- Facts: 0 stars, no license, last push 2026-12-28 per the API (created 2026-12-24, three days old), about 64 MB, no description. `nba/REPORTS.md` (written 2026-12-25) read to about 12,000 chars.
- Method (report claims): a possession-by-possession NBA game simulator (10,000 games in about 5 seconds) producing full distributions for points, rebounds, assists, threes, steals, blocks and combinations; minutes regression with a separate did-not-play chance; lineup and injury handling; data from the SportsDataverse hoopR release files (CC BY 4.0 credit required) and ESPN.
- Evaluation discipline: strong by public standards. Tested on the 2026-27 season to date (2026-10-20 to 2026-12-23), 26,966 props from 280 games, against DraftKings last listed lines and prices (which the author says look like closes but are not timestamped). Brier by prop. The author states the test season was used more than once (the report counts four looks) and marks games from 2026-12-24 on as the clean test. Season-level settings were fitted on 2023-24 to 2025-26, so older seasons flatter it slightly (author's note). Players listed as injured are taken from the box score, which the author flags as mildly flattering.
- Result (claims): simulator Brier 0.2519 vs their site model 0.2560 vs DraftKings 0.2470 (0.2511 with lineups, after later repairs); does not beat the book by 5.6 standard errors; betting every disagreement would have lost 5.0% per bet; "There is no betting edge here." Raw simulated probabilities are too confident at the line (props called 27% went over 42%). Central-interval coverage on the sim marginals: the 80% range held 79-82% and the 50% range 50-52% on all ten props (8,432 player-games per prop, 12+ minutes).
- Doctrine: two market contacts. Game scores are "aimed at the closing line" (the simulator is conditioned on the market spread and total), and the headline calibrated score comes from blending the simulator with the book (only about 10% of its disagreement with the book is believed, learned day by day). Both are market-as-input constructions: incompatible as a model for us, usable as a harness and diagnostic reference.
- The ten props listed do not include double-doubles or triple-doubles.
- Activity: very active and very new (3 days old, edits through 12-26 in the report). Unstable ground for citing numbers. License: none (default copyright; ideas only).
- Grade: honest, careful, null on edge; the most relevant outside evidence that a shared-driver possession simulator is overconfident at the book line before calibration. A grading-harness and diagnostics reference, not a model borrow.

### 2.6 Rodantmat/Alphadog (NBA prop ladder calibration; one short file read)

- Facts: 0 stars, no license, last push 2026-12-28 per the API, created 2026-05-18, about 1 GB, description is the MLB prop-line engine; the NBA material lives under `nba/`.
- Evidence read: `nba/research_quad_cal.py` (first 3,500 chars) and the opening of `nba/NBA_COMPASS.md`. The study script lists `double_double` among its default props. It runs, per prop and side, a walk-forward by month: fit on all legs strictly before month m a logistic recalibration of the stored probability on its logit, with a ridge pull toward identity (strength LAM, defaults 100, 1000, 5000), in three variants (SHIFT = intercept only, PLATT = intercept and slope, QUAD = plus a quadratic term), applied to month m, and reports the log-loss delta by season with an ALLNEG / mixed flag. The docstring cites a "CalArena 2026 benchmark" (arXiv 2605.30188) as motivation; I did not verify that citation.
- What I could not see: what the stored `final_hp` probability is built from (whether it blends market prices), the results of the study, or whether the double-double prop here is two-sided priced. The compass file lists market boards and ladders as part of the system, so a market-input design is plausible but unverified.
- Doctrine: unknown. Contamination: the recalibration protocol itself is leak-clean as written (month m fit on strictly earlier legs), but the stored input is unexamined.
- License: none. Grade: a process reference only. The recalibration ladder is a textbook construction and is specified below as a reimplementation.

### 2.7 merrittocratic/nba-props

- Facts: 0 stars, no license, last push 2026-12-27, created 2026-10-24, about 3 MB. The README is a capture pipeline (snapshots of sportsbook prop lines and Kalshi and Polymarket prices, written byte-for-byte, with a manifest), not a model.
- Relevant evidence (a decisions file, read): on 2026-10-25 they skipped steals, blocks and double-doubles on Kalshi (`KXNBA2D` 26 open markets with 5 having any volume, `KXNBA3D` 8 open and 1 with volume) because those series were nearly untraded and they had no sportsbook line captured for them to compare against. That is a dated, single-snapshot claim from one 7-game slate. It supports MOD-48's plan that the BestBook tape, not a public exchange, is where double-double prices are priced and graded forward.
- Grade: capture infrastructure only; its capture discipline (immutable raw files, credit guard, manifest) is generic. No double-double model. Pass.

### 2.8 anaborne/kalshi-prop-calibration

- Facts: 0 stars, MIT, last push 2026-09-23, created 2026-08-29, about 4.8 MB. A pre-registered study of whether a forecast built on free public data beats the Kalshi mid-quote on NFL and NBA props (87,053 scored observations, game-clustered intervals, 100 offline tests, a leak audit).
- Result (claims): headline null. The forecast passes its pre-registered gate in sample (pooled Brier skill +0.0114, game-clustered 95% CI [+0.0027, +0.0205]) but loses (-0.0219) on the 82.7% of observations where the exchange was two-sided. The methodological finding: `(yes_bid + yes_ask) / 2` is not a probability when one side is absent (16.0% of scored observations), and that pseudo-price alone can flip the sign of a headline skill score.
- Doctrine: model is free-data only; the market is the benchmark. Compatible. No double-double market in scope (strike ladders on points, rebounds, assists and similar).
- Activity: quiet since September; MIT.
- Grade: strongest process hygiene in the field (pre-registration, game clustering, reproducible offline, publishes its own errors), and directly on point for how a price grade can be fooled. Borrow B3 below.

### 2.9 eduardo00-fv/nba-props-model and johnshun001/nba-props (README-level)

- eduardo00-fv (0 stars, license field NOASSERTION, last push 2026-08-17): write-up only, implementation private. Four XGBoost regressors plus Monte Carlo plus per-market Platt scaling for points, assists, rebounds, threes over a 2025-26 playoff holdout (1,558 player-games). Claims: raw probabilities overconfident by 4 to 11 points (for example 66.5% called on threes vs 55.3% observed); Platt calibration is fitted in-sample on the same forecasts (the author says so) with a weekly refit in production; MAE gains over a 10-game average of 0.1% to 3.5%; a "true minutes" feature cut points MAE by 16.3% but the pre-tip absence signal reproduces it at only 0.33-0.49 correlation, worth +0.09% when measured causally. No double-double market. Grade: candid, small, in-sample calibration; its minutes ablation is the useful piece (B3).
- johnshun001 (0 stars, no license, last push 2026-09-09): pooled quantile ensemble for points, rebounds and assists, strict shift(1) leakage control, fail-closed NOT_READY gates, promotion requires a CLV gate and a calibration gate. By its own status section it cannot place bets (one day of odds, probability calibration not fit). MAE only. No double-double. Grade: discipline matches ours (fail closed), no evidence.

### 2.10 Screened but not graded in depth

Syrreall/nba-model (game-level and props, README read: its own walk-forward finds the model does not beat the closing line, market log loss 0.619 vs model 0.634 per its table; props not tested against prop prices; no DD), RonTonPeso/nba_alpha_prop (MIT; README read: forecasts points, rebounds and assists against Kalshi mids, "No bets, no EV claims", Brier reports in docs; no DD), vemana05/sports-prop-prediction-engine and praveenpuviindran/propedge (README 404; metadata and tree only; propedge is 3 KB). See `INVENTORY.md`.

## 3. Borrow list

All items are reimplementations from our own banks and data; none of the repos above permits code adaptation (license none, or irrelevant). Each is mapped to MOD-48 and carries a settling test. None touches the spent v1 holdout (never re-graded) or the sealed v2 holdout (its gate fires once, on fresh data, with Luc's authorization).

**B1. Central-interval coverage check on the simulated marginals (source idea: supremedean/PBP-data).** Serves: the preregistered REB/AST sigma widening that the row's FRAME-MINUTES REPAIR names as the next step (target dispersion ratio about 1.18 on repaired draws). Reimplement: for each of PTS, REB, AST, compute on dev repaired draws the share of realized values inside the simulated 50% and 80% central intervals, for players at 12 or more simulated minutes. Settling test: preregister a band before any widening (their own observed spread, 79-82% and 50-52%, is a reasonable reference; our band is ours to set on a dev split) and require REB and AST to move into it after the widening while PTS stays in it. This is a marginal-level check that complements, and does not replace, the dispersion ratio. Cost: a few lines on banked draws. Priority: highest of the three, because the widening is the live next step.

**B2. Pre-quote integrity line on the forward price grade (source idea: anaborne/kalshi-prop-calibration).** Serves: the forward BestBook grade (gates at 150 and 500 settled lined player-games) and the MOD-54 price columns. Reimplement: report, with any priced grade, the share of observations that are one-sided or stale, grade the two-sided subset on its own, and show the sign of the headline skill score with and without the one-sided rows. The row's documented Power de-vig from two-sided line-1.0 pairs (70,172 per-book two-sided pairs recorded in the panel audit) already avoids the mid-quote artifact, so this is a confirm-and-report item, not a defect found. Settling test: at the 150-game calibration read, the two-sided-only skill score and the all-rows score must agree in sign; if they do not, the one-sided rows are excluded and the exclusion is stated.

**B3. Realized-minutes leak canary in the frame gate (source idea: NBA-DDTD-RESEARCH and eduardo00-fv).** Serves: the frame validation gate (V1 through V4) added in the FRAME-MINUTES REPAIR. Those checks catch an out-of-range or constant-fallback minutes value; neither public repo's failure (realized minutes standing in as the minutes feature) would be caught by them. Reimplement: per window, compute the correlation between the frame's `exp_minutes` and realized minutes and compare it to the same figure from the fit window; also run a one-time ablation that injects realized minutes into the sim and confirm the logged log-loss gain is implausibly large relative to the causal frame, so the canary is shown to be live. Settling test: the canary passes on the repaired frames and fails on a deliberately leaked frame. The row's own dependence diagnostic conditions on realized minutes by design as a measurement, not an input; this item checks that the distinction holds in every build.

**B4 (contingency only). Slope and quadratic ladder against the v2 shift layer (source idea: Rodantmat/Alphadog).** MOD-48 v2 is already the SHIFT variant (rolling intercept, 180-day half-life, kappa 200, step cap 0.12) with a frozen artifact. A PLATT or QUAD ladder with ridge-to-identity would only be warranted if forward calibration shows a slope problem, which the dev check on repaired draws (slope 0.926, inside the [0.85, 1.15] bar) does not currently show. If it ever becomes warranted: a preregistered ladder of at most 3 forms by 3 ridge strengths (9 variants, so a multiple-testing penalty applies), month-by-month walk-forward on dev, paired log-loss delta with a game-day cluster bootstrap, adoption only if the interval excludes zero after the penalty, and v2 stays frozen until Luc authorizes a v3. Do not run it for its own sake.

No borrow is proposed from the classifier repos (2.1-2.4): a random forest or boosted classifier on rolling averages is a strictly weaker construction than the shared-draw simulator with the measured copula, and none of them reports a calibrated pregame DD probability against de-vigged DD prices.

## 4. Verdict on the rest

Nothing in the public field beats what MOD-48 runs, and no public repo provides a de-vigged double-double price comparison to measure against. The independent corroboration that is useful: three separate public efforts (NBA-DDTD-RESEARCH, eduardo00-fv, supremedean/PBP-data) reproduce the two failure classes MOD-48 has already measured and is fixing, namely a minutes input that is not pre-game and raw simulated or classified probabilities that are too confident in the tail. One DD model (NBA-DDTD-RESEARCH) found its own backtest odds were invented, which is the trap the MOD-48 plan avoids by grading calibration only until a priced panel passes its audit. The honest summary: the field is thinner and weaker than the other NBA families, double-double prices are not publicly captured anywhere I found (the one public decision note, from merrittocratic/nba-props, says Kalshi double-double series are nearly untraded), and the borrows are refinements to checks MOD-48 already runs.

## 5. Briefs for owner contact

None. No borrow needs permission: every item is a reimplementation of a generic technique on our own banks. (If Luc wants the unlicensed NBA-DDTD-RESEARCH minutes-ablation or the supremedean/PBP-data report adapted rather than reimplemented, that would need the owner's permission and a four-part brief; I do not recommend it, the items are small and reimplementable.)

## 6. What I did not check

- No code was read except one short named file (`train_doubledouble_model.py`, plus the first 3,500 characters of `research_quad_cal.py`). No repo was cloned and nothing was run. Every metric above from a README or report is the author's claim, unverified.
- Notebooks (carlo88uy, timop26) and model files were not opened; their reported metrics are unseen. NBA-DDTD-RESEARCH's `ddtd/` scripts were not read, so its copula and calibration code are graded from its own documents only.
- Rodantmat/Alphadog is about 1 GB and mostly an MLB engine; I read only the NBA compass opening and one study script, so whether its double-double probability uses market inputs is unknown.
- supremedean/PBP-data is three days old and changing daily; its numbers may be stale by the time this is read, and its test season was looked at repeatedly by the author's own account.
- Search depth limits: 14 repo searches and 4 code searches. Names like "dd/td", "dubdub", "DD%" and non-English phrasing were not tried. Candidate repos seen only in code-search hits (for example bgoldman22-code/RRMODEL's `scripts/nba/ddtd/`, kailutherking/sharpstats-pro, Rithvik09/NBA-Player-Props-Analyzer, d-anielcode/NBA-player-stat-forecasting) were not opened. Private repos, papers, Kaggle notebooks and blog posts are outside the method.
- Star counts, last-push dates and licenses are the API fields as of 2026-12-27. Two repos show a last push of 2026-12-28, which is a timezone artifact of the API date and not a claim I verified.
