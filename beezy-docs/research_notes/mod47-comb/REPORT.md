# Comb report - MOD-47 (nba-rebounds-assists-thick), public NBA rebounds + assists (RA) prop models

Combed 2026-12-27 by a Sonnet 5.5 comb worker under the github-model-comb method (SKILL.md steps 1-4, budgeted). Read-only public inspection through the shared throttled cached helper; no clone, no code read beyond README/doc text, nothing run, and no repo owner was contacted in any way. The query record and every repo seen are in `INVENTORY.md` beside this report. The registry note for this comb is OWED: I did not edit `beezy-docs/WORKSTREAMS.md` (50 parallel workers); the owner or coordinator adds the one-line note to the MOD-47 row.

## Contradictions with the row text

None found. The one nearby item worth stating: public evidence on the RA market itself does not exist in anything surfaced (see headline), so nothing here confirms or refutes the row's GRADED, BELOW BAR status or the Dec 15 wave-2 shared-minutes result. What the field does give is directional corroboration of one piece of the row's design (shared minutes is the main dependence driver) and of its direction of result (a model-only stat projection does not beat the closing line), at README-claim level only.

## What the row is

MOD-47 prices the NBA player rebounds-plus-assists combo prop (RA) by shared-draw joint simulation: one pace/script draw and one minutes draw per player-game, separate rebound and assist rates off that draw, conditional Negative Binomial counts, RA read off the same draws as an integer PMF, graded against a de-vigged real-book panel (market is witness, never input). Standing status per the registry: built, graded once on the frozen holdout and BELOW BAR (paired log loss does not beat the direct-sum or the pregame-prior arm; the market beats the model; calibration bars failed), then the wave-2 shared-minutes component evaluation split (implied correlation passes, variance ratio fails, calibrated gate fails, no gain over the direct arm). It is the family's first-ever screen and is awaiting Neon review. The strength metrics and bars are paired game-clustered log loss, ECE under 0.022, absolute bias 1.25pp or less, calibration slope in 0.85 to 1.15, minimum lined-n 2,500, and a measured blend weight w*.

## What was combed

14 repo searches and 4 code searches (the full budget), crossing the market vocabulary (rebounds, assists, RA, PRA, player props, minutes, negative binomial, copula) with the strength terms (brier, log loss, calibration, ECE, walk-forward, CLV, de-vigged), 10 repos read in depth (metadata, README, selected docs, two trees), plus metadata-only looks at 4 repos that surfaced through code search. 53 distinct repos surfaced from repo search plus about 27 more named in code-search paths; the large majority are student or portfolio projects that predict rebounds and assists as point estimates with MAE, XGBoost or LightGBM, no market grading.

## Headline verdict

**Pass on adoption. Two small reimplementation borrows at best, neither an edge and neither urgent.** No public repo grades an RA (or any combo) prop as a joint integer PMF against a de-vigged market on log loss with walk-forward discipline. The field splits into (a) point-estimate projectors reporting MAE, (b) a few distribution builders (negative binomial, quantile ensembles, Monte Carlo) that grade against sportsbook lines with small, short, or private evidence, and (c) several that blend or train on market prices, which is incompatible with our doctrine as a model. Nothing found beats what we run, and the single most developed distribution project (merrittocratic/nba-props) reports in its own words that the closing line beats every model that uses it, which agrees with our finding.

A surprising absence worth recording: that same repo's owner decided on 2026-10-25 not to capture the Odds API `player_rebounds_assists` market (credit cost) and found 0 open Kalshi `KXNBARA` markets that day. So the public field has little RA market data to grade against at all. Our BestBook RA tape (14.2M RA rows per the row) is an uncommon asset; that is a positioning note, not a borrow.

## Per-repo grades (in depth)

All grades are from README or doc text only (claims, not verified). No code was read.

### 1. merrittocratic/nba-props - most relevant; no license (default copyright, ideas only)
Created 2026-10-24, last push 2026-12-27, 0 stars, size about 3 MB. The repo description says "simulation-based NBA player-props model" but the README is a stale capture-only description (Odds API, Kalshi, Polymarket snapshots); the real content is in docs/ and `src/nbaprops` (tree shows boxbayes, chain*, forecast, features, statmodel). Read: docs/project_summary.md (about 12 KB read), docs/decisions.md, and the tree.
- Evaluation: the stat model (922 features, boosted-tree minutes x rate) is scored on average miss (MAE) against the closing line on held-out test seasons, with train-on-earlier-seasons walk-forward predictions for 2020-21 to 2023-24 and a documented leak audit (four leaks found and fixed 2026-12-02; scores re-run 2026-12-04 on a longer test period). Claims: tip-off model about 1.1% behind the closing line on points MAE, ahead model 2.8% behind; earlier, uncorrected figures put rebounds, assists, threes within about 1.1% and PRA about 1.7% behind. The summary states the closing price beats every model that uses it at the main line. One open lead at ladder rungs (+8.9%, se 2.2%, almost all one book) with the no-model version said not to pay. This is the honest posture and matches our own stance.
- The directly relevant piece: a `simulate` step draws 2,000 versions of each 2024-25 player-game; version A draws minutes first then stats given minutes, version B also links the four per-minute rates. Claimed 10-to-90 interval coverage for points+rebounds+assists (target 80%): A 78.6%, B 79.6%, the current method 80.8%, stats treated as independent 71.7%. So a shared minutes draw recovers most of the missing dependence (about 7 of the 9 points of coverage), with a small extra from linking rates. This is the same finding as our row's dependence design, from a different team, but measured as interval coverage on PRA, not as log loss on RA against a de-vigged market.
- Doctrine: the project states the closing line is a yardstick, not an input, and the stat model has no line feature. Earlier work "put the line inside the models" and it says so. Compatible. Ladder-rung lead is a trade idea, out of scope for this row.
- Contamination: self-reported leak audit is a positive sign; four leaks found means earlier numbers were optimistic by its own admission. Hyperparameter search ran on the same validation seasons used to choose; minor.
- Activity: very active (pushed the day of this comb). License: none.
- Grade: best-in-field process honesty, closest to our construction, no RA evidence, ideas only.

### 2. Roho9/nba-props - methodology doc only; no license
Created 2026-11-25, 0 stars. Read README and docs/METHODOLOGY.md. Minutes model (recency-weighted, shrunk to prior season, back-to-back ratio, teammate-out with/without splits shrunk by n/(n+8)), game script (margin drawn from the spread, empirical blowout-minutes curve, overtime calibrated to the league rate), per-minute production with shrinkage and an opponent positional factor, Negative Binomial counts with out-of-sample dispersion, 200 parameter draws x 400 script draws, combination props fit on the summed series so their correlation is kept (this is our "direct sum" arm in spirit). Walk-forward gate: the blend's log-loss improvement over the market must have a 90% bootstrap CI above zero. Claims no qualifying picks on any day so far because validation has not passed.
- Doctrine: INCOMPATIBLE as a model: the final probability is p_final = w * cal(model) + (1 - w) * market consensus, and the game script uses the closing spread as an input. The w is fit walk-forward on log loss, which is our w* idea. Usable as a process comparison only.
- Strength: the null result is the headline, which is the right posture. Weakness: no published log-loss or calibration numbers in what I read.
- Grade: useful reading, incompatible as a model, ideas only.

### 3. RonTonPeso/nba_alpha_prop - MIT
Created 2026-05-15, pushed 2026-11-27, 0 stars, "portfolio" project (the README says so). Points, rebounds, assists only (no combos). Strong provenance discipline in the README and docs (event_time before as_of, available_at at or before as_of; bulk-loaded box scores become available 12:00 UTC the next day; ADRs; per-milestone result docs). Read docs/results/m5-xgb.md and one m4 replay.
- Evaluation: holdout is the last 20% of dates (2025-12-05 on); claims: XGBoost MAE 2.627 vs baseline 2.776, and Brier 0.1597 vs 0.1689 on 18,878 Kalshi contracts using a normal band. The comparison is model vs a rolling-mean baseline, not vs the market; "Disagreement: not scored" because no pre-tip Kalshi mid was available in the replay windows. The June 2026 replay (108 contracts) shows a 0.10 calibration error, which the author reports plainly. Normal approximation to counts (we use Negative Binomial).
- Doctrine: compatible (model alone, market shown beside it, "No bets, no EV claims"). The hierarchical Bayesian arm (PyMC) results were not in what I read.
- Contamination: the point-in-time clock design is good; a headline MAE win over a rolling mean is a low bar.
- Grade: a clean provenance pattern, weak strength evidence, no RA. MIT license permits adaptation, but there is nothing here to adapt.

### 4. omedakbari/nba-edge-model - no license
Created 2026-04-02, pushed 2026-12-09, 1 star. HistGradientBoosting per stat including REB_AST as its own target, trained 2019-2024, validated 2024-25, tested 2025-26. Calibration maps to P(over) with a Gaussian CDF from a rolling standard deviation, with a hand-set 40% L10-baseline / 60% model blend "derived empirically" on pooled picks. Honest limitations section (no multi-week market sample yet). Direct combo target, Gaussian rather than count-valued, no market grading in what I read. Grade: pass; the direct-sum arm is the only point of contact with our row.

### 5. letonny/nba-player-prop-prediction (CourtVision) - MIT
Created 2026-11-04, pushed 2026-11-28, 0 stars. CatBoost / XGBoostLSS ZINB / NGBoost over 52 candidates, 4 seasons, 26,649 eligible test appearances, dedicated minutes model (claimed 4.913-min MAE). Claimed calibrated Brier: rebounds 0.0965, assists 0.0798 (on unspecified thresholds, not comparable to anything of ours). Selection of the model from 52 candidates on chronological validation by negative log likelihood is a mild selection-on-evaluation risk. Separate rebound and assist models; no combo, no market comparison in what I read ("historical selections" are confidence-based and the README says it is not a validated live system). Grade: pass.

### 6. johnshun001/nba-props - no license
Created 2026-09-08, pushed 2026-09-09. Pooled quantile ensemble with conformal intervals, shift(1) features, chronological train/val/calibration/test split, 276 tests, and a fail-closed design: the DB holds one day of odds so calibration is NOT_READY and no bets are emitted. Claims MAE only (points 7.16, rebounds 2.02, assists 2.02). Admirable honesty, no strength evidence beyond MAE. Grade: pass; process posture matches ours.

### 7. ron2k1/courtside-showcase - no license, source private
README-only showcase. Claims 75.9% hit rate vs 55% breakeven and +38% ROI on 632 policy-passed wagers of 33,408 projections, points and assists only, at Pinnacle-de-vigged closing prices. The policy gate admits only extreme probability bins chosen because those bins were profitable on the same walk-forward artifact (README: "a probability bin has to be profitable historically"), and the gate thresholds are the author's private tuning. This is the selection-on-the-evaluation failure our SKILL.md warns about, and the ROI/hit-rate headline is exactly the flattering metric. No log loss or calibration numbers. Treat as a claim, discount fully. Grade: reject as evidence; no RA; source private.

### 8. vemana05/sports-prop-prediction-engine - no license
Description only (README fetch returned 404): "calibrated NBA and NFL player prop prediction engine with walk-forward validation and a Monte Carlo parlay simulator". Not graded beyond that. Parlay simulator is out of scope for this row.

### 9. praveenpuviindran/propedge - MIT
Description only (README fetch 404, 3 KB repo): "estimates outcome distributions ... evaluates calibration, and backtests against sportsbook lines". A stub; not graded.

### 10. Soskid107/nba-prop-engine - MIT
Created 2026-03-20, 0 stars. README only: ships pickled model files, a "trust-aware calibration" and "learning loop" that adjusts policy from audit misses, and BET/LEAN/WATCH tiers. No evaluation numbers in the README. The learning loop feeding misses back into policy is selection on realized outcomes unless fenced. Grade: pass.

### Metadata-only (not counted as in-depth; surfaced by code search)
mikydna/parlay (MIT, `src/prop_ev/nba_data/minutes_prob/model.py`, a minutes-probability model; worth a future look if MOD-47 revisits the T2 minutes mixture), Rodantmat/Alphadog (no license, MLB-oriented but a path named `apply_ladder_calibration.py` and `build_market_anchor.py`, which suggests market-anchored, so incompatible), EdgarParra565/player-performance-forecaster (no license, `nba_model/model/simulation.py`, points focus), lucasbhatia/SlipEdge (no license, `props/simulation.py`). None read.

## Borrow list

Both are reimplementations from our own banks; both source repos are unlicensed (default copyright), so no code is taken.

1. **Independent-stats coverage control for the dependence check (from merrittocratic/nba-props).** Serves MOD-47, as a dev-only diagnostic next to the variance-ratio check, if the family is reopened. Their version scores 10-to-90 interval coverage of the combined stat for four constructions: independent stats, shared minutes draw, shared minutes plus linked rates, current method. Reimplement on our dev OOF folds: coverage of the RA integer PMF's 10-90 interval under (independent rebound and assist PMFs convolved, shared-draw component, direct arm). Settling test: whether the independent construction is too narrow and the shared-draw construction lands within a stated tolerance of 80%, with a game-clustered CI on the coverage difference. Note our measured pattern may differ in sign (variance ratio 1.213, too wide, in the wave-2 result vs their too-narrow independent control), which is exactly why the control is informative. Low priority: it adds a view, not a gate, and the spent holdout is never touched.
2. **Empirical blowout-minutes curve for the T2 minutes draw (from Roho9/nba-props).** Serves MOD-47 minutes component. Their form: mean of minutes/season-average by absolute-margin bucket (0-6, 6-11, 11-16, 16-21, 21-26, 26+), separately for starters and bench, with the margin drawn from a spread-based normal. We already carry a T1 pace/script draw; the borrow is only the explicit starter/bench split by margin bucket if our script-to-minutes link is smoother than this. Settling test: on dev OOF, paired log-likelihood of realized minutes (not RA) against the current T2 mixture, game-clustered CI excluding zero, before any RA effect is claimed. Note their margin draw uses the closing spread as an input; ours must use our own game-model margin (a witness-only rule), so the borrow is the curve shape, not the input.

Process corroboration (no borrow, already ours): walk-forward blend-weight fit on log loss with a bootstrap-CI gate (Roho9), a stated "closing line beats every model that uses it" posture (merrittocratic), point-in-time provenance clocks (nba_alpha_prop), fail-closed NOT_READY states (johnshun001). Several independent small projects arrived at these; none improves on our version.

## Verdict on the rest

Nothing beats what we run for RA, and the field offers no evidence about the RA market specifically. The remaining repos in the cross product (listed in INVENTORY.md) are point-estimate projectors, tutorial pipelines, or dashboards with MAE or hit-rate or ROI headlines and no market grading; they were rejected on search metadata only. The one repo making a large profit claim (ron2k1) selects its gate on the evaluation set and is a reject. The repos that blend with the market (Roho9, and per its description Rodantmat/Alphadog) are incompatible as models.

## Briefs for owner contact

None. Nothing here needs a repo owner's permission; both borrows are reimplementations from our own banks. No owner was contacted.

## What I did not check

- No code was read in any repo. All grades are README or doc-text level and every number above is the repo's own claim, not verified.
- Two repos' READMEs returned 404 through the helper (propedge, sports-prop-prediction-engine) and were graded on metadata only.
- merrittocratic/nba-props is the deepest project and I read only its summary and decisions docs and its tree; I did not open `chainjoint.py`, `boxbayes.py`, `likelihood_check.py` or docs/eda_catalog.md (catalog entries E10, E11 and F7 would carry the coverage and leak-fix detail). If MOD-47 is reopened, that repo's eda_catalog is the first thing to read.
- nba_alpha_prop's hierarchical Bayesian (PyMC) results docs and the later calibration reports were not read.
- Search depth limits: 14 repo searches, 4 code searches; GitHub repo search ANDs terms, several 3-4 word queries returned empty (brier, log loss, copula, ECE variants), so metric-term discovery was thin. Soccer, other sports, and non-English repos were not combed. Private repos and non-GitHub hosts (GitLab, Hugging Face, Kaggle notebooks, blogs) are out of scope. Repo metadata is from the API as of 2026-12-27 (one repo reported a last push dated 2026-12-28, which I read as a timezone effect and did not chase).
- Nothing was run or reproduced. No data, keys, or code from any repo entered our stack.
