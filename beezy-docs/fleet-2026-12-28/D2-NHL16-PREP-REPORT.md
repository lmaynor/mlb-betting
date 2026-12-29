# D2: NHL-16 pack completion prep (run sheet, table shell, input inventory, run order)

Date: Dec 28, 2026. Worker: Sonnet 5.5 fleet worker, item D2. Branch: beezy-ops/sonnet-fleet-d2-nhl16-prep, based on origin/beezy-ops/reference-docs-2026-12-27 at 30553be01713b11a959d056f33067682fb0b823d (fetch succeeded).
Registry row: NHL-16 goalie-quality-covariate (status building; Neon ruling OWED), in beezy-docs/WORKSTREAMS.md. Plan: beezy-docs/BAYESRATINGS-BORROWS-PLAN-2026-12-24.md.
No grade was run. The pack was not submitted. Nothing was written to GCS, nothing was queued, no scheduler or runner was touched.

## READ THIS FIRST: premise contradictions and blockers

1. **The desktop job did not "wait until Dec 29". It ran on Dec 24 and FAILED in 8 seconds. No grade and no checkpoint exists.**
   The pack says "nothing on git shows it has landed" and the plan says the desktop is unattended until Dec 29. Read-only GCS shows a result record already sitting at the path the pack tells you to fill from:
   `gs://concrete-crow-445205-m4-mlb-data/desktop-runner/results/nhl16-goalie-covariate-test.json` (3,980 bytes, created 2026-12-24T22:59:08Z). Its fields: `status: "failed"`, `exit_code: 1`, `started_at 2026-12-24T22:58:48+00:00`, `finished_at 2026-12-24T22:58:56+00:00`, `duration_seconds 8.321`, host `DESKTOP-0J6E5EV`.
   The traceback ends in `FileNotFoundError: [WinError 2] The system cannot find the file specified` raised from `subprocess.run(["gcloud", "storage", "cp", ...])` at `gcloud_cp` (bootstrap line 52), called from `main` line 309 (the first input copy). The log (`desktop-runner/logs/nhl16-goalie-covariate-test.log`, 2,917 bytes) says the same. `desktop-runner/outputs/nhl16-goalie-covariate-test/` does not exist (no chunk, no `grade.json`, no `per_game_rows.csv`). The job's claim marker is at `desktop-runner/claimed/nhl16-goalie-covariate-test.json` (2026-12-24T22:58:42Z).
   What it means: the table cannot be filled by "waiting for the desktop to land". Someone has to run the job again, and the first thing that will break is the same line unless the route below is used.
   Cause: VERIFIED that the failure is "program `gcloud` not found by Windows CreateProcess" at line 52. UNPROVEN that the reason is the `gcloud.cmd` shim (a .cmd file cannot be launched without a shell). The supporting evidence is circumstantial but strong: in the same run the wrapper's first step, `powershell -NoProfile -Command gcloud storage cp ...`, worked (the log shows the copy), and the successful Dec 21 job `mod58-fullgen` also wraps every gcloud call in `powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command`. The imports at the top of the script (numpy, pandas) passed on the desktop, because the traceback is inside `main`.
   Cross-flag for the parent (not my item): `mod68-pace-totals-test` failed the same way, same host, 6.3 seconds, same WinError 2 (`results/mod68-pace-totals-test.json`, 2026-12-24T22:59:30Z). D1 should know.
   Also: the stale failure JSON stays at the results path unless overwritten. Anyone filling the pack "from `results/nhl16-goalie-covariate-test.json`" as the pack instructs would read a failure. See the route in section 2.

2. **Dec 29 is not "execution only" until one of two routes is chosen.** Route A needs no change to any package file (recommended, section 3 step R2). Route B patches the bootstrap so it calls gcloud through powershell or a shell, re-uploads it, and re-queues; that is a code change to the package and a queue action, so it is the parent's or Luc's call, not mine. I did not patch or upload anything.

3. **The pack's n is wrong in the plan, right in the pack's own suspicion.** The plan and registry row say "n about 5,177". The staged bank gives exactly **4,536** evaluation games (1,312 each for season_year 2023, 2024, 2025, plus 600 for 2026), the figure the pack's Fact 3 item 5 estimated from memory. 5,177 is not reproduced by any window I tried; I did not find where it came from and do not guess. The pack should quote 4,536 (staged vintage) as the expected n, and the landed manifest n still governs.

4. **Two input vintages exist and they differ.** The staged desktop inputs are the Dec 22 vintage (what the PREREG and pack assume). The canonical `NHL/` masters in the bucket were rewritten Dec 28 12:31 UTC and now run through Dec 27 (evaluation n would be 4,554, with 618 games in 2026). The run must use one on purpose; default to the staged Dec 22 vintage (section 1.3). Re-staging to Dec 27 would be a decision for Luc, and it changes the 2026 partial row.

5. **The pack's table has cells the preregistered grade does not produce.** The bootstrap's `grade.json` gives the pooled paired delta and CI, per-season mean log loss and per-season calibration slopes. It does NOT give per-season paired deltas with CIs, or a pooled calibration slope. Those rows need one extra read-only step over `per_game_rows.csv`. I built that step (attachment `D2-nhl16-table-fill.py`) and exercised it on a synthetic frame. It reuses the bootstrap's own functions and seed, so it is the same estimator.

6. **The Borrow 5 row is paired against A1 in the code, not against "no covariate".** The pack's Question 2 says the plan does not state this. The code answers what the as-built grade does (A2 minus A1, a variant graded against the plug-in covariate arm); it does not settle what Neon should require. The fill script also prints an A2-versus-A0 row, marked DESCRIPTIVE and not preregistered, so Neon can see both without a rerun.

7. **PREREG not read.** `~/workspace/beezy/nhl-16-goalie-quality-covariate/PREREG.md` is not on this Mac and not on git (this Mac has no `~/workspace`). The bar, seed and settings below are checked against the bootstrap code's constants and docstring and against the plan, not against the PREREG itself. UNPROVEN against the frozen PREREG.

Where the pack lives: the NHL-16 pack is not on the docs-branch base. I read it from `origin/beezy-ops/sonnet-neon-pack-nhl16` (commit 88b5c074, blob fcb6247bbe8702e29cbc1be40e6f43545eddb1f4). I did not copy it into this branch.

## 1. Input inventory (coverage recorded from the banks themselves)

All opened read-only on this Mac with `gcloud storage` (list, describe, cat, cp to the session scratch folder). Nothing in the bank pack text was used to fill a number below.

### 1.1 What the run reads

The bootstrap (read in full, `gs://concrete-crow-445205-m4-mlb-data/desktop-runner/code/nhl16/nhl16_bootstrap.py`, 16,535 bytes, generation 1798153092091135, created 2026-12-24T22:58:12Z, sha256 f08430804f16b3514f7284d9eddfe4f34cec61dfb4b4f249e4028967cc2fa8e6) reads exactly two files, `games_master.csv` and `goalie_boxscores_master.csv`, from `desktop-runner/inputs/nhl-16/`. It does not read `team_boxscores_master.csv` (the plan lists three data files; only two are used).

### 1.2 Staged inputs (the Dec 22 vintage the run will read)

| File | Bytes | GCS generation | md5 (hex) | Created (UTC) |
|---|---|---|---|---|
| `desktop-runner/inputs/nhl-16/games_master.csv` | 1,790,635 | 1798153039676512 | a670d9785fa68d3264e1dd014e0d5271 | 2026-12-24T22:57:19Z |
| `desktop-runner/inputs/nhl-16/goalie_boxscores_master.csv` | 4,726,833 | 1798153043646475 | a35ef8fdd5de4d73ad342bccce76ae6a | 2026-12-24T22:57:23Z |

(crc32c as GCS reports it: games fqICfw==, goalie XqR9JA==. The md5 above was computed on my downloaded copies and matches the GCS-reported md5 in base64.)

Coverage measured from these files:

| Measure | Value |
|---|---|
| games_master rows | 10,470 (10,470 unique game_id), 2019-09-15 to 2026-12-22 |
| by game_type | 1 (preseason): 713; 2 (regular season): 9,110; 3 (postseason): 647 |
| regular-season span | 2019-10-02 to 2026-12-22 |
| regular season by season_year | 2019: 1,082; 2020: 868; 2021: 1,312; 2022: 1,312; 2023: 1,312; 2024: 1,312; 2025: 1,312; 2026: 600 (2026 runs 2026-09-29 to 2026-12-22) |
| tied regular-season games | 0 (the script asserts none) |
| null scores | 0 |
| teams (ids in regular season) | 34 |
| **evaluation games (game_type 2, season_year 2023 to 2026)** | **4,536 = 1,312 + 1,312 + 1,312 + 600**; 611 distinct dates, 2023-10-10 to 2026-12-22 |
| training pool before the first evaluation Tuesday | 4,574 regular-season games (season_year 2019 to 2022) |
| goalie rows | 41,872 (all game types), 2019-09-15 to 2026-12-22, 10,468 distinct games |
| regular-season goalie rows | 36,439 over 9,110 games; 0 regular-season games missing from the goalie file; 0 goalie games absent from games_master |
| starters | 9,110 of 9,110 regular-season games have exactly 2 starter-flagged rows, one per team; 0 games with 1 or 0 starters; 0 evaluation games with fewer than 2 |
| played and shots_against > 0 appearances (regular season) | 19,339, none with null saves |
| starter rows with shots_against 0 | 4 (kept as starters by the code; recorded, not judged) |
| starter column | object column holding True/False/blank; the script tests `== 1`, which selects True (smoke run confirmed it works on pandas 3.0.3) |

The "starter" is the as-played starter (the recorded `starter` flag), as the pack's Fact 3 item 3 says. There is no pregame-known-starter input in the staged files, so Neon Question 4 cannot be answered from this run.

Expected refit-week count: **95** Tuesday-anchored weeks contain evaluation games (28 for the 2023 season_year, 28 for 2024, 26 for 2025, 13 for 2026), out of 169 Tuesdays between 2023-10-03 and 2026-12-22. The first chunk is 2023-10-10 (39 games), the last is 2026-12-22 (11 games). Full list in Appendix A. No Tuesday window straddles two seasons.

### 1.3 Canonical NHL/ masters (newer vintage, NOT what the run reads)

| File | Bytes | GCS generation | md5 (hex) | Created |
|---|---|---|---|---|
| `NHL/games_master.csv` | 1,793,698 | 1798461093300793 | 19514002c37623ef4bf82636aed61b81 | 2026-12-28T12:31:33Z |
| `NHL/goalie_boxscores_master.csv` | 4,735,002 | 1798461101095661 | 32a9f5a09d343474ec2d5d20c5499799 | 2026-12-28T12:31:41Z |

Measured: 10,488 games, 41,944 goalie rows, through 2026-12-27; 9,128 regular-season games (618 in season_year 2026); evaluation n 4,554 (1,312 + 1,312 + 1,312 + 618); 0 ties; every regular-season game has 2 starters. Decision for Luc: stay on the staged Dec 22 vintage (matches the PREREG and pack wording "games_master through 2026-12-22") or restage. This worker did neither. (A third copy of the goalie file exists at `Models/nhl-sog/inputs/nhlroot/NHL/`; not examined, not used.)

### 1.4 Output side

`desktop-runner/outputs/nhl16-goalie-covariate-test/`: does not exist. Zero chunks, zero grade. The run starts from week 1, no resume credit.

### 1.5 Constants cross-checked (bootstrap code against the pack/plan)

Fit half-life 180 days, goalie-quality half-life 365, team-average half-life 60, shrink 1,500 shots, ridge prior sd 0.5, 400 Laplace draws, 2,000 day-clustered bootstrap resamples, seed 20261224 (the seed number appears only in the bootstrap; the pack says "fixed seed"), weekly Tuesday refit, training strictly before the Tuesday (`date < tue`), regular season only (`game_type == 2`), bar "kept only if CI entirely below zero". All match the pack's Fact 1 and Fact 2. Not checked against the PREREG (absent here).

### 1.6 Tooling observed

The bootstrap is numpy and pandas only. On this Mac (pandas 3.0.3, numpy 2.4.6, Python 3.14.7) it ran in local mode: a 1-week smoke (`--max-weeks 1`) produced `week 2023-10-10: 39 games` and a 39-row chunk; a further 5-week smoke produced 43, 56, 41, 49, 50 games, all equal to the Appendix A counts. The smoke skips grading by design (no log loss, no CI, no delta was computed or recorded). Wall time on this Mac: about 43 seconds for the first week including data load and covariate build, then 23 seconds for the next five weeks. Full-run time is ESTIMATE only (training sets grow each week); it looks like minutes, far inside the job's 14,400-second timeout. No full run was attempted.

## 2. Run order (surfaces a blocked cell early)

Principle: the grade stage only runs after every week is done, so the way to surface a blocked cell early is to test every dependency of every cell before the long step, then watch per-season chunk counts as the run proceeds.

| Gate | Where | What | Blocks which cells | Expected result |
|---|---|---|---|---|
| G0 | Mac, DONE today | Inputs located, hashes and coverage recorded (section 1) | all | done |
| G1 | desktop, 2 seconds | `python -c "import subprocess; subprocess.run(['gcloud','--version'], check=True)"` with the same python the runner uses | all, if Route B | If this raises WinError 2, the Dec 24 failure is live. Use Route A (no gcloud call from python). |
| G2 | desktop | Stage inputs to a local folder and compare md5 to section 1.2 | all | both md5 equal |
| G3 | desktop | Smoke: `--max-weeks 1` in local mode | all | prints `week 2023-10-10: 39 games`, then `smoke mode: grade skipped`; chunk has 39 rows |
| G4 | desktop | `python D2-nhl16-table-fill.py -h` prints usage (confirms the fill script imports next to the bootstrap) | per-season rows, pooled slope, Borrow 5 row | usage text |
| G5 | desktop | Full run (resume-safe; rerun skips finished Tuesdays) | all | 95 chunks |
| G5a | during G5 | Count rows per season as chunks land: after the last 2023 chunk (2024-04-16) the 2023 total must be 1,312 | 2023 row, pooled n | 1,312 |
| G6 | desktop | Integrity: 95 chunk files, 4,536 unique game_id, per-season 1,312/1,312/1,312/600, no chunk missing from Appendix A | all | equal |
| G7 | desktop | Fill script with `--grade` and `--expect-n 4536 --expect-weeks 95` | all rows | `all_checks_pass: true` |
| G8 | desktop to Mac | Copy `grade.json`, `per_game_rows.csv` and the fill-script output back; fill the pack table | the pack | table full |

If any gate fails, stop, record the exact error and do not continue to the next gate.

## 3. Run sheet (commands)

Paths: desktop working folder from the Dec 24 claim record is `C:\Users\lmayn\Downloads\desktop-runner-dec14 (1)\work\nhl16-goalie-covariate-test`; python is `C:\Users\lmayn\AppData\Local\Python\pythoncore-3.14-64\python.exe` (both from the Dec 24 result record; I could not check they still exist, no desktop access). Commands are PowerShell. `$B` is the bucket prefix.

```
$B  = "gs://concrete-crow-445205-m4-mlb-data/desktop-runner"
$PY = "C:\Users\lmayn\AppData\Local\Python\pythoncore-3.14-64\python.exe"
$W  = "C:\Users\lmayn\Downloads\desktop-runner-dec14 (1)\work\nhl16-goalie-covariate-test"
```

**R1. Preflight (G1).**
```
cd $W
& $PY -c "import subprocess; subprocess.run(['gcloud','--version'], check=True)"
```
Failing here means python cannot launch gcloud directly. That is the Dec 24 failure; Route A avoids it.

**R2. Stage inputs (G2), Route A, no package edit.**
```
New-Item -ItemType Directory -Force in, out | Out-Null
gcloud storage cp "$B/code/nhl16/nhl16_bootstrap.py" .
gcloud storage cp "$B/inputs/nhl-16/games_master.csv" "$B/inputs/nhl-16/goalie_boxscores_master.csv" in\
Get-FileHash -Algorithm SHA256 nhl16_bootstrap.py   # expect f08430804f16b3514f7284d9eddfe4f34cec61dfb4b4f249e4028967cc2fa8e6
Get-FileHash -Algorithm MD5 in\games_master.csv, in\goalie_boxscores_master.csv
# expect md5 a670d9785fa68d3264e1dd014e0d5271 (games), a35ef8fdd5de4d73ad342bccce76ae6a (goalie)
```
Local mode never calls gcloud from python (checked in the code: `gcloud_cp`, `gcloud_ls` and `gcloud_objects_json` are only reached when `--local` is not given), which is why Route A sidesteps the failure. Cost of Route A: the `inputs_resolved` provenance list in `grade.json` stays empty, so cite the generations in section 1.2 as the manifest input vintage. Also, no results JSON is written by the runner, so the pack must be filled from `grade.json` and `per_game_rows.csv`, not from the stale failed `results/nhl16-goalie-covariate-test.json`.

**R3. Smoke (G3).**
```
& $PY nhl16_bootstrap.py --local in out_smoke --max-weeks 1
```
Expect `week 2023-10-10: 39 games` and `smoke mode: grade skipped`. Informative only: on the Mac, game 2023020001 in that chunk came out with p_A0 0.5553977, p_A1 0.4988221, p_A2 0.5014227, beta 27.4659. Platform differences in the linear algebra could move trailing digits; a large departure would point to a different input. These are fit outputs, not a grade.

**R4. Fill-script import check (G4).** Put `D2-nhl16-table-fill.py` (this folder) next to the bootstrap, then:
```
& $PY D2-nhl16-table-fill.py -h
```

**R5. Full run (G5), resume-safe.**
```
& $PY nhl16_bootstrap.py --local in out
```
Writes one `out\chunks\YYYY-MM-DD.csv` per Tuesday; a rerun skips chunks already present. On completion it writes `out\grade.json` and `out\per_game_rows.csv` and prints the grade JSON.

**R6. Integrity (G6).**
```
(Get-ChildItem out\chunks\*.csv).Count                       # expect 95
& $PY -c "import pandas as pd,glob; d=pd.concat(pd.read_csv(f) for f in glob.glob('out/chunks/*.csv')); print(len(d), d.game_id.nunique()); print(d.groupby('season_year').size().to_dict())"
# expect 4536 4536 and {2023: 1312, 2024: 1312, 2025: 1312, 2026: 600}
```
Also compare chunk names and per-chunk row counts to Appendix A.

**R7. Table fill (G7).**
```
& $PY D2-nhl16-table-fill.py --rows out\per_game_rows.csv --grade out\grade.json --bootstrap-dir . --expect-n 4536 --expect-weeks 95
```
Prints the pack's six-column table rows and a checks block. Exit code 0 only if row counts, unique games, week count and the pooled A1-versus-A0 and A2-versus-A1 values all match `grade.json` (tolerance 1e-9).

**R8. Route B (only if the parent or Luc approves a package change).** Patch `nhl16_bootstrap.py` so its gcloud calls go through powershell (as the successful `mod58-fullgen` job does) or a shell, upload the patched file to `desktop-runner/code/nhl16/`, and re-queue. Not done here; it also leaves the old claim record and the stale failed results JSON in place, so how the runner treats a re-queue of an already-claimed id is UNPROVEN. Route A is the lower-risk path.

## 4. Table shell (pack's own "Landed grade" format, blank by design)

Fill only from the Dec 29 run. Nothing here is a result.

| Row | n games | Paired delta log loss | 95% interval (day-clustered, 2,000, seed) | Bar met (entirely below zero)? | Calibration slope, with / without |
|---|---|---|---|---|---|
| Covariate vs none, pooled | | | | | |
| Covariate vs none, 2023 | | | | | |
| Covariate vs none, 2024 | | | | | |
| Covariate vs none, 2025 | | | | | |
| Covariate vs none, 2026 partial | | | | | |
| Borrow 5 variant (posterior mean), pooled | | | | | |

Also record (pack's own list): manifest input vintage; refit weeks completed; confirmation no checkpointed week was skipped.

Expected from the bank before the run (these are bank counts, not results):

| Row | n games expected (staged vintage) |
|---|---|
| Pooled | 4,536 |
| 2023 | 1,312 |
| 2024 | 1,312 |
| 2025 | 1,312 |
| 2026 partial | 600 |
| Borrow 5 pooled | 4,536 |
| Refit weeks | 95 |
| Input vintage | games_master and goalie_boxscores_master, generations 1798153039676512 and 1798153043646475, games through 2026-12-22 |

### Cell-to-output map (every cell has a producer)

| Pack cell | Produced by | Field or command |
|---|---|---|
| n games, pooled | bootstrap | `grade.json` `n` |
| n games, per season | bootstrap | `grade.json` `by_season.<year>.n` |
| Paired delta, pooled (A1 minus A0) | bootstrap | `grade.json` `delta_ll_A1_minus_A0.mean` |
| 95% interval, pooled | bootstrap | `delta_ll_A1_minus_A0.ci95_day_clustered` |
| Bar met, pooled | bootstrap | `delta_ll_A1_minus_A0.kept` (true if upper bound below 0) |
| Paired delta and interval, each season | fill script (NOT in `grade.json`) | `D2-nhl16-table-fill.py` rows 2 to 5 |
| Bar met, each season | fill script | upper bound below 0 |
| Calibration slope with/without, each season | bootstrap | `by_season.<year>.calib_slope.A1` and `.A0` |
| Calibration slope with/without, pooled | fill script (NOT in `grade.json`) | `D2-nhl16-table-fill.py` row 1 |
| Borrow 5 delta, interval, bar | bootstrap | `delta_ll_A2_minus_A1` (paired against A1) |
| Borrow 5 calibration slopes | fill script | row 6 (A2 / A1); descriptive row 7 gives A2 / A0 |
| Input vintage | this report, section 1.2 | generations and md5 |
| Refit weeks completed, no skipped week | run sheet R6 | chunk count 95 and Appendix A |
| Beta (covariate coefficient, final refit) | bootstrap | `grade.json` `beta_final_refit` (not a pack cell; keep for the record) |
| Games with no starter history | bootstrap | `grade.json` `nohist_games` (not a pack cell; keep for the record) |

## 5. What was verified, and how

- Pack, plan and registry row read in full; registry row NHL-16 cited by ID and slug.
- Inputs located and opened read-only; hashes recorded; every coverage number in section 1 was computed from the downloaded CSVs with pandas, not copied from the pack or plan. The two numbers the pack could only guess (4,536 and 5,248 for four full seasons) are now: 4,536 confirmed, 5,248 equals four full 1,312-game seasons (2022 to 2025) but is not what the code would run.
- Bootstrap code read in full; constants and windowing checked against the pack. Expected chunk list (Appendix A) derived by applying the bootstrap's own Tuesday-window rule to the bank, and 6 of its 95 weeks confirmed equal to a real local smoke.
- `D2-nhl16-table-fill.py` exercised on a synthetic frame (real game ids, dates and outcomes; invented probabilities) built only in a scratch folder: it ran, matched a synthetic `grade.json`, and returned `all_checks_pass: true`. No number from that test appears anywhere in this report or the pack, and the synthetic file is not on git.
- A 6-week local smoke of the bootstrap was run. It skips the grade; no loss, delta or interval was computed.

## 6. What was not done and what the Dec 29 run must supply

- Not run: any grade. Not done: pack submission. The pack is unsubmitted; its table is blank.
- Not checked: the PREREG (absent), the desktop itself (its python path, gcloud install, disk), the runner's handling of re-queued ids, whether the desktop is reachable on Dec 29.
- Decision owed (Luc or parent): Route A or Route B (section 3); staged Dec 22 vintage or restage to Dec 27 (section 1.3).
- The Dec 29 run must supply: `grade.json`, `per_game_rows.csv`, the 95 chunk files, the md5 and sha256 checks of R2, and the fill-script output. Then a person fills the pack's table.
- Everything above is a recommendation for the parent; no ruling is made here.

## Appendix A: expected chunk files (Tuesday tag : evaluation games), staged vintage

Derived from `games_master.csv` (generation 1798153039676512) with the bootstrap's window rule (`tue <= date < tue + 7 days`, game_type 2, season_year 2023 to 2026). 95 chunks, 4,536 games. sha256 of the 95 lines as `tag n` joined by newlines (no trailing newline): fc1a855866cb042155485ede89eec0cd53a6738ac8614e8a98959e6dcaf0d3e9.

```
2023-10-10:39 2023-10-17:43 2023-10-24:56 2023-10-31:41 2023-11-07:49 2023-11-14:50
2023-11-21:48 2023-11-28:53 2023-12-05:52 2023-12-12:52 2023-12-19:44 2023-12-26:46
2024-01-02:51 2024-01-09:56 2024-01-16:49 2024-01-23:46 2024-01-30:7 2024-02-06:40
2024-02-13:53 2024-02-20:51 2024-02-27:54 2024-03-05:50 2024-03-12:51 2024-03-19:54
2024-03-26:53 2024-04-02:50 2024-04-09:56 2024-04-16:18 2024-10-01:2 2024-10-08:44
2024-10-15:44 2024-10-22:56 2024-10-29:46 2024-11-05:51 2024-11-12:49 2024-11-19:51
2024-11-26:51 2024-12-03:50 2024-12-10:51 2024-12-17:61 2024-12-24:31 2024-12-31:52
2025-01-07:51 2025-01-14:57 2025-01-21:50 2025-01-28:46 2025-02-04:47 2025-02-18:26
2025-02-25:55 2025-03-04:52 2025-03-11:53 2025-03-18:51 2025-03-25:53 2025-04-01:53
2025-04-08:56 2025-04-15:23 2025-10-07:48 2025-10-14:49 2025-10-21:52 2025-10-28:53
2025-11-04:53 2025-11-11:51 2025-11-18:53 2025-11-25:51 2025-12-02:55 2025-12-09:53
2025-12-16:56 2025-12-23:42 2025-12-30:50 2026-01-06:58 2026-01-13:55 2026-01-20:49
2026-01-27:56 2026-02-03:24 2026-02-24:49 2026-03-03:54 2026-03-10:56 2026-03-17:52
2026-03-24:58 2026-03-31:55 2026-04-07:59 2026-04-14:21 2026-09-29:43 2026-10-06:46
2026-10-13:51 2026-10-20:47 2026-10-27:48 2026-11-03:50 2026-11-10:47 2026-11-17:52
2026-11-24:51 2026-12-01:50 2026-12-08:50 2026-12-15:54 2026-12-22:11
```

Note: the tags 2024-10-01 (2 games), 2026-09-29 (43 games) and similar are real Tuesday anchors whose week holds the season's first games; they are not errors. Note also 2025-02-11 has no chunk: the bank holds no regular-season game dated 2025-02-10 to 2025-02-17 (last game before it 2025-02-09). The cause is not checked here.

## Attachments in this folder

- `D2-nhl16-table-fill.py`: read-only post-processing helper (source, ASCII). It imports `logloss`, `calib_slope` and `day_bootstrap_ci` from the bootstrap so the estimator and seed are identical. Changes no model.
- This report carries the run sheet (section 3), table shell (section 4) and chunk list (Appendix A); there are no other attachments.
