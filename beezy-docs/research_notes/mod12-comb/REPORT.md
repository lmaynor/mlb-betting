# Comb report: MOD-12 (mod-nhl-gl-v1, NHL game lines), public NHL game-line models

Combed 2026-12-27 by a Sonnet comb worker (wave 2, one row, one branch). Read-only public inspection through the shared throttled GitHub helper: no clone, no code executed, no owner contacted. The full query record and every repo seen are in `INVENTORY.md` beside this report. The row's registry note is owed (this branch does not edit `beezy-docs/WORKSTREAMS.md`).

## Contradictions with the row text

None. Three things the row says are independently corroborated by what the public field reports (details in section 3): goalie and special-teams features add nothing measurable to game-level win probability, a regulation-time fit with a tie adjustment is how a working public hockey Dixon-Coles is built, and a market-free hockey model does not beat the closing moneyline. One thing the field says that the row does not yet cover: a public author found about one in six odds rows in a common NHL dataset was captured after puck drop (section 4, borrow 1), which is a check our closing bank should pass explicitly.

## Headline verdict

**Pass on adoption. Three small borrows (one data audit, one calibration test, one OT/SO comparator). Nothing found beats what we run.**

What the row is: NHL game lines (moneyline, totals) from the Dixon-Coles full spec, killed Dec 2, 2026 (ML log loss 0.6972 vs market 0.6808, ECE 0.075, calibration slope 0.424, no blend uplift), with the goals-engine rates baseline as the surviving asset (ties the closing market on ML and totals, paired -0.0004 and -0.0035, intervals spanning zero), NHL game lines killed for Month 1 per the row's own ruling note. Any future work starts from engine rates.

What the public field looks like: NHL game-level win-probability repos are overwhelmingly student, hobby, or portfolio projects. The ones that grade against a real de-vigged closing line say the market wins. The ones that claim to beat the market either blend the market in as an input (doctrine-incompatible), sit on a tiny selected subset, rest on synthetic data, or have not been tested against a price at all. The best-built repos (Open Net, xline8/nhlprediction, nhl-forecast) are honest about walk-forward discipline and, where they compare to the market, report a gap against themselves of roughly 0.003 to 0.005 log loss per game. That is the same place our engine rates baseline already sits (a tie within interval), reached by us with a larger bank and a stricter bar.

## 1. What was combed

13 repo searches, and 4 code searches of which only 1 returned results (the other 3 were refused by GitHub with HTTP 429, a shared account limit; recorded in the inventory), crossing the market vocabulary (nhl, hockey, moneyline, win probability, totals, puck line, Poisson, Dixon-Coles, Elo) with the strength vocabulary (brier, log loss, calibration, walk-forward, CLV). Ten repos were inspected in depth in the sense of README, file tree, and named evaluation files for the first five (HockeyModel, Open Net, nhl-forecast, nhlpred/eschmidt05, nhl-fair-odds-backtest), and README plus tree for the next five (xline8/nhlprediction, nhl-bet-engine, nhl-betting-model, NHL-Scoring-Model, nhl-totals-model). Seven more were skimmed at README level only and are not graded (see the inventory). Everything below is a claim from README text or a short named file unless it says otherwise.

## 2. Per-repo grades (inspected in depth)

Grading key: walk-forward vs in-sample, baselines (and whether the de-vigged market is one), honest metrics vs flattering, doctrine, contamination visible from the README or tree, activity, license.

### 2.1 pbulsink/HockeyModel (R package, GPL-3.0, 7 stars, pushed 2026-12-28, created 2018)

- What it is: a Dixon-Coles hockey model. A weighted Poisson GLM (attack, defence, home) with logistic time decay, fit on **regulation scores only** (the code comment says the DC low-score correction is only estimable when tied games exist, and final OT/SO scores have none), a rho estimated by maximum likelihood (the docs say observed rho around -0.17 to -0.28 for hockey), a **Weibull tie adjustment** (the README to-do list records the tie-rate under-prediction and a "tie boost, diagonal enhanced, like the DC 0/1 goal enhancement" as DONE), and a separate OT/SO split that was rebalanced on user feedback. It simulates season points and playoff odds and posts predictions daily.
- Corroboration of our own work: the two features that M4 (regulation discipline) and the Weibull tie-boost in our killed spec reproduced are the same two features a long-lived public package settled on. Our finding that the tie-boost earns +0.0013 over the constant mapping is consistent with it being a real but small piece.
- Evaluation discipline: the package has log loss, accuracy, AUC, RMSE helpers and a tuning file that names "benchmark Weibull tie adjustment vs standard DC" and "compare exponential vs logistic time decay" as validation issues. I did not read the outputs of those, so I cannot say whether any held-out walk-forward numbers exist, and the README shows no market comparison at all. Not graded against a price.
- Doctrine: market-free as far as the README and file list show (scores only; the README says it does not use MoneyPuck xG and moved to its own xG package). It uses the `naturalstattrick` package as a dependency (Natural Stat Trick is on our ruled-out list for commercial-use terms; irrelevant to a reimplementation from our own bank, but noted).
- License GPL-3.0: ideas only; no code adapted.
- Grade: the most relevant public construction, evaluated only against itself. Corroborates, adds nothing we lack.

### 2.2 seacoastcreates/nhl-predictor ("Open Net"; no license, 0 stars, pushed 2026-12-22, created 2026-11-25)

- What it is: a daily-retrained logistic regression and Elo on features (margin-adjusted Elo, rolling form, expected-goal share, rest, a lineup-strength sum), published live and graded.
- Evaluation: walk-forward by season from 2017-18 (about 12,200 games), reports log loss and accuracy, and **grades against the moneyline on the roughly 2,700 games that have one: market 0.6687, model 0.6722** (a 0.0035 gap against the model), and a blend that, when the data chooses weights, gives the market 0.89. It states the sample size needed for the live record to say anything (about 2,600 priced games at that gap).
- Strong points a hostile reader would respect: a published null table, each idea added to the base model and scored by the same walk-forward with a noise floor stated (about 0.0005): known starting goalie -0.0005, guessed starter +0.0002, special teams -0.0002, shot share 0.0000, travel and time zones +0.0001, 60 tuned Elo combinations -0.0001 (best settings differed early vs late). A leak test (`test_no_leakage.py`) that checks a game's features do not move when its own result is changed. Backtest rows are labelled and never count toward the live record.
- Concerns: the 2,700 priced games are a small slice of the 12,200 and the README does not say how they were chosen; the model and market scores are on different games than the headline 0.6644; no confidence interval shown. The v1 to v2 improvement (0.6658 to 0.6644) is inside what the author's own noise floor says is meaningful only if above 0.0005, and is only barely so.
- Doctrine: it blends with the market to measure the market's information content, and shows a Kalshi price on the slate stored apart. As a model for us, the blend is incompatible; as a harness it is a fine pattern (see borrow 1).
- The notable find: "about one in six odds rows in the dataset was captured after puck drop; those in-game lines 'predict' at 79% accuracy, so they are filtered out." A claim, not verified by me, but it is the exact contamination a closing-line bank is exposed to.
- Grade: honest, small-sample, market comparison present and unflattering to the model. Best process borrow in the set.

### 2.3 xline8/nhlprediction ("v4"; MIT, 0 stars, pushed and created 2026-12-19)

- What it is: Poisson attack/defence ratings fitted per game date with half-life 56 days and ridge shrinkage, rest covariates (own back-to-back, opponent back-to-back, rest difference capped at 3 days) inside the rating fit, a Dixon-Coles correction with rho frozen at -0.15, an empirical OT/SO layer (shootout home-win rate shrunk toward 50% with a Beta prior worth 200 games), a log-space Elo blend (weight 0.55 on the model), a trailing shots-on-goal layer, and **rolling temperature scaling (moneyline) and Platt scaling (regulation) fitted only on past predictions of the same stream**, plus a goalie adjustment capped at plus or minus 4 points of win probability.
- Evaluation: constants chosen on development seasons (2023-24, 2024-25), 2025-26 and part of 2026-27 kept sealed until an adoption verdict, moneyline log loss 0.6784 combined test and 0.6846 on the sealed 2025-26 season. It states plainly that live results ran about 1.6 points overconfident (140 of 207 team-total picks hit, 67.6% vs about 69.2% promised, through 2026-12-18) and that picks at 70%+ confidence are worse than under v3.1: a known defect, monitored, not patched with a factor fitted to the live sample. A refactor proof by golden-output comparison. A separate market-test document grades shots-on-goal and first-period goals markets (shots markets "fit to publish", period-1 goals "not fit as a pick" because the error score is practically the league-average guess).
- Concerns: the README's moneyline log loss is not compared with a de-vigged closing line in what I read (the market-test doc covers other markets), so there is no price benchmark for the headline. The author reports many layers; the README does not give a paired interval for each layer's contribution. Repo is one week old.
- Doctrine: market-free in the README. License MIT, so adaptation is legally possible; I still specify reimplementation.
- Grade: well built and honest about its defects, but the weakest on the one comparison we need.

### 2.4 shaynelachapelle/nhl-forecast (no license, 0 stars, pushed 2026-12-22, created 2026-10-25)

- Elo (K 9.5, home advantage 30, regress 1/3 between seasons), frozen as `elo-v1` before the test season, with a results log. A margin variant and several others were tested on a training window then a validation season with paired log-loss differences and 95% intervals (margin vs plain: -0.0018 [-0.0025, -0.0010] on training seasons but only -0.0002 [-0.0023, +0.0018] on the validation season; none adopted because no validation interval cleared zero). **Test season 2025-26 run once: 0.6901 log loss vs 0.6929 for a constant home-win rate (difference -0.0028, 95% interval -0.0113 to +0.0055): Elo did not clearly beat the baseline.** The author's own data check found no error and called it the worst season scored.
- It is the clearest public example of dev-split selection, one-shot test, and a published null. It has a market module in the file tree (`eval/market.py`, `ingest/odds.py`) but its results file as I read it carries no market table.
- Relevance: hockey outcome signal is very small and varies by season. 2025-26 was a near-coin-flip season for a plain Elo. That is consistent with our own conclusion that the ceiling is the market and that small edges do not survive.
- Grade: model weak by design; process excellent; no price comparison seen.

### 2.5 eschmidt05/nhl-predictor (no license, 0 stars, pushed 2026-12-28, created 2026-11-13)

- Elo with settings chosen on validation seasons and scored once on 2023-24 to 2025-26 (3,918 games): log loss 0.6750, Brier 0.2411, vs 0.6897 always-home. Live predictions committed to the repo before puck drop, append-only; 54 live games graded (log loss 0.7026, worse than the always-home 0.6964), correctly labelled as far too few to judge. No market comparison. Grade: honest, small, no price.

### 2.6 minckr/nhl-fair-odds-backtest (no license, 0 stars, pushed 2026-07-27)

- A logistic regression on rolling form and rest, reporting "out-of-sample, 983 games, 2023-12-01 through 2024-04-17": log loss 0.6727 vs a market-favorite baseline from de-vigged closing moneylines at 0.6481, and a value-bet backtest of -3.9% ROI over 814 bets. The README's headline ("the market beats the model") is the honest conclusion.
- **Contamination of a different kind: the numbers come from synthetic data.** `scripts/generate_sample_data.py` states in its header that it builds an offline "calibrated synthetic league" with latent team strengths and a bookmaker line built from the true probability plus noise, because the author's sandbox had no internet. So the README's market log loss 0.6481 is not a real closing-line score and must not be compared with ours or with Open Net's 0.6687. Reject as evidence; the repo is a clean harness shape only.

### 2.7 chrismcguirk07/nhl-betting-model (no license, 0 stars, pushed 2026-12-24, created 2026-12-17)

- Puck line and totals, "strictly walk-forward" 2021 to 2027. Claims: puck-line Brier 0.22839 vs closing 0.22851 and log loss 0.64896 vs 0.64924 (n = 4,579), and positive ROI on subsets filtered by an EV threshold (n = 106 and n = 178; +4.6% and +7.4% book ROI, claims).
- Doctrine: **incompatible.** Stage 2 anchors on power-devigged sportsbook odds as the initial score (`init_score = logit(p_mkt)`) with residual models on top, i.e. the market is a model input. Inputs also include MoneyPuck expected goals, which is on our ruled-out list. The headline gap to the market (0.0003 log loss) is tiny; the ROI figures are small selected subsets chosen by a threshold on the same data. No license. Reject as a model; a note for the puck-line family only if one is ever opened.

### 2.8 ShamgarBN/nhl-bet-engine (MIT, 0 stars, pushed and created 2026-05-22)

- Two-stage LightGBM plus Monte Carlo with explicit OT/SO branches and isotonic calibration, walk-forward 2014-15 to 2024-25. The README leads with target tables (hit rates by conviction tier, Brier below 0.245) and conviction-tier filtering as "the legitimate path to elite hit rates"; I saw no measured result and no market comparison in what I read. Hit rate by selected tier is a flattering metric. Not graded further; one-day-old repo.

### 2.9 eookodik/NHL-Scoring-Model (no license, 0 stars, pushed 2026-12-28)

- Totals projection from a blend (50% smoothed score baseline, 30% recency-weighted xGF, 10% high-danger, 10% PP/PK), and its own README labels the blend "initial, **unvalidated**" and tracks the live ledger with a settled log. Uses MoneyPuck 5on5 rows (ruled out for us). A useful example of labelling UNVALIDATED, no strength evidence.

### 2.10 Mlnys/nhl-totals-model (no license, 0 stars, pushed 2026-12-19)

- A Poisson GLM totals pipeline with a Postgres warehouse; the README says the selection rule, trained model, and research are deliberately withheld, and that it "is not a proven money-maker." Interesting only for its note that odds rows are stored append-only because they can never be fetched later (we already do this). Nothing gradeable.

## 3. Corroboration of our own findings from the field

- **Goalie information:** Open Net found known starters -0.0005 and guessed starters +0.0002 log loss (inside noise); xline8 lists "starter-versus-backup identity" and "goalie hot-hand features" among ideas that failed their tests and caps the goalie adjustment at 4 points. Our row's finding that goalie heterogeneity is real but the engine LOSES when both primaries start is the same shape: the signal exists, the market already holds it.
- **Special teams, shot share, travel:** null in Open Net's table. Our M10 xG form features reversing out of window fits the same pattern (xline8 also reports an xG model built from 240,685 shots that improved shot valuation but not game prediction).
- **A market-free model sits behind the closing line:** Open Net 0.6722 vs 0.6687, our DC full spec 0.6972 vs 0.6808, the (synthetic) minckr result. Our engine rates baseline is the only construction I saw that claims a tie, and our bank is larger and graded with paired intervals.
- **Seasonality of hockey signal:** nhl-forecast's plain Elo scored about a coin flip in 2025-26. Hockey game-level outcome signal is thin; a surviving asset that ties the close is already near the ceiling.

## 4. Borrow list

All specified as reimplementations from our own banks. No repo here is licensed in a way that lets us adapt code except xline8 (MIT) and nhl-bet-engine (MIT), and neither is worth adapting.

1. **Post-puck-drop line audit on the closing bank (from Open Net's data note).** Serves: the HF closing file behind the row's market log loss 0.6808 and every NHL game-line grade that uses it. Reimplement: for every row, compare line capture time to scheduled start; count rows captured at or after start; re-score the market log loss and the engine-vs-market paired differences excluding them. Settling test: the count and the re-scored market log loss. If the share is near zero we have a documented clean bank. If it is material, the market baseline in the row was too sharp in-game and the engine's tie against it needs re-reading. Cheapest, most valuable item here.
2. **Rolling same-stream calibration on engine rates (xline8's temperature scaling for moneyline).** Serves: the surviving engine rates baseline for any future NHL game-line work. The killed DC spec failed on calibration (ECE 0.075, slope 0.424); a post-hoc temperature scale fitted on past predictions only might close the slope part without touching the information content. Reimplement: expanding-window temperature on engine ML probabilities; fit the single temperature on a dev split, score a held-out period once. Settling test: paired log-loss difference vs the uncalibrated engine and vs the closing market, with the day-clustered bootstrap, and a multiple-testing penalty for the variants tried (state how many). Expectation: calibration alone will not beat a market that the engine already ties; this tests whether anything is left on the table.
3. **Shrunk empirical OT/SO split as a comparator to our Weibull tie-boost (xline8, HockeyModel).** Serves: the tie handling that our row says works (+0.0013 over the constant mapping). Reimplement: shootout home-win rate shrunk toward 50% with a prior worth about 200 games, and an empirical OT probability fitted expanding from past tied games. Settling test: paired ML log-loss difference of this mapping vs the Weibull mapping on the same regulation probabilities, interval must exclude zero to swap.

Smaller items noted but not worth a test: a rest covariate set (own back-to-back, opponent back-to-back, rest difference capped at 3 days) inside the rating fit (xline8 reports it; Open Net's travel and rest results are null, so low priority); a leakage unit test that perturbs a game's own result and checks its features do not move (Open Net `test_no_leakage.py`; we have leakage discipline already, so only add it if absent from the engine tests); a live promised-vs-actual table by confidence band (xline8) as a standing report once any NHL line is served again.

## 5. Verdict on the rest

Nothing public beats what we run, and nothing public claims to beat a real de-vigged close with an evaluation I could accept. Rejected for the reasons above: chrismcguirk07 (market as an input, MoneyPuck, small selected subsets), minckr (synthetic data), nhl-bet-engine (hit-rate targets, no measured results), DenisLazuk (accuracy only, MoneyPuck, no license), PucksAndPugs (demo, no evaluation), gschwaeb (Natural Stat Trick data, 2021, notebooks), guidopetri (tiny GAA convolution), the rest of the search results (student and hobby repos, in-game win probability, dashboards). For the puck line and totals the field is thinner: three repos claim results (nhl-betting-model, NHL-Scoring-Model, nhl-totals-model) and none is usable under doctrine or evidence. The row's own position (any future work starts from engine rates, nothing served) stands. **Verdict: pass on adoption; three small borrows above; watch pbulsink/HockeyModel and xline8/nhlprediction as the two most developed public constructions.**

## 6. Briefs for owner contact

None. No borrow needs an owner's permission; no code will be copied from any repo.

## 7. What I did not check

- No code was read beyond a few short named files (HockeyModel `R/nhl-dixon-coles-fit.R`, `R/metrics.R`, `R/optimize-model-parameters.R` headers, `DESCRIPTION`, `NEWS.md`; minckr `scripts/generate_sample_data.py` header and `results/tables/run_summary.csv`; nhl-forecast `reports/results.md`; xline8 `docs/market-tests-2026-12-17.md`). Nothing was run. All numbers above are README or short-file claims by their authors, not reproduced.
- I did not read the outputs of HockeyModel's Weibull-versus-DC benchmark, so I cannot say what it found.
- I did not open Open Net's backtest code, so how the 2,700 priced games were selected, and whether the post-drop filter was applied before the 0.6687 market score, is unchecked.
- Three of four code searches were refused by GitHub (HTTP 429, a shared account limit), so code-level discovery is thinner than the repo-search side. Hockey repos that report strength only in a results file or a notebook and never use the market vocabulary in a README or description could be missed.
- Repo search is capped at 20 results a query; the hobby tail beyond that, and any repo using terms like "hockey" without "nhl", could be missed.
- Seven repos were README-level only (inventory).
- Multi-sport platforms (micahp/legendarypicks, ceesartech/auspex) surfaced through code search; I did not open their NHL research directories.
