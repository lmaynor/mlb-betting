# Comb report: public NBA first-quarter / first-half (period line) models, for MOD-13 (mod-per-v1)

Combed 2026-12-27 on the wave 2 comb contract (worker brief, one row, one branch). Read-only public inspection through the shared throttled GitHub helper; no clone, no code run, no repo owner contacted in any way. The full query record and every repo seen are in `INVENTORY.md` next to this report.

Nothing in this report contradicts the MOD-13 registry row or `mod-per-v1/BUILD-REPORT.md`; where the comb touches the row's numbers it is noted below. The registry note for this comb is owed (WORKSTREAMS.md is deliberately not edited by this worker).

## Headline verdict

**Pass on adopting any model. One small borrow (process and a data-source pointer), and one informative cross-check from a public repo. The field for NBA period lines is nearly empty.**

14 repo searches and 3 code searches found no public repo that reports Brier, log loss, or calibration for NBA first-quarter or first-half lines against a de-vigged market. Most of the repo-search queries returned zero results. The few hits are student projects, a notebook demo, a few general apps, and one serious-looking but market-blending betting platform. None beats what MOD-13 already measures, and the one that comes closest (`danielpcar9/edge-quant`) works from the market price, so it is incompatible as a model under our doctrine (the market is a witness and benchmark, never an input).

## 1. What the row is, and what was combed

MOD-13 (`mod-per-v1`) is the NBA 1Q / 1H period-line family: period totals and period margins, NBA only, built and graded Dec 2 2026 as PARTIAL. What the row says it achieved: out-of-time holdout from 2024-10-01 (2,359 games), pooled log loss beats proportional full-game scaling by +0.0055 +/- 0.0013 (passes the 40 bps bar) but only on totals; every calibration bar fails; the model loses to the de-vigged market on the banked BettingPros sub-period totals (Q1 total +0.0277 nats worse, 1H +0.0462); spreads are ungradeable on price. Nothing is served.

So the questions a public field could inform are: (a) does anyone publish a period-total or period-margin model with honest out-of-sample metrics; (b) is there a better proportional-scaling baseline or a calibration construction for the over surface; (c) is there a price witness for 1H spreads that we lack; (d) is there process worth taking.

Vocabulary crossed: first half / 1H / first quarter / Q1 / halftime / period lines / quarter scoring, with brier, log loss, calibration, walk-forward, and total / spread. Queries were kept to 2 to 4 words because GitHub repo search ANDs terms. Code search was used three times with the metric terms, which is where the only serious hit came from (repo search for the same vocabulary returned nothing for it).

## 2. Per-repo grades (inspected in depth)

### 2.1 danielpcar9/edge-quant ("EDGE.QUANT", NFL and NBA edge / RLM / sharp-money / CLV platform)

The only repo with a real evaluation apparatus on NBA 1H. Created 2026-11-25, pushed 2026-12-28 (active), 0 stars, **no license (default copyright, ideas only)**. Read: README, the file list (150 paths, truncated), the header and first 7,000 characters of `scripts/eval_nba_1h_scale_sigma_oos.py`, the results file `validation/nba_1h_scale_sigma_oos_results.json` (first 12,000 characters), and the docstring of `scripts/eval_nba_market_blend_oos.py`. What follows is what the repo's own files state; all of it is the author's claim, nothing was re-run.

What it does on 1H totals:

- 1H fair total = 0.50 x the full-game fair total (rounded to 0.1), priced with a Student-t (df 12) of sigma 13.8 (full-game sigma over root 2) and a **0.65 prior weight at the market line** (the over probability is computed from an "effective mean" that is 65 percent the book's line). That is a **market blend**: doctrine-incompatible as a model.
- The audit script is **preregistered in its docstring** (dated 2026-12-10, "before any result was seen"), a nested walk-forward (train 2024-25 to test 2025-26; train 2024-26 to test 2026-27), picks a scale and a sigma on the training seasons only, scores paired deltas against production with a **game-day block bootstrap (B = 4,000)**, and has an explicit ship gate: pooled metric must improve significantly, must not be worse in either season, and none of MAE, Brier, log loss, CLV may be significantly worse.
- Price witness: Action Network (AN) first-half total open and close (n = 2,277 matched games, 51 unmatched; ESPN period scores cross-checked against AN box scores with 0 mismatches). Real 1H total = ESPN Q1 + Q2.
- Result, by the repo's JSON: **null**. The scale arm's gate is "rejected" (no significant pooled gain, and significantly worse on MAE vs the final 1H total); the sigma arm shows no significant over-Brier or log-loss change. The nested pick on scale lands on 0.50 or 0.505, so proportional scaling at 0.50 is not improved by tuning.
- Selection diagnostics the repo prints, useful as outside reference points (claims from its JSON): actual 1H total as a share of the full-game actual is 0.5002 (2024-25) and 0.5014 (2024-26 training); the 1H **closing** total is 0.5034 x the full-game fair total; the standard deviation of (actual 1H minus 1H close) is 11.3 to 11.8 points; the model's own over Brier at the close sits at 0.2527 to 0.2509 across the sigma grid, i.e. no better than a coin flip on the over, which is what an efficient close implies; mean (close minus actual 1H) is +0.34 points.
- A second script audits an "opener-anchored blend" for NBA spreads (full game and 1H): fair = opener + 0.30 x (model - opener). That is a market-input construction by definition; doctrine-incompatible.

Grades:

- *Evaluation discipline:* strong. Preregistration, nested selection, paired bootstrap, an explicit gate, a published null. This is the same shape as the bayesratings and mod58 combs found worth borrowing.
- *Baselines and the market:* it grades against the market close (MAE, Brier, log loss, CLV in points), but the model under test is a market-blended one, so the comparison tells us about their construction, not about ours.
- *Doctrine:* **incompatible as a model** (0.65 prior at the line; opener blend for spreads). Harness and cross-check only.
- *Contamination:* not assessable from what was read. The upstream full-game fair total comes from a "cloud totals SOS" and "injury split" stack in other scripts that were not read. The 0.0 parity assertions claimed in the JSON are the author's own checks.
- *Activity:* very active (created five weeks ago, pushed the day before this comb). *License:* none. Ideas only. Nothing is copied.
- *Claims not verified:* the 1H scale and sigma numbers above are README / JSON-level claims. The repo's `clv_1h.json` that is published for the frontend shows 2 NFL rows and no NBA rows, so the author's own live 1H tracking has no NBA sample yet.

### 2.2 JDSB123/gbsv_nba_v6_git ("NBA GBSV v6", 6 markets: 1H and full-game spread / moneyline / total)

The one repo whose description names period markets. Created 2026-03-22, last push 2026-04-15, 1 star, no license. The README is infrastructure-first (container, Azure, env contract, health endpoints). It states a data pipeline that **pulls first-half odds** (`totals_h1`, `spreads_h1`, `h2h_h1`) from an odds API. The only evaluation artifact read is `src/models/artifacts/metrics.json`: MAE and RMSE for home and away points (633 training rows), 1H MAE roughly 6.8 for each side, plus ensemble MAE and a calibration coefficient and intercept for each of FG and 1H. No probability scoring, no Brier, no log loss, no market comparison, no walk-forward statement in what was read. Quantile models at q10 and q90 are shipped, which is an interval idea but not an evaluated one. **Grade: no evidence of strength; a pipeline, not a graded model.** Whether odds feed the model's features was not determined (the odds client and a `models/odds_utils.py` exist), which is itself a doctrine question that stays open. No borrow.

### 2.3 yshmyel/matchlab-mobile (soccer 1H and NBA research PWA)

Active (pushed 2026-12-28), no license. The README is unusually candid: retrospective tests are labelled "not forward results or profit", forward sample size starts at zero, snapshots are deduplicated and graded later. Its 1H model is **soccer** (Poisson, temperature calibration chosen on an earlier validation block, a chronological test block with log loss, Brier, confidence bins and a frequency baseline). The NBA side is a full-game winner display and an NBA N+ player-hit-rate research feature; NBA period scores are shown, not modelled. **Grade: honest process, wrong sport and wrong market for this row.** The one transferable idea is the staging (temperature calibration picked on a validation block before a later held-out block), which MOD-13's own calibration failures (ECE 0.025 to 0.043 against a 0.025 bar) could use as a check; see borrow 2.

### 2.4 basewinner/nba_first_half_ml (NBA first-half moneyline classifier, notebooks)

Created 2026-10-07, pushed 2026-10-26, no license, 42 KB, four notebooks plus a sample CSV. Target is "home team wins the first half" (a **moneyline**, not a total or a margin line), rolling first-half points for and against as features, "model-implied moneyline" output and "decision-support signals". The README names no evaluation metric, no baseline, and no out-of-sample split; the notebooks were not read. **Grade: demonstration project, no evidence.** Rejected.

### 2.5 The rest, shallow looks

- `sejaldua/bayesian-basketball` (MIT, 2021): a class project on whether making more threes in the first half raises full-game win probability. Not a period line model. Reject.
- `arunkv1/NBAScorePrediction` (2021, no license, two scripts, no README): "predicts the score after the first quarter." That is a Q1-to-final score regressor, the reverse direction from a Q1 line. Not read beyond the file list. Reject.
- `kevinsigey/NBA_Predictor` (no license, active): game, spread, total and prop predictor; its README is deployment prose. The search hit was a design spec about NBA "parity", not period lines. Not graded beyond metadata. Reject for this row.
- `Rodantmat/Alphadog` and `ethanlee1276/App`: code-search noise (a Cloudflare-workers MLB engine and a multi-sport demo app). No NBA period model. Reject.
- `proerror77/monday` (MIT): a code-search hit for a prediction-market dip study. Not a period model. Reject.

## 3. Borrow list

All items are reimplementations from our own banks; the only substantive repo is unlicensed, so no code is adapted.

1. **Preregistered nested walk-forward plus an explicit ship gate for scale and sigma choices (from edge-quant's audit shape).** Serves MOD-13's calibration lane. MOD-13 failed every calibration bar and its over-surface slope was unstable near 4; any fix (a dispersion multiplier, a share scale, a recalibration) is a parameter chosen after seeing results, which the evidence rules make a multiple-testing problem. Specification: write the candidate grids and the gate before touching the holdout, choose on the training block of a nested walk-forward only, and score paired deltas with a game-day block bootstrap. *Settling test:* apply to MOD-13's own 1Q and 1H total dispersion on the >= 2024-10-01 holdout; ship only if a pooled calibration or log loss metric improves significantly, is not worse in either season, and nothing else is significantly worse. Process, not a new model.
2. **Calibration staged on a validation block, scored on a later held-out block (from matchlab-mobile's pipeline description).** Serves the same lane. Temperature or slope calibration fit on an earlier validation block, then scored once on the later test block. *Settling test:* does the ECE of the 1Q and 1H total over-surface fall under the 0.025 bar on the held-out block after calibration fit on validation only. If it does not, the failure is not fixable by scale alone.
3. **Reference numbers to compare our banks against (from edge-quant's JSON; claims until we reproduce them).** Not a model borrow, a checklist. On our own banked data, compute: the 1H actual share of full-game actual points (the repo reports about 0.500 to 0.501); the 1H close total as a share of the full-game close total (the repo reports about 0.503); and the standard deviation of the 1H actual total about the 1H close (the repo reports 11.3 to 11.8 points). If our numbers differ materially from these, it indicates either a sample-definition problem (overtime handling, how Q1 + Q2 is summed) or a regime difference. The same exercise for Q1 would give the missing reference since no public repo reports Q1 at all. *Settling test:* the three numbers are computed on the MOD-13 holdout games and recorded next to the BUILD-REPORT.
4. **A price witness for 1H spreads and totals (data-source pointer, not a code borrow).** The repo's published audit uses Action Network first-half open and close totals and spreads (n = 2,277 matched 1H totals, 2024-25 to 2026-27) as its witness. MOD-13's own spreads are UNGRADEABLE-ON-PRICE because the banked feed is single-sided with inconsistent line-sign conventions, so an independent two-sided 1H spread source would close that gap. **Before any build, the CLAUDE.md rule applies: a new scraped source needs a recorded ToS or permission check, and AN has not been checked here.** *Settling test:* the ToS check first; only if cleared, a pull of 1H spread open/close for the holdout window and a check that line-sign conventions reconcile with ESPN period scores before any grading.

## 4. Verdict on the rest

Nothing found beats what MOD-13 already runs, and the public field does not even try to be graded the way MOD-13 is graded: no repo reports a first-quarter total or margin model with Brier or log loss against a de-vigged market. The honest reading of the one real audit (edge-quant) is consistent with the row: a proportional 0.50 scale of the full-game total is hard to improve by tuning scale or dispersion, which is the baseline MOD-13 beats by 0.0055 nats on totals; and an efficient 1H close leaves essentially no over Brier skill. The row's own finding that the model loses to the de-vigged market on totals (+0.0277 Q1, +0.0462 1H nats worse) is not contradicted by anything seen. No public model qualifies as a competing construction, a harness we lack (beyond borrow 1), or evidence of an edge.

## 5. Briefs for owner contact

None. No borrow needs the owner's permission because nothing will be copied; all four borrows are reimplementations from our own banks or a ToS check on a data source. (For completeness: danielpcar9/edge-quant has no license; if Luc ever wanted to use its fetcher for AN 1H lines directly, that would need a brief, but the case is weak because the fetch logic is ours to write once the ToS check clears.) I contacted no one.

## 6. What I did not check

- No code was read beyond the two evaluation scripts' headers and first ~7,000 characters of one, the first 12,000 characters of one results JSON, and a small metrics file. Nothing was run, nothing re-derived; every number from a repo is its author's claim.
- The helper caps file reads at about 12,000 characters, so the later arms of the edge-quant results (the SV arm, and pooled tables for the sigma arm) were not read. The scale arm's gate and the pooled deltas were.
- Repo search depth: 14 searches, most of which returned zero or one repo, so the surface is thin. GitHub search ANDs terms and misses repos whose only period content is in notebooks or in a results file; code search (3 queries, the budget allowed 4) returned mostly noise on long phrases. Hugging Face, Kaggle, blogs and papers were not searched; quarter-by-quarter NBA models there were not looked for.
- `basewinner/nba_first_half_ml` notebooks were not opened; `gbsv_nba_v6_git` source files other than a metrics file were not read, so its feature set (including whether market prices are an input) is unverified.
- Q1 specifically: nothing public was found for a first-quarter line model at all, but the absence is a search result, not proof.
