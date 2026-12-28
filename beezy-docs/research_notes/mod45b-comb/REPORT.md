# Comb report: MOD-45b (td-outlier-rule-2024-extension), public NFL anytime-TD and prop-price repos

Combed 2026-12-27 on branch beezy-ops/sonnet-comb-mod45b (base beezy-ops/reference-docs-2026-12-27). Read-only public inspection through the shared throttled GitHub helper; no clone, no code run, no repo owner contacted in any way. The full query record and every repo seen are in `INVENTORY.md` next to this report.

## Contradictions with the row text

None found. One public datum cuts across the row's neighborhood and is flagged here so it is not missed: an independent public anytime-TD model reports (its own claim, 981 graded player-games, weeks 13-15 of 2026) that a no-vig market beat its model in log loss and that a leave-one-week-out stack gave the model about zero weight, and that its own "stale line" test found nothing (n=52, ROI -1.5%). That is a different model, a different outlier definition and a tiny sample, so it does not contradict the frozen MOD-45b rule; it is consistent with the registry's existing downgrade of the overall MOD-45 blend to a LEAD and with the row's own flat-staking non-confirmation. Details in section 2.

## Headline verdict

**Pass on adoption. Three process borrows and one robustness idea.** MOD-45b is not a model family. It is a frozen context rule (best single-book YES implied probability at least 5pp below the cross-book median) applied to an existing blend (band recalibration plus w=0.32), graded as a paired log-loss gain against the market median, game-clustered, on NFL anytime TD. The public field has plenty of anytime-TD models (about 20 repos surfaced) and none of them tests a price-outlier shard the way MOD-45b does. The nearest thing is a one-line "stale line" test in one repo's ideas queue, run once on 52 rows with a null result. No public repo grades a model against a de-vigged cross-book median with game-clustered intervals; the best of them (touchdown-odds) explicitly says it has not been compared with bookmakers' odds on individual scorers. Nothing found beats or replicates what we run. The value is in how three repos run their evaluation (pre-set pass marks, a locked final test, a design fingerprint, a promotion rule) and in two structural ideas for the shard itself.

## 1. What the row is, and what was combed

- Market: NFL anytime touchdown scorer (YES price, rushing/receiving/returns, per the repo's own settlement convention). Sport: NFL.
- What it predicts: a probability. The row's claim is a probability claim, not a staking claim: on one-sided price-outlier rows the frozen MOD-45 blend gains log loss over the market median.
- Strength metrics and bars per the row: paired log-loss gain vs the market median, game-clustered 95% interval, floors stated in the row; 2025 derivation +0.00762 [+0.00185, +0.01315] (n=792, 226 games); 2024 extension +0.01111 [+0.00549, +0.01701] (n=766, 232 games); combined 2024+2025 +0.00934 [+0.00548, +0.01304] (n=1,558, 458 games, descriptive). Honesty flags in the row: 2024 blend parameters were fit on 2024 rows so the 2024 magnitude may be flattered; flat $1 staking at the best YES price confirms neither fold.
- Status: extension graded Dec 11, 2026; forward shadow card is MOD-45a. This comb is about outside ideas for the shard and its grading, not a re-grade.
- Combed: 14 repo searches and 1 code search that returned (two more code searches were queued behind other workers and withdrawn; budget 14 and 4), market vocabulary (anytime touchdown, anytime TD, TD scorer, NFL TD prediction) crossed with metric terms (brier, log loss, calibration, walk-forward, CLV) and with the shard's own vocabulary (line shopping, stale line, cross-book median, outlier). About 14 repos opened beyond a name; 9 read in depth (README plus evaluation files), the rest to README or tree level. The search surface is thin: several metric-crossed queries returned zero repos, and the code search surfaced more evaluation files than the repo search did (matching the SKILL's field note).

## 2. Per-repo grades (inspected in depth)

All README-level statements below are the authors' claims unless I say I read the file. Dates are as reported by the GitHub API (UTC); two repos show a last push of 2026-12-28, a day after the comb date, which is a UTC timestamp effect of hourly bot commits and not an error on my side.

### 2.1 anthonygombos7-stack/NFL-TD-Model ("NFL TD PowerScore"): the most relevant repo found

- What it is: anytime-TD probability for every skill player, daily site, walk-forward from 2016, with a market-check script and a public price archive. Construction is strikingly close to MOD-45: every carry and target valued at the league TD rate from its field position, recency weighted; player share of team xTD times a team touchdown expectation; teammates-out reallocation; QB rushing terms. One logistic plus monotone boosted-tree blend.
- Evaluation (read from `data/model_report.json` and `research/experiments.md`): expanding-window walk-forward, test seasons 2016-2026, 56,738 player-games, log loss 0.4763 and Brier 0.1529 against 0.5115 for a position-average baseline (claims, but the numbers are in the repo's own report file). Every idea tried is logged with its log loss and a keep/reject decision, including many rejections. Calibration table by probability band is published, including bands where it is off by 2 to 4 points. These absolute log-loss levels are not comparable to ours (all skill players, 2016-2026, a different population from our priced-panel rows).
- Doctrine flag: its team TD expectation uses the Vegas implied team total from spread and total, so market prices are a model input. Incompatible as a model under our doctrine (MOD-45 replaces exactly that term with our own fundamentals by design). The Top-plays bet filter also leans on FanDuel prices. Process and harness borrow only.
- The part that matters for MOD-45b: `research/market_check.py` plus `data/price_archive.json` grade model vs no-vig market on graded priced rows, including a "stale line" subset (book priced at least 1pt below every other book). Its own 2026-12-22 entry in `research/proposals.md` (a claim, read in the file) reports, on 981 graded rows: log loss model 0.4378 vs market 0.4236, market better in each of 3 weeks; leave-one-week-out stacking weight on the model about zero; stale-line subset 52 rows, ROI -1.5%, "nothing"; open-to-kickoff price moves efficient; model edges of 5+ points over FanDuel won 9.0% vs a claimed 15.7% (n=223). It also exposes an opposite-direction rule: a play is dropped if the other books price the player 10+ points lower than the model.
- Weaknesses: one author, one season of priced rows, 3 weeks, retrofitted rules (the 25% bet bar was chosen after looking at replays and the repo itself says only 5 of 23 such plays beat the close); the evaluation of record is the model's own backtest, and nothing here has a clustered interval.
- Activity: created 2026-12-03, pushed daily. Stars 0.
- License: proprietary ("All rights reserved", LICENSE read). Ideas may be reimplemented from our own banks; no code or data copied.
- Grade: highest relevance of the field, low weight as evidence. Useful as an independent reference point and as a source of test definitions.

### 2.2 carterrsorensen-hash/touchdown-odds ("Fantasy Football Model")

- What it is: weekly player TD odds plus a QB passing-TD model, dashboard, nflverse data only. Created 2026-12-25, pushed 2026-12-27. License: none (default copyright).
- Evaluation discipline (read in `experiments.md`): the strongest process of any repo seen. Model selection on 2021-2024 only; baselines named (position rate, position-and-workload rate); a `final_test.py` run once on 2025-2026 with pass marks set in advance (beat the workload baseline, beat it in each season with a gain whose 95% interval excludes zero, every calibration group of 300+ within 5 points); a "design fingerprint" hash printed with the result; "do not retune against 2025 and 2026"; and a leakage test file in `tests/`. The passing-TD model FAILED its own test (lost to a betting-lines-only baseline, gain -0.0010 [-0.0063, +0.0044]) and the repo says so. TD model on 12,106 player-games: log loss 0.3928 vs workload baseline 0.4007, gain 0.0078 (95% interval 0.0056 to 0.0100, claim).
- Doctrine flag: spread and total are used as features, but the repo runs the ablation itself: without betting lines 0.3957 vs 0.3928 with, so the Vegas lines are worth about 0.003 log loss in its model. It also states plainly that it has not been compared with bookmakers' scorer odds.
- Weaknesses: 2025-2026 final test through week 15 only; absolute numbers not comparable to ours; no market comparison at the player level.
- Grade: process borrow, high. Not a rival for the claim.

### 2.3 andrew-eglevsky/nfl-predictor

- What it is: Streamlit app for NFL games plus TD scorer chances, large `nflpred/` package. License: none. Created and pushed 2026-12-11.
- Relevant pieces (README claims plus one script header read): `scripts/td_vs_market.py` is a head-to-head harness, model vs no-vig market (sharp book where posted, else the median across books) on the same players and games, Brier and log loss, with a "recalibrated on earlier weeks" arm; `scripts/kalshi_td.py` pulls Kalshi pre-kickoff TD prices for played games and scores the model against them. The weekly `td_props.py --model-weight 0.3` option blends model with market (doctrine flag; a default, not a fitted weight). No head-to-head numbers are published in the README; the README's headline claims are about parlays and key-number margins (a "+3.1u a season" parlay replay at closing prices, a README claim I did not verify). I read no result files.
- Grade: idea borrow (an exchange TD price as a second witness), no evidence either way on the shard.

### 2.4 sports-data-hq/nfl-props-backtest (MIT, 2026-12-07)

- 4,353 player-games from 126 leading players (picked after the season, which the repo itself says biases the sample), five markets, 2025 season, median closing price across books. It reports that over/under closing prices were calibrated, and on anytime TD that short favorites at -150 or shorter scored 57.9% against 65.3% implied (126 games) and longshots past +400 scored 24.1% against 15.2% implied (79 games, interval 16% to 35%).
- Read as a claim: favorite-longshot bias on anytime TD closing prices, tiny and hindsight-selected sample. It is a description, not a strategy, and the repo says so. Useful only as a pointer that price-band shards of the anytime-TD panel are a known-interesting cut; our own frozen blend already uses band recalibration.
- MIT license; Python and R; data source EndzoneAPI (a paid key); nothing here we need to adapt.

### 2.5 NickAltstein/Propstein (Apache-2.0, pushed 2026-12-28)

- "Institutional quantitative receiving props terminal and CLV ledger": a production site plus engine. `src/td_backtest.py` (read, first 3,500 characters) is a genuine expanding-window walk-forward for an anytime-TD model, reporting Brier, log loss and decile calibration against a naive baseline of team implied TDs times lagged position share. Features and model fit only on prior (season, week). Doctrine flag: implied team totals from spread and total are inputs.
- Design idea that runs opposite to MOD-45b: it treats single-book edges above 12% as stale-line or feed anomalies and quarantines them to a diagnostics route instead of the execution board. Our shard's claim is that a book that is at least 5pp below the median carries information against the market median. Whether a more extreme dispersion band flips from information to bad-feed is a testable question on our banks.
- Also: a three-hash receipt chain (opening recommendation, closing snapshot, settlement), hashed canonical JSON. README is marketing-grade ("286 checks passing", claims). I did not read the evaluation outputs.
- License Apache-2.0 permits adaptation with attribution; we would still reimplement, because the repo is 2.5 GB and mixes a billing site with the engine.

### 2.6 mega-byte2600/nflprops (MIT, 2026-12-08)

- Marginal fits plus Gaussian copula for yardage props; the README leads with a calibration backtest that shows its own raw fits are poorly calibrated (touchdown mean-u 0.76 to 0.78 where 0.5 is calibrated), and says no strategy has robustly beaten a de-vigged market. Honest and useful as a candid negative, but about yardage and TD counts, not the scorer market or a price-outlier rule. No borrow.

### 2.7 CHZN1/nfl-anytime-td-model (MIT, 2026-10-03)

- Leakage-aware pipeline: train 2021-2023, validation 2024, final holdout 2025, prospective 2026 saves. Model chosen on validation and "not switched after looking at the holdout". Reports ROC-AUC and PR-AUC only (0.69 and 0.37-0.38): flattering-adjacent, threshold-free ranking metrics with no Brier, log loss or market comparison. Fixed relative-edge thresholds against book price. No evidence for or against the shard; pass.

### 2.8 seidcubro/priorline (NOASSERTION, 2026-12-27)

- Eleven models, 12,000+ picks graded against the price offered (README claims), expanding-window folds, and a promotion rule: a challenger replaces the incumbent only if it beats it by more than one standard error of the fold-to-fold difference. The README states plainly that "project every player and bet wherever I disagree with the book loses" (6,736 picks, 2025 blind), that its probabilities once ran 14 to 29 points hot, and that it could not out-predict the market on yardage. `any_td` is a random forest classifier. A candid negative that agrees with our own priors; no TD-specific numbers read.

### 2.9 TransferSportal/TransferSportal (no license), NFL anytime-TD content site

- No README (404). Tree is a social-content automation operation (Instagram posting jobs, a "CEO" directory of job prompts, daily boards). The one evaluation file read (`backtest_prior.py`) walk-forward grades a hand-weighted five-feature score, not a calibrated probability; `ceo/CLV_LOG.md` is mostly NBA ladder bookkeeping with closing prices n/a. Pass.

### Seen at README or tree level only (shallow)

sypher-eng/linefield (a static page, no license; nothing to inspect), realjeffreyau/Sportbook-Prop-Analyzer (MIT, NBA/WNBA cross-book dashboard, no evaluation of any kind), LeSingh1/edge-nfl (MIT; reports 94.7% accuracy and log loss 0.184 on 1.04M synthesized lines, a flattering headline on synthetic data; reject), mleopold2/td-edge-analytics (empty README, three files), nishmeh/nfl-touchdown-prediction-ml (prediction-market prices as model inputs, README feature list only, 33 KB; doctrine-incompatible and nothing graded), and about two dozen more names in the inventory that came back only as search hits.

## 3. Borrow list

All items are reimplementations from our own banks. None needs a license exception, so no owner contact is required.

1. **Pre-set pass marks plus a design fingerprint on every shard grade (touchdown-odds process).** Serves: MOD-45b and its forward shadow MOD-45a. State the pass marks before the grade (floor, interval, calibration group size), print a hash of the frozen definition (rule threshold 5pp, band-recalibration parameters, w=0.32, join) next to the result, and record that the fold was run once. Our row already froze the rule, the blend and the threshold; the missing piece is the fingerprint that proves the graded run used exactly those. Settling test: process, not statistical. The next MOD-45a forward-card grade JSON must carry the fingerprint, and a re-run of the 2025 derivation (+0.00762, n=792) must reproduce the same hash and the same number.
2. **Outlier-definition robustness table, descriptive only (NFL-TD-Model's "stale line" and "10+ points under" definitions; Propstein's 12% quarantine).** Serves: MOD-45b. On the combined 2024+2025 panel (n=1,558 rule rows), report the frozen rule's gain next to a small fixed family of neighbors: reference = cross-book median vs reference = minimum of the other books; threshold 5pp (frozen) vs a wider band as a pure "extreme dispersion" slice (the Propstein question, does a very large gap flip from information to feed error). This is a descriptive table, not a re-tuning: the frozen rule stays frozen. Count the variants run and apply a Holm penalty to any claim read from the table. Settling test: the table either shows the gain is smooth across the neighbors (supporting the mechanism) or concentrated in the frozen cell (supporting a selection warning).
3. **Flag-time versus close price drift for the outlier book (NFL-TD-Model's open-to-close queue item).** Serves: MOD-45a forward card, where CLV against the last pre-kickoff tape quote is already built. Add the split by day flagged and the share of outlier prices that shortened toward the median by close. If the outlier book usually converges, the log-loss gain is the price correcting, not a model view, which sharpens what the claim means. Settling test: forward weeks of MOD-45a, share shortened with a game-clustered interval, reported at the first n that clears 150 flagged rows.
4. **Exchange TD price as a second witness (andrew-eglevsky/nfl-predictor's Kalshi step).** Serves: MOD-45's "exchange-NO proxy" shard (already a LEAD on a proxy definition, since no exchange flag was banked). If our BestBook tape carries real Kalshi anytime-TD quotes, replace the proxy with the real exchange price. Settling test: re-run the exchange-NO shard with the real flag on the forward tape and see whether the proxy LEAD (+0.01162, interval crossing zero) holds. Contingent on the tape; I did not check what it carries.
5. **Promotion rule: challenger must clear one standard error of the fold-to-fold difference (priorline).** Serves: any future re-fit of the band recalibration or w. Small borrow, since our game-clustered paired interval already imposes a stricter version.
6. **Context only, not a borrow for this row:** touchdown-odds' own ablation puts the Vegas lines at about 0.003 log loss for an anytime-TD model; this is a ceiling reference for what MOD-45's by-design removal of the implied team total costs, and is worth a line in the MOD-45 registry note.

## 4. Verdict on the rest

Nothing public replicates or beats the shard, and nothing contradicts it on evidence we can weigh. The field's anytime-TD models are a few small repos from the last four months; the best-run one (touchdown-odds) is stronger on process than on scope, and the most relevant one (NFL-TD-Model) reports a market that beats its model on three weeks of priced rows, which fits our registry stance that the market is the benchmark and the blend role is a lead. The rule's honesty flags in the row (2024 blend fit on 2024 rows, flat staking not confirming) are not answered by anything combed here; the forward MOD-45a card remains the only evidence that settles them. Regarding doctrine, every model-side repo here either uses spread-and-total team totals as inputs or blends with market prices, so none is adoptable as a model.

## 5. Briefs for owner contact

None. Every borrow is a reimplementation of an idea from our own banks. The two repos with permissive licenses (nfl-props-backtest MIT, Propstein Apache-2.0) are not being adapted; the others are proprietary or unlicensed and only their ideas are used. I contacted nobody.

## 6. What I did not check

- No code was read beyond a handful of short named files: NFL-TD-Model's `market_check.py`, `experiments.md`, `proposals.md` and `model_report.json`; touchdown-odds' `experiments.md`; the head of andrew-eglevsky's `td_vs_market.py`; the first 3,500 characters of Propstein's `td_backtest.py`; and three short files from TransferSportal (`backtest_prior.py` head, `CLV_LOG.md`, `LESSONS.md`). Nothing was run.
- Every performance figure above is a repo author's claim. I did not reproduce NFL-TD-Model's 981-row market check, touchdown-odds' final test, or any README headline.
- I did not read leakage tests or feature builders, so "leakage-aware" labels are the authors' words. Walk-forward status is stated from the README and named evaluation files only.
- Search depth: 14 repo searches and 1 completed code search (the other two never returned from the shared queue); GitHub repo search ANDs terms, and several queries returned nothing. Commercial or closed offerings and anything behind a login or paid API are invisible to this method.  The code-search surface was only lightly swept, so cross-book outlier code vocabulary is unsearched.
- I did not check whether our BestBook tape carries Kalshi anytime-TD quotes (borrow 4), nor re-open our own MOD-45b harness.
- This comb does not touch `beezy-docs/WORKSTREAMS.md`. **The MOD-45b registry note for this comb is owed** (one line: combed 2026-12-27, pass, three process borrows and a robustness idea; see this directory).
