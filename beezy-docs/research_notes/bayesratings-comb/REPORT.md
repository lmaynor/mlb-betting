# Comb report — WalrusQuant/bayesratings-models, graded as a borrow candidate

Combed 2026-12-24, after Luc dropped the link with no other instruction. Read-only public inspection through the GitHub connector and raw reads; no clone, nothing run, and the repo owner was not contacted in any way. The full file and method inventory is in `INVENTORY.md` next to this report.

## Headline verdict

**Borrow the idea (four named borrows below). Pass on adoption.** This is the rare public repo whose doctrine matches ours exactly — the market is never a model input, never even stored — and whose change-grading discipline is at or above our standard. What it does not have is any evidence about the market: the author deliberately never grades against odds, so nothing in the repo speaks to whether its probabilities beat a de-vigged market price, which is the only comparison that makes money here. Its value is construction and process for our game-line families, not an edge and not a model we lack. The license is AGPL-3.0, whose network clause makes adapting its code into our served stack a poor fit in any case; every borrow below is a reimplementation from our own banks.

## 1. What the repo actually is

The open-sourced model and data pipeline behind bayesRatings.com, extracted from the live site's codebase (the README states plainly that the two are not synced). ~1.5 MB of Python plus two Stan programs, covering **MLB, NBA, NFL, NHL game-level forecasts only** — win chance, margin, total. No player props, no in-game win probability, no CBB, no prediction markets.

**Model stack, per league:**

- **Team path.** A Bayesian Bradley-Terry in Stan (`stan/bt_logit.stan`): zero-centered team ratings with a Student-t prior, time-decay weights (180-day half-life; 90 for NBA), and the score margin inside the likelihood sharing the latent edge (margin scale learned per fit, so a noisy sport leans on margin less). Home advantage, optional back-to-back coefficients (NBA/NHL), and an optional starter-quality covariate (MLB pitcher / NHL goalie) are estimated in the same fit. The published win chance is the **posterior mean of the inverse-logit over draws**, not the plug-in at the posterior mean. A dynamic Bayesian Elo (`stan/bayes_elo_dynamic.stan`) is blended into the team-path chance at a per-league weight, and the margin is then moved so it names the same favorite as the published chance. Margin and total come from hybrid regressions on the same decay window.
- **Player path (can replace the win chance).** Ridge models on player box-score state: NBA (injury-report-aware, two variants by lineup information), NHL (dressed skaters + confirmed starting goalie from Daily Faceoff, two variants), NFL (quarterback ridge when both starters are confirmed), MLB (lineups + probable pitchers + Statcast). Spreads and totals stay on the team path.
- **Data.** All free and keyless: ESPN site API (games, boxes, rosters), nflverse releases, MLB Stats API, Baseball Savant, Daily Faceoff, the NBA's official injury-report PDF, the NHL API (shot locations fetched but, by the README's own note, read by no model yet).

**Doctrine alignment is total, and enforced by a test.** The nflverse schedule file carries spread/total/moneyline columns and the package explicitly does not store them. `docs/decisions/2026-11-21-model-step3-model-alone.md` records the owner's decision that the published numbers are the model's own. `tests/test_no_odds.py` fails the build if a prediction-market exchange name (Kalshi, Polymarket, Novig, ProphetX — spelled in pieces so the test file itself does not trip), a server path, or a key appears anywhere in the tree. American odds in the output are a display conversion of the model's own probability, not a market input.

## 2. Grading

### 2.1 Walk-forward honesty — genuine, with three named caveats

The shipped replay harness (`bayesratings/replay.py`) rebuilds history day by day, fitting "on ONLY the games finished before that day" (train is `done[done["date"] < cut]` in the code), forecasts that day's games, and writes the rows flagged `backfilled = 1` so a rebuilt forecast is never confused with one saved live; a live row is never overwritten. A weekly-refit mode trains strictly before a Tuesday anchor. `nfl_team_hist.py` and `mlb_team_hist.py` do the same job by MAP fit for pre-snapshot history.

The change-grading recorded in `docs/decisions/` is the strongest part of the repo:

- Every accepted model change was scored **one variant at a time** on a weekly-refit walk-forward over four seasons (NBA 4,179 games; NHL 4,550 games), as a **paired Δ log loss against the previous settings on the same games**, with **95% intervals from a cluster bootstrap by game day (2,000 resamples, fixed seeds)** and calibration slopes with intervals.
- Null results are published, not buried: the step-1 table prints every variant including the ones whose intervals include zero, and the text says so ("every single NHL change include[s] zero" except the combination). The tighter MLB prior was adopted *because* its interval excluded zero (Δ −0.0026 [−0.0039, −0.0013]); the NHL goalie covariate likewise (−0.0010 [−0.0018, −0.0002]).
- The settings the walk-forward kept are **locked by a test** (`tests/test_model_changes.py`), so a later edit cannot silently drift from the graded configuration.

Caveats, plainly:

1. **Selection on the evaluation, mild form.** The variants (half-life, back-to-back, prior scale, OT weight) were chosen on the same walk-forward that graded them. It is a handful of variants, all reported with intervals — not the dozens-of-strategies failure mode — but the kept deltas should be read as slightly optimistic.
2. **The player-ridge research is not in this repo.** Steps 4 and 5 say outright: "The published NBA win chance is the ridge Data tested… No backtest was run for this change, and the recorded track record is not rescored." The NHL ridge's tested numbers (log loss 0.6663 vs production 0.6756 on 4,548 games, calibration slope 0.99 vs 0.70) are quoted from issues in another tracker. The repo ships the implementation, not the harness that produced those numbers.
3. **The win-probability grading tables are not reproducible from the repo as-is.** The code search finds no log-loss or bootstrap code anywhere in the tree. What ships is the forecast generator (`replay.py`), the MAP history builders, and one real evaluator — `scripts/eval_nba_totals.py`, a read-only walk-forward comparator for the totals model with the same day-clustered bootstrap (its decision doc's table is reproducible: pace totals beat OLS on pooled MAE by −0.070 [−0.132, −0.007], RMSE better in all four seasons). The Bradley-Terry Δ-log-loss tables are documented in-repo but their scoring script is not.

### 2.2 Baselines and strength metrics

- **Baseline: the previous model version, paired on identical games.** Never the market, never a naive baseline beyond that. There is no market comparison anywhere in the repo — no Brier or log loss against de-vigged odds, no CLV, no ROI. That is a deliberate design stance (§1), but it means the repo cannot answer our first question about any model: does it beat the price?
- **Metrics reported:** log loss (primary), calibration slope and intercept, MAE/RMSE/bias for totals. No Brier score, no ECE. Absolute levels on the author's own walk-forward: NBA team model log loss 0.608–0.612 pooled, NHL team model 0.670–0.672, NHL player ridge 0.6663. These are honest numbers for a market-free model; the repo offers no evidence on how they compare to market probabilities on the same games, and neither do we from reading it.
- **One season is not the evidence base here** — four seasons per league for the team-model changes is a genuinely deep grading window, deeper than most of our own lanes have.

### 2.3 Reproducibility

The pipeline itself is runnable as documented: Python 3.12, pinned `requirements.txt`, `pip install -e .`, one-time CmdStan compile, no API keys, all data from the public fetchers (a full multi-season history build is hours of polite fetching; data files are not committed). The synthetic-fixture entry point (`run_model` on `data/fixtures/verify_games.csv`) lowers the cost of a smoke test. The grading caveat is §2.1 caveat 3: forecasts reproducible, the headline win-probability scores not.

### 2.4 Activity and maintenance

Created 2026-11-26; last commit 2026-12-13; repository metadata updated 2026-12-16. 15 stars, 5 forks, 0 open issues, CI workflow present, ~35 test files (several very large). It is a month-old public extract of a longer-lived private codebase (decision docs date from 2026-10-13), actively developed in its first weeks and quiet for the ~11 days before this comb. "Watch" is the right maintenance posture: the ideas are banked below regardless of whether the public repo keeps moving.

### 2.5 License

**GNU Affero General Public License v3.0 (AGPL-3.0)** — full text in `LICENSE` (34,523 bytes), stated in the README and the repository description. Exact consequence for us: ideas may be reimplemented freely; adapting the code itself would carry AGPL copyleft, including the network-service source-offer clause, which fits neither our private stack nor beezy.fyi. All borrows below are reimplementations.

## 3. Relevance to our lanes — concretely, and where the honest answer is no

- **NHL game lines and the goalie work (NHL-14 / NHL-15 neighborhood):** the starter covariate is the single most transferable construction in the repo — goalie quality built from earlier games only (decayed save rate, half-life 365 days, shrunk with a 1,500-shot prior weight toward the league rate), made **team-relative** (minus that team's own decayed average starter, 60-day half-life), entering the rating fit as one estimated coefficient rather than a post-hoc shift. It was kept on evidence (Δ log loss −0.0010, interval excluding zero). Our goalie lanes model starter *availability* (who starts); this is the complementary piece, starter *quality inside the team fit*, for game-level win probability. It does not touch the SOG prop family — the repo has no prop modeling of any kind.
- **NBA totals:** the regulation/OT pace-efficiency totals model (possession-based efficiency ridges on regulation scores only, plus an overtime lift that is a function of the predicted margin distribution rather than a flat bump) is a complete, graded alternative construction for game totals, with its evaluator shipped.
- **NFL and MLB game lines:** the Bradley-Terry-with-margin construction is a clean reference implementation, but our NFL stack (drive simulator pricing rungs from a joint PMF) is strictly richer, and the borrow there is process, not model. For MLB, the in-fit starting-pitcher covariate and the separate margin home edge (in runs) are directly relevant constructions for when MLB game-line work resumes.
- **Not applicable, said plainly:** every prop family we run (NHL SOG, rebounds, points, assists, blocked shots, anytime TD, interceptions) — the repo models no props. CBB — not covered. Live in-game win probability — pregame only. The maker/RFQ lanes — the author excludes prediction markets on purpose; there is nothing here for OPS-223 or the Kalshi lanes. Interesting, well-built, and mostly orthogonal to where the program's open money questions sit today.

## 4. Borrow list

All items are reimplementations from our own banks (AGPL — no code adaptation). Each names the family it serves and the settling test.

1. **Starter quality inside the rating fit, team-relative and shrunk (their step-2 construction).** Serves: NHL game-level win probability first, MLB game lines when they resume. Rebuild their quality formula shape on our banks (decayed rate, strong shrinkage toward league, minus the team's own decayed average starter), enter it as one covariate in a team rating fit, coefficient estimated. *Settling test:* our standard walk-forward, paired Δ log loss vs the same fit without the covariate, day-clustered bootstrap interval required to exclude zero — the same bar the author used.
2. **The change-grading discipline itself (their decisions-log pattern).** Serves: every MOD family and the hillclimb program. One variant at a time, paired Δ log loss on identical games, day-clustered bootstrap CIs, null results published in the same table, and the kept settings locked by a test so the shipped configuration cannot drift from the graded one. Our hillclimb already moves one change at a time; the additions worth taking are the paired-interval table as the *required* artifact for a kept change and the settings-lock test. *Settling test:* process, not statistical — the next three kept model changes in any family each ship with the table and the lock, or they do not ship.
3. **Regulation/OT pace-efficiency totals (their NBA totals model + shipped evaluator design).** Serves: NBA totals. Reimplement: regulation-only possession/efficiency ridges, OT lift from the margin distribution. *Settling test:* walk-forward on our NBA bank, paired MAE/RMSE vs our current totals path with day-clustered intervals, by season, exactly their eval shape.
4. **Forecast-lock provenance (their `forecast_locks` + `backfilled` flag pattern).** Serves: card and snapshot integrity across families. A forecast freezes minutes before start into an append-only locks table (insert-or-ignore, never rewritten), and every rebuilt/historical forecast row carries a flag distinguishing it from one saved live. We have been bitten by rebuilt rows masquerading as live state more than once; this is the cheap structural fix. *Settling test:* an audit query on any lane's bank must return zero unflagged rows whose creation time postdates the event they forecast.
5. **Posterior-mean probability, not plug-in (their published-chance rule).** Serves: any Bayesian rating surface we ship. Where we take a probability from a posterior, average the inverse-logit over draws. *Settling test:* folded into borrow 1's walk-forward as a variant row — it either earns its interval or it does not.

## 5. Verdict on the rest

Nothing in this repo displaces anything we run, and it does not claim to: it has never been graded against a market, and game-line win probability is the one place the market is strongest. The honest summary is that a stranger independently built the doctrine we run — bottom-up, market as non-input, changes kept only on paired out-of-sample intervals — and published the receipts for the process while keeping the one comparison we need (against the price) permanently out of scope. The borrows are real but they are refinements to game-line work that is not the program's current money front. **Verdict: borrow the idea (borrows 1–5 above, in that priority order); watch the repo; pass on adoption.** No brief for Luc is needed — nothing here requires the owner's permission, because nothing here will be copied.
