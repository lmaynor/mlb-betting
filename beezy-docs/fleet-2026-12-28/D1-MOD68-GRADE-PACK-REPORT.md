# D1: MOD-68 desktop grade pack, everything except the grade table (Dec 28, 2026)

Branch: beezy-ops/sonnet-fleet-d1-mod68-grade-pack
Base: origin/beezy-ops/reference-docs-2026-12-27 at 30553be0 (git fetch origin succeeded, 20:25 CST Dec 28)
Registry: MOD-68 nba-pace-efficiency-totals (beezy-docs/WORKSTREAMS.md line 615 on the base, status "building", Neon ruling OWED). The registry row was not edited.
Pack (read, not edited, not submitted): beezy-docs/retro/neon-queue/2026-12-27-neon-pack-mod-68-nba-pace-efficiency-totals.md, which is on origin/beezy-ops/sonnet-neon-pack-mod68 at 55c3cf3c (blob 16857a3e), NOT on the docs branch base.
Attachments (same folder family): beezy-docs/fleet-2026-12-28/d1-mod68/ (named in section 9).
Time of the GCS and Mac reads: Dec 28, 2026, 20:00 to 20:35 CST.

## 0. TOP OF REPORT: premise contradictions and stop items

1. **The desktop grade never ran. The Dec 24 job FAILED in about 6 seconds, and it will fail the same way on Dec 29 if requeued as is.** The item and the pack assume a resume-safe job waiting for the desktop. The result file that the pack tells you to read, gs://concrete-crow-445205-m4-mlb-data/desktop-runner/results/mod68-pace-totals-test.json (created 2026-12-24T22:59:41Z, 3,985 bytes, generation 1798153181588710), is a failure record, not a grade: status "failed", exit_code 1, hostname DESKTOP-0J6E5EV, started 22:59:24Z, finished 22:59:30Z, duration 6.279 s. The outputs prefix desktop-runner/outputs/mod68-pace-totals-test/ does not exist (gcloud storage ls returned "matched no objects"). The log (desktop-runner/logs/mod68-pace-totals-test.log) ends in `FileNotFoundError: [WinError 2]` raised at mod68_bootstrap.py line 51 (`subprocess.run(["gcloud", "storage", "cp", ...])` inside gcloud_cp), called from main() at line 244 (the first input copy). Reading: the wrapper's own download of the script worked (it goes through powershell), then the script's bare `gcloud` call could not be launched from Python on Windows. The working desktop jobs I compared (mod58-fullgen claim record, mod58-replacement job file on git) call gcloud only through `powershell -NoProfile -Command "gcloud ..."`. That is my inference from the traceback plus the comparison; the traceback itself is the evidence, the cause is not independently proven.
   - The NHL-16 job (nhl16-goalie-covariate-test) failed identically: status "failed", exit_code 1, 8.321 s, same WinError 2. This matters to D2 and to the parent.
   - I changed nothing. Section 3 gives a run sheet that avoids the failing call without editing the frozen script (its own `--local` mode makes no gcloud calls).
2. **The "four seasons" premise does not hold on the banked frame. The frame is three seasons plus one game.** Staged grading_frame.parquet, regular season rows: 2022-23 = 1,228; 2023-24 = 1,229; 2024-25 = 1,230; 2025-26 = 1 (game 22500001, 2025-10-21, opening night, not in the vault list). Total 3,688. The 2025-26 season is essentially the vault: 1,229 of the 1,314 vault ids are 2025-26 regular-season games (2025-10-21 to 2026-04-12), and the vault list excludes only game 22500001 of that season's 1,230. The pack's table has a 2025-26 row and the bar text says "no season's ... interval entirely above zero". The grade script (lines 371-395) builds a slice per season label present, so it will create a 2025-26 slice with n = 1 and one game-day. In a one-day slice every bootstrap resample is identical, so the "95% interval" collapses to the single game's value; if the variant is worse than T1 on that one game, `rmse_bad` is true and `bar_met` becomes false regardless of the other 3,686 games (a synthetic run of my renderer shows exactly this: it prints 2025-26 n=1 with interval [48.167, 48.167] and condition NO). Whether the bar should count that slice is a bar-reading question. I did not reword anything; the renderer prints the mechanical verdict and flags the n=1 slice (section 5). This needs Neon or Luc.
3. **The pack and the PREREG are not where the item says.** The pack exists only on origin/beezy-ops/sonnet-neon-pack-mod68 (55c3cf3c), not on the docs branch. PREREG.md (VM `~/workspace/beezy/mod-68-nba-pace-efficiency-totals/PREREG.md`) is not on git, not on this Mac, and not in GCS. Nothing on git says whether the bar's second condition is squared error or RMSE; the only artifacts that say are the plan (RMSE), the item and pack (squared error), and the frozen code (squared error, see section 7).
4. **The MOD-39 ruling (Q2) makes a bank repair or deterministic pre-flight check mandatory before MOD-68 runs.** A2 now has a pushed branch (origin/beezy-ops/sonnet-fleet-a2-bank-repair at b63edf41) with a validator, synthetic-proven only; its report says the real bank was not found. **I found a real copy of the bank:** the MOD-68 staged inputs, gs://concrete-crow-445205-m4-mlb-data/desktop-runner/inputs/mod-68/possessions/ (4 regular-season season partitions, 981,387 possession rows, 4,920 games). I ran A2's validator on it, read-only (section 6). Result: 6,981 findings in 3,289 of 4,920 games, so as built it cannot be used as a pass-fail gate on the real bank, but its P6_REG_TIE check flags exactly 3 games, and those 3 games are exactly the 3 non-vault regular-season games missing from the MOD-68 frame. A2's author should be told the bank copy exists.
5. **Small code-versus-text mismatches (not blockers):** (a) pack and plan say the job "checkpoints per refit week"; the code stages only the possessions aggregation (reg_team_games.parquet) and reruns the walk-forward from scratch, so there is no refit-week counter and no weekly checkpoint. (b) The script docstring lists `--gcs` and `--grade-only` flags; argparse defines only `--local`, so those two flags would error. (c) The docstring and the registry say the second condition is on dRMSE; the code computes it on the squared-error difference (line 391-392). (d) The plan lists t1_game_priors.parquet as an input; the staged inputs carry grading_frame.parquet instead and the script reads only grading_frame.parquet, team_game.parquet, vault_game_ids.json and the possessions partitions. (e) The script restricts to regular season (line 274), so 249 playoff games in the frame are dropped; the pack does not mention playoffs.

## 1. Plain-language result

The grade did not run on the desktop on Dec 24, so on Dec 29 it is not "wait for the result"; it is "run it". I prepared a run sheet where that run is one command (`mod68_bootstrap.py --local inputs outputs`, which avoids the call that broke on Windows), a pre-flight script that proves the staged inputs are byte-identical to what I read (and that the three input guards behave), and a renderer that turns the run's two output files into the pack's table, the "Also record" lines, and the Q1 statistic sheet with no hand assembly. I ran the pre-flight on a Mac copy of the staged inputs (PASS) and the renderer on SYNTHETIC data only (it works; the synthetic numbers mean nothing). I did not run the grade, the walk-forward, or any variant prediction. Not preparable from here: the PREREG, the VM smoke-check numbers, the desktop's own state, and the variant-side numbers for the Q1 sheet (they exist only after the run).

## 2. What exists where (checked, not assumed)

"git" = read from a ref in this repo. "GCS" = gcloud storage ls/cat, read-only, Dec 28. "Mac" = file on this laptop. A command in the run sheet names only things in this table.

| Artifact | Location | Status |
|---|---|---|
| Pack | git origin/beezy-ops/sonnet-neon-pack-mod68, beezy-docs/retro/neon-queue/2026-12-27-neon-pack-mod-68-nba-pace-efficiency-totals.md, blob 16857a3e | exists (78 lines); not on docs branch |
| Plan | git base, beezy-docs/BAYESRATINGS-BORROWS-PLAN-2026-12-24.md, blob f966ed1f | exists; Borrow 3 at lines 160-226 |
| Comb report | git base, beezy-docs/research_notes/bayesratings-comb/REPORT.md | exists |
| MOD-39 ruling | git base, beezy-docs/argon-rulings/2026-12-28-mod39-nba-game-lines-ot-mixture-NEON-RULING.md, blob 3741c9fb | exists |
| Registry row | git base, beezy-docs/WORKSTREAMS.md line 615 | exists, status "building", does not mention the failed run |
| Grade script (frozen package code) | GCS desktop-runner/code/mod68/mod68_bootstrap.py, 17,704 bytes, generation 1798153095843398, crc32c NifpvQ==, sha256 00835108325dddc72c34b3e24566591703137977d25158828afbddc14145e9aa | exists; copy committed as d1-mod68/mod68_bootstrap.py.copy.txt (sha256 identical) |
| grading_frame.parquet | GCS desktop-runner/inputs/mod-68/, 175,908 bytes, gen 1798153048286492, sha256 3f64156b8f132e1df2308112503df5f46fe2d8b2a22396425c2ab4703011b198 | exists; Mac copy in scratchpad |
| team_game.parquet | same prefix, 257,686 bytes, gen 1798153048220027, sha256 d6d754122b1125d522654e7ffa933e7bc26c4e96574096ef9fee44be14815737 | exists |
| vault_game_ids.json | same prefix, 13,140 bytes, gen 1798153047811621, sha256 bed69f3e50df44f7e55ad85445b48dc54d4e9ee79804e23049265cc496f34a5c | exists; 1,314 ids |
| possessions 2022-23 | same prefix, possessions/season=2022-23/season_type=regular_season/data.parquet, 5,869,574 bytes, gen 1798153058827723, sha256 9d7828a2...c363a | exists |
| possessions 2023-24 | 5,533,126 bytes, gen 1798153068628744, sha256 0293fc8a...d41a | exists |
| possessions 2024-25 | 5,596,131 bytes, gen 1798153078713153, sha256 3d78fc59...009a | exists |
| possessions 2025-26 | 5,699,168 bytes, gen 1798153088585697, sha256 8426183e...6d523 | exists (includes the vault season; only used for state history) |
| Failed-run record | GCS desktop-runner/results/mod68-pace-totals-test.json (gen 1798153181588710), claimed/mod68-pace-totals-test.json (535 bytes), logs/mod68-pace-totals-test.log (2,935 bytes) | exist; DO NOT let a requeue overwrite the results file before copying it |
| outputs/mod68-pace-totals-test/ (grade.json, per_game_rows.csv, reg_team_games.parquet) | GCS | DOES NOT EXIST |
| A2 validator | git origin/beezy-ops/sonnet-fleet-a2-bank-repair, beezy-ops/possessions-bank-preflight/validate_period_boundaries.py, blob 6a6ed7f3 | exists on that branch only, not merged |
| PREREG.md, lane code/ dir, manifest.json | VM ~/workspace/beezy/mod-68-nba-pace-efficiency-totals/ | VM only. Not on git, Mac, or GCS. Not read. |
| MOD-39 lane originals (vault_game_ids.json source, hillclimb_step_manifest.json, decision.tsv) | VM nba-game-lines-ot-mixture/ | VM only. The GCS vault_game_ids.json equals the VM original: UNPROVEN. |
| Possessions bank original | VM live-sniper-signals/nba/data/possessions/ | VM only; only the staged GCS copy above was read |
| Desktop work dir, python, gcloud login, runner software, job-submission mechanism | Windows host DESKTOP-0J6E5EV, cwd recorded as `C:\Users\lmayn\Downloads\desktop-runner-dec14 (1)\work\mod68-pace-totals-test` | desktop only. Not checkable from here. How jobs are submitted to the queue is not on git. |
| VM smoke-check numbers | VM | not on git, not in GCS; unread |
| ~/workspace, ~/workspace/beezy | Mac | do not exist (ls confirmed). Searched ~/Desktop, ~/Downloads, ~/Documents, /Users/lmaynor/mlb-betting (all worktrees), /private/tmp/claude-501 for names containing mod68, mod-68, pace-totals, desktop-runner, possessions, vault_game_ids, mod39: only git copies of docs and validate_possessions.py (code). |

## 3. Run sheet (desktop, PowerShell, Dec 29)

Prerequisite facts: the Dec 24 failure shows the desktop python at `C:\Users\lmayn\AppData\Local\Python\pythoncore-3.14-64\python.exe` imports pandas and numpy (the script's top-level imports ran before the failure). pyarrow is UNPROVEN there; step 0 checks it. Expected runtime: the script docstring says the walk-forward "reruns in minutes"; I did not measure it. The old job timeout was 14,400 s.

Every file named below is in section 2. Variables: `$B` is the bucket prefix, `$py` is the desktop python.

```
$B  = "gs://concrete-crow-445205-m4-mlb-data/desktop-runner"
$py = "C:\Users\lmayn\AppData\Local\Python\pythoncore-3.14-64\python.exe"
cd "C:\Users\lmayn\Downloads\desktop-runner-dec14 (1)\work\mod68-pace-totals-test"
```

Step 0, environment (stop if either fails):
```
& $py -c "import sys, pandas, numpy, pyarrow; print(sys.version.split()[0], pandas.__version__, numpy.__version__, pyarrow.__version__)"
gcloud storage ls "$B/inputs/mod-68/"
```

Step 1, stage the frozen script, the inputs, and the two helper scripts (the helpers come from this branch, folder beezy-docs/fleet-2026-12-28/d1-mod68/; copy them next to the script):
```
New-Item -ItemType Directory -Force inputs, outputs | Out-Null
gcloud storage cp "$B/code/mod68/mod68_bootstrap.py" .
gcloud storage cp "$B/inputs/mod-68/grading_frame.parquet" "$B/inputs/mod-68/team_game.parquet" "$B/inputs/mod-68/vault_game_ids.json" inputs\
gcloud storage cp -r "$B/inputs/mod-68/possessions" inputs\
```

Step 2, pre-flight (exit 0 required; it checks sha256 of the script and all 7 inputs against section 2, the frame counts, the vault fence, the three absent games, and the script's three input guards; it builds no states and makes no predictions):
```
& $py d1_mod68_preflight.py --inputs inputs --bootstrap mod68_bootstrap.py
```
Expected: `PREFLIGHT PASS`, 3,688 games passing guards, expected graded n = 3,687 (derived from the code: the walk-forward cannot predict the very first game, which has no league state; not run).

Step 3, A2 period-boundary validator (the MOD-39 Q2 mandate). Copy beezy-ops/possessions-bank-preflight/validate_period_boundaries.py from origin/beezy-ops/sonnet-fleet-a2-bank-repair. On Dec 28 it returned FAIL with 6,981 findings on this bank (section 6), so a bare exit code cannot be the gate. What the gate should be is a parent or Luc decision, not mine. What this run sheet needs from it is the P6_REG_TIE rows: on Dec 28 these were exactly games 22200356, 22200749, 22300752, none of them in the frame.
```
& $py validate_period_boundaries.py --possessions inputs\possessions --out a2_findings.csv
```

Step 4, THE GRADE. One command. `--local` makes the script skip every gcloud call (checked in the code: the gcloud calls at lines 244-250, 255-257, 267 and 400-402 sit under `else` / `not args.local`). Do NOT pass `--gcs` or `--grade-only` (not implemented).
```
& $py mod68_bootstrap.py --local inputs outputs 2>&1 | Tee-Object -FilePath mod68-run.log
```
Writes outputs\grade.json, outputs\per_game_rows.csv, outputs\reg_team_games.parquet.

Step 5, render the pack's table, "Also record" lines and the Q1 sheet (no hand assembly):
```
& $py d1_mod68_fill_table.py --out outputs --inputs inputs | Tee-Object -FilePath mod68-table.md
```
It prints CHECK-FAIL if its recomputed squared-error interval differs from grade.json's.

Step 6, rerun determinism (the item's "rerun returns the same"). A fresh output dir is required, otherwise the script reuses the staged aggregation:
```
New-Item -ItemType Directory -Force outputs2 | Out-Null
& $py mod68_bootstrap.py --local inputs outputs2 | Out-Null
Get-FileHash outputs\grade.json, outputs2\grade.json, outputs\per_game_rows.csv, outputs2\per_game_rows.csv -Algorithm SHA256
```
Caveat: `sort_values("game_date")` (lines 301, 324) is not a stable sort and ties on date are common (3,682 of 3,688 frame games share a date with another frame game), so a different pandas or numpy build could order same-day games differently; the effect would be tiny (each team plays once a day, so only the league-level state moves) but a Mac run and a desktop run might not be byte-identical. Record the versions printed in steps 0 and 2.

Step 7, owner steps (writes to GCS; a human on the desktop decides, not this worker): copy outputs\grade.json, outputs\per_game_rows.csv, outputs\reg_team_games.parquet, mod68-run.log, mod68-table.md to `$B/outputs/mod68-pace-totals-test/`. First save a copy of the existing failure record results\mod68-pace-totals-test.json. Then fill the pack's "Landed grade" table from mod68-table.md. The pack stays unsubmitted until Luc says so.

Option for Luc (not taken): the same `--local` command works on this Mac with the same inputs (my pre-flight ran here against the Mac copy). The pack calls the desktop the record of record, so that would need Luc's say-so. I ran neither.

Not editing the frozen script: any change to mod68_bootstrap.py (for example calling gcloud through powershell as the working jobs do) creates a new hash and breaks the "frozen" provenance. If Luc prefers a requeue through the runner instead of `--local`, the script needs that edit and a recorded new hash. The queue submission mechanism is not on git.

## 4. Table shell mapped one-to-one to outputs

The shell is the pack's own table (it stays in the pack; I did not touch it). Every cell maps to a key the run writes. `grade.json` keys are from the script (lines 374-395). No cell is filled here.

| Pack cell | Producer |
|---|---|
| n games, season row | grade.json delta_mae[season].n |
| n games, Pooled | grade.json delta_mae.pooled.n (also grade.json n); pack expects 3,687 |
| Paired delta MAE (variant minus T1) | grade.json delta_mae[season].mean |
| 95% interval (MAE) | grade.json delta_mae[season].ci95 (day-clustered, 2,000 resamples, seed 20261224) |
| Paired delta squared error or RMSE | grade.json delta_se[season].mean (squared error, points squared). RMSE point delta = rmse_by_season[season].variant minus .comparator; pooled = rmse.variant minus rmse.comparator. grade.json has NO RMSE interval; the renderer computes it. |
| 95% interval (second column) | grade.json delta_se[season].ci95 (squared error); the RMSE interval is in the Q1 sheet from the renderer |
| Season condition ok | `not (delta_se[season].ci95[0] > 0)`, the same expression as the script's `rmse_bad` (line 391) |
| Pooled "n/a" cell | grade.json delta_mae.pooled.ci95[1] < 0; script's `bar_met` (line 395) |
| T1 baseline MAE | grade.json mae.comparator (pooled); renderer adds per season from per_game_rows.csv ae_comp |
| T1 baseline RMSE | grade.json rmse.comparator (pooled), rmse_by_season[season].comparator |
| Manifest input vintage | grade.json inputs_resolved is EMPTY in `--local` mode. Use the sha256 values in section 2 (the pre-flight verifies them). |
| Refit weeks completed, none skipped | NO producer in the run. The renderer derives the count of distinct Tuesday anchors among graded games (76 on synthetic rows, which is only a format check). |
| Games excluded by the vault fence | NO counter in the run (the script only asserts the frame has no vault id, line 273). The renderer prints vault id count and graded-game overlap (1,314 and 0 expected; 0 overlap verified on the staged frame). |
| Matches or differs from the VM smoke check | NO producer; needs the VM smoke numbers (unread, not on git). UNPROVEN until supplied. |

## 5. Provenance notes the pack needs

- **Status of the record.** Pack READ FIRST item 1 says nothing on git shows the grade landed. The fuller statement from GCS is: a result file exists and it records a failed run (section 0, item 1). No grade exists anywhere I could reach.
- **Code identity.** The code that will run is GCS generation 1798153095843398, sha256 00835108...e9aa. Its header says it is a reimplementation from the comb design only, with no AGPL source. I did not audit that claim against the source repo; it rests on the file header and the plan: UNPROVEN beyond those statements.
- **Frame construction.** The staged frame has 3,937 rows (3,688 regular season, 249 playoffs; 2022-10-18 to 2025-10-21), 207 OT games (196 regular season). It has no split column. The plan calls it MOD-39's grading frame; I did not verify that against MOD-39 lane files (VM only). One observation, no conclusion: the MOD-39 ruling gives 2,626 fit games and a 1,315-game dev slice, which sum to 3,941; this frame has 3,937, a difference of 4.
- **Three games are absent from the evaluation set by frame construction, not by MOD-68's guards.** Non-vault regular-season games in team_game.parquet that are not in the frame: 22200356 and 22200749 (2022-23) and 22300752 (2023-24), all train split, all OT (6, 5 and 5 periods). In the bank, these are exactly the three games where the first period>=5 possession opens untied (110-108, 106-105, 103-101). So the script's guard counters (`no_poss`, `reg_mismatch`, `ot_tie_fail`) will read 0 on this frame (pre-flight reproduces 0/0/0 on 3,688 frame games); that zero does not show the bank is clean. These three games are still in the bank and still enter the walk-forward's state history, because the history loop (lines 304-325) runs over all regular-season games in team_game.parquet that have a reg_map entry, with their (wrong, untied) reconstructed regulation points. Size: 3 of 4,920 games in the staged bank (0.06 percent of state updates); effect on the graded numbers is unmeasured. Whether these three are the "3 OT-opening possessions mislabeled start_period = 4" of the ruling, and where the fourth defect (dead-ball OT-opening free throw) sits, is UNPROVEN: the ruling gives counts, not game ids, and the game ids live in VM lane files.
- **Vault.** The script asserts no vault id in the frame (line 273) and the pre-flight confirms 0 overlap. The staged possession files include the whole 2025-26 season (vault games), and the state-history loop reads them; they can only update states after the last graded game, except that frame game 22500001 shares its date (2025-10-21) with vault game 22500002, so depending on tie order in the unstable sort a vault game's result could update the league state just before that one prediction. Effect negligible, nonzero, unmeasured. The mandatory wording from the MOD-39 ruling Q3 applies to the vault: "UNGRADED / PARTIALLY EXPOSED FINAL VAULT (1,314 games, 2025-10-21 to 2026-06-13): zero vault games graded; however, vault-inclusive aggregates leaked into hypothesis selection ..." (the full sentence is in the ruling; the pack's item 5 already says the vault is not wholly clean).
- **"Earlier games only."** The pack and plan say states come from earlier games only. In the code, same-day games processed earlier in the sort order update the league-level state before a later same-day game is predicted (team states are unaffected, since a team plays once a day). Minor, unmeasured, not a ruling.
- **Comparator.** T1 total_mean comes straight from the frame (script line 364); no refit. T1 baseline scale on the 3,688-game frame (before the walk-forward drops one game): MAE 14.9440, RMSE 18.8144, mean error -0.3382 (section 8 has the per-season table). The source author's pooled MAE gain of 0.070 is 0.47 percent of 14.944 (his baseline was not recorded in the plan, so that ratio is only a scale).
- **Power note in the pack.** Not re-derived; the pack's own caveat (published interval, equal-SE assumption) stands.

## 6. A2 validator run on the staged bank (dry read-through of run-sheet step 3)

Command (Mac, read-only, from a Mac copy of the staged partitions): `validate_period_boundaries.py --possessions <inputs>/possessions --out findings.csv`, A2 blob 6a6ed7f3. Output: `FAIL: 6,981 findings in 3,289 of 4,920 games`. By check: P4_ABS_REGRESS 5,811; P1_PERIOD_REGRESS 887; P5_BOUNDARY_SCORE 179 (6 of them at period 5 or 6: games 22200107, 22200558, 22200749, 22400561, 22401189, 22500862); P1_PERIOD_GAP 101; P6_REG_TIE 3 (22200356, 22200749, 22300752); P3_ABS_MISMATCH 0. Reading: the bank is not in chronological order within poss_seq for many games (887 period regressions), so the order-dependent checks fire widely; whether that is a validator assumption problem or a real bank property I did not settle (and did not edit A2's file). P3, the check A2 built for the "mislabeled start_period = 4" defect, found nothing here, and my own scan found only zero-length PERIOD_END possessions at start_abs 2880.0 in period 4, not OT openers. This is evidence for A2's "run on the real bank" gap, not a verdict on A2's validator.

## 7. Q1 evidence sheet: which statistic defines the second keep condition

Frame for every number below: grading_frame.parquet, season_type = regular_season, no vault ids, 3,688 games (the graded set will be 3,687; the one game dropped is the first by date, either 22200001 or 22200002 because the sort is unstable, derived from the code, not run). n games and game-days (bootstrap clusters) per slice:

| Slice | n games | n game-days | T1 MAE | T1 MSE | T1 RMSE | T1 mean error |
|---|---|---|---|---|---|---|
| 2022-23 | 1,228 | 164 | 14.7361 | 357.007 | 18.8946 | -0.7577 |
| 2023-24 | 1,229 | 160 | 15.0755 | 353.921 | 18.8128 | +1.5023 |
| 2024-25 | 1,230 | 163 | 15.0123 | 350.805 | 18.7298 | -1.7385 |
| 2025-26 | 1 | 1 | 24.8495 | 617.496 | 24.8495 | -24.8495 |
| Pooled | 3,688 | 488 | 14.9440 | 353.981 | 18.8144 | -0.3382 |

(Dropping 22200001 gives pooled n = 3,687, MAE 14.9440, RMSE 18.8153; dropping 22200002 gives MAE 14.9470, RMSE 18.8168.) T1 squared error is not dominated by a few games: top 1 percent of games carry 9.6 percent of total squared error, top 5 percent carry 29.1 percent; excess kurtosis of the error 0.413; largest absolute error 116.8. All T1-side only; no variant number is used.

What I cannot give: the numbers the two candidate statistics would take, because both are variant-minus-T1 differences and the variant's predictions exist only after the grade run. Stated plainly: no such number exists on any reachable bank. The renderer's Q1 table fills them at run time, every row stating n and frame:

- Candidate S1, squared-error difference: dSE = mean over games of (variant error squared minus T1 error squared), day-cluster bootstrap 95 percent interval. This is what the frozen code computes for the second condition (`rmse_bad = any(delta_se[s].ci95[0] > 0 ...)`, lines 391-392) and what the item and pack call "squared error".
- Candidate S2, RMSE difference: dRMSE = sqrt(mean variant squared error) minus sqrt(mean T1 squared error), per slice. This is the plan's wording ("delta RMSE not worse"). The code reports only point values of it (rmse_by_season), no interval.
- Conversion, for scale: dRMSE is approximately dSE divided by (2 times T1 RMSE); pooled that divisor is 37.63 (2 x 18.8153).

Evidence that bears on the choice, none of it from the variant:
1. The frozen code uses S1; its own docstring (lines 17-19) and its output note ("intervals on mean paired squared-error difference; RMSE deltas derived per season") say S2 in the docstring and S1 in the interval. The PREREG that would settle which is binding is on the VM, unread.
2. Logical equivalence under this bootstrap. On the same resample, dSE and dRMSE have the same sign (sqrt is monotone), and both use the same resamples because the script rebuilds `default_rng(20261224)` per slice with the same number of days. So "interval entirely above zero" (2.5th percentile above 0) gives the same answer for S1 and S2 unless exactly 50 of the 2,000 resamples are non-positive, where percentile interpolation between order statistics 49 and 50 can differ. This is an argument from the code, not a data result; the renderer's last column and "disagree" line test it on the real run.
3. The renderer recomputes the dSE interval and compares it to grade.json's; a mismatch prints CHECK-FAIL, which also guards the renderer itself.
4. The n = 1 slice (section 0, item 2) matters under either statistic, so it is not a reason to prefer one.

## 8. Not preparable from the Mac checkout; what the desktop (or the owner) must supply

- The grade itself (and therefore every variant-dependent number, the Q1 variant-side cells, bar_met).
- Confirmation that the desktop python has pyarrow, that gcloud is signed in there, and the actual work dir.
- A decision on how to rerun: `--local` (no script change) versus a script edit and requeue.
- The VM smoke-check numbers (pack READ FIRST item 2 and the "matches or differs" cell).
- PREREG.md text on the second condition's statistic, and whether a 1-game slice counts.
- The gate definition for A2's validator on the real bank (section 6).
- The VM originals to confirm the staged vault ids and bank equal the lane's: UNPROVEN.
- Registry row update for MOD-68 (status says "building"; it does not record the failed Dec 24 run). Not done here.

## 9. Verification performed and attachments

Ran on this Mac against Mac copies of the staged inputs (byte sizes and sha256 match the GCS objects):
- `d1_mod68_preflight.py`: PREFLIGHT PASS (sha256 of the script and 7 inputs, 3,688 frame rows by season, 196 OT games, 1,314 vault ids, 0 vault in frame, the 3 absent games, 9,840 regulation team-games, guards 0/0/0, 3,688 passing).
- `d1_mod68_fill_table.py`: run on SYNTHETIC output only (pseudo-variant = T1 plus noise, built with the script's own day_bootstrap); it rendered all three blocks and its recomputed dSE intervals matched the synthetic grade.json (no CHECK-FAIL). Synthetic numbers are not reported anywhere in this pack.
- `py_compile` of the frozen script: compiles. The grade (walk-forward and any variant prediction) was NOT run. `--local` was not executed against the grade function.
- Not verified: anything on the desktop, the VM, or the Windows paths.

Attachments in beezy-docs/fleet-2026-12-28/d1-mod68/:
- `d1_mod68_preflight.py` (step 2)
- `d1_mod68_fill_table.py` (step 5)
- `mod68_bootstrap.py.copy.txt` (read-back copy of GCS code/mod68/mod68_bootstrap.py, for provenance on git; the .txt suffix keeps it out of imports and syntax checks)

## 10. Paste-ready addendum for the pack (not applied; the pack is untouched and unsubmitted)

> Addendum, Dec 28, 2026. (1) The Dec 24 desktop job for this lane FAILED (exit 1 after about 6 s; WinError 2 at the first gcloud call); no grade exists, and the results file at desktop-runner/results/mod68-pace-totals-test.json is a failure record. (2) The evaluation frame is 2022-23 (1,228 games), 2023-24 (1,229), 2024-25 (1,230) and one 2025-26 game (22500001); the pack's per-season condition therefore includes a 1-game season. (3) The frame already omits three OT games whose bank rows open untied (22200356, 22200749, 22300752); they remain in the state history. (4) The frozen code computes the second condition on squared error; the PREREG (VM) was not read.

## 11. Decisions needed

1. How the 2025-26 one-game slice is treated in the bar (Neon or Luc; I applied nothing).
2. Run route on Dec 29: `--local` on the desktop (no script change), a script edit plus requeue, or Mac `--local` first.
3. What the A2 validator's gate on the real bank is, given 6,981 findings and 3 P6 hits.
4. Whether the registry MOD-68 row and the pack get the failed-run and 1-game-slice facts (addendum text above).

## 12. Unexecuted or owed (no one did these; I did not)

Registry edit for MOD-68; pack edit; submission to Neon (held); any GCS write; any desktop action; any rerun or requeue; telling the NHL-16 owner (D2 and the parent) that its job failed identically.
