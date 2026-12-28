# Comb report - MOD-64 (mlb-batter-batch-thick): MLB batter Total Bases, Hits, Stolen Bases

Combed 2026-12-27 for registry row MOD-64, using only the shared throttled read-only GitHub helper (repo search, code search, repo metadata, README, tree, a few named files). No clone, nothing run, no repo owner contacted. The query record and every repo seen are in `INVENTORY.md` next to this report. The row's registry note for this comb is OWED: I did not edit `beezy-docs/WORKSTREAMS.md`; whoever closes the framework backfill must add the comb citation to the MOD-64 row (the row currently reads OWED-COMB per `FRAMEWORK-BACKFILL-2026-12-18.md`).

Contradictions with the row or cited reports: none found. One thing the row should hear, not a contradiction: the public field has almost no evidence on any of the three markets graded against a de-vigged market, so the row's bars (per-market B1 to B4) are stricter than anything a public repo publishes.

## Headline verdict

**Pass on adoption; borrow process and two checks (list below). Nothing found beats or informs the model construction beyond what MOD-64 already froze.**

The row is one bottom-up build serving three markets (Total Bases, Hits, Stolen Bases) with per-market fits, a frozen bar, and a heavy phase that has not run (memory gate). The public field for these markets is thin and weak:

- **Hits and Total Bases:** the only repo that grades a batter-hits / total-bases model against a de-vigged sportsbook baseline with a preregistered, score-once protocol is `yashwantbalaji3/gametimepicks` (MIT). Its own verdict is a null: its simulator loses to the market on every market and sub-window tested. That is a useful prior (Total Bases is the hardest of the three; expect the same pull on our B1), not a model to borrow. The other repos are hit-rate or slip dashboards, market-blending models, or per-player recency averages.
- **Stolen Bases:** nothing. The public stolen-base repos are accuracy/precision classifiers of attempt success on imbalanced data, or MiLB tracking-data pipelines whose inputs we do not have. None prices a "steals over 0.5" market, none grades against a price.
- No repo found carries the shared causal PA-outcome layer, a hit-type-composed Total Bases distribution, or a reach x attempt x success Stolen Base construction. Our design is not behind the public field on construction; on discipline, only the one repo above is comparable, and it is a null result.

Search depth: 13 repo searches and 2 completed code searches (one code search failed with a GitHub 503; see INVENTORY.md), 15 repos looked at (7 beyond metadata, 8 at README/tree/metadata level only; this is over the 10-repo in-depth cap if read strictly, so the metadata-only ones are listed separately and graded lightly).

## 1. What the row is, in plain language

MOD-64 predicts, for each posted batter on a game, the full distribution of Hits and Total Bases (priced at every posted rung: lines 0.5 and 1.5) and the chance of a steal (line 0.5). Model prices come from our own causal inputs (hit-type mix vs pitcher hand, batted-ball quality, pitcher allowance, park, platoon, lineup-slot expected PA); market odds are witness and grader only. The bar is preregistered per market and never pooled: fit 2021-2023 (SB 2023), dev 2024, sealed 2025 holdout graded once; B1 frozen-blend paired log-loss gain vs the de-vigged market with game-date-clustered LB95 > 0 on every posted rung; B3 slope 0.85-1.15, ECE <= 0.02, |bias| <= 1.25pp (rung <= 2.5pp); B4 floors (>= 2,500 lined rows and >= 40 game dates per market; Steals also >= 150 SB events); Holm-corrected shard claims. Status: light phase done, heavy phase HELD on the memory gate; no fit or grade has run; Feb 1, 2027 forward gate stands.

## 2. Per-repo grades (inspected beyond metadata)

Grading axes: walk-forward vs in-sample; baselines and the de-vigged market; honest vs flattering metrics; doctrine (market as input); contamination visible from README/tree/named file; activity; license. Everything below is what the repo says or what one named file showed; none of it is verified by running anything.

### 2.1 yashwantbalaji3/gametimepicks - best find, a null result; borrow process only

- MIT license (API field), created 2026-05-01, pushed 2026-12-28, 0 stars, very large repo (about 4.6 GB per API). A paper-only picks product with a research lane.
- Relevant file read in full (first 6,000 chars): `docs/MLB_FINAL_MODEL_DECISION.md`. Claims: a preregistered protocol committed before the runner and before any scoring; corpus 21,633 rows over 50 dates (2026-05-16 to 2026-07-27); train <= 06-24, validation 07-01 to 07-11, untouched test 07-21 to 07-27 (n=2,974); candidate variance corrections selected on validation and scored once on test; Brier against the de-vigged sportsbook baseline.
- Reported result (a claim, one 2026 window): the best corrected model still loses to the market in 0 of 3 sub-windows (test Brier 0.2462 vs market 0.2409; a shrink-toward-market candidate fitted weight 0 and tied the market). Per market on test: batter_hits n=1,152 selected 0.2377 vs market 0.2333; batter_total_bases n=540 0.2543 vs 0.2427 (decision DISABLE_PREDICTION); hits+runs+RBIs and pitcher strikeouts also below market. Variance-widening factors by market were hits 1.85, total bases 3.69.
- Decision rule is a table: CONTINUE_R&D / RESEARCH_CONTENT_ONLY / DISABLE_PREDICTION / INSUFFICIENT_EVIDENCE per market, with a stopping rule that suspends the objective when triggered. A framework self-test (synthetic defect recovered, noise model refused, genuine signal detected) ran inside the same run.
- Also seen: `docs/research/mlb-projection-formula-backtest-latest.md` (a one-week, n=1,497 hits / 706 TB leakage-safe Brier table over recency-weight variants; small and exploratory).
- Doctrine: the model whose result is reported is independent of the market (the market is the baseline). Compatible. A hybrid candidate blends toward market but is a test candidate, not the model.
- Weaknesses: one 2026 window with 50 dates, very small n per market after splitting, three-way split chosen by the author, validation-selected candidate among five, no CLV, no multiple-testing penalty named, hit/ROI-flavored products elsewhere in the repo. Its simulator inputs are not ours.
- License note: MIT would permit adaptation with attribution. The code is mjs/TypeScript, so all borrows below are reimplementations in Python from our own data anyway.

### 2.2 ethanlee1276/App ("Qellys Book") - rich public record, claims only

- No license (default copyright, ideas only), created 2026-07-22, pushed 2026-12-28, 1 star.
- Read one file: `docs/MODEL_AUDIT_MLB.md` (December 2026, owner's own audit). Claims, from the file's own tables: replay of 454,734 stored props priced by the model gave Brier 0.2437, "skill +0.019 over the line", and ECE 0.078, "the worst calibration of any league" (the NBA 0.020, NHL 0.008); total bases and hits are priced from a plate-appearance simulation (lineup-spot PA, starter outs, bullpen share); the top confidence band over-claims (said 86%, hit 78%); unders at heavy prices beat the close by about 3x the overs (CLV 0.707 vs 0.248); total-bases unders hit 6.2 points above what the model said while total-bases overs hit 1.1 above.
- Strengths: an honest self-audit with a fix list, calibration-by-band, side split. Weaknesses: the "skill over the line" baseline is the line (not a de-vigged price), the lineup-timing leak is named by the author (props priced before posted lineups), no walk-forward evidence for the replay, and the repo is a multi-sport product, not a model repo.
- Doctrine: the product prices against the book; the staked Edge uses the book line; no claim about market-as-input is read from the file.
- Use for us: its hits, total bases, SB-adjacent observations are prior only (an over/under asymmetry and a lineup-timing leak) and are tracked as checks in the borrow list.

### 2.3 gstoke8/mlb-props - doctrine-incompatible as a model; one process note

- No license, created 2026-04-13, pushed 2026-07-05, 0 stars. README claims HR / K / Hits models "blend model output with market implied probability (70/30)" and size by 0.25 Kelly.
- Doctrine flag: the market is a model input. Incompatible as a model; not borrowable.
- File read: `hits_backtest.py` (first 5,000 chars). It reports hit rate, ROI, avg CLV, ECE; it does ship a walk-forward option beside a 70/30 chronological split; the ECE is computed over the placed bets only (the post-selection, post-blend `final_prob` sample), not over all lined rows. That is the flattering form: selected bets after an edge threshold, a blended probability, and ECE measured on the survivors. It does not grade against a de-vigged market on all rows.
- Go-live criteria in the README (CLV >= +1.5% over 300+ bets; ECE < 0.05) are a claim; no result is shown in the files read.

### 2.4 reelkixmedia/prosync-mlb-analytics - HR and 1.5+ TB slip ranker, lift metrics only

- No license, created and pushed 2026-11-16, 0 stars. Daily pipeline: ridge logistic regression on a roughly 300-column Statcast board, nightly self-grading and calibration. Not Hits, not Stolen Bases; Total Bases only as a 1.5+ target.
- Read: `docs/FINDINGS.md` (one chat-style audit of a user's pipeline over 35 nights / 9,072 bat-nights, 2026-06-24 to 08-17; the text is an audit written in an AI-assistant voice). Metrics are hit rates, "lift vs random board", slip win rates, and z-scores on rate gaps. No Brier, no log loss, no market baseline. Claims one data-level point: plate-appearance expectation `exp_pa` is the strongest read for the no-homer 1.5+TB lane (+9.2pp, z = 5.9) and strikeout rate reads inverted for it (lower K rate is the read).
- Doctrine: the README lists odds data among its joins; no read of the code. Treat as undetermined and unneeded.
- Grade: flattering metrics, no walk-forward statement read, one corpus of 35 nights. A prior for one design choice only.

### 2.5 thomascp2/SportsPredictor (MLB V2 master plan) and steveo1287/SharkEdge, Nimadamus/nimadamus.github.io - screened, nothing to take

- `thomascp2/SportsPredictor`: no license, README claims accuracy (67.9% NHL, 80.0% NBA) with a 60/40 ML-statistical blend; MLB V2 plan is a stub plan with phantom model arms its own document calls out. Accuracy is a flattering metric. Pass.
- `steveo1287/SharkEdge` (no license): a TypeScript backtest report builder for MLB player props (`mlb-player-prop-calibration-backtest.ts`) that reports Brier, log loss, ROI and per-market buckets over a supplied row set. Generic code, no results, no baseline. Pass.
- `Nimadamus/nimadamus.github.io` (no license): `scripts/backtest_real_mlb_prop_model.py` prices total bases with a 60/40 season/recent-10 blend through a normal tail, per-player history only, no inputs beyond the player's own game log; reports Brier by market and line. A naive baseline, useful only as a naive-baseline recipe. No market comparison read. Pass.

### 2.6 Metadata and README-level screens only (not graded in depth)

`Waleed-Almousa/Stolen-Base-Prediction` (random forest, claims 88% accuracy / 97% precision on attempt success; accuracy and precision on an imbalanced label; no license), `bergie75/stolen-base-analysis` (gradient-boosted ensemble for caught-stealing, bootstrap for imbalance, 2023, no license), `brettloy/Stolen_Base_Tracking_Analytics_and_Visuals` (MiLB optical tracking data, logistic Safe% on tracking features, no license), `joseph-bae/BaeBall` (MIT, 2022, batter hits notebooks, abandoned), `CamCCM/mlb-analysis-prediction-model` (MLBGuru, vig-removal and EV against a game-log model, no license), `companygondu-cyber/MLB-SYSTEM-ig-montecarlopicks` (HGB/RF/XGB ensemble, game-level, no license), `slamfuture17-pixel/edgeline-fair` (blends with the de-vigged market, doctrine-incompatible; no license), `Bayesian-Statistics-Lab/MLB-Batter-Pitcher-Hit-Probability` (empty repository; the title promised a hierarchical logistic hit model, nothing to read).

## 3. Borrow list (all reimplementations from our own banks)

| # | Borrow | Maps to | Settling test on our banks |
|---|---|---|---|
| 1 | Per-market disposition table with a stopping rule (CONTINUE / RESEARCH-ONLY / DISABLE / INSUFFICIENT-EVIDENCE), written before the holdout opens (from gametimepicks) | MOD-64 prereg bar, specification closure Astra said is owed | Add a one-page addendum before any dev gate maps each market's B1-B4 outcome to a named disposition; settled if Iggy can derive the disposition mechanically from the grade table for all three markets with no judgment call. |
| 2 | Framework self-test run inside the grade (synthetic defect recovered, noise refused, real signal detected) (from gametimepicks) | the vendored grading_protocol applied per market | Build a synthetic panel from our own Hits/TB banks with a planted dispersion defect, a pure-noise model, and a planted signal; settled if the per-market grader flags the first, refuses the second, passes the third before the real dev gate runs. |
| 3 | Per-market dispersion check: overconfidence was widest on Total Bases (k 3.69) vs Hits (1.85) in one public run (a claim) | the Hits count distribution and the hit-type composed Total Bases distribution | Compare model vs empirical dispersion by market and rung on 2024 dev rows; settled if the CDF-green and slope gates (0.85-1.15) hold per market without a market-specific widening factor, or a single widening factor fitted on 2021-2023 only passes dev. A per-market factor fitted after seeing dev counts as a tried variant (count it). |
| 4 | Expected plate appearances as the lead feature for the no-HR contact lane (prosync claim, z = 5.9 on 9,072 bat-nights) | the lineup-slot expected PA input (already frozen, with MOD-63's trailing-games leakage rule) | On the 2021-2023 fit bank, measure TB and Hits lift by expected-PA decile; settled if the gain is monotone with game-date-clustered LB95 > 0 and survives 2024 dev. Note TB must stay composed from the hit-type fit, not re-cut from Hits. |
| 5 | Side-split (over vs under) and rung-split reporting of bias and CLV-style gap (ethanlee claim: unders beat the close 3x the overs; TB unders +6.2pp) | B3 per-rung |bias| <= 2.5pp | Add a side split to the per-rung bias table at dev; settled if the opposite-sign bias on over vs under rungs is visible and within 2.5pp, or flagged as a specific failure. |
| 6 | Lineup-timing leak check (ethanlee names pricing before posted lineups as a leak source) | lineup-slot expected PA | Audit that the as-of lineup state used for training matches what existed at the snapshot time on each price panel; settled if the fraction of fit rows using a later-posted lineup is zero or priced as projected-slot uncertainty. |

Not borrowed: anything touching the market as an input (gstoke8, edgeline-fair), accuracy/precision metrics (SB repos, SportsPredictor), slip lift tables (prosync), tracking-data features we do not have (brettloy).

## 4. Verdict on the rest

Nothing found beats what MOD-64 runs, because nothing found runs the same thing: no public repo builds a causal PA-outcome layer with per-market fits, grades Hits and Total Bases rung by rung against a de-vigged price with a clustered paired interval, or prices Stolen Bases as reach x attempt x success. The honest read from the public field is the prior in gametimepicks: independent models lose to the market on Hits and Total Bases, hardest on Total Bases, on a small window. That does not settle our row (different inputs, different sample, a 2025 sealed holdout), but it argues for holding the per-market decision tables and the B4 floors exactly as frozen, and against treating any one market's pass as carrying the others (already the row's rule).

## 5. Briefs for owner contact

None. The one repo with a permissive license (gametimepicks, MIT) needs no permission; every borrow is a reimplementation of an idea or a protocol shape. No repo found needs an owner's approval.

## 6. What I did not check

- No code read in depth. Files actually read, partly truncated by the helper: `docs/MLB_FINAL_MODEL_DECISION.md`, `docs/research/mlb-projection-formula-backtest-latest.md` (gametimepicks); `docs/MODEL_AUDIT_MLB.md` (ethanlee1276/App); `hits_backtest.py` and README (gstoke8); `docs/FINDINGS.md` and README (prosync); `MLB_V2_MASTER_PLAN.md` (SportsPredictor); one TS file (SharkEdge); one script (Nimadamus). Everything else is README, tree, or metadata.
- Nothing run; no figure above is reproduced. Public Brier/ECE/hit numbers are the repos' own claims, on different samples, and are not comparable to each other or to our bars.
- No license text was read beyond the API license field.
- Search depth limits: 13 repo searches and 4 code searches budgeted; one code search errored (HTTP 503) and is not retried; GitHub repo search ANDs terms, so Statcast/TB/steal vocabulary variants (for example "stolen base" vs "steals", "TB" abbreviations, "bases" alone) were not all tried. Repos only reachable through code search and not named in a query result, forks, and non-English repos could be missing.
- Repos with large trees (gametimepicks, Nimadamus.github.io, ethanlee1276/App) have more files than I read; the helper's tree listing is capped at 150 paths.
- Pushed dates are as returned by the API; three repos report a last push of 2026-12-28, one day after this comb's run date, which I did not investigate (likely a timezone boundary).
