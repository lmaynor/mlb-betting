# C2: MOD-34/35 diagnostics on banked data (Dec 28, 2026)

Status: BLOCKED on input data. Neither diagnostic was run. No result number is reported, because none exists. The two runnable scripts are built and tested on synthetic data; this report says exactly what to feed them.

Branch: beezy-ops/sonnet-fleet-c2-mod35-diagnostics, based on origin/beezy-ops/reference-docs-2026-12-27 at 30553be0 (fetch succeeded).

## 1. Plain-language result

Luc asked for two read-only checks on MOD-35's data: (1) a same-game leakage tripwire, to be run before the Jan 18 look, and (2) a table of predicted versus actual zero-shot rate by season and month, due before Feb 28.

Both need the actual MOD-35 scored frames: the feature frame the models were fit on, and the scored rows holding p_v2, MOD-34's raw arm and MOD-35 Variant B beside the realized shots. Those frames are not on this Mac, not in git, and not in the GCS bucket. The registry places them on the VM under /home/hatch/workspace/beezy (see section 3). So the tripwire verdict (clean or leakage) and the drift table do not exist yet. I did not substitute a different frame or estimate anything.

What exists now: a tripwire script and a drift-table script, each tested on synthetic data (10 tests pass, section 4). On the VM, each is one command (section 5). The decision needed: someone with VM access runs the two commands in section 5 (the inputs are listed in section 3), or tells me where the frames can be reached from.

No premise in the item was contradicted. The item assumed banked frames reachable from the Mac; that assumption is the one that failed, and the brief anticipated it.

## 2. What was searched (bounded)

| Place | Result |
|---|---|
| This worktree and origin/beezy-ops/reference-docs-2026-12-27 (git ls-tree) | The two lane directories nhl-sog-v2-refinement (MOD-34) and nhl-sog-v2-refinement-2 (MOD-35) are NOT in git, nor is code/sog_refinement2_model.py, code/shadow_run.py, outputs/stage2.json or model_params.json. In git for this area: beezy-ops/nhl-sog-prospective-bank/code/prospective_bank.py and its test, beezy-ops/nhl-sog-v3, -v4, -v5 build reports, and the mod34-comb and mod35-comb research notes. No frame, no scored rows. |
| origin branches matching sog / nhl / mod34 / mod35 / docs (ls-tree of each for lane dirs, shadow_run, sog_refinement2) | No hits except ruling file names. |
| ~/workspace, ~/workspace/beezy | Do not exist on this Mac (as the brief said). |
| ~/Desktop, ~/Downloads, ~/Documents, scratch (names containing sog or prospective) | Only a third-party repo zip, ~/Downloads/nhl-sog-predictor-master (the drburke-droid repo named in the mod34-comb inventory). Not our data; not used. |
| GCS gs://concrete-crow-445205-m4-mlb-data (read-only ls and header reads) | Raw inputs only: NHL/skater_boxscores_master.csv (45,442,042 bytes, updated 2026-12-28T12:31:40Z), NHL/players_master.csv, NHL/shots/shots_2019..2026.csv (play by play), NHL/sog_backfill/{2023-24,2024-25,2025-26}/ (daily jsonl), NHL/lines/, NHL/mod04_shadow/, desktop-mirror/ (er-revival-mlb, mod48-inputs, mod48-panel, mod60-inputs, modeling-build1-cache), desktop-runner/{inputs,outputs,results}/ (inputs hold mod-68 and nhl-16 only; no SOG refinement entries seen). No scored p_v2 / p_ref frame, no prospective bank slates. A full-bucket wildcard search for sog or prospective timed out and was abandoned, per the bounded-search rule. |

Limits of the search: GCS was listed by directory, not exhaustively. I did not open every sub-folder (for example NHL/sog_backfill contents were only spot-read, and NHL/lines and NHL/paper_track were not read). So "not in GCS" means "not at any path a registry row or ruling points to, and not in the directories listed above". UNPROVEN beyond that.

## 3. Exact frames and date ranges to feed the scripts

All items below come from the registry rows MOD-34 and MOD-35 in beezy-docs/WORKSTREAMS.md, the two Dec 28 rulings, and prospective_bank.py; the VM path is from prospective_bank.py (BEEZY = /home/hatch/workspace/beezy). I did not see these frames, so every count is the document's claim, UNPROVEN until the run reproduces it.

Tripwire (MOD-34 ruling Q5 Borrow 3, carried by MOD-35 Q2 text and Q4 backfill rule (b)): run on the feature frames of both lanes.
- MOD-34 lane frame: /home/hatch/workspace/beezy/nhl-sog-v2-refinement/ (PREREG.md, BUILD-REPORT.md, outputs/gate_grade.json named in the registry row). The feature frame file inside it is not named in git; the owner must name it.
- MOD-35 lane frame: /home/hatch/workspace/beezy/nhl-sog-v2-refinement-2/ (code/sog_refinement2_model.py, outputs/stage2.json, model_params.json). The registry row says "feature agreement between v5 box and lab frame at most 4.4e-16 on every shared feature", so a lab frame exists; its filename is not in git.
- Columns the script needs: target (realized shots on goal, the skater box score column is sog), game id, player id, the pre-game feature columns (8 stage-2 features plus shot-mix: slot, rush, rebound, distance per the MOD-34 ruling), and ideally the as-of time and game start time columns. The prospective bank schema (schema v2, the cols list near line 427 of prospective_bank.py) carries these time columns: prediction_ts_utc, avail_prices_ts_utc, avail_lineup_ts_utc, avail_box_through, avail_schedule_start_utc and start_utc. Outcomes are banked separately (settle) and must be joined on game_id and player_id to get sog.
- Date range: the full fit window and 2025-26 outside set for the lab frames (fit window n = 94,445 rows and outside set n = 15,515 rows per the registry; seasons not stated in what I read), and the forward shadow bank for the prospective frame: 11 slates, 1,732 rows, 88 games, Nov 14 to Dec 3, 2026, with 2026-11-18 and 2026-11-19 fenced (FENCED-DATES.md), then the post-freeze slates from 2026-12-04 as they bank.
- Required result for a CLEAN verdict (ruling wording): passes on the real frames AND fails on an injected same-game column. The script runs both halves.

Zero-shot drift (MOD-34 ruling Q3 and Q5 Borrow 1, carried by MOD-35 Q2): the ruling says to tabulate predicted versus actual zero-shot rate, mean SOG, pooled bias and ECE by training season, by 2025-26 outside-season month, and by decile, for three arms: served v2, MOD-34's raw arm, and MOD-35 Variant B.
- Frame A, training seasons: the scored fit-window rows (n = 94,445) with each arm's predictions and realized sog, by season.
- Frame B, outside set: the scored 2025-26 outside-set rows (n = 15,515), by calendar month, for the same three arms. The outside set is spent and selection-contaminated (MOD-35 Q3), which is fine here: it is diagnostic only and carries no promotion weight.
- Optional Frame C: the forward bank (1,732 rows), which already has p_over_v2_frozen beside p_over_v5_frozen; p_ref is produced by code/shadow_run.py on the VM.
- Columns the script needs per arm: P(over) at the row's line, the row's line, realized sog, game id, date; plus P(0 shots) and predicted mean if available. v2's served NegBin gives P(0) directly (alpha 0.06183277 in the v5 report, section 2).
- Owner decision flagged: MOD-35 Variant B is a pooled isotonic map on probabilities. The ruling does not say how its zero-shot rate is defined. The script offers one reading (--zero-from-over-line 0.5, so P(0) = 1 - mapped P(over 0.5) on rows priced at line 0.5), but if the map was fit only on other lines, or those rows are sparse, the zero-shot column for Variant B may be undefined or thin. I did not decide this; whoever runs it should state which definition was used.

## 4. What was built and how it was tested

Files (code only, no data), all under beezy-ops/mod35-diagnostics/:
- leakage_tripwire.py: four checks (exact same-game column-name ban using the real header of skater_boxscores_master.csv, plus name patterns; correlation of every numeric feature with the same-game target above a ceiling, Pearson and Spearman; exact identity with the target; exact count of rows whose feature as-of time is at or after game start, with game ids). Always runs the injected-column self-test unless told not to. Verdict values: CLEAN, LEAKAGE_FOUND, SELF_TEST_DID_NOT_TRIP. Exit code 0 only for CLEAN.
- zero_shot_drift.py: per arm, pooled and by season, by month and by decile of the arm's own P(over): n rows, n games, predicted and actual zero-shot rate and gap in points, mean SOG predicted and actual, bias in points, ECE, optional game-clustered bootstrap 95% intervals (seeded), small-group flag. ECE is the locked v5 Section 6.4 form as quoted in the MOD-35 ruling (10 equal-count bins, sum of n_k/n times the absolute gap).
- test_diagnostics.py: 10 synthetic-data tests.

Parameters I did not invent: the tripwire ceiling defaults to 0.8, the value in the borrowed chrisShort32 check as recorded in beezy-docs/research_notes/mod34-comb/REPORT.md (I did not read that repo; I relied on the report's description, so UNPROVEN against the source). The small-group flag (200 rows) is a display convention, not a gate; it is a parameter.

Test evidence (python3 beezy-ops/mod35-diagnostics/test_diagnostics.py, all pass, exit 0, rerun identical):
- tripwire is clean on a clean synthetic frame and the injected column trips it; catches a leaky column by correlation (1 of 1); catches a banned-name column and an identical copy; clock check returns exactly 3 violating rows in 2 games on a frame with 3 planted violations including a case where as-of equals game start; CLI exit codes 0, 1 and 2 as designed.
- ECE equals the two hand values pinned in the mod48-ece-function-fix regression test (0.30 and 0.25) and 0 for perfect predictions.
- drift table: row counts, actual zero rate and predicted zero rate per season equal hand recomputation to 1e-12; a planted +5 point zero-shot gap in one season is recovered (between 3 and 7 points) and absent in the calibrated season; the by-month and by-decile groups partition all 6,000 rows; two runs return identical tables including bootstrap.
These show the code does what it says on synthetic data. They show nothing about the real frames; synthetic outputs are deliberately not reproduced here.

Limitation of the tripwire: it detects same-game leakage that shows up as a high correlation, an identity, a banned name or a timestamp violation. A subtle leak (for example a rolling average that includes the current game in only some rows) can sit below the ceiling. A stronger test, rebuilding the features with the current game's outcome removed and diffing, needs the lane's feature builder, which is on the VM; I did not build it. If the VM run is CLEAN on these checks, that supports but does not prove no leakage.

## 5. Run sheet for the VM (nothing here was executed on real data)

Tripwire, once per lane frame, from a checkout of this branch:
python3 beezy-ops/mod35-diagnostics/leakage_tripwire.py --frame FRAME.csv_or_parquet --target sog --id-cols game_id,player_id --feature-cols COMMA_LIST --asof-col AS_OF_COL --game-start-col start_utc --out verdict_LANE.json
Read the JSON verdict field; report offending columns and any violating game ids and counts. A pre-check: parquet input needs pyarrow on the VM; this Mac lacks it.

Drift table:
python3 beezy-ops/mod35-diagnostics/zero_shot_drift.py --frame SCORED.csv_or_parquet --arm v2:P_OVER_V2:P_ZERO_V2:MU_V2 --arm mod34raw:P_OVER_RAW:P_ZERO_RAW --arm mod35B:P_OVER_B --zero-from-over-line 0.5 --bootstrap 2000 --out-dir OUT
Run once on Frame A (by season) and once on Frame B (by month). The ruling's reading rule: concentration in older seasons or early outside months supports level drift (and points to the causal season-drift level rescale, RES-48 (a)); flat across season and month falsifies it.

Read-only: neither script writes anything except the JSON or CSV paths given. No arm is added to the multiplicity tally. Any leakage found is to be flagged, not repaired.

## 6. Verification status against the item

The item's verification (inputs named, headline numbers reproducible on a rerun) cannot be met without the frames. What is verifiable now, and was verified: the scripts run and reproduce on synthetic data. What is owed: the two real runs, with row counts, in a follow-up once the frames are reachable.

Related, not done here: the Dec 28 MOD-35 ruling also calls for the ECE function audit against beezy-ops/mod48-ece-function-fix (item B4, a separate branch). This item's ECE matches the sum form that branch's test pins, but I did not audit the forward implementation.

## 7. Owed, and by whom

- VM operator (Luc or a session with VM access): supply or run the two inputs in section 3 and the commands in section 5. The tripwire is time-sensitive (before the Jan 18 look).
- Owner decision: how Variant B's zero-shot rate is defined (section 3).
- Parent: nothing was merged, deployed, scheduled or contacted.
