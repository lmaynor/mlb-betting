# bayesratings-models evaluation — 2026-11-27

Repo: https://github.com/WalrusQuant/bayesratings-models (the models and data
pipeline behind bayesRatings.com), cloned to ~/workspace/bayesratings-models
for this evaluation.

## STATUS: READ-ONLY EVALUATION. THE MODEL WAS NOT RUN.

The clone triggered an execution-risk check on this VM. Under that check the
repo's code may be read as text but not installed, built, or run. Steps 2–4 of
the evaluation (install + CmdStan, the NFL history load, the walk-forward
grading, the Sunday Nov 29 forecasts, the NBA/NHL smoke test) all require
executing this third-party code and were **not** done. Everything below that
describes behavior is from the README, docs, and source read as text, and is
labeled as such. Proceeding needs Luc's explicit go-ahead to run this code on
this machine.

## What it is

A market-free team-ratings and forecasting pipeline for MLB, NBA, NFL, NHL,
built on ESPN data:

- **Ratings core.** A time-decayed Bayesian Bradley-Terry model in Stan
  (`stan/bt_logit.stan`, 180-day half-life, 90 for NBA) returns zero-centered
  team ratings and a posterior win chance; score margin shares the latent
  edge. A dynamic Elo model (`stan/bayes_elo_dynamic.stan`) is mixed into
  the team path.
- **Margin and total.** Hybrid regressions on the same decay window.
- **Player layer.** Per-league ridge adjustments can *replace* the team win
  chance: NBA (injury-report PDF + probable lineups), NHL (Daily Faceoff
  lines + starting goalies), NFL (QB ridge on nflverse play-by-play, only
  when both starters are confirmed and the pbp state is loaded), MLB (full
  player stack). Spreads and totals always stay on the team path.
- **Outputs.** Win chance, margin, total, and American odds derived from the
  chance, stored in SQLite (`rating_snapshots`, `forecast_snapshots`,
  `upcoming_forecasts`). No API keys anywhere.
- **What it does not price:** player props. The RFQ fire cohort is mostly
  props, so even a perfect version of this only ever witnesses **game-line
  legs** (moneyline, and indirectly spread/total legs), never the prop legs
  that dominate the cohort.

**Independence is real, and it is enforced.** The nflverse schedule file
carries spread, total, and moneyline columns; the package deliberately does
not store them, and `tests/test_no_odds.py` fails the build if a
prediction-market exchange name, an unexpected host, or a key appears in the
tree. The model's inputs are results, box scores, injuries, and lineups only.
As a witness against our 13-book consensus this is the property that matters:
there is no consensus leakage to "agree" with us by construction.

## Setup cost and breakage (from README/pyproject; install NOT attempted)

- Python 3.12 venv, `pip install -r requirements.txt`, `pip install -e .`,
  then CmdStan via cmdstanpy (~1 GB disk). First `daily` run compiles both
  Stan models (minutes). Pins are bleeding-edge (pandas 3.0.6, numpy 2.5.4,
  cmdstanpy 1.3.0); whether they install cleanly on this VM is unknown
  because the install was not run.
- NFL one-time history: `bayesratings.sources.nfl_pbp --from-season 2006`
  pulls ~20 seasons of nflverse play-by-play parquet plus the schedule
  (order of 1–2 GB), then `bayesratings.nfl_team_hist` replays the
  walk-forward. After that, `daily --leagues nfl`.
- Ongoing cost if adopted: a daily fit per league on a cron (the repo ships
  `scripts/cron.example`, 04:30 America/Chicago), plus ESPN/nflverse fetch
  politeness (it sets its own User-Agent from `.env`, waits between
  requests). Compute is one Stan fit per league per day; the NFL walk-forward
  replay itself is scipy-only.

## Walk-forward calibration: NOT RUN — no numbers

What the repo provides for grading, verified in `bayesratings/nfl_team_hist.py`:

- `nfl_team_hist` replays the team logit **by MAP** (base variant: 180-day
  half-life, weights < 0.05 dropped, no extra covariates) over the nflverse
  schedule. Each game day from the 2007 season on is fit on earlier scored
  games only — a genuine walk-forward with no same-day or future leakage in
  the replay itself. It writes one home win chance per game to the
  `nfl_team_chance_hist` table for all games before 2025-09-04.
- Expected grading sample: every scored NFL game 2007 through the 2024
  season (plus any scored games before 2025-09-04), roughly **5,100 games**.
  That is a real sample, large enough for decile calibration to mean
  something.
- Two grading caveats that would have applied:
  1. The hist table grades the **MAP team-path core**, not the exact
     published number. The live `daily` path mixes in the dynamic Elo and
     can substitute the QB ridge. Grading the hist table is grading the
     engine block, not the shipped car; a forward window on `daily` output
     would still be owed before any weight.
  2. **No market baseline exists inside this data, by design** — the package
     refuses to store odds. The computable baselines are naive ones
     (constant 0.5; constant home-win base rate ≈ 0.57 over the window).
     Beating those is necessary and nowhere near sufficient; the real bar is
     a forward comparison against our consensus, which needs the model
     running.
- Planned metrics when this is run: log loss and Brier score on the full
  walk-forward, calibration by decile (mean forecast vs realized home-win
  rate), and the same two scores for the naive baselines.

## Sunday Nov 29 divergence table: NOT PRODUCED

`daily --leagues nfl` was not run, so there are no model forecasts to compare
against the sportsbook consensus. No divergence claims are made.

## AGPL-3.0 implications (LICENSE is AGPL-3.0-only; README states it plainly)

- **Internal research / witness use:** running the unmodified program on our
  own machines and reading its numeric outputs does not trigger AGPL's
  source-offer duties. AGPL §13 bites on *modified* versions offered as a
  network service. The numbers it emits are facts, not licensed expression;
  consuming them as a data feed into the pricer is the clean pattern.
- **Embedding in a network service:** if this code (or a modified fork of it)
  is incorporated into the beezy site, the subscriber research surface, or
  the quoting service in a way that makes it part of a program users
  interact with over a network, AGPL requires offering the corresponding
  source of that combined/modified work to those users. That would reach
  into a proprietary stack we intend to sell subscriptions against. Do not
  embed. Run it standalone, as its own process, and treat its tables as an
  external data source.
- Data terms are separate: ESPN and nflverse data stay under their own
  terms; the repo grants no rights to the data it fetches.

## Bottom line

**PARK, with a named path to adoption — do not adopt today, do not reject.**

For: genuinely independent by construction (the strongest witness property
there is), a built-in leak-free walk-forward artifact over ~5,100 NFL games,
a real production site behind it, no keys, no cost beyond compute, and a
license that is fully compatible with the standalone-witness pattern.

Against adopting today: **zero calibration evidence has been produced.**
Doctrine is explicit that a source earns weight only through calibration
evidence, and the one run that would produce it was blocked before it
started. There is also an honest scope limit: it can only ever witness
game-line legs, a minority of the RFQ cohort.

Evidence standard it still has to meet, in order:

1. Luc's go-ahead to execute this third-party code on the VM at all.
2. Walk-forward grading on `nfl_team_chance_hist`: log loss and Brier
   clearly better than the home-base-rate naive baseline, and calibration
   by decile with no systematic overconfidence (slope near 1).
3. A forward window of `daily --leagues nfl` forecasts graded against both
   results and our banked consensus on game lines (the published path, QB
   ridge included, is what would actually witness).
4. Only then: witness/sanity input for NFL game-line legs at zero gate
   weight, promoted only on the forward evidence.

---

## Execution results (Nov 27, 2026, run by Iggy after Luc's direct go-ahead)

**Setup.** Clean install in the clone's venv (~3 min; all bleeding-edge pins
resolved, no conflicts), CmdStan 2.40.0 installed and test-compiled (~14 min).
One real-world breakage, in the data fetch, not the models: ESPN's API returns
403 for any User-Agent containing an email address (both the declared Beezy UA
and a no-URL variant failed; a plain named UA works). The eval ran with
`bayesratings-models/0.1 Beezy Research`, which names the operator and passes.
Backfill: 168 current-season games, 0 errors. nflverse load: 21 seasons,
5,703 schedule games, 0 errors. Walk-forward history: 4,879 rows in 19 s.
Daily fit: 32 teams, Elo blend weight 0.832, QB ridge fit on the 4,866 graded
rows. Total hands-on pipeline cost after setup: minutes. Data is free.

**Walk-forward grading (step 2 of the evidence standard: MET).** 4,866 games,
2007-2024 (13 ties excluded), MAP team-path core, each game priced on earlier
games only:

| Forecaster | Log loss | Brier | Accuracy |
| --- | --- | --- | --- |
| bayesratings walk-forward | **0.6281** | **0.2193** | **64.5%** |
| Constant home base rate (0.5606) | 0.6858 | 0.2463 | 56.1% |
| Constant 0.5 | 0.6931 | 0.2500 | 43.9% |

Per-season log loss stays in a tight 0.60-0.66 band across all 18 seasons, no
collapse years. Calibration by decile is clean: every bucket with n >= 200
lands within 4.4 pp of its mean prediction, most within ~1-2.5 pp, with a mild
underconfidence tilt above 0.2 (actual slightly exceeds predicted). For
context, closing NFL market prices typically grade ~0.61-0.62 log loss and
plain Elo systems ~0.63-0.65: this is Elo-plus quality from results alone,
with no market input anywhere in the pipeline.

**Live-slate comparison (step 3, partial).** No banked sportsbook consensus
snapshot for NFL game lines exists on disk, so the model's published-path
forecasts (team blend + QB state) were compared against Kalshi's own market
mids for the same games, pulled live Nov 27: 23 matched games, median
absolute difference 5.0 pp. On the near slate (Nov 29-30) most games sit
within ~6 pp; one real flag, SEA at SF: model 73.2% home vs Kalshi 58.0%
(+15.2 pp), exactly the kind of divergence a witness exists to surface for a
news check. The largest gaps sit 10-13 days out (HOU at PIT +20.3 pp), where
Kalshi's far-future books are thin and stale, so those gaps are partly the
market's staleness rather than model error. Two forecast games had no Kalshi
market to compare.

**Revised bottom line: VALUE ADD, as a witness candidate.** The independence
is enforced in code, the walk-forward record is real and calibrated, and the
running cost is a couple of minutes of compute on free data. It is not
market-grade and does not need to be: its job is to be the independent second
opinion on NFL game-line legs, where our prices otherwise come only from the
books themselves. Evidence standard status: step 2 met; step 3 half-met (one
live-slate comparison done, no graded forward window yet); step 4 (zero-weight
witness seat) still requires a graded forward window of the published path.
Caveat carried forward: the grading covers the MAP team-path core, not the
exact published blend-plus-QB number, though the QB ridge trains on the same
4,866 games. AGPL posture unchanged: standalone process, numbers consumed as
an external feed, never embedded.
