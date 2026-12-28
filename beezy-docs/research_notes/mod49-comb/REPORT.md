# Comb report, MOD-49 (nba-steals-thick): NBA player steals prop models on public GitHub

Combed 2026-12-27 by a Sonnet comb worker (wave 2, item 7). Read-only: GitHub search through the shared throttled helper, READMEs, trees, and four named files. No clone, no code run, no repo owner contacted. The full query record and every repo seen are in `INVENTORY.md` beside this report.

Registry note owed: `beezy-docs/WORKSTREAMS.md` was not edited by this worker (50 workers share it). The MOD-49 row still owes a one-line comb note pointing at this report.

Contradictions with the row text or cited reports: none found. Nothing public touches the row's own numbers (MOD-28 / mod-stl-v2 incumbent, the B1-B5 bars, the BettingPros panel counts). I did not read the MOD-49 report file itself; I read only the row as registered.

## Headline verdict

**Pass on adoption. Borrow five small diagnostics and grading habits (below). No public repo beats, or even matches, the MOD-49 design.**

The row is a dedicated bottom-up NBA Steals model (minutes distribution x steal-rate leg x per-tier dispersion, one frozen Beta calibration, market as witness and grading only). The public field for NBA steals is nearly empty:

- Of roughly 35 NBA player-prop repos surfaced by 14 repo searches and 4 code searches, almost all model points, rebounds and assists (a few add threes). Only four mention steals at all, and only two do anything with them: a ten-stat library function that prices steals as a Negative Binomial (sportsdataverse-py, MIT), and a research folder that ran a steals count model graded on ROI against a blind-under baseline (emets393/new-wagerproof, no license). A third (Rithvik09/NBA-Player-Props-Analyzer) lists steals as a supported prop but publishes no steals numbers and trains with market-derived features in the stack.
- The one outside steals result that exists is a null: the new-wagerproof steals Negative Binomial at the top-10 percent edge slice (n = 2,635) reads ROI +2.83 against +2.83 for a blind under on the same rows (delta +0.00, repo's own table). That is a README-level claim from the repo's generated brief, graded on ROI, not on calibration, so it is weak evidence either way, but it does not contradict our stance that steals is hard to beat and that the bars should be calibration and paired log loss, not ROI.
- Nothing in the field splits steal rate by opponent ball-handler concentration, uses an exposure proxy from starter/closing overlap, or convolves a minutes distribution with a rate leg for steals. The sportsdataverse construction is the closest cousin and it is the thin form MOD-49 deliberately replaces (point-rate shrunk to a minutes-and-role tier, scaled by projected minutes and a pace factor).

So there is nothing to adopt. There is, however, one repo with real evaluation craft that sharpens our grading (sportsdataverse-py), and one with a useful diagnostic frame (new-wagerproof's Poisson / Negative Binomial / empirical-bucket triple against a blind-under baseline).

## 1. Per-repo grades (inspected in depth)

All claims below that come from a README or a repo's own generated brief are labeled as claims; I verified none of them by running anything.

### 1.1 sportsdataverse/sportsdataverse-py (best find; borrow the grading ideas, pass on adoption)

- Metadata: 141 stars, MIT, not archived, pushed 2026-12-28 per the API (very active), a polars-first sports data library across 100+ leagues. It is a library, not a betting model repo, but it ships an NBA player-prop stack (`sportsdataverse/nba/nba_player_props.py`) and the fitting scripts (`tools/models/nba_prediction/fit_player_rate_prior.py`, `fit_player_props.py`).
- What it does for steals: per-minute rates from box logs, shrunk toward the pooled rate of a minutes-and-role tier (four minutes bands split by starter share, eight tiers) with `k` pseudo-minutes per stat; projected onto expected minutes and a pace factor; counts priced as Negative Binomial with `var = dispersion * mean`; `stl` has its own fitted `stat_dispersion` (median single-game var/mean over rotation player-seasons, >= 15 games and >= 15 mpg). An optional recent-window mixture reweights toward a player's last 10 games when his minutes have moved.
- Evaluation discipline (file docstrings and a constants-file comment, claims by the author): every input is pregame (the player's earlier games, a tier prior from before the date plus the previous regular season). `k` is chosen to minimize mean CRPS on 2024-25 and 2025-26 rows. The shipped constants were then checked once on a window no props constant had used (2021-22, 25,373 player-games, 164 days), with the keep rule written before the run, and bootstrap standard errors clustered by game day and, separately, by player. Claimed result: CRPS gain against raw rates on all nine stats, z from 3.0 (points) to 5.9 (steals), with steals the largest gain; 80 percent interval coverage rises on every stat and moves no more than .01 from .80. The gain is concentrated in a player's first 10 games and is about zero after 30.
- Baselines: raw (unshrunk) rates only. No de-vigged market comparison, no log loss at a line, no ECE, no CLV in the files I read. So it says nothing about the market, which is the comparison that matters here.
- Doctrine: market-free (box logs, team ratings, schedule). Compatible. Reimplementation only in any case (Python/polars stack; our banks and our T2 minutes mixture differ).
- Verdict on the model: it is the thin shared-engine form. Its steals leg has no opponent leg, no ball-handler exposure proxy, no per-evidence-tier dispersion, and a single dispersion constant per stat. It does not beat what MOD-28 already ships, and it is not a candidate to replace MOD-49's design. Its value is in how it grades (borrows 1, 2 and 4 below).

### 1.2 emets393/new-wagerproof (research folder `research/bball-odds/`; borrow a frame, pass on adoption)

- Metadata: no license (default copyright, ideas only), pushed 2026-12-28, ~1.16 GB, a large private-looking research monorepo with a folder of about 90 NBA briefs and a ledger (`NBA_PROVEN.md`). Odds history acquired from a paid odds API, 2023-24 to 2025-26, T-60 close per its stated policy.
- The relevant file, `nba_props_count_model.py` (read in full, ~5,000 chars plus tail): a Poisson-objective LightGBM predicts the mean, then P(X > line) is priced three ways: Poisson, Negative Binomial with dispersion fitted on TRAIN rows only (method of moments), and an EMPIRICAL bucket read (bucket train rows by predicted mean using train-only quantiles, read survival at the line off the empirical distribution). Rolling origin refits every two months. Covers blocks, steals, threes, assists, rebounds, points. Graded at the T-60 price against BLIND UNDER on the identical rows, with the stated reason that the prop market's standing over-shade makes any comparison to 50 percent meaningless.
- Claimed steals result (its generated `NBA_PROPS_COUNT_BRIEF.md`): top-10 percent at the best line, n = 2,635: Poisson ROI +1.30 vs blind under +2.31; Negative Binomial +2.83 vs +2.83; empirical bucket -1.22 vs +0.83. Pooled over six markets the NB variant is within noise of the blind-under baseline. The author's own reading is that none of this is an edge.
- Discipline: rolling origin, train-only dispersion and bin edges, leak-safe features claimed, a market-aware baseline on identical rows. Weaknesses: the metric is ROI (the flattering one) with the strongest-disagreement slice chosen after the fact, there is no log loss or calibration slope in the table, and the NBA ledger itself says earlier game-model results were retracted because the market was in the feature stack. Whether the props feature frame (`feature_cols` in a sibling file I did not read) carries the line is NOT verified; do not assume it is clean.
- Doctrine: the count model prices against the consensus line but I could not verify the market is absent from features. Treated as a harness and frame borrow only.

### 1.3 Rithvik09/NBA-Player-Props-Analyzer (reject as a model; one fact worth noting)

- No license, pushed 2026-11-24. README claim: 14 prop types including steals, blocks, turnovers and stl+blk, per-prop XGBoost regressors and classifiers, isotonic calibration, walk-forward AUC and Brier reported per prop before saving, 408 features.
- The README itself states 11 market features (opening line, current line, implied over/under probability, consensus std, sharp-action score, bookmaker count, and so on) are in the feature schema, trained as zeros until history accumulates. A model that trains on market prices is doctrine-incompatible as a model. A 75/25 blend of ML output and a recent-average baseline is a heuristic blend, not a calibrated count distribution.
- No steals numbers published in the README. Not useful beyond confirming the steals prop is a common menu item and almost never a graded one.

### 1.4 johnshun001/nba-props (honest process; no steals; idea-level borrow only)

- No license, pushed 2026-09-09. README claims 276 passing tests, a pooled quantile ensemble (LightGBM quantiles, XGBoost, quantile forest, a Torch quantile net) with conformal intervals, an HMM minutes model, a lineup-uncertainty module, a teammate-shock module, Shin de-vigging, and gates that return `NOT_READY` and emit no bets. Its own status box says the database holds a single day of odds, so calibration cannot be fitted and every downstream gate is closed. Points, rebounds and assists only.
- Grade: an honest-by-design pipeline with no performance evidence at all (by its own admission). Walk-forward and "every rolling stat shift(1)-ed" are claims. The file names (`hmm_minutes.py`, `teammate_shock.py`, `lineup_uncertainty.py`) match the legs MOD-49 builds (minutes distribution, teammate availability), but I did not read them. Idea-level only; nothing is verified.

### 1.5 RonTonPeso/nba_alpha_prop (MIT; points, rebounds, assists; process peer)

- MIT, pushed 2026-11-27, 0 stars, a student portfolio project. XGBoost + hierarchical Bayesian (PyMC) + lineup shifts for PTS/REB/AST, compared to Kalshi market mid; "no bets, no EV claims" and "gap is not edge" are the README's own stance. Feature clock stated: `event_time < as_of` and `available_at <= as_of`. A `docs/results/` folder holds Calibration/Brier reports per milestone (not read). Tree shows injury classification with a held-out evaluator.
- Grade: the closest doctrine cousin of the lot (model probability beside market, no EV claim), but a portfolio piece with no steals coverage and no evidence I could verify. The `available_at` clock is the same idea as our causal layers; not new to us.

### 1.6 letonny/nba-player-prop-prediction ("CourtVision"; MIT; selection-risk flag)

- MIT, pushed 2026-11-28. README claims: 105,252 player-game rows, four seasons, 52 ML candidates evaluated, CatBoost / XGBoostLSS / NGBoost, a dedicated minutes model with chronological validation, calibrated over/under probabilities, 26,649 eligible test appearances, 7,695 "historical selections". Points, rebounds, assists, threes. Describes itself as "not a validated live betting system".
- Flag: 52 candidates scored against one test set, with confidence-based selection policies reported on that same test, is the selection-on-evaluation failure the skill warns about. No steals. No market comparison seen in the README.

### 1.7 Roho9/nba-props (no license; honest null; one data-source note)

- No license, pushed 2026-11-26. README claims: minutes x rate forecasting with stated uncertainty, rejects fragile props, paper mode only, and publishes NO QUALIFYING PICKS every day so far because its own walk-forward validation has not passed (there is a "Current validation result" section I did not read). That is a refreshingly honest null, README-level.
- Data note (claim): ESPN public JSON (undocumented) carries DraftKings player props including the last quoted lines for finished games, which the author uses to backtest; The Odds API markets are listed as including steals, blocks and turnovers. We already own a BettingPros panel and the BestBook tape for steals; the ESPN route would need its own ToS check (the repo says ESPN is undocumented and opt-in) before any use.

### 1.8 merrittocratic/nba-props (capture-only tape; context, not a model)

- No license, pushed 2026-12-27. A daily raw-snapshot capture of NBA player-prop lines and prediction-market prices for later grading (open / morning / close snapshots per game, byte-for-byte JSON, manifest, credit guard). The README's market list is points, rebounds, assists, threes, PRA, PR, PA, RA on the odds API and the matching Kalshi series. No steals market in the capture, and no model in the repo.
- Relevance: a data point, read from a README, that steals props are the thin end of the market even for someone building a tape. It lines up with the row's Dec 15 liquidity gate as the family's live-rep step; it does not move it.

### 1.9 rnsapountzis/nba-player-props-ml-pipeline (reject; flattering metrics, synthetic lines)

- License reported as NOASSERTION, pushed 2026-05-04. README claims 7 seasons, 900+ features, LightGBM ensemble, 6-fold expanding-window walk-forward, AUC 0.73-0.75 on PTS/REB/AST, a multi-layer leakage-detection framework.
- Flags: the headline metric is AUC on over/under direction (not log loss or calibration at the posted line); validation lines are "synthetic" lines generated from the author's own private features and matched to real lines at correlation 0.985-0.987, so the model is largely graded against a near-copy of itself; the public repo ships only validation code and summary results. Not a strength report we can use.

### 1.10 ron2k1/courtside-showcase (reject; flattering metrics; private source)

- No license, pushed 2026-10-27. A showcase repo: the engine source is private. Claimed: 9.1M odds snapshots collected, 33,408 scored projections over 91 slates, 632 policy-passed wagers (322 points, 310 assists), hit rate 75.9 percent against a 55.0 percent breakeven, +240 units, +38 percent ROI, per-stat temperature calibration, de-vigged against Pinnacle.
- Flags: headline is ROI and hit rate (the flattering ones); the wagers come from two extreme probability bins (bins 0 and 9) through a "bin policy" gate that the README describes as chosen from the same backtest; 632 bets from 33,408 scored; no log loss, no paired baseline against the market, and the artifact is not public. A 76 percent hit rate on a market this efficient is a claim that deserves a leak audit, not a borrow. No steals.

## 2. Seen but not inspected in depth

Soskid107/nba-prop-engine (MIT; README skim only: points/assists/rebounds are the stated supported markets, "trust-aware calibration" and a Guardian check; no evidence section read). The remaining repos (about 25 more, including code-search hits such as SamBamCH/ivan, rshah34/tipsheet, KammartA1/NBA-PRA-APP, jameshammondiii/NBA_Player_Prop_Simulator, jamesbrown1417/NBL, Absinthe-007/DK-Research-Bot) are listed in `INVENTORY.md` with metadata and a one-line reason; I ran out of the in-depth budget (10 repos) before reaching them. The two repos whose search hits returned 404 on README fetch (praveenpuviindran/propedge, vemana05/sports-prop-prediction-engine) were moved or removed.

## 3. Borrow list

None of these needs a code copy. Everything is a reimplementation or a protocol change for the heavy phase, and each costs at most one extra arm or one extra report column. Any added arm counts toward the variants-tried tally for the multiple-testing penalty.

1. **Player-clustered bootstrap next to the game-clustered one (from sportsdataverse-py).** Serves MOD-49 B3 (paired LL vs the reproduced MOD-28 v2 form, game-clustered LB95 > 0). Steals per player are strongly correlated across a player's games, so a game-clustered interval can be too narrow when a few high-volume steal players drive the gain. Settling test: on the frozen holdout, report B3 under both clusterings; if the player-clustered LB95 is not above zero while the game-clustered one is, B3 is recorded as PASS-game / FAIL-player and the verdict says so. No change to the preregistered B3 threshold; this is an added report line, stated before the run.
2. **Pseudo-minutes tier shrinkage as an ablation arm for the steal-rate leg (from sportsdataverse-py).** Reimplementation of "rate = (stat_sum + k x tier_rate) / (min_sum + k)" with minutes-and-role tiers, k chosen by CRPS on the dev window only. Serves: the steal-rate leg's player baseline and the per-evidence-tier dispersion leg. Settling test: one extra arm in the heavy-phase fit, paired LL against the leg as preregistered on identical rows; keep only if its game-clustered and player-clustered LB95 are both above zero, otherwise record as null. Their claimed finding that the gain sits in a player's first 10 games and vanishes after 30 is also a ready-made shard: stratify the paired LL by games-played bucket (a stored panel column) and check that the gain, if any, is in the low-sample rows, where our priors are least informative.
3. **Blind-under (and blind-over) baseline on identical rows as a stored panel shard (from new-wagerproof).** Serves the Dec 10 sharding directive and B2's priced-slice repair. The incumbent reads a priced-slice bias of -1.08 pp; a blind-side column tells us how much of any priced-slice bias is the market's own standing lean at those rungs versus the model's. Settling test: report realized over-rate minus de-vigged consensus over-probability per rung on the holdout; if that gap alone is of the same sign and comparable size as the incumbent's bias, B2's |bias| bar is partly measuring the market, and the report must say so before anyone reads B2 as a model failure. Diagnostic only; no bar changes.
4. **Empirical-bucket cross-check against the parametric Negative Binomial (from new-wagerproof).** Bucket the dev-window rows by predicted mean (train-only quantile edges), read the empirical survival at each rung, and score it on the holdout against the Beta-calibrated NB on the K>=3 priced slice, paired. Settling test: if the empirical bucket beats the calibrated NB with a paired game-clustered LB95 above zero, the parametric shape or the dispersion leg is the bottleneck, which would be news for B2. Their own steals table has the empirical bucket worse than NB, so the expected result is no gain; the test is cheap and it guards against a shape error.
5. **CRPS as a secondary dev-window score for choosing dispersion and shrinkage (from sportsdataverse-py).** The row's grading is all at one threshold (K>=3 rungs). CRPS scores the whole count distribution, which is the thing the dispersion leg claims to get right. Settling test: pick the per-tier dispersion by dev-window CRPS as a labeled variant and compare its paired LL at the rungs; it either earns its interval or it does not. Dev window only, frozen before the holdout is touched.

## 4. Verdict on the rest

- No public repo models NBA steals bottom-up (opponent turnover propensity by ball-handler concentration, ball-handler exposure, pace and possession environment, availability, convolved with a minutes distribution). Nothing found displaces MOD-28 / mod-stl-v2 as the incumbent or the MOD-49 design as the build.
- The public field for this market is thin because steals is a thin market (README-level evidence from the capture repo and the near absence of steals in every other repo). That is consistent with the row's own caution that the Dec 15 liquidity gate is the live-rep step and is not moved by this build.
- No repo showed any forward evidence (CLV or settled out-of-sample) on steals. Do not read any ROI or hit-rate figure above as an edge.

## 5. Briefs for owner contact

None. Nothing here needs permission: the only borrows are protocol ideas, and the one permissively licensed repo with code of interest (sportsdataverse-py, MIT) is not being adapted. No owner was contacted.

## 6. What I did not check

- No code run, no data downloaded, nothing cloned. I read READMEs, trees, and four files (two in sportsdataverse-py, the count-model script and generated brief in new-wagerproof). No sibling feature files (`nba_props_model.py`, `fit_player_props.py`) were read, so whether new-wagerproof's props features exclude the market line is unverified.
- Search depth: 14 repo searches, 4 code searches (the budget). GitHub repo search ANDs terms and ranks by relevance, so a repo that never says "steals" in its description or README but models it in code would only surface through code search; only four code queries were run. The code query for the opponent-turnover steal-rate construction (`steals_rate opponent turnover nba prop`) returned zero hits, which supports but does not prove that no public repo builds that leg.
- 10 repos inspected in depth; the rest only from search metadata. Star counts, push dates and licenses are from the search API at run time.
- The `NBA_PROVEN.md` ledger in new-wagerproof (only its first 12,000 characters) and the many other briefs in that folder were not read; there may be further steals or props findings there.
- Roho9's "Current validation result" section and RonTonPeso's `docs/results/` were not opened.
- Anything described above as a claim (hit rates, AUC, ROI, CRPS z values, "no qualifying picks") is the repo author's statement, not something I verified.
