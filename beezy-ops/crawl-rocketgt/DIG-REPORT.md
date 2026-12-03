# RES-34: rocketgt-evaluation NHL model dig

Dec 2, 2026. Read-only dig of github.com/divinenoizellc-bit/rocketgt-evaluation (cloned to `crawl-rocketgt/repo/`, code and data read as text only, nothing executed).

## Verdict on the evidence

The "good NHL model" in this repo is not a game-prediction model. It is an **opening-line movement model for NHL full-game totals**: at the opener, it predicts which way the closing total will move, and bets the opener on the predicted side when the predicted move is at least 0.25 goals. On that narrow claim the evidence is genuinely decent: walk-forward by season over 9,132 out-of-sample games (2018 to 2026), the high-conviction picks show mean closing-line value of **+2.96%** (316 picks, day-clustered 95% CI [+2.29%, +3.62%], positive CLV in 7 of 7 seasons) in the author's independent edge hunt, and **+3.87%** (116 picks, CI [+2.61%, +5.05%], 5 of 7 seasons positive) in the unified system run. Random-side and opposite-side placebos on the same games are negative (−1.44% and −5.83%), so the side selection is doing the work.

What the evidence does **not** show is profit. ROI is unproven in both implementations: +5.17% with CI [−4.31%, +15.81%] in the edge hunt, +0.29% with CI [−14.65%, +15.93%] in the unified run. And as an outcome predictor the model **loses to the market**: its over-probability Brier score is 0.24963 against the de-vigged closing book's 0.24909 (Diebold-Mariano t 2.04, p 0.042), and in the audit's corrected skill check on the earlier cohort the gap is wider (Brier delta +0.00337, DM t 5.21). The author says all of this himself, in the repo, repeatedly: "a CLV signal, not a proven money-maker."

Three more caveats before anyone stakes on it:

1. **Post-hoc discovery.** The model was found in an exploratory hunt across 6 sports, several market families, and multiple thresholds; the 0.107-sigma threshold is described in the config as "the validated conviction point" after a sensitivity table was examined. Placebos and all-season consistency reduce the false-positive risk; they do not eliminate it. The author agrees: the only accepted next test is a pre-registered prospective run of 300 picks.
2. **The prices are not the prices he would bet.** All history is BetOnline/Bovada consensus (the repo calls it BMR/BetOnline consensus) opening and closing totals. The intended live book is theScore Bet Arizona, whose openers are unverified; if that book opens at the market number, the gap the model exploits is gone.
3. **An earlier NHL totals model in the same project graded negative.** The audit's corrected re-grading of the author's original spent cohort (1,099 NHL full-game bets selected by an EV gate) shows mean probability CLV of −0.87% with the CI excluding zero on the negative side, and ROI −0.08%. The movement model is a different, later construction, but the repo's own history is a reminder that the first version of "good" here did not survive re-grading.

So: good as a **CLV candidate at the opener**, unproven as a money-maker, and no evidence at all that it predicts games better than the closing price. That is exactly the shape of result our own NHL work keeps producing.

## What this repo is

A portfolio evaluation of the author's "Sports RocketGT" six-sport (NBA, NHL, NFL, CBB, CFB, MLB) **totals** models, built AI-assisted (disclosed in the README) under a pre-registered, CLV-first, walk-forward protocol. It ships the evaluation evidence, not a trading system: the unified pipeline code, per-sport out-of-sample metrics JSONs, a full self-audit (data quality, math, backtests, a corrected analysis that retracts a +6.42% CBB result down to −0.39% after tracing it to 41 impossible first-half lines), and a prospective plan. Excluded from the repo: the raw odds data (a single `all_totals.csv`, described as large and licensed), the databases, model weights beyond the fitted coefficients embedded in the results JSONs, and the live app. Input universe claimed: 709,448 odds rows, 102,347 games, 2018 to 2026.

There is no NHL moneyline, puck-line, or player-prop model anywhere in the repo. NHL appears as full-game totals (primary) and period totals (P1/P2/P3, scanned and found negative). The NHL work is one sport slice of the shared six-sport pipeline, plus one NHL-specific production model file from the edge hunt.

## File map (NHL-relevant)

| File | What it is |
|---|---|
| `system/config.py` | Shared config: feature list, per-sport period sigmas (NHL full game 2.34), thresholds (primary 0.107 sigma = 0.25 goals for NHL), minimum decimal price 1.80, minimum n 100, EWMA carry 0.995 |
| `system/data.py` | Loads `all_totals.csv` (not in repo), applies period-range plausibility gates, deduplicates, builds median consensus open/close lines and prices, computes hold, dispersion, book count, de-vigged close probability. Contains the NHL shootout settlement correction (shootout tally subtracted from full-game actuals) |
| `system/ratings.py` | Causal EWMA team ratings: per-team goals-for and goals-against states updated only after each day's games, so a game sees only prior games. Fair total = (home off + away def + away off + home def) / 2. Also rest days, back-to-back flags, month |
| `system/models.py` | Two models. Movement model: ordinary least squares (numpy lstsq) on standardized features, target = close minus open. Outcome model: normal CDF of (fair − close line) / sigma, then Platt calibration fit on training seasons |
| `system/backtest.py` | Season-by-season walk-forward (first two seasons are training-only), pick evaluation at four thresholds, CLV computed as the de-vigged close probability shifted by the line move, day-clustered bootstrap CIs, Brier and Diebold-Mariano versus the de-vigged close, edge-status rules |
| `system/predict.py`, `system/run.py`, `system/report.py` | Live scoring of a feature CSV against the fitted production model, pipeline entry point, report generation |
| `system/results/NHL_fg.json` | The NHL full-game out-of-sample metrics at all thresholds, calibration bins, and the fitted production coefficients (movement n_train 11,211; outcome sigma 2.328, Platt a 0.272, b 0.017) |
| `audit/EDGE-HUNT.md` | The independent NHL hunt: 316 picks, +2.96% CLV, 7 of 7 seasons, placebos, threshold sensitivity, exploitation instructions, and the caveats |
| `audit/recompute/edge_hunt/nhl_production_model.json` | The edge hunt's fitted NHL movement model (coefficients, means, sds, threshold 0.25, fit on 11,219 games, 2018-01-04 to 2026-06-14) |
| `audit/recompute/corrected/summary.json` | Corrected re-grading of the earlier spent cohorts: NHL EV-gated bets at −0.87% probability CLV; NHL outcome skill worse than the book (Brier delta +0.00337, DM t 5.21); shootout-settlement check (51 affected bets) |
| `audit/PROSPECTIVE-PLAN.md`, `system/CANDIDATES.md`, `system/REPORT.md` | The pre-registered 300-pick prospective test and kill rules; the candidate evidence tables; the six-sport results |
| `tools/clv_ledger.py`, `tools/price_guard.py`, `tools/period_bounds.py` | Operational measurement helpers used by the pipeline |

## What the NHL model consumes and predicts

**Predicts, precisely:**
1. The movement of the NHL full-game total from open to close (a real number, in goals), via OLS. The bet rule: over if predicted move ≥ +0.25, under if ≤ −0.25, at the opening price.
2. An over probability for the closing line, via the normal-CDF outcome model with Platt calibration. This second model is the one that loses to the de-vigged close on Brier.

**Consumes:** one historical odds file with, per book and game: opening and closing totals and over/under prices, final scores, dates, season ids. From that it derives everything: consensus (median) open and close lines, hold, cross-book dispersion, book count, and team scoring ratings from final scores. **No league API, no MoneyPuck, no Natural Stat Trick, no play-by-play, no shot data, no goalie data, no lineups, no injuries.** Nothing in the code references a paid feed; the one external dependency that matters is the odds history itself, which is not in the repo (described by the author as licensed and excluded). Prices are BetOnline/Bovada consensus per the author's own notes.

**Feature list (complete, from `system/config.py`):** `gap` (ratings fair total minus opening line), `open_line`, `rest_h`, `rest_a`, `b2b_h`, `b2b_a`, `month`, `hold`, `disp`, `n_books`. In the fitted edge-hunt model the standardized coefficient on `gap` is +0.127 and everything else is within ±0.011 of zero; the model is, by the author's own description, "almost entirely mean reversion of the opening line toward a causal EWMA team-scoring fair total." The outcome model's movement sign accuracy is 84.9%, but its point prediction of the move is admitted to be worse than predicting no move at all.

**NHL-specific handling worth noting:** shootout goals are stripped from full-game actuals before settlement grading (the audit quantifies the effect: 51 of 1,099 bets in the old cohort were shootout-affected, and grading on regulation-plus-OT instead moves that cohort's ROI from −0.08% to −0.85%); period totals are plausibility-gated (full-game totals must fall in 1.5 to 12.0, which caught data errors in other sports); the NHL total sigma used for CLV probability conversion is a fixed 2.34.

**What it does not have, relative to the things our NHL work found decisive:**
- **Goalies: nothing.** No starting-goalie feature, no goalie quality measure, no confirmation timing. Our shard diagnosis found goalie status is the axis where NHL game-line signal and error concentrate; this model is blind to it. The report's own fine print concedes the point in general form: "no edge" findings "do not mean no possible edge exists in untested markets or with information not in this data (injuries, goalies, weather, lineups)."
- **Shot location and xG: nothing.** Ratings are built from goals only. Our NHL-XG-01 work and RES-31/32 found shot location carries durable signal (close-range attempts predict goals at 0.77 and repeat at 0.91) while raw volume and goalie save percentage do not repeat (save % repeats at 0.07). This model uses none of that; its fair total is a goals-only EWMA.
- **Role and ice time: nothing** (no TOI, no special-teams splits, no line data). Rest and back-to-back flags are the only schedule features, and their fitted coefficients are near zero.

**Calibration handling:** the outcome model Platt-scales its normal-CDF probabilities on training seasons only; the shipped calibration bins on 8,690 out-of-sample games show predicted probabilities compressed into a narrow band (0.49 to 0.54 across deciles), which is honest for totals but also shows how little the outcome model moves off the close. The movement model needs no calibration for its use; CLV is computed from the de-vigged close, not from the model's own probabilities.

## License

There is **no LICENSE file** in the repository (checked the root listing and the full file inventory). Nothing in the README grants reuse rights. Under the standing precedent (RES-29, RES-33), the repo is treated as all rights reserved: concepts and findings can be assessed and cited, code and data are not incorporated. The fitted coefficients published inside `system/results/NHL_fg.json` and `audit/recompute/edge_hunt/nhl_production_model.json` are facts about their model that this report quotes for evaluation; quoting them is not a license to run their model.

## Comparison with our NHL stack

**What this does that ours does not:**
- It aims at the **opener**, not the close. Our NHL goals engine prices goal counts and ties the closing market head-on (paired log loss about −0.0004, inside noise); our game-line stack was killed for Month 1 to 2 precisely because nothing beat the close. This repo's one surviving signal lives in open-to-close movement, the same direction RUL-20261202-G pointed (pre-confirmation morning opens, not closing moneylines) but through a far simpler mechanism: a goals-only EWMA fair total and a gap threshold.
- It has **seven walk-forward seasons of totals movement evidence** (9,132 OOS games) with day-clustered intervals and placebos, on a market (NHL totals at the open) we have never tested in this form. Our NHL totals evidence is thinner and mostly negative at the close.
- Its **self-audit discipline** is unusually complete for a public repo: a retracted false positive with the artifact named, a corrected re-grade of its own earlier negative cohort, and a pre-registered prospective kill rule. That matches our kill-ledger standard more closely than most outside work we have dug.

**What ours does that this does not:**
- **Fundamental inputs.** Our stack models goals from shot-level data (per-shot xG, danger zones, era-split tip-in handling), prices every alt rung from count distributions, and banks MoneyPuck on-ice stats, TOI splits, linemates, and (in progress) shift-chart quality of competition. This repo's entire information set is final scores and book totals.
- **Goalie treatment.** Our work treats confirmed starters as first-class information (the Dec 8 archive diagnostic and the confirmation logger exist because of it). This model has no goalie concept at all, which also means its opener gap cannot distinguish "opener is wrong" from "opener is waiting on a goalie announcement," a distinction our shard read says matters.
- **Executable-price grading.** Our grades run against the prices we can actually take (Kalshi, BestBook tape, closing snapshots). Their history is a consensus of two offshore books, and the author flags that the intended live book's openers are unverified, so even the CLV candidate carries an untested translation step, the same failure mode as our T-BAR concerns.
- **Where the two agree:** nobody in either stack beats the de-vigged closing price with an outcome model. Their outcome model loses to the book on Brier with statistical significance; our NHL game-line models lost to the close on paired log loss. Both stacks' only surviving NHL signal is at or before the open, not at the close.

## Bottom line for the program

Worth knowing, not worth importing. The actionable content is a hypothesis we can test on our own banks for almost nothing: an EWMA goals fair total, a gap-versus-opener rule at about a quarter goal, graded on open-to-close CLV with day-clustered intervals and placebos, on NHL totals. It either replicates on our closing-snapshot and BestBook tapes or it does not, and the test is cheap because the features are trivial. It does not change the NHL-GL closure, it does not supply a goalie or xG input we lack, and its own author rates it a candidate pending a prospective 300-pick run, not an edge.
