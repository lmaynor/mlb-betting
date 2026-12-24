---
title: Running MOD / mod04e model harnesses locally (Python 3.14, GCS read-only, no dev-VM banks)
module: scripts/mod04e_walkforward.py, nfl/mod04e, mlb_core/storage.py, beezy-ops/mod-*
tags: [local-compute, venv, python-3.14, pandas, gcs, adc, walk-forward, mod04e, backtest]
problem_type: convention
category: conventions
date: 2026-12-24
---

## Context

CLAUDE.md says heavy work (walk-forward replays, backfills) runs on the laptop. The repo pins numpy 1.26.4, pandas 2.2.3 and xgboost 2.1.4,
which have no wheels for Python 3.14 (the only interpreter on the laptop on 2026-12-24). The MOD-04 backtest banks
(`~/workspace/mod04-backtests`, about 384 MB) and the working copy `~/workspace/beezy` live on the dev VM, not the laptop, and `gs://.../MOD04/`
holds only a small turnover probe.

## Convention

1. **Venv outside the repo** (scratchpad, not committed). Unpinned versions, but keep pandas below 3:

   ```bash
   python3 -m venv <scratch>/venv
   <scratch>/venv/bin/pip install "pandas>=2.3,<3" numpy scipy xgboost scikit-learn pyarrow google-cloud-storage pytest
   ```

   Verified 2026-12-24: pandas 2.3.3, numpy 2.5.5, xgboost 3.5.0; the 11 tests in `tests/test_mod04e_model.py`, `test_mod04e_features.py` and
   `test_mod04e_walkforward_checkpoint.py` pass with `pytest --noconftest` (the repo conftest needs more than this venv installs). Pandas 3.x is
   deliberately avoided: the repo has a documented pandas-3 groupby bug and `nfl/mod04e` carries a pandas 2.2.3 missing-status fix.
2. **GCS is read-only through application-default credentials.** `export MLB_GCS_BUCKET=concrete-crow-445205-m4-mlb-data`; then
   `mlb_core.storage.read_parquet` / `list_keys` work. Do not write to the bucket from a research run.
3. **Rebuild frames from raw GCS inputs; never assume the dev-VM banks exist.** Known raw inputs: NFL `NFL/nflverse/*` and `NFL/derived/*`; NFL props
   `Odds/bettingpros_nfl/<market>/<date>.parquet`; NBA `desktop-mirror/mod48-inputs/team_game.parquet` and `NBA/hoopr/pbp/*`; CBB
   `Odds/bettingpros_ncaab/*` (points, rebounds only historically) and `Odds/actionnetwork_ncaab/*` (assists and threes from 2024-11-04). If a
   needed table is missing, write a `BLOCKED.md` listing it; do not substitute data.
4. **Reproduction check first.** When refitting an existing MOD build, run the old build unmodified on the rebuilt frames and compare its metrics to
   the published `metrics.json` before running the new variant (the NBA period-lines refit matched 51 of 51 metrics to 1e-13).
5. **Long runs:** use `nohup` plus the harness's own checkpoint flags (`--rows-out`, `--feat-cache`) so a restart resumes; keep logs in the
   scratchpad. Do not switch git branch to one with a different tree in the worktree that is running the job; cap threads
   (`OMP_NUM_THREADS=2`) when several jobs share the laptop.

## E1 walk-forward command (NFL fringe)

```bash
export MLB_GCS_BUCKET=concrete-crow-445205-m4-mlb-data
A="--progress --feat-cache <dir>/feat_cache --cache-dir <dir>/bp_cache"
<scratch>/venv/bin/python scripts/mod04e_walkforward.py --seasons 2024 $A --out wf2024.json --rows-out rows2024.jsonl
<scratch>/venv/bin/python scripts/mod04e_walkforward.py --seasons 2025 $A --out wf2025.json --rows-out rows2025.jsonl
<scratch>/venv/bin/python scripts/mod04e_walkforward.py --seasons 2024,2025 --merge-rows rows2024.jsonl,rows2025.jsonl --out wf.json
```

First feature build costs about 9 s per (season, week) and is cached; each scored season runs the eight prop families sequentially.

## Why

Without this, a session loses time to wheel failures and to discovering that "the data is on the dev VM" is only half true: most raw inputs are in
GCS and only the derived banks are missing. Evidence for the claims here: gcloud listings and the E1 smoke run on 2026-12-24; see
`handoffs/handoff_2026-12-24_modeling_runs.md`.
