# Comb report: MOD-23 (mod-cbb-props-v1), college basketball player props (points, rebounds)

Combed 2026-12-27 by a Sonnet comb worker (wave 2, item 7), read-only through the shared throttled GitHub helper. No clone, no code run, no owner contacted. Full query record and every repo seen: `INVENTORY.md` beside this file.

The registry note for this comb is owed (WORKSTREAMS.md was deliberately not edited by this worker; add a one-line "comb run 2026-12-27, see research_notes/mod23-comb/" to the MOD-23 row).

## Contradictions with the row text

None. One framing note: the row says assists and threes are "absent from the historical library entirely (forward BestBook capture only)". That is a statement about LINES, and it stands. The public field below does train assists, threes, steals, blocks and turnovers from box scores alone, so the missing piece for those stats is odds history, not a model recipe.

## What the row is

MOD-23 is our first CBB player-props model on bank BNK-24: bottom-up minutes-then-rates count model, NegBin with trailing DNP zero-mass, prior-season Platt calibration, every rung priced, walk-forward folds 2023-24 / 2024-25 / 2025-26 against POWER-devig consensus. Points is PASS Tier-2 blend-only shadow (main-line slope 0.797 under the 0.85 floor is the named v2 repair); rebounds is KILL on the bias prong (+2.56pp pooled, rising with line height); the low-line rebounds slice also failed. Nothing is wired live.

## What was combed

14 repo searches and 3 code searches crossing the market vocabulary (ncaab, cbb, college basketball, player props, points, rebounds, minutes) with the metric vocabulary (brier, log loss, calibration, walk-forward). 10 repos inspected in depth. The CBB public field is thin: of ~30 repos surfaced, one is a real model of our kind, two are method-only studies, and the rest are dashboards, scanners, empty repos or other sports.

## Headline verdict

**Borrow the process and a few constructions; pass on adopting any model. Nothing found beats what we run on evidence, but one repo is a genuine peer and its published history lines up with our own findings.**

The peer is `Risky-Scout/cbb-originator`: a full NCAA men's basketball player-prop system built on the same architecture family as ours (minutes distribution, per-minute rates, negative-binomial or Poisson counts with fitted dispersion, point-in-time features, full PMFs priced at any line). Its evidence discipline (a frozen scorecard, a one-shot lockbox, a hash-chained prediction ledger) is better than most of our lanes. Its limits: no license (ideas only), no public comparison to the de-vigged market, and its own registry reports the same disease we found: a persistent points mean bias that a repair campaign failed to fix.

## Per-repo grades (in depth)

### 1. Risky-Scout/cbb-originator (the peer)

0 stars, no license (default copyright), created 2026-10-20, last push 2026-12-27, ~24 MB, active. Market coverage claimed by the README: PTS, REB, AST, FG3M, STL, BLK, TOV, plus PRA, PR, PA, RA, STOCKS combos from the same joint draws.

- Construction (README claims; no code read): participation model for P(play); ridge minutes model with SD bands; one minutes draw per player shared across that player's stats; a shared game-environment layer (pace, efficiency, shocks, overtime) drawn once per game; a 20,000-draw joint bank per game; conditional-mean GLM tying stat means to the shared state; a latent Gaussian copula fitted on out-of-sample residuals for teammate and cross-stat dependence; NegBin or Poisson marginals with fitted dispersion; per-minute rates shrunk to position priors.
- Walk-forward and point-in-time: a stated tip-minus-1-hour cutoff, target-game outcomes stripped, games that fail legality are deferred, never dropped; a PIT audit file is cited with GENUINE_PIT_VIOLATIONS 0. All claims; the audit JSON was not opened.
- Evidence, read directly from two named files:
  - `docs/LOCKBOX_RESULT_2025_26.md`: v1 candidate frozen on 2024-25, scored once on 2025-26 (112,357 scored player-games) with six gates written before opening, FIT_CALLS = 0. Aggregate log score 1.4636 vs baseline 1.5143; wins on 7 of 7 targets; calibration slope 1.041, CITL -0.023; minutes MAE 4.90 vs 6.29 baseline; participation Brier 0.0541 vs a heuristic 0.0715. Baselines are internal (a baseline model and a heuristic), NOT the market.
  - `modeling/player_props_v2/jm1_final_confirmation.json`: the v2 joint model, a "locked retrospective confirmation" that says itself it is NOT a pristine lockbox because 2025-26 results of other models had been inspected. All 10 frozen gates PASS (registry claim). Marginal PTS Brier 0.1413, REB 0.1369, AST 0.1501 on 112,334 player-games (their own S0 arm, bootstrap intervals included). Metrics are marginal PMF scores, not per-line market comparisons.
- Our-doctrine flags: the board output shows "two-sided no-vig market probability" and EV, and the tree has `consensus.py` and `context_adj.py` in the production path. Whether market prices ever enter the model could not be settled from README and tree; the lockbox and confirmation use no market baseline at all, which is consistent with a market-free model but is not proof. Flagged unresolved.
- The finding that matters to us (registry claim, `modeling/MODEL_REGISTRY.json`): known monitoring warnings include `A_PTS_MEAN_BIAS`; a directional-bias audit is RED on PTS; the "historical PTS repair campaign" is CLOSED with R1 REJECT, R2 EARLY_REJECT, and a weighting repair INFEASIBLE. An independent builder, with a more elaborate model, hit a persistent points bias it could not repair. That does not prove ours cannot be repaired, but it should set expectations for the MOD-23 points v2 slope repair.
- Operating state: shadow only, wagering disabled in configuration, prospective 2026-27 performance "NOT YET OBSERVED" (registry). No forward evidence of any edge. The README says a daily walk-forward refit runs; `docs/REPOSITORY_MAP.md` (dated 2026-10-24) says the frozen artifacts are never refit. The two documents are from different dates and disagree about whether the model is refit daily; unresolved.
- Grade: highest in this field on process; model quality unproven against any market. Borrow ideas, no code (no license).

### 2. quadm-research/ncaab-model-validation

MIT, 0 stars, created 2026-08-05, one-shot study. Team margin model, 43,326 held-out games over 8 expanding-season folds, frozen specifications, paired date-clustered bootstrap (5,000 draws, stratified by season), explicit "no market data, no edge claim". Gradient boosting beats full ridge by 0.101 points MAE [0.076, 0.126] and all feature models beat the venue baseline every fold; the 2021 fold carries bias 1.435 points, which the README itself cites as season drift. Not a player-props repo, so no model borrow. Grade: clean method, a reference for our paired-interval tables. MIT permits adaptation of its evaluation code if ever wanted, but the settling method is trivial to reimplement.

### 3. ChristianVerdin/ncaab-analytics-case-studies

MIT, 0 stars, created 2026-11-10, 13 team-level case studies in R. Study 02 scores a three-parameter ratings model against KenPom FanMatch and the de-vigged market on 5,751 games of 2025-26: Brier 0.1786 vs 0.1781 for KenPom, and the market better by 0.0056 [0.0021, 0.0090] on the 1,189 games with stored lines, via Murphy decomposition. This is team-level (no props) so no model borrow, but it is a relevant sanity anchor: in CBB the market beats a good public ratings model on resolution, not only calibration. Study 01 reports finding away-favorite forecasts claiming 71% and winning 61%. Claims from the README text only. Grade: good evaluation habits, off-topic for props.

### 4. ethanlee1276/App (docs/CBB_PARITY.md and docs/CBB_LAB.md)

1 star, no license, last push 2026-12-28 (clock skew in the API field), a personal sports app on the NBA's tuning ported to college. The lab doc (claims; no code read) reports five seasons of D1 box scores (284,087 player-games), minutes-then-rates structure, weights 0.60/0.25/0.15 on recent games, a starter-news and first-game-back minutes adjustment, and a fitted variance law variance = a x projection^c per stat, fit on one season and judged the next. Reported Brier change vs a flat CV: points about -1.0% to -1.1% in each of 4 judged seasons, rebounds -0.24% to -0.44%, assists -0.4% to -0.8%, threes worse (+0.3% to +0.5%) so left alone. It also states that it left off a role-jump adjustment and a regular's-return adjustment because each failed on points in some season. Its own admitted frame: tuned on NBA/WNBA first, "all five seasons are out of sample for values fitted on the NBA", but the final curve constants are fit on all five seasons, so the carried numbers are in-sample. Brier is vs a flat-CV self-baseline, not the market. Grade: a useful list of ideas with measurement shape; low-confidence numbers; no license.

### 5. jaack4/evbet

MIT, 0 stars, created 2026-12-02. A +EV and arbitrage backend: it devigs sharp books, infers a market mean, and prices pick'em lines with normal, Poisson or NegBin. By README it covers NCAAB among six sports. Doctrine: the model IS the market (infers true mean from sharp prices), so incompatible as a model. No evaluation metrics, no walk-forward. Reject as a model; no process borrow.

### 6. notsolomonpark/CBB-Rebounds-Model-v1

MIT, 0 stars, created 2025-01-03, 4 KB: a README line ("double poisson modeling for ORebs and DRebs") and one `app.R`. The only repo found whose description targets CBB rebounds. The one idea (separate offensive and defensive rebound counts summed) is cheap to test but nothing is evidenced. Reject as a model.

### 7. Risky-Scout/NCAAB-Pricing-Model

No license, created 2026-07-31, the GitHub API returns "Git Repository is empty" and README 404. Description: opponent-adjusted team totals player props. An empty predecessor under the same owner as cbb-originator. Reject (nothing to read).

### 8. jasonostrander78/big-os-pro-picks

No license, created 2026-12-06. An OVER-only picks dashboard (HTML builds, Telegram alerts, PDF delivery). No model description or metrics. Reject.

### 9. jayyjayyyy/Props-ai

No license, created 2026-12-02, last push 2026-12-27. A Streamlit prop board with "5 gates" (lineup, price at least +2.5% EV with the market not moving against it, matchup, situation, risk). Prices off the market, so the doctrine fails as a model; its CLV-tracking and grade-on-final loop is ordinary. The README does mention retraining a sim's calibration on graded games, with no numbers. Reject.

### 10. Christbey/picksports

No license, created 2026-02-13. Hit through code search for a grading doc: an append-only revision-receipt design for player-prop grading (a graded outcome is recomputed from current stored final stats, each change appends a receipt, a push has a non-null graded time and a null hit flag, missing components stay pending, never zero). Process idea only, and PHP, not our stack. Grade: process borrow (see borrow 6).

## Borrow list

Everything below is a reimplementation from our own banks (no license anywhere near a usable one: cbb-originator, ethanlee1276/App and picksports carry none; the MIT repos are method-only).

1. **Frozen scorecard and a one-shot opening for the next CBB candidate (cbb-originator lockbox pattern).** Serves MOD-23 v2. Write the gates (aggregate log score and CRPS vs baseline, per-target pass count, minutes MAE vs baseline, P(play) Brier vs a heuristic, calibration slope band and CITL, pricing integrity checks) before scoring, hash them, score the held-out season once with refits disabled. Our fold design already holds out by season; the add is the pre-hashed scorecard and the integrity gate list. Settling test: process, applies to the v2 repair run; the rebuilt MOD-23 points candidate ships with a hashed scorecard or it does not move past shadow.
2. **Score the full PMF, not only the priced rung (cbb-originator metrics: marginal log score and scaled CRPS per stat).** Serves MOD-23 points and any future rebounds redo. Our bank scores every rung but the reports lead with ECE, slope and bias. Adding PMF log score and CRPS per fold gives a tail-sensitive read that would have exposed the rebounds level bias earlier. Settling test: recompute both on BNK-24 folds for the current points and rebounds artifacts; if log score and CRPS rank candidates differently than blend-uplift does, the metric earns a place in the standing gate set.
3. **Minutes and P(play) as separately graded sub-models (cbb-originator G3, G4).** Serves MOD-23. Grade minutes MAE and RMSE vs a naive baseline and P(play) Brier vs a heuristic as their own gates, separate from the count layer, so a points bias can be assigned to minutes, rate, or dispersion. Settling test: decompose the points main-line slope 0.797 and bias +1.11pp by those three layers on the 2025-26 fold; the layer that carries the bias is the v2 repair target. This is the cheapest high-value item on the list, because the peer's own PTS repair campaign closed without a fix.
4. **One shared minutes draw per player across stats, and a game-environment shock drawn once per game (cbb-originator JM1).** Serves MOD-23 combo and same-game-parlay pricing once assists and threes exist; not for single-stat points or rebounds today. Settling test: not testable until assists and threes lines are banked; park as a design note for the first multi-stat CBB build.
5. **Fitted variance law variance = a x mean^c per stat, fit on one season and judged on the next (ethanlee1276/App lab).** Serves the MOD-23 rebounds high-line bias (the +4.25pp above 8.5 rises with line height, the signature of a dispersion shape mismatch) and the points slope 0.797. Reimplement as a challenger to our NegBin dispersion: fit a and c on prior seasons, judge on the held-out fold by per-line Brier and by bias in line-height buckets. Settling test: the bias above the 8.5 rebounds line shrinks below 1.25pp in every fold, or the idea is dead and the rebounds KILL stands. Their reported Brier gains (about 1% for points) are claims on a different base model.
6. **Append-only prediction ledger with immutable snapshots (cbb-originator hash chain; picksports revision receipts).** Serves shadow records for MOD-23 (shadow tick is not live, but the same discipline protects the forward evidence). Settling test: an audit query returns zero rows whose stored prediction was rewritten after its game's cutoff. Low priority until MOD-23 has a forward shadow feed.
7. **Do not treat the points bias as an easy fix.** Not a build item. The peer's registry reports a closed, failed repair campaign on PTS mean bias, so the v2 repair should be scoped as an attempt, with the kill condition written in advance.

## Verdict on the rest

Nothing found beats what MOD-23 runs; nothing here carries a market comparison on player props, a forward result, or a license. The two team-level MIT repos confirm that CBB markets are hard for public ratings models. The remaining ~20 repos surfaced were dashboards, scanners, other sports (NCAAF, NFL, NBA), or empty. Rebounds: no public CBB rebounds model with evidence exists (the one candidate is a 4 KB README stub), so the MOD-23 rebounds KILL is not contradicted by anything public. Points: only the peer repo is comparable, and it reports the same kind of bias.

## Briefs for owner contact

None. Every borrow is a reimplementation of ideas from our own data. If Luc ever wanted to read cbb-originator's code (no license), that would need the owner's permission; the case would be its unusually complete lockbox and bias-audit apparatus, but no brief is warranted now and nobody was contacted.

## What I did not check

- No code was read anywhere; every construction detail for cbb-originator, ethanlee1276/App and the others is README, registry or doc text, labelled claims above.
- Nothing was run or reproduced. No numbers here are verified by us.
- For cbb-originator I read the README, the repository map, the model registry, the lockbox result doc and the first 7,000 characters of the v2 confirmation JSON; I did not open the PTS bias audit, the dataset manifest, the PIT audit file, the protocol JSON, the market evaluation module, or `consensus.py`, so the doctrine question (does any market price enter the model) is open.
- Search depth: 14 repo searches (GitHub repo search ANDs terms; four of them returned nothing), 3 code searches (two returned mostly noise from unrelated text files), 10 repos inspected in depth. I did not run separate queries on assists, threes, ECE or CLV (budget spent on the points and rebounds vocabulary), so the field may include repos that never use these words in names or descriptions. Private repos and non-GitHub sources are outside this comb.
- No check of activity beyond the pushed dates in API metadata; one repo (ethanlee1276/App) shows a push date of 2026-12-28, one day after today's date, treated as clock skew in the API field.
