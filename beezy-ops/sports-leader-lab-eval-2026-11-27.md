# sports-leader-mcp ML lab evaluation - 2026-11-27

Repo: https://github.com/WalrusQuant/sports-leader-mcp
Lab package: `sports_leader_lab` 0.1.0, MIT licensed
Evaluation mode: **read-only**. I read the lab source, tests, README files, `SKILL.md`, docs, and `CHANGELOG.md`, plus the live `sportsleader-data` manifest. I did not run the MCP server, the Python lab, its tests, or any model.

## Executive verdict

This is a disciplined research harness, not an edge engine. Its real value to Beezy is in three places:

1. **The public Parquet export** is the most immediately useful asset, especially for CFB/CBB history and point-in-time snapshot tables we do not bank as cleanly: injuries, probables, lineups, rosters, transactions, NFL depth charts, and MLB/NFL weather.
2. **The validation packaging** is worth stealing: leakage-audited dataset builds, mandatory simple baselines on identical held-out rows, immutable run records with data-file hashes, fold files, held-out prediction files, and a model card that explicitly says it is not an approval.
3. **As a baseline factory**, it can cheaply produce as-of Elo, logistic, ridge, count-model, and LightGBM walk-forward benchmarks for game-level targets. That can strengthen witness and blend evaluation by giving every candidate a common negative control. It should not replace the bayesratings witness, whose Bayesian Bradley-Terry plus dynamic Elo model is richer and already has NFL walk-forward evidence.

It does **not** price player props, does **not** fetch or store odds, has **no Kalshi data**, has **no live pricing path**, and does **not** expose a predictive distribution for totals or team points. Its own disclaimer is accurate: research estimate of fit against simple baselines, not a betting edge.

## What shipped, and when

From `CHANGELOG.md`:

- **Server 0.10.0, lab 0.1.0 - 2026-11-26.** The Python lab was added beside the Node server. It reads the public sportsleader-data manifest, downloads Parquet after a sha256 check, registers DuckDB views, and provides the 11 lab tools.
- **Server 0.10.1 - 2026-11-27.** The same 11 lab tools were registered on the main sports-leader connector, for 54 tools total in one MCP client entry. The Node server starts `uv run python -m sports_leader_lab` lazily on the first lab call and reuses that child. The lab package version stayed 0.1.0. If `uv` or Python 3.11-3.13 is missing, the 43 live-data tools still work and lab calls return a targeted error.

The lab targets are only:

- `home_win`: binary home-team win indicator; ties are dropped.
- `margin`: home score minus away score.
- `total`: home plus away points.
- `team_points`: home team's points only.

There is no away-team-points target, no spread/total market target, no player target, and no prop target.

---

## 1. Feature registry

### 1.1 Families and exact columns

`build_features` has six built-in families. Five apply broadly; `probables` is MLB only. The registry tags each family with one of three timing classes: `schedule`, `prior_games`, or `as_of_start`.

| Family | Timing | Columns actually constructed |
|---|---|---|
| `site` | schedule | `neutral_site`, `home_field` |
| `rest` | schedule | `home_rest_days`, `away_rest_days`, `rest_diff`, `home_venue_changed`, `away_venue_changed`, `home_consecutive_away`, `away_consecutive_away` |
| `elo` | prior games | `home_elo`, `away_elo`, `elo_diff` |
| `team_form` | prior games | Rolling mean and EWMA for points for, points against, point differential, win, and one league-specific rate; each metric is emitted for home and away |
| `injuries` | as of start | `home_injury_count`, `away_injury_count` |
| `probables` | as of start | `home_probable_count`, `away_probable_count` (MLB only) |

Default registry-declared feature counts, before all-null columns are dropped by `build_dataset`:

| League | Declared default features | Notes |
|---|---:|---|
| MLB | 36 | Includes probables and the batting-average form rate |
| NBA | 34 | Includes injuries and the effective-field-goal form rate |
| NFL | 34 | Includes injuries and yards per play |
| NHL | 38 | Includes injuries and two form rates: shooting percentage and save percentage |
| CFB | 32 effective | The injury family is selectable in the registry, but the export does not publish CFB injuries, so those two columns are all null and are dropped |
| CBB | 32 effective | Same injury limitation as CFB |

The counts are not a richness claim. Several columns are complements, differences, or home/away mirrors of the same underlying quantity.

### 1.2 `site`

`site` is just:

- `neutral_site`: schedule flag converted to 0/1, with missing values left null.
- `home_field`: `1 - neutral_site`.

There is no separate altitude, dome, surface, park factor, arena, or venue-strength feature. Venue identity enters only indirectly through the rest family's venue-change indicator.

### 1.3 `rest` and the limited meaning of "travel"

Rest is careful about what counts as a previous game:

- A team's previous game must actually have been played.
- Postponed, cancelled, and suspended-without-completion games do not reset rest.
- Rest is the difference in **game dates**, not elapsed hours between start times.
- The first played game is null.
- Any gap over 21 calendar days is set null, so an offseason is not treated as hundreds of days of rest.

Travel is much thinner than the family name suggests:

- `home_venue_changed` and `away_venue_changed` compare the current venue key with the team's previous played game's venue key.
- The venue key is venue name first, then venue city when the name is missing.
- `home_consecutive_away` and `away_consecutive_away` are binary indicators that the previous played game was away and the current game has the same home/away designation pattern. Despite the name, this is not a count of a long road trip.
- There is **no travel distance, no time-zone change, no direction of travel, no altitude change, and no back-to-back start-time calculation**.

### 1.4 Elo implementation

The Elo implementation is deliberately plain:

- Initial rating: **1500** for every team.
- K factor: **20**.
- Home advantage: **60 Elo points**, used only in the expected-score calculation for a non-neutral game. It is not added to the stored rating and it is not included in `elo_diff`.
- Expected score: standard Elo logistic, `1 / (1 + 10 ** ((away - (home + advantage)) / 400))`.
- Actual score: 1 for a home win, 0 for an away win, 0.5 for a tie.
- Updates happen only after a completed, non-preseason game with both scores present.
- Ratings are emitted **before** the current game is applied.
- At each later season boundary, every rating moves **one third of the way back to 1500**. Setting `elo_season_regress` to 0 disables that pull, but the MCP tool does not expose a different regress value.
- Preseason games are ignored.
- There is no margin-of-victory multiplier, no playoff weighting, no pace adjustment, no roster or quarterback adjustment, and no uncertainty estimate.

The builder warns that the earliest loaded season is a cold start. That warning matters: Elo values are not an invariant property of the export. They change when the caller changes the loaded season window.

### 1.5 `team_form`

For each team, form is calculated from prior historical games only. A game enters history only when it was played, has scores, and is not preseason. The current game is excluded.

For every metric, the builder emits:

- a rolling mean over the last **up to 10** prior historical games;
- an EWMA with **span 10** (alpha `2 / 11`);
- separate home-team and away-team copies.

Base metrics for every league:

- points for;
- points against;
- point differential;
- win (1, 0, or 0.5 for a tie).

One or two league rates are added from `team_game_stats`:

| League | Added rate |
|---|---|
| MLB | batting average = hits / at-bats |
| NBA | effective field-goal percentage = (field goals made + 0.5 * threes made) / field-goal attempts |
| CBB | effective field-goal percentage, same formula |
| NFL | yards per play = total yards / plays |
| CFB | yards per play, same formula |
| NHL | shooting percentage = goals / shots on goal; save percentage = saves / shots against |

Important limits:

- Opponent adjustment is only indirect, through Elo and through the raw form numbers. The form metrics themselves are not opponent-adjusted.
- There are no separate home/away form splits, no pace features beyond the single league rate, no possession model, no play-by-play efficiency, no special-teams or power-play split, and no player-level aggregation.
- If `team_game_stats` is missing or lacks a rate's inputs, that rate is all null, a warning is recorded, and `build_dataset` later drops the all-null columns.

### 1.6 Injuries and probables: counts, not player value

The snapshot builders use a half-open validity window:

- count a distinct player when `valid_from <= game start`;
- and `valid_to` is null or `valid_to > game start`.

They also protect against a false zero before a snapshot exists:

- If a game's season is not covered by the snapshot file, the count stays null.
- If the game starts before the snapshot's coverage start, the count stays null rather than zero. Coverage start is the earliest `valid_from`, also considering `first_seen` when that column exists.

The actual features are blunt:

- `injuries`: distinct injured-player count for each team. No status weighting, no position weighting, no starter weighting, no minutes or usage weighting, and no distinction between a star and a reserve.
- `probables`: distinct probable-player count for the specific game. In practice this is an MLB probable-pitcher presence/count feature. It does **not** identify which pitcher, handedness, quality, or expected innings.
- NHL probables are published in the export, but the built-in `probables` family is restricted to MLB. The lab does not build an NHL starting-goalie feature.
- The lab does not load the export's `lineups` table for built-in features at all. Announced NBA starting fives, MLB batting orders, and NHL lines/pairs therefore do not enter the default feature set.
- Rosters, transactions, depth charts, and weather are also not built-in feature inputs.

### 1.7 Market-free confirmation

The built-in lab is market-free:

- Feature inputs are `games`, `team_game_stats`, `injuries`, and `probables`.
- The games export has no odds columns.
- No built-in builder reads a book, exchange, Kalshi, Polymarket, spread, total, moneyline, implied probability, or closing line.
- `predict` can display a caller-supplied `market_prices` list for that call only. It does not fetch prices, does not store them, and does not use them as model features.
- The wider MCP server has separate live-data tools that can read ESPN odds and keyless Kalshi/Polymarket prices. The Python lab does not call back into the Node server.

That separation is real in the code paths I read. It is also narrower than a whole-server claim: the **lab** is market-free; the **MCP server as a whole** is not.

---

## 2. Leakage audit

### 2.1 What `build_dataset` does before the audit

`build_dataset`:

1. Loads games plus optional `team_game_stats`, `injuries`, and `probables` for the requested league and seasons.
2. Builds registry features and any custom SQL features.
3. Keeps only `in_history` rows: played, scored, non-preseason games.
4. Constructs the target from the final scores.
5. Drops rows with no target (including tied games for `home_win`).
6. Runs the audit.
7. Saves only if the audit has no hard failures.
8. Drops all-null feature columns after the audit and records warnings.

`audit_features` runs the same checks without saving. A successful audit returns `ok: true` with verdict **REVIEW REQUIRED**. A failed audit returns **NOT CLEAN**. The code never calls a pass clean.

### 2.2 Timing tags and as-of enforcement

There are two different enforcement layers.

**Catalog timing tags.** `inspect_data` uses `data/catalog.py` to label columns:

- schedule and identity fields are `pregame`;
- snapshot timing fields such as `valid_from`, `valid_to`, `last_seen`, `reported_at`, `first_seen`, `injury_date`, `return_date`, and `period_start` are treated as requiring an as-of interpretation;
- non-schedule columns on games and stat tables default to `postgame`;
- unknown columns on a results table default to `postgame`, which is the safe direction.

In the `inspect_data` payload, an as-of column is shown as `pregame` with `requires_as_of_join: true`. That display choice is understandable, but a careless reader can miss that the raw column is not automatically safe.

**Feature metadata.** Every built feature column carries a `known_at` value. The audit hard-fails a feature whose metadata is not one of:

- `schedule`;
- `prior_games`;
- `as_of_start`.

For built-in families, those tags are assigned by the registry code. For custom SQL features, the caller supplies the tag.

**Custom SQL sandbox.** Custom SQL features get the strongest enforcement:

- Only one SELECT or WITH statement is allowed.
- The query runs on an in-memory copy with DuckDB external access disabled and configuration locked.
- Postgame columns are stripped from the sandbox copy using the catalog timing rules.
- Raw snapshot tables are not exposed. A query receives `{table}_asof` instead.
- The as-of view keeps a snapshot row only when `valid_from <= start_time` and `valid_to` is null or later than start time. Game-scoped snapshots must also match the game; team snapshots must match one of the two teams.
- Static reference checks mask strings and comments but keep double-quoted identifiers visible, so `"nfl_injuries"` and `"main"."nfl_injuries"` are still recognized as the raw snapshot table.
- A custom feature that names a stripped postgame column or a same-game box-stat column fails before execution.

This SQL sandbox is the best-designed part of the guardrail system.

### 2.3 Value-based leakage checks

For every candidate feature, `audit_dataset` checks:

- the feature name is not a forbidden postgame name (`status`, `completed`, `season_type`, `home_score`, `away_score`, `score`, `opponent_score`, `target`);
- the feature is not an exact copy of the target;
- the feature is not an affine copy of the target (`a * target + b`, excluding the exact identity case already caught);
- the same exact and affine checks against `home_score`, `away_score`, and any `score` or `opponent_score` column present;
- the same checks against the derived margin and total;
- the feature does not exactly equal a same-game team box stat after aligning `team_game_stats` by game and home/away team;
- a datetime-like feature does not contain timestamps after `start_time`;
- for a binary target, a single-feature AUC at or beyond 0.95 in either direction produces a warning, not a failure.

Copy checks use the non-null overlap. They require at least 30 overlapping non-null values, or every row when the frame has fewer than 30 rows. A column with fewer than two distinct values on the overlap is not treated as a copy, which prevents a constant flag from being mislabeled as leakage.

The feature tests also include a stronger design pattern than the runtime audit: a scrub test rebuilds features after mutating the current game and all later games, then verifies that the current game's built-in features do not change. That invariance test is worth copying.

### 2.4 The holes a skeptical reviewer should poke

#### Biggest hole: provenance time is not the same as validity time

The audit trusts `valid_from` as the moment information became known. The built-in snapshot count and the SQL as-of view both test `valid_from <= start`. They do **not** require `first_seen <= start` for the individual row.

That distinction matters. A row can describe a state that was valid before tip-off but was first observed, corrected, or backfilled after the game. The builders use `first_seen` only to decide when the snapshot as a whole starts, not whether that particular row was available for that particular game. A retrospectively repaired injury span, probable, lineup, roster span, or depth-chart span can therefore pass the as-of join while still leaking publication-time information.

The audit cannot solve this by itself. It needs source provenance: first observed time per row, revision history, or a frozen pregame snapshot.

#### Other material holes

1. **Declared timing is trusted for Python builders and custom SQL tags.** A custom Python `FeatureSpec` builder receives the full feature context, including the games frame with scores. It is not sandboxed. The output audit catches obvious copies, but the builder itself is trusted code. Custom SQL is much better contained; even there, the caller declares `known_at`, and the audit does not prove the semantic claim.

2. **Transformed leakage can pass.** The same-game box-stat check is exact equality only. It does not check affine copies of individual box stats, buckets, ranks, ratios, interactions, or nonlinear transforms. A feature equal to `2 * same_game_total_yards + 3` is not caught by the box-stat check unless it also happens to be an affine copy of the target, a score, margin, or total. A win-margin bucket or a points-scored percentile can likewise pass while remaining postgame information.

3. **The timestamp check is narrow.** It applies to datetime or object columns that parse as timestamps at least 80% of the time. A postgame time encoded as an epoch integer, a string with a different format, or a sparse timestamp column can evade it because numeric columns return early.

4. **Missing start times are filled in training.** `prepare_games` replaces a missing `start_time` with the end of the game date for sorting and as-of purposes. `predict` correctly refuses a game with no start time, but training data does not. If the real start was earlier that day, a snapshot row published after the real start but before end-of-day can be counted as known.

5. **The audit checks columns, not the builder's join logic.** It does not prove that a Python builder grouped, sorted, or shifted correctly. The built-ins have a scrub-invariance test, but a newly registered family does not automatically inherit a proof.

6. **High AUC is only a warning.** A single feature with AUC 0.97 still allows the dataset to save, labeled REVIEW REQUIRED. That is honest labeling, but an automated downstream consumer that only checks `ok` would miss the point.

7. **The Elo tie rule contradicts the prose.** The docs say a tie with Elo is not a win. In `training.py`, `fails_to_beat` returns false for an exact tie, and `_beat_flag` then records `beats_elo: true`. The implementation should return a third state for a tie if the card is going to claim that a tie is not a win.

8. **`compare_runs` caveats are too weak.** It labels runs that differ by league or target. It does not caveat different seasons, datasets, feature sets, split schemes, embargoes, calibration choices, or model classes. Two runs can therefore look directly comparable when they were not scored on the same population.

None of these holes invalidate the design. They define the review work that the REVIEW REQUIRED label is pointing at.

---

## 3. Models, walk-forward design, and prediction shape

### 3.1 Estimators and hyperparameters

Classifiers:

| Model | Implementation | Settings |
|---|---|---|
| Logistic | `sklearn.linear_model.LogisticRegression` | L2 penalty, `C=1.0`, `max_iter=1000`; median imputation and standardization fit on the inner fit slice |
| LightGBM classifier | `lightgbm.LGBMClassifier` | `learning_rate=0.05`, `num_leaves=15`, `min_child_samples=5`, `random_state=0`; 400 trees when an inner early-stopping slice exists, otherwise 100; early stopping after 30 rounds; native missing-value handling, no imputation or scaling |

Classifier calibration:

- `none`: raw model probability.
- `platt`: sigmoid calibration through `CalibratedClassifierCV(FrozenEstimator(base), method="sigmoid")`.
- `isotonic`: isotonic calibration through the same frozen-estimator pattern.
- Calibration is fit only on a tail inside the training fold, never on the test fold.

Regressors:

| Model | Implementation | Settings and limits |
|---|---|---|
| Ridge | `sklearn.linear_model.Ridge` | `alpha=1.0`; median imputation and standardization |
| Poisson | `sklearn.linear_model.PoissonRegressor` | `alpha=0.1`, `max_iter=300`; count targets only |
| Negative binomial | Custom NB2 log-link GLM fit with SciPy L-BFGS-B | Dispersion `alpha = exp(theta)` with log-alpha clipped to [-8, 8]; small L2 penalty on slopes; non-convergence is an error; count targets only |
| LightGBM regressor | `lightgbm.LGBMRegressor` | Poisson objective for count targets, squared-error regression otherwise; same learning rate, leaves, child size, seed, and tree counts as the classifier |

Poisson and negative binomial are refused for `margin`, correctly, because margin can be negative.

### 3.2 Inner fit, early-stopping, and calibration slices

Within each training fold, the code sorts by date and game id and may reserve a tail:

- If the training fold has fewer than 40 rows, early stopping and calibration are skipped with a warning.
- If only one of early stopping or calibration is needed, the split is 80% fit and 20% inner holdout.
- If both are needed, the split is 70% fit, 15% early stopping, and 15% calibration.
- Very small slices fall back to no inner holdout rather than using a token tail.
- The training code records the last date used for early stopping and calibration and asserts that neither reaches the test fold.

One nuance in the saved model: the code comments describe the final model as refit on every labeled row. For a plain logistic or ridge model with no inner holdout, that is true. For LightGBM or a calibrated classifier, the final base estimator is fit on the fit slice, while the later slices are used for early stopping or calibration. The tail data influences the saved model, but the base estimator is not literally fit on every row.

### 3.3 Fold design

There is no random or shuffled split in the API. The scheme name is explicitly rejected if it asks for one.

**Season folds (expanding):**

- Sort the distinct seasons.
- For each test season after the required number of earlier seasons, train on all earlier seasons.
- Apply the embargo by date as well: a training row is kept only when its date is on or before `test_start - (embargo_days + 1) days`.
- Season folds key off `min_train_seasons`. They do **not** enforce `min_train_rows`; the value is recorded, but a season fold is not dropped merely for being short.

**Date folds (expanding):**

- Find the first date whose embargoed history already contains at least `min_train_seasons` distinct seasons and at least `min_train_rows` rows.
- Step forward in `test_days` windows (default 14 days).
- For each window, train on all embargoed history before that window. The training set expands from fold to fold.
- Skip a window if the training criteria are no longer met.

**Embargo semantics:**

- `embargo_days = N` keeps training rows dated at least N full days before the test start.
- The last allowed training date is `test_start - (N + 1) days`.
- Therefore embargo 0 and embargo 1 differ: embargo 0 still drops the test date itself but can use the prior day; embargo 1 drops that prior day too.
- Fold construction asserts that every train date precedes every test date with the required gap and that no row appears on both sides.

**Online feature caveat:** features for a later game inside a test window are built from all earlier games, including earlier games in that same test window. That is proper pregame walk-forward behavior for a daily production process. It is not a single frozen model making every prediction in the window from the window's first day.

**Skipped folds:** a classifier fold is skipped when its training fold has one class. If every fold is skipped, training fails.

### 3.4 Metrics reported

Classifier metrics are computed per fold and pooled over all held-out predictions:

- log loss;
- Brier score;
- AUC;
- expected calibration error with 10 equal-width bins;
- reliability bins for the candidate model;
- the same log loss, Brier, AUC, and ECE for each baseline, without reliability bins.

Regressor metrics are computed per fold and pooled:

- MAE;
- RMSE;
- residual standard deviation;
- Poisson deviance for count targets when all predictions are positive;
- pooled bias by season;
- for margin, a pooled mean of the normal-CDF implied home-win probability described below.

Baselines are scored on the same held-out rows:

- **Constant:** training-fold mean or rate.
- **Home field:** training-fold mean for non-neutral home rows and training-fold mean for all other rows, applied by the test row's site status.
- **Elo:** for `home_win`, the as-of Elo win probability with the same 60-point non-neutral home advantage. For `margin`, a least-squares line `margin = a + b * elo_diff` fit on the training fold only. Count targets are not compared with Elo.

The Elo baseline exists only when the dataset contains the Elo columns. With the default feature set it does. If a caller builds a dataset without the `elo` family, there is no Elo baseline to beat.

Feature importance is taken from the final saved model: absolute linear coefficients for linear models, LightGBM importance for boosted models, and absolute non-intercept coefficients for the custom negative-binomial model.

### 3.5 What `predict` actually returns

For `home_win`, `predict` returns a true model probability:

- `estimate` is P(home team wins);
- `estimate_kind` is `home_win_probability`.

For `margin`, `total`, and `team_points`, `predict` returns a **point estimate only**:

- no prediction interval;
- no quantiles;
- no Poisson or negative-binomial probability mass function;
- no over/under probability;
- no spread-cover probability for total or team points.

There is one partial exception. For a `margin` run, `predict` also returns `implied_home_win_prob` when the run bundle has a pooled residual standard deviation:

- formula: normal CDF of `predicted_margin / pooled_walk_forward_residual_sd`;
- the residual SD is pooled across held-out folds, not game-specific;
- the calculation assumes centered, homoscedastic, normal margin residuals and does not correct for season bias.

That is a useful rough conversion, not a calibrated margin distribution.

Other `predict` behavior:

- It rebuilds features from the export history starting at the run's earliest training season.
- It refuses a game with no start time.
- It refuses a run whose recorded feature timing is not pregame.
- It warns when a game is already completed and labels the result a research replay.
- It warns when a required feature was null and the saved imputation was applied.
- It reports `as_of` in America/Chicago. The MCP tool always uses the current clock; the Python function can accept an explicit `as_of`.
- Caller-supplied market prices must be `{game_id, home_implied_prob, source}`. That shape only fits a home-win comparison. It is not a spread or total comparison, and the price is not written to the run store.

### 3.6 `compare_runs` and `model_card`

`list_runs` returns, per run: run id, creation time, sequence, league, target, model, kind, primary metric, primary value, whether it beat Elo, and lab version. Ordering is creation timestamp, then monotonic sequence, then run id.

`compare_runs` returns, per run:

- league, target, model, kind;
- primary metric name and direction;
- pooled candidate, Elo, and constant primary values;
- pooled `beats_elo`;
- per-fold candidate, Elo, and constant primary values with test seasons and test counts;
- feature list and lab version.

It sets `comparable: false` and adds a caveat only when the runs do not share both league and target. See the caveat hole in section 2.4.

Every run directory contains:

- `model.joblib`;
- `meta.json`;
- `folds.json`;
- `predictions.csv`;
- `predictions.parquet` with checksum;
- `model_card.md`.

The run record stores lab version, feature families and columns, timing tags, model parameters, split specification, seeds, the recorded tool command, and the sha256, path, row count, and byte size of each manifest file used by the dataset.

The model card has 12 sections:

1. Identity
2. Intended use
3. Target and timing
4. Data
5. Features
6. Baselines
7. Validation
8. Results
9. Limits and failure modes
10. Maintenance
11. Artifact manifest and reproduction
12. Approval history and linked experiments

The card is unusually honest about its own status:

- Status is experimental.
- Reviewers: none recorded.
- Next review: not scheduled.
- Monitoring: none.
- Approval history: none.
- It states that the card is a research record, not an approval.
- It includes generic kill conditions, including two consecutive test seasons worse than the constant baseline and any later leakage audit that is NOT CLEAN.

The `model_card` tool also returns a structured card with the research question, data source and window, methods, validation design, results, interpretation, limits, and reproduction block.

---

## 4. Data export quality

### 4.1 Manifest and cadence verification

I read the live manifest at the public GitHub Releases URL on 2026-11-27.

- Manifest version: **2**.
- `generated_at`: **2026-11-27T10:17:43+00:00**, which is **04:17:43 America/Chicago**.
- Current-season files I sampled carry `updated_at` stamps from **2026-11-27T10:16:32Z to 10:16:49Z**, about **04:16 CT**.
- That matches the documented nightly rebuild at about 4:15 AM CT.
- The data repo also has a freshness watchdog dispatched at about 5:30 AM CT that fails when the manifest `generated_at` is not the current America/Chicago date.

The manifest gives, for every file: league, dataset, season, path, columns with types, row count, byte size, sha256, `updated_at`, and download URL. The lab verifies sha256 after download and does not re-download a file whose local bytes already match.

### 4.2 Datasets by league

Eighteen datasets are in the lab catalog:

| Dataset | Leagues |
|---|---|
| `games` | MLB, NBA, NFL, NHL, CFB, CBB |
| `team_box_scores` | MLB, NBA, NFL, NHL, CFB, CBB |
| `team_game_stats` | MLB, NBA, NFL, NHL, CFB, CBB |
| `player_game_logs` | NBA, CBB |
| `skater_game_logs` | NHL |
| `goalie_game_logs` | NHL |
| `batting_game_logs` | MLB |
| `pitching_game_logs` | MLB |
| `passing_game_logs` | NFL, CFB |
| `rushing_game_logs` | NFL, CFB |
| `receiving_game_logs` | NFL, CFB |
| `rosters` | MLB, NBA, NFL, NHL |
| `injuries` | MLB, NBA, NFL, NHL |
| `transactions` | MLB, NBA, NFL, NHL |
| `depth_charts` | NFL |
| `probables` | MLB, NHL |
| `lineups` | MLB, NBA, NHL |
| `weather` | MLB, NFL |

Season naming follows the MCP docs: NBA, NHL, and CBB use the year the season ends; NFL, MLB, and CFB use the year the season starts. The MCP-facing export starts with the 2021 season by that naming convention.

### 4.3 Verified sample sizes

The manifest does not publish one aggregate total in its header. These are exact per-file values I verified from the live manifest:

| File | Rows | Bytes | Updated |
|---|---:|---:|---|
| NFL games 2026 | 168 | 12,234 | 2026-11-27 10:16:44Z |
| NFL injuries 2026 | 8,951 | 235,179 | 2026-11-27 10:16:45Z |
| NFL depth charts 2026 | 5,184 | 72,435 | 2026-11-27 10:16:44Z |
| NFL weather 2026 | 1,130 | 21,634 | 2026-11-27 10:16:48Z |
| NBA games 2027 | 281 | 13,671 | 2026-11-27 10:16:41Z |
| NBA injuries 2027 | 3,173 | 81,758 | 2026-11-27 10:16:41Z |
| NBA lineups 2027 | 3,754 | 26,975 | 2026-11-27 10:16:42Z |
| NHL games 2027 | 414 | 15,403 | 2026-11-27 10:16:48Z |
| NHL lineups 2027 | 9,192 | 68,619 | 2026-11-26 10:16:40Z |
| NHL probables 2027 | 1,918 | 32,175 | 2026-11-27 10:16:49Z |
| CBB games 2027 | 1,508 | 58,344 | 2026-11-27 10:16:27Z |
| MLB weather 2026 | 162 | not sampled | 2026-11-27 |

Full-season scale is also sane: recent NBA player-log files are roughly 34,000-35,000 rows each, and recent NHL skater-log files are roughly 50,000 rows each. CBB game files for completed recent seasons are roughly 5,300-6,400 rows each.

### 4.4 Strengths

- **Checksummed and self-describing.** Every file has a sha256, schema, row count, and byte size in one manifest.
- **Stable ESPN identifiers.** Rows carry ESPN game, team, and player ids plus names and abbreviations, so files can be used independently and joined to our ESPN pulls without a separate identity map.
- **Point-in-time structure.** Rosters, injuries, transactions, depth charts, probables, lineups, and weather carry validity or first-seen fields. Even with the provenance caveat in section 2.4, that is a better starting point than a current-state scrape.
- **Coverage reporting in the data repo.** Backfilled seasons publish coverage reports with game counts, player-box coverage, missing-score counts, blanked stats, and the team identities used that season.
- **Source labeling.** Snapshot and lineup rows carry a `source` field, which matters because the export mixes ESPN, official league, and public-report sources.
- **No odds contamination.** The data repo explicitly says the files do not include ratings, forecasts, or betting lines. For market-free feature work, that is a feature.

### 4.5 Weaknesses and cautions

- **Nightly, not live.** The export cannot support an intraday injury, probable, lineup, or tip-off decision by itself.
- **Not every source is refetched nightly.** The data repo says NBA official injury reports, NFL practice reports, MLB Stats API transactions, and National Weather Service forecasts are not refetched; existing rows persist. NHL official lines and starters are retried for completed games until 48 hours after faceoff when the shift chart is initially empty.
- **Freshness is not uniform.** The manifest was generated on Nov 27, while the NHL lineups 2027 file I sampled was updated Nov 26. That is within the server's 36-hour stale flag, but it shows why per-file `updated_at` matters more than the manifest date.
- **Weather is sparse.** NFL weather 2026 has 1,130 rows, more than the number of games because it carries forecast snapshots. MLB weather 2026 has only 162 rows. Do not treat weather as complete game coverage without a coverage check.
- **NHL lineups mix pregame and postgame meanings.** ESPN rows are pregame. Official NHL API rows are derived after the game from shift charts: a unit is a forward trio or defense pair that shared at least two minutes at 5-on-5, and each team keeps the four longest forward lines and three longest defense pairs that do not share a player. Older rows can still have a Daily Faceoff source and an empty game id. Any as-of use must filter by source and validity semantics, not just by dataset name.
- **The export is a convenience copy.** The data repo grants the MIT license for its own material but states that the underlying data remains under its source terms. It is not a rights transfer for ESPN or league data.

### 4.6 Comparison with what we already bank

**Versus the BettingPros library:** complementary, not competing. BettingPros gives us the market side: prop lines, prices, books, and line history needed to grade against what was actually available. Sportsleader gives no odds at all. It cannot replace BettingPros for any market-relative evaluation. What it adds is the non-market side in a cleaner historical form: outcomes, team and player logs, and snapshot tables keyed by ESPN ids.

**Versus our own ESPN pulls:** our pulls are the live source. They answer what is true now, including game state for the RFQ tip-off gate. The export answers what the historical table looked like, in normalized Parquet, with validity spans. It can reduce our own scraping and storage burden for history, but it cannot replace a live pull.

**What the export has that we do not bank as cleanly:**

- CFB and CBB games, team stats, and player logs from the 2021 season forward in one consistent schema.
- NFL depth-chart history as validity spans.
- Historical weather snapshots for MLB and NFL, including forecast phase and hour offset fields from the National Weather Service outlook.
- Official NHL shift-chart-derived even-strength lines and defense pairs, plus the official postgame starter in probables.
- Roster, injury, transaction, probable, and lineup validity spans across the pro leagues in one manifest.

**What it does not add:** market prices, closing lines, book history, Kalshi data, play-by-play, betting splits, or a live feed.

---

## 5. Verdict mapped to our operation

### (a) Baseline factory for game-level targets and witness/blend work

**Verdict: useful as a benchmark factory; not a witness upgrade by itself.**

Value:

- The bayesratings witness currently grades team win probabilities with a Bayesian Bradley-Terry core, a dynamic Elo blend, and league-specific player ridges. The lab's Elo is a single fixed K=20 implementation with a 60-point home advantage and one-third season regression. It is simpler, not stronger.
- The lab's value is that it makes the simple benchmark hard to dodge. Every classifier run must show constant, home-field, and Elo log loss on the same held-out rows. Every margin run must show an Elo-implied margin fit only on the training fold.
- That gives us a cheap way to ask, in NBA, NHL, MLB, CFB, and CBB, whether a richer witness or blend adds anything over plain Elo and a regularized logistic model. Today that comparison is strongest for NFL because bayesratings has the 4,866-game walk-forward grade behind it.
- The lab could also cheapen routine baseline generation: build once from the manifest, train season folds, and keep the run record with data hashes.

Effort: **low to medium.** The main work is not the training call. It is mapping our game identity and season conventions to the export, deciding which leagues and targets deserve a standing baseline, and writing the comparison into our existing witness grading rather than creating a second grading silo.

Risk: **low if kept in the research lane.** The risks are cold-start Elo sensitivity to the loaded window, blunt injury counts being mistaken for player availability value, and a simple model's log loss being quoted without its baseline table. The lab's own output format guards against the last risk if we preserve the whole record.

Recommendation: pilot it as a baseline generator for `home_win` and `margin` in one or two leagues where our witness evidence is thinner than NFL. Do not route its estimates into a blend until a run beats Elo and the richer witness on identical rows under our own gate.

### (b) Data source for MOD feature work and CFB/CBB coverage

**Verdict: highest immediate value. Adopt selectively, dataset by dataset.**

Value:

- CFB/CBB is the clearest gap fill: consistent games, team stats, and player logs from 2021 forward, with ESPN ids.
- Snapshot history is the second gap fill. Validity-span injuries, rosters, depth charts, probables, and lineups are exactly the tables that are painful to reconstruct from current-state ESPN pulls.
- Official NHL lines/pairs are a real addition for future MOD feature work on linemate and pairing context, subject to the postgame-derivation caution.
- Weather snapshots are worth a coverage test for NFL and MLB totals work, not an assumption.

Effort: **medium.** A manifest client is easy. The real work is schema-drift handling, per-dataset coverage checks, source and validity semantics, and deciding which tables are frozen into our bank with their sha256 and `updated_at` recorded.

Risk: **medium.** Nightly revision means the same season file changes. Validity time is not publication time. Some datasets are sparse or mixed-source. Underlying data terms remain with the source. Mitigation: ingest by manifest hash, keep the hash with every derived dataset, and run coverage checks before a table is allowed into a gate.

Recommendation: start with CFB/CBB games and team stats, NFL depth charts, and the NHL lineup/probable pair. Put weather behind a coverage report before any feature work.

### (c) Agent data layer and the RFQ tip-off gate

**Verdict: useful for ad hoc agent research; do not change the RFQ gate calculus.**

Value:

- As an MCP data layer, the lab adds three things our current ESPN-derived code does not package as neatly: `inspect_data` with timing tags, a locked-down `query_data` SELECT surface, and leakage-audited dataset builds.
- For an analyst agent asking historical questions, that is safer and faster than hand-writing ESPN pulls.

Effort: **low to trial, medium to harden.** The connector is one config entry, but production use adds a Node-to-Python child process, a `uv` dependency, GitHub Releases as an upstream, and a local run store to manage.

Risk: **medium for production, low for research.** The RFQ fill test's ESPN gate is a live-state control: it needs current game status and tip-off state. The lab is built on a nightly export and a research clock. Replacing a working live gate with an MCP path would add process and network dependencies without adding live accuracy. The MCP form also does not remove the underlying ESPN dependency; it repackages it.

Recommendation: keep the existing gate source. Consider the MCP server for research sessions and historical questions. If it is ever proposed for a production path, judge it as a new operational dependency, not as a modeling improvement.

### (d) Novel ideas worth stealing into our harness

**Verdict: steal the packaging and the audit pattern, with three patches.**

Worth stealing:

1. **Leakage-audited dataset builds.** A dataset does not save when the audit fails, and a pass is labeled REVIEW REQUIRED. That language is better than a boolean clean flag.
2. **The SQL sandbox pattern.** Strip postgame columns from the sandbox copy, replace raw snapshots with as-of views, lock external access, and statically reject raw snapshot names including quoted identifiers.
3. **Scrub-invariance tests.** Mutate the current game and the future, rebuild, and require the current game's features to be unchanged. This catches builder-order bugs that column checks cannot.
4. **Mandatory baselines on identical rows.** Constant, home-field, and Elo, every run, with the beat-Elo flag in the headline record.
5. **Run provenance.** Data-file sha256 values, split specification, parameters, seeds, feature timing tags, fold boundaries, and held-out predictions stored with the model.
6. **Model card as a non-approval.** Twelve sections, explicit limits, no monitoring claim, no reviewer claim, and an approval-history section that says there is none.

Patches before reuse:

1. Require per-row first-observed time, not just validity time, for snapshot features.
2. Extend copy detection to affine and common transformed copies of same-game stats, or explicitly document that the box-stat check is exact only.
3. Fix the Elo tie state so a tie is neither a win nor a loss.
4. Make `compare_runs` caveat different datasets, seasons, features, and split designs, not just league and target.

Effort: **medium.** None of this requires adopting the lab runtime. It can be ported into our existing dataset and gate code.

Risk: **low.** The main risk is copying the ceremony without the enforcement. The save-blocking audit and the scrub test are the parts that matter.

---

## Bottom line

- **Adopt:** the Parquet export, selectively, starting with CFB/CBB and snapshot-history tables.
- **Pilot:** the lab as a baseline factory for game-level `home_win` and `margin` benchmarks.
- **Steal:** the leakage-audit packaging, SQL sandbox, scrub-invariance test, baseline discipline, run provenance, and non-approval model card, with the patches listed above.
- **Do not adopt as:** an edge source, a prop model, a live pricing layer, a Kalshi data source, or a replacement for the RFQ tip-off gate.

The modeling itself is intentionally ordinary: Elo, rolling form, rest, site, injury counts, logistic regression, ridge, Poisson and negative-binomial GLMs, and small LightGBM models. The contribution is discipline around ordinary modeling. That is also why it is useful to us. It gives our richer models a cheap, honest benchmark and gives our feature work a cleaner historical table, without pretending that either one is a market edge.
