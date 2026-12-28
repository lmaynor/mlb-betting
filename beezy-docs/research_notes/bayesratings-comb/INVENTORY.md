# Inventory — WalrusQuant/bayesratings-models (combed 2026-12-24)

Repository: https://github.com/WalrusQuant/bayesratings-models — "Bayesian team and player models for MLB, NBA, NFL, NHL (AGPL-3.0)". Created 2026-11-26, last commit 2026-12-13, metadata updated 2026-12-16. 15 stars, 5 forks, 0 open issues, default branch `main`, Python. The open-source extract of the bayesRatings.com model codebase; README states the extract and the live site are not synced. Inspected read-only via the GitHub connector (`search_repositories`, `get_file_contents`, `search_code`, `list_commits`) and raw file reads. Owner not contacted.

## License

GNU Affero General Public License v3.0 — `LICENSE` (34,523 bytes, verbatim AGPL-3.0 text), confirmed in the file head, the README's License section, and the repository description. Ideas reimplementable; code adaptation carries AGPL copyleft including the network-service clause. No borrow in the REPORT requires the owner's permission, so no brief was prepared.

## Top level

| Path | What it is |
| --- | --- |
| `README.md` (11,781 B) | Full operating manual: install, CmdStan, CLI, cron, data sources, license |
| `LICENSE` | AGPL-3.0, verbatim |
| `CONTRIBUTING.md`, `.env.example`, `pyproject.toml`, `requirements.txt` | Pinned deps (cmdstanpy 1.3.0, numpy, pandas, scikit-learn, scipy, pdfplumber, pyarrow); Python 3.12; no API keys anywhere |
| `.github/` | CI test workflow (added in the repo's first commit) |
| `stan/` | The two Stan programs (below) |
| `docs/` | Model and pipeline documentation, incl. the decisions log (below) |
| `scripts/` | Cron wrappers, one-time history loaders, the totals evaluator |
| `tests/` | ~35 pytest files, several >20 KB (below) |
| `data/` | Fixtures only; the SQLite database and fetched data are not committed |

## Stan models

- `stan/bt_logit.stan` (5,356 B) — Bayesian Bradley-Terry: zero-centered ratings, Student-t(3, 0, σ) prior with σ ~ Student-t(3, 0, sigma_scale) (scale 1; 0.5 NHL/MLB-tightened); Bernoulli-logit win/loss term and a Gaussian margin term sharing the latent edge (`margin_scale` learned per fit); time-decay weights scale both likelihood terms; covariates: home advantage (neutral-site aware), home/away back-to-back coefficients (prior N(0, 0.5) each), starter edge with its own coefficient, optional separate margin home edge (MLB only). Published chance = posterior mean of inv_logit(η) over draws.
- `stan/bayes_elo_dynamic.stan` (6,393 B) — dynamic Bayesian Elo; its probability is blended into the team-path chance at a per-league weight (`bayesratings/bayes_elo.py`, `forecast.py`: stacked p = (1−w)·p_logit + w·p_elo in probability space), then the margin is re-anchored so it names the same favorite as the stacked chance (`forecast.carry_margin`).

## Package (`bayesratings/`), by role

- **Pipeline/CLI:** `cli.py`, `daily.py` (23,870 B; fit + save ratings/forecasts), `pipeline.py` (`run_model`, `forecast_from_fit`), `forecast.py`, `publish.py` (snapshots; forecast locks frozen minutes before start, insert-or-ignore), `replay.py` (9,398 B; day-by-day walk-forward rebuild, train strictly before the forecast day, rows flagged `backfilled = 1`, live rows never overwritten), `refresh.py`, `runtime.py`, `config.py`, `lock.py` (shared writer lock), `db.py` (28,935 B) + `schema.sql` (76,302 B).
- **Team model support:** `ratings.py`, `hybrid.py` (margin/total regressions), `weights.py` (per-league fit kwargs: half-lives, flags), `bayes_elo.py`, `team_map.py` (MAP Bradley-Terry used by the history builders), `margin.py`, `travel.py`, `team_counts.py`, `team_stats.py`, `games.py`, `backfill.py`, `espn.py` (ESPN site API client), `prelog.py` (48,389 B; pre-game feed pass), `starters.py` (37,751 B; probable/confirmed starters), `injstatus.py`, `teamcodes.py` / `team_map.py` (franchise canonicalization).
- **Player models:** `player_adj.py` (42,992 B), `player_values.py`, `players.py`; per league: `nba_player.py` (67,812 B; injury-report-aware ridge, variants B/C), `nhl_player.py` (71,535 B; dressed-skater + confirmed-goalie ridge, variants B/C), `nfl_player.py` (58,336 B; quarterback ridge), `mlb_player.py` (80,491 B; lineup/starter/Statcast stack).
- **Totals:** `nba_totals.py` (16,767 B) — opt-in regulation/OT pace-efficiency totals (possession and efficiency ridges on regulation scores; OT lift from the margin distribution, shrunk toward a 6% OT rate / 22.5 points); default stays OLS.
- **History builders:** `nfl_team_hist.py` (walk-forward MAP team chances for NFL games before 2025-09-04, fit on earlier games only, from 2007), `mlb_team_hist.py` (same pattern per season from 2022).
- **Sources (`bayesratings/sources/`):** ESPN, MLB Stats API + box scores, Baseball Savant (Statcast batted balls), Daily Faceoff (NHL lines/goalies), NBA injury-report PDF, nflverse (schedule/injuries/rosters/PBP — odds columns in the schedule file explicitly not stored), NHL PBP API (shot locations; read by no model yet).

## Evaluation artifacts

- `scripts/eval_nba_totals.py` (12,717 B) — the one shipped evaluator: read-only walk-forward, weekly or daily refit, `ols` vs `pace`, paired day-clustered bootstrap 95% CIs (2,000 resamples, fixed seed) by season and pooled; optional `--use-stan`.
- `docs/decisions/` — the grading record, all read in full:
  - `2026-10-13-model-rebuild.md` — time decay replaces season-boundary switch; margin enters the Stan likelihood; posterior-mean chance; replay introduced.
  - `2026-11-21-model-tuneups-step1.md` — the full walk-forward table: weekly refit, train before Tuesday, NBA 4,179 games / NHL 4,550 games, 2023-24 → current; paired Δ log loss with day-clustered bootstrap CIs for half-life 90, back-to-back, OT/shootout full weight, prior scale 0.5, and combined; calibration slopes by variant and season; sampler diagnostics (1,012 fits, zero divergences). Combined kept (NBA Δ −0.0039 [−0.0068, −0.0010]; NHL Δ −0.0022 [−0.0043, −0.0002]); most single NHL changes' intervals include zero and the doc says so.
  - `2026-11-21-model-step2-starters.md` — in-fit MLB pitcher / NHL goalie covariate + MLB margin home edge + tighter MLB prior; Δ log loss table, all intervals excluding zero (MLB cumulative −0.0026 [−0.0039, −0.0013]; NHL goalie −0.0010 [−0.0018, −0.0002]); starter-quality formulas specified exactly (decay half-lives 180 d MLB / 365 d NHL, shrinkage weights 150 outs / 1,500 shots, team-relative subtraction at 60-day half-life).
  - `2026-11-21-model-step3-model-alone.md` — owner's decision: published numbers are the model's own; forecast locks store the model's numbers.
  - `2026-11-21-model-step4-nba-player.md` — NBA ridge becomes the published chance; states no backtest was run for the change (research done outside this repo).
  - `2026-11-21-model-step5-nhl-player.md` — NHL ridge becomes the published chance; quotes the outside research (4,548 games: ridge log loss 0.6663 vs production 0.6756, Δ −0.0093 [−0.0134, −0.0049]; calibration slope 0.99 vs 0.70); no backtest run in-repo.
  - `2026-11-26-nba-reg-ot-pace-totals.md` — pace totals design + full walk-forward table (4,214 games): pooled MAE Δ −0.070 [−0.132, −0.007], RMSE better in all four seasons; shipped opt-in, default unchanged pending multi-season replay.
- **Absent (a finding):** no Brier, log-loss, or bootstrap code for the win-probability model anywhere in the tree (connector code search: `brier` 0 hits, `log_loss` 0, `bootstrap` 0, `calibrat` 0, `walk-forward` 0). The step-1/step-2 tables' scoring script is not shipped; only the totals evaluator and the forecast generators are.
- **Absent by design:** any market comparison — no odds stored, no closing-line or de-vig grading, no CLV/ROI anywhere.

## Tests (`tests/`, selected)

- `test_no_odds.py` — tree scan that fails the build on prediction-market exchange names, server paths, non-loopback IPs, or keys (host allowlist: espn/mlb/nba/nhl/nfl/github/dailyfaceoff).
- `test_model_changes.py` (18,361 B) — locks the exact settings the walk-forwards kept (unchanged-by-construction guarantees for the leagues a change does not touch).
- `test_forecast_ahead.py`, `test_margin_sync.py`, `test_neutral.py`, `test_exhibition.py` — forecast-contract invariants (margin names the same favorite as the chance; neutral sites; exhibition squads excluded).
- `test_replay.py`, `test_replay_weekly.py` — replay harness behavior.
- Large per-model suites: `test_mlb_player.py` (37,647 B), `test_nhl_player.py` (30,301 B), `test_nfl_player.py` (26,740 B), `test_nba_player.py` (26,088 B), `test_nba_totals.py` (20,961 B), plus ingest/lock, starters, travel, schedule-reconcile, and source suites. CmdStan required for the rating-fit tests.

## Docs

- `docs/model.md` (51,683 B) — the full model specification, each league's player model included; contains essentially no evaluation or market language (the grading lives in `docs/decisions/`).
- `docs/model-overview.md` — the short version (half-lives, posterior-mean chance, Elo mix, margin/total regressions).
- `docs/data-pipeline.md`, `docs/database.md`, `docs/espn-reference/` + per-league ESPN schema notes — operations and source documentation.

## Method inventory (what produces a number)

1. Time-decayed Bayesian Bradley-Terry with margin in the likelihood (Stan, HMC) → ratings, win chance, posterior spread of ratings.
2. Dynamic Bayesian Elo (Stan) → second chance, blended at a fixed per-league weight.
3. Hybrid regressions on the rating window → margin and total (totals: OLS blend default; opt-in pace-efficiency construction for NBA).
4. Player ridges (scikit-learn) on decayed, shrunk player box-score state → replacement win chance per league, variant chosen by lineup-information availability.
5. Starter-quality covariate (MLB/NHL) inside method 1; back-to-back covariates (NBA/NHL) inside method 1.
6. Walk-forward replay (daily or weekly refit) → historical forecast bank with live/rebuilt provenance flags; MAP history builders for pre-snapshot eras.
7. Forecast locks → the frozen pre-game record; American odds derived from the model's own rounded chance for display.
