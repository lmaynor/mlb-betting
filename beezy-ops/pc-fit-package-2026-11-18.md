# RES-14 — PC fit package: build memo (Nov 18, 2026)

**Outcome.** The package Luc approved is built, smoke-tested end to end on this
machine, and verified to run standalone from a clean unzip with byte-identical
smoke output. It carries the three fits whose inputs were Argon estimates or
stale numbers: the NBA/NHL blend weights, the winner's-curse shrink curve, and
the capability mask's Stage-3 damper thresholds. Nothing in production changed.
Luc runs one command on his desktop; the fitted numbers come back as files, and
adopting any of them stays a separate decision.

## The package

`~/workspace/beezy/pc-fit-package/beezy-pc-fit-package.zip` — **2.3 MB**, 28 files.

| Piece | Contents |
|---|---|
| `README.md` | What each job does and the pre-registered reads: exact outputs, the comparison against production values, and what result would (and would not) change our numbers. Written before any full run. |
| `MANIFEST.md` | Every extract's source path, row count, settlement coverage, and what was trimmed. |
| `data/board_panel.csv` | 55,446 rows — the full RES-12 Run 2 census population re-extracted from the EVSweep board archives (bucket `concrete-crow-445205-m4-mlb-data`, NBA 28 days / NHL 32 days / NFL 14 days, Oct 17–Nov 17, 2026), with prices, peer/sharp fields, the census's per-row mask verdicts (55,438 of 55,446 merged; 8 census rows sit under duplicate keys and are flagged in the log), and opponent-verified outcomes from the banked box-score masters: 41,107 settled (NHL 22,369 / 89.1%, NBA 14,923 / 59.1%, NFL 3,815 / 74.7%), 204 ambiguous same-opponent back-to-backs left unsettled by design. |
| `data/screen_panel.csv` | 5,400 settled rows — the RES-12 Run 3 input (RES-09 lineage, Mar 31, 2025–Nov 16, 2026), renamed only. Its model column is the screen model, not the production engine; the README says so wherever it matters. |
| `scripts/` | `blend_math.py` (shared math re-implemented from `ev/daily_projections.py`, `mlb_core/risk/calibration.py`, `ev/capability_mask.py` — no repo imports), `job1_blend_refit.py`, `job1b_shrink_fit.py`, `job2_mask_threshold_fit.py`. Every script takes `--smoke`. |
| `run_all.bat` / `run_all.ps1` / `run_all.sh`, `requirements.txt` | One-command runners (create a local venv, install pandas/numpy/scipy, run all three jobs). |
| `smoke_results/` | The coordinator's verified smoke outputs (below) — the baseline Luc's run should reproduce exactly under `--smoke`. |
| `build/` | The extractor that built the data extracts, its spec, and the full build log. |

Code hand: agy (gemini-3.8-flash-high) wrote the scripts and runners against a
written spec; the coordinator read every file, patched two things (Job 2's smoke
mode now exercises both time windows instead of truncating the population; Job
1b gained a clearly labeled supplementary calibration curve — see the README's
smoke-test note), and ran all verification personally.

## The exact command Luc runs

Unzip anywhere, then from the package folder:

```
run_all.bat            (Windows cmd)   — or —   powershell -File run_all.ps1
```

First run creates `.venv` and installs requirements, then runs all three jobs
at full grids. Sanity check first, optional: `run_all.bat --smoke` should
reproduce `smoke_results/` exactly. Outputs land in `results/`.

## Smoke-test results (coordinator's own run, Nov 18, 2026, this VM)

All three jobs complete in seconds at smoke settings (Job 1a 3.5s, Job 1b
1.8s, Job 2 1.7s). Headline numbers — smoke grids and slices only; the reads
that matter are the full desktop run's:

- **Job 2 correctness gate: 1.000000.** The package's standalone damper replica,
  run at the production thresholds, reproduces the banked census verdict on
  all 27,721 fit-population rows — pass/veto and the veto reason. The
  pre-registered gate was ≥ 99.5%; the replica is exact, so the Job 2 surface
  is measuring the thresholds, not a re-implementation error.
- **Job 2 smoke grid** (81 of 3,500 combos): selected (veto 0.11, knee 0.065,
  slope 0.50, peer gap 0.0225, corrob 0.05) vs production (0.120 / 0.080 / 0.50 /
  0.015 / 0.060) — fit-window log-loss 0.4989 (700 passed) vs 0.5333 (1,563
  passed); validation-window log-loss 0.4450 vs 0.4557 (Δ +0.0108 for the
  selected combo). Directionally interesting, not a verdict: the full grid,
  the ≥500-passed volume floor, and the ≥0.002 out-of-sample bar in the README
  govern.
- **Job 1a smoke:** 20 board cells and 7 screen cells fitted. NHL sub-read on
  the smoke slice: shots on goal fitted c = 0.20 vs the 0.30 board prior
  (t = 0.56, floor test fails on the slice); saves c = 0.05 on a thin slice
  (n = 214, t = 0.64). The archive window contains no rows served by the
  trained bundle (`model_src` is the board engine throughout), so the
  all-rows and non-trained populations coincide.
- **Job 1b smoke:** walk-forward winners sit on the grid boundary on both
  panels (screen (0.12, 0.12), board (0.16, 0.12)) with tiny pooled gains over
  production (0.00026 / 0.00010, under the 0.0005 change bar) — read per the
  pre-registration as "the grid edge binds," not as fitted values. The
  all-rows calibration curve's claimed edge is negative in every bin (the
  peer median carries book margin), so its least-squares fit is unidentified
  by design; the supplementary claimed-edge curve is populated (board:
  6,936 claimed rows) and its smoke LS fit is (knee 0.00, tau 0.02).

## Data sources that could NOT be obtained, and substitutions

- **Engine repricing for Job 1a (not obtainable standalone).** The repo's
  walk-forward machinery reprices history with the live engine, which needs
  the full repo and its caches. Substituted: refits on the banked probability
  panels (the production probabilities the engine actually served, and the
  screen panel's out-of-sample probabilities). The README states this
  limitation up front; the fitted c values are the same parameters production
  consumes.
- **RES-11 intraday shadow bank for Job 2 (substituted).** The shadow bank
  records trigger persistence, not per-row damper inputs, so it cannot score
  threshold variants. Job 2 scores against settled outcomes on the census
  population instead — a stronger ground truth. Also in the README.
- **NBA outcomes after Nov 16 (not yet banked).** The box-score mirror ends
  Nov 16, 2026; 1,612 board rows tipping later stay unsettled, as do players
  who never entered their game. All fits run on settled rows only.

## Registry

RES-14 row added to `~/workspace/beezy/WORKSTREAMS.md`; dated notes appended
to the PRD-04 and RES-12 rows. No production code, weights, thresholds,
schedulers, or deployments were touched, and nothing was pushed to GitHub.
