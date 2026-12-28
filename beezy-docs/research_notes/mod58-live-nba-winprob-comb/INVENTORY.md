# Inventory: GitHub comb for MOD-58 live NBA win probability (combed Dec 27, 2026)

Read-only. Search and inspection used the GitHub REST API through the `gh` CLI (repo search, code search, repository metadata, git trees, README and named-file reads). Nothing was cloned, run, starred, forked, or posted; no repo owner was contacted. Every repo seen is listed, rejects included, so a later sweep can tell what was already seen.

## Query record

- Repo search: 72 cross-product queries (9 domain phrases x 8 metric terms) plus 5 plain domain sweeps = 77 queries, 47 unique repos returned.
- Domain phrases: nba win probability; nba live win probability; in-game win probability basketball; basketball win probability model; nba play-by-play win probability; nba monte carlo simulation; basketball possession simulation; nba live betting model; nba in-play model.
- Metric terms: brier; log loss; logloss; calibration; ECE; walk-forward; CLV; reliability diagram.
- Plain sweeps: nba live win probability model; basketball in-game win probability gam; nba win probability play-by-play logistic regression; nba game simulator possession monte carlo; nba live prediction model github.
- Code search: 10 queries (win probability crossed with brier, log_loss, walk forward, calibration, GAM, ECE, play-by-play Monte Carlo, possession simulation, margin and time remaining, reliability diagram), 185 unique repos returned. Most are token noise (word lists and vocabularies matched short metric terms such as ECE). 76 had a basketball or prediction-market name or path; they are listed by name at the end, not inspected.
- Limits: search used one GitHub account's rate limits and the repo search's AND behavior, so long phrases returned few results. A second pass with shorter phrases would surface more. Inspection was README and named-file level plus file trees; no feature-construction code was read, so no contamination check beyond what each README states.

## Inspected in depth (24): README and evaluation sections read

| Repo | Stars | License | Last push | Verdict | Why |
|---|---:|---|---|---|---|
| sportsdataverse/sportsdataverse-py | 141 | MIT | 2026-12-28 | BASELINE CANDIDATE + reporting practice | MIT, 141 stars, pushed 2026-12-28. Doc scores a held-out season with paired 95% ranges (men's and women's college) and reports calibration slope by quarter and overtime (slope 0.70 in NBA overtime on 3,846 plays). NBA pregame input is the betting line (market input: usable only as an external benchmark, never inside our model). Code not read. |
| dakshtiwari-max/nba-win-probability | 0 | none found (default copyright) | 2026-12-20 | BORROW IDEA (features) | Trained 2020-21 to 2022-23, tested 2023-24 and 2024-25 (2,632 games, 1.23M plays). Brier 0.1633 score-only, 0.1501 with possession and Elo, 0.1440 with the Vegas spread. Features: possession / sqrt(time left + 1); Elo log-odds and Elo log-odds x fraction of game left. All-play averages, no intervals, no stratum for unresolved states. No license; created and pushed Dec 20, 2026. |
| tirthsuba15/nba-winprob | 0 | MIT | 2026-07-25 | PASS (pattern only) | MIT. XGBoost with isotonic wrapper fit on training data only; train 2020-21 to 2023-24, test 2024-25 (645,723 moments): log loss 0.4649, Brier 0.1561 vs logistic 0.4944 / 0.1677. One test season, no intervals, all-play aggregate. Claims leakage-free features; not verified. |
| bmart231/ECE473-Project | 0 | none found (default copyright) | 2026-12-20 | BORROW IDEA (method) | No license. Stern (1994) random-walk model with one fitted sigma; states the live model is no more accurate than Kalshi's price and the free feed is about 13 s behind the market; held-out test locked by committed parameters plus a SHA-256 fingerprint, run once on 580 games; lead-lag notebook sets the decision delay. Its profit result is a market-making question, not ours. |
| AnthonyDelRosso/nba-live-betting | 1 | none found (default copyright) | 2026-11-16 | PASS (corroboration) | No license. Kalshi in-game system; says when the model disagrees sharply with the market the model is usually wrong (selection bias) and defers to the market. No headline numbers; figures sit in R scripts and .rds files not read. |
| DuyThucCao/nba-win-probability-markets | 0 | MIT | 2026-12-24 | PASS (corroborating null) | MIT. Pregame only. 13,486 out-of-sample games: model Brier 0.2141 vs closing market 0.2055; stacked 0.2056. Closing line sharper in every test season. Honest framing; not live. |
| heredia-stack/alttez-predictive | 0 | MIT | 2026-12-15 | PROCESS (low novelty) | MIT. Walk-forward harness, baselines on identical games including the NBA closing line, paired block bootstrap by date, keeps results that went against its own models. Pregame NBA and football, not live. Same discipline we already apply. |
| ThePhysic/sports-market-forecasting | 0 | none found (default copyright) | 2026-12-24 | PROCESS (corroboration) | No license. Registered one-time confirmation vs the closing market: gain 0.0000383 Brier on 2,337 games, interval [-0.0002129, +0.0003033], below a 0.0005 practical threshold; publishes the null. Pregame. |
| calebhabesh/courtlens | 1 | MIT | 2026-12-27 | PROCESS | MIT, pushed 2026-12-27. Registers what is tested before fitting, freezes versions, and publishes a version that failed its gate. Its v4 win-probability model takes the market line as an input (doctrine conflict as a model). Pregame. |
| jason11santos/nba-edge-lab | 0 | none found (default copyright) | 2026-12-28 | PASS (corroboration) | No license. Walk-forward, Brier, bootstrap, CLV-judged live paper trading; ensemble ties the closing line (Brier 0.2057 each); reports a self-caught data leak that produced a fake +8% return. Pregame. |
| johnson-lee-v0/NBA-Games-Outcome | 0 | MIT | 2026-09-21 | PASS (corroboration) | MIT. Pregame, end-of-Q3 and updating-probability tracks; states more complex models did not consistently improve, AutoML chose logistic regression, a sequence LSTM did not displace the simple live logistic model; data pinned to a commit. Scores kept separate by track. |
| Zerune0/nba-quant | 0 | none found (default copyright) | 2026-12-26 | PASS | No license. Pregame Elo with sigmoid calibration fit on one season and scored on the next, date-cluster bootstrap; labels its own split exploratory and not an untouched blind test. Docs in Chinese. Also has a per-possession dynamic win-probability folder; not read. |
| iggym21/NBAWinProb | 0 | MIT | 2026-08-07 | PASS | MIT. LSTM over play-by-play; its own evaluation report scores 20 test games: LSTM Brier 0.2177 vs logistic baseline 0.1594. |
| VedulaAbhishek10/nba-live-win-probability | 0 | none found (default copyright) | 2026-06-28 | PASS (unverified) | No license. MLP plus isotonic claims to beat logistic regression and an LSTM on calibrated log loss; mentions a group-aware split. No numbers captured. |
| benwu408/nba_prob_engine | 1 | none found (default copyright) | 2026-02-20 | PASS | No license. Logistic regression on state plus per-season Elo; README-level only. |
| ColinDonahoe119/Basketball-in-game-win-prob | 1 | none found (default copyright) | 2026-08-24 | SEEN, THIN | No license. NCAA possession-based nonlinear parametric model; README states no metric. Ranked first by query count (7) but has no reported evaluation. |
| JacksonDejong111/live-win-probability | 1 | none found (default copyright) | 2026-12-02 | SEEN, THIN | No license. MLB and NBA live win probability for pricing positions; evaluate.py exists; not read. |
| adavjr/BasketballWinProbability | 0 | none found (default copyright) | 2026-09-24 | SEEN, THIN | No license. Elo plus gradient boosting and logistic regression, calibration plot, benchmark vs an independently built model (NBA and NCAA women's). |
| lucasbhatia/SlipEdge | 0 | none found (default copyright) | 2026-06-01 | REJECT | No license. Commercial betting platform repo; walk_forward.py exists but the repo is a product, not a model study. |
| silvermineai/bball | 0 | none found (default copyright) | 2026-12-26 | REJECT | No license. College basketball product; mentions ECE in an evaluation doc; not read. |
| Vc9002/model-prediction | 0 | none found (default copyright) | 2026-12-26 | REJECT | No license. Multi-sport paper/real-money trading engine on a Polymarket integration; not a live win probability study. |
| Risky-Scout/nba-home-win-probability-pricing | 0 | none found (default copyright) | 2026-11-15 | REJECT | No license. Pregame submission to a bookmaker technical task; chronological validation, ensemble; not live. |
| shivaskumar01/live-edge | 0 | none found (default copyright) | 2026-06-17 | REJECT | No license. Multi-sport EV tool; its own README says an edge is only real if calibrated on live games. |
| JoshuaHolmberg/NBA-LiveProbability | 2 | none found (default copyright) | 2026-08-15 | REJECT | No license. Notebooks and a joblib model; no reported evaluation. |

## Seen in repo search, not inspected beyond metadata (31)

| Repo | Stars | License | Last push | Reason not graded |
|---|---:|---|---|---|
| AnzaAbbasi/Sports-Betting-Model | 0 | MIT | 2026-06-29 | pregame betting model, not live |
| Cuisine1234-hash/Kalshi-Trading-bot-code-for-nba | 0 | none found (default copyright) | 2026-07-22 | trading bot, no model evaluation described |
| IvanKolomietz/nba-finals | 0 | none found (default copyright) | 2026-10-21 | championship odds, not game-state live probability |
| JagjotB/nba-finals-predictor-2026 | 0 | MIT | 2026-06-11 | Finals series predictor, pregame |
| JoshuaEbe14/Sports-Predictions | 0 | none found (default copyright) | 2026-10-16 | multi-sport lab, NBA incidental |
| KaranJoshi17/NBALiveWinProbModel | 0 | none found (default copyright) | 2026-12-08 | one-line description, no evaluation visible in metadata |
| Nico1167/NBA-In-Game-Win-Probability-Predictor | 0 | none found (default copyright) | 2026-07-07 | logistic vs random forest, student pipeline |
| Syrreall/nba-model | 0 | none found (default copyright) | 2026-12-10 | pregame/props vs sportsbook lines |
| aarochu/NationalBettingAssociation | 0 | none found (default copyright) | 2026-09-15 | comparison tool, no live model study visible |
| andrewchu1023/nba-win-probability-ml | 0 | MIT | 2026-09-17 | MIT; logistic + LightGBM live model, student scale; not graded |
| berkbhr/NbaFantasy | 0 | none found (default copyright) | 2026-11-02 | fantasy |
| bigboybigbet/Swish | 0 | none found (default copyright) | 2026-11-09 | pregame Kalman-Elo ratings, walk-forward |
| bryanmjang/NBA-Live-Win-Probability-Model | 0 | none found (default copyright) | 2026-07-22 | no description |
| chenalan02/9Cat-Hoops-Analyzer | 0 | MIT | 2026-12-01 | fantasy |
| daniel-louis1/nba-win-probability | 0 | none found (default copyright) | 2026-07-26 | PyTorch dashboard project |
| dannylenney/nba-win-probability | 0 | none found (default copyright) | 2026-07-24 | class project |
| ianalloway/nba-ratings | 0 | MIT | 2026-12-07 | MIT; Elo + Kelly + CLV helper package, pregame |
| iliyanalibhai/live-betting-edge-detector | 0 | none found (default copyright) | 2026-07-20 | agentic news validation, no evaluation visible |
| itamarronel/nba-lottery-fairness-analysis | 0 | none found (default copyright) | 2025-06-22 | draft lottery |
| jobertmallari19-ui/NBA | 0 | none found (default copyright) | 2026-10-26 | HTML page |
| joshisacow/damlWinProb | 0 | none found (default copyright) | 2023-08-25 | 2023, no description beyond title |
| masonv-0/NBA-Win-Probability | 0 | none found (default copyright) | 2026-03-24 | no description beyond title |
| nznofficial/nba-playoff-predictor | 0 | none found (default copyright) | 2026-05-16 | playoff bracket app |
| sahelr/nba-live-win-prob | 0 | MIT | 2026-12-05 | MIT; dashboard, no evaluation visible |
| sanjay-dilip/nba-win-probability-engine | 0 | none found (default copyright) | 2026-08-09 | dashboard project |
| serginhoedouazin13-ui/NBA-Game-Prediction-Model | 0 | MIT | 2026-06-08 | MIT; pregame XGBoost |
| tannermckean23/nba-predictions | 1 | none found (default copyright) | 2017-06-20 | 2017, 4th-quarter-only data |
| tyrimedio/nba-predict-portfolio | 0 | NOASSERTION | 2026-08-16 | NOASSERTION license; pregame walk-forward with SHAP |
| vishalDalavayi/nba-live-win-probability_model | 0 | none found (default copyright) | 2026-05-29 | PyTorch Flask app |
| williamerne/Optimizing-NBA-Parlays-with-Mixed-Integer-Programming. | 0 | none found (default copyright) | 2026-12-15 | parlay optimization |
| williamyanggoat/nba-win-probability | 0 | none found (default copyright) | 2026-05-23 | PyTorch WebSocket dashboard |

## Seen in code search only, basketball or market names, not inspected

Alex-2911/Basketball_prediction, AmeyaMprojects/nba-predictor, Anguijm/brain-garden, Blotny/nba-win-probability-predictor, Bluetwinklez/basketbol-tahmin, Dev26x/sport_prediction_model_starter, DevonErb/nba, EliasMahiou/basketball_ml, GeorgeRPu/above-five-hundred, KammartA1/NBA-PRA-APP, Meitzlah78/universal-dfs-simulator, Mullins-Creative-Co/dirtiq, Polytutor-AI-Labs/polymarket-black-scholes-hft-bot, Puffinnois/metis, Rodantmat/Alphadog, SaturnWave/nba_match_prediction, Shyesilbas/nbaModelApp, WalrusQuant/wnba-props, agent-next/polymarket-paper-trader, ak038819-sudo/College-Football-Coefficient, akseldkw07/NBA-Timeout-Impact, analluri229-cmd/NBA-Metrics-and-Stats-Calc, ang87505-crypto/SportsEdge, anpatton/basic-nba-tutorials, asgoodman224/NFL-NBA-Predictor, atickoo741-art/nba-playin-study, chengfu5/nba_live_game_predictor, chenzino/kalshi, childersjac-max/nba-betting-model, cmunch1/nba-prediction, corykiser/NCAA-Rust2, csmotherman/nba_player_props, danielyang10237/kalshi-trader, danmikel1/nba, dylantirandaz/forecastfm, ej770/nba-game-predictor, elee7587/nba-ai-analysis, fjh42/nba-prediction, goldsr09/NBA-ML-Player-Prediction, isaaczheng2-droid/snap-judgment, ivanxie0615/NBA, jeffunglesbee-create/field-relay-nba, joeA125/knowledge-sports, johnivanov04/NbaPredictionMarket, kevinsigey/NBA_Predictor, kotashida/nba-college-success, madbro206/wnba-analysis, marth00165/KalshiPredictionMarket, mkearney/hoop2vec, nicolasthreatt/nba-clutch-impact-ml, nojanpourjafar/nba-analyzer, pfmonville/whole_history_rating, raymonl13/pp_edge, rczap1/NBA-StatLab, rhkhabure/FIFA-WORLDCUP-PREDICTION, rockycrhodes/nba-playoffs-prediction-engine, saiemgilani/Sports-Research-Papers, seanrmoran/seanrmoran.github.io, sportsdataverse/hoopR, sportsdataverse/wehoop, sqiftree/court-and-pitch, tylerherman19/Sport3, wahidsarkcess-oss/nba-edge-ai, warriorswbb/lecoach, wyatt9000/nbadb.

Of these, the ones worth a second pass if a later sweep is commissioned: sportsdataverse/hoopR (the R companion of the MIT library graded above), chengfu5/nba_live_game_predictor, dylantirandaz/forecastfm, saiemgilani/Sports-Research-Papers (a collection of win-probability papers; useful literature index, not a model), WalrusQuant/wnba-props (same author as the bayesratings comb; not a live-win-probability repo).
Excluded as ours: lmaynor/mlb-betting appeared in code search and is not a candidate.

## License summary

MIT among the inspected set: sportsdataverse-py, tirthsuba15/nba-winprob, DuyThucCao, heredia-stack/alttez-predictive, calebhabesh/courtlens, johnson-lee-v0, iggym21/NBAWinProb. Every other inspected repo showed no license through the API, which means default copyright: ideas may be reimplemented from our own data, code is never copied. No borrow in the report needs an owner's permission, so no brief was prepared.

