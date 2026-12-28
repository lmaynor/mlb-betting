# Comb report: public live NBA win-probability models, graded for MOD-58

Combed Dec 27, 2026 for MOD-58 nba-live-crn-engine, which owes a GitHub comb and a Neon ruling under the framework gate. This comb is the outside-model pass named in Astra's Dec 20 direction (replace the CRN engine with a market-free penalized logistic GAM around executable value). It does not discharge the Neon ruling.
Method: beezy-docs/skills/github-model-comb/SKILL.md. Read-only public inspection through the GitHub API (`gh`); no clone, nothing run, nothing starred or forked, and no repo owner was contacted. The full list of what was seen, rejects included, is in `INVENTORY.md` beside this report.

## Headline verdict

**Nothing public beats or matches what MOD-58 is held to, and nothing public speaks to the defect that sank it. Borrow five small ideas. Adopt nothing.** The public field for live NBA win probability is large (77 queries returned 47 repos; code search returned 185, mostly noise) and thin: almost all of it is student or hobby work with zero or a handful of stars. The one established project (sportsdataverse-py, 141 stars, MIT) publishes honest held-out grades. The models in the field are overwhelmingly the class Astra already ruled for: logistic regression or gradient-boosted trees on score margin, time left and possession, plus a pregame prior (Elo or a betting line). None reports calibration on the unresolved-state stratum, which is where MOD-58 failed. And the two repos that test live probabilities against a real market (bmart231's ECE473 project and the Kalshi in-game system) both conclude the market is at least as good as their model.

## 1. What MOD-58 is held to (from the registry row, read Dec 27)

- The v1 CRN engine failed its sealed holdout (68 games, 819 sampled states, 381 in the 15 to 85 band): band Brier 0.2583 against a bar of 0.145, decile ECE 0.1107 against 0.015, calibration slope 0.363 against [0.80, 1.20]. Its all-states Brier (0.1427) was respectable; the band was the defect (probabilities badly overconfident in unresolved states).
- Astra, Dec 20 (ultra consult): REPLACE as development and serving base with a market-free penalized logistic GAM fitted to eventual home win (causal team-only priors; margin, time, possession, free-throw and bonus state; piecewise-linear time knots at 0, 120, 360, 720, 1440, 2880 s; monotone margin terms; chronological nested fitting; training-only sigmoid calibration), a separate live-market decision layer, a fixed model-independent event-manifest probability test, and a same-universe trading test against consensus-only, blend, anchored-delta and no-trade controls.
- The frozen v4abl 70-game evaluation continues unchanged and stays the comparator.

## 2. How the field was graded

Rubric, per the skill:

| Dimension | What was checked |
|---|---|
| Evaluation discipline | Chronological or random split; what it grades against; metrics reported; intervals; whether the unresolved band is reported |
| Doctrine | Does the model take market prices as an input (incompatible as a model under our doctrine; fine as a benchmark or process borrow) |
| Contamination | Only what each README states; **no feature-construction code was read**, so a claim of "leakage-free" is recorded as a claim |
| Activity | Last push |
| License | From the API field; no license means default copyright |

Deep inspection covered 24 repos (README and evaluation sections, file trees); 31 more were triaged from search metadata only. Verdict per repo is in `INVENTORY.md`.

## 3. Findings

### 3.1 Evaluation discipline: honest splits, but all-play averages and no band

| Repo | Split | Result | What is missing |
|---|---|---|---|
| dakshtiwari-max/nba-win-probability | Train 2020-21 to 2022-23, test 2023-24 and 2024-25 (2,632 games, 1.23M plays) | Brier 0.1633 score-only, 0.1501 with possession and Elo, 0.1440 with the Vegas spread | No intervals; all plays pooled; no unresolved-state stratum |
| tirthsuba15/nba-winprob | Train 2020-21 to 2023-24, test 2024-25 (645,723 moments) | XGBoost isotonic: log loss 0.4649, Brier 0.1561 vs logistic 0.4944 / 0.1677 | One test season; no intervals; all plays pooled |
| sportsdataverse-py | Held-out season, paired 95% ranges model-minus-formula (college); NBA only older point scores | Calibration slope by quarter; NBA overtime slope 0.70 (3,846 plays), overconfident | NBA has no saved paired interval; NBA pregame input is the betting line |
| iggym21/NBAWinProb | 20 test games | LSTM Brier 0.2177 vs logistic 0.1594 | Test set too small to mean much; points the same direction as the rest |

**Why this matters for MOD-58.** Averaging over every play is dominated by late, resolved states where any model scores well. MOD-58's own all-states Brier (0.1427) sits in the same neighborhood as the public 0.150 to 0.156, and its band Brier was 0.2583. So the public numbers cannot be compared with MOD-58's failure and say nothing about whether a simple model survives the unresolved band. I did not compute anything; the comparison is an inference from reported figures on different populations. The honest reading: public repos do not test the thing we need tested.

### 3.2 Baselines and the market

- Two repos test against a real price. bmart231/ECE473-Project states its live model is no more accurate than Kalshi's price and that the free NBA feed runs about 13 seconds behind the market, so it quotes around the market. AnthonyDelRosso/nba-live-betting says that where the model disagrees sharply with the market the model is usually wrong, and defers to the market. Both match our own finding that the large-disagreement slice is a winner's-curse slice (LAD-04 and LAD-05).
- Pregame repos reach the same conclusion on the closing line: DuyThucCao (13,486 games, model Brier 0.2141 vs close 0.2055; stacking adds nothing), jason11santos (ensemble ties the close, 0.2057 each), ThePhysic (gain 0.0000383 Brier, interval spans zero, below a 0.0005 practical threshold).
- The strongest public result on strength is not the model: dakshtiwari finds swapping Elo for the Vegas spread improves Brier from 0.1501 to 0.1440, and sportsdataverse says its pregame number is "worth more than the model". Under our doctrine the market is witness and benchmark, never a model input, which is the reason Astra put it in a separate decision layer.

### 3.3 Model class

The public field converges on the class Astra specified. johnson-lee-v0 reports AutoML chose logistic regression, and a sequence LSTM did not displace the simple live logistic model; iggym21's LSTM loses to its logistic baseline on 20 games; tirthsuba15's boosted trees beat logistic by 0.0116 Brier on one season. There is no public evidence that a more elaborate structure beats the GAM-class model on calibrated log loss, and no public Monte Carlo possession simulator with graded live calibration turned up. That is mild corroboration of Astra's replace ruling and of the round-2 conclusion that serial-correlation and minutes mechanisms added no detectable proper-score benefit.

### 3.4 Doctrine flags

Models that take the market as an input (dakshtiwari's spread variant; courtlens v4; sportsdataverse's NBA pregame line) are incompatible as models under our doctrine. They are usable as external benchmarks or process examples, and the report says which.

### 3.5 Activity and license

All 24 inspected repos were pushed in 2026 (dates in the inventory). Seven inspected repos are MIT: sportsdataverse-py, tirthsuba15, DuyThucCao, heredia-stack/alttez-predictive, calebhabesh/courtlens, johnson-lee-v0, iggym21. The rest showed no license through the API: default copyright, ideas only.

## 4. Borrow list (each a reimplementation from our own data unless noted)

| # | Borrow | Source | Serves | Settling test on our banks |
|---|---|---|---|---|
| 1 | Pregame strength times time-remaining: include logit(pregame prior) and logit(prior) x fraction of game left, so team strength matters early and fades | dakshtiwari-max (no license, idea only) | MOD-58 replacement GAM | Ablation on the preregistered common-event probability test: paired log loss with the interaction versus without, in the 15 to 85 band, game-clustered interval. Kill if the interval includes zero. |
| 2 | Possession scaled by 1 over sqrt(time left + 1) as a compact possession term | dakshtiwari-max (idea only) | MOD-58 replacement GAM | Same ablation against the piecewise-linear possession-by-time terms Astra specified; keep the form with the better paired band log loss. |
| 3 | Classical Stern random-walk model (one fitted sigma, a margin-over-remaining-time normal) as a named parameter-light baseline | bmart231/ECE473-Project; Stern (1994) in the literature | MOD-58 baselines | Add as a named baseline arm in the event-manifest test. The GAM must beat it on band log loss and band slope or the replacement has not earned its complexity. |
| 4 | Lead-lag measurement: does the market move before or after the feed's play timestamp, to set the decision delay | bmart231/ECE473-Project (method only) | MOD-58 decision-time ledger and the Fox/CBS/ESPN reconciliation question | Estimate the lag distribution of our banked BestBook tape against banked ESPN play-by-play for the same plays. Settles whether Astra's +15s/+20s targets are even testable. |
| 5 | An external benchmark: the MIT sportsdataverse live NBA win-probability model scored on our frozen event manifest | sportsdataverse-py (MIT; code adaptation would be allowed, but it needs the betting line as its NBA pregame input, so it is a benchmark only) | MOD-58 baselines | Score it on the manifest with the pregame line supplied from our own banked close. The GAM must beat it in the band. It is a benchmark, never a component. I did not read its code or confirm it runs on our bank. |

Process confirmations (no borrow, we already do these): paired intervals by date block and baselines on identical games (heredia-stack/alttez); register before fitting, publish failures, freeze versions (courtlens); one-time locked confirmation with a practical threshold and a power-planned sample (ThePhysic, which cites 3,836 games for 80% power on its first comparison); committed parameters with a SHA-256 fingerprint and a run-once guard (bmart231). The Astra Dec 18 and Dec 20 protocols already go further than all of these.

Not borrowed: LSTM and MLP architectures (no evidence they beat the GAM class; iggym21 shows the opposite on a tiny test), market-input models, and any code from an unlicensed repo.

## 5. The honest verdict on the rest

The field has no live-NBA win-probability model with a graded unresolved-state calibration and no model that beats a timestamp-matched market. What is public is a dozen competent small projects reproducing the textbook state model, plus a few disciplined pregame studies that reach the same null we do. Nothing here changes the Astra Dec 20 direction. The value is the five small items above and one useful corroboration: the independent teams that tested a live model against Kalshi also concluded the market price is the better center and the model at most a nudge.

## 6. Briefs for owner contact

None. No borrow requires an owner's permission: ideas 1 to 4 are reimplementations from methods, and idea 5 uses an MIT-licensed library as a benchmark. No repo owner was contacted.

## 7. What I did not check

- No source code was read in any repo. Leakage, feature construction and the quality of any README claim are unverified.
- Nothing was run, installed or reproduced. No public number was recomputed.
- Search depth: 77 repo queries and 10 code queries on one account. Long phrases return few results under the API's AND matching; a second sweep with shorter terms would likely add repos. 31 repo-search hits and 76 code-search hits were not inspected (listed in the inventory).
- The MOD-58 registry row was read in full for this report. I did not edit it; the comb inventory and the owed Neon ruling should be noted there by whoever updates the registry (item 14's branch does not touch row text).
- The all-states versus band comparison in section 3.1 is an inference from reported figures on different populations.
