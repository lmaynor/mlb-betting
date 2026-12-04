# arXiv NFL Sweep — Coverage, Triage, Verdicts

Date: Nov 11, 2026. Method: arXiv API (`export.arxiv.org`, declared User-Agent `Beezy Research (beezy.fyi; research@beezy.fyi)`), newest-first. Read-only; no authors contacted. Prior arXiv results from this program (Pitcan Serie A, Moshrefi Kalshi parlays 2607.14430, Watts NBA copula 2611.10152, SportsLabs SLR-2026-01) are context, not re-reviewed.

---

## Coverage

| Query family | Raw returns |
|---|---|
| `all:NFL` (100 most recent) | 100 |
| `all:"National Football League"` | 40 |
| `all:"american football"` | 68 |
| NFL + (props / betting / odds / parlay / correlation) | 67 |
| NFL + (win probability / Kalman / totals / prediction) | 55 |
| NFL + (betting / odds / gambling / sportsbook / point spread) | 12 |
| NFL + (player props / totals / parlay / correlation) | 61 |
| "american football" + (win probability / expected points / EPA) | 9 |
| NFL + (play-by-play / play-calling / quarterback) | 15 |
| NFL + (injury / concussion / availability) | 20 |
| NFL + (Kalman / forecasting / state space) | 8 |
| "National Football League" + (market / efficient / prediction) | 17 |

Deduped union: **238 papers**. Sports-relevance filtered: **154**. Last-24-months window (submitted ≥ 2024-11-11): **39 returns, ~29 genuinely about the sport** after removing false positives.

**The acronym tax, stated once because it shapes the whole channel:** on arXiv, "NFL" also means *Non-Fermi Liquid*. A large share of the naive `all:NFL` stream is condensed-matter physics (Kondo models, quantum criticality), plus medical false positives (nerve fiber layer) and papers that use an NFL game as a worked example. Any standing scan must run the filtered query set above, not the raw term. Even filtered, roughly a quarter of the recent window is example-mentions, robotics, or fandom sociology.

**Distribution of the genuine recent work (the honest answer to where academic NFL energy goes):**

| Theme | Share of recent genuine papers | Beezy surface touched |
|---|---|---|
| Tracking data / computer vision / player movement | ~10 of 29 | None directly (no tracking data in our plane) |
| Player evaluation (ratings, causal estimands, WAR-style) | ~6 | Props features, indirectly |
| Team/game modeling (ratings, scoring adjustment, state space) | ~4 | Totals/game model, Kalman rebuild |
| Win probability / calibration methodology | ~3 | Calibration doctrine |
| Decision models (fourth down, draft) | ~3 | None (front-office questions) |
| Fandom / media / sociology | ~3 | None |
| **Betting-market-relative work of any kind** | **~1 (as a reference benchmark, not a target)** | — |
| **Player props modeling** | **0** | — |
| **Period derivatives** | **0** | — |
| **Correlation / SGP / parlays** | **0** | — |

The expectation going in (academia concentrates on win probability, play-calling, personnel) is confirmed and then some: in the last 24 months arXiv's NFL output contains **zero** props papers, **zero** derivatives papers, and **zero** correlation papers. The betting-relevant literature that exists on this channel is old (2012–2019).

---

## Finalists

### 1. Verifiable Rewards for Calibrated Probabilistic Forecasting — Singh, Reddy, Chopra (2026-06-30, 2607.00164) — READ ONLY, with a doctrine filing

NFL in-game win probability as a testbed, the betting market as reference. An RL-trained 7B forecaster: rewarding the realized per-play outcome **decalibrates** (held-out Brier 0.166, calibration error drifting to 0.10); a label-free reward (state-conditioned empirical win rate from past outcomes) reaches **Brier 0.154 / ECE 0.050**, and its tabular teacher scores **0.143 vs the market's 0.136 on held-out 2024 games**, the gap attributed to live in-game information beyond shared inputs. Code and prepared data released.

*Why it matters here:* it is a clean experimental demonstration, against a market reference, of a rule our program already follows from the other direction: **training targets must be rates, not single realized outcomes.** Argon rejected CLV-as-training-target in Pack 4; this paper shows the sibling failure (proper-score RL on realized outcomes corrupts calibration) and the fix (empirical-rate targets). Filed to the calibration / residual-training (Pack 4 D2) design notes as corroboration. No market-beating claim is made or found; the market wins, by 0.007 Brier, on live information. Data: play-by-play, class 1.

### 2. Partially Regularized Ordinal Regression to Adjust Teams' Scoring — Skripnikov & Sivadanam (2025-06-03, 2506.03057) — READ ONLY, closest cousin to the Nov 17 Kalman test

Drive-by-drive scoring modeled with regularized ordinal regression on NFL 2009–2017 (and FBS 2014–2020), with **unpenalized strength-of-schedule adjustment** and, the paper's point, **complementary-unit features**: offense and defense are not independent (turnovers forced create short fields; field position couples the units), and adding complementarity + SOS improves out-of-sample drive-outcome prediction (10-fold CV, multinomial log-likelihood; calibrated across the five scoring categories) versus independent unit evaluation.

*Why it matters here:* our Nov 17 judgment is precisely an Off/Def 2D-split Kalman with pace, tested on held-out totals. This paper is the academic version of the same modeling question, and its answer is that a pure independent Off/Def split leaves measurable signal on the table in the *interaction* terms. Filed as a design note for the Kalman rebuild: if the Nov 17 test fails or passes narrowly, complementary-unit features (turnover/field-position coupling) are the named next term to test, ahead of more state dimensions. No market benchmark; the benchmark is predictive log-likelihood. Data: drive-level play-by-play, class 1.

### 3. Bye-Bye, Bye Advantage — Lopez & Bliss (2024-08-19, 2408.10867) — READ ONLY, a priced-in effect with a date on it

Bayesian state-space models on game outcomes **and betting-market data**: the bye-week rest advantage was **+2.2 points per game before the 2011 CBA** and shows **no significant effect since**; mini-bye advantage likewise null in the current era.

*Why it matters here:* a clean example of an effect the market and the league jointly arbitraged away, with the regime break dated. Any rest-differential feature in a totals or game model must be fit post-2011 only, and expected to be ~0; a model that finds a large rest effect on modern data is finding leakage or era contamination. Filed to the game-model notes. Data: outcomes + market lines, class 1/2.

### 4. The Blown Lead Paradox — Pipping-Gamón & Wyner (2026-01-26, 2601.18774) — READ ONLY

A pathwise calibration benchmark for published win-probability feeds (NFL + NBA, 2018–2024): under ideal sequential calibration, how often should a feed produce extreme losing-team peaks? **NFL feeds: no global departure detected. NBA feeds: systematic excess** (upper-5% tail excess 1.3%, 95% interval 0.4–2.3%). A calibration diagnostic proper scores cannot express. Filed as methodology: if beezy ever publishes or consumes a live WP feed, this is the audit to run on it. No betting claim. Data: public feeds, class 1.

### 5. Competitive Balance Beyond Standings — Hu (2026-11-06, 2611.08856) — SKIP (for beezy's purposes)

Bayesian Bradley-Terry with latent tiers: NFL has two broad tiers, NBA three; similar global structural balance, more posterior uncertainty in the NFL from the sparse schedule. Competent ratings work with no market contact and no totals/props content; the tier structure is a standings-economics result, not a pricing input our Kalman does not already subsume. Noted only because it is the newest NFL submission on the channel.

### 6. Beating the House — Ramesh et al. (2019-10-19, 1910.08858) — SKIP, unverifiable as published

The channel's one outright "inefficiencies exist, we profit" NFL-inclusive claim (NFL/NBA/NCAAF/NCAAB/WNBA). Fatal grading problems by our bar: the strategy's two hyperparameters (epsilon, EV threshold) are chosen by **maximizing total return on the same sample** being reported, and the headline ROI tables exist only as figures ("Place Table 2 Here" survives in the text layer), so no NFL-specific ROI with an n can be extracted or checked. Bootstrap significance is claimed for the tuned configuration, which does not cure tuning-on-the-judged-sample. This is the GitHub-wave pattern (SilverCrocus class) in academic dress: a claim whose own design prevents verification. Nothing importable.

### 7. Exploiting Oddsmaker Bias — Schlicht (2017-10-18, 1710.06551) — SKIP

Thesis-grade work claiming spread-prediction improvement by exploiting oddsmaker biases; no extractable market-relative score with n at our bar in the text, 2017 data, no code located. The *idea* (the line contains the oddsmaker's biases as well as information) is already our doctrine's premise (market as anchor, residual as the trade). Nothing measurable to take.

### 8. The Performance of Betting Lines — Szalkowski & Nelson (2012-11-16, 1211.4000) — READ ONLY, historical

2,560 games, 2002–2011: home underdogs beat the spread 53.5% against the 52.38% break-even. A real number with a real n, from an era before the modern market; the home-underdog effect has been studied to death since and is not a 2026 input. Filed as the channel's baseline artifact: the oldest market-efficiency result in the sweep, and a reminder that published ATS effects from closed eras are history, not screens.

### 9. Expected Points methodology — Brill, Yee, Deshpande & Wyner (2024-09-07, 2409.04889) — READ ONLY

"Moving from Machine Learning to Statistics: the case of Expected Points": catalogs ML expected-points pathologies (selection bias, overfitting artifacts, no uncertainty) and proposes statistically principled EP estimation with a catalytic-prior smoothing method. Relevance is upstream: EP is the substrate of any future NFL in-play or derivative work (and of derivative *fairs* if the period-derivatives thread ever prices them). Method filing only; no market content. (Just outside the 24-month window; included because it anchors the WP/EP cluster the window draws from.)

### Also screened, grouped

- **Tracking/CV cluster (recent, all SKIP for beezy):** pass-blocking assignment probabilities (2609.33664), pass protection/rush opponent adjustment (2604.01491, co-authored by Kenny Watts of the NBA copula paper), defensive coverage transformers (2603.25901), step-and-turn movement generation (2603.17866), defensive scheme prediction (2602.10784), tackle detection ×2, tracking datasets. Real work, wrong data plane: we hold no tracking data and ParlayAPI sells none.
- **Player evaluation cluster (READ ONLY at most):** Counterfactual Combine (2602.23233, causal estimands for kickers — doubly robust/TMLE; elegant, no market), snap-timing multilevel model (2502.16313), QB passing skill inside Bajons & Kook's cross-sport framework (2509.20083 — residualized above-expectation metrics with valid inference; the *residualization* idea rhymes with our residual doctrine but is aimed at player grading, not prices).
- **Decision cluster (SKIP):** fourth-down uncertainty (2311.03490 — "analytics, have some humility": bootstrap shows optimal-decision uncertainty far larger than media presents; a good humility filing, no build), Loser's Curse utility critique (2411.10400, draft trades), NFL Draft loss functionals (2504.07291).
- **Win-probability cluster (older, READ ONLY):** iWinRNFL (1704.00197 — simple logistic WP, 75% accuracy vs 63% pregame baseline, well calibrated; the pre-tracking reference implementation), Going Deep (1906.01760, continuous-time within-play valuation), Footballonomics (1601.04302).
- **Prediction curiosities (SKIP):** Predicting the NFL using Twitter (1310.6998 — tweet features matched game-stat features, 2013), Wages of Wins (1702.05982 — the honest old lesson: accuracy ≠ payout, because of *which* matchups a model gets right; already our doctrine), DFS lineup optimization (2309.15253), fantasy trade optimization (2111.02859).

---

## Channel verdict

**Yield per unit of reading: low for trading, modest for method.** Screening ~154 sports-relevant papers (39 in the recent window) produced **zero STEALs**, four READ ONLY filings with real content (calibration training-target corroboration; complementary-unit features for the Kalman rebuild; the post-2011 rest null; a pathwise WP audit), one historical ATS artifact, and two unverifiable profit claims that fail the bar on their own designs. Against the GitHub waves, which produced one genuine sharp-benchmark beat (NHL SOG) plus a soft layer plus technique steals, arXiv-NFL is a thinner channel for our purposes — not because the work is worse (much of it is better), but because its questions are not ours: it studies the sport, we study its prices, and the overlap set on this channel is nearly empty in the recent window. The two channels also fail differently: GitHub's failure mode is unmeasured claims; arXiv's is measured answers to adjacent questions.

**Standing scan: yes, but cheap and quarterly, not standing-weekly.** NFL-relevant arXiv submissions accrue at roughly 15 genuine papers per quarter, of which perhaps one touches a beezy surface. A quarterly pass over the filtered query set (never the raw term — the Non-Fermi Liquid tax), screened at abstract level with full-text only for finalists, costs under an hour and is the right cadence to catch the occasional 2607.00164-class methodology paper. Anything more frequent reads the same abstracts repeatedly. If the NFL derivatives or in-play threads ever become live builds, re-scan then at paper level for the EP/WP cluster specifically; until then, the quarterly abstract sweep is the whole program.

**Bottom line for Luc's question:** yes, worth looking — once, like this, and quarterly thereafter. The look confirms from the academic side what the GitHub sweeps found from the practitioner side: nobody, in either literature, is publishing a standalone model that beats an NFL market, and the current academic frontier for NFL is tracking-data player evaluation, a surface our data plane does not reach.
