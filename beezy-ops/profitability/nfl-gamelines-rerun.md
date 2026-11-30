# NFL game-line re-run (2021-2025): is the +2.45 total bias gone after the PR #183 play-clock fix?

Run date: 2026-11-10. Repo: `~/workspace/mlb-betting-fix` at `main @ 3429be50875dfaf12a0d4128647bba802196b7ff`. Nothing was committed or pushed.

## Verdict

**No. The +2.45 total bias is not gone. It is unchanged to the cent.**

The post-fix re-run of `nfl.game.market_eval` on 2021-2025 reproduces the original PR #183 numbers exactly: pooled total bias **+2.45** (precise +2.4540), total RMSE 13.80 vs 13.08 for the closing line, margin RMSE 13.27 vs 12.63, and the same log-loss losses on all three markets. A controlled A/B run with only the pace code reverted to its pre-fix form (commit `a8d0daa`, the code that produced the original +2.45) produces a **byte-identical** records file and report (same MD5, see below). The play-clock fix changed a number that the game engine never reads, so it could not move the bias. The mechanism is in the root-cause section.

## Harness

- Entry point: `nfl/game/market_eval.py`, CLI `python -m nfl.game.market_eval` (docstring and `docs/analysis/game_line_harness_2026-11-04.md` / `docs/analysis/nfl_confidence_gated_eval_2026-11-05.md` agree).
- Documented invocation: `GCS_BUCKET=<bucket> python -m nfl.game.market_eval --seasons 2021-2025`
- What it does: replays the NFL game engine (Kalman ratings + PBP features + key-number matrix) game by game, warming up from 2018, scoring 2021-2025 regular-season games against nflverse closing spread / total / moneyline. Bias here is the harness's own `accuracy_lines` metric: mean(engine mean minus closing line).

### Exact commands run

Post-fix (code as shipped on `main`):

```
cd ~/workspace/mlb-betting-fix
MLB_BASE_DATA=/home/hatch/workspace/nfl-gamelines-rerun-data PYTHONPATH=. \
  /home/hatch/tmp-pip/venv/bin/python -m nfl.game.market_eval --seasons 2021-2025 \
  --out ~/workspace/nfl-gamelines-rerun-out/nfl_game_market_eval_postfix.md \
  --records-csv ~/workspace/nfl-gamelines-rerun-out/nfl_rec_postfix.csv
```

Pre-fix A/B: a scratch git worktree of `main @ 3429be5` with only `nfl/game/pbp_features.py` checked out from `a8d0daa` (the pre-fix pace code; the diff between `a8d0daa` and `main` for that file is only the pace change), same command, outputs `nfl_rec_prefix.csv` / `nfl_game_market_eval_prefix.md`. Worktree removed after the run.

### Data

- Source: GCS bucket `concrete-crow-445205-m4-mlb-data` (project `concrete-crow-445205-m4`), keys `NFL/nflverse/pbp/pbp_{2018..2025}.parquet` (19-21 MB each, GCS timestamps 2026-10-14) and `NFL/nflverse/schedules/schedules.parquet` (523 KB, GCS timestamp 2026-11-09). Warm-up needs 2018-2020 PBP, which is present.
- Access note: this VM has `gcloud` user auth as the repo owner, but no Application Default Credentials file, so the Python GCS client fails with `google.auth.exceptions.DefaultCredentialsError`. The data was therefore mirrored with `gcloud storage cp` (153 MB total) and read through the repo's supported local path (`mlb_core/storage.py`: local files under `MLB_BASE_DATA` when no bucket env is set). Same bytes, same reader code (`nfl/data/read.py`).
- Python: `/home/hatch/tmp-pip/venv` (pandas 2.2.3, numpy 1.26.4, pyarrow 17.0.0, google-cloud-storage 2.19.0, matching `requirements.txt`). System Python lacks these packages.
- Unit check before running: `tests/test_game_market_eval.py` passes on `main` (6 passed).

### Runtime

- Post-fix full run: 3m55s wall (peak RSS about 2.5 GB). Pre-fix A/B: about 4 min. Expected runtime for future re-runs: about 4 minutes.

## Results

### Pooled, 2021-2025 (n = 1,359 games)

| Metric | Original (PR #183 doc, pre-fix) | Post-fix re-run | Pre-fix A/B re-run |
|---|---|---|---|
| Total bias, mean(engine total − line) | **+2.45** | **+2.45** (+2.4540) | **+2.45** |
| Margin bias, mean(engine margin − line) | not headlined (+0.14 implied) | +0.14 (+0.1448) | +0.14 |
| Total RMSE, engine vs line | 13.80 vs 13.08 | 13.80 vs 13.08 | identical |
| Margin RMSE, engine vs line | 13.27 vs 12.63 | 13.27 vs 12.63 | identical |
| Moneyline log-loss gain vs market (z) | −0.040 (−5.8), n=1355 | −0.0404 (−5.82), n=1355 | identical |
| Spread log-loss gain vs market (z) | −0.034 (−4.0), n=1326 | −0.0340 (−3.99), n=1326 | identical |
| Total log-loss gain vs market (z) | −0.063 (−6.3), n=1348 | −0.0625 (−6.30), n=1348 | identical |
| Blend c (z): ML / spread / total | −0.04 / +0.14 / −0.03 | −0.04 (−0.4) / +0.14 (+1.7) / −0.03 (−0.3) | identical |
| ECE model: ML / spread / total | 0.045* / 0.10 / 0.13 | 0.0447 / 0.0996 / 0.1303 | identical |

*The original doc did not headline ML ECE; the harness table value is from the re-run, which matches the doc on every figure the doc does print.

Byte identity of the A/B: `nfl_rec_prefix.csv` and `nfl_rec_postfix.csv` both MD5 `662ad18c7a733c79bff18a1fae5eef2c`; both reports MD5 `4ed50e892d8b21ad0980fcfc6950033e`.

### Point bias by season (post-fix; pre-fix identical)

| Season | n | Margin bias | Total bias | Margin RMSE eng / line | Total RMSE eng / line | Mean engine total | Mean closing total |
|---|---|---|---|---|---|---|---|
| 2021 | 272 | −0.02 | +0.55 | 14.31 / 13.67 | 13.74 / 13.28 | 47.00 | 46.45 |
| 2022 | 271 | −0.06 | +2.90 | 11.75 / 11.43 | 14.16 / 13.23 | 47.00 | 44.10 |
| 2023 | 272 | +0.23 | +4.05 | 13.79 / 13.07 | 14.09 / 13.13 | 47.00 | 42.95 |
| 2024 | 272 | +0.44 | +2.65 | 13.03 / 12.61 | 13.14 / 12.55 | 47.00 | 44.35 |
| 2025 | 272 | +0.13 | +2.12 | 13.33 / 12.27 | 13.82 / 13.19 | 47.00 | 44.88 |
| Pooled | 1359 | +0.14 | **+2.45** | 13.27 / 12.63 | 13.80 / 13.08 | 47.00 | 44.55 |

This matches the original doc's per-season claim (total "0.55 to 4.05 points above the line every season, +2.45 pooled") season by season at both ends of the range.

### Log-loss gain vs market by season (negative = engine worse than the close)

| Season | Moneyline (n, gain, z) | Spread (n, gain, z) | Total (n, gain, z) |
|---|---|---|---|
| 2021 | 271, −0.041, −3.29 | 268, −0.033, −1.55 | 269, −0.044, −2.91 |
| 2022 | 269, −0.030, −1.96 | 261, −0.019, −1.21 | 268, −0.087, −3.69 |
| 2023 | 272, −0.051, −3.38 | 258, −0.053, −2.71 | 270, −0.098, −3.36 |
| 2024 | 272, −0.039, −2.08 | 268, −0.014, −0.75 | 269, −0.034, −1.69 |
| 2025 | 271, −0.040, −2.58 | 271, −0.051, −2.74 | 272, −0.050, −2.83 |

## Root cause: why the pace fix cannot move this bias

Three independent pieces of evidence, all verified in this run:

1. **`seconds_per_play` is a dead field.** In every version from the engine's first commit (`03d87f2`) through `main`, the only references in the repo are its definition and assignment in `nfl/game/pbp_features.py` and test files. `TeamRollingProfile` (what `PBPFeatureStore` serves to the matchup features) has no pace field, `get_profile` never reads it, the Kalman tracker's `update_game` ignores its `home_plays` / `away_plays` arguments and its measurement matrix has no pace row (the Pace state, theta[4], stays at its 0.0 prior forever, verified empirically), and `NFLGameEngine.compute_means` builds the total only from the Kalman total plus schedule/weather adjustments that are all zero in this replay (no schedules are passed to `compute_matchup_pbp_features`).

2. **The engine total is a constant in this replay.** `mu_total` is 47.00 for all 1,359 games (standard deviation 7.7e-16, i.e. floating-point noise; `kal_total` likewise). Reason: the Kalman observation is margin-only, and its measurement row loads equally (+1, +1, −1, −1) on (Off_home, Def_home, Off_away, Def_away) with symmetric priors, so each team's Off and Def ratings stay exactly equal (verified: after five straight 35-10 wins, KC theta is Off 4.5347 = Def 4.5347, predicted total still 47.0 while predicted margin is 19.94). Expected total is therefore always 2 × 23.5 = `LEAGUE_TOTAL`. The +2.45 bias is arithmetic, not pace: 47.00 minus the mean closing total of 44.55. Per-season bias tracks that season's closing totals exactly (lowest-total season, 2023 at 42.95, has the largest bias, +4.05).

3. **The fix did change the field; the field goes nowhere.** On 2025 PBP (570 team-games), mean `seconds_per_play` is 0.05 with the pre-fix code vs 31.08 (min 17.71, max 42.29) with the fixed code. Side note: in the mirrored nflverse parquets, `play_clock` is the string `'0'` on every play in every season checked (2018, 2021, 2023, 2025), so the pre-fix mean pace was effectively 0, not the ~10.5s the fix's docstring cites for nflverse generally. Either way the value is never consumed.

Between the original harness commit (`a8d0daa`) and `main`, the only pricing-relevant change to the NFL game path is the pace function: `model.py`, `kalman_ratings.py`, `score_matrix.py`, and `market_scoring.py` are untouched, and the `market_eval.py` changes are additive confidence columns plus a rename. That is consistent with the byte-identical A/B.

## What remains unrun

- Nothing in the owed verification is unrun. The full 2021-2025 harness ran post-fix, and the full pre-fix A/B ran on identical data.
- Not re-run: `nfl.game.gated_eval` (the 2026-11-05 confidence-gated study). It consumes the same replay records; since the records are byte-identical pre/post fix, its results cannot change. Re-running it was not part of the owed check.
- Out of scope, and the actual lever if the bias is ever to be fixed: an engine change, not a harness re-run. The total cannot move until something identifies Off vs Def separately (a totals or points observation in the Kalman update, not margin only) or pace is actually wired into the total. No such change was made or requested here.

## Artifacts

- This file: `~/workspace/beezy/profitability/nfl-gamelines-rerun.md`
- Post-fix report and records: `~/workspace/nfl-gamelines-rerun-out/nfl_game_market_eval_postfix.md`, `~/workspace/nfl-gamelines-rerun-out/nfl_rec_postfix.csv`
- Pre-fix A/B report and records: `~/workspace/nfl-gamelines-rerun-out/nfl_game_market_eval_prefix.md`, `~/workspace/nfl-gamelines-rerun-out/nfl_rec_prefix.csv`
- Run logs: `~/workspace/nfl-gamelines-rerun-out/run_postfix.log`, `~/workspace/nfl-gamelines-rerun-out/run_prefix.log`
- Local data mirror (re-downloadable from the bucket above): `~/workspace/nfl-gamelines-rerun-data/`
