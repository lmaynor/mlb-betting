# Comb report - MOD-60 (mlb-pitcher-strikeouts-thick), public GitHub field

Combed 2026-12-27 by a Sonnet comb worker (wave 2, item 7). Read-only: GitHub search plus README / evaluation-file reads through the shared throttled helper. No clone, no code run, no owner contacted. The query record and every repo seen are in `INVENTORY.md` next to this report.

Registry note owed: `beezy-docs/WORKSTREAMS.md` was not edited (50 parallel workers). The MOD-60 row owes a one-line "GitHub comb done, pass, process borrows only, see research_notes/mod60-comb/" entry; the parent should add it.

Contradiction check: nothing found contradicts the MOD-60 row or its cited reports. One comparison to avoid: the best public repo (Sportsedge K1, below) reports a calibration slope of 0.97 on unconditional ladder probabilities, while our tier checks report a walk-forward slope near 0.5 on lined dev rows. These measure different things (a fixed ladder over all starts versus the information content of mu minus the posted line on lined rows) and do not conflict. See section 3.

## Headline verdict

**Pass on every repo as a model. Three small process borrows, one negative-example bank. Nothing found beats or informs the modeling work we run.** The public field for MLB pitcher strikeouts is thin and almost entirely 0-star student or hobby work. Of 10 repos graded in depth, none grades its count distribution against a de-vigged market with a clustered interval. The one that compares to the market at all uses the market line as a model input and scores 327 starts. The best-disciplined repo (Sportsedge K1) is preregistered and walk-forward, but explicitly says it has no market test and no line history. Our own MOD-60 apparatus (frozen bar, dev gate, sealed holdout, clustered paired log-loss against the de-vigged market, matched line-shopping control) is stricter than anything surfaced. The finding that the model's edge dissolves into line shopping, and that the (mu minus line) information is absent from the current bank, is not contradicted or helped by any public repo.

## 1. What the row is and what was combed

MOD-60 predicts a starting pitcher's strikeout count distribution (pitch-mix whiff layer into per-PA K probability times expected batters faced, Negative Binomial by role/usage tier, every rung priced from the CDF). Its status: fit and dev grading done, Tier 3 on dev (walk-forward p_recal slope 0.51, c_oos t 1.3, paired log-loss gain vs market not distinguishable from zero), c = 0.00 in serving, 2025 holdout sealed, no forward claim before Feb 1, 2027. Bar: B1 clustered paired log-loss gain vs de-vigged market with LB95 > 0, B2 w* tiers, B3 slope/ECE/bias, B4 holdout n.

Queries crossed the market vocabulary (strikeout, strikeouts, K props, pitcher K, batters faced, negative binomial, Poisson) with the strength vocabulary (brier, log loss, calibration, ECE, walk-forward, CLV, backtest, probability model, over under). 14 repo searches, 4 code searches. Ten repos were graded in depth from README/evaluation-file reads; most of the 0-result queries (brier, log loss, calibration, CLV, ECE as repo-search terms) returned nothing at all, which is itself the finding: authors who report strength on this market do not put the metric terms in repo metadata. Code search (not repo search) surfaced nearly all of the repos worth reading: Sportsedge, sweetbear-edge, bear-edge-platform, k-machine, Overlay, MLB-Quant.

## 2. Per-repo grades (inspected in depth)

All star counts, licenses and push dates are from the API fields in INVENTORY.md. Everything below that comes from a README or results file is a claim, not a verification.

**bighauss/Sportsedge, research/proj_challengers/mlb_pitcher_k (K1). Best of the field. Grade: sound process, no market evidence, no license.**
- Preregistered (committed before any run, per its own file) with every constant fixed a priori: pitcher K% shrunk with 150 BF toward previous-season K% (itself shrunk with 200 BF of league weight), opponent K% shrunk with 300 PA, combined by log5, expected BF from a shrunk mean of the last 10 starts, BF as a truncated discretized Normal (sd 4.5), K given BF Binomial. Strictly causal (date less than game date).
- Walk-forward by date; 2023 warm-up only, 2024 reported, 2025 and 2026 test. Baselines B0 (season-mean Poisson) and B1 (K1 without opponent). Metrics: MAE with day-block bootstrap CI, Brier and log loss on P(K > L) for ladder 3.5..7.5, 10-bin calibration slope. Claimed: pooled test MAE 1.819 vs B0 1.896 (diff -0.077, CI [-0.094, -0.059], n = 9,718 starts), log loss better at every rung, slope 0.97.
- The author states the limits plainly: uses the actual starter (not probable), beats naive baselines only, "no evidence of an edge vs DraftKings", and no licensed timestamped K-prop line history exists in its source registry. That is the honest statement and it matches our situation before the BettingPros-sourced panel.
- Doctrine: market is not an input. Compatible. Weakness for us: nothing graded against a price, so it cannot inform B1. License: none (ideas only). Active (pushed within days of this comb).

**davidmostow1/sweetbear-edge, src/sweetbear (measurement layer, strikeouts.py, significance.py). Grade: best inference ideas in the field, no model evidence, no license.**
- Claims: one distribution per outing, every rung an integral of it (coherence by construction); compound binomial K given BF with log5 matchup rate and a BF pmf; every quote from one start carries one correlation_group; inference by cluster-robust errors and wild cluster bootstrap. The README claims a null-simulation audit: with a true zero edge the naive t statistic signals significance 54.5% of the time and covers the truth 42.5% of the time, while the clustered version lands at 5.8% and 94.8%; on longshot ladders, uncorrected inference called dead strategies profitable in 35-41% of null samples. Its own assessment file says an earlier inference approach was found wrong on correlated markets and replaced. Claims, not reproduced by us.
- Contains no sport model of its own to grade; it is scaffolding. Doctrine compatible (de-vig is applied to the market as witness only). Repo created 2026-07-28, last push 2026-08-06, so effectively dormant. License: none.

**davidmostow1/bear-edge-platform, docs/PITCHER_STRIKEOUT_PREREGISTRATION_2026-08-17.md. Grade: process document only; model unvalidated by its own statement.**
- A frozen contract: negative-binomial log-link count model vs registered Poisson and vs the exact two-sided same-book no-vig market once verified prices exist; chronological 70/15/15 event split with all rows of an event in one partition; reject prediction at or after event start, reject unconfirmed starter or lineup, integer lines, stale or undigested source envelopes; weather and umpire inputs frozen as NOT_IMPLEMENTED and forbidden to be silently zero. Its own provenance block states predictive improvement NOT_EVALUATED and model validation NOT_ESTABLISHED. Same owner as sweetbear-edge. License: none. Last push 2026-11-14.

**maxtakacs/k-machine. Grade: product app, weak evaluation. MIT.**
- Local Flask app around pybaseball Statcast; HistGradientBoosting Poisson regressors, an optional H2O AutoML track, spec-saving and a "model tuner". Evaluation is an 80/20 split plus MAE and an "ATS" line comparison; the implementation notes claim a pitcher-vs-opponent feature group was demoted on a larger corpus and a workload/leash feature track regressed on the main holdout and was not promoted. Those are claims; read as a weak independent echo of our own finding that leash features do not rescue the bank. No de-vigged market baseline, no clustered intervals, no probabilistic metrics reported in what was read. MIT would permit adaptation, but nothing here is worth adapting.

**betting-quant/MLB-Quant, src/mlb_quant/models/distribution.py. Grade: scaffolding with one useful comparison pattern.**
- Poisson, negative binomial (alpha by moment estimator on prediction residuals), and empirical residual distributions turned into P(over) for lines 2.5..10.5, scored by Brier and log loss by season; README states the repo is a foundation with an expanding-window backtest plan. Same distribution family comparison we already hold (NB by tier). The alpha estimator is fit globally on predictions, not by role. Created 2026-09-15; no license; no market comparison seen.

**drburke-droid/nhl-sog-predictor, the mlb_* modules and docs/MLB_Model_Audit_Report.txt. Grade: DOCTRINE REJECT; useful as a negative example. No license.**
- Two XGBoost layers (BF and K/BF) plus a Monte Carlo, the same architecture shape as ours. But the audit report lists market_k_line, team_moneyline, implied_team_win_prob and game_total_line among the BF model's top features, so it is incompatible as a model (market as input). Training 4,062 starts from one 2024 season, holdout 327 starts in the last two weeks of September 2024, claimed MAE 1.681 vs market line 1.698 and O/U accuracy 55.0% at the market line, per-line samples as small as 6 and 19. Flattering metrics (accuracy, win rate vs a line it was fed). Whether this is the same repo as the SOG repo whose permutation test refuted its strategy in the Dec 3 comb was not checked.

**anthony-mccrovitz/Overlay. Grade: strong gating philosophy, weak K-specific evidence. No license.**
- README claims 59 sport x market lanes of which one is cleared; gate is EV versus the close at least +1.0%, ROI above 0, n at least 30 and at least 15 distinct days; claims beat-close rate correlated -0.153 with ROI while mean EV vs the close correlated +0.494 across its 8 best-sampled lanes. Matches our doctrine (CLV against the close, not ROI, not win rate). But its pitcher-strikeout backtest file (read in part) builds a synthetic book line from the pitcher's recent K average rounded to .5, assumes -110 both sides, and reports O/U hit rate and flat-bet ROI by edge tier: the exact flattering-metric pattern to avoid. No real price panel in that file.

**jordantaylorkurzweil-hash/MLB-Kprop-Pipeline. Grade: pass, rule-based and manually patched. No license.**
- Daily GitHub Actions pipeline migrated off a hosted-agent workflow: v3.5/v4.0 rule-based multipliers, "Rule 5 gates", a v3.3 calibration json, park/platoon adjustments, odds loader and line-movement script, committed Excel workbooks. Its migration note says same-day scratches are patched by hand through a SWAPS dict in the backtest runner, which is a contamination path for any backtest. No evaluation metrics read (README returned 404; tree and migration note only). 1 star.

**andrewjounkim/strikeout-lab. Grade: pass.** A course project (Streamlit, MLB Stats API, estimates a K distribution and P(over a hypothetical line)); README says not validated or backtested, no accuracy or profit claim, "line" is hypothetical.

**tjprohammer/ai-predictions. Grade: pass, off-market.** Surfaced by code search on a calibration helper; the file read grades full-game and first-5 run totals with MAE and a would-be O/U record against market totals, not strikeouts. Stale (last push 2026-04-22).

Seen in repo search only (metadata and description, not inspected deeper; see INVENTORY.md): Siul787/-mlb-strikeout-model, jaedon-cox/MLB-Strikeout-Model, Tejas356/strikeout_predictor, JoshuaDHaber/MLB-Prop-Predictor, Profit3ngin3/k-model, oddsifylabs/Oddsify-Props-MLB, brooksdm77-cloud/mlb-mvp-prop, and a cluster of student next-season K-rate forecasting projects (a different target from per-game counts).

## 3. Borrow list

All reimplementations from our own banks. Every inspected repo that offers an idea is unlicensed (default copyright) except k-machine (MIT, nothing to take), so no code is copied; sources are credited here. These are small and none changes the MOD-60 preregistered bar.

1. **Null-simulation coverage audit of our clustered interval (from sweetbear-edge's claim and design).** Serves the B1 and shard-claim apparatus. Our bar clusters by game date; the sweetbear point is that every rung and every book line on one start is one observation, and uncorrected longshot ladders inflate significance badly. *Settling test:* on the dev panel structure (real rows, line/rung and book multiplicity, shard dimensions), randomize outcomes under a true zero edge many times and confirm the game-date-clustered LB95 > 0 rule rejects at about 5% and that the shard claim (n >= 100, >= 40 games, Holm) does not exceed its nominal rate; if it does, tighten before the holdout is ever unsealed. This is an audit of our own grading, cheap, and on the laptop.
2. **A naive-baseline ladder next to the market comparison (from Sportsedge K1's B0/B1 design).** Serves grade_summary. Add paired log loss per rung against season-mean-to-date Poisson (B0) and a no-opponent variant (B1), day-clustered. *Settling test:* compute on 2024 dev; if the model does not beat B0 with an interval below zero per rung, that is a plumbing defect to fix before reading the market comparison; if it does, the Tier 3 verdict is confirmed as information-beyond-the-line failure rather than a plain skill failure. Also gives an outside reference band to sanity-check our standalone numbers: K1 claims MAE 1.82 to 1.83 on actual starters, season-mean Poisson 1.88 to 1.93 (claims; definitions differ from ours, so use as a band, not a target).
3. **Source-envelope rule for the Feb 1, 2027 prediction bank (from bear-edge-platform's preregistration).** Serves the forward-bank wiring. Each banked pregame distribution row carries provider, capture time, content digest, and a missing-reason instead of a zero for any unavailable input (umpire is already a named gap in our design); reject any row whose capture time is not strictly before first pitch. *Settling test:* an audit query on the bank must return zero rows with capture at or after first pitch, zero silent-zero feature values, and zero rows lacking an explicit missing reason.

Considered and not borrowed:
- Compound binomial with an explicit BF pmf (Sportsedge K1, sweetbear): our design already has a binomial K/BF GLM times a leash-derived BF; our own information probe showed the defect is the content of mu minus line, not the plumbing, so a different count wrapper is not expected to move Tier 3. Optional only as a variant row if a future preregistered factor is built.
- EV-versus-close gate (Overlay): we already run CLV/paired log loss versus the close as the go/no-go; nothing to add.
- Any model component: none of the public models grades against a price, so none can inform B1.

## 4. Verdict on the rest

Nothing in the public field beats what we run, and nothing reports the comparison that matters (probabilistic strength against a de-vigged market with clustered inference). The popular public pattern is MAE or hit rate against a line, or a synthetic line, or a line used as an input. The two most disciplined authors (Sportsedge K1, bear-edge) both write down that they cannot claim an edge for lack of a licensed price history, which is the same wall our own program faced until the BettingPros-sourced 2024-2025 panel. The honest summary is that the public field supports our design choices (compound count model, ladder-as-one-observation, preregistration, causal shrinkage) and offers three process checks, not a new model. Verdict: pass, process borrows 1 to 3, no owner permission needed.

## 5. Briefs for owner contact

None. No borrow needs permission, because no code from any unlicensed repo will be copied; every borrow is a reimplementation from our own data. Nothing was sent to anyone.

## 6. What I did not check

- No code was run and no repo cloned. The few files read (distribution.py, strikeouts.py, pitcher_ks_backtest.py, mlb_evaluation.py, mlb_audit.py) were read from the first few thousand characters only.
- Every number quoted above from a README or results file is the author's claim; none was reproduced.
- Repo-search depth is limited to the first page (up to 20 results) per query, and the first query returned a large cluster of next-season K-rate student projects that were not graded individually. Code-search hits from other repos (roughly 40 paths across about 30 repos, listed in INVENTORY.md) were not inspected beyond the path.
- Overlay's README and the nhl-sog-predictor docs were read in part; the claims there may be nuanced further down.
- Kprop-Pipeline's README returned 404 through the helper, so its evaluation claims (if any) were not seen.
- Stars, license and last-push values for repos seen only in code search were not fetched.
- Whether drburke-droid/nhl-sog-predictor is the same repo as the Dec 3 NHL SOG comb find was not checked.
- Some repos show a last push of 2026-12-28 (UTC) against a comb date of 2026-12-27 local; the helper reports UTC.
- A mis-quoted batch of searches was started and killed before it ran (none reached the cache; any that reached GitHub would have searched a single bare word and returned nothing used here). All queries in INVENTORY.md were run with correct quoting.
