# SGPLab Adoption Audits

## W-C1 — MAK-02 / OPS-134 Shadow-Pair Closure Audit

Implements the Neon ruling (2026-12-29) closure audit for OPS-134
(`ev/kalshi_rfq_pricer.py`: `sgp_market_blend`, PR #478 merged `2026-12-13T18:42:00Z`,
shadow-only flag `sgp_market_blend_enabled=(mode == "shadow")` in
`scripts/kalshi_rfq_daemon.py` and mirrored in `ev/kalshi_rfq_replay.py` `QUOTE_CFG`).

### What it counts

- **Population:** 2-leg prop pairs priced in shadow with the blend enabled, emitted
  **strictly after** `2026-12-13T18:42:00Z`.
- **Unit of `n`:** 1 unique `(game_id, leg1_spec, leg2_spec)` prop pair, with legs
  sorted lexicographically so leg order never duplicates a pair.
- **`leg_spec`:** canonical string `{market}|{player}|{stat}|{line}|{side}`
  (lowercased, whitespace-normalized, trailing zeros stripped from numeric lines).
- **Multi-quote aggregation:** last pre-lock quote (`ts < lock_ts` when lock/commence
  time is available) as primary, with quote-mean sensitivity reported whenever `n > 0`.
- **Grading:** a pair is graded only when **both** legs carry valid closing-line
  witnesses. Overpayment is `p_quoted - p_fair_witness` per contract unit (`0.005 = 0.5c`),
  computed under both:
  1. `estimated_vig`: proportional devig (`y / (y + n)`); for yes-only legs missing No,
     No is estimated from the leg's own two-sided market when available, else using
     `DEFAULT_SINGLE_LEG_OVERROUND = 0.045`.
  2. `power_devig`: solves `y^k + n^k = 1` for `k > 0` and takes `p_yes = y^k`.
  Flags `convention_risk = True` if the two medians diverge by more than `0.5c`.

### The marker rule

A record counts as a blend shadow emission **only** if it carries evidence of our
pricer's blend path:

- the `sgp_market_blend` note recorded by `_price_combo` containing numeric
  `rho_derived`, `rho_market`, and `rho_blend` fields, **or**
- a daemon SQLite ledger row with `mode == "shadow"` (`rfq_quotes` table; `decisions`
  rows with `mode == "rfq_shadow"` are also recognized from the ledger).

Venue RFQ tape records (requester fires, dealt combos, and GCS
`gs://concrete-crow-445205-m4-mlb-data/Kalshi/rfq_tape/production_derived/`
Parquet partitions `dt >= 2026-12-14`) are scanned only to prove none of our
emissions hide there; they are **never countable**.

### Closure bars & low-flow tracks

`review_date = run_date + 21 days`.

- **`n_graded >= 100` (`FULL_CLOSURE_BAR`):** median `<= 0.5c`, mean `<= 0.75c`,
  p90 `<= 2.5c`, plus pooled `mean(y_joint - p_quoted)` slate-clustered two-sided
  95% CI upper bound not below `0`.
- **`40 <= n_graded < 100` (`PROVISIONAL_LOW_N_AUDIT`):** tighter bars evaluated:
  median `<= 0.25c`, mean `<= 0.5c`, p90 `<= 2.0c`.
- **`n_unique >= 40` and `n_graded < 40` (`PROVISIONAL_LOW_N_AUDIT`):** awaiting
  closing-line grading (`bars_evaluated = false`).
- **`n_unique < 40` (`UNVERIFIED_LOW_FLOW`):** no closure claim of any kind.
- **Per-class scoping:** classes (`{sport}|{pair_family}`) require `>= 25` graded
  pairs each to close. Closure never extends to unmeasured classes or 3+ leg combos.

### Re-running at the Jan 19, 2027 review

```bash
~/workspace/.minutes-venv/bin/python beezy-ops/sgplab-adoption/w_c1_audit.py \
  --run-date 2027-01-19 \
  --out beezy-ops/sgplab-adoption/out/2027-01-19
```

Writes `w_c1_result.json` (deterministic given the same sources) and prints a
plain-text summary. Pass `--skip-gcs` only for offline smoke checks; the full
review scan includes GCS `production_derived/` partitions `dt >= 2026-12-14` via
`gcloud storage cp`.

## W-C2 — Contest SGP Witness Check (OPS-229), Premise-Corrected

Compares SGPLab's last-50 main-line league-average joint rates for five NBA
player-prop pair families and three NFL QB pair families against our pooled
season-wide internal tape-graded rates and runtime reads from
`ev/data/sgp_market_implied_v1.csv` (always labeled as the **OPS-128 (MAK-02)
table**, never as OPS-229).

### Premise gap (measured Dec 29, 2026)

The OPS-229 contest engine (`contest/sgp.py`, `contest/rules.py`, and commit
`af52e78` touching `contest/slips.py`) prices **only** game-line SGPs
(`spread x total` and `moneyline x total` via latent-Gaussian rho for `ncaaf`
and `ncaab`). It has no NBA or NFL player-prop pair families and no implied
joint rates for any of the eight W-C2 families. Consequently:

- `engine_rate = null`, `tier1 = NOT_EVALUABLE_NO_ENGINE_RATE`, and
  `tier2 = NOT_EVALUABLE_NO_ENGINE_RATE` for all eight families.
- Circuit-breaker: `NOT_EVALUABLE (no engine joint rates exist to violate a Frechet bound)`.
- Any `WITNESS_DIVERGENCE` label (`|internal - sgplab| > 5pp` with
  `internal_n >= 30`) is a **witness-vs-witness** flag only, explicitly not
  the ruling's Tier 1.

### Data & method notes

- **NBA (2025-26 regular season, `2025-10-01`..`2026-04-30`):** actuals from
  `~/workspace/beezy/sgp-joint-study/player_games.parquet`, full names from
  `raw/ramirobentes/pbp_regular_2026.parquet` (100% coverage of playing
  player-games), game dates/scores from `events` (`max(score_home)` /
  `max(score_away)`, cross-checked 1,230/1,230 against `games.parquet`), and
  BettingPros library v1 series (`nba/props/points-assists-rebounds` for PRA).
- **NFL (2025 regular season, `2025-09-01`..`2026-01-15`):** actuals via
  `nfl.data.nflverse.NflverseClient` (`stats_player_week_2025.parquet` +
  `schedules/games.parquet` for `gameday`), joined to BettingPros QB passing
  prop series.
- **Aggregation caveat:** SGPLab pools each player's last 50 main-line
  appearances; our internal witness pools all graded regular-season games
  league-wide. Confidence intervals use `common_stats.clustered_bootstrap_ci`
  clustered by game.
- **Join & push policy:** joins use `(game_date, team_norm, player_norm)`
  with accent/punctuation/suffix stripping plus an audited event-pair fallback
  (`actual.team in {bp_away, bp_home}`) for BP's stale current-`team` column.
  Families exceeding 10% miss rate receive `JOIN_RISK`. Pushes are excluded per
  family.

### Running W-C2

```bash
~/workspace/.minutes-venv/bin/python beezy-ops/sgplab-adoption/w_c2_witness.py \
  --out beezy-ops/sgplab-adoption/out/w_c2
```

Writes `w_c2_result.json` and `w_c2_audit_queue_note.md` (placed alongside the
open fleet D5 findings in the contest audit queue).

## NFL-13 — Rain Alt-Ladder Shape Study (`WEATHER-ALT-01`)

Implements Phase 0 (P0-a, P0-b, P0-c), G1 (mechanism early-exit gate), G3
(anchored-construction all-era structural witness), and the G2/G4 harnesses per
`~/workspace/research_notes/sgplab-sweep/REPORT.md` (Appendix `WEATHER-ALT-01`)
and the Neon ruling of Dec 29, 2026
(`~/workspace/beezy/argon-rulings/2026-12-29-sgplab-adoption-build-set-NEON-RULING.md`,
Question 1). Read-only with respect to banked sources; NFL-07 stays unbound.

### Definitions (frozen)

- **Population:** `nflverse` outdoor/open games (`roof in {"outdoors", "open"}`),
  `2021-09-01`..`2026-11-26`, joined to BettingPros `nfl/games/total` closing
  main totals (`is_main=True`, excluding `open` and `consensus` pseudo-books,
  last pre-kickoff snapshot per book, consensus = median across books).
- **Kickoff UTC:** `gameday` + `gametime` interpreted in `America/New_York`
  across EDT/EST boundaries.
- **Rain at kickoff:** `>= 0.04"` precipitation in the 2 completed hourly
  Open-Meteo bins ending at or before `floor_hour(kickoff_utc)` (zero
  post-kickoff leakage).
- **Rain during game (G1 context only):** `>= 0.10"` over the 4 hourly bins
  starting at `ceil_hour(kickoff_utc) + 1h`. Never qualifies G2/G3/pricing.
- **Alt rungs:** `closing_main_total - {4.5, 5.5, 6.5, 7.5}`. Under wins iff
  `final_total < rung_line` (exact pushes, possible only when consensus median
  main is a half-point line, are excluded and counted).
- **G4 forecast API:** Open-Meteo Previous Model Runs API
  (`precipitation_previous_day1`, archive from Jan 2024 -> 2024+ only),
  verifying `forecast_init_time <= kickoff_utc - 24h` per game.

### Files

- `nfl13_study.py` — CLI (`--out <dir>`, `--phase0-only`,
  `--build-stadiums-only`, `--p0b-mode {sundays-bounded,full}`, `--skip-p0b`).
  Writes `nfl13_result.json` and caches all Open-Meteo JSON pulls under
  `<out>/weather_cache/` (User-Agent: `Beezy Research (beezy.fyi; research@beezy.fyi)`).
- `data/stadiums.csv` — 34 physical stadiums (including international sites)
  appearing in the 2021–2026 outdoor/open population, with verified venue
  overrides for 6 nflverse misattributed neutral-site international games
  (`2025_04_MIN_PIT` Dublin Croke Park, `2025_05_MIN_CLE` Tottenham,
  `2025_06_DEN_NYJ` Tottenham, `2025_07_LA_JAX` Wembley, `2025_11_WAS_MIA`
  Madrid Bernabeu, `2026_05_PHI_JAX` Tottenham).
- `tests/test_nfl13.py` — offline unit tests (zero network/GCS; injectable
  weather fetcher).

### Gates & expected bank labels

- **G1:** two-sided two-proportion z-test `p <= 0.05` AND `p_rain > p_dry` AND
  rain Wilson 95% CI lower bound `> 0.50`. Fail exits early with
  `LANE_CLOSED_G1_FAIL` (`G2/G3/G4 = NOT_RUN_G1_FAIL`).
- **G3:** empirical residuals `final_total - closing_main_total` over the full
  G1 population; reports strict `<` `anchored_p` (plus mid-continuity diagnostic),
  mean bias (`pp`), paired log-loss, leave-one-out sensitivity, and
  game-clustered bootstrap 95% CIs (`common_stats`). Labels implied ROI
  `NOT_COMPUTABLE_NO_ALT_PRICES` when no market alt prices exist (no fabricated
  prices) and half-G2 comparison `NOT_EVALUABLE` when G2 is `UNDERPOWERED`.
- **G2 / G4:** flat-to-risk per game cluster, game-clustered bootstrap 95% CI,
  per-rung Holm-Bonferroni (`M=4`), paired de-vigged log-loss witness vs market
  alt prices, closing-price comparability witness. BP's 13 single band-offset
  line-move artifacts are explicitly excluded. `n < 100` -> `G2: UNDERPOWERED`;
  `n < 60` -> `G4: LEAD`.

### Running

```bash
~/workspace/.minutes-venv/bin/python beezy-ops/sgplab-adoption/nfl13_study.py \
  --out beezy-ops/sgplab-adoption/out/nfl13

# Phase 0 only:
~/workspace/.minutes-venv/bin/python beezy-ops/sgplab-adoption/nfl13_study.py \
  --out beezy-ops/sgplab-adoption/out/nfl13 --phase0-only

# Offline tests:
~/workspace/.minutes-venv/bin/python -m pytest -v \
  beezy-ops/sgplab-adoption/tests/test_nfl13.py
```

## B-V1 — NFL Snap-Share Totals-Over-Window vs Average-of-Percentages (Amended Test)

Implements SGPLab sweep borrow B-V1 as amended by the Neon ruling of Dec 29,
2026 (Question 4). Existing feature columns and `nfl/features/props_features.py`
are **never** modified.

### Parent audit verification

Verified directly in `nfl/features/props_features.py`:
- `BASES` (lines 106–108) includes `tgt_share`, `ay_share`, `wopr`, `snaps`,
  and `snap_pct`.
- `add_trailing` (lines 180–220) computes `l3`/`l5` as unweighted arithmetic
  means of the previous 3/5 appearances (`shift(1)`, cross-season, missed games
  skipped); `szn` and `ewm` are likewise means of per-game percentages.
- `_attach_team_missing_shares` uses `_post_window_mean` (lines 702–708), also
  an unweighted mean of per-game shares.
- Totals-over-window (`sum(player_snaps) / sum(team_snaps)`) exists nowhere in
  `nfl/`.

### Method

- **Data:** nflverse `snap_counts_2025.parquet` via
  `nfl.data.nflverse.NflverseClient` (optional `--history-seasons` for
  cross-season week-1 carry-in; optional `--input <parquet>` for offline runs).
- **Team offensive snaps derivation:** per `(game_id, team)`,
  `team_snaps = round(median(offense_snaps / offense_pct))` over players with
  `0.5 <= offense_pct <= 1.05` and `offense_snaps > 0` (fallback to
  `offense_pct > 0` when no primary anchor exists, flagged in output).
  Validation reports within-team-game range, std, max deviation from median,
  and an exact cross-check against `offense_pct == 1.0` players.
- **Population & window:** regular season (`game_type == "REG"`),
  `offense_snaps > 0`, `SKILL_POS = {QB, RB, FB, WR, TE}` (matching
  `props_features.py`; all-offense sensitivity reported alongside), strictly
  pre-game previous-5-appearances window (`shift(1)`, missed games skipped,
  cross-season allowed) with at least 2 valid prior appearances.
- **Step 1:** shift distribution `candidate - current` (`share |delta| > 1pp`,
  p50/p90/p99, rounding-noise diagnostic separating denominator weighting from
  nflverse 2-decimal `offense_pct` rounding).
- **Step 2:** out-of-sample next-game `offense_pct` prediction (MAE, RMSE,
  player-clustered bootstrap 95% CI on `candidate - current` via
  `common_stats.clustered_bootstrap_ci`), overall and on the affected subset
  (`|delta| > 1pp`), plus a short-team-game partial-game leverage/accuracy
  check (`min(team_snaps in window) < 0.85 * median team_snaps`). Totals-over-window
  fixes unequal team-game denominators; it does not downweight mid-game player
  injury exits inside normal-length team games.
- **Downstream prop log-loss:** `NOT_RUN` — no light dev harness exists in this
  repo that scores NFL prop log-loss from a feature frame without a full retrain
  (`ablation.py`/`walkforward.py` retrain per `(stat, season)`, `engine_eval.py`
  does not consume `snap_pct`, and `residual.py` requires BettingPros files and
  a full table build).

### Pass bar & verdict policy

`ADOPT-RECOMMENDATION` requires **(i)** `>= 5%` of active player-weeks shifting
by `> 1pp`, **and (ii)** next-game MAE/RMSE improving (player-clustered 95% CI
excluding 0) **or** tying within `0.1pp` with verified cleaner partial-game
behavior, with zero downstream prop degradation. When `downstream_prop_logloss`
is `NOT_RUN`, a passing result emits `PASS_PENDING_DOWNSTREAM`; otherwise
`NOT_ADOPTED`. Adoption, if passed, means **default-for-new-models plus a
coordinated retrain** — never an in-place swap.

### Files & running

- `b_v1_snapshare.py` — CLI (`--out <dir>`, optional `--input <parquet>`,
  `--season 2025`, `--history-seasons 0`, `--positions skill|all`). Writes
  `b_v1_result.json`.
- `tests/test_b_v1.py` — offline unit tests (zero network/GCS).

```bash
~/workspace/.minutes-venv/bin/python beezy-ops/sgplab-adoption/b_v1_snapshare.py \
  --out beezy-ops/sgplab-adoption/out/b_v1

~/workspace/.minutes-venv/bin/python -m pytest -v \
  beezy-ops/sgplab-adoption/tests/test_b_v1.py
```

## B-V3 — `minutes_overlap` for MOD-04 Cluster (g) (Amended Settling Test)

Implements SGPLab sweep borrow B-V3 as amended by the Neon ruling of Dec 29,
2026 (Question 4). `nba/props/copula_combo.py` is **READ-ONLY** reference and
is never modified.

### Feature & causal construction

- **Data:** 2025-26 regular-season possessions bank
  (`~/workspace/beezy/live-sniper-signals/nba/data/possessions/season=2025-26/season_type=regular_season/*.parquet`),
  player box stats/minutes (`~/workspace/beezy/sgp-joint-study/player_games.parquet`),
  and chronological `game_date` ordering from `games.parquet` (since NBA
  `game_id` is not strictly monotonic with `game_date`; falls back to `game_id`
  ascending when absent).
- **Shared minutes & game length:** cached once to `<out>/pair_shared_minutes.parquet`
  and `<out>/game_lengths.parquet`. Per game,
  `game_length = 48 + 5 * max(0, max_period - 4)`. Within each possession,
  lineup IDs are deduplicated per side before summing `duration_seconds / 60`.
- **Walk-forward arms (strictly prior games `g < k`, `>= 5` prior shared team-games):**
  - Baseline: `co_minutes_mean = mean_{g<k} shared_minutes(A, B, g)`.
  - Candidate: `minutes_overlap = [sum_{g<k} shared_minutes(A, B, g)] / [sum_{g<k} m_A(g) * m_B(g) / game_length(g)]`
    (`1.0` = independence).
- **Truncation-exactness check:** recomputes features and marginal CDF endpoints
  for a seeded sample of `>= 20` `(pair, game)` rows from frames truncated to
  games `< k`. Any mismatch emits `CAUSALITY_CHECK_FAILED` with no pass/fail
  verdict.

### Evaluation & pass bar

- **Families:** `COMBO_STATS = ("pr", "pa", "pra", "ra")` (matching
  `nba/props/copula_combo.py`), pooled across families (`M = 1`) for the primary
  log-loss gate; per-family metrics reported as diagnostics only.
- **Marginals (offline only):** walk-forward empirical CDF per player and family
  (`>= 10` prior season games required) with uniform Laplace smoothing
  (`alpha_total = 1.0`) over fixed integer support `{0..SUPPORT_MAX[f]}`. **Not**
  cluster (g)'s production `MarginalProvider`.
- **Copula & PIT:** bivariate Gaussian copula with `rho = clip(a * x, -0.9, 0.9)`,
  where `a` is fit per `game_date` batch on all strictly prior graded rows by
  minimizing joint log-loss (16-point Gauss-Legendre quadrature matching
  `w_c1_audit.bivariate_normal_cdf`; cold-start batches `< min_fit_rows` use
  `a = 0.0`). Joint PIT is `C(F_A(y_A - 1), F_B(y_B - 1); rho) + U * P(cell)`
  with `U` drawn once per row from a fixed seeded RNG and shared across arms.
- **Sample lock:** `>= 5,000` graded rows across `>= 300` games, else
  `SAMPLE_LOCK_NOT_MET`.
- **Pass bar (identical rows, candidate vs baseline):**
  1. Paired joint LL gain `>= +0.0010` (`baseline - candidate`) with
     game-clustered bootstrap 95% CI strictly above 0 (`common_stats.clustered_bootstrap_ci`).
  2. Decile-binned joint PIT ECE reduced `>= 10%` relative OR `>= 0.3pp`
     absolute, game-clustered 95% CI strictly above 0.
  3. Worst-family PIT KS non-regression: `KS_cand <= KS_base + 0.005` for every
     family.
- **Promotion scope:** passing emits `PASS_OFFLINE_RESEARCH_ONLY` — promotes
  `minutes_overlap` within offline cluster (g) research only.

### Files & running

- `b_v3_minutes_overlap.py` — CLI (`--out <dir>`, optional `--possessions`,
  `--player-games`, `--games-meta`, `--season`, `--rebuild-cache`,
  `--n-causality-samples`, `--n-boot`, `--seed`, `--min-fit-rows`). Writes
  `b_v3_result.json` plus cached `pair_shared_minutes.parquet` and
  `game_lengths.parquet`.
- `tests/test_b_v3.py` — offline unit tests (synthetic frames only).

```bash
~/workspace/.minutes-venv/bin/python beezy-ops/sgplab-adoption/b_v3_minutes_overlap.py \
  --out beezy-ops/sgplab-adoption/out/b_v3

~/workspace/.minutes-venv/bin/python -m pytest -v \
  beezy-ops/sgplab-adoption/tests/test_b_v3.py
```


## B-V2 — NFL Volatility Normalization Persistence Test (Amended, Preregistered)

Implements SGPLab sweep borrow B-V2 as amended by the Neon ruling of Dec 29,
2026 (Question 4). Scope is **NFL only**.

### Parent audit citation

Verified directly in `nfl/`:
- **No per-player volatility feature exists** in `nfl/features/props_features.py`
  (zero volatility/std/dispersion columns).
- The only dispersion machinery is a **global per-family** parameter
  (NegBin / hurdle-gamma / normal) in `nfl/models/props.py`
  (`fit_negbin_alpha`, `fit_hgamma`, `fit_normal`, `fit_dispersion`).
- Therefore the ruling's "paired superiority over the current volatility
  feature" clause is recorded **`NOT_APPLICABLE`** (no baseline invented). The
  absolute persistence bars bind in full.

### Preregistered stat-family list (locked, M = 8, NFL only)

| # | Family | BettingPros Series (library v1) | nflverse `player_stats` Column | Manifest Status |
|---:|---|---|---|---|
| 1 | `pass_yds` | `nfl/props/passing-yards` | `passing_yards` | `CORE` |
| 2 | `rush_yds` | `nfl/props/rushing-yards` | `rushing_yards` | `CORE` |
| 3 | `rec_yds` | `nfl/props/receiving-yards` | `receiving_yards` | `CORE` |
| 4 | `receptions` | `nfl/props/receptions` | `receptions` | `CORE` |
| 5 | `pass_attempts` | `nfl/props/passing-attempts` | `attempts` | `CORE` |
| 6 | `completions` | `nfl/props/passing-completions` | `completions` | `CORE` |
| 7 | `rush_attempts` | `nfl/props/rushing-attempts` | `carries` | `CORE` |
| 8 | `targets` | `nfl/props/targets` | `targets` | **Absent** (`UNGRADED_NO_BP_SERIES`) |

Verified 2026-12-29 against `beezy-ops/bettingpros-library-v1/manifest.json`
and `mlb_core/odds/bettingpros_props.py:SPORTS["NFL"]`: no `nfl/props/targets`
series exists. It remains locked in the `M = 8` preregistered list (zero lines
fabricated).

### Formulation & split-half bars

- **Seasons:** Season 1 = `2024` (`2024-09-01`..`2025-01-15`); Season 2 = `2025`
  replication (`2025-09-01`..`2026-01-15`, run only for families passing
  Season 1).
- **Split-half definition:** chronological regular-season weeks **1–9 vs 10–18**.
- **Closing main line:** median across books on `is_main` rows (excluding
  `is_open` and `consensus` pseudo-books; latest `updated` per `(book, side)`
  then per-book median before cross-book median). Actuals loaded via
  `nfl.data.nflverse.NflverseClient` (joined on `(game_date, team_norm,
  player_norm)` with event-pair fallback for BP's stale `team` column; grouped
  by nflverse `player_id` / `gsis_id`).
- **Within each family-half** (qualifying players with `>= 6` played games in
  **each** half):
  1. `residual_pg = actual_pg - line_pg`; `lean_p = mean(residual_pg)` in the
     half; `swing_pg = residual_pg - lean_p`.
  2. Bin player-games by closing main-line deciles (`pd.qcut`, `q=10`,
     `duplicates="drop"`); `expected_swing(bin) = mean(|swing|)`;
     `normalized_pg = swing_pg / expected_swing(bin)`.
  3. Player half-season volatility: `V_p = mean(|normalized_pg|)`.
- **Persistence bars** (`>= 40` qualifying players to grade a family):
  - **Season 1 pass (`CANDIDATE_PERSISTENT`):** BOTH Spearman (primary) and
    Pearson split-half correlations `> 0.20`, with one-sided 95% paired-player
    bootstrap lower bound `> 0.10` after Holm-Bonferroni (`alpha = 0.05`)
    across `M = 8` preregistered families via `common_stats.holm_bonferroni`
    on Phipson-Smyth finite-sample one-sided bootstrap p-values
    `(1 + count(rho_boot <= 0.10)) / (1 + n_boot_valid)`. Primary adjustment
    uses fixed `M = 8` (internal sentinel `p = 1.0` for ungraded/absent
    families, stored as `None`); `m_tested` is reported alongside as a
    diagnostic. Two-sided 95% percentile CIs are also reported.
  - **Season 2 replication (`REPLICATED_ELIGIBLE_FOR_STORE`):** required for
    every Season 1 pass — `n >= 40`, Spearman and Pearson `> 0.20`, and
    one-sided 95% bootstrap LB `> 0.10` before entering the feature store.
- **Prior:** SGPLab found passing-yards volatility does not persist; most
  families are expected to fail and failures are reported plainly.

### Standing rule (team-level volatility)

> No new team-level big-cover/big-miss volatility feature outside NBA totals
> may enter the feature store unless it independently clears this same
> two-season split-half persistence bar.

### Files & running

- `b_v2_volatility.py` — CLI (`--out <dir>`). Writes `b_v2_result.json`.
- `tests/test_b_v2.py` — offline unit tests (synthetic frames only).

```bash
~/workspace/.minutes-venv/bin/python beezy-ops/sgplab-adoption/b_v2_volatility.py \
  --out beezy-ops/sgplab-adoption/out/b_v2

~/workspace/.minutes-venv/bin/python -m pytest -v \
  beezy-ops/sgplab-adoption/tests/test_b_v2.py
```
