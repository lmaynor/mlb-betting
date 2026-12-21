# MOD-58 replacement fit — GCS upload requirements

Upload every file below to the GCS code prefix
`gs://concrete-crow-445205-m4-mlb-data/desktop-runner/code/mod58-replacement/`
(flat, exact filenames). The job `job-mod58-replacement-fit.json` downloads
them from that prefix, runs, and uploads `results.json` + `manifest.json` to
`gs://concrete-crow-445205-m4-mlb-data/desktop-runner/outputs/mod58-replacement-fit/`.
features.py / gam.py / calibration.py in desktop/code/ are byte-identical copies of the canonical model/ package (the locked candidate implementation); pbp.py / priors.py are byte-identical copies of the live-nba-model originals.

## Files to upload

| GCS filename | Source path on this VM |
|---|---|
| `fit_dev.py` | `~/workspace/beezy/mlb-betting-mod58-replacement/beezy-ops/mod58-replacement/desktop/fit_dev.py` |
| `features.py` | `~/workspace/beezy/mlb-betting-mod58-replacement/beezy-ops/mod58-replacement/desktop/code/features.py` |
| `gam.py` | `~/workspace/beezy/mlb-betting-mod58-replacement/beezy-ops/mod58-replacement/desktop/code/gam.py` |
| `calibration.py` | `~/workspace/beezy/mlb-betting-mod58-replacement/beezy-ops/mod58-replacement/desktop/code/calibration.py` |
| `pbp.py` | `~/workspace/beezy/live-nba-model/pbp.py` (existing file, copied unchanged; the staging copy at `desktop/code/pbp.py` is byte-identical at build time — upload either) |
| `priors.py` | `~/workspace/beezy/live-nba-model/priors.py` (existing file, copied unchanged; staging copy at `desktop/code/priors.py`) |
| `games.jsonl` | `~/workspace/beezy/nba-pbp-2026-27/games.jsonl` |
| `plays.jsonl` | `~/workspace/beezy/nba-pbp-2026-27/plays.jsonl` |

## Notes

- `fit_dev.py` enforces the dev split itself (`date <= 20261129`); the full
  bank files above are uploaded as-is and filtered on the desktop. No holdout
  or frozen-evaluation data is read by the fit (games after 20261129 in the
  files are excluded before any reconstruction).
- Desktop prerequisites (not uploaded): Python 3.11+ with `numpy` and `scipy`
  importable by the runner's Python; `gcloud` signed in (runner requirement).
  No pandas is needed by the fit itself.
- Data volume: `games.jsonl` / `plays.jsonl` are the full 2026-27 bank files
  (405 games at build time); only the <= 20261129 subset is used.
- Baseline note carried into results/manifest: `pretip_engine_prob` is
  unavailable in this frame, so the baseline's third feature is the causal
  pre-tip GAM prediction. This is stated in `results.json`
  (`baseline_pretip_prob_source`) and `manifest.json` (`pretip_note`).
