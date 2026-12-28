# Comb report: MOD-44 (nhl-pp-points-thick), public NHL power-play-points models

Combed 2026-12-27 by a Sonnet worker on branch beezy-ops/sonnet-comb-mod44, using the shared read-only GitHub helper (search, metadata, README, tree, one results file). Nothing cloned, no code read beyond one repo's published scorecard file, no repo owner contacted. The full query record and every repo seen are in `INVENTORY.md` next to this report. The row's registry note for this comb is owed (WORKSTREAMS.md was not edited by this worker, by instruction).

Contradictions with the row text or cited reports: none found. The row says no historical PPP price panel exists and that grading is forward-only; nothing found in the public field contradicts that (no repo carries a PPP price history, and none prices a player power-play-points market at all).

## Plain-language summary

MOD-44 is our dedicated bottom-up model of an NHL skater's power-play points (PPP): a Negative Binomial count with a team PP-opportunity exposure leg and player PP-role features, graded forward-only against the de-vigged BestBook tape, with market prices as the witness and never an input. It is built and the forward panel has crossed Gate 2 (516 settled player-games at the Dec 11 wrap-up), but the first holdout grade is spent and was below bar in both tiers (multi-book -0.03295), and the paired PP-TOI dev evaluation is staged and waiting on the shared backfill.

I combed GitHub for public models that predict this market or its building blocks and report their own strength. **The field is thin and nothing beats or even approaches what we run.** Nobody publicly models player PPP as a market. The closest things are one team-level PP-goals Poisson CLI, one MIT-licensed props model that grades itself on lines it synthesized from the same game logs, and one genuinely honest NHL shots-on-goal repo (a different market) whose process is worth copying. **Headline verdict: pass on every model; borrow three small process and baseline items; no owner contact needed.**

## Verdict on the market itself

- No repo found trains or grades a player PPP prop against book prices. The searches that name the market ("nhl power play points", "nhl powerplay points prediction", the code search for the field name) returned a Power BI dashboard, a team-goals CLI, an academic power-play-goals classifier, and API-wrapper docs. The market is absent from the public field.
- The strongest honest repo in the NHL prop space (nicrocc6/NHL-SOG-Model, shots on goal) reports, by its own scorecard, that its model only ties the book on log loss. That is the same prior we already hold: public-data NHL prop models roughly tie the market at best. It supports, but does not prove anything about, MOD-44's below-bar first holdout.

## Per-repo grades (inspected in depth, 9)

Evaluation claims below are README or scorecard claims unless stated; no code was read and nothing was run.

### 1. nicrocc6/NHL-SOG-Model (shots on goal; the best find, wrong market)
- Metadata: 0 stars, no license (API null, so default copyright: ideas only), created 2026-11-11, pushed 2026-12-27, daily GitHub Actions job. Python.
- Market and construction: SOG, not PPP. Gradient-boosted Poisson mean with a Negative Binomial layer (dispersion alpha about 0.06 claimed), TOI x rate x matchup features, season-level drift rescale fit out of sample on the last 30 days. Every feature claimed to use only prior games.
- Evaluation: genuinely good discipline. Train 2022-23 and 2023-24, scale and dispersion fit on 2024-25, test on 2025-26 (46,061 games) and 2026-27 to Nov 19 (12,463), log loss reported at three lines against a naive last-15 baseline and a structural TOI x rate baseline (claims: GBM 0.6072 vs naive 0.6224 at over 1.5). It then tracks the forward result honestly: logs every priced prop with the book's opening and closing no-vig price, and publishes `results/SUMMARY.md`. As read on 2026-12-27 (the repo's own scorecard, not independently checked): model log loss 0.6831 vs FanDuel closing 0.6835 over 1,235 graded props (a tie, within noise), and its raw-model picks show +4.6% ROI (184 bets) with average CLV -2.9% and the line moving the bettor's way 31% of the time. The author reads that pattern as the market catching up on news, and pre-registered a keep-or-kill rule (after 400 graded props: keep only if model log loss beats the closing line AND blend picks average positive CLV); at 148 of 400 both conditions are failing.
- Doctrine: the model itself is market-free, but the repo's pick rule since 2026-12-22 is a 50/50 blend of model and no-vig market, which is incompatible as a model under our doctrine. It is a process borrow only.
- Contamination: none visible from the README (strict prior-games features, out-of-sample scale). The in-sample "before the switch" blend record is labeled in-sample by the author.
- Also useful: it tested power-play time as a SOG feature and dropped it (claimed change in backtest log loss 0.0003, because total TOI already captures it). That is a SOG result; for PPP the PP share is the target's own driver, so it is a caution about the queued PP-TOI evaluation, not evidence against it.
- Grade: **honest and well run; wrong market; process borrow.**

### 2. TproProgramming/NHL_Powerplay_Betting_Model (team PP goals)
- 0 stars, no license, created and pushed 2026-03-02, 43 KB. A manual-entry CLI.
- Market: team power-play goals over/under 0.5, not player PPP. Construction: expected PP opportunities = opponent penalties taken per 60; conversion rate = average of the team's PP% and the opponent's PK failure rate; Poisson lambda = opportunities x conversion; edge = model probability minus book implied probability, flagged at 2%.
- Evaluation: none. No backtest, no Brier, no calibration, no results; the README's own limitations say season-to-date noise early on and no goalie or ref adjustment.
- Grade: **an un-graded naive baseline, but exactly the shape of a minimal exposure leg.** Idea-only (no license). Useful only as a naive comparison arm (borrow 2).

### 3. eembach/nhl-prop-model-go (multi-market CLI, includes PP points)
- 0 stars, license field null (README says MIT but the tree shows no LICENSE file; treat as unlicensed), created and pushed 2026-02-02. Go.
- Construction (claims): hierarchical Poisson-Gamma for SOG, zero-inflated NB for hits/blocks/PIM, Poisson-Binomial mixture for points, a five-script game scenario engine with a "Special-Teams" script that prefers PP Points overs, scenario-conditioned correlation pairs, guardrails (PP1 required for assist props, TOI minimums, no depth-role overs). Uses MoneyPuck xG data, which our own notes record as ruled out on commercial-use grounds. Odds input is manual. Has a post-mortem system with CLV fields in its picks table.
- Evaluation: the README reports no results, no Brier or log loss, no calibration numbers. A backtest package exists in the tree (`internal/backtest`); I did not read it.
- Doctrine: scenario rules and guardrails are hand-set heuristics; not a fundamentals-fit model.
- Grade: **un-evidenced heuristic stack; pass.** The one idea worth noting is a PP1/PP2 unit tier as a role feature, which we already cover (share of team PP goals, PP shot share, and the queued PP-TOI features).

### 4. mgiancola9/nhl-props (DuckDB warehouse, calibrated XGBoost, points/goals/assists/SOG)
- 1 star, no license, created and pushed 2026-09-11. Models listed in the tree include `has_point_xgb` with an isotonic-style calibrator, SOG regressor, and a Kalshi and Polymarket EV finder.
- Evaluation: the README documents ingestion only (NHL API plus MoneyPuck season files); it reports no backtest results. The tree has `backtest/`, `grade_model_plays.py` and `validate_team_bets.py`, but nothing readable at README level says how or whether it is graded.
- Doctrine: EV detection against live market pricing; whether the market is a model input is not visible. MoneyPuck dependency (ruled out for us).
- Grade: **no evidence offered; pass.** It models "has point" (Points), not PPP.

### 5. LeSingh1/edge-nhl (MIT)
- 0 stars, MIT, created and pushed 2026-06-07, 8 KB: a calibrator JSON and four small JS files.
- Evaluation (claims): "92.3% accuracy, Brier 0.060, log loss 0.217, baseline 0.281, +22.8% lift" on a held-out 3.05M rows. The rows are **15.2M lines the author synthesized from real game logs**, so the test grades a model against thresholds derived from the same player's own history, not against real book lines. Accuracy of 92.3% on such rows is flattering by construction, and the repo itself says the scraping pipeline and raw rows are not here. The model is a recency-weighted normal over a game log with an isotonic correction, clamped to plus or minus 0.20.
- Grade: **flattering metrics on synthetic lines; not a benchmark.** MIT license, but nothing worth adapting; no PPP.

### 6. BenettDervishaj22/NHL-Power-Play-Goals-Project (academic)
- 1 star, no license, created and pushed 2025-12-08. R Markdown, one partial 2023-24 season, Logit, Probit and XGBoost compared with accuracy and Brier plots (images only; the README has no numbers).
- Grade: **class project on a partial season, shot-level PP goal classification, not a count model; pass.**

### 7. hatchey/NHL-Big-Data-Cup-2026 (power-play tactics, Markov chains)
- 1 star, no license, created 2026-03-16, pushed 2026-04-03. Tracking and event data, discrete-time Markov chains for offensive-zone puck movement during power plays; outputs shot and giveaway probabilities.
- No betting, no calibration against outcomes at the player-game level. Grade: **tactical analytics, not applicable; pass.** (It might inform a future PP-unit quality feature but needs tracking data we do not have.)

### 8. forfexes/prop-hunter
- 0 stars, no license, pushed 2026-12-28 (API timestamp), 112 MB, many workflows. A multi-sport prop-card and Telegram pipeline built around book price consensus (`fair_prob` from per-book no-vig). Includes NHL result collectors.
- Doctrine: the pick probability is market consensus by design, incompatible as a model. No evaluation metrics in the README. Grade: **market-derived pipeline; pass.**

### 9. 7dhbgcyzyc-cyber/propedge-model
- 0 stars, no license, pushed 2026-12-27. A dashboard that compares feed prices with an empty `projections.csv`; the README states it is not a validated prediction engine and claims no edge. Grade: **no model; pass.**

(Seen in results but not inspected beyond metadata: Kalaganoff/Nhl-props-beta, griffinmacnaughtan/powerplai, vineetsagar23/Game-On-NHL-Players-Stats-Dashboard, tarapanic/NHL-live-win-probability-simulator, TrentRice/pwhl-breakeven-breakaway, api-evangelist/wager-api. powerplai was read at README level: an LLM-copilot platform with a 6-factor weighted scoring model on MoneyPuck data; reject.)

## Borrow list

All reimplementations from our own data; nicrocc6 and Tpro are unlicensed so ideas only. None needs the owner's permission.

1. **Forward scorecard in the repo's form: model log loss vs book closing no-vig, with CLV beside ROI, per tier (from nicrocc6).** Serves MOD-44 forward grading. The idea is that a positive ROI with negative CLV and a line that moves against you most of the time is the signature of a stale-information edge, not skill; report CLV (open to close) next to ROI on the panel so a lucky ROI cannot be read as a result, and show the 50/50 model-plus-market blend as a labeled diagnostic row only (never served, never an input). Settling test: on the existing forward panel (516 settled lined player-games at the Dec 11 wrap-up, multi_book and single_book_only separate, power de-vig witness), confirm the panel carries opening and closing snapshots for CLV; if it does not, record that as a tape gap; then add the two columns to the per-tier grade output with no change to the frozen gate rules. Claim rule stays n >= 100 with CI entirely above zero.
2. **Naive team PP-goals baseline arm for the exposure leg (from Tpro).** Serves MOD-44's exposure leg and the shared MOD-42 script layer. Reimplement opportunities = opponent penalties taken per 60 and a blended PP%/opponent-PK-fail conversion as a Poisson team PP-goals count, and use it as the naive comparison on the dev split. Settling test: paired delta log loss, day-clustered bootstrap interval, of the fitted exposure leg versus this naive baseline on team PP goals per game in the dev window; if the fitted leg does not beat it with an interval excluding zero, the exposure leg is not earning its complexity. Cheap, and it is a sanity floor, not an expected win.
3. **Season-level drift rescale set out of sample (from nicrocc6).** Serves MOD-44 dev-OOF calibration (the dev gate that sealed the holdout on slope and ECE). A one-parameter rescale of the NB mean to match the latest season's PP-goal environment, fit on a trailing 30-day or prior-season window, scored as a variant row. Settling test: a dev-OOF variant, paired delta log loss with day-clustered interval, kept only if the interval excludes zero (the single-variant bar our hillclimb already uses); PPP environment shifts with league penalty rates, so this is where it could matter.

## Verdict on the rest

Nothing found beats or matches what we run, and nothing in the public field is evidence for or against a PPP edge. The closest honest public analogue (SOG on public NHL data) ties the closing line on log loss, which is the prior the row's own spent holdout already agrees with. No public repo has a PPP price history, a PPP model graded against one, or a power-play exposure construction richer than our own. Pass on adoption of everything; borrow the three small items above, in that priority order, as process and baseline checks. The queued PP-TOI paired dev evaluation (w2-32, staged behind the w2-30 backfill) stays the live next step; nothing here replaces it.

## Briefs for owner contact

None. No borrow needs anyone's permission because nothing will be copied; the two repos whose ideas are borrowed are unlicensed (default copyright) and are reimplemented from our own banks with the sources credited here.

## What I did not check

- No repo code was read and nothing was run. All evaluation numbers are README or scorecard claims (the nicrocc6 scorecard was read as published on 2026-12-27 and is the repo's own, unverified).
- The eembach backtest package and the mgiancola9 grading scripts were not opened; their evaluation depth is unknown beyond the READMEs.
- Search depth: 14 repo searches and 2 of the 4 code searches ran; the last two code searches ("nhl points over under brier", "nhl ppp prop") were refused by GitHub's rate limit (HTTP 429) and returned nothing. Code search results that did return were mostly unrelated noise. GitHub repo search ANDs terms, so more specific phrasings (for example, "power play" with "negative binomial") returned empty sets; a differently worded query could surface a repo I missed. Hockey-specific forums, Kaggle, and non-GitHub hosts were not searched.
- Whether nicrocc6's pre-switch figures are free of selection is the author's own statement; the in-sample label is theirs.
- Registry note for this comb is owed: WORKSTREAMS.md MOD-44 row was intentionally not edited.
